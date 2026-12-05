"""Regression tests for Branch 7 (photo, scan, editor, works, library, console, and CLI fixes)."""

from __future__ import annotations

import base64
import json
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest
from PIL import Image

from discprobe import (
    __main__ as cli,
    beaconread,
    calscan,
    console,
    editor_ops,
    editor_preview,
    guide,
    library,
    pcal,
    photo,
    scan,
    tiledisc,
    tilephoto,
    tilescan,
    works,
)


def test_pcal_not_modified_against_base():
    assert callable(pcal.read_photo)
    repo = Path(__file__).resolve().parents[1]
    if (repo / ".git").exists():
        for ref in ("upstream/dev/1.0.0", "origin/dev/1.0.0"):
            has_ref = subprocess.run(["git", "rev-parse", "--verify", "--quiet", ref], cwd=repo)
            if has_ref.returncode == 0:
                res = subprocess.run(["git", "diff", "--quiet", ref, "--", "discprobe/pcal.py"], cwd=repo)
                assert res.returncode == 0
                return


def test_lan_ips_falls_back_to_udp_route_when_getaddrinfo_has_no_private_lan(monkeypatch):
    def make_sock(ip):
        class FakeSock:
            def __enter__(self):
                return self
            def __exit__(self, *a):
                pass
            def connect(self, addr):
                pass
            def getsockname(self):
                return (ip, 12345)
        return lambda *a, **k: FakeSock()

    monkeypatch.setattr(photo.socket, "socket", make_sock("192.168.1.42"))

    # OSError from getaddrinfo keeps returning [] (contract tested in test_photo.py).
    monkeypatch.setattr(photo.socket, "getaddrinfo", lambda *a, **k: (_ for _ in ()).throw(OSError("dns down")))
    assert photo.lan_ips() == []

    # When getaddrinfo succeeds yet yields zero private LAN addresses, fall back to the UDP route candidate.
    monkeypatch.setattr(photo.socket, "getaddrinfo", lambda *a, **k: [])
    assert photo.lan_ips() == ["192.168.1.42"]

    # Even if getaddrinfo only returns 127.0.1.1 (Debian/Ubuntu /etc/hosts), UDP route still returns 10.x.
    monkeypatch.setattr(photo.socket, "getaddrinfo",
                        lambda *a, **k: [(2, 1, 6, "", ("127.0.1.1", 0))])
    monkeypatch.setattr(photo.socket, "socket", make_sock("10.0.0.8"))
    assert photo.lan_ips() == ["10.0.0.8"]


def test_photo_analyze_handles_cv2_and_zero_division(tmp_path, monkeypatch):
    run = tmp_path / "geo-H-20260101-000000"
    run.mkdir()
    (run / "summary.json").write_text(json.dumps({
        "fit": {"media": "dvd", "u": 180000.0, "v": 5.5, "bit_nm_assumed": 133.3},
        "identity": {"drive": "TEST"},
    }), encoding="utf-8")
    p1 = tmp_path / "a.png"
    p2 = tmp_path / "b.png"
    Image.new("RGB", (32, 32), (10, 20, 30)).save(p1)
    Image.new("RGB", (32, 32), (20, 30, 40)).save(p2)

    class FakeCvError(Exception):
        __module__ = "cv2.error"

    calls = {"n": 0}

    def bad_read(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise ZeroDivisionError("division by zero")
        raise FakeCvError("OpenCV(4.x) error")

    monkeypatch.setattr(pcal, "read_photo", bad_read)
    res = photo.analyze(run, "dvd", [("a", str(p1)), ("b", str(p2))])
    assert [row["status"] for row in res["per_photo"]] == ["unreadable_image", "unreadable_image"]


def test_photo_store_manual_alignment_serializes_per_alignment(tmp_path):
    run = tmp_path / "geo-H-20260101-000000"
    photos_dir = run / "photos"
    photos_dir.mkdir(parents=True)
    img_id = "0" * 32
    Image.new("RGB", (64, 64), (100, 100, 100)).save(photos_dir / f"{img_id}.png")
    (photos_dir / f"{img_id}.json").write_text(json.dumps({
        "id": img_id, "name": "test.png", "url": f"/api/photos/{run.name}/{img_id}",
        "time": 1.0, "content_type": "image/png",
    }), encoding="utf-8")

    active = {"n": 0, "overlap": 0}

    class FakeAlignment:
        token = "tok1"
        limit_mm = 30.0
        width = 64
        height = 64

        def score(self, offset, angle):
            active["n"] += 1
            if active["n"] > 1:
                active["overlap"] += 1
            time.sleep(0.03)
            active["n"] -= 1
            return {"ok": True}

    fake = FakeAlignment()
    store = photo.PhotoStore(tmp_path)
    store._alignment_cache = SimpleNamespace(get=lambda *a: fake)
    args = {"action": "score", "run": run.name, "photo": img_id, "token": "tok1", "L_mm": 0.0, "c_deg": 0.0}
    threads = [threading.Thread(target=lambda: store.manual_alignment(args)) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert active["overlap"] == 0


def test_tiledisc_scale_numbers_works_without_windows_font():
    labels = np.zeros((tiledisc.SIZE, tiledisc.SIZE), dtype=np.uint8)
    # Force fallback away from nonexistent Windows font path:
    tiledisc._scale_numbers(labels, (25.0, 29.0), font=r"Z:\definitely\missing\font.ttc")
    assert labels.any()


def test_tiledisc_prefers_previous_windows_scale_font(monkeypatch):
    from pathlib import Path
    from PIL import ImageFont

    chosen = []
    monkeypatch.setattr(Path, "is_file", lambda self: str(self).lower().endswith(("msyhbd.ttc", "archivo-vf.ttf")))
    monkeypatch.setattr(ImageFont, "truetype", lambda path, size: chosen.append(str(path)) or object())
    tiledisc._load_scale_font(None, 12)
    assert chosen and chosen[0].lower().endswith("msyhbd.ttc")

    chosen.clear()
    monkeypatch.setattr(Path, "is_file", lambda self: str(self).lower().endswith("archivo-vf.ttf"))
    tiledisc._load_scale_font(None, 12)
    assert chosen and chosen[0].lower().endswith("archivo-vf.ttf")


def test_pcal_formal_sigma_is_unavailable_when_unconstrained():
    from discprobe import pcal_assist

    assert pcal_assist._formal_sigma(np.diag([1.0, 4.0]), 1) == 2.0
    assert pcal_assist._formal_sigma(np.zeros((2, 2)), 1) is None
    assert pcal_assist._formal_sigma(None, 1) is None


def test_calscan_report_omits_sigmas_from_invalid_covariance():
    layout = SimpleNamespace(u0=180000.0, v0=5.5, bit_nm=133.3, phases_deg=(0.0, 0.0))

    def report(cov):
        return calscan._report(180000.0, 5.5, cov, (180000.0, 5.5), layout, lambda r: 0)

    # A negative or non-finite diagonal is an invalid variance, not zero uncertainty:
    # the affected sigma is omitted while the usable one is still reported.
    out = report(np.diag([-1.0, 4.0]))
    assert "u_sigma" not in out and out["v_sigma"] == 2.0
    out = report(np.diag([1.0, float("nan")]))
    assert out["u_sigma"] == 1.0 and "v_sigma" not in out
    out = report(np.diag([float("nan"), -1.0]))
    assert not {"u_sigma", "v_sigma", "angle_sigma_deg"} & set(out)
    # Positive diagonals can still give the angle a negative variance when the
    # covariance is indefinite; that sigma is omitted too.
    out = report(np.array([[1.0, -20000.0], [-20000.0, 1.0]]))
    assert "angle_sigma_deg" not in out
    assert out["u_sigma"] == 1.0 and out["v_sigma"] == 1.0


def test_editor_ops_validation_and_native_colour_codes(tmp_path):
    from discprobe import editor_colour
    doc = {
        "format": "disc-probe design",
        "version": 2,
        "media": "dvd",
        "cell": 0.02,
        "annulus_mm": [24, 58],
        "maskGrid": editor_ops.grid(16),
        "materials": [{"id": "background", "spec": "B9", "rgb": [205, 200, 190]},
                      {"id": "dark", "spec": "A5", "rgb": [40, 40, 40]}],
        "layers": [{
            "id": 1, "kind": "image", "visible": True, "locked": False, "opacity": 1.0,
            "x": 0, "y": 0, "width": 80, "rot": 0, "w": 0,
            "raster": {"width": -2, "height": -2, "rgba": base64.b64encode(bytes(16)).decode()},
        }],
        "selections": [],
        "assignments": [],
    }
    with pytest.raises(ValueError, match="layer transform"):
        editor_ops.validate(doc)

    for bad_w in (-1.0, float("nan"), float("inf")):
        doc["layers"][0]["w"] = bad_w
        with pytest.raises(ValueError, match="layer transform"):
            editor_ops.validate(doc)

    doc["layers"][0].pop("w")
    for bad_h in (0, -5, float("nan")):
        doc["layers"][0]["h"] = bad_h
        with pytest.raises(ValueError, match="layer transform"):
            editor_ops.validate(doc)

    doc["layers"][0].pop("h")
    for bad_width in (0, -10, float("inf")):
        doc["layers"][0]["width"] = bad_width
        with pytest.raises(ValueError, match="layer transform"):
            editor_ops.validate(doc)
    doc["layers"][0]["width"] = 80

    for bad_height in (0, -10, float("nan")):
        doc["layers"][0]["height"] = bad_height
        with pytest.raises(ValueError, match="layer height"):
            editor_ops.validate(doc)
    doc["layers"][0].pop("height")

    with pytest.raises(ValueError, match="raster dimensions"):
        editor_ops.validate(doc)

    # Cropped layers wider/taller than 240 mm are intentionally allowed.
    cropped_doc = json.loads(json.dumps(doc))
    cropped_doc["layers"][0]["width"] = 320.0
    cropped_doc["layers"][0]["height"] = 300.0
    cropped_doc["layers"][0]["raster"] = {"width": 2, "height": 2, "rgba": base64.b64encode(bytes(16)).decode()}
    editor_ops.validate(cropped_doc)


def test_editor_native_raster_sharp_edge_keeps_source_codes():
    from unittest.mock import patch

    from discprobe import editor_colour

    grey = lambda lightness: editor_colour.WHITE * ((lightness + 16) / 116) ** 3
    xyz = np.array([
        [editor_colour.WHITE, editor_colour.WHITE],
        [editor_colour.WHITE, editor_colour.WHITE],
        [grey(30), grey(30)],
        [grey(75), grey(75)],
    ])
    palette = {
        "specs": {"B9": 0, "A5": 1, "8B00": 2, "92": 3},
        "delta": np.array([0.0, 1.5]),
        "xyz": xyz,
        "fitted": True,
        "source_key": "test",
    }
    mats = [
        {"id": "background", "spec": "B9", "rgb": [205, 200, 190]},
        {"id": "dark", "spec": "A5", "rgb": [40, 40, 40]},
        {"id": "m0", "spec": "8B00"},
        {"id": "m1", "spec": "92"},
    ]
    # A two-pixel source with a hard black/white edge, and an 8x8 native raster
    # carrying the same edge. The native path must not re-quantize the colours:
    # it used to remap every native pixel to a neutral edge level.
    preview_rgba = np.zeros((2, 2, 4), dtype=np.uint8)
    preview_rgba[..., 3] = 255
    preview_rgba[:, 0, :3] = 0
    preview_rgba[:, 1, :3] = 255

    class FakeExact:
        side = 8

        def row(self, xs, ys):
            out = np.zeros((len(xs), 4), dtype=np.uint8)
            out[:, 3] = 255
            out[xs >= 4, :3] = 255
            return out

    doc = {
        "format": "disc-probe design",
        "version": 2,
        "media": "dvd",
        "cell": 0.02,
        "annulus_mm": [24, 58],
        "maskGrid": editor_ops.grid(8),
        "scene": {"rig": {"phone": "iphone17pro", "height": "30"}},
        "materials": mats,
        "layers": [{
            "id": 1, "kind": "image", "visible": True, "locked": False, "opacity": 1.0,
            "x": 0, "y": 0, "width": 120, "height": 120, "rot": 0,
            "raster": {"width": 2, "height": 2, "rgba": base64.b64encode(preview_rgba.tobytes()).decode()},
        }],
        "selections": [],
        "assignments": [{"id": "c1", "layer": 1, "colour": {"materials": ["m0", "m1"], "dither": "nearest"}}],
    }
    native = {1: FakeExact()}
    with_native = editor_ops._compose(doc, editor_ops.grid(8), None, palette, native)
    without_native = editor_ops._compose(doc, editor_ops.grid(8), None, palette, {})
    assert np.array_equal(with_native, without_native)
    # The hard edge survives: the two halves do not collapse to one material.
    assert np.any(with_native[:, :4] != with_native[:, 4:])


def test_editor_native_raster_1024_repro_keeps_source_codes():
    from discprobe import editor_colour

    grey = lambda lightness: editor_colour.WHITE * ((lightness + 16) / 116) ** 3
    palette = {
        "specs": {"B9": 0, "A5": 1, "8B00": 2, "92": 3},
        "delta": np.array([0.0, 1.5]),
        "xyz": np.array([
            [editor_colour.WHITE, editor_colour.WHITE],
            [editor_colour.WHITE, editor_colour.WHITE],
            [grey(30), grey(30)],
            [grey(75), grey(75)],
        ]),
        "fitted": True,
        "source_key": "test",
    }
    mats = [
        {"id": "background", "spec": "B9", "rgb": [205, 200, 190]},
        {"id": "dark", "spec": "A5", "rgb": [40, 40, 40]},
        {"id": "m0", "spec": "8B00"},
        {"id": "m1", "spec": "92"},
    ]
    # The 1024x1024 native raster carries detail the 8x8 placement preview cannot:
    # a diagonal black/white edge. Re-quantizing native pixels through the colour
    # table used to drift the composed edge away from the preview's source codes.
    side = 1024
    ys, xs = np.mgrid[0:side, 0:side]
    native_rgba = np.where(xs + ys >= side, 255, 0).astype(np.uint8)
    preview = np.array(Image.fromarray(native_rgba).resize((8, 8), Image.Resampling.LANCZOS))
    preview_rgba = np.zeros((8, 8, 4), dtype=np.uint8)
    preview_rgba[..., 3] = 255
    preview_rgba[..., :3] = preview[..., None]

    class FakeExact:
        side = 1024

        def row(self, xs, ys):
            out = np.zeros((len(xs), 4), dtype=np.uint8)
            out[:, 3] = 255
            out[:, :3] = native_rgba[np.clip(ys, 0, side - 1), np.clip(xs, 0, side - 1)][:, None]
            return out

    doc = {
        "format": "disc-probe design",
        "version": 2,
        "media": "dvd",
        "cell": 0.02,
        "annulus_mm": [24, 58],
        "maskGrid": editor_ops.grid(side),
        "scene": {"rig": {"phone": "iphone17pro", "height": "30"}},
        "materials": mats,
        "layers": [{
            "id": 1, "kind": "image", "visible": True, "locked": False, "opacity": 1.0,
            "x": 0, "y": 0, "width": 120, "height": 120, "rot": 0,
            "raster": {"width": 8, "height": 8, "rgba": base64.b64encode(preview_rgba.tobytes()).decode()},
        }],
        "selections": [],
        "assignments": [{"id": "c1", "layer": 1, "colour": {"materials": ["m0", "m1"], "dither": "nearest"}}],
    }
    native = {1: FakeExact()}
    with_native = editor_ops._compose(doc, editor_ops.grid(side), None, palette, native)
    without_native = editor_ops._compose(doc, editor_ops.grid(side), None, palette, {})
    assert np.array_equal(with_native, without_native)
    # The edge stays a single step between the two picture materials. Row 768
    # (y = +30 mm) crosses it inside the writable annulus: 8B00 (index 2) below,
    # 92 (index 3) above, with no intermediate material in between.
    row = with_native[768]
    assert row[100] == 2 and row[900] == 3
    changes = np.flatnonzero(row[1:] != row[:-1]) + 1
    assert any(row[k - 1] == 2 and row[k] == 3 for k in changes)


def test_editor_preview_swatches_cache_includes_texlib_token(monkeypatch):
    from discprobe import texlib
    tokens = ["tok-a", "tok-b"]
    current = {"idx": 0}
    monkeypatch.setattr(texlib, "library", lambda: {"token": tokens[current["idx"]]})
    monkeypatch.setattr(editor_preview.simulate_a3, "tables", lambda: {"source_key": "builtin"})
    monkeypatch.setattr(editor_preview.Renderer, "texture_swatches",
                        lambda self, lib, pose: {"signature": lib["token"], "materials": [], "colours": {}})
    r = editor_preview.Renderer()
    first = r.swatches()
    current["idx"] = 1
    second = r.swatches()
    assert first["signature"] == "tok-a" and second["signature"] == "tok-b"


def test_scan_tilescan_tilephoto_calscan_and_beaconread_guards(tmp_path, monkeypatch):
    # tilescan.destripe zero median
    zero_rgb = np.zeros((300, 32, 3), dtype=np.float32)
    out_img, flag = tilescan.destripe(zero_rgb, 10.0, 20.0)
    assert not flag and out_img is zero_rgb

    # scan.fit_axis_ellipse guards <4 pts and degenerate collinear pts
    with pytest.raises(RuntimeError, match="ellipse"):
        scan.fit_axis_ellipse(np.zeros((3, 2)))
    with pytest.raises(RuntimeError, match="ellipse"):
        scan.fit_axis_ellipse(np.column_stack([np.arange(10.0), np.arange(10.0)]))

    # tilephoto guards
    with pytest.raises(RuntimeError, match="too few"):
        tilephoto.ransac_ellipse(np.zeros((5, 2)))
    with pytest.raises(ValueError, match="ellipse"):
        tilephoto.conic_ellipse(np.diag([1.0, -1.0, -1.0]))
    sc = tilephoto.Scorer(np.zeros((8, 8), dtype=np.float32), np.zeros((8, 8), dtype=np.uint8), ["RND", "A5", "92"])
    assert np.all(sc.predicted(np.zeros((3, 3))) == 0)

    # A full-rank fit keeps a real covariance.
    bands = [{
        "index": 0, "group": "A", "s": 0.0, "rms_deg": 0.5, "n_mid": 1e6,
        "n": np.linspace(1e6, 2e6, 8), "delta": np.zeros(8),
    }, {
        "index": 1, "group": "A", "s": 0.0, "rms_deg": 0.5, "n_mid": 1e6,
        "n": np.linspace(1e6, 2e6, 8), "delta": np.zeros(8),
    }]
    layout = SimpleNamespace(u0=180000.0, v0=5.5, bit_nm=133.3, phases_deg=(0.0, 0.0))
    u, v, c, cov, status = calscan.fine_fit(bands, 180000.0, 5.5, layout)
    assert np.isfinite(u) and np.isfinite(v)
    assert cov is not None and cov.shape == (2, 2)
    assert np.all(np.isfinite(cov)) and np.all(np.diag(cov) > 0)
    report = calscan._report(u, v, cov, (u, v), layout, lambda r: 0)
    assert report["u_sigma"] > 0 and report["v_sigma"] > 0

    # Both bands at n=0 leave u and v unconstrained: no covariance, and no zero-sigma claims.
    zero = lambda i: {"index": i, "group": "A", "s": 0.0, "rms_deg": 0.5, "n_mid": 0.0,
                      "n": np.zeros(8), "delta": np.zeros(8)}
    u, v, c, cov, status = calscan.fine_fit([zero(0), zero(1)], 180000.0, 5.5, layout)
    assert cov is None
    report = calscan._report(u, v, cov, (u, v), layout, lambda r: 0)
    assert "u_sigma" not in report and "v_sigma" not in report and "angle_sigma_deg" not in report

    # beaconread.read_disc calls edge_map and find_bullseyes only once
    counts = {"edges": 0, "bull": 0}
    monkeypatch.setattr(beaconread, "edge_map", lambda rgb: (counts.__setitem__("edges", counts["edges"] + 1) or np.zeros((10, 10)), np.zeros((10, 10, 3))))
    monkeypatch.setattr(beaconread, "find_bullseyes", lambda edges, px: counts.__setitem__("bull", counts["bull"] + 1) or [])
    monkeypatch.setattr(beaconread, "_read_tiles_from", lambda *a, **k: [{"strong": True, "ring": 0, "sector": 0, "finders_px": {"A": [0, 0], "B": [1, 0], "C": [0, 1]}}] * 2)
    monkeypatch.setattr(beaconread, "read_guided", lambda *a, **k: [])
    beaconread.read_disc(np.zeros((10, 10, 3), dtype=np.uint8), 10.0, passes=1)
    assert counts == {"edges": 1, "bull": 1}


def test_works_reentrant_lock_and_library_delete_cleanup(tmp_path, monkeypatch):
    store = works.Store(tmp_path / "results")
    with store._locked():
        with store._locked():
            pass

    (tmp_path / "catalogue.json").write_text("{}", encoding="utf-8")
    lib = library.Library(tmp_path, tmp_path / "results", store=store)
    monkeypatch.setattr(lib, "_plan", lambda ident, deleting=False: {
        "id": "batch-1", "name": "B", "files": [], "retained": [], "works": [], "revision": "rev1",
    })
    monkeypatch.setattr(lib, "_transition", lambda *a, **k: (_ for _ in ()).throw(OSError("simulated move fail")))
    with pytest.raises(OSError, match="simulated move fail"):
        lib.delete("batch-1", with_works=False)
    assert list((tmp_path / "results" / ".trash").iterdir()) == []


def test_console_palette_cursor_isolation_and_screen_history(tmp_path):
    plan = guide.workflow("dvd", str(tmp_path / "results"), notes=True)
    cmds = [("info", "d"), ("geo", "d"), ("image", "d"), ("burn", "d"), ("checkdisc", "d"), ("verify", "d")]
    app = console.Console(plan, commands=cmds, out=str(tmp_path / "results"))
    app.row = 3
    app.handle(":")  # home -> palette
    assert app.screen == "palette"
    assert app.palette_row == 0 and app.row == 3

    for _ in range(5):
        app.handle("down")
    assert app.palette_row > 0 and app.row == 3

    app.handle("enter")  # palette -> command
    assert app.screen == "command"
    app.handle("?")      # command -> keys
    assert app.screen == "keys"
    app.handle("esc")    # keys -> command
    assert app.screen == "command"
    app.handle("esc")    # command -> palette
    assert app.screen == "palette"
    app.handle("esc")    # palette -> home
    assert app.screen == "home"
    assert app.row == 3

    # Test home -> step -> : (palette) -> enter (command) -> ? (keys) -> esc x 4 -> home
    app.handle("enter")  # home -> step
    assert app.screen == "step"
    app.handle(":")      # step -> palette
    assert app.screen == "palette"
    app.handle("enter")  # palette -> command
    assert app.screen == "command"
    app.handle("?")      # command -> keys
    assert app.screen == "keys"
    app.handle("esc")
    assert app.screen == "command"
    app.handle("esc")
    assert app.screen == "palette"
    app.handle("esc")
    assert app.screen == "step"
    app.handle("esc")
    assert app.screen == "home"

    # Test home -> step -> e (edit) -> esc (step) -> esc (home)
    run_row = next(i for i, t in enumerate(app.plan.tasks) if t.action == "run")
    app.row = run_row
    app.handle("enter")  # home -> step
    assert app.screen == "step"
    app.handle("e")      # step -> edit
    assert app.screen == "edit"
    app.handle("esc")    # edit -> step
    assert app.screen == "step"
    app.handle("esc")    # step -> home
    assert app.screen == "home"


def test_cmd_beacons_rejects_cd_and_audio_fits(tmp_path):
    geo = tmp_path / "summary.json"
    geo.write_text(json.dumps({"fit": {"media": "cd", "u": 90000.0, "v": 5.5, "bit_nm_assumed": 277.66}}), encoding="utf-8")
    args = SimpleNamespace(geo=str(geo), output=str(tmp_path / "b.iso"), correction=None,
                           reading_drive=None, drive=None, completion_sectors=None)
    with pytest.raises(SystemExit, match="CD"):
        cli.cmd_beacons(args)

    geo.write_text(json.dumps({"fit": {"media": "dvd", "track": "audio", "u": 180000.0, "v": 5.5, "bit_nm_assumed": 133.3}}), encoding="utf-8")
    with pytest.raises(SystemExit, match="audio"):
        cli.cmd_beacons(args)
