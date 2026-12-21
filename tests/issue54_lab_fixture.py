"""The issue #54 browser test's workspace: measurements, photo records, exports and the library, all through
the real discprobe code (catalogue, photo_l, `discprobe calibrate --preset`). Usage: OP WORKSPACE [JSON]."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image

from discprobe import photo, webui_catalog, guide

SOURCE = Path(__file__).resolve().parent / "fixtures" / "issue54-geo"   # `discprobe geo --sim cav`, DVD
root = Path(sys.argv[2])
out = root / "results"
op = sys.argv[1]
payload = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
pointer = root / "fixture-active-geo.txt"
name = "geo-X-20261204-131245" if op == "seed" or not pointer.exists() else pointer.read_text(encoding="utf-8")
if op == "measure" and payload.get("resume"):
    name = "geo-X-20261204-151245"
    pointer.write_text(name, encoding="utf-8")
run = out / name
summary = run / "summary.json"
sectors = 2295104


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def cli(*args):
    done = subprocess.run([sys.executable, "-X", "utf8", "-B", "-m", "discprobe", *map(str, args)],
                          cwd=root, text=True, encoding="utf-8", capture_output=True,
                          env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])})
    if done.returncode:
        raise RuntimeError(done.stdout + done.stderr)
    return done.stdout


def export(args):
    path = args["output"]
    (root / path).parent.mkdir(exist_ok=True)
    more = ["--photo", root / args["photo"]] if args.get("photo") else []
    cli("calibrate", "--geo", root / args["geo"], "--sectors", sectors, "--preset", root / path,
        "--drive", "X:", *more)
    return dict(path=path, photo_shift=read(root / path)["source"].get("photo_shift"))


if op in ("empty", "seed"):
    root.mkdir(exist_ok=True)
    for folder in ("results", "presets", "iso"):
        (root / folder).mkdir(exist_ok=True)
    img = Image.new("L", (128, 128), 255)
    img.putpixel((93, 64), 0)
    img.save(root / "picture.png")
    result = {}
if op in ("measure", "seed"):
    d = read(SOURCE / "summary.json")
    d.pop("simulated")
    d["args"].update(drive="X:", sim=None)
    d["fit"]["media"] = "dvd"
    d["fit"]["angle_sigma_measured_span_deg"] = .05
    d["fit"]["covariance_uv"] = [[1e-12, 0], [0, 1e-18]]
    d["identity"] = dict(disc="RITEKF1", drive="Issue 54 simulated drive", device_id="X:")
    write(summary, d)
    shutil.copyfile(SOURCE / "targets.csv", run / "targets.csv")
    path = 'presets/resumed.json' if payload.get('resume') else 'presets/before.json'
    write(run / "calibration.json", dict(ok=True, capacity_sectors=sectors, sectors=sectors, preset=path,
                                       drive_id="X:", disc=dict(kind="DVD-R")))
    geo = run.relative_to(root).as_posix()
    export(dict(geo=geo, output=path))
    result = dict(ok=True, geo=dict(path=geo, verdict="good"), sectors=sectors, preset=path)
    if op == 'seed':
        issue = out / "geo-X-20261204-141245"
        d["fit"]["completion_status"] = "partial_readable"
        d["fit"]["measured_span_mm"] = [28, 41]
        d["fit"]["coverage"]["measured_intervals_mm"] = [[28, 41]]
        write(issue / "summary.json", d)
        shutil.copyfile(SOURCE / "targets.csv", issue / "targets.csv")
        write(issue / "calibration.json", dict(ok=False, sectors=sectors, drive_id="X:", reason="fixture stopped"))
if op == "photo":
    shots = [dict(id=f"p{i}", disc_id=payload['disc_id'], status="ok", verdict="ok", L_mm=1.25,
                  zone_spread_mm=.20, c_deg=30*i, input_sha256=str(i)*64) for i in (1, 2)]
    doc = dict(path=str(run), media="dvd", verdict="ok", offset_mm=1.25, disc_id=payload["disc_id"],
               photos=shots, reader_version="v1", reader_sha256=photo.READER_SHA256,
               burn_path=dict(burner="X:", path="Disc Lab", mode="DVD data"),
               source_geo=dict(run_id=run.name, sha256=hashlib.sha256(summary.read_bytes()).hexdigest(),
                               drive_identity=photo.drive_identity(read(summary), run)))
    write(run / "photo.json", doc)
    decision = photo.photo_l(run, media="dvd")
    assert decision["written"], decision
    result = dict(path=run.relative_to(root).as_posix(), verdict="ok", per_photo=shots,
                  rings_mm=[30, 38, 47, 55], offset_mm=1.25, L_frames=None, seconds=1,
                  adoption=dict(state="adopted"), application=decision)
if op == "export":
    result = export(payload)
if op == "save":
    result = webui_catalog.save_entry(root, out, payload)
if op == "state":
    result = dict(catalogue=webui_catalog.catalogue(root, out), metadata=read(root / "catalogue.json")
                  if (root / "catalogue.json").exists() else {})
if op == "photo-status":
    result = photo.photo_l(out / payload["run"], media="dvd")
if op == "image":
    result = cli("image", "--media", "dvd", "--reading-drive", "X:", "--geo", summary,
                 "--picture", root / "picture.png", "--output", root / "iso/picture.iso", "--r-max", 29)
    result = dict(log=result, photo_l=read(root / "iso/picture.image.json")["photo_l"])
print(json.dumps(result, ensure_ascii=True))
