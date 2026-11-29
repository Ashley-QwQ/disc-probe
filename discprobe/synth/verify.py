"""Reconstruct and sample single-layer DVD recording frames from an ISO.

The target supplies optical measurement coordinates only. Recording headers,
checksums, parity and channel levels are calculated from the ISO payload.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter
from zipfile import ZipFile

import numpy as np

from .. import dvd
from ..calib import sector_bits
from .drives import BASELINE, FRAME_BITS, FRAME_BYTES, VARIANTS, Encoder


DATA_COLS = 172
DATA_ROWS = 12
RECORD_ROWS = 13
SECTOR_BITS = RECORD_ROWS * 2 * FRAME_BITS
BLOCK_BYTES = dvd.BLOCK_SECTORS * dvd.SECTOR_BYTES
SLOT_SHAPE = (DATA_ROWS, 2, 7)
PERIOD_EDGES = (6, 7, 9, 11, 13, 15, 16, 22)
GATE_SCRIPT = Path("D:/disc-probe-scratch/track-mix/gate_iso.py")


def _gf_multiply(left, right):
    product = 0
    while right:
        if right & 1:
            product ^= left
        left <<= 1
        if left & 256:
            left ^= 0x11D
        right >>= 1
    return product


@lru_cache(maxsize=None)
def _parity_products(symbols):
    # ECMA-267 uses GF(256) with primitive polynomial x^8+x^4+x^3+x^2+1.
    # The divisors for IED, PI and PO have roots alpha^0 through alpha^(n-1).
    polynomial, root = [1], 1
    for _ in range(symbols):
        scaled = [_gf_multiply(factor, root) for factor in polynomial]
        polynomial = [left ^ right for left, right in zip(polynomial + [0], [0] + scaled)]
        root = _gf_multiply(root, 2)
    return np.array([[_gf_multiply(byte, factor) for factor in polynomial[1:]]
                     for byte in range(256)], dtype=np.uint8)


def _parity(data, symbols):
    """Divide rows by the appropriate generator polynomial over GF(256)."""
    products = _parity_products(symbols)
    words = np.pad(data, ((0, 0), (0, symbols)))
    for col in range(data.shape[1]):
        words[:, col + 1:col + 1 + symbols] ^= products[words[:, col]]
    return words[:, -symbols:]


@lru_cache(maxsize=1)
def _edc_table():
    entries = []
    for byte in range(256):
        remainder = byte << 24
        for _ in range(8):
            remainder = ((remainder << 1) & 0xFFFFFFFF) ^ (0x80000011 if remainder >> 31 else 0)
        entries.append(remainder)
    return np.asarray(entries, dtype=np.uint32)


def _edc(data):
    table = _edc_table()
    remainder = np.zeros(len(data), dtype=np.uint32)
    for column in data.T:
        remainder = (remainder << 8) ^ table[(remainder >> 24) ^ column]
    return ((remainder[:, None] >> np.array([24, 16, 8, 0], np.uint32)) & 255).astype(np.uint8)


def recording_rows(payload: bytes, lba: int) -> np.ndarray:
    """Return the 208 PI-protected rows of an ECC block in recording order.

    The profile is single-layer read-only data, with sector info and CPR_MAI
    set to zero as in the existing DVD reference. The ISO supplies P. EDC
    covers the header and P, then only P is XORed to recover channel input Q.
    """
    if (lba < 0 or lba % dvd.BLOCK_SECTORS
            or dvd.DATA_START_PSN + lba + dvd.BLOCK_SECTORS > 1 << 24):
        raise ValueError("expected an aligned single-layer DVD ECC-block LBA")
    if len(payload) != BLOCK_BYTES:
        raise ValueError(f"expected {BLOCK_BYTES} ISO bytes for ECC block at LBA {lba}")

    frame = np.zeros((dvd.BLOCK_SECTORS, DATA_ROWS * DATA_COLS), dtype=np.uint8)
    psn = np.arange(lba + dvd.DATA_START_PSN, lba + dvd.DATA_START_PSN + dvd.BLOCK_SECTORS)
    frame[:, 1:4] = (psn[:, None] >> [16, 8, 0]) & 255
    frame[:, 4:6] = _parity(frame[:, :4], 2)
    frame[:, 12:-4] = np.frombuffer(payload, dtype=np.uint8).reshape(dvd.BLOCK_SECTORS, -1)
    frame[:, -4:] = _edc(frame[:, :-4])
    frame[:, 12:-4] ^= dvd.MASKS[dvd.preset_index(lba)]

    po = _parity(frame.reshape(-1, DATA_COLS).T, 16).T
    columns = np.concatenate((frame.reshape(-1, DATA_ROWS, DATA_COLS), po[:, None]), axis=1)
    columns = columns.reshape(-1, DATA_COLS)
    return np.concatenate((columns, _parity(columns, 10)), axis=1)


def user_bit_offset(index: int) -> int:
    """Sector-relative channel-bit offset of the start of one user byte."""
    if not 0 <= index < dvd.SECTOR_BYTES:
        raise ValueError("expected a DVD user byte index from 0 to 2047")
    row, col = divmod(index + 12, DATA_COLS)
    half, byte = divmod(col, FRAME_BYTES)
    return (2 * row + half) * FRAME_BITS + 32 + 16 * byte


def _slots():
    starts = np.zeros(SLOT_SHAPE, dtype=np.int16)
    lengths = np.zeros_like(starts)
    for row in range(DATA_ROWS):
        for half in range(2):
            start = 13 if row == half == 0 else 0
            end = FRAME_BYTES if half == 0 else DATA_COLS - FRAME_BYTES - (4 if row == 11 else 0)
            for slot, byte in enumerate(range(start, end, 13)):
                starts[row, half, slot] = 32 + 16 * byte
                lengths[row, half, slot] = 16 * min(13, end - byte)
    return starts, lengths


SLOT_STARTS, SLOT_LENGTHS = _slots()
DATA_FRAME_MASK = np.tile(np.arange(RECORD_ROWS * 2) < DATA_ROWS * 2, dvd.BLOCK_SECTORS)
SLOT_BIT_MASK = np.zeros((DATA_ROWS, 2, FRAME_BITS), dtype=bool)
for _index in np.ndindex(SLOT_SHAPE):
    _start = SLOT_STARTS[_index]
    SLOT_BIT_MASK[_index[:2] + (slice(_start, _start + SLOT_LENGTHS[_index]),)] = True


@dataclass(frozen=True)
class Target:
    path: Path
    lba0: int
    count: int
    meta: dict
    has_tex: bool

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as archive:
            lba0, count = (archive[key].item() for key in ("lba0", "count"))
            meta = json.loads(archive["meta"].item())
            has_tex = "tex" in archive.files
        if (not isinstance(lba0, int) or not isinstance(count, int) or min(lba0, count) < 0
                or not count or lba0 % dvd.BLOCK_SECTORS or count % dvd.BLOCK_SECTORS):
            raise ValueError("target LBA and positive sector count must be ECC-block aligned")
        if not isinstance(meta, dict):
            raise ValueError("target meta must be a JSON object")
        return cls(Path(path), lba0, count, meta, has_tex)

    @contextmanager
    def arrays(self, keys):
        """Stream the NPZ members so an outer-rim target need not fit in RAM."""
        with ExitStack() as stack:
            archive = stack.enter_context(ZipFile(self.path))
            streams = {}
            for key in keys:
                stream = stack.enter_context(archive.open(f"{key}.npy"))
                version = np.lib.format.read_magic(stream)
                if version == (1, 0):
                    shape, fortran, dtype = np.lib.format.read_array_header_1_0(stream)
                elif version == (2, 0):
                    shape, fortran, dtype = np.lib.format.read_array_header_2_0(stream)
                else:
                    raise ValueError(f"unsupported NPY format {version} for {key}")
                expected = ("i", 2) if key == "tex" else ("f", 4)
                if (shape != (self.count, *SLOT_SHAPE) or fortran
                        or (dtype.kind, dtype.itemsize) != expected):
                    raise ValueError(f"invalid target shape, layout or dtype for {key}")
                streams[key] = stream, dtype, stream.tell()
            yield streams

    def read(self, arrays, lba, count):
        result = {}
        for key, (stream, dtype, start) in arrays.items():
            sector_size = dtype.itemsize * int(np.prod(SLOT_SHAPE))
            stream.seek(start + sector_size * (lba - self.lba0))
            raw = stream.read(sector_size * count)
            result[key] = np.frombuffer(raw, dtype=dtype).reshape(count, *SLOT_SHAPE)
        return result


def _active(target):
    return (target["freq"] > 0) & (target["weight"] > 0) & (SLOT_LENGTHS > 0)


def sample_lbas(candidates, count):
    if count < 1 or not len(candidates):
        raise ValueError("sampling needs at least one eligible ECC block")
    indices = np.linspace(0, len(candidates) - 1, min(count, len(candidates)), dtype=np.int64)
    return np.asarray(candidates)[indices].tolist()


def target_blocks(target, bounds):
    """Find sample candidates in the design instead of sampling blank annuli."""
    start, end = bounds
    selected = []
    with target.arrays(("freq", "weight")) as streams:
        for lba in range(start, end, 2048):
            count = min(2048, end - lba)
            active = _active(target.read(streams, lba, count))
            block_active = active.reshape(-1, dvd.BLOCK_SECTORS * int(np.prod(SLOT_SHAPE))).any(axis=1)
            selected.extend((lba + dvd.BLOCK_SECTORS * np.flatnonzero(block_active)).tolist())
    return selected


def _validate_slots(target):
    freq, phase, weight = (target[key] for key in ("freq", "phase", "weight"))
    for name, values, lo, hi in (("freq", freq, 0, .5), ("phase", phase, 0, 1), ("weight", weight, 0, 1)):
        if not (np.isfinite(values) & (lo <= values) & (values <= hi)).all():
            raise ValueError(f"out-of-range {name} in sampled target block")
    if (phase >= 1).any() or ((freq > 0) & (weight > 0) & (SLOT_LENGTHS == 0)).any():
        raise ValueError("phase must be below one and unused slots must be inactive")


@dataclass(frozen=True)
class SlotMeasurements:
    frame: np.ndarray
    bits: np.ndarray
    mask: np.ndarray
    phase_vector: np.ndarray
    weights: np.ndarray
    groups: dict

    @classmethod
    def prepare(cls, target):
        _validate_slots(target)
        index = np.nonzero(_active(target))
        sector, row, half, _ = index
        frame = (sector * DATA_ROWS + row) * 2 + half
        count = SLOT_LENGTHS[index[1:]]
        offsets = np.arange(SLOT_LENGTHS.max())
        bits = SLOT_STARTS[index[1:]][:, None] + offsets
        mask = offsets < count[:, None]
        # Padding at the short tail may run past the frame. It has zero weight.
        bits = np.where(mask, bits, 0)
        freq = target["freq"][index]
        phase = target["phase"][index]
        phase_vector = np.exp(2j * np.pi * (phase[:, None] + freq[:, None] * offsets)) * mask
        weights = target["weight"][index] * count
        control = (target["tex"][index] >= 0) if "tex" in target else np.zeros_like(freq, dtype=bool)
        period = np.reciprocal(freq, dtype=np.float64)
        # A float32 reciprocal of an exact edge such as 1/15 can land just below it.
        for edge in PERIOD_EDGES:
            period[np.isclose(period, edge, atol=2e-6, rtol=0)] = edge
        groups = {}
        for category, valid in (("synth", ~control), ("control", control)):
            groups[f"{category}:all"] = valid
            groups[f"{category}:7–15"] = valid & (7 <= period) & (period <= 15)
            for lo, hi in zip(PERIOD_EDGES[:-1], PERIOD_EDGES[1:]):
                upper = period <= hi if hi == PERIOD_EDGES[-1] else period < hi
                groups[f"{category}:[{lo},{hi}{']' if hi == PERIOD_EDGES[-1] else ')'}"] = (
                    valid & (lo <= period) & upper)
        return cls(frame, bits, mask, phase_vector, weights, groups)

    def amplitudes(self, levels):
        waveform = levels[self.frame[:, None], self.bits]
        weight_per_bit = self.weights / self.mask.sum(axis=1)
        projections = (waveform * self.phase_vector).sum(axis=1) * weight_per_bit
        for label, slots in self.groups.items():
            frames = self.frame[slots]
            totals = np.bincount(frames, weights=self.weights[slots], minlength=len(levels))
            real = np.bincount(frames, weights=projections.real[slots], minlength=len(levels))
            imag = np.bincount(frames, weights=projections.imag[slots], minlength=len(levels))
            relevant = totals > 0
            yield label, np.hypot(real[relevant], imag[relevant]) / totals[relevant]

    def bit_mask(self, group):
        mask = np.zeros((dvd.BLOCK_SECTORS * DATA_ROWS * 2, FRAME_BITS), dtype=bool)
        slots = self.groups[group]
        frames, bits = np.broadcast_arrays(self.frame[slots, None], self.bits[slots])
        valid = self.mask[slots]
        mask[frames[valid], bits[valid]] = True
        return mask


def _quantiles(values):
    result = {"n": len(values)}
    if len(values):
        result.update(zip(("min", "p05", "p25", "p50", "p75", "p95", "max"),
                          np.percentile(values, [0, 5, 25, 50, 75, 95, 100]).tolist()))
    return result


def _amplitude_summary(groups):
    result = {}
    for name, chunks in groups.items():
        raw = np.concatenate(chunks)
        result[name] = {"raw": _quantiles(raw), "relative_to_2_over_pi": _quantiles(raw * (np.pi / 2))}
    return result


def _agree(first, second, mask):
    same = first == second
    identical = np.all(same | ~mask, axis=1)
    inverted = np.all(~same | ~mask, axis=1)
    return identical, inverted


def _run_lengths(levels):
    bits = levels.ravel()
    edges = np.flatnonzero(bits[1:] != bits[:-1])
    # Both boundary runs may continue into sectors absent from this sample.
    return Counter(np.diff(edges).tolist())


def _peak_line(levels, mask):
    nfft = 8192
    low, high = int(np.ceil(nfft / 22)), int(np.floor(nfft / 6))
    spectrum = np.abs(np.fft.rfft(levels * mask, n=nfft, axis=1)[:, low:high + 1])
    peak = np.argmax(spectrum, axis=1)
    return nfft / (peak + low), spectrum[np.arange(len(peak)), peak] / mask.sum(axis=1)


def _add_peaks(groups, levels, mask):
    if not len(levels):
        return
    period, raw = _peak_line(levels, mask)
    for lo, hi in zip(PERIOD_EDGES[:-1], PERIOD_EDGES[1:]):
        groups[f"peak:[{lo},{hi})"].append(raw[(lo <= period) & (period < hi)])
    groups["peak:all"].append(raw)


def load_encoder():
    """Use the shared ECMA-267 table provider supplied by synth-dict."""
    from .ecma267 import load_tables

    tables = load_tables()
    return Encoder(tables.main_words, tables.main_next, tables.substitute_words, tables.substitute_next,
                   tables.sync_words.swapaxes(0, 1))


def _block(file, lba):
    file.seek(lba * dvd.SECTOR_BYTES)
    return recording_rows(file.read(BLOCK_BYTES), lba)


def _size_in_sectors(path):
    size = Path(path).stat().st_size
    if size == 0 or size % BLOCK_BYTES:
        raise ValueError("expected a whole number of DVD ECC blocks in the ISO")
    return size // dvd.SECTOR_BYTES


def _bounds(bounds, start, end):
    low, high = bounds if bounds is not None else (start, end)
    if not start <= low < high <= end or low % dvd.BLOCK_SECTORS or high % dvd.BLOCK_SECTORS:
        raise ValueError(f"expected ECC-aligned LBA bounds within [{start}, {end}]")
    return low, high


def verify(iso, target_file, encoder, blocks=200, lba_bounds=None):
    start_time = perf_counter()
    target = Target.load(target_file)
    sectors = _size_in_sectors(iso)
    if target.lba0 + target.count > sectors:
        raise ValueError("target extends past the end of the ISO")
    bounds = _bounds(lba_bounds, target.lba0, target.lba0 + target.count)
    candidates = target_blocks(target, bounds)
    lbas = sample_lbas(candidates, blocks)
    policies = (BASELINE, *VARIANTS)
    metrics = {policy.name: defaultdict(list) for policy in policies}
    peaks = {group: defaultdict(list) for group in ("synth", "control")}
    runs = {policy.name: Counter() for policy in policies}
    pairs = defaultdict(Counter)
    failures = defaultdict(list)
    keys = ("freq", "phase", "weight", "tex") if target.has_tex else ("freq", "phase", "weight")
    frame_count = 0

    with Path(iso).open("rb") as source, target.arrays(keys) as streams:
        for lba in lbas:
            rows = _block(source, lba)
            slots = SlotMeasurements.prepare(target.read(streams, lba, dvd.BLOCK_SECTORS))
            designed = slots.bit_mask("synth:all")
            designed_frames = designed.any(axis=1)
            frame_count += int(designed_frames.sum())
            waves = {}
            for policy in policies:
                levels, ends, _ = encoder.encode_rows(rows, policy)
                runs[policy.name].update(_run_lengths(levels))
                stats = metrics[policy.name]
                stats["counter_abs_dsv"].append(np.abs(ends))
                physical = policy.initial.dsv + np.cumsum(levels.sum(axis=1))
                stats["physical_abs_dsv"].append(np.abs(physical))
                levels = levels[DATA_FRAME_MASK]
                waves[policy.name] = levels[designed_frames]
                for label, amplitude in slots.amplitudes(levels):
                    stats[label].append(amplitude)
                if policy == BASELINE:
                    control = slots.bit_mask("control:all")
                    for group, mask in (("synth", designed), ("control", control)):
                        selected = mask.any(axis=1)
                        _add_peaks(peaks[group], levels[selected], mask[selected])

            mask = designed[designed_frames]
            for first, second in combinations(waves, 2):
                key = f"{first}/{second}"
                for scope, selected in (("whole_frame", np.ones_like(mask)), ("design_slots", mask)):
                    same, inverse = _agree(waves[first], waves[second], selected)
                    count = pairs[key]
                    count[scope + "_same"] += int(same.sum())
                    count[scope + "_inverse"] += int(inverse.sum())
                    count[scope + "_different"] += int((~same & ~inverse).sum())
                    example_key = f"{key}/{scope}"
                    available = 4 - len(failures[example_key])
                    for frame in np.flatnonzero(designed_frames)[~same & ~inverse][:available]:
                        sector, within = divmod(int(frame), DATA_ROWS * 2)
                        failures[example_key].append([lba + sector, within])

    report = {}
    for policy in policies:
        stats = metrics[policy.name]
        report[policy.name] = {
            "counter_abs_dsv": _quantiles(np.concatenate(stats.pop("counter_abs_dsv"))),
            "physical_abs_dsv": _quantiles(np.concatenate(stats.pop("physical_abs_dsv"))),
            "run_histogram_cb": dict(sorted(runs[policy.name].items())),
            "coherent_amplitude": _amplitude_summary(stats),
        }
    mid = report[BASELINE.name]["coherent_amplitude"]["synth:7–15"]["relative_to_2_over_pi"]
    return {
        "iso": str(iso), "iso_sectors": sectors, "target": str(target_file), "target_meta": target.meta,
        "eligible_ecc_blocks": len(candidates), "sample_lbas": lbas,
        "design_frames": frame_count,
        "sector_bits": SECTOR_BITS, "imagedisc_sector_bits": sector_bits("dvd")[0],
        "drives": report, "pairwise": pairs,
        "mismatch_examples_lba_frame": {key: rows for key, rows in failures.items() if rows},
        "design_frames_peak_line": {group: _amplitude_summary(stats) for group, stats in peaks.items()},
        "acceptance": {
            "whole_frame_equivalence": bool(frame_count) and all(not p["whole_frame_different"] for p in pairs.values()),
            "design_slot_equivalence": bool(frame_count) and all(not p["design_slots_different"] for p in pairs.values()),
            "amplitude_7_to_15": mid.get("p50", 0) >= .95,
        },
        "elapsed_seconds": perf_counter() - start_time,
    }


def baseline(iso, encoder, blocks=200, lba_bounds=None):
    """Largest spectral line per frame on the same user-byte slot mask."""
    start_time = perf_counter()
    start, end = _bounds(lba_bounds, 0, _size_in_sectors(iso))
    lbas = sample_lbas(range(start, end, dvd.BLOCK_SECTORS), blocks)
    mask = np.tile(SLOT_BIT_MASK.reshape(-1, FRAME_BITS), (dvd.BLOCK_SECTORS, 1))
    groups = defaultdict(list)
    with Path(iso).open("rb") as source:
        for lba in lbas:
            levels, _, _ = encoder.encode_rows(_block(source, lba))
            _add_peaks(groups, levels[DATA_FRAME_MASK], mask)
    return {"iso": str(iso), "sample_lbas": lbas, "peak_line": _amplitude_summary(groups),
            "elapsed_seconds": perf_counter() - start_time}


def channel_gate(iso, radii):
    command = [sys.executable, str(GATE_SCRIPT), str(Path(iso).resolve()), *(str(r) for r in radii), "600"]
    start_time = perf_counter()
    process = subprocess.run(command, capture_output=True, text=True)
    match = re.search(r"; failing (\d+)\b", process.stdout)
    return {"command": command, "exit_code": process.returncode,
            "failing_blocks": int(match[1]) if match else None,
            "passed": process.returncode == 0 and match is not None and int(match[1]) == 0,
            "stdout": process.stdout, "stderr": process.stderr, "elapsed_seconds": perf_counter() - start_time}


def main(argv=None):
    parser = argparse.ArgumentParser(description="独立验收 DVD 光栅 ISO / Verify DVD grating ISO")
    parser.add_argument("iso", type=Path)
    parser.add_argument("target", type=Path, nargs="?", help="目标 NPZ / Target NPZ")
    parser.add_argument("--blocks", type=int, default=200, help="抽样 ECC 块数 / ECC block samples")
    parser.add_argument("--lba", type=int, nargs=2, metavar=("START", "END"),
                        help="ECC 对齐范围，末端不含 / ECC-aligned range, end exclusive")
    parser.add_argument("--baseline", type=Path, help="纹理库盘 ISO / Texture-library ISO")
    parser.add_argument("--baseline-lba", type=int, nargs=2, metavar=("START", "END"))
    parser.add_argument("--gate", type=float, nargs=2, metavar=("R0", "R1"), help="通道门槛半径 / Gate radii (mm)")
    parser.add_argument("--output", type=Path, help="JSON 报告 / JSON report")
    args = parser.parse_args(argv)
    try:
        encoder = load_encoder()
        if args.target:
            result = verify(args.iso, args.target, encoder, args.blocks, args.lba)
        else:
            result = baseline(args.iso, encoder, args.blocks, args.lba)
        if args.baseline:
            result["texture_library_baseline"] = baseline(args.baseline, encoder, args.blocks, args.baseline_lba)
        if args.gate:
            result["channel_gate"] = channel_gate(args.iso, args.gate)
    except (OSError, ValueError, ImportError, KeyError) as error:
        parser.exit(2, f"验收中止 / Verification stopped: {error}\n")
    document = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(document, encoding="utf-8")
    else:
        print(document, end="")


if __name__ == "__main__":
    main()
