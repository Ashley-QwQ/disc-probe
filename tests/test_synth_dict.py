"""Dictionary contract, exact segment search and comparison with the reference model."""

import itertools
import json
import os

import numpy as np
import pytest

from discprobe import efmplus, efmplus_tables
from discprobe.imagedisc import sector_bits
from discprobe.synth import dictgen, ecma267

# Physical Sector row order in ECMA-267 Figure 23.
ROW_SYNC = ((0, 5), (1, 5), (2, 5), (3, 5), (4, 5), (1, 6), (2, 6),
            (3, 6), (4, 6), (1, 7), (2, 7), (3, 7), (4, 7))
FILLER_KEYS = {"seg13": "filler_set13", "tail3": "filler_set3", "tail12": "filler_set12"}


def test_ecma267_tables():
    tables = ecma267.load_tables()
    for name, reference in (
        ("main_words", efmplus_tables.MAIN_WORDS),
        ("main_next", efmplus_tables.MAIN_NEXT),
        ("substitute_words", efmplus_tables.SUB_WORDS),
        ("substitute_next", efmplus_tables.SUB_NEXT),
    ):
        np.testing.assert_array_equal(getattr(tables, name).T.ravel(), reference)
    for category, state, primary in itertools.product(range(8), range(1, 5), (True, False)):
        assert tables.sync_words[category, state - 1, int(not primary)] == efmplus.sync_word(state, category, primary)
    assert ROW_SYNC == efmplus.ROW_SYNC
    assert sector_bits("dvd")[0] == 13 * 2 * (32 + 91 * 16)


def _allowed(boundary, value):
    """Reference words allowed at an uncontrolled position, before DSV selection."""
    state, trailing = boundary
    main = efmplus.main(value, state)
    if value < 0x58:
        entries = (main, efmplus.sub(value, state))
    elif state in (1, 4):
        entries = (main, efmplus.main(value, 5 - state))
    else:
        entries = (main,)
    result = []
    for word, next_state in entries:
        positions = [i for i, bit in enumerate(f"{word:016b}") if bit == "1"]
        if all(3 <= b - a <= 11 for a, b in zip((-trailing - 1, *positions), positions)):
            result.append((word, (next_state, 15 - positions[-1])))
    return result


def test_decision_free_and_resync_from_all_boundaries():
    tables = ecma267.load_tables()
    value, destination = ecma267.resync(tables)
    assert value >= 0x58
    for boundary in ecma267.modulation_boundaries(tables):
        for byte in range(256):
            allowed = _allowed(boundary, byte)
            expected = allowed[0] if byte >= 0x58 and len(allowed) == 1 else None
            assert ecma267.decision_free(tables, boundary, byte) == expected
        allowed = _allowed(boundary, value)
        assert allowed and {end for _, end in allowed} == {destination}


def test_viterbi_matches_two_byte_exhaustive_search():
    table = ecma267.load_tables()
    weights = dictgen.target_weights(2, 1 / 9.37, 0.78)
    limit = 10
    solver = dictgen.SegmentSolver(rds_limit=limit)
    for polarity in (1, -1):
        best = -np.inf
        for first_byte in range(0x58, 256):
            first = ecma267.decision_free(table, ecma267.START, first_byte)
            if first is None:
                continue
            front = dictgen.word_levels(first.bits, polarity=polarity)
            for second_byte in range(0x58, 256):
                second = ecma267.decision_free(table, first.end, second_byte)
                if second is None or second.end != ecma267.START:
                    continue
                back = dictgen.word_levels(second.bits, polarity=int(front[-1]))
                wave = np.r_[front, back]
                if wave.sum() == 0 and np.abs(wave.cumsum()).max() <= limit:
                    best = max(best, wave @ weights)
        result, = solver.solve(weights, polarity=polarity)
        wave, end = dictgen.segment_levels(result.codes, polarity=polarity)
        assert end == ecma267.START and wave.sum() == 0
        assert np.abs(wave.cumsum()).max() <= limit
        assert wave @ weights == pytest.approx(best)
        assert result.amplitude == pytest.approx(best / np.abs(weights).sum())


def test_frequency_grid():
    freq = dictgen.frequency_grid()
    assert freq.dtype == np.float32
    np.testing.assert_allclose(freq[[0, -1]], [1 / 22, 1 / 6])
    assert np.diff(freq.astype(np.float64)).max() * (13 * 16) <= 1 / 64
    ideal = np.geomspace(1 / 22, 1 / 6, len(freq))
    np.testing.assert_array_equal(freq, ideal.astype(np.float32))


@pytest.fixture(scope="module")
def dictionary(tmp_path_factory):
    file = os.environ.get("DP_SYNTH_DICT_NPZ")
    if not file:
        file = tmp_path_factory.mktemp("synth-dict") / "preview.npz"
        payload = dictgen.generate_dictionary(dictgen.frequency_grid(3), 16, dictgen.FULL_DSV)
        dictgen.save_dictionary(file, payload)
    with np.load(file, allow_pickle=False) as archive:
        yield dict(archive)


def _slots(dictionary):
    slots = {"seg13": (13, ecma267.START, ecma267.START),
             "tail3": (3, ecma267.START, None), "tail12": (12, ecma267.START, None)}
    resync_state = tuple(dictionary["resync_state"])
    if resync_state != ecma267.START:
        slots["seg13r"] = (13, resync_state, ecma267.START)
    return slots


def test_dictionary_structure_and_segments(dictionary):
    rng = np.random.default_rng(267)
    assert dictionary["resync_byte"].dtype == np.uint8
    assert dictionary["resync_byte"].shape == ()
    assert dictionary["resync_state"].shape == (2,)
    assert (int(dictionary["resync_byte"]), tuple(dictionary["resync_state"])) == ecma267.resync(ecma267.load_tables())
    meta = json.loads(dictionary["meta"].item())
    assert "Annex G" in meta["table_source"]
    assert meta["rds_limit"] == 24
    assert meta["start_polarity"] == 1
    for slot, (length, start, required_end) in _slots(dictionary).items():
        freq = dictionary[f"{slot}_freq"]
        phases = dictionary[f"{slot}_nphase"]
        dsv = dictionary[f"{slot}_dsv"]
        codes = dictionary[f"{slot}_codes"]
        amps = dictionary[f"{slot}_amp"]
        assert freq.dtype == np.float32 and freq.ndim == 1 and np.all(np.diff(freq) > 0)
        assert phases.shape == () and phases.dtype.kind in "iu"
        assert dsv.dtype == np.int8 and dsv.ndim == 1 and set(dsv) == set(dictgen.FULL_DSV)
        assert amps.shape == (len(freq), int(phases), len(dsv)) and amps.dtype == np.float32
        assert codes.shape == (*amps.shape, length) and codes.dtype == np.uint8
        assert np.all(codes >= 0x58) and np.isfinite(amps).all()
        use = rng.choice(amps.size, size=min(amps.size, 1024), replace=False)
        for entry in zip(*np.unravel_index(use, amps.shape)):
            f, p, d = entry
            wave, end = dictgen.segment_levels(codes[entry], start=start)
            assert required_end is None or end == required_end
            assert wave.sum() == dsv[d]
            assert np.abs(wave.cumsum()).max() <= 24
            weights = dictgen.target_weights(length, float(freq[f]), p / int(phases))
            assert wave @ weights / np.abs(weights).sum() == pytest.approx(amps[entry], abs=5e-7)
        filler = dictionary[f"filler_{slot}"]
        assert filler.shape == (length,) and filler.dtype == np.uint8
        wave, end = dictgen.segment_levels(filler, start=start)
        assert wave.sum() == 0 and np.abs(wave.cumsum()).max() <= 24
        assert required_end is None or end == required_end
    np.testing.assert_array_equal(dictionary["filler_codes"], dictionary["filler_seg13"])


@pytest.fixture(scope="module")
def filled_dictionary(dictionary):
    if int(dictionary["seg13_nphase"]) >= 64:
        assert all(key in dictionary for key in FILLER_KEYS.values())
        return dictionary
    payload = dictionary.copy()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(dictgen, "FILLER_CANDIDATES", 256)
        dictgen.add_filler_sets(payload)
    return payload


def test_filler_set_structure_and_segments(filled_dictionary):
    for slot, key in FILLER_KEYS.items():
        length, start, required_end = _slots(filled_dictionary)[slot]
        fillers = filled_dictionary[key]
        assert fillers.dtype == np.uint8 and fillers.ndim == 2
        assert fillers.shape[0] >= 64 and fillers.shape[1] == length
        assert np.unique(fillers, axis=0).shape == fillers.shape
        waves = set()
        preserved = 0
        for filler in fillers:
            wave, end = dictgen.segment_levels(filler, start=start)
            assert wave.sum() == 0 and np.abs(wave.cumsum()).max() <= 24
            assert required_end is None or end == required_end
            waves.add(wave.tobytes())
            preserved += wave[-1] == 1
        assert len(waves) == len(fillers)
        assert 2 * preserved == len(fillers)


def _draw(rng, dictionary, slot, mix_fillers):
    if mix_fillers and slot in FILLER_KEYS and rng.integers(2):
        bank = dictionary[FILLER_KEYS[slot]]
        return bank[rng.integers(len(bank))], True
    codes = dictionary[f"{slot}_codes"]
    return codes[tuple(rng.integers(size) for size in codes.shape[:-1])], False


def _free_bytes(rng, tables, length, boundary, *, resync=None):
    codes = []
    for index in range(length):
        candidates = [(value, word) for value in range(0x58, 256)
                      if (word := ecma267.decision_free(tables, boundary, value)) is not None
                      and (resync is None or index != length - 1
                           or ecma267.decision_free(tables, word.end, resync) is not None)]
        value, word = candidates[rng.integers(len(candidates))]
        codes.append(value)
        boundary = word.end
    return np.array(codes, dtype=np.uint8)


def _assert_uncontrolled(tables, codes, observed, boundaries):
    for byte, bits in zip(codes, observed.reshape(-1, 16)):
        word = int.from_bytes(np.packbits(bits).tobytes(), "big")
        boundaries = {end for boundary in boundaries for candidate, end in _allowed(boundary, int(byte))
                      if candidate == word}
        assert boundaries, (byte, word, tables.source)
    return boundaries


def compare_frames(dictionary, *, arbitrary, mix_fillers=False):
    """Compare every frame shape, including sync and actual garbage lengths.

    With arbitrary bytes, the encoder's choices in the uncontrolled positions
    are checked against their allowed words. The planned data must match across
    the entire contiguous controlled span with one polarity.
    """
    rng = np.random.default_rng(634267 + arbitrary + 2 * mix_fillers)
    tables = ecma267.load_tables()
    resync_byte = int(dictionary["resync_byte"])
    resync_state = tuple(dictionary["resync_state"])
    boundary = efmplus.Boundary()
    counts = {"frames": 0, "segments": 0, "failures": 0}
    if mix_fillers:
        filler_counts = dict.fromkeys(FILLER_KEYS, 0)
        counts["fillers"] = filler_counts
    for _ in range(16):
        for row, categories in enumerate(ROW_SYNC):
            for frame, category in enumerate(categories):
                if row == 12:
                    data = rng.integers(256, size=91, dtype=np.uint8)
                    _, boundary = efmplus.encode_frame(data, category, boundary)
                    continue
                head = 13 if row == frame == 0 else 0
                junk = (14 if row == 11 else 10) if frame else 0
                tail = "tail12" if junk == 14 else "tail3"
                length = (91 - head - junk) // 13
                head_slot = "seg13r" if head and "seg13r_codes" in dictionary else "seg13"
                slots = [head_slot] + ["seg13"] * (length - 1)
                if junk:
                    slots.append(tail)
                segments = []
                for slot in slots:
                    codes, is_filler = _draw(rng, dictionary, slot, mix_fillers)
                    segments.append(codes)
                    if is_filler:
                        filler_counts[slot] += 1
                controlled = np.concatenate(segments)
                start = resync_state if head else ecma267.START
                wave, end = dictgen.segment_levels(controlled, start=start)
                prefix = np.empty(0, dtype=np.uint8)
                if head:
                    fixed = (rng.integers(256, size=12, dtype=np.uint8) if arbitrary
                             else _free_bytes(rng, tables, 12, ecma267.START, resync=resync_byte))
                    prefix = np.r_[fixed, np.uint8(resync_byte)]
                suffix = (rng.integers(256, size=junk, dtype=np.uint8) if arbitrary
                          else _free_bytes(rng, tables, junk, end))
                data = np.r_[prefix, controlled, suffix]
                levels, end_boundary = efmplus.encode_frame(data, category, boundary)
                levels = levels.astype(np.int16) * 2 - 1
                transitions = np.diff(levels, prepend=1 if boundary.land else -1) != 0
                sync = int.from_bytes(np.packbits(transitions[:32]).tobytes(), "big")
                assert sync in tables.sync_words[category, boundary.state - 1]
                first = 32 + head * 16
                last = 1488 - junk * 16
                assert levels.shape == (1488,)
                assert np.array_equal(levels[first:last], wave * levels[first - 1])
                if arbitrary:
                    ends = _assert_uncontrolled(tables, prefix, transitions[32:first], {ecma267.START})
                    assert ends == {start}
                    ends = _assert_uncontrolled(tables, suffix, transitions[last:], {end})
                    assert end_boundary.state in {state for state, _ in ends}
                else:
                    plan, end = dictgen.segment_levels(data)
                    sync_levels = dictgen.word_levels(sync, size=32)
                    plan = np.r_[sync_levels, plan * sync_levels[-1]]
                    assert np.array_equal(levels, plan) or np.array_equal(levels, -plan)
                    assert end_boundary.state == end[0]
                assert end_boundary.dsv == boundary.dsv + levels.sum()
                boundary = end_boundary
                counts["frames"] += 1
                counts["segments"] += len(segments)
    assert counts["segments"] >= 2000
    if mix_fillers:
        assert all(filler_counts.values())
    return counts


@pytest.mark.parametrize("arbitrary", (False, True), ids=("all-planned", "uncontrolled-bytes"))
def test_dictionary_random_frames(dictionary, arbitrary):
    compare_frames(dictionary, arbitrary=arbitrary)


@pytest.mark.parametrize("arbitrary", (False, True), ids=("all-planned", "uncontrolled-bytes"))
def test_dictionary_random_frames_with_fillers(filled_dictionary, arbitrary):
    compare_frames(filled_dictionary, arbitrary=arbitrary, mix_fillers=True)
