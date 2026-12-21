"""A real service for test_iso_recipes_browser.mjs: images made, cleared and made again by the core; no drive is opened."""
import base64
import io
import json
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
root = Path(sys.argv[1]).resolve()
root.mkdir(parents=True, exist_ok=True)
os.environ.update(DISCPROBE_HOME=str(root), DISCPROBE_WORKERS="1")
for name in ("DISCPROBE_KEEP_ISOS", "DISCPROBE_DISCLAB"):
    os.environ.pop(name, None)
os.chdir(root)

import numpy as np
from PIL import Image, ImageDraw
from discprobe import guide, iso_recipes, webui, works
from test_dense_resume import saved_run
from test_iso_recipes import geometry, ready

guide.optical_drives = lambda: []


def measurements():
    """The same batch twice: a good run, then one whose angle correction did not pass (same disc, can continue)."""
    new = root / "results" / "geo-E-20261215-100000"
    saved_run(new, "dvd")
    summary = json.loads((new / "summary.json").read_text(encoding="utf-8"))
    old = root / "results" / "geo-E-20261214-093000"
    shutil.copytree(new, old)
    for name in ("correction.json", "probes.json"):
        (old / name).unlink(missing_ok=True)
    fit = summary["fit"]
    for name in ("completion_status", "correction_validation", "correction_file", "varying_pitch"):
        fit.pop(name, None)
    fit.update(angle_sigma_measured_span_deg=.2, chi2_per_dof=1.)
    (old / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    return old


def design_file(geo):
    picture = Image.new("RGBA", (128, 128), (255, 255, 255, 0))
    ImageDraw.Draw(picture).rectangle((18, 28, 110, 100), fill="black")
    stream = io.BytesIO()
    picture.save(stream, format="PNG")
    image = "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()
    return works.encoded(dict(format="disc-probe design", version=2, media="dvd", cell=.02, geo=geo, layers=[dict(
        kind="image", name="test", picture=image, original=image, x=0, y=0, width=80, rot=0, opacity=1, visible=True)]))


old_geo = measurements()
backend = webui.Backend(root, drive_provider=lambda: [])
geometry(root, "dvd")
work = backend.works.new("清理过的镜像", raw=design_file("results/" + old_geo.name))["id"]
pixels = np.zeros((6000, 6000), dtype=bool)
pixels[2990:3010, 4378:4392] = True
np.save(root / "design.npy", pixels)
first = ready(backend, "image", dict(geo="summary.json", output="iso/keepsake.iso", work=work, design_npy="design.npy",
                                     r_max=27.4, dark="01", light="0D"))
backend.works.link(work, root / "iso/keepsake.iso", kind="burn", drive="E:", speed=8)
other = ready(backend, "random", dict(output="iso/other.iso", sectors=64))
backend.works.link(work, root / "iso/other.iso", kind="burn", drive="E:", speed=8)
second = backend.works.new("新的一张", raw=design_file("results/" + old_geo.name))["id"]
newest = ready(backend, "image", dict(geo="summary.json", output="iso/newest.iso", work=second, design_npy="design.npy",
                                      r_max=27.4, dark="01", light="0D"))
# The inputs of the second image no longer give the same bytes.
entry, recipe = iso_recipes.find(root, job=other.id)
recipe["params"]["seed"] += 1
iso_recipes._write(entry, recipe)
server = webui.Server(backend, 0)
(root / "ready.json").write_text(json.dumps(dict(port=server.server_port, work=work, image=first.id, newest=newest.id,
                                                 cleanup=newest.result.get("iso_cleanup"), old_geo=old_geo.name)), encoding="utf-8")
try:
    server.serve_forever()
finally:
    server.server_close()
    backend.close()
