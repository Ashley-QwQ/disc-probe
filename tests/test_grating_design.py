"""Portable grating works through the HTTP and CLI entry points, without a drive."""
import base64
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread

from PIL import Image
import pytest

from discprobe import webui
from test_gratingcard import optical_fixture, small_geometry


def work():
    def layer(id, name, x, angle, rgba, visible):
        return dict(id=id, name=name, group="tilt", kind="image", x=x, y=0, width=2.36, angle=angle,
                    visible=visible, raster=dict(width=2, height=1,
                                                 rgba=base64.b64encode(bytes(rgba) * 2).decode("ascii")))

    return dict(format="disc-probe design", version=2, media="dvd", groups=[dict(id="tilt", mode="grating", axis="y")],
                layers=[layer(1, "Lower", 38.4, 6, (230, 80, 60, 255), True),
                        layer(2, "-Upper\n", 39.6, 0, (20, 140, 200, 255), False)])


def test_grating_compose_http_handoff(tmp_path):
    backend = webui.Backend(tmp_path, drive_provider=lambda: [])
    with webui.Server(backend, 0) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)

        def post(document, kind="application/json"):
            conn.request("POST", "/api/grating-compose", json.dumps(document), {"Content-Type": kind})
            response = conn.getresponse()
            return response.status, json.loads(response.read())

        try:
            status, result = post(work())
            assert status == 200, result
            assert (result["axis"], result["angles"], result["titles"]) == ("y", [0, 6], ["Upper", "Lower"])
            assert result["centre"] == pytest.approx([39, 0])
            assert result["width"] == pytest.approx(3.6)
            argv, drive = webui.command(dict(action="gratingcard", media="dvd", args={
                **result, "geo": "geometry.json", "output": "iso/card.iso"}), tmp_path, [])
            assert drive is None
            frames = [Path(path) for path in argv[argv.index("gratingcard") + 1:][:2]]
            for path, colour, empty, covered in zip(frames, [(20, 140, 200, 255), (230, 80, 60, 255)],
                                                      [5, 55], [55, 5], strict=True):
                with Image.open(path) as image:
                    assert image.size == (60, 20)
                    assert image.getpixel((covered, 10)) == colour
                    assert image.getpixel((empty, 10)) == (0, 0, 0, 0)
            assert post(work(), "text/plain")[0] == 415
            assert post({**work(), "media": "cd"})[0] == 400
            bad = work()
            del bad["layers"][0]["raster"]
            bad["layers"][0].update(shape={"type": "rectangle"}, picture="data:image/png;base64,bm8=")
            assert post(bad)[0] == 400
            assert set((tmp_path / webui.GRATING_DIR).iterdir()) == set(frames)
        finally:
            conn.close()
            backend.close()
            server.shutdown()
            thread.join()


@pytest.mark.parametrize("change", ["angle", "outside", "files", "no_group", "off_disc"])
def test_grating_rejects_unusable_works(change):
    from discprobe.grating_design import prepare

    document = work()
    if change == "angle":
        document["layers"][0]["angle"] = 0
    elif change == "outside":
        document["layers"][0]["group"] = "other"
        document["layers"].append({**document["layers"][1], "id": 3, "angle": -2.5})
    elif change == "files":
        document["files"] = {"where": "inner", "count": 1}
    elif change == "no_group":
        document["groups"] = []
    elif change == "off_disc":
        for layer in document["layers"]:
            layer["x"] = 90
    with pytest.raises(ValueError):
        prepare(document)


def test_grating_cli_builds_iso_using_saved_geometry(tmp_path):
    lookup, gates = optical_fixture(tmp_path)
    geo = tmp_path / "geometry.json"
    small_geometry(geo)
    design = tmp_path / "card.discdesign"
    design.write_text(json.dumps({**work(), "geo": geo.name}), encoding="utf-8")
    output = tmp_path / "card.iso"
    child = subprocess.run([sys.executable, "-X", "utf8", "-B", "-m", "discprobe", "--lang", "en",
                            "gratingcard", "--design", str(design), "--lookup", str(lookup),
                            "--channel-checks", str(gates), "--output", str(output), "--json"],
                           env={**os.environ, "DISC_PROBE_NO_DRIVES": "1", "DISCPROBE_HOME": str(tmp_path)},
                           capture_output=True, encoding="utf-8", timeout=100)
    assert child.returncode == 0, child.stdout + child.stderr
    result = json.loads(child.stdout)
    assert result["verified"] and output.stat().st_size > 20 * 2048
    assert result["axis"] == "y"
    assert result["views"] == [{"angle_deg": 0, "picture": "Upper"}, {"angle_deg": 6, "picture": "Lower"}]
