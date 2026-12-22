"""Tests for calibration DSV / ECC PO-column conditioning (PR 2)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from discprobe import calib, calibdisc, conditioning, dvd, efmplus as E, imagedisc, rings
from discprobe.__main__ import _build_parser, _main
from tools import dsv_block


@pytest.mark.parametrize("name,pat", [
    ("A5", b"\xA5" * 2048),
    ("B9", b"\xB9" * 2048),
    ("92", b"\x92" * 2048),
    ("66", b"\x66" * 2048),
    ("64", b"\x64" * 2048),
    ("E4", b"\xE4" * 2048),
    ("F9", b"\xF9" * 2048),
    ("check:A37062", (bytes.fromhex("A37062") * 683)[:2048]),
    ("check:CC67", (bytes.fromhex("CC67") * 1024)[:2048]),
])
def test_conditioning_bounds_dsv_and_rolling_dc_across_all_textures(name, pat):
    lba = 64000
    block = np.tile(np.frombuffer(pat, dtype=np.uint8), (16, 1))
    cond = conditioning.condition_dvd_sectors(block, lba)
    diff = float(np.mean(cond != block))
    if name == "92":
        assert diff < 0.18
        # Verify zero contiguous 0x92 runs >= 6 bytes anywhere in the conditioned sectors.
        for s in range(16):
            row = cond[s]
            assert not any(np.all(row[i:i + 6] == 0x92) for i in range(2043))
    else:
        assert diff < 0.01

    iso_block = np.concatenate([cond[s] ^ dvd.MASKS[dvd.preset_index(lba + s)] for s in range(16)])
    rows = dsv_block.recording_rows(iso_block, lba)
    peak, ends, level = dsv_block.encode(rows)
    nrz = 2 * level - 1
    w512 = np.abs(np.convolve(nrz, np.ones(512) / 512, mode="valid"))
    w1488 = np.abs(np.convolve(nrz, np.ones(E.BITS_PER_FRAME) / E.BITS_PER_FRAME, mode="valid"))
    assert peak <= 45, (name, peak)
    assert float(np.mean(w512 > 0.08)) == 0.0, (name, w512.max())
    assert float(np.mean(w1488 > 0.05)) == 0.0, (name, w1488.max())


@pytest.mark.parametrize("media", ["dvd", "bd"])
def test_single_sector_invariance_and_bd_bounds(media):
    rng = np.random.default_rng(7)
    base = np.vstack([
        np.full((1, 2048), 0xA5, dtype=np.uint8),
        np.full((1, 2048), 0x92, dtype=np.uint8),
        rng.integers(0, 256, (10, 2048), dtype=np.uint8),
    ])
    start = 3051
    batch = conditioning.condition_sectors(base, start, media)
    for i in range(base.shape[0]):
        single = conditioning.condition_sectors(base[i], start + i, media)
        assert np.array_equal(batch[i], single)
    if media == "bd":
        assert float(np.mean(batch[0] != base[0])) < 0.01
        assert not np.array_equal(batch[0], batch[1])


@pytest.mark.parametrize("dsv_safe", [True, False])
def test_calib_rings_imagedisc_calibdisc_roundtrip(tmp_path, dsv_safe):
    # 1. calib
    cal_iso = tmp_path / f"cal-{dsv_safe}.iso"
    cal_layout = calib.CalLayout(s_range=0.002, s_step=0.002, start_mm=25.0, end_mm=28.0, groups=1, dsv_safe=dsv_safe).build()
    cal_spec = calib.write_iso(str(cal_iso), cal_layout, log=lambda *_: None)
    assert calib.CalLayout.load(cal_spec).dsv_safe is dsv_safe
    assert calib.verify_iso(str(cal_iso), cal_layout, samples=4) == []

    # 2. rings
    ring_iso = tmp_path / f"rings-{dsv_safe}.iso"
    ring_layout = rings.RingLayout(textures=("A5", "92", "CC67", "RND"), groups=2, ring_width_mm=0.5, dsv_safe=dsv_safe).build()
    ring_spec = rings.write_iso(str(ring_iso), ring_layout, log=lambda *_: None)
    assert rings.RingLayout.load(ring_spec).dsv_safe is dsv_safe
    assert rings.verify_iso(str(ring_iso), ring_layout, samples_per_ring=4) == []

    # 3. imagedisc (auto-detects dsv_safe from .image.json when dsv_safe=None)
    img_iso = tmp_path / f"img-{dsv_safe}.iso"
    pic = imagedisc.grid_design(r_min=26.0, r_max=28.0)
    spec_path = imagedisc.write_iso(str(img_iso), pic, 24.0 / 133.3e-6, 0.74e-3 / 133.3e-6, 133.3, 4096,
                                    dark="A5", light="92", log=lambda *_: None, dsv_safe=dsv_safe)
    assert json.loads(Path(spec_path).read_text(encoding="utf-8")).get("dsv_safe", False) is dsv_safe
    assert imagedisc.verify_iso(str(img_iso), pic, 24.0 / 133.3e-6, 0.74e-3 / 133.3e-6, 133.3, 4096,
                                dark="A5", light="92", samples=40) == []
    # Verify ISO9660 primary volume descriptor sector 16 stays valid ASCII 'CD001'
    with open(img_iso, "rb") as fh:
        fh.seek(16 * 2048)
        assert fh.read(6) == b"\x01CD001"

    # 4. calibdisc (BD)
    bd_iso = tmp_path / f"bd-{dsv_safe}.iso"
    bd_info = calibdisc.write(str(bd_iso), sectors=4096, rings=(26.0,), log=lambda *_: None, dsv_safe=dsv_safe)
    u, v = calibdisc.geometry()
    bd_pic = calibdisc.design(rings=(26.0,))
    assert imagedisc.verify_iso(str(bd_iso), bd_pic, u, v, 74.5, 4096, samples=20, media="bd") == []
    assert json.loads(Path(bd_info["spec"]).read_text(encoding="utf-8")).get("dsv_safe", False) is dsv_safe


def test_cli_dsv_safe_flag_and_checkdisc_opt_in(tmp_path):
    geo_dir = tmp_path / "geo"
    geo_dir.mkdir()
    summary = geo_dir / "summary.json"
    summary.write_text(json.dumps(dict(
        fit=dict(u=180045.0, v=5551.39, bit_nm_assumed=133.3, media="dvd",
                 measured_span_mm=[24.5, 57.5]),
        setup=dict(last_lba=511),
    )), encoding="utf-8")
    out_default = tmp_path / "chk-default.iso"
    out_on = tmp_path / "chk-on.iso"
    out_off = tmp_path / "chk-off.iso"
    _main(["checkdisc", "--geo", str(summary), "--sectors", "256", "--output", str(out_default)])
    _main(["checkdisc", "--geo", str(summary), "--sectors", "256", "--dsv-safe", "--output", str(out_on)])
    _main(["checkdisc", "--geo", str(summary), "--sectors", "256", "--no-dsv-safe", "--output", str(out_off)])
    assert "dsv_safe" not in json.loads(out_default.with_suffix(".image.json").read_text(encoding="utf-8"))
    assert json.loads(out_on.with_suffix(".image.json").read_text(encoding="utf-8"))["dsv_safe"] is True
    assert "dsv_safe" not in json.loads(out_off.with_suffix(".image.json").read_text(encoding="utf-8"))
    # Sectors 0..31 include ISO9660 volume descriptor timestamps; compare image payload bytes from sector 32+.
    assert out_default.read_bytes()[32 * 2048:] == out_off.read_bytes()[32 * 2048:]


def test_python_api_defaults_preserve_baseline_while_cli_defaults_are_off(tmp_path):
    assert calib.CalLayout().dsv_safe is False
    assert rings.RingLayout().dsv_safe is False

    pic = imagedisc.grid_design(r_min=26.0, r_max=28.0)
    img_iso = tmp_path / "api-default.iso"
    spec_path = imagedisc.write_iso(str(img_iso), pic, 24.0 / 133.3e-6, 0.74e-3 / 133.3e-6, 133.3, 256,
                                    dark="A5", light="B9", log=lambda *_: None)
    assert "dsv_safe" not in json.loads(Path(spec_path).read_text(encoding="utf-8"))

    bd_iso = tmp_path / "bd-default.iso"
    bd_info = calibdisc.write(str(bd_iso), sectors=256, rings=(26.0,), log=lambda *_: None)
    assert "dsv_safe" not in json.loads(Path(bd_info["spec"]).read_text(encoding="utf-8"))

    parser, _, _ = _build_parser()
    assert parser.parse_args(["rings"]).dsv_safe is False
    assert parser.parse_args(["rings", "--dsv-safe"]).dsv_safe is True
    assert parser.parse_args(["calib"]).dsv_safe is False
    assert parser.parse_args(["calib", "--dsv-safe"]).dsv_safe is True
    assert parser.parse_args(["image", "--geo", "x.json"]).dsv_safe is False
    assert parser.parse_args(["image", "--geo", "x.json", "--dsv-safe"]).dsv_safe is True
    assert parser.parse_args(["checkdisc", "--geo", "x.json"]).dsv_safe is False
    assert parser.parse_args(["checkdisc", "--geo", "x.json", "--dsv-safe"]).dsv_safe is True
    assert parser.parse_args(["calibdisc"]).dsv_safe is False
    assert parser.parse_args(["calibdisc", "--dsv-safe"]).dsv_safe is True

def test_image_default_matches_explicit_off_and_opt_in_changes_bytes(tmp_path):
    pic = imagedisc.grid_design(r_min=26.0, r_max=28.0)
    args = (24.0 / 133.3e-6, 0.74e-3 / 133.3e-6, 133.3, 1024)
    paths = {}
    for name, kw in (("default", {}), ("off", {"dsv_safe": False}), ("on", {"dsv_safe": True})):
        path = tmp_path / f"image-{name}.iso"
        imagedisc.write_iso(str(path), pic, *args, dark="A5", light="B9",
                            log=lambda *_: None, **kw)
        paths[name] = path
    payload = {name: path.read_bytes()[32 * dvd.SECTOR_BYTES:] for name, path in paths.items()}
    assert payload["default"] == payload["off"]
    assert payload["on"] != payload["off"]


def test_writer_owns_dsv_safe_sidecar_and_reads_only_json_booleans(tmp_path):
    pic = imagedisc.grid_design(r_min=26.0, r_max=28.0)
    path = tmp_path / "owned.iso"
    spec_path = imagedisc.write_iso(str(path), pic, 24.0 / 133.3e-6, 0.74e-3 / 133.3e-6,
                                    133.3, 256, dark="A5", light="B9", log=lambda *_: None,
                                    meta={"dsv_safe": "not-a-boolean"})
    document = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    assert "dsv_safe" not in document

    document["dsv_safe"] = "false"
    Path(spec_path).write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError, match="JSON boolean"):
        imagedisc.verify_iso(str(path), pic, 24.0 / 133.3e-6, 0.74e-3 / 133.3e-6,
                             133.3, 256, dark="A5", light="B9", samples=4, dsv_safe=None)


def test_calib_verify_recomputes_conditioned_band_bytes(tmp_path):
    layout = calib.CalLayout(s_range=0.002, s_step=0.002, start_mm=25.0, end_mm=28.0,
                             groups=1, dsv_safe=True).build()
    path = tmp_path / "cal-tampered.iso"
    calib.write_iso(str(path), layout, log=lambda *_: None)
    assert calib.verify_iso(str(path), layout, samples=4) == []

    with path.open("r+b") as fh:
        for start, end, band in calib.segments(layout):
            if band is None:
                continue
            for lba in range(start, end):
                fh.seek(lba * dvd.SECTOR_BYTES)
                payload = np.frombuffer(fh.read(dvd.SECTOR_BYTES), dtype=np.uint8)
                rec = dvd.recorded(payload, lba)
                changed = np.where(rec == 0x92, np.uint8(0x5F), rec)
                fh.seek(lba * dvd.SECTOR_BYTES)
                fh.write((changed ^ dvd.MASKS[dvd.preset_index(lba)]).tobytes())

    problems = calib.verify_iso(str(path), layout, samples=4)
    assert problems
    assert any("run guard" in problem for problem in problems)
