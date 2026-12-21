"""Equivalence tests for vectorized bd.masks, analysis._best_in, and LUT-accelerated efmplus."""

from __future__ import annotations

import cmath
import math

import numpy as np
import pytest

from discprobe import analysis, bd, efmplus
from discprobe.efmplus_tables import MAIN_NEXT, MAIN_WORDS, SUB_NEXT, SUB_WORDS


# ---------------------------------------------------------------------------
# 1. bd.masks scalar LFSR reference and equivalence tests
# ---------------------------------------------------------------------------

def _ref_bd_sector(lba: int) -> np.ndarray:
    """Inline scalar ISO/IEC 30190 LFSR for one sector at LBA."""
    seed = (int(lba) + bd.DATA_START_PSN) >> 5
    reg = 0x8000 | (seed & 0x7FFF)
    out = np.empty(bd.SECTOR_BYTES, dtype=np.uint8)
    for i in range(bd.SECTOR_BYTES):
        out[i] = reg & 0xFF
        for _ in range(8):
            lsb = ((reg >> 15) ^ (reg >> 14) ^ (reg >> 12) ^ (reg >> 3)) & 1
            reg = ((reg << 1) | lsb) & 0xFFFF
    return out


def _assert_bd_matches_scalar(lbas) -> None:
    got = bd.masks(lbas)
    if isinstance(lbas, (np.ndarray, memoryview)):
        values = np.asarray(lbas)
    else:
        values = lbas
    expected_list = [_ref_bd_sector(int(x)) for x in values]
    if not expected_list:
        assert got.shape == (0, bd.SECTOR_BYTES)
        assert got.dtype == np.uint8
        return
    expected = np.stack(expected_list)
    assert got.dtype == np.uint8
    assert got.shape == expected.shape
    assert np.array_equal(got, expected)


def test_bd_masks_empty_and_single():
    for empty in ([], np.empty(0, dtype=np.int64), np.empty(0, dtype=np.uint64)):
        _assert_bd_matches_scalar(empty)

    for single in ([0], [31], [32], [12_219_392], [-1]):
        _assert_bd_matches_scalar(single)


def test_bd_masks_cluster_boundaries_and_duplicates():
    # Contiguous run spanning multiple 32-sector clusters
    run = np.arange(0, 128, dtype=np.int64)
    got = bd.masks(run)
    _assert_bd_matches_scalar(run)
    assert np.array_equal(got[0], got[31])
    assert not np.array_equal(got[31], got[32])

    # Non-contiguous + duplicate LBAs (both <= 64 and > 64 with high duplication)
    mixed = [100, 0, 100, 31, 32, 31, 999_999, 0, 33]
    _assert_bd_matches_scalar(mixed)
    _assert_bd_matches_scalar([0, 32, 0, 64, 31, 63] * 25)

    # > 64 sectors where every sector sits in a distinct cluster (no duplicates)
    distinct = np.arange(0, 100 * 32, 32, dtype=np.int64)
    _assert_bd_matches_scalar(distinct)


def test_bd_masks_negative_and_large_lbas():
    neg_and_zero = [-2_097_153, -1_048_577, -1_048_576, -33, -32, -1, 0, 1, 31, 32]
    _assert_bd_matches_scalar(neg_and_zero)
    _assert_bd_matches_scalar(np.array(neg_and_zero, dtype=np.int64))

    large_signed = np.array([1 << 32, (1 << 40) + 17, 12_219_392, (1 << 62) + 5], dtype=np.int64)
    _assert_bd_matches_scalar(large_signed)

    large_unsigned = np.array([0, 1 << 32, (1 << 63) + 123, (1 << 64) - 10], dtype=np.uint64)
    _assert_bd_matches_scalar(large_unsigned)

    # A Python list near 2**63 must not be inferred as float64 and rounded.
    _assert_bd_matches_scalar([0, (1 << 63) + 32])

    mixed_obj = np.array([-1, 0, (1 << 63) + 7], dtype=object)
    _assert_bd_matches_scalar(mixed_obj)

    # A non-native-endian buffer and masked arrays must still read their backing
    # data the way the scalar base did, instead of raising during conversion.
    big_endian = np.array([0, (1 << 40) + 32, 99], dtype=">u8")
    _assert_bd_matches_scalar(memoryview(big_endian))
    for dtype in (object, np.uint64, np.int64):
        masked = np.ma.array([0, (1 << 40) + 32, 99], mask=[False, True, False], dtype=dtype)
        _assert_bd_matches_scalar(masked)

    with pytest.raises(TypeError):
        bd.masks(np.asarray(0))


def test_bd_masks_random_and_helpers():
    rng = np.random.default_rng(2026)
    lbas = rng.integers(0, 20_000_000, size=180, dtype=np.int64)
    _assert_bd_matches_scalar(lbas)

    for lba in (0, 31, 32, 12345, -1):
        ref = _ref_bd_sector(lba)
        assert np.array_equal(bd.sequence(bd.seed(lba)), ref)
        assert np.array_equal(bd.payload_for(0xA5, [lba])[0], ref ^ np.uint8(0xA5))
        assert np.array_equal(bd.recorded(ref ^ np.uint8(0xB9), lba), np.full(bd.SECTOR_BYTES, 0xB9, dtype=np.uint8))


# ---------------------------------------------------------------------------
# 2. analysis._best_in scalar reference and equivalence tests
# ---------------------------------------------------------------------------

def _ref_coherence(times_s: list[float], freq_hz: float) -> float:
    w = 2.0 * math.pi * freq_hz
    acc = 0j
    for t in times_s:
        acc += cmath.exp(1j * w * t)
    return abs(acc) / len(times_s)


def _ref_best_in(times_s: list[float], f_lo: float, f_hi: float, df: float) -> tuple[float, float]:
    steps = max(2, int((f_hi - f_lo) / df) + 1)
    best_f, best_c = f_lo, -1.0
    for i in range(steps):
        f = f_lo + (f_hi - f_lo) * i / (steps - 1)
        c = _ref_coherence(times_s, f)
        if c > best_c:
            best_f, best_c = f, c
    return best_f, best_c


def test_analysis_best_in_multi_harmonic_and_chunked():
    rng = np.random.default_rng(42)
    true_t = 0.0085  # ~117.647 Hz (~7058.8 rpm)
    revs = np.cumsum(rng.integers(1, 5, size=80))
    times = (revs * true_t + rng.normal(0.0, 6e-5, size=80)).tolist()
    # Inject a couple of outliers
    times[10] += 0.0021
    times[55] -= 0.0017

    # Wide sweep
    f_lo, f_hi, df = 2.5, 333.33, 0.025  # 13,234 steps
    got_f, got_c = analysis._best_in(times, f_lo, f_hi, df)
    ref_f, ref_c = _ref_best_in(times, f_lo, f_hi, df)
    assert got_f == ref_f
    assert got_c == ref_c

    # Narrow refinement sweep
    rf_f, rf_c = analysis._best_in(times, got_f - 0.1, got_f + 0.1, 0.005)
    r_ref_f, r_ref_c = _ref_best_in(times, got_f - 0.1, got_f + 0.1, 0.005)
    assert rf_f == r_ref_f
    assert rf_c == r_ref_c


def test_analysis_best_in_edge_cases_and_large_n():
    with pytest.raises(ZeroDivisionError):
        analysis._best_in([], 10.0, 20.0, 0.1)

    assert analysis.estimate_period([]) is None
    assert analysis.estimate_period([0, 1_000_000, 2_000_000, 3_000_000]) is None
    assert analysis.estimate_period([100] * 10) is None

    # Single sample -> coherence is 1.0 everywhere
    f1, c1 = analysis._best_in([0.1234], 10.0, 50.0, 1.0)
    assert 10.0 <= f1 <= 50.0
    assert c1 == 1.0

    # Degenerate frequency intervals (steps == 2)
    for f_lo, f_hi, df in ((100.0, 100.0, 1.0), (100.0, 80.0, 1.0), (10.0, 10.5, 5.0)):
        got_f, got_c = analysis._best_in([0.0, 0.01, 0.02, 0.05], f_lo, f_hi, df)
        ref_f, ref_c = _ref_best_in([0.0, 0.01, 0.02, 0.05], f_lo, f_hi, df)
        assert got_f == ref_f
        assert got_c == ref_c

    # Large N
    rng = np.random.default_rng(99)
    large_times = (np.cumsum(rng.integers(1, 4, size=2500)) * 0.01 + rng.normal(0.0, 5e-5, size=2500)).tolist()
    got_f, got_c = analysis._best_in(large_times, 95.0, 105.0, 0.1)
    ref_f, ref_c = _ref_best_in(large_times, 95.0, 105.0, 0.1)
    assert got_f == ref_f
    assert got_c == ref_c

    # Scalar summation order matters: numpy and cmath disagree in the last bits here.
    tiny = [i * 0.01 for i in range(8)]
    got_f, got_c = analysis._best_in(tiny, 10.0, 10.0, 1.0)
    ref_f, ref_c = _ref_best_in(tiny, 10.0, 10.0, 1.0)
    assert got_f == ref_f
    assert got_c == ref_c

    # End-to-end estimate_period with and without prior_s
    ns = [int(round(t * 1e9)) for t in large_times[:80]]
    fit1 = analysis.estimate_period(ns)
    fit2 = analysis.estimate_period(ns, prior_s=0.0102)
    assert fit1 is not None and fit2 is not None
    assert fit1.period_s == pytest.approx(0.01, abs=1e-5)
    assert fit2.period_s == pytest.approx(0.01, abs=1e-5)


def test_analysis_best_in_without_numpy(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "numpy", None)
    times = [0.0, 0.01, 0.02, 0.04, 0.05]
    got_f, got_c = analysis._best_in(times, 95.0, 105.0, 0.5)
    ref_f, ref_c = _ref_best_in(times, 95.0, 105.0, 0.5)
    assert got_f == ref_f
    assert got_c == ref_c


# ---------------------------------------------------------------------------
# 3. efmplus bit-by-bit scalar reference and equivalence tests
# ---------------------------------------------------------------------------

class _RefStream:
    def __init__(self, b: efmplus.Boundary, sync: int, primary: bool):
        self.bits: list[int] = []
        self.state = b.state
        self.dsv = b.dsv
        self.land = b.land
        self.primary = primary
        self.zeros = 0
        self.put(sync, 32)
        self.state = 1

    def clone(self) -> "_RefStream":
        s = object.__new__(_RefStream)
        s.bits = list(self.bits)
        s.state = self.state
        s.dsv = self.dsv
        s.land = self.land
        s.primary = self.primary
        s.zeros = self.zeros
        return s

    def put(self, word: int, n: int) -> None:
        for k in range(n - 1, -1, -1):
            t = (word >> k) & 1
            self.bits.append(t)
            if t:
                self.land = not self.land
                self.zeros = 0
            else:
                self.zeros += 1
            self.dsv += 1 if self.land else -1

    def can(self, word: int) -> bool:
        return 2 <= self.zeros + (16 - word.bit_length()) <= 10

    def append(self, word: int, nxt: int) -> None:
        if not self.can(word):
            raise ValueError("EFMPlus word would violate RLL(2,10)")
        self.put(word, 16)
        self.state = nxt


def _ref_replay(bits: list[int], b: efmplus.Boundary) -> tuple[np.ndarray, int, bool]:
    lv = np.empty(len(bits), dtype=np.uint8)
    land = b.land
    dsv = b.dsv
    for i, t in enumerate(bits):
        if t:
            land = not land
        lv[i] = 1 if land else 0
        dsv += 1 if land else -1
    return lv, dsv, land


def _ref_encode_frame(data, category: int, b: efmplus.Boundary) -> tuple[np.ndarray, efmplus.Boundary]:
    if len(data) != efmplus.BYTES_PER_FRAME:
        raise ValueError("a sync frame has 91 bytes")
    grp = 0 if b.state <= 2 else 1
    s1 = _RefStream(b, efmplus.SYNC[grp][0][category], True)
    s2 = _RefStream(b, efmplus.SYNC[grp][1][category], False)

    for raw in data:
        v = int(raw)
        if v <= 87:
            sel = s1 if abs(s1.dsv) <= abs(s2.dsv) else s2
            s1, s2 = sel.clone(), sel.clone()
            idx = v * 4 + sel.state - 1
            s1.append(MAIN_WORDS[idx], MAIN_NEXT[idx])
            s2.append(SUB_WORDS[idx], SUB_NEXT[idx])
            continue

        def two(s: _RefStream) -> bool:
            return s.state in (1, 4) and s.can(MAIN_WORDS[v * 4]) and s.can(MAIN_WORDS[v * 4 + 3])

        c1, c2 = two(s1), two(s2)
        if c1 and c2:
            sel = s1 if abs(s1.dsv) <= abs(s2.dsv) else s2
            s1, s2 = sel.clone(), sel.clone()
            s1.append(MAIN_WORDS[v * 4], MAIN_NEXT[v * 4])
            s2.append(MAIN_WORDS[v * 4 + 3], MAIN_NEXT[v * 4 + 3])
        elif c1 or c2:
            el, other = (s1, s2) if c1 else (s2, s1)
            if abs(el.dsv) < abs(other.dsv) or (abs(el.dsv) == abs(other.dsv) and el is s1):
                s1, s2 = el.clone(), el.clone()
                s1.append(MAIN_WORDS[v * 4], MAIN_NEXT[v * 4])
                s2.append(MAIN_WORDS[v * 4 + 3], MAIN_NEXT[v * 4 + 3])
            else:
                i1, i2 = v * 4 + s1.state - 1, v * 4 + s2.state - 1
                s1.append(MAIN_WORDS[i1], MAIN_NEXT[i1])
                s2.append(MAIN_WORDS[i2], MAIN_NEXT[i2])
        else:
            i1, i2 = v * 4 + s1.state - 1, v * 4 + s2.state - 1
            s1.append(MAIN_WORDS[i1], MAIN_NEXT[i1])
            s2.append(MAIN_WORDS[i2], MAIN_NEXT[i2])

    win = s1 if abs(s1.dsv) <= abs(s2.dsv) else s2
    bits = win.bits
    if not -64 <= win.dsv <= 63:
        alt = list(bits)
        w = efmplus.SYNC[grp][1 if win.primary else 0][category]
        alt[:32] = [(w >> k) & 1 for k in range(31, -1, -1)]
        _, alt_dsv, _ = _ref_replay(alt, b)
        if abs(alt_dsv) < abs(win.dsv):
            bits = alt
    lv, dsv, land = _ref_replay(bits, b)
    return lv, efmplus.Boundary(win.state, dsv, land)


def _assert_efm_frame_eq(data, category: int, b: efmplus.Boundary) -> efmplus.Boundary:
    got_lv, got_b = efmplus.encode_frame(data, category, b)
    ref_lv, ref_b = _ref_encode_frame(data, category, b)
    assert got_lv.dtype == np.uint8
    assert got_lv.shape == (efmplus.BITS_PER_FRAME,)
    assert np.array_equal(got_lv, ref_lv)
    assert got_b == ref_b
    return got_b


def test_efmplus_exhaustive_all_bytes_and_states():
    # Every byte value 0..255 x every starting state 1..4 x both land polarities,
    # plus boundary DSV values (-64, 63, 64, -65) to cover alt-sync reversal and tie-breaking.
    for val in range(256):
        frame = bytes([val] * efmplus.BYTES_PER_FRAME)
        for st in (1, 2, 3, 4):
            _assert_efm_frame_eq(frame, val % 8, efmplus.Boundary(state=st, dsv=0, land=bool(val & 1)))
    for st in (1, 2, 3, 4):
        for dsv in (-65, -64, 0, 63, 64):
            for land in (False, True):
                _assert_efm_frame_eq(bytes([0x92] * efmplus.BYTES_PER_FRAME), 5, efmplus.Boundary(st, dsv, land))
                _assert_efm_frame_eq(bytes([0xA5] * efmplus.BYTES_PER_FRAME), 0, efmplus.Boundary(st, dsv, land))


def test_efmplus_multi_frame_stress_and_input_types():
    rng = np.random.default_rng(1337)
    b = efmplus.Boundary()
    # 0x92 stress sequence followed by mixed 0x00/0xFF/0xA5/random frames across all 13 ROW_SYNC pairs
    frames = [np.full(efmplus.BYTES_PER_FRAME, 0x92, dtype=np.uint8) for _ in range(10)]
    frames.extend(np.full(efmplus.BYTES_PER_FRAME, pat, dtype=np.uint8) for pat in (0x00, 0xFF, 0xA5, 0xB9, 87, 88))
    frames.extend(rng.integers(0, 256, size=efmplus.BYTES_PER_FRAME, dtype=np.uint8) for _ in range(84))

    for i, frame in enumerate(frames):
        cat = efmplus.ROW_SYNC[(i // 2) % 13][i % 2]
        b = _assert_efm_frame_eq(frame, cat, b)

    # Input container types: bytes, bytearray, list[int], list[np.uint8]
    sample = rng.integers(0, 256, size=efmplus.BYTES_PER_FRAME, dtype=np.uint8)
    b0 = efmplus.Boundary(state=3, dsv=-17, land=False)
    ref_lv, ref_b = _ref_encode_frame(sample, 4, b0)
    for container in (sample, sample.tobytes(), bytearray(sample.tobytes()), sample.tolist(), list(sample)):
        lv, nb = efmplus.encode_frame(container, 4, b0)
        assert np.array_equal(lv, ref_lv)
        assert nb == ref_b

    # A float64 ndarray still needs a per-element int() conversion.
    zero_frame = np.zeros(efmplus.BYTES_PER_FRAME, dtype=np.float64)
    ref_lv, ref_b = _ref_encode_frame(zero_frame, 4, b0)
    lv, nb = efmplus.encode_frame(zero_frame, 4, b0)
    assert np.array_equal(lv, ref_lv)
    assert nb == ref_b

    # encode_rows equivalence
    rows = rng.integers(0, 256, size=(15, 182), dtype=np.uint8)
    got_stream, got_end = efmplus.encode_rows(rows, b=b0, first_row=3)
    ref_parts = []
    rb = b0
    for i, row in enumerate(rows):
        cats = efmplus.ROW_SYNC[(3 + i) % 13]
        for half in range(2):
            lv, rb = _ref_encode_frame(row[91 * half:91 * (half + 1)], cats[half], rb)
            ref_parts.append(lv)
    assert np.array_equal(got_stream, np.concatenate(ref_parts))
    assert got_end == rb

    with pytest.raises(ValueError):
        efmplus.encode_frame(b"\x00" * 90, 0, b0)
    with pytest.raises(ValueError):
        efmplus.encode_rows(np.empty((0, 182), dtype=np.uint8))
