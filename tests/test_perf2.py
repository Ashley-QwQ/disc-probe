"""Byte identity at the optimized texture, sampling and preview boundaries."""
import hashlib
import math
import tempfile
from pathlib import Path
from itertools import product

import numpy as np

from discprobe import imagedisc as I, cdimage as C, cd
from discprobe.calib import theta, sector_bits, GROUP_BYTES


def test_grid_matches_all_twelve_spokes():
    # Frozen full-grid results, including an odd side with a centre cell
    # and a partial last strip, and a different grid pitch and line width.
    for args, expected in [
        ((24.5, 56, 5, .3, 513), "b45b8c1fe577c61c5bb7b37bff20eacae3055ad4b9f15c22bfc8aff4410eb061"),
        ((0, 60, 3.2, .75, 1000), "8de15a6f93f89131017c9fa7b4d3fd57078a7ba92d724d45da65a6d4cae7ba80"),
    ]:
        assert hashlib.sha256(I.grid_design(*args).tobytes()).hexdigest() == expected


def reference_sample(design, u, v, bit_mm, lba0, count, correction=None, media="dvd"):
    bits, group_bits = sector_bits(media)
    n = np.arange(lba0, lba0 + count)[:, None].astype(np.float64) * bits + group_bits[None, :]
    s = np.sqrt(u * u + v * n / math.pi)
    th = -theta(n, u, v)
    r = bit_mm * s
    if correction is not None:
        th = th + np.radians(correction(r))
    size = design.shape[0]
    cell = 2 * I.HALF_MM / size
    ix = np.floor((r * np.cos(th) + I.HALF_MM) / cell).astype(np.int64)
    iy = np.floor((I.HALF_MM - r * np.sin(th)) / cell).astype(np.int64)
    ok = (ix >= 0) & (ix < size) & (iy >= 0) & (iy < size)
    return np.where(ok, design[np.clip(iy, 0, size - 1), np.clip(ix, 0, size - 1)], 0).astype(design.dtype)


def _check_texture_and_sampling_identity(textures, correction, media):
    design = np.random.default_rng(3).integers(0, 3, (317, 317), dtype=np.uint8)
    u, v, bit = 180518.44703810455, 5.5912084141730665, .0001333
    for start in (0, 2048, 500003, 2145149):
        labels = reference_sample(design, u, v, bit, start, 3, correction, media)
        np.testing.assert_array_equal(I._sample(design, u, v, bit, start, 3, correction, media), labels)
        stack = np.stack([I.texture_bytes(t, np.arange(start, start + 3)) for t in textures])
        expected = np.take_along_axis(stack, np.repeat(labels.astype(np.int64), GROUP_BYTES, axis=1)[None], 0)[0]
        np.testing.assert_array_equal(I._sector_q(design, textures, u, v, bit, start, 3, correction, media), expected)


def test_texture_and_sampling_identity():
    for textures, correction, media in product(
        [["B9", "A5", "92"], ["8B00", "A5", "4F92"], ["RND", "MIX:92,4F", "A5"]],
        # Blu-ray places every byte through the LDC interleave: tests/test_bd_ldc.py.
        [None, I.Correction([.5, -.03, .1], 25, 55)], ["dvd"]
    ):
        _check_texture_and_sampling_identity(textures, correction, media)


def test_dvd_sampling_across_coordinate_batches():
    design = np.random.default_rng(5).integers(0, 5, (317, 317), dtype=np.uint8)
    args = design, 180518.44, 5.59, .0001333, 123456, 513
    correction = I.Correction([.5, -.03, .1], 25, 55)
    expected = reference_sample(*args, correction)
    np.testing.assert_array_equal(I._sample(*args, correction), expected)

    def custom(r):
        assert r.shape == expected.shape
        return correction(r)

    np.testing.assert_array_equal(I._sample(*args, custom), expected)


def test_dvd_mixed_groups_at_large_byte_offsets():
    # Frozen before grouping the texture lookup. Include a non-power-of-two
    # pool, since DVD MIX uses the entire hash, unlike the CD's random byte.
    for side, expected in [
        (6000, "2a21fc20fdfe5f0a29b50364fba70d9e6d18a7315d1e067985a776aa086605a9"),
        (12000, "2e673b0e1119b7d5a4e696075223a3f0cc7985cc22920479bc137d33ef6f6b30"),
        (24000, "7acb4e0d0541195a3ce5322a8f048616f6589260f2490a11894049c9c1ee3050"),
    ]:
        design = np.broadcast_to((np.arange(side) % 5).astype(np.uint8)[:, None], (side, side))
        q = I._sector_q(design, ["B9", "0001FF", "MIX:80,81,82", "RND", "AA"],
                        180518.44, 5.59, .0001333, 2145149, 48, None)
        assert hashlib.sha256(q.tobytes()).hexdigest() == expected


def _check_cd_texture_identity(textures):
    design = np.random.default_rng(7).integers(0, 3, (317, 317), dtype=np.uint8)
    u, v, bit = 91044.01528414075, 5.419916013017896, .00027766208524226016
    for start in (0, 2048, 300001):
        lbas = np.arange(start, start + 3)
        frame, slot = cd.user_to_physical(lbas[:, None], np.arange(2048)[None, :])
        first, last = int(frame.min()), int(frame.max())
        labels = C._labels(design, u, v, bit, np.arange(first, last + 1)[:, None], np.array([0, 16])[None, :], None)
        labels = labels[frame - first, (slot >= 16).astype(np.int8)]
        rnd = I.texture_bytes("RND", lbas)
        expected = np.empty(labels.shape, np.uint8)
        for i, spec in enumerate(textures):
            mask = labels == i
            expected[mask] = C.texture_bytes(spec, frame[mask], slot[mask], rnd[mask])
        np.testing.assert_array_equal(C._sector_q(design, textures, u, v, bit, start, 3, None), expected)


def test_cd_texture_identity():
    before = cd.sector_layout()
    try:
        for mode in cd.SECTOR_LAYOUTS:
            cd.set_sector_layout(mode)
            for textures in [["AA", "0D", "92"], ["8B00", "AA", "4F92"], ["RND", "MIX:92,4F,31", "001122"]]:
                _check_cd_texture_identity(textures)
    finally:
        cd.set_sector_layout(before)


def test_preview_identity():
    from PIL import Image
    design = np.random.default_rng(1).integers(0, 3, (317, 317), dtype=np.uint8)
    with tempfile.TemporaryDirectory() as folder:
        expected, actual = Path(folder) / "expected.png", Path(folder) / "actual.png"
        Image.fromarray(np.where(design, 0, 255).astype(np.uint8)).resize((120, 120)).save(expected)
        I.preview(design, str(actual), size=120)
        assert actual.read_bytes() == expected.read_bytes()
