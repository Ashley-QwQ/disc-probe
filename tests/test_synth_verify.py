from __future__ import annotations

import hashlib
import json
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from discprobe import dvd, efmplus, imagedisc
from discprobe.synth import drives, verify
from tools.dsv_block import recording_rows as reference_rows


@pytest.fixture(scope="module")
def reference_tables():
    """Use the reference as a temporary table oracle in this unmerged branch."""
    main = [[efmplus.main(value, state) for value in range(256)] for state in range(1, 5)]
    sub = [[efmplus.sub(value, state) for value in range(88)] for state in range(1, 5)]
    sync = [[[efmplus.sync_word(state, category, primary) for primary in (True, False)]
             for category in range(8)] for state in range(1, 5)]
    main_words, main_next = map(np.asarray, zip(*(zip(*row) for row in main)))
    sub_words, sub_next = map(np.asarray, zip(*(zip(*row) for row in sub)))
    return SimpleNamespace(main_words=main_words, main_next=main_next, substitute_words=sub_words,
                           substitute_next=sub_next, sync_words=np.asarray(sync).swapaxes(0, 1))


@pytest.fixture
def encoder(reference_tables, monkeypatch):
    monkeypatch.setitem(sys.modules, "discprobe.synth.ecma267", SimpleNamespace(load_tables=lambda: reference_tables))
    return verify.load_encoder()


@pytest.mark.parametrize("lba", [0, 16, 240, 256, 64000, 1784064, 2297872])
def test_recording_rows_match_reference(lba):
    payload = np.random.default_rng(lba + 1).bytes(verify.BLOCK_BYTES)
    rows = verify.recording_rows(payload, lba)
    np.testing.assert_array_equal(rows, reference_rows(np.frombuffer(payload, dtype=np.uint8), lba))
    assert rows.shape == (208, 182)
    expected_psn = dvd.DATA_START_PSN + lba + 15
    assert rows[-13, :4].tobytes() == expected_psn.to_bytes(4, "big")


def test_recording_rows_reject_bad_source():
    with pytest.raises(ValueError, match="aligned"):
        verify.recording_rows(bytes(verify.BLOCK_BYTES), 1)
    with pytest.raises(ValueError, match="ISO bytes"):
        verify.recording_rows(bytes(verify.BLOCK_BYTES - 1), 0)


def test_channel_coordinates_and_all_fixed_bytes():
    assert imagedisc.sector_bits("dvd")[0] == verify.SECTOR_BITS == 38688
    recorded = []
    for row in range(13):
        for half in range(2):
            recorded.extend((row, col, row * 2976 + half * 1488 + 32 + 16 * (col % 91))
                            for col in range(91 * half, 91 * (half + 1)))
    user = [bit for row, col, bit in recorded if row < 12 and col < 172
            and (row != 0 or col >= 12) and (row != 11 or col < 168)]
    assert [verify.user_bit_offset(i) for i in range(2048)] == user
    np.testing.assert_array_equal(imagedisc.sector_bits("dvd", 1)[1], np.asarray(user) + 8)
    assert user[0] == 224 and user[78:80] == [1472, 1520] and user[-1] == 35472
    starts, lengths = verify.SLOT_STARTS, verify.SLOT_LENGTHS
    assert (lengths == 208).sum() == 154
    assert (lengths > 0).sum() == 166
    assert starts[0, 0, 0] == 240 and lengths[0, 0, 6] == lengths[11, 1, 6] == 0
    assert lengths[0, 1, 6] == 48 and lengths[11, 1, 5] == 192
    np.testing.assert_array_equal(np.flatnonzero(verify.SLOT_BIT_MASK),
                                  np.concatenate([np.arange(bit, bit + 16) for bit in user[1:]]))


@pytest.mark.parametrize("state,dsv,level", [(1, 0, 1), (2, 60, -1), (3, -60, 1), (4, 30, -1)])
def test_baseline_matches_reference(encoder, state, dsv, level):
    rng = np.random.default_rng(21)
    payload = rng.bytes(verify.BLOCK_BYTES)
    rows = verify.recording_rows(payload, 64000)
    rows[4] = 0x92
    rows[5] = 0xA5
    expected, final = efmplus.encode_rows(rows, efmplus.Boundary(state, dsv, level == 1))
    levels, ends, boundary = encoder.encode_rows(rows, boundary=drives.Boundary(state, dsv, level))
    np.testing.assert_array_equal(levels.ravel() > 0, expected.ravel())
    np.testing.assert_array_equal(ends, dsv + np.cumsum(levels.sum(axis=1)))
    assert boundary == drives.Boundary(final.state, final.dsv, 1 if final.land else -1)

    before, _, middle = encoder.encode_rows(rows[:19], boundary=drives.Boundary(state, dsv, level))
    after, _, carried = encoder.encode_rows(rows[19:], boundary=middle, first_row=19)
    np.testing.assert_array_equal(np.concatenate((before, after)), levels)
    assert carried == boundary


def test_variants_change_real_waveforms_and_preserve_runs(encoder):
    rows = np.random.default_rng(931).integers(0, 256, (13, 182), dtype=np.uint8)
    rows[9, 12:] = 0x92
    baseline, _, _ = encoder.encode_rows(rows)
    for policy in drives.VARIANTS:
        levels, ends, _ = encoder.encode_rows(rows, policy)
        assert np.any(levels != baseline), policy.name
        assert min(verify._run_lengths(levels)) >= 3
        assert max(verify._run_lengths(levels)) <= 14
        if policy.saturation:
            dsv = policy.initial.dsv
            actual = []
            for frame in levels:
                for bit in frame.tolist():
                    dsv = max(-127, min(127, dsv + bit))
                actual.append(dsv)
            np.testing.assert_array_equal(ends, actual)


def test_delayed_no_decision_slot_keeps_polarity_equivalence(encoder):
    # 0x92 after SYNC has a single legal 8T/8T representation. Score only the
    # first half-frame because a state change in a realistic PI may follow it.
    rows = np.full((13, 182), 0x92, dtype=np.uint8)
    rows[:, 172:] = np.random.default_rng(9).integers(0, 256, (13, 10), dtype=np.uint8)
    first, _, _ = encoder.encode_rows(rows)
    for policy in drives.VARIANTS:
        second, _, _ = encoder.encode_rows(rows, policy)
        keep = np.zeros((len(first[::2]), drives.FRAME_BITS), dtype=bool)
        keep[:, 32:] = True
        same, inverse = verify._agree(first[::2], second[::2], keep)
        assert np.all(same | inverse), policy.name


def _target(path):
    shape = (32, *verify.SLOT_SHAPE)
    freq = np.zeros(shape, dtype=np.float32)
    phase = np.zeros_like(freq)
    weight = np.zeros_like(freq)
    tex = np.full(shape, -1, dtype=np.int16)
    freq[:, 1, 0, 0] = 1 / 8
    freq[:, 11, 1, 5] = 1 / 15
    weight[:, 1, 0, 0] = 0.5
    weight[:, 11, 1, 5] = 1
    tex[:, 11, 1, 5] = 0
    np.savez_compressed(path, lba0=np.int64(0), count=np.int64(32), meta=json.dumps({"textures": ["92"]}),
                        freq=freq, phase=phase, weight=weight, tex=tex)
    return freq, phase, weight, tex


def test_weighted_phase_and_control_tail(tmp_path):
    fields = dict(zip(("freq", "phase", "weight", "tex"), _target(tmp_path / "target.npz")))
    fields = {key: value[:16] for key, value in fields.items()}
    freqs, phases, weights = (fields[key] for key in ("freq", "phase", "weight"))
    freqs[:, 1, 0, 1] = 1 / 8
    phases[:, 1, 0, 1] = .5
    weights[:, 1, 0, 1] = .25
    slots = verify.SlotMeasurements.prepare(fields)
    levels = np.ones((384, drives.FRAME_BITS), dtype=np.int8)
    for frame, index in ((2, (1, 0, 0)), (23, (11, 1, 5))):
        start = verify.SLOT_STARTS[index]
        length = verify.SLOT_LENGTHS[index]
        pattern = np.where(np.cos(2 * np.pi * np.arange(length) * freqs[(0, *index)]) >= 0, 1, -1)
        levels[frame::24, start:start + length] = pattern
        if frame == 2:
            levels[frame::24, start + length:start + 2 * length] = pattern
    result = dict(slots.amplitudes(levels))
    expected = abs(np.exp(2j * np.pi * np.arange(208) / 8) @ levels[2, 32:240]) / (3 * 208)
    np.testing.assert_allclose(result["synth:7–15"], expected)
    assert np.all(result["control:7–15"] > .6)


def test_independent_verify_samples_and_leaves_input_unchanged(tmp_path, encoder):
    iso, target = tmp_path / "fixture.iso", tmp_path / "target.npz"
    payload = b"".join(dvd.payload_for(0x92, lba).tobytes() for lba in range(32))
    iso.write_bytes(payload)
    _target(target)
    result = verify.verify(iso, target, encoder)
    assert result["sample_lbas"] == [0, 16]
    assert result["sector_bits"] == result["imagedisc_sector_bits"]
    assert len(result["pairwise"]) == 36
    pair = result["pairwise"]["baseline/reverse_ties"]
    assert sum(count for key, count in pair.items() if key.startswith("whole_frame")) == 32
    assert result["acceptance"]["design_slot_equivalence"]
    assert hashlib.sha256(iso.read_bytes()).digest() == hashlib.sha256(payload).digest()
    assert verify.baseline(iso, encoder)["peak_line"]["peak:all"]["raw"]["n"] == 32 * 24


def test_gate_reads_reported_failures_even_for_zero_exit(monkeypatch, tmp_path):
    class Process:
        stdout, stderr, returncode = "600 blocks: worst {...}; failing 3\n", "", 0

    def gate(command, **options):
        assert command[-3:] == ["25.0", "35.0", "600"]
        assert options == {"capture_output": True, "text": True}
        return Process()

    monkeypatch.setattr(verify.subprocess, "run", gate)
    result = verify.channel_gate(tmp_path / "fixture.iso", (25.0, 35.0))
    assert result["failing_blocks"] == 3 and not result["passed"]
