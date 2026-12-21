"""Place grating segments in the DVD user bytes and write a checked DVD ISO."""

from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import ExitStack
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import tempfile
from zipfile import BadZipFile, ZipFile

import numpy as np
from numpy.lib import format as npy

from .. import dvd, image_output, imagedisc, iso9660, photo, ui
from ..calib import theta
from ..qos import keep_full_speed
from ..rings import DVD_PLUS_R_SECTORS


SLOT_SHAPE = (12, 2, 7)
SECTOR_BITS = 38688


@dataclass(frozen=True)
class Slot:
    row: int
    frame: int
    index: int
    user_byte: int
    channel_bit: int
    length: int
    kind: str


def _slots():
    for row in range(12):
        for frame in range(2):
            first = 13 if (row, frame) == (0, 0) else 91 * frame
            end = 91 if frame == 0 else 168 if row == 11 else 172
            for index, col in enumerate(range(first, end, 13)):
                length = min(13, end - col)
                kind = "seg13" if length == 13 else f"tail{length}"
                yield Slot(row, frame, index, row * 172 + col - 12,
                           row * 2976 + frame * 1488 + 32 + 16 * (col - 91 * frame),
                           length, kind)


SLOTS = tuple(_slots())
_EMPTY = ((0, 0, 6), (11, 1, 6))


def _json_meta(value, name):
    if value.shape != () or value.dtype.kind not in "SU":
        raise ValueError(f"{name}: meta must be a JSON string")
    result = json.loads(value.item())
    if not isinstance(result, dict):
        raise ValueError(f"{name}: meta must contain a JSON object")
    return result


class _Target:
    """Read C-order NPZ arrays a chunk at a time, including compressed Zip64 archives."""

    def __init__(self, path, stack):
        self.archive = stack.enter_context(ZipFile(path))
        self.lba0 = self._scalar("lba0")
        self.count = self._scalar("count")
        self.end = self.lba0 + self.count
        if self.lba0 < 0 or self.count <= 0 or self.count % 16 or self.end > DVD_PLUS_R_SECTORS:
            raise ValueError("target NPZ: invalid LBA interval for a single-layer DVD")
        self.total = max(32, (self.end + 15) // 16 * 16)
        self.meta = _json_meta(self._array("meta"), "target NPZ")
        self.textures = self.meta.get("textures", [])
        if not isinstance(self.textures, list) or not all(isinstance(tex, str) for tex in self.textures):
            raise ValueError("target NPZ: meta.textures must be a list of texture strings")
        for tex in self.textures:
            try:
                if not tex.strip():
                    raise ValueError("empty texture")
                imagedisc.texture_bytes(tex, np.array([0], dtype=np.int64))
            except (IndexError, OverflowError, ValueError) as exc:
                raise ValueError(f"target NPZ: invalid texture {tex!r}") from exc
        self.arrays = {}
        fields = {"freq": "f4", "phase": "f4", "weight": "f4"}
        if "tex.npy" in self.archive.namelist():
            fields["tex"] = "i2"
        for key, expected_dtype in fields.items():
            stream = stack.enter_context(self.archive.open(key + ".npy"))
            version = npy.read_magic(stream)
            if version == (1, 0):
                shape, fortran, dtype = npy.read_array_header_1_0(stream)
            elif version in ((2, 0), (3, 0)):
                # These fields have plain numeric dtypes and ASCII headers.
                shape, fortran, dtype = npy.read_array_header_2_0(stream)
            else:
                raise ValueError(f"target NPZ: unsupported NPY version {version}")
            if shape != (self.count, *SLOT_SHAPE) or dtype.newbyteorder("=") != np.dtype(expected_dtype):
                raise ValueError(f"target NPZ: {key} must be {expected_dtype} with shape {(self.count, *SLOT_SHAPE)}")
            self.arrays[key] = self._array(key) if fortran else (stream, stream.tell(), dtype)

    def _array(self, key):
        with self.archive.open(key + ".npy") as stream:
            return npy.read_array(stream, allow_pickle=False)

    def _scalar(self, key):
        value = self._array(key)
        if value.shape != () or value.dtype.newbyteorder("=") != np.dtype("i8"):
            raise ValueError(f"target NPZ: {key} must be an int64 scalar")
        return int(value)

    def read(self, lba, count):
        offset = lba - self.lba0
        if offset < 0 or offset + count > self.count:
            raise ValueError("target read falls outside its LBA interval")
        values = {}
        for key, array in self.arrays.items():
            if isinstance(array, np.ndarray):
                values[key] = array[offset:offset + count]
                continue
            stream, start, dtype = array
            size = math.prod(SLOT_SHAPE) * dtype.itemsize
            position = start + offset * size
            if stream.tell() != position:
                stream.seek(position)
            data = stream.read(count * size)
            if len(data) != count * size:
                raise ValueError(f"target NPZ: missing {key} data at LBA {lba}")
            values[key] = np.frombuffer(data, dtype=dtype).reshape(count, *SLOT_SHAPE)
        return values


@dataclass(frozen=True)
class _Segments:
    freq: np.ndarray
    order: np.ndarray
    codes: np.ndarray
    flips: np.ndarray | None
    filler: np.ndarray
    filler_flip: bool
    # Fillers drawn per slot so the background is not one segment repeated every 208 cb, whose
    # harmonics fall in the design band (amplitude ~0.18 against ~0.05 for random bytes).
    filler_set: np.ndarray | None = None
    filler_set_flips: np.ndarray | None = None

    def fillers(self, lbas, salt):
        """(codes, flips) of one filler per sector for this slot; the single filler when there is no set."""
        if self.filler_set is None:
            n = len(lbas)
            return np.broadcast_to(self.filler, (n, self.filler.size)), np.full(n, self.filler_flip)
        pick = (_mix(lbas.astype(np.uint64) * np.uint64(256) + np.uint64(salt)) % np.uint64(len(self.filler_set)))
        pick = pick.astype(np.int64)
        return self.filler_set[pick], self.filler_set_flips[pick]

    def select(self, freq, phase, negative):
        high = np.minimum(np.searchsorted(self.freq, freq), len(self.freq) - 1)
        low = np.maximum(high - 1, 0)
        closest = np.where(freq - self.freq[low] <= self.freq[high] - freq, low, high)
        # Keep the target and dictionary phases aligned at the centre of the
        # segment's samples so that detuning error is shared across both ends.
        centre = (16 * self.codes.shape[-1] - 1) / 2
        phase_at_bin = phase + (freq - self.freq[closest]) * centre + 0.5 * negative
        phases = self.codes.shape[1]
        p = np.floor(np.remainder(phase_at_bin, 1) * phases + 0.5).astype(np.int64) % phases
        f = self.order[closest]
        return self.codes[f, p], False if self.flips is None else self.flips[f, p]


def _mix(x):
    """splitmix64 finaliser, vectorised."""
    with np.errstate(over="ignore"):
        x = (x + np.uint64(0x9E3779B97F4A7C15)) * np.uint64(1)
        x = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return x ^ (x >> np.uint64(31))


def _modulation_tables():
    try:
        from .ecma267 import load_tables
    except ModuleNotFoundError as exc:
        if exc.name != f"{__package__}.ecma267":
            raise
        return None
    tables = load_tables()
    flips = np.fromiter((int(word).bit_count() % 2 for word in tables.main_words.flat),
                        dtype=bool, count=tables.main_words.size).reshape(tables.main_words.shape)
    return flips, tables.main_next - 1


def _channel_flips(codes, start_state, modulation):
    """The sign toggles once for each transition in a decision-free word."""
    word_flips, next_state = modulation
    state = np.full(codes.shape[:-1], start_state - 1, dtype=np.uint8)
    flips = np.zeros(codes.shape[:-1], dtype=bool)
    for byte in np.moveaxis(codes, -1, 0):
        flips ^= word_flips[state, byte]
        state = next_state[state, byte]
    return flips


def _load_segments(archive, kind, length, start_state, modulation):
    freq = archive[kind + "_freq"].astype(np.float64)
    phases = int(archive[kind + "_nphase"].item())
    dsv = archive[kind + "_dsv"]
    codes = archive[kind + "_codes"]
    filler = archive["filler_" + kind]
    if (freq.ndim != 1 or not freq.size or not np.all(np.isfinite(freq) & (freq > 0))
            or len(np.unique(freq)) != len(freq) or phases <= 0 or dsv.ndim != 1
            or np.count_nonzero(dsv == 0) != 1 or codes.dtype != np.uint8
            or codes.shape != (freq.size, phases, dsv.size, length)
            or filler.dtype != np.uint8 or filler.shape != (length,)):
        raise ValueError(f"dictionary NPZ: invalid {kind} frequencies, phases, DSV, codes or filler")
    zero = int(np.flatnonzero(dsv == 0)[0])
    flips = None
    if kind + "_flip" in archive:
        raw = archive[kind + "_flip"]
        if raw.shape != codes.shape[:-1] or not np.all((raw == 0) | (raw == 1)):
            raise ValueError(f"dictionary NPZ: {kind}_flip must have shape {codes.shape[:-1]} and values 0 or 1")
        flips = raw[:, :, zero].astype(bool)
    elif modulation is not None:
        flips = _channel_flips(codes[:, :, zero], start_state, modulation)
    filler_key = "filler_" + kind + "_flip"
    if filler_key in archive:
        raw = archive[filler_key]
        if raw.shape != () or raw.item() not in (0, 1):
            raise ValueError(f"dictionary NPZ: {filler_key} must be 0 or 1")
        filler_flip = bool(raw.item())
    else:
        filler_flip = modulation is not None and bool(_channel_flips(filler, start_state, modulation))
    filler_set = filler_set_flips = None
    set_key = "filler_set" + str(length)
    if set_key in archive and kind != "seg13r":
        filler_set = archive[set_key]
        if filler_set.dtype != np.uint8 or filler_set.ndim != 2 or filler_set.shape[1] != length or not len(filler_set):
            raise ValueError(f"dictionary NPZ: {set_key} must be uint8 of shape (N, {length})")
        if set_key + "_flip" in archive:
            filler_set_flips = archive[set_key + "_flip"].astype(bool).reshape(len(filler_set))
        elif modulation is not None:
            filler_set_flips = _channel_flips(filler_set, start_state, modulation)
        else:
            filler_set = None       # without flips the phase plan after a filler would be wrong
    order = np.argsort(freq)
    return _Segments(freq[order], order, codes[:, :, zero].copy(), flips, filler, filler_flip,
                     filler_set, filler_set_flips)


@dataclass(frozen=True)
class _Dictionary:
    segments: dict[str, _Segments]
    resync_state: tuple[int, int]
    meta: dict
    filler: np.ndarray

    def segments_for(self, slot):
        if (slot.row, slot.frame, slot.index) == (0, 0, 0) and self.resync_state != (1, 0):
            return self.segments["seg13r"]
        return self.segments[slot.kind]


def _load_dictionary(path):
    with np.load(path, allow_pickle=False) as archive:
        resync = archive["resync_byte"]
        state = archive["resync_state"]
        if resync.shape != () or resync.dtype != np.uint8 or state.shape != (2,) or state.dtype.kind not in "iu":
            raise ValueError("dictionary NPZ: invalid resync byte or (state, trailing zeros)")
        state = tuple(map(int, state))
        if not (1 <= state[0] <= 4 and 0 <= state[1] <= 10):
            raise ValueError("dictionary NPZ: resync state is out of range")
        kinds = {"seg13": 13, "tail3": 3, "tail12": 12}
        if state != (1, 0):
            kinds["seg13r"] = 13
        meta = _json_meta(archive["meta"], "dictionary NPZ")
        flags = [key for kind in kinds for key in (kind + "_flip", "filler_" + kind + "_flip")]
        modulation = _modulation_tables() if any(key not in archive for key in flags) else None
        segments = {kind: _load_segments(archive, kind, length, state[0] if kind == "seg13r" else 1, modulation)
                    for kind, length in kinds.items()}
        filler = np.empty(dvd.SECTOR_BYTES, dtype=np.uint8)
        filler[0] = resync.item()
        dictionary = _Dictionary(segments, state, meta, filler)
        for slot in SLOTS:
            filler[slot.user_byte:slot.user_byte + slot.length] = dictionary.segments_for(slot).filler
        return dictionary


def _sector_q(dictionary, textures, lba, count, values):
    """Return Q and one sample LBA for each target class present in the chunk."""
    q = np.broadcast_to(dictionary.filler, (count, dvd.SECTOR_BYTES)).copy()
    lbas = np.arange(lba, lba + count)
    filler_flips = {}
    for number, slot in enumerate(SLOTS):
        codes, flips = dictionary.segments_for(slot).fillers(lbas, number)
        q[:, slot.user_byte:slot.user_byte + slot.length] = codes
        filler_flips[number] = flips
    if values is None:
        return q, {}
    freq, phase, weight = (values[key] for key in ("freq", "phase", "weight"))
    tex = values.get("tex")
    if (not (0 <= freq.min() and np.isfinite(freq.max()))
            or not (0 <= phase.min() <= phase.max() < 1)
            or not (0 <= weight.min() <= weight.max() <= 1)):
        raise ValueError(f"target NPZ: out-of-range frequency, phase or weight near LBA {lba}")
    designed = (freq != 0) & (weight != 0)
    if tex is not None:
        if tex.min() < -1 or tex.max() >= len(textures):
            raise ValueError(f"target NPZ: texture index out of range near LBA {lba}")
        designed &= tex < 0
    for address in _EMPTY:
        designed[(slice(None), *address)] = False
    examples = {}
    if designed.any():
        examples["grating"] = lba + int(np.argmax(designed) // math.prod(SLOT_SHAPE))
    texture_data = {}
    if tex is not None and np.any(tex >= 0):
        lbas = np.arange(lba, lba + count)
        for index, spec in enumerate(textures):
            mask = tex == index
            for address in _EMPTY:
                mask[(slice(None), *address)] = False
            if mask.any():
                texture_data[index] = imagedisc.texture_bytes(spec, lbas)
                examples[f"texture:{index}"] = lba + int(np.argmax(mask) // math.prod(SLOT_SHAPE))
    if not examples:
        return q, examples

    negative = np.zeros(count, dtype=bool)
    for number, slot in enumerate(SLOTS):
        if slot.index == 0:
            negative.fill(False)
        address = (slice(None), slot.row, slot.frame, slot.index)
        used = designed[address]
        segment = dictionary.segments_for(slot)
        dest = q[:, slot.user_byte:slot.user_byte + slot.length]
        outgoing = negative ^ filler_flips[number]
        if used.any():
            dest[used], flip = segment.select(freq[address][used], phase[address][used], negative[used])
            outgoing[used] = negative[used] ^ flip
        for index, data in texture_data.items():
            filled = tex[address] == index
            dest[filled] = data[filled, slot.user_byte:slot.user_byte + slot.length]
            # An arbitrary texture may take the encoder out of the dictionary
            # state. Start a new relative phase plan on the other side of it.
            outgoing[filled] = False
        negative = outgoing
    return q, examples


def _spans(target):
    # Leave exactly the five filesystem sectors out of the Q plan. Split at
    # target.lba0 so the leading space can use the neutral sector template.
    points = sorted({0, min(iso9660.SECTORS), max(iso9660.SECTORS) + 1, target.lba0, target.end, target.total})
    for low, high in zip(points, points[1:]):
        if low in iso9660.SECTORS:
            continue
        for lba in range(low, high, imagedisc.CHUNK):
            yield lba, min(imagedisc.CHUNK, high - lba), target.lba0 <= lba < target.end


def _chunk_bytes(dictionary, textures, lba, count, values):
    """User bytes of `count` sectors from `lba` as the ISO holds them (Q under the drive's scrambling mask)."""
    q, examples = _sector_q(dictionary, textures, lba, count, values)
    q ^= imagedisc._scramble_masks("dvd", np.arange(lba, lba + count))
    return q, examples


def _write_chunk(path, dictionary, textures, lba, count, values):
    q, examples = _chunk_bytes(dictionary, textures, lba, count, values)
    with open(path, "r+b") as stream:
        stream.seek(lba * dvd.SECTOR_BYTES)
        stream.write(q)
    return count, examples


_JOB = ()


def _init_worker(path, dictionary, textures):
    global _JOB
    keep_full_speed()
    _JOB = path, dictionary, textures


def _worker_chunk(lba, count, values):
    return _write_chunk(*_JOB, lba, count, values)


def _write_chunks(path, target, dictionary):
    with open(path, "wb") as stream:
        stream.truncate(target.total * dvd.SECTOR_BYTES)
    spans = ((lba, count, target.read(lba, count) if designed else None)
             for lba, count, designed in _spans(target))
    workers = imagedisc.workers()
    if workers == 1 or target.total < imagedisc.PARALLEL_MIN_SECTORS:
        for span in spans:
            yield _write_chunk(path, dictionary, target.textures, *span)
        return
    # Keep only a few uncompressed chunks in flight, even for full DVDs.
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                             initargs=(path, dictionary, target.textures)) as pool:
        pending = set()
        for span in spans:
            pending.add(pool.submit(_worker_chunk, *span))
            if len(pending) >= 2 * workers:
                done, pending = wait(pending, return_when=FIRST_COMPLETED)
                for future in done:
                    yield future.result()
        for future in pending:
            yield future.result()


def _sample_lbas(target, examples):
    budget = 300
    reserved = set(iso9660.SECTORS)
    lbas = set(np.linspace(0, target.total - 1, min(budget, target.total), dtype=np.int64))
    lbas.update(np.linspace(target.lba0, target.end - 1, min(budget, target.count), dtype=np.int64))
    for group in examples.values():
        group.sort()
        lbas.update(group[i] for i in np.linspace(0, len(group) - 1, min(32, len(group)), dtype=int))
    return sorted(lbas - reserved)


def _verify_iso(path, target, dictionary, samples):
    with open(path, "rb") as stream:
        if os.fstat(stream.fileno()).st_size != target.total * dvd.SECTOR_BYTES:
            return ["ISO size mismatch"]
        stream.seek(min(iso9660.SECTORS) * dvd.SECTOR_BYTES)
        if stream.read(7) != b"\x01CD001\x01":
            return ["ISO 9660 volume descriptor is missing"]
        problems = []
        for lba in samples:
            stream.seek(int(lba) * dvd.SECTOR_BYTES)
            data = np.frombuffer(stream.read(dvd.SECTOR_BYTES), dtype=np.uint8)
            recorded = data ^ imagedisc._scramble_masks("dvd", np.array([lba]))[0]
            values = target.read(lba, 1) if target.lba0 <= lba < target.end else None
            expected, _ = _sector_q(dictionary, target.textures, lba, 1, values)
            mismatch = np.flatnonzero(recorded != expected[0])
            if mismatch.size:
                problems.append(f"LBA {lba}, byte {mismatch[0]} differs from Q")
        return problems


def _geometry(geo, correction, output, target):
    document = json.loads(geo.read_text(encoding="utf-8"))
    fit = document.get("fit") if isinstance(document, dict) else None
    if not isinstance(fit, dict) or fit.get("media", "dvd") != "dvd" or fit.get("model") == "clv":
        raise ValueError("--geo must contain a constant-pitch DVD geometry")
    try:
        fit = {**fit, **{key: float(fit[key]) for key in ("u", "v", "bit_nm_assumed")}}
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("--geo must give u, v and bit_nm_assumed") from exc
    if not all(math.isfinite(fit[key]) and fit[key] > 0 for key in ("u", "v", "bit_nm_assumed")):
        raise ValueError("--geo must give positive, finite u, v and bit_nm_assumed")
    decision = photo.image_photo_l(geo, output, media="dvd")
    u, v, bit = photo.shifted_u(fit, decision), fit["v"], fit["bit_nm_assumed"]
    for key, supplied in (("u", u), ("v", v), ("bit_nm", bit), ("sector_bits", SECTOR_BITS)):
        if key in target.meta:
            recorded = target.meta[key]
            if not isinstance(recorded, (int, float)) or not math.isclose(recorded, supplied, rel_tol=1e-9):
                raise ValueError(f"target NPZ: stored {key} differs from the supplied DVD geometry")
    corr = imagedisc.load_correction(correction) if correction else (lambda radius: 0.0)
    # The target already assigns positions to slots. Use the same geometry to
    # describe the physical interval, without applying the correction twice.
    n = np.array([0, target.total * SECTOR_BITS], dtype=np.float64)
    radius = bit * 1e-6 * np.sqrt(u * u + v * n / math.pi)
    angle = np.degrees(-theta(n, u, v)) + corr(radius)
    return {"geometry_from": str(geo), "correction": str(correction) if correction else None, "photo_l": decision,
            "u": u, "v": v, "bit_nm": bit, "radius_mm": radius.tolist(),
            "data_side_angle_deg": np.mod(angle, 360).tolist()}


def write_iso(output, target_path, dict_path, geo, correction, *,
              iso_time=None, geometry_snapshot=None, dictionary_snapshot=None):
    """Build and verify the whole image before publishing it and its sidecars."""
    output, target_path, dict_path, geo = (
        Path(value).resolve() for value in (output, target_path, dict_path, geo))
    correction = Path(correction).resolve() if correction else None
    if geo.is_dir():
        geo /= "summary.json"
    if output.suffix.lower() != ".iso":
        raise ValueError("--output must end in .iso")
    if output in (target_path, dict_path, geo, correction):
        raise ValueError("--output must differ from the input files")
    sidecar = output.with_suffix(".image.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with image_output.exclusive(output), ExitStack() as stack:
            target = _Target(target_path, stack)
            dictionary = _load_dictionary(dict_path if dictionary_snapshot is None else dictionary_snapshot)
            geometry = _geometry(geo, correction, output, target) if geometry_snapshot is None else geometry_snapshot
            directory = stack.enter_context(tempfile.TemporaryDirectory(prefix=".synth-", dir=output.parent))
            staged = Path(directory) / output.name
            examples = {}
            when = iso9660.now() if iso_time is None else iso_time
            finished = len(iso9660.SECTORS)
            with ui.writing(str(staged), target.total, writer_owns_output=True) as log:
                next_report = 0
                for count, found in _write_chunks(staged, target, dictionary):
                    finished += count
                    for key, lba in found.items():
                        examples.setdefault(key, []).append(lba)
                    fraction = finished / target.total
                    if fraction == 1 or fraction >= next_report - 1e-9:
                        log(f"  {100 * fraction:5.1f} %")
                        next_report = fraction + getattr(log, "every", 0.2)
                iso9660.add(staged, target.total, "DISCPROBE_SYNTH", when=when)

            samples = _sample_lbas(target, examples)
            with ExitStack() as readback:
                check_target = _Target(target_path, readback)
                problems = _verify_iso(staged, check_target, dictionary, samples)
            if problems:
                raise ValueError("ISO 自查失败 / ISO verification failed. " + ", ".join(problems[:5]))
            image_output.mark_checked(staged, problems)
            spec = {"kind": "dvd-synth", "media": "dvd", **geometry,
                    "total_sectors": target.total, "first_lba": 0, "channel_bits_per_sector": SECTOR_BITS,
                    "iso_time": when.isoformat(),
                    "target_path": str(target_path), "target_lba0": target.lba0, "target_count": target.count,
                    "target_meta": target.meta, "textures": target.textures,
                    "dictionary_path": str(dict_path), "dictionary_meta": dictionary.meta,
                    "iso9660_lbas": list(iso9660.SECTORS), "frame_lock": False,
                    "polarity_tables": [kind for kind, seg in dictionary.segments.items() if seg.flips is not None],
                    "verification": {"status": "passed", "sectors_checked": len(samples),
                                     "sample_classes": sorted(examples)}}
            staged_spec = staged.with_suffix(".image.json")
            staged_spec.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(staged, output)
            os.replace(staged_spec, sidecar)
            os.replace(str(staged) + ".verification.json", str(output) + ".verification.json")
    except (BadZipFile, KeyError, EOFError) as exc:
        raise ValueError(f"无法读取合成输入 / Invalid synth input: {exc}") from exc
    return sidecar
