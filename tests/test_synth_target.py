import json
import math

import numpy as np
import pytest

from discprobe import calib, imagedisc, photo
from discprobe.synth import target, testdisc


def test_layout_matches_user_byte_coordinates():
    starts, lengths = target.SLOT_START_BITS, target.SLOT_LENGTH_BITS
    assert calib.sector_bits("dvd")[0] == target.SECTOR_BITS == 38_688
    assert starts[0, 0].tolist() == [240, 448, 656, 864, 1072, 1280, -1]
    assert (starts[0, 1, 6], lengths[0, 1, 6]) == (2768, 48)
    assert (starts[11, 1, 5], lengths[11, 1, 5]) == (35296, 192)
    assert (starts[11, 1, 6], lengths[11, 1, 6]) == (-1, 0)
    assert np.max(starts + lengths) == 35488  # the first EDC byte
    assert np.count_nonzero(lengths == 208) == 154
    assert np.count_nonzero(lengths == 48) == 11
    assert np.count_nonzero(lengths == 192) == 1
    bits = np.concatenate([np.arange(s, s + n, 16) for s, n in zip(starts.flat, lengths.flat) if n])
    # All 2048 user bytes except byte zero, which is reserved for resync.
    np.testing.assert_array_equal(bits, calib.sector_bits("dvd", 1)[1][1:] - 8)


def test_geometry_and_slot_centres(tmp_path, monkeypatch):
    fit = dict(u=180000., v=5.5, bit_nm_assumed=133.3, media="dvd")
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps(dict(fit=fit)), encoding="utf-8")
    correction = tmp_path / "correction.json"
    correction.write_text(json.dumps(dict(poly_in_x=[2., 4.], radius_valid_mm=[24., 56.])), encoding="utf-8")
    decision = dict(written=True, L_mm=-.6546)
    monkeypatch.setattr(photo, "photo_l", lambda path, media: decision if (path, media) == (summary, "dvd") else {})
    geometry = target.Geometry.load(tmp_path, correction)
    assert geometry.u == photo.shifted_u(fit, decision)
    observed = []

    def field(radius, angle):
        observed.append((radius.copy(), angle.copy()))
        return target.SlotField(9.4)

    target.write_target(tmp_path / "coordinates.npz", geometry, field, lba0=80, count=16)
    radii, angles = observed[0]
    indices = 80 * 38_688 + np.array([344, 2792, 35392])
    n = indices.astype(float)
    s = np.sqrt(geometry.u ** 2 + geometry.v * n / np.pi)
    r = fit["bit_nm_assumed"] * 1e-6 * s
    th = (-calib.theta(n, geometry.u, geometry.v) + np.radians(imagedisc.Correction([2., 4.], 24., 56.)(r))) % math.tau
    live_starts = target.SLOT_START_BITS[target.SLOT_LENGTH_BITS != 0]
    locations = np.searchsorted(live_starts, [240, 2768, 35296])
    np.testing.assert_allclose(radii[0, locations], r, rtol=0, atol=1e-12)
    np.testing.assert_allclose(angles[0, locations], th, rtol=0, atol=1e-12)


@pytest.mark.parametrize("variable", [False, True])
def test_continuous_phase_carries_through_every_gap(tmp_path, variable):
    geometry = target.Geometry(180000., 5.5, 133.3)
    lba0, count = 2_000_000, 16
    shape = (count, *target.SLOT_SHAPE)
    periods = np.linspace(7.1, 15, np.prod(shape)).reshape(shape) if variable else 9.4
    field = target.SlotField(periods)
    path = target.write_target(tmp_path / "chunked.npz", geometry, field, lba0=lba0, count=count, chunk_sectors=3)
    single = target.write_target(tmp_path / "single.npz", geometry, field, lba0=lba0, count=count)
    live = target.SLOT_LENGTH_BITS != 0
    bits = (np.arange(lba0, lba0 + count)[:, None] * 38_688 + target.SLOT_START_BITS[live]).ravel()
    with np.load(path, allow_pickle=False) as arrays, np.load(single, allow_pickle=False) as reference:
        phase = arrays["phase"][:, live].ravel().astype(float)
        freq = arrays["freq"][:, live].ravel().astype(float)
        difference = np.diff(phase) - np.diff(bits) * freq[:-1]
        difference -= np.rint(difference)
        # This includes inter-frame, inter-row and inter-sector gaps, and
        # sector transitions straddling writer chunks.
        assert np.max(np.abs(difference)) < 7e-8
        assert abs(phase[0] - ((bits[0] * freq[0]) % 1.0)) < 4e-8
        chunk_difference = arrays["phase"] - reference["phase"]
        np.testing.assert_allclose(chunk_difference - np.rint(chunk_difference), 0, atol=6e-8)


def test_diversity_absolute_bin_lengths_and_default(tmp_path):
    geometry = target.Geometry(180000., 5.5, 133.3)
    n = np.arange(1200)
    for length_um in (10., 20., 40.):
        offsets = target._phase_offsets(n, geometry.bit_nm, length_um, 4)
        expected = np.flatnonzero(np.diff(np.floor(n * .1333 / length_um))) + 1
        np.testing.assert_array_equal(np.flatnonzero(np.diff(offsets)) + 1, expected)
        assert np.all((offsets >= 0) & (offsets < 1))
        assert np.any(offsets != target._phase_offsets(n, geometry.bit_nm, length_um, 5))

    default = target.write_target(tmp_path / "default.npz", geometry, target.SlotField(8, phase_jump_um=None),
                                  lba0=16, count=16, seed=4, chunk_sectors=5)
    explicit = target.write_target(tmp_path / "explicit.npz", geometry, target.SlotField(8, phase_jump_um=20),
                                   lba0=16, count=16, seed=4)
    live = target.SLOT_LENGTH_BITS != 0
    bits = np.arange(16, 32)[:, None] * 38_688 + target.SLOT_START_BITS[live]
    expected = ((bits / 8 + target._phase_offsets(bits, geometry.bit_nm, 20, 4)) % 1).astype(np.float32) % 1
    with np.load(default, allow_pickle=False) as first, np.load(explicit, allow_pickle=False) as second:
        np.testing.assert_array_equal(first["phase"], second["phase"])
        np.testing.assert_allclose(first["phase"][:, live], expected, atol=6e-8)


def test_file_format_neutral_slots_and_texture_override(tmp_path):
    geometry = target.Geometry(180000., 5.5, 133.3)
    period = np.zeros((16, *target.SLOT_SHAPE))
    period[:, 0, 0, 0] = 12.
    tex = np.full(target.SLOT_SHAPE, -1)
    tex[0, 0, 1] = 0
    # Deliberately set a value in a nonexistent slot, which must stay neutral.
    tex[0, 0, 6] = 0
    path = target.write_target(tmp_path / "target.npz", geometry, target.SlotField(period, .75, tex=tex),
                               lba0=16, count=16, textures=["RND"], design="测试盘")
    with np.load(path, allow_pickle=False) as arrays:
        assert set(arrays.files) == {"lba0", "count", "freq", "phase", "weight", "tex", "meta"}
        for key in ("lba0", "count"):
            assert arrays[key].shape == () and arrays[key].dtype == np.int64 and arrays[key] == 16
        for key, dtype in (("freq", np.float32), ("phase", np.float32), ("weight", np.float32), ("tex", np.int16)):
            assert arrays[key].shape == period.shape and arrays[key].dtype == dtype
        assert arrays["meta"].shape == () and arrays["meta"].dtype.kind == "U"
        meta = json.loads(arrays["meta"].item())
        assert (meta["textures"], meta["design"], meta["sector_bits"]) == (["RND"], "测试盘", 38688)
        assert np.all((arrays["phase"] >= 0) & (arrays["phase"] < 1))
        assert np.all(arrays["freq"][:, 0, 0, 0] == np.float32(1 / 12))
        assert np.all(arrays["weight"][:, 0, 0, 0] == .75)
        assert np.all(arrays["tex"][:, 0, 0, 1] == 0)
        for key in ("freq", "phase", "weight"):
            assert not np.any(arrays[key][:, 0, 0, 1:])
        assert np.all(arrays["tex"][:, target.SLOT_LENGTH_BITS == 0] == -1)
    with pytest.raises(ValueError, match="multiple of 16"):
        target.write_target(path, geometry, target.SlotField(8), lba0=0, count=15)
    with pytest.raises(ValueError, match="texture indices"):
        target.write_target(path, geometry, target.SlotField(8, tex=0), lba0=0, count=16)
    with np.load(path, allow_pickle=False) as arrays:
        assert arrays["lba0"] == 16  # a failed replacement leaves the previous target intact


def test_t1_rings_seams_and_data_side_arrow(tmp_path):
    archive = tmp_path / "baseline.json"
    rows = []
    for i, (_, _, period, _) in enumerate(testdisc.CONTROLS):
        rows.extend([[period, .4, .7, .5, "00"], [period + .01, .3, .9, .5, f"{0x70 + i:02X}"],
                     [period + .2, .6, 1., .5, "30"]])
    archive.write_text(json.dumps(rows), encoding="utf-8")
    field = testdisc.T1(archive)
    assert field.textures == ["RND", "70", "71", "72", "73", "74"]
    rings = [row[:2] for row in testdisc.CONTROLS] + [testdisc.CHIRP, testdisc.DIVERSITY]
    assert all(b[0] - a[1] >= .5 for a, b in zip(rings, rings[1:]))
    for i, (inner, outer, p, _) in enumerate(testdisc.CONTROLS, 1):
        samples = field(np.full(4, (inner + outer) / 2), np.deg2rad([0, 90, 180, 270]))
        np.testing.assert_array_equal(samples.period_cb, [p, 0, p, 0])
        np.testing.assert_array_equal(samples.tex, [-1, -1, i, -1])
    half_gap = testdisc._half_gap(testdisc.CHIRP[0])
    bearings = np.linspace(half_gap + 1e-9, math.tau - half_gap - 1e-9, 20)
    samples = field(np.full(20, np.mean(testdisc.CHIRP)), (math.pi / 2 - bearings) % math.tau)
    np.testing.assert_allclose(samples.period_cb, np.linspace(7, 15, 20))
    sector_angles = np.deg2rad([45, 315, 225, 135])
    samples = field(np.full(4, np.mean(testdisc.DIVERSITY)), sector_angles)
    np.testing.assert_array_equal(samples.period_cb, [9.4] * 4)
    np.testing.assert_array_equal(samples.phase_jump_um, [0, 10, 20, 40])
    samples = field(np.array([43.49, 43.51, 56.29, 56.31, 50]), np.deg2rad([90, 90, 90, 90, 270]))
    np.testing.assert_array_equal(samples.tex, [-1, 0, 0, -1, -1])
    np.testing.assert_array_equal(samples.period_cb, [0] * 5)
