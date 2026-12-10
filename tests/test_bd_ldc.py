"""Blu-ray pictures: every user byte drawn where the LDC interleave records it, and the scrambler's start.

The reference here is written the way ISO/IEC 30190 describes the data path -- fill the 216 x 304
block column by column, then read the rows out two frames to a row -- with loops, so it shares no
code with imagedisc's vectorised layout.
"""
import math

import numpy as np
import pytest

from discprobe import bd, dvd
from discprobe import imagedisc as I


def reference_layout():
    """(frame, LDC column) of each of the 65 664 data-block bytes, by walking the block."""
    frame = np.empty(216 * 304, np.int64)
    column = np.empty(216 * 304, np.int64)
    k = 0
    for codeword in range(304):                     # column by column ...
        for row in range(216):                      # ... 216 data bytes to a codeword
            frame[k] = 2 * row + codeword % 2       # an LDC row of 304 is two frames of 152
            column[k] = (codeword // 2 - 3 * row) % 152    # each row pair shifted three columns left
            k += 1
    user = np.array([s * 2052 + i for s in range(32) for i in range(2048)])
    return frame[user].reshape(32, 2048), column[user].reshape(32, 2048)


def reference_bits(frame, column):
    """Channel bit at a byte's middle, from an explicit frame: 30-bit sync, then the 1240 data bits with a DC
    bit after the first 25 and after every 45 since; 17PP turns each data bit into 1.5 channel bits."""
    slot, d, run, first = {}, 0, 0, True
    index = 0
    while d < 1240:
        slot[d] = index
        index += 1
        d += 1
        run += 1
        if run == (25 if first else 45):
            index += 1                              # the DC control bit
            run, first = 0, False
    byte_of = {}
    for b in range(155):
        byte_of[b] = 30 + 1.5 * (np.mean([slot[8 * b + j] for j in range(8)]) + .5)
    pos = column + column // 38                     # BIS bytes at 38, 77 and 116
    centre = np.vectorize(byte_of.get)(pos)
    return 2760 + 1932 * frame + centre


def test_layout_matches_the_block_walk():
    frame, column = I.bd_layout()
    ref_f, ref_c = reference_layout()
    np.testing.assert_array_equal(frame, ref_f)
    np.testing.assert_array_equal(column, ref_c)
    # Every user byte has its own place; none in the 64 parity frames.
    assert len(np.unique(frame * 152 + column)) == 32 * 2048 and frame.max() == 431
    # One sector's bytes run two frames apart over 62 mm of track, not 2.2 mm.
    bits = I._bd_frame_bits(frame, column)
    assert (bits[5].max() - bits[5].min()) * 74.5e-6 > 60


def test_byte_positions_follow_the_frame():
    frame, column = I.bd_layout()
    got = I._bd_frame_bits(frame[:2], column[:2])
    want = reference_bits(frame[:2], column[:2])
    assert np.abs(got - want).max() <= 1.5      # a DC bit inside a byte moves its middle by 0.75 at most


def reference_sector_q(design, textures, u, v, bit_mm, lba, correction=None):
    columns = I.bd_group_columns(design)
    frame, column = reference_layout()
    centres = {}
    for f in np.unique(frame[lba % 32]):
        for g in range(152 // columns):
            cols = np.arange(g * columns, (g + 1) * columns)
            centres[f, g] = I._bd_frame_bits(np.full(columns, f), cols).mean()
    f, c = frame[lba % 32], column[lba % 32]
    n = (lba // 32) * I.BD_RUB_BITS + np.array([centres[a, b // columns] for a, b in zip(f, c)])
    s = np.sqrt(u * u + v * n / math.pi)
    th = -(2.0 * n / (s + u))
    r = bit_mm * s
    if correction is not None:
        th = th + np.radians(correction(r))
    size = design.shape[0]
    cell = 2 * I.HALF_MM / size
    ix = np.floor((r * np.cos(th) + I.HALF_MM) / cell).astype(int)
    iy = np.floor((I.HALF_MM - r * np.sin(th)) / cell).astype(int)
    ok = (ix >= 0) & (ix < size) & (iy >= 0) & (iy < size)
    labels = np.where(ok, design[np.clip(iy, 0, size - 1), np.clip(ix, 0, size - 1)], 0).astype(np.int64)
    palette = np.array([bytes.fromhex(t)[0] for t in textures], np.uint8)
    return palette[labels]


@pytest.mark.parametrize("correction", [None, I.Correction([.5, -.03, .1], 25, 55)])
def test_picture_bytes_match_the_reference(correction):
    design = np.random.default_rng(5).integers(0, 3, (317, 317), dtype=np.uint8)
    u, v, bit = 24.04 / 74.5e-6, .32e-3 / 74.5e-6, 74.5e-6
    textures = ["B9", "A5", "44"]
    for start in (0, 31, 4_000_017, 12_199_990):
        got = I._sector_q(design, textures, u, v, bit, start, 3, correction, "bd")
        for k in range(3):
            np.testing.assert_array_equal(got[k], reference_sector_q(design, textures, u, v, bit, start + k, correction))


def test_a_line_stays_a_line():
    """The bytes a half-plane design darkens are the bytes recorded on that side of the disc."""
    x = (np.arange(600) + .5) * .2 - 60
    design = np.broadcast_to(x[None, :] < 0, (600, 600)).copy()
    u, v, bit = 24.04 / 74.5e-6, .32e-3 / 74.5e-6, 74.5e-6
    lbas = 6_000_000 + np.arange(64)
    q = I._sector_q(design, ["AA", "44"], u, v, bit, int(lbas[0]), 64, None, "bd")
    frame, column = I.bd_layout()
    n = (lbas[:, None] // 32) * I.BD_RUB_BITS + I._bd_frame_bits(frame[lbas % 32], column[lbas % 32])
    s = np.sqrt(u * u + v * n / math.pi)
    xs = bit * s * np.cos(-(2.0 * n / (s + u)))
    near_edge = np.abs(xs) < .2
    assert np.all((q == 0x44)[~near_edge] == (xs < 0)[~near_edge])


def test_multi_byte_texture_runs_along_the_frame():
    frame, column = I.bd_layout()
    got = I.bd_texture_bytes("8B00", np.array([3, 35]))
    run = frame[3] * 155 + column[3] + column[3] // 38
    np.testing.assert_array_equal(got[0], np.where(run % 2 == 0, 0x8B, 0x00))
    np.testing.assert_array_equal(got[0], got[1])


def test_scrambler_start():
    lbas = np.arange(0, 96)
    np.testing.assert_array_equal(I._scramble_masks("bd", lbas), np.stack([bd.sequence(bd.seed(int(x))) for x in lbas]))
    spared = I._scramble_masks("bd", lbas, I.BD_SPARE_START_PSN)
    assert I.BD_SPARE_START_PSN == 0x120000
    np.testing.assert_array_equal(spared, np.stack([bd.sequence((int(x) + 0x120000) >> 5) for x in lbas]))
    for bad in (0x100001, 0xFFFE0, True, 1.0 * 0x100000):
        with pytest.raises(ValueError):
            I._scramble_masks("bd", lbas, bad)
    with pytest.raises(ValueError):
        I._scramble_masks("dvd", lbas, 0x120000)


def test_image_records_its_start(tmp_path):
    design = np.zeros((300, 300), bool)
    design[:, :150] = True
    u, v = 24.04 / 74.5e-6, .32e-3 / 74.5e-6
    path = str(tmp_path / "bd.iso")
    spec = I.write_iso(path, design, u, v, 74.5, 256, dark="44", light="AA", media="bd", start_psn=0x120000,
                       log=lambda *_: None)
    text = open(spec, encoding="utf-8").read()
    assert '"bd_start_psn": "0x120000"' in text and '"bd_mapping": "ldc-interleave"' in text
    assert I.verify_iso(path, design, u, v, 74.5, 256, dark="44", light="AA", media="bd", start_psn=0x120000,
                        samples=20) == []
    assert I.verify_iso(path, design, u, v, 74.5, 256, dark="44", light="AA", media="bd", samples=20)
    with open(path, "rb") as f:
        f.seek(100 * dvd.SECTOR_BYTES)
        raw = np.frombuffer(f.read(dvd.SECTOR_BYTES), np.uint8)
    assert set(np.unique(raw ^ I._scramble_masks("bd", np.array([100]), 0x120000)[0])) <= {0x44, 0xAA}
    with pytest.raises(ValueError):
        I.write_iso(str(tmp_path / "dvd.iso"), design, u, v, 74.5, 256, media="dvd", start_psn=0x120000,
                    log=lambda *_: None)
