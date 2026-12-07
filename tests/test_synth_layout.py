"""DVD layout coordinates and an offline synth-image round trip."""

from contextlib import ExitStack
import json
import math
import os
import subprocess
import sys

import numpy as np
import pytest

from discprobe import image_output, imagedisc, iso9660, photo
from discprobe.synth import layout


def stub_dictionary(path, *, resync_state=(1, 1)):
    data = {"meta": json.dumps({"design": "synthetic layout fixture"}),
            "resync_byte": np.uint8(0x5F), "resync_state": np.array(resync_state, dtype=np.uint8)}
    families = {"seg13": (13, 0x60), "seg13r": (13, 0x70),
                "tail3": (3, 0x80), "tail12": (12, 0x90)}
    for kind, (length, base) in families.items():
        codes = np.full((2, 8, 2, length), 0xED, dtype=np.uint8)
        codes[:, :, 1] = (base + np.arange(16, dtype=np.uint8)).reshape(2, 8, 1)
        data.update({kind + "_freq": np.array([0.12, 0.10], dtype=np.float32),
                     kind + "_nphase": 8, kind + "_dsv": np.array([2, 0], dtype=np.int8),
                     kind + "_codes": codes, kind + "_amp": np.ones((2, 8, 2), dtype=np.float32),
                     kind + "_flip": np.zeros((2, 8, 2), dtype=bool),
                     "filler_" + kind + "_flip": np.bool_(False),
                     "filler_" + kind: np.full(length, base + 0x40, dtype=np.uint8)})
    data["seg13r_flip"] = np.ones((2, 8, 2), dtype=bool)
    data["filler_seg13_flip"] = np.bool_(True)
    np.savez_compressed(path, **data)
    return path


def stub_target(path, *, lba0=16, count=32, add_textures=True):
    shape = (count, 12, 2, 7)
    freq = np.zeros(shape, dtype=np.float32)
    phase = np.zeros(shape, dtype=np.float32)
    weight = np.ones(shape, dtype=np.float32)
    tex = np.full(shape, -1, dtype=np.int16)
    freq[0, 0, 0, :3] = 0.101
    phase[0, 0, 0, 2] = 0.94
    freq[0, 0, 1, 6] = 0.104
    freq[0, 11, 1, 5] = 0.101
    freq[0, 1, 0, 0] = 0.12
    weight[0, 1, 0, 0] = 0
    freq[0, 1, 0, 1] = 0.12
    tex[0, 0, 1, 1] = 0
    tex[0, 11, 1, 4] = 1
    tex[0, 0, 0, 6] = 1
    if count > 6:
        freq[6] = freq[0]
        phase[6] = phase[0]
        weight[6] = weight[0]
        tex[6] = tex[0]
    data = dict(lba0=np.int64(lba0), count=np.int64(count), freq=freq, phase=phase,
                weight=weight, meta=json.dumps({"textures": ["8B00", "RND"] if add_textures else []}))
    if add_textures:
        data["tex"] = tex
    np.savez_compressed(path, **data)
    return path


def test_dvd_slot_coordinates_and_complete_user_byte_coverage():
    slots = {(s.row, s.frame, s.index): (s.user_byte, s.channel_bit, s.length, s.kind) for s in layout.SLOTS}
    assert len(slots) == 166
    assert slots[0, 0, 0] == (1, 240, 13, "seg13")
    assert slots[0, 0, 5] == (66, 1280, 13, "seg13")
    assert slots[0, 1, 0] == (79, 1520, 13, "seg13")
    assert slots[0, 1, 6] == (157, 2768, 3, "tail3")
    assert slots[1, 0, 0] == (160, 3008, 13, "seg13")
    assert slots[11, 0, 6] == (1958, 34016, 13, "seg13")
    assert slots[11, 1, 0] == (1971, 34256, 13, "seg13")
    assert slots[11, 1, 5] == (2036, 35296, 12, "tail12")
    assert set(np.ndindex(layout.SLOT_SHAPE)) - set(slots) == {(0, 0, 6), (11, 1, 6)}
    bits, centres = imagedisc.sector_bits("dvd", 1)
    assert bits == layout.SECTOR_BITS == 38688
    assert centres[0] - 8 == 224  # resync
    next_byte = 1
    for user, bit, length, _ in slots.values():
        assert user == next_byte
        np.testing.assert_array_equal(centres[user:user + length] - 8, bit + 16 * np.arange(length))
        next_byte += length
    assert next_byte == 2048
    assert centres[-1] - 8 + 16 == 35488  # start of EDC
    assert 12 * 2976 == 35712  # start of PO


@pytest.mark.parametrize("resync_state,first,second,third", [
    ((1, 1), 0x79, 0x6D, 0x6C),
    ((1, 0), 0x69, 0x69, 0x68),
])
def test_selection_quantization_parity_filler_and_textures(tmp_path, resync_state, first, second, third):
    dictionary = layout._load_dictionary(stub_dictionary(tmp_path / "dict.npz", resync_state=resync_state))
    target_path = stub_target(tmp_path / "target.npz")
    with ExitStack() as stack:
        target = layout._Target(target_path, stack)
        q, examples = layout._sector_q(dictionary, target.textures, 16, 2, target.read(16, 2))
    assert q[0, 0] == 0x5F
    assert (q[0, 1:14] == first).all()  # detuning selects phase bin 1
    assert (q[0, 14:27] == second).all()  # the r segment inverts the next segment's reference
    assert (q[0, 27:40] == third).all()  # nearest phase wraps through zero
    assert (q[0, 160:173] == 0xA0).all()  # weight zero, positive frequency
    assert (q[0, 173:186] == 0x64).all()  # filler flips the next segment's reference
    assert (q[0, 157:160] == 0x89).all()
    assert (q[0, 2036:] == 0x99).all()
    for texture, start, stop in [("8B00", 92, 105), ("RND", 2023, 2036)]:
        np.testing.assert_array_equal(q[0, start:stop], imagedisc.texture_bytes(texture, np.array([16]))[0, start:stop])
    np.testing.assert_array_equal(q[1], dictionary.filler)
    assert examples == {"grating": 16, "texture:0": 16, "texture:1": 16}


def test_cli_writes_iso_and_verifies_descrambled_q(tmp_path, monkeypatch):
    target_path = stub_target(tmp_path / "target.npz")
    dict_path = stub_dictionary(tmp_path / "dict.npz")
    geo = tmp_path / "geo-H-20261129-010101"
    geo.mkdir()
    fit = {"u": 180000., "v": 5.5, "bit_nm_assumed": 133.3, "media": "dvd"}
    (geo / "summary.json").write_text(json.dumps({"fit": fit}), encoding="utf-8")
    photo.save_manual_l(geo, "dvd", -0.6546)
    correction = geo / "correction.json"
    correction.write_text(json.dumps({"radius_valid_mm": [24, 56], "poly_in_x": [2]}), encoding="utf-8")
    output = tmp_path / "writer.iso"
    run = subprocess.run([sys.executable, "-X", "utf8", "-m", "discprobe", "synth-image",
                          "--target", str(target_path), "--dict", str(dict_path), "--geo", str(geo),
                          "--correction", str(correction), "--output", str(output)],
                         text=True, encoding="utf-8", capture_output=True, check=True)
    assert "Sampled sectors verified" in run.stdout
    spec = json.loads(output.with_suffix(".image.json").read_text(encoding="utf-8"))
    assert spec["total_sectors"] == 48
    assert spec["target_lba0"] == 16 and spec["target_count"] == 32
    assert spec["iso9660_lbas"] == list(range(16, 21))
    assert spec["verification"]["sectors_checked"] == 43
    assert spec["photo_l"]["L_mm"] == -0.6546
    assert spec["u"] == pytest.approx(math.sqrt(fit["u"] ** 2 + 5.5 * 0.6546 / (0.0001333 * math.pi)))
    assert spec["data_side_angle_deg"][0] == 2
    assert output.stat().st_size == 48 * 2048
    image_output.require_checked(output, output.stat())

    dictionary = layout._load_dictionary(dict_path)
    data = np.fromfile(output, dtype=np.uint8).reshape(48, 2048)
    assert bytes(data[16, :7]) == b"\x01CD001\x01"
    assert int.from_bytes(bytes(data[16, 80:84]), "little") == 48
    np.testing.assert_array_equal(data[0] ^ imagedisc._scramble_masks("dvd", np.array([0]))[0], dictionary.filler)
    expected_q = data[22] ^ imagedisc._scramble_masks("dvd", np.array([22]))[0]
    assert expected_q[0] == 0x5F and (expected_q[1:14] == 0x79).all()
    np.testing.assert_array_equal(expected_q[2023:2036], imagedisc.texture_bytes("RND", np.array([22]))[0, 2023:2036])

    # Force the Windows spawn path over several chunks, including a target
    # interval that begins inside the reserved filesystem sector range.
    parallel = tmp_path / "parallel.iso"
    monkeypatch.setenv("DISCPROBE_WORKERS", "2")
    monkeypatch.setattr(imagedisc, "PARALLEL_MIN_SECTORS", 0)
    monkeypatch.setattr(imagedisc, "CHUNK", 8)
    layout.write_iso(parallel, target_path, dict_path, geo, correction)
    other = np.fromfile(parallel, dtype=np.uint8).reshape(48, 2048)
    user_lbas = sorted(set(range(48)) - set(iso9660.SECTORS))
    np.testing.assert_array_equal(data[user_lbas], other[user_lbas])

    old_image, old_spec = output.read_bytes(), output.with_suffix(".image.json").read_bytes()
    with monkeypatch.context() as failure:
        failure.setenv("DISCPROBE_WORKERS", "1")
        failure.setattr(layout, "_verify_iso", lambda *_: ["test read-back failure"])
        with pytest.raises(ValueError, match="test read-back failure"):
            layout.write_iso(output, target_path, dict_path, geo, correction)
    assert output.read_bytes() == old_image
    assert output.with_suffix(".image.json").read_bytes() == old_spec
    assert not list(tmp_path.glob(".synth-*"))

    with output.open("r+b") as stream:
        stream.seek(22 * 2048)
        stream.write(bytes([data[22, 0] ^ 1]))
    with ExitStack() as stack:
        target = layout._Target(target_path, stack)
        assert layout._verify_iso(output, target, dictionary, [21, 22, 23]) == ["LBA 22, byte 0 differs from Q"]


def test_target_can_omit_tex_and_be_shorter_than_the_iso(tmp_path):
    target_path = stub_target(tmp_path / "target.npz", lba0=0, count=16, add_textures=False)
    with ExitStack() as stack:
        target = layout._Target(target_path, stack)
        assert target.total == 32
        assert "tex" not in target.read(0, 1)
        assert list(layout._spans(target)) == [(0, 16, True), (21, 11, False)]


def test_track_polarity_from_main_table_when_dictionary_has_no_flags():
    word_flips = np.zeros((4, 256), dtype=bool)
    next_state = np.broadcast_to(np.arange(4, dtype=np.uint8)[:, None], (4, 256)).copy()
    word_flips[0, 0x80] = True
    word_flips[1, 0x81] = True
    next_state[0, 0x80] = 1
    segments = np.array([[0x80, 0x81], [0x80, 0x82], [0x82, 0x81]], dtype=np.uint8)
    np.testing.assert_array_equal(layout._channel_flips(segments, 1, (word_flips, next_state)),
                                  [False, True, False])


def test_filler_set_varies_by_slot_and_sector(tmp_path):
    """A single filler repeated every 13 bytes is a 208 cb grating whose harmonics land in the design
    band; with a filler set each slot draws its own, reproducibly for the same (LBA, slot)."""
    path = stub_dictionary(tmp_path / "dict.npz", resync_state=(1, 0))
    with np.load(path) as archive:
        data = dict(archive)
    bank = (0xC0 + np.arange(64, dtype=np.uint8))[:, None]
    data["filler_set13"] = np.repeat(bank, 13, axis=1)
    data["filler_set13_flip"] = (np.arange(64) % 2).astype(bool)
    np.savez_compressed(path, **data)
    dictionary = layout._load_dictionary(path)
    q, _ = layout._sector_q(dictionary, [], 100, 4, None)
    assert len(np.unique(q[0, [s.user_byte for s in layout.SLOTS if s.kind == "seg13"]])) > 20
    assert not np.array_equal(q[0], q[1]), "two sectors must not share one filler sequence"
    # the same (LBA, slot) always draws the same filler: an image is reproducible
    again, _ = layout._sector_q(dictionary, [], 100, 4, None)
    np.testing.assert_array_equal(q, again)
