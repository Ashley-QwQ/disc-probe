"""A real service for test_starter_retake_browser.mjs: two check discs burned from a starter preset, and no drive.

One disc's photos agreed (its batch is in use); the other's could not be read. Only the agreeing pair's readings are
made up, in place of the reader, as tests/test_starter.py does; everything the page asks for later is real."""
import json
import os
from pathlib import Path
import sys
import threading
import urllib.request
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
root = Path(sys.argv[1]).resolve()
(root / "shots").mkdir(parents=True)
os.environ["DISCPROBE_HOME"] = str(root)
os.chdir(root)

import numpy as np
from PIL import Image
from discprobe import guide, pcal, photo, starter, webui
from test_starter import source

guide.optical_drives = lambda: []
for i in range(6):
    ramp = np.linspace(40 + 12 * i, 200 - 9 * i, 640)[None, :, None] * np.ones((480, 1, 3))
    Image.fromarray(ramp.astype(np.uint8)).save(root / "shots" / f"{i}.png")
backend = webui.Backend(root, drive_provider=lambda: [])
server = webui.Server(backend, 0)
threading.Thread(target=server.serve_forever, daemon=True).start()


def send(run, n):
    request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}/api/photos?run={run}", method="POST",
                                     data=(root / "shots" / f"{n}.png").read_bytes(),
                                     headers={"Content-Type": "image/png", "X-Filename": f"IMG_{n}.png"})
    return json.load(urllib.request.urlopen(request))["id"]


def agreeing(rgb, design, **kwargs):
    row = dict(design=design.name, ring_locked=True, peak_z=25, runner_up_ratio=.5, n_inliers=30, n_votes=40, max_gap_deg=30,
               r_span_mm=24, rms_deg=.05, sigma_L_jack_mm=.02, zone_spread_mm=.1, c_deg=float(rgb[0, 0, 0]) * 3, L_mm=.5)
    return dict(status=pcal.verdict(row), **row)


def check_disc(mid, stamp, number, shots, reader=None):
    _, who = source(root, stamp, mid=mid)
    choice = starter.candidates(root, root / "results", who, mid)[0]
    path = starter.create(root / "results", choice, who, mid, 2295104)
    starter.save_burn(path, dict(starter_sha256=starter.read(path)[1], drive_identity=who, disc_id=number,
                                 burn_path=dict(burner="H:", path="IMAPI", mode="DVD single closed session")))
    run = path.parent
    inputs = [(ident, next((run / "photos").glob(ident + ".png"))) for ident in (send(run.name, n) for n in shots)]
    with patch.object(pcal, "read_photo", reader or pcal.read_photo):
        photo.analyze(run, "dvd", inputs, disc_id=number, threads=1)
    return dict(run=run.name, disc=number, applied=photo.photo_l(path)["written"])


good = check_disc("RITEKF1", "20261107-101500", "SP-000000000001", (0, 1), agreeing)
bad = check_disc("MCC 03RG20", "20261108-101500", "SP-000000000002", (2, 3))
(root / "ready.tmp").write_text(json.dumps(dict(port=server.server_port, good=good, bad=bad)), encoding="utf-8")
(root / "ready.tmp").replace(root / "ready.json")
threading.Event().wait()
