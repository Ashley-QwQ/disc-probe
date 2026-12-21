"""Sample a DVD grating field and write the synth target interchange file."""

from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass
from io import BytesIO
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

from .. import calib, imagedisc, photo


SLOT_SHAPE = (12, 2, 7)
SECTOR_BITS = 38_688
DEFAULT_DIVERSITY_UM = 20.0


def _slot_layout():
    start = np.full(SLOT_SHAPE, -1, dtype=np.int64)
    length = np.zeros(SLOT_SHAPE, dtype=np.int64)
    for row in range(12):
        for frame in range(2):
            if frame == 0:
                first = 13 if row == 0 else 0
                sizes = [13] * ((91 - first) // 13)
            else:
                first = 0
                sizes = [13] * 5 + [12] if row == 11 else [13] * 6 + [3]
            bit = (2 * row + frame) * 1488 + 32 + 16 * first
            for slot, byte_count in enumerate(sizes):
                start[row, frame, slot] = bit
                length[row, frame, slot] = 16 * byte_count
                bit += 16 * byte_count
    start.flags.writeable = length.flags.writeable = False
    return start, length


SLOT_START_BITS, SLOT_LENGTH_BITS = _slot_layout()
_LIVE = SLOT_LENGTH_BITS != 0
_START = SLOT_START_BITS[_LIVE]
_CENTRE = _START + SLOT_LENGTH_BITS[_LIVE] // 2


@dataclass(frozen=True)
class Geometry:
    """The data-side spiral used by imagedisc, with u already shifted by photo L."""

    u: float
    v: float
    bit_nm: float
    correction: Callable | None = None
    geo_path: Path | None = None
    correction_path: Path | None = None
    photo_l: dict | None = None

    @classmethod
    def load(cls, geo, correction):
        path = Path(geo).resolve()
        if path.is_dir():
            path /= "summary.json"
        fit = json.loads(path.read_text(encoding="utf-8"))["fit"]
        if fit.get("media", "dvd") != "dvd":
            raise ValueError("synth targets require DVD geometry")
        loaded = None
        if correction is not None:
            correction = Path(correction).resolve()
            other = imagedisc.correction_other_run(str(correction), fit["u"], fit["v"], str(path))
            if other:
                raise ValueError(f"correction belongs to {other}, not {path.parent.name}")
            loaded = imagedisc.load_correction(correction)
        decision = photo.photo_l(path, media="dvd")
        return cls(photo.shifted_u(fit, decision), fit["v"], fit["bit_nm_assumed"],
                   loaded, path, correction, decision)

    def polar(self, n):
        """Radius in mm and angle in radians, with zero to the right and y up."""
        radius = self.bit_nm * 1e-6 / calib.rate(n, self.u, self.v)
        angle = -calib.theta(n, self.u, self.v)
        if self.correction is not None:
            angle += np.radians(self.correction(radius))
        return radius, angle % math.tau

    def metadata(self):
        return dict(geo=self.geo_path.as_posix() if self.geo_path else None,
                    correction=self.correction_path.as_posix() if self.correction_path else None,
                    photo_l=self.photo_l, u=self.u, v=self.v, bit_nm=self.bit_nm,
                    sector_bits=SECTOR_BITS)


@dataclass(frozen=True)
class SlotField:
    """Grating field values: period in cb, weight in [0, 1], and texture index.

    A zero period (or scalar None) is neutral. A zero jump length is continuous
    phase, None requests the default 20 µm, and positive lengths select their
    own along-track phase bins. Texture index -1 selects synthesis.
    """

    period_cb: float | np.ndarray | None
    weight: float | np.ndarray = 1.0
    phase_jump_um: float | np.ndarray | None = 0.0
    tex: int | np.ndarray = -1


def _values(field, shape):
    period = np.broadcast_to(0 if field.period_cb is None else field.period_cb, shape)
    weight = np.broadcast_to(field.weight, shape)
    jump = np.broadcast_to(DEFAULT_DIVERSITY_UM if field.phase_jump_um is None else field.phase_jump_um, shape)
    tex = np.broadcast_to(field.tex, shape)
    return period, weight, jump, tex


def _phase_offsets(n, bit_nm, length_um, seed):
    """One seeded random phase per absolute along-track bin, stable across chunks."""
    bins = np.floor(n * (bit_nm * 1e-3) / length_um).astype(np.uint64)
    value = bins + np.uint64(seed)
    # SplitMix64 finalizer, keeping the high 53 bits for an exactly representable fraction.
    value = (value ^ (value >> 30)) * np.uint64(0xBF58476D1CE4E5B9)
    value = (value ^ (value >> 27)) * np.uint64(0x94D049BB133111EB)
    return ((value ^ (value >> 31)) >> 11) * (2.0 ** -53)


def _target_chunks(geometry, field, lba0, count, chunk_sectors, seed, texture_count):
    array_field = None if callable(field) else _values(field, (count, *SLOT_SHAPE))
    last_bit, last_freq, last_phase = 0, 0., 0.
    for offset in range(0, count, chunk_sectors):
        size = min(chunk_sectors, count - offset)
        sectors = np.arange(lba0 + offset, lba0 + offset + size, dtype=np.int64)[:, None]
        n = sectors * SECTOR_BITS + _START
        if array_field is None:
            radius, angle = geometry.polar(sectors * SECTOR_BITS + _CENTRE)
            period, weight, jump, tex = _values(field(radius, angle), n.shape)
        else:
            period, weight, jump, tex = (a[offset:offset + size, _LIVE] for a in array_field)
        if not (np.all(np.isfinite(period) & (period >= 0))
                and np.all(np.isfinite(weight) & (weight >= 0) & (weight <= 1))
                and np.all(np.isfinite(jump) & (jump >= 0))):
            raise ValueError("periods and jump lengths must be finite and nonnegative; weights must be in [0, 1]")
        if not (np.issubdtype(tex.dtype, np.integer) and np.all((tex >= -1) & (tex < texture_count))):
            raise ValueError("texture indices must be -1 or index meta.textures")
        with np.errstate(over="ignore", under="ignore"):
            freq = np.divide(1., period, out=np.zeros(n.shape), where=period > 0).astype(np.float32)
        if not np.all(np.isfinite(freq) & ((period == 0) | (freq > 0))):
            raise ValueError("periods must map to finite positive float32 frequencies")
        bits = n.ravel()
        # Integrate the exact float32 frequencies the layout will receive.
        frequencies = freq.ravel().astype(np.float64)
        if offset == 0:
            last_freq = frequencies[0]
        # Extend each slot's frequency to the next slot start, including the
        # intervening sync, parity and fixed data. Modulo the increments first
        # to keep the running sum small over the full disc.
        increments = np.diff(bits, prepend=last_bit) * np.r_[last_freq, frequencies[:-1]]
        carrier = (last_phase + np.cumsum(increments % 1.0)) % 1.0
        last_bit, last_freq, last_phase = bits[-1], frequencies[-1], carrier[-1]
        carrier = carrier.reshape(n.shape)
        diverse = (jump > 0) & (freq > 0)
        carrier[diverse] += _phase_offsets(n[diverse], geometry.bit_nm, jump[diverse], seed)
        phase = (carrier % 1.0).astype(np.float32) % np.float32(1.0)
        output = {}
        for name, values, dtype, empty in (
            ("freq", freq, np.float32, 0), ("phase", np.where(freq > 0, phase, 0), np.float32, 0),
            ("weight", np.where(freq > 0, weight, 0), np.float32, 0), ("tex", tex, np.int16, -1),
        ):
            slots = np.full((size, *SLOT_SHAPE), empty, dtype=dtype)
            slots[:, _LIVE] = values
            output[name] = slots
        yield output


def write_target(path, geometry, field, *, lba0, count, textures=(), design=None, seed=1, chunk_sectors=2048):
    """Write an NPZ atomically and return its path.

    Pass a vectorized function (radius_mm, angle_rad) -> SlotField or a SlotField
    whose arrays broadcast to (count, 12, 2, 7). Unused slots are always neutral.
    Phase integrates from bit 0 using the first slot's frequency up to its start;
    only the requested interval is sampled. Texture overrides take precedence
    over the grating in the consumer. On-disk scratch is bounded by the raw
    target size and working memory scales with chunk_sectors.
    """
    if lba0 < 0 or count <= 0 or count % 16 or chunk_sectors <= 0 or not 0 <= seed < 2**64:
        raise ValueError("need a nonnegative LBA, a positive multiple of 16 sectors, a positive chunk and a uint64 seed")
    textures = list(textures)
    if len(textures) > 32768:
        raise ValueError("texture indices must fit in int16")
    for spec in textures:
        imagedisc.texture_bytes(spec, np.array([0]))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = dict(geometry.metadata(), textures=textures, design=design, phase_seed=seed)
    headers = {"lba0": np.int64(lba0), "count": np.int64(count),
               "meta": np.array(json.dumps(meta, ensure_ascii=False, allow_nan=False))}
    with TemporaryDirectory(prefix=f".{path.stem}-", dir=path.parent) as folder:
        directory = Path(folder)
        files = {}
        with ExitStack() as stack:
            chunks = _target_chunks(geometry, field, lba0, count, chunk_sectors, seed, len(textures))
            for name, values in next(chunks).items():
                stream = stack.enter_context((directory / f"{name}.npy").open("wb"))
                np.lib.format.write_array_header_1_0(stream, dict(
                    descr=np.lib.format.dtype_to_descr(values.dtype), fortran_order=False,
                    shape=(count, *SLOT_SHAPE)))
                stream.flush()  # ndarray.tofile writes directly to the file descriptor
                values.tofile(stream)
                files[name] = stream
            for chunk in chunks:
                for name, values in chunk.items():
                    values.tofile(files[name])
        archive = directory / path.name
        with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=1) as zipped:
            for name, value in headers.items():
                stream = BytesIO()
                np.save(stream, value, allow_pickle=False)
                zipped.writestr(f"{name}.npy", stream.getvalue())
            for name in files:
                zipped.write(directory / f"{name}.npy", f"{name}.npy")
        archive.replace(path)
    return path
