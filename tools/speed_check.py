"""Is this version slower than the last release? Both do the same work on this computer, turn about.

    python -X utf8 -B tools/speed_check.py                      # this checkout against the last full release
    python -X utf8 -B tools/speed_check.py --base v1.0.0.0 --rounds 3 --only photos geo

It needs no drive, disc or photo of anybody's: the photos are drawn and the drive is the simulated one. What is timed:

    start        the program starts and prints its version
    photos       three 10 MP check-disc photos, one of which cannot be read (that is the slow kind)
    geo          the calculations of a whole measurement of a gently bent DVD
    geo-drive    how long a real drive would have been busy with it (simulated, the same on every computer)
    image        a whole CD check-disc image is written

Each is run --rounds times by both versions and the fastest run counts, so other work on the computer matters
little. Exit status 1: something takes more than --limit times as long and at least a second more
(start: 0.3 s). The answer is to find out why; a feature that is worth its time can raise --limit for that release.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ("start", "photos", "geo", "geo-drive", "image")
SLACK_S = {"start": .3}          # a difference smaller than this (else 1 s) is nothing anybody feels
CD_FIT = dict(media="cd", u=25.28e6 / 277.66208524226016, v=1505 / 277.66208524226016,
              bit_nm_assumed=277.66208524226016, measured_span_mm=[25.6, 58.0])


def run_dir(folder, media="cd"):
    """A measurement folder just complete enough to make a check disc or read photos for."""
    folder.mkdir(parents=True, exist_ok=True)
    fit = dict(CD_FIT) if media == "cd" else dict(media="dvd", u=179191.6, v=5.5389, bit_nm_assumed=133.6,
                                                  measured_span_mm=[24.5, 57.5])
    (folder / "summary.json").write_text(json.dumps(dict(fit=fit, setup=dict(last_lba=359751))), encoding="utf-8")
    return folder


def draw_photos(folder):
    """Three photos of one drawn disc: two turns that read, and one whose pattern is twisted past reading."""
    sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
    import cv2
    import numpy as np
    from PIL import Image
    import test_cd_photo_target as target
    iso = folder / "target.iso"
    write_image(ROOT, run_dir(folder / "cd"), iso)
    plain = target.iso_reflectance
    photos = []
    for name, turn, twist in (("a", 0, 0), ("b", 1, 0), ("twisted", 2, .05)):
        target.iso_reflectance = lambda p, f, r, t: plain(p, f, r, t + twist * r * r)
        rgb = np.rot90(target.render(iso, CD_FIT, 2.4), turn).copy()
        photos.append(folder / f"{name}.png")
        Image.fromarray(cv2.resize(rgb, None, fx=2.6, fy=2.6, interpolation=cv2.INTER_CUBIC)).save(photos[-1])
    iso.unlink()
    return photos


def python(root, *args, home):
    # The version being timed comes first; the release rehearsal keeps its pinned packages on the path behind it.
    path = os.pathsep.join(filter(None, (str(root), os.environ.get("PYTHONPATH"))))
    env = dict(os.environ, PYTHONPATH=path, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", DISCPROBE_HOME=str(home))
    started = time.perf_counter()
    done = subprocess.run([sys.executable, "-X", "utf8", "-B", *map(str, args)], cwd=home, env=env, text=True,
                          encoding="utf-8", errors="replace", capture_output=True, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise SystemExit(f"{root}: {args}\n{(done.stdout + done.stderr)[-3000:]}")
    return time.perf_counter() - started, done.stdout


def write_image(root, run, iso):
    return python(root, "-m", "discprobe", "checkdisc", "--media", "cd", "--geo", run, "--output", iso, home=run)[0]


def child(case, home, photos):
    """One case inside the version being timed: what came out, so both are known to do the same work."""
    import discprobe
    expected = Path(os.environ["PYTHONPATH"].split(os.pathsep)[0]).resolve()
    if Path(discprobe.__file__).resolve().parents[1] != expected:
        raise SystemExit(f"timing {discprobe.__file__}, not {expected}")
    if case == "photos":
        from discprobe import photo
        photo.analyze(home, "dvd", [(p.stem, p) for p in photos])
        saved = json.loads((home / "photo.json").read_text(encoding="utf-8"))
        return dict(result=[p.get("status") for p in saved["photos"]])
    from discprobe.geo import Ladder
    from discprobe.sim import SimDrive
    drive = SimDrive(seed=7, rev_period_ms=26, jitter_us=20, outlier_rate=0, reread_delay_ms=35, phi_profile="mild")
    ladder = Ladder(drive, log=lambda *_: None)
    started = drive._clock
    ladder.run()
    return dict(result=ladder.completion_status, drive_s=drive._clock - started)


def once(root, folder, photos, only):
    """Every case by one version, in a new folder: {case: seconds}, and what the cases gave."""
    home = run_dir(folder, "dvd")
    times, results = {}, {}
    if "start" in only:
        times["start"] = python(root, "-m", "discprobe", "version", home=home)[0]
    for case in (c for c in ("photos", "geo") if c in only):
        times[case], out = python(root, Path(__file__).resolve(), "--child", case, "--home", home, *photos, home=home)
        answer = json.loads(out.splitlines()[-1])
        results[case] = answer["result"]
        if "drive_s" in answer:
            times["geo-drive"] = answer["drive_s"]
    if "image" in only:
        iso = home / "target.iso"
        times["image"] = write_image(root, run_dir(home / "cd"), iso)
        iso.unlink()
    return times, results


def compare(base, now, limit):
    """[(case, base seconds, seconds now, slower)]"""
    return [(c, base[c], now[c], now[c] > limit * base[c] and now[c] - base[c] >= SLACK_S.get(c, 1)) for c in CASES if c in base]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help="commit or tag to compare with (default: the last full release, so small losses cannot add up over alphas)")
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--limit", type=float, default=1.25)
    parser.add_argument("--only", nargs="+", choices=("start", "photos", "geo", "image"),
                        default=("start", "photos", "geo", "image"))
    parser.add_argument("--out", type=Path, help="write the numbers here as JSON")
    parser.add_argument("--child", help=argparse.SUPPRESS)
    parser.add_argument("--home", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("photos", nargs="*", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.child:
        print(json.dumps(child(args.child, args.home, args.photos)))
        return 0

    def git(*command):
        return subprocess.run(["git", *command], cwd=ROOT, check=True, capture_output=True).stdout
    base = args.base or git("describe", "--tags", "--match", "v*", "--exclude", "*-*", "--abbrev=0", "HEAD^").decode().strip()
    with tempfile.TemporaryDirectory(prefix="speed-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        with tarfile.open(fileobj=io.BytesIO(git("archive", "--format=tar", base, "--", "discprobe",
                                             ":(exclude,icase,glob)**/*b[l]ind*"))) as source:
            source.extractall(tmp / "base", filter="data")
        (tmp / "draw").mkdir()
        photos = draw_photos(tmp / "draw") if "photos" in args.only else []
        best, gave = {}, {}
        for n in range(args.rounds):
            for name, root in (("base", tmp / "base"), ("now", ROOT))[::1 if n % 2 == 0 else -1]:
                times, gave[name] = once(root, tmp / f"{name}-{n}", photos, args.only)
                best[name] = {c: min(t, best.get(name, times)[c]) for c, t in times.items()}
                print(f"round {n + 1}, {name}:", "  ".join(f"{c} {t:.1f} s" for c, t in times.items()), flush=True)
    rows = compare(best["base"], best["now"], args.limit)
    print(f"\n{'':10}{base:>14}{'now':>10}{'ratio':>8}")
    for case, old, new, slower in rows:
        print(f"{case:10}{old:12.1f} s{new:8.1f} s{new / old:8.2f}{'  SLOWER' if slower else ''}")
    if gave["base"] != gave["now"]:
        print(f"The versions did not do the same: {gave['base']} / {gave['now']}")
    if args.out:
        args.out.write_text(json.dumps(dict(base=base, limit=args.limit, rounds=args.rounds, results=gave, seconds=best,
                                            slower=[r[0] for r in rows if r[3]]), indent=1), encoding="utf-8")
    return int(any(r[3] for r in rows))


if __name__ == "__main__":
    sys.exit(main())
