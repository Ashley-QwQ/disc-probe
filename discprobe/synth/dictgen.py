"""Generate a DVD synthesis dictionary with exact, RDS-bounded Viterbi search."""

import argparse
import json
import operator
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from typing import NamedTuple

import numpy as np

from .ecma267 import (
    MIN_BYTE, START, WORD_BITS, decision_free, load_tables, modulation_boundaries, resync,
)

RDS_LIMIT = 24
FULL_DSV = (0, -2, 2, -4, 4, -8, 8)
MAX_DRIFT = 1 / 64
FILLER_COUNT = 64
FILLER_CANDIDATES = 4096


class Segment(NamedTuple):
    codes: np.ndarray
    amplitude: float


def word_levels(word: int, size: int = WORD_BITS, polarity: int = 1) -> np.ndarray:
    """NRZI levels in reading order, with the given level before the first bit."""
    bits = (word >> np.arange(size - 1, -1, -1, dtype=np.uint32)) & 1
    return polarity * (1 - 2 * (np.cumsum(bits, dtype=np.int16) % 2))


def segment_levels(codes, start=START, polarity=1):
    """Return the decision-free levels and end boundary of a segment."""
    tables = load_tables()
    levels = np.empty(WORD_BITS * len(codes), dtype=np.int8)
    for offset, value in enumerate(codes):
        word = decision_free(tables, start, int(value))
        if word is None:
            raise ValueError(f"byte {value:#04x} at offset {offset} is ambiguous or illegal from {start}")
        start = word.end
        levels[offset * WORD_BITS:(offset + 1) * WORD_BITS] = word_levels(word.bits, polarity=polarity)
        polarity = int(levels[(offset + 1) * WORD_BITS - 1])
    return levels, start


class SegmentSolver:
    """Longest path on a layered graph of (modulation boundary, polarity, RDS).

    Edges represent individual bytes. Illegal joins, ambiguous bytes and words
    crossing the bit-level RDS limit are absent. Future scores depend only on
    the destination node, so each layer retains its best path to each node.
    """

    def __init__(self, *, rds_limit: int = RDS_LIMIT):
        rds_limit = operator.index(rds_limit)
        if not 1 <= rds_limit <= 127:
            raise ValueError("RDS limit must be in 1..127")
        tables = load_tables()
        boundaries = modulation_boundaries(tables)
        self._boundaries = {boundary: index for index, boundary in enumerate(boundaries)}
        self._rds = np.arange(-2 * (rds_limit // 2), rds_limit + 1, 2)
        self._size = len(boundaries) * 2 * self._rds.size

        pattern_ids = {}
        patterns = []
        transitions = []
        for source in boundaries:
            for byte in range(MIN_BYTE, 256):
                word = decision_free(tables, source, byte)
                if word is None:
                    continue
                for polarity in (1, -1):
                    key = (word.bits, polarity)
                    if key not in pattern_ids:
                        pattern_ids[key] = len(patterns)
                        patterns.append(word_levels(word.bits, polarity=polarity))
                    transitions.append((source, word.end, polarity, byte, pattern_ids[key]))

        self._levels = np.asarray(patterns, dtype=np.float64)
        cumulative = self._levels.cumsum(axis=1, dtype=np.int16)
        minimum = cumulative.min(axis=1)
        maximum = cumulative.max(axis=1)
        net = cumulative[:, -1]
        edges = []
        for source, dest, polarity, byte, pattern in transitions:
            allowed = self._rds[(self._rds + minimum[pattern] >= -rds_limit)
                                & (self._rds + maximum[pattern] <= rds_limit)]
            dest_polarity = int(self._levels[pattern, -1])
            edges.extend((self._node(dest, dest_polarity, rds + net[pattern]),
                          self._node(source, polarity, rds), pattern, byte) for rds in allowed)

        # Equal destinations are consecutive for a vectorized max reduction.
        packed = np.asarray(sorted(edges, key=lambda edge: edge[0]), dtype=np.intp).T.copy()
        dest, self._source, self._pattern, self._byte = packed
        self._dest, self._offsets = np.unique(dest, return_index=True)
        self._end_offsets = np.r_[self._offsets[1:], dest.size]
        self._dest_index = {int(node): index for index, node in enumerate(self._dest)}

    def _node(self, boundary: tuple[int, int], polarity: int, rds: int) -> int:
        return (2 * self._boundaries[boundary] + (polarity == -1)) * self._rds.size + (rds - self._rds[0]) // 2

    def solve(self, weights, dsv=(0,), *, start=START, end=START, polarity: int = 1) -> tuple[Segment, ...]:
        """Maximize the signed projection onto byte-aligned channel-bit weights.

        An end of None allows any modulation boundary. Both final polarities
        are eligible. One solution is returned per requested net DSV, in order.
        """
        weights = np.asarray(weights, dtype=np.float64)
        return self._solve_prefixes(weights, dsv, ((weights.size // WORD_BITS, end),), start, polarity)[0]

    def _solve_prefixes(self, weights, dsv, slots, start, polarity):
        """Reuse the forward pass for slots whose weights share a prefix."""
        if weights.ndim != 1 or not weights.size or weights.size % WORD_BITS or not np.isfinite(weights).all():
            raise ValueError("weights must be a finite, nonempty byte-aligned vector")
        if polarity not in (1, -1) or start not in self._boundaries:
            raise ValueError("invalid modulation boundary or polarity")
        dsv = tuple(operator.index(value) for value in dsv)
        if not dsv or any(value not in self._rds for value in dsv):
            raise ValueError("net DSV must be even and within the RDS limit")

        word_scores = weights.reshape(-1, WORD_BITS) @ self._levels.T
        scores = np.full((len(word_scores) + 1, self._size), -np.inf)
        scores[0, self._node(start, polarity, 0)] = 0
        candidate = np.empty(self._source.size)
        rewards = np.empty_like(candidate)
        for index, values in enumerate(word_scores):
            # Indices were validated by construction, so take can fill the
            # work buffers directly without copying out through a bounds check.
            np.take(scores[index], self._source, out=candidate, mode="clip")
            np.take(values, self._pattern, out=rewards, mode="clip")
            candidate += rewards
            scores[index + 1, self._dest] = np.maximum.reduceat(candidate, self._offsets)

        return [self._trace(scores, word_scores, dsv, length, end,
                            np.abs(weights[:length * WORD_BITS]).sum()) for length, end in slots]

    def _trace(self, scores, word_scores, dsv, length, end, normalization):
        if end is not None and end not in self._boundaries:
            raise ValueError("invalid terminal modulation boundary")
        results = []
        ends = self._boundaries if end is None else (end,)
        for requested_dsv in dsv:
            nodes = [self._node(boundary, sign, requested_dsv) for boundary in ends for sign in (1, -1)]
            node = max(nodes, key=scores[length].__getitem__)
            score = scores[length, node]
            if not np.isfinite(score):
                raise ValueError(f"no {length}-byte segment with net DSV {requested_dsv}")
            codes = np.empty(length, dtype=np.uint8)
            for index in range(length - 1, -1, -1):
                group = self._dest_index[node]
                group_start, group_end = self._offsets[group], self._end_offsets[group]
                sources = self._source[group_start:group_end]
                patterns = self._pattern[group_start:group_end]
                choice = group_start + np.argmax(scores[index, sources] + word_scores[index, patterns])
                codes[index] = self._byte[choice]
                node = self._source[choice]
            results.append(Segment(codes, float(score / normalization) if normalization else 0.0))
        return tuple(results)


def target_weights(length: int, freq: float, phase: float) -> np.ndarray:
    return np.cos(2 * np.pi * (phase + freq * np.arange(length * WORD_BITS)))


def frequency_grid(count: int | None = None) -> np.ndarray:
    """Geometric grid in cycles per channel bit, from 1/22 through 1/6."""
    low, high = 1 / 22, 1 / 6
    if count is not None:
        if count < 2:
            raise ValueError("at least two frequencies are required")
        return np.geomspace(low, high, count, dtype=np.float32)

    # Use all 208 bits for a conservative drift bound and check stored values.
    max_gap = MAX_DRIFT / (WORD_BITS * 13)
    count = 1 + int(np.ceil(np.log(low / high) / np.log1p(-max_gap / high)))
    while True:
        grid = np.geomspace(low, high, count, dtype=np.float32)
        if np.diff(grid.astype(np.float64)).max() <= max_gap:
            return grid
        count += 1


def _filler(solver, length, start, end):
    """Choose a balanced filler with low peak spectral amplitude in the design band."""
    rng = np.random.default_rng(267 + length)
    freq = np.linspace(1 / 22, 1 / 6, 4 * length * WORD_BITS)
    waves = np.exp(-2j * np.pi * freq[:, None] * np.arange(length * WORD_BITS))
    best_peak = np.inf
    for _ in range(24):
        segment, = solver.solve(rng.normal(size=length * WORD_BITS), start=start, end=end)
        levels, _ = segment_levels(segment.codes, start)
        peak = np.abs(waves @ levels).max()
        if peak < best_peak:
            best_peak = peak
            best = segment.codes
    return best


def _filler_set(solver, length, end):
    """Screen distinct balanced waveforms for low spectral peaks in 6–22 cb."""
    rng = np.random.default_rng(26700 + length)
    candidates = {}
    for _ in range(FILLER_CANDIDATES):
        segment, = solver.solve(rng.normal(size=length * WORD_BITS), end=end)
        levels, _ = segment_levels(segment.codes)
        candidates.setdefault(levels.tobytes(), (segment.codes, levels))

    codes, levels = (np.asarray(items) for items in zip(*candidates.values()))
    freq = np.linspace(1 / 22, 1 / 6, 2049)
    waves = np.exp(-2j * np.pi * np.arange(length * WORD_BITS)[:, None] * freq)
    peaks = np.empty(len(levels))
    for first in range(0, len(levels), 256):
        batch = slice(first, first + 256)
        peaks[batch] = np.abs(levels[batch] @ waves).max(axis=1)

    # With a uniform choice of filler, each incoming polarity has equal odds
    # of being preserved or flipped at the next slot.
    order = np.argsort(peaks, kind="stable")
    keep = order[levels[order, -1] == 1][:FILLER_COUNT // 2]
    flip = order[levels[order, -1] == -1][:FILLER_COUNT // 2]
    if keep.size + flip.size != FILLER_COUNT:
        raise ValueError(f"too few distinct {length}-byte filler waveforms")
    return codes[np.r_[keep, flip]]


def add_filler_sets(payload):
    """Add the three filler banks to a dictionary without recomputing its segments."""
    started = perf_counter()
    meta = json.loads(payload["meta"].item())
    solver = SegmentSolver()
    sets = {f"filler_set{length}": _filler_set(solver, length, end)
            for length, end in ((13, START), (3, None), (12, None))}
    meta["filler_sets"] = {
        "count_per_length": FILLER_COUNT,
        "candidates_per_length": FILLER_CANDIDATES,
        "screen_period_cb": [6, 22],
        "screen_frequency_count": 2049,
        "generation_seconds": perf_counter() - started,
    }
    payload.update(sets, meta=np.array(json.dumps(meta)))


def generate_dictionary(freq, nphase, dsv, *, progress=None):
    """Build the NPZ payload for the supplied grid of frequencies and phases."""
    started = perf_counter()
    freq = np.asarray(freq, dtype=np.float32)
    nphase = operator.index(nphase)
    dsv = tuple(operator.index(value) for value in dsv)
    if freq.ndim != 1 or not freq.size or not np.isfinite(freq).all() or np.any(freq <= 0) or np.any(np.diff(freq) <= 0):
        raise ValueError("frequencies must be positive and strictly increasing")
    if nphase < 1 or 0 not in dsv or len(set(dsv)) != len(dsv):
        raise ValueError("need a positive phase count and distinct net DSV values including zero")
    if any(value % 2 or abs(value) > RDS_LIMIT for value in dsv):
        raise ValueError("net DSV must be even and within the RDS limit")
    dsv = np.array(dsv, dtype=np.int8)
    solver = SegmentSolver()
    tables = load_tables()
    resync_byte, resync_state = resync(tables)
    groups = {START: [("seg13", 13, START), ("tail3", 3, None), ("tail12", 12, None)]}
    if resync_state != START:
        groups[resync_state] = [("seg13r", 13, START)]

    shape = (len(freq), nphase, len(dsv))
    payload = {"resync_byte": np.uint8(resync_byte), "resync_state": np.array(resync_state, dtype=np.uint8)}
    for start, slots in groups.items():
        for name, length, end in slots:
            payload.update({f"{name}_freq": freq, f"{name}_nphase": np.int64(nphase),
                            f"{name}_codes": np.empty((*shape, length), dtype=np.uint8),
                            f"{name}_amp": np.empty(shape, dtype=np.float32), f"{name}_dsv": dsv,
                            f"filler_{name}": _filler(solver, length, start, end)})
        prefixes = [(length, end) for _, length, end in slots]
        longest = max(length for length, _ in prefixes)
        for f_index, frequency in enumerate(freq):
            for p_index in range(nphase):
                weights = target_weights(longest, float(frequency), p_index / nphase)
                results = solver._solve_prefixes(weights, dsv, prefixes, start, 1)
                for (name, _, _), segments in zip(slots, results):
                    codes, amps = payload[f"{name}_codes"], payload[f"{name}_amp"]
                    for d_index, segment in enumerate(segments):
                        codes[f_index, p_index, d_index] = segment.codes
                        amps[f_index, p_index, d_index] = segment.amplitude
            if progress is not None and ((f_index + 1) % 32 == 0 or f_index + 1 == len(freq)):
                progress(",".join(name for name, _, _ in slots), f_index + 1, len(freq))

    payload["filler_codes"] = payload["filler_seg13"]
    payload["meta"] = np.array(json.dumps({
        "format_version": 1,
        "table_source": tables.source,
        "nphase": nphase,
        "frequency_count": len(freq),
        "dsv": dsv.tolist(),
        "rds_limit": RDS_LIMIT,
        "start_polarity": 1,
        "max_seg13_phase_drift_turns": float(np.diff(freq.astype(np.float64)).max(initial=0) * 13 * WORD_BITS),
        "amplitude": "sum(level * cos) / sum(abs(cos)) at the stored frequency and phase",
        "efmplus_comparison": "not run",
        "generation_seconds": perf_counter() - started,
    }))
    return payload


def save_dictionary(output, payload):
    """Publish a complete NPZ in one rename so consumers can open it immediately."""
    output = Path(output)
    temporary = None
    try:
        with NamedTemporaryFile(dir=output.parent, suffix=".npz", delete=False) as handle:
            temporary = Path(handle.name)
            np.savez_compressed(handle, **payload)
        os.replace(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="destination .npz")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="coarse 16-phase dictionary for integration")
    mode.add_argument("--add-fillers", action="store_true", help="add filler banks to an existing dictionary")
    parser.add_argument("--frequencies", type=int, help="override frequency count for experiments")
    args = parser.parse_args()
    if args.add_fillers:
        if args.frequencies is not None:
            parser.error("--frequencies requires generating a new dictionary")
        with np.load(args.output, allow_pickle=False) as archive:
            payload = dict(archive)
    else:
        count = args.frequencies if args.frequencies is not None else (8 if args.preview else None)
        payload = generate_dictionary(frequency_grid(count), 16 if args.preview else 64, FULL_DSV,
                                      progress=lambda slot, done, total: print(f"{slot} {done}/{total}", flush=True))
    if not args.preview:
        add_filler_sets(payload)
    save_dictionary(args.output, payload)
    print(f"{args.output} ({args.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
