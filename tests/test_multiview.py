import json
import os
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image
import pytest

from discprobe.synth.multiview import PIXEL_MM, solve
from discprobe.synth.multiview_field import MultiviewField
from discprobe.synth.testdisc_t3 import BLACK
from test_synth_layout import stub_dictionary


def _views():
    rgba = np.full((5, 5, 4), 65535, np.uint16)
    rgba[1:4, :, 1] = 24000
    return rgba, rgba[:, ::-1].copy(), rgba.transpose(1, 0, 2).copy()


def _cli(*args):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", "-m", "discprobe", *map(str, args)],
                          text=True, encoding="utf-8", capture_output=True, check=True)


def test_multiview_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("DISCPROBE_WORKERS", "1")
    paths = []
    for i, view in enumerate(_views()):
        path = tmp_path / f"view-{i}.png"
        assert cv2.imwrite(str(path), view[..., [2, 1, 0, 3]])
        paths.append(path)
    poses = tmp_path / "poses.json"
    poses.write_text(json.dumps({"orbit": [-2.193, 0.426, 3.833], "pose_delta": [0.307, 0.3941, 0.506]}), encoding="utf-8")
    params = tmp_path / "render.json"
    params.write_text(json.dumps({"res": [5, 5], "view_h": 5, "frame": [5, 5], "canvas_mm": [0.2, 0.2]}), encoding="utf-8")
    layers = tmp_path / "picture.npz"
    _cli("synth-multiview", *paths, "--poses", poses, "--render-params", params, "--patch", 0, 0,
         "--fade-views", 1, 0.7, 0.4, "--mode", "free", "--workers", 2, "--output", layers)
    report = json.loads(layers.with_suffix(".report.json").read_text(encoding="utf-8"))
    assert report["lit_pixels"] == 36
    assert report["brightness_limit"] == report["lit_free"] > report["lit"] > 0
    with np.load(layers) as data:
        assert data["ach"].shape == (6, 6, 3, 3)
        assert data["ach"][..., 1].max() > 0
        np.testing.assert_allclose(data["picture__w"].sum(-1), 1, rtol=0, atol=2e-7)

    geo = tmp_path / "summary.json"
    fit = dict(u=38.6 / 0.0001333, v=5.5, bit_nm_assumed=133.3, media="dvd")
    geo.write_text(json.dumps({"fit": fit}), encoding="utf-8")
    correction = tmp_path / "correction.json"
    correction.write_text(json.dumps({"radius_valid_mm": [25, 55], "poly_in_x": [90]}), encoding="utf-8")
    target = tmp_path / "target.npz"
    preview = tmp_path / "target.png"
    _cli("synth-multiview-target", "--layers", layers, "--geo", geo, "--correction", correction,
         "--allow-no-photo-l", "--count", 64, "--output", target, "--preview", preview)
    with Image.open(preview) as image:
        assert image.getpixel((600, 130)) == (230, 230, 220)  # 12 o'clock, r ≈ 47 mm
    with np.load(target) as data:
        active = int(np.count_nonzero(data["freq"]))
        assert active > 0
        assert json.loads(str(data["meta"]))["design"]["arrow"]["texture"] == "RND"
    real_dictionary = os.environ.get("DP_MULTIVIEW_DICTIONARY")
    dictionary = Path(real_dictionary) if real_dictionary else stub_dictionary(tmp_path / "dict.npz")
    iso = tmp_path / "sample.iso"
    run = _cli("synth-image", "--target", target, "--dict", dictionary, "--geo", geo, "--correction", correction, "--output", iso)
    assert "Sampled sectors verified" in run.stdout
    spec = json.loads(iso.with_suffix(".image.json").read_text(encoding="utf-8"))
    assert spec["verification"]["sectors_checked"] == 59
    try:
        run = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "-m", "discprobe.synth.verify", str(iso), str(target), "--blocks", "2"],
            text=True, encoding="utf-8", capture_output=True, check=True)
        verification = json.loads(run.stdout)
        assert verification["sample_lbas"] and verification["design_frames"] > 0
        print(f"{active} active grating slots, {spec['verification']['sectors_checked']} sector checks, "
              f"ECC blocks {verification['sample_lbas']}, {verification['design_frames']} grating frames")
    finally:
        iso.unlink()


def test_arrays_rotation_and_alignment_marks(tmp_path):
    views = _views()
    result = solve(views, (-2.193, 0.426, 3.833), size_mm=(3 * PIXEL_MM, 3 * PIXEL_MM), centre_mm=(0, 38.6),
                   mode="colour", fade_views=(1, 0.7, 0.4))
    assert result.report["lit_pixels"] == 9
    first, second = tmp_path / "top.npz", tmp_path / "right.npz"
    result.save(first, name="top")
    result.save(second, name="right", rotation_cw_deg=90)
    field = MultiviewField([first, second])
    radius = np.array([38.6, 38.6, 38.6, 46, 52])
    angles = np.radians([90, 0, 180, 90, 225])
    samples = field(radius, angles)
    assert (samples.period_cb[:2] > 0).all()
    assert samples.period_cb[0] == samples.period_cb[1]
    assert samples.period_cb[2:].tolist() == [0, 0, 0]
    assert samples.tex[2:].tolist() == [-1, field.textures.index("RND"), -1]
    assert field.stamp_zone(radius, angles)[-1]
    assert [row["rotation_cw_deg"] for row in field.metadata()["pictures"]] == [0, 90]


def test_empty_and_bad_view_inputs():
    view = np.zeros((2, 2, 4), dtype=np.float32)
    settings = dict(size_mm=(2 * PIXEL_MM, 2 * PIXEL_MM), centre_mm=(0, 38.6))
    result = solve([view], [0.426], **settings)
    assert result.report["lit_pixels"] == 0
    assert result.report["lum_abs_err_rel"] is None
    assert np.all(result.idx[..., 0] == len(result.periods_cb))
    assert not result.ach.any()
    with pytest.raises(ValueError, match="strictly increasing"):
        solve([view, view], [0, 0], **settings)
    with pytest.raises(ValueError, match="fade multiplier"):
        solve([view], [0.426], fade_views=[1, 1], **settings)


def test_background_control_arcs_and_stamp_priority(tmp_path):
    layer = tmp_path / "empty.npz"
    np.savez_compressed(layer, periods_cb=[9.0], background=BLACK, names=np.array([], dtype=str))
    mixes = tmp_path / "mixes.json"
    mixes.write_text(json.dumps({"mixes": {"dark": {"textures": [[BLACK, 1]]}}}), encoding="utf-8")
    field = MultiviewField(layer, mixes=mixes, background="dark", controls=["dark"] * 4)
    radius = np.array([45, 45, 45, 49.8, 47])
    bearings = np.array([197, 188.5, 90, 212.25, 0])
    samples = field(radius, np.radians(90 - bearings))
    assert samples.period_cb.tolist() == [0] * 5
    assert samples.tex.tolist() == [-1, 0, 0, -1, field.textures.index("RND")]
