"""A real service for test_photo_stop_browser.mjs: a measured batch, its burned check disc and no drive."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
root = Path(sys.argv[1]).resolve()
geo = root / "results" / "geo-E-20261214-093000"
geo.mkdir(parents=True)
(root / "iso").mkdir()
(root / "shots").mkdir()
os.environ["DISCPROBE_HOME"] = str(root)
os.chdir(root)

import numpy as np
from PIL import Image
from discprobe import guide, photo_burns, webui

guide.optical_drives = lambda: []
(geo / "summary.json").write_text(json.dumps(dict(
    fit=dict(u=180000, v=5.5, bit_nm_assumed=133.3, measured_span_mm=[24., 58.], angle_sigma_measured_span_deg=.2,
             chi2_per_dof=1, coverage=dict(intervals_mm=[[24., 58.]])),
    args=dict(media="dvd"), identity=dict(drive="test drive", disc="RITEKF1"), setup=dict(last_lba=2295103))), encoding="utf-8")
(geo / "targets.csv").write_text("lba,residual_deg,sigma_deg\n" + "1000,0.1,0.2\n" * 30, encoding="utf-8")
image = root / "iso" / "check.iso"
image.write_bytes(b"\0" * 2048)
spec = image.with_suffix(".image.json")
spec.write_text(json.dumps(dict(check_disc=True, geometry_from=str(geo / "summary.json"))), encoding="utf-8")
log = image.with_name(image.name + ".burn.jsonl")
log.write_text(json.dumps(dict(type="burn_result", result="completed", time=1765700000, media="dvd", image=str(image),
                               log_path=str(log), burner="test drive", path="test path", mode="test mode", disc_id="24",
                               check_spec_sha256=hashlib.sha256(spec.read_bytes()).hexdigest())) + "\n", encoding="utf-8")
# Photos without a disc in them: the reader itself refuses each one.
for i in range(7):
    ramp = np.linspace(40 + 12 * i, 200 - 9 * i, 640)[None, :, None] * np.ones((480, 1, 3))
    Image.fromarray(ramp.astype(np.uint8)).save(root / "shots" / f"{i}.png")
backend = webui.Backend(root, drive_provider=lambda: [])
server = webui.Server(backend, 0)
burn = photo_burns.listing(root, geo)["burns"][0]["id"]
(root / "ready.json").write_text(json.dumps(dict(port=server.server_port, run=geo.name, burn=burn,
                                                 phone="/phone/" + backend.photos.token(geo.name, burn))), encoding="utf-8")
try:
    server.serve_forever()
finally:
    server.server_close()
    backend.close()
