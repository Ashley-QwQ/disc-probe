"""`discprobe calibrate`: the calibration of one disc batch, start to end, as one command.

The steps are the commands a person would run by hand, run here in order as child processes with this
process's environment, so each one's progress, questions and output reach whoever runs this (a terminal,
or the web page through the job's events file) exactly as when run alone:

    burn     (only with --iso and --yes-write) the measurement image onto the blank in the drive
    check    the disc is there, written, and (with --mid) of the expected batch       `discprobe disc`
    timing   rotation: cache, FUA and the CAV check                                     `discprobe timing`
    geo      the spiral geometry                                                       `discprobe geo`
    preset   (only with --preset) a DiscImageStudio preset from the geometry           `discprobe disexport`

Between steps it emits `step` events (name, index, total) and, per measured step, `step_result` (its
folder and verdict); at the end `calibrated` with everything found. A step that fails stops the run.
Because the whole chain is one process, the page that started it can be closed or reloaded: the job goes
on, and the page finds it again in /api/state.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import os
from pathlib import Path
import signal
import subprocess
from .drive_lock import DriveBusy, child_env, drive_operation
import sys
import threading
import time

from . import disc_identity, guide, ui
from . import measurement_jobs
from .capacity import catalogue_capacity, positive_sectors

GOOD = ("good", "usable")
DEFAULT_READ_SPEED = "4x"  # 4x of the disc's own kind (DVD: 5540 kB/s, as geo-H-20261111-200909 set successfully; CD: 706)


def _avoid_band(text: str) -> tuple[float, float]:
    try:
        a, b = map(float, text.split("-"))
        if not (math.isfinite(a) and math.isfinite(b) and 0 <= a < b):
            raise ValueError
    except ValueError:
        raise argparse.ArgumentTypeError("give a radius band in mm as A-B, with 0 <= A < B") from None
    return a, b


def _geo_ranges(media: str, setup: dict, bands) -> str:
    """Subtract bands from geo's default span, using its read-completion radius model.

    Binary search on block-aligned LBAs also covers CD data's frame tail and CD-DA's
    different origin. Expand exclusions to whole blocks so rounding cannot put a
    rung back inside a band. The setup is from timing, not the blank's capacity.
    """
    from .geo import CD_AUDIO_RANGE, Ladder

    last = setup.get("last_lba")
    if type(last) is not int or last <= 0:
        raise Stopped("the readable disc length is unknown; cannot apply --avoid-mm")
    model = Ladder(None, media=media)
    model.audio = media == "cd" and setup.get("first_track_audio") is True
    block = model.block
    lo, hi = CD_AUDIO_RANGE if model.audio else (0.03, 0.85)
    ranges = [(int(last * lo) // block * block, int(last * hi) // block * block)]

    def boundary(radius, inclusive=False):
        a, b = 0, last // block + 1
        while a < b:
            mid = (a + b) // 2
            r = model._radius(mid * block)
            if r < radius or (inclusive and r == radius):
                a = mid + 1
            else:
                b = mid
        return a * block

    for a, b in bands:
        start, end = boundary(a), boundary(b, inclusive=True)
        ranges = [(lo, hi) for lo, hi in ranges for lo, hi in
                  ((lo, min(hi, start)), (max(lo, end), hi)) if hi - lo > 64]
    if not ranges:
        raise Stopped("--avoid-mm leaves no readable geo ranges longer than 64 sectors")
    return ",".join(f"{a}-{b}" for a, b in ranges)


def _argv(*args) -> list[str]:
    return [sys.executable, *(["-P"] if sys.version_info >= (3, 11) else []), "-m", "discprobe", *map(str, args)]


class Stopped(Exception):
    pass


def run(args) -> None:
    if getattr(args, 'geo', None) or getattr(args, 'sim', None) or not args.drive:
        return _run(args)
    with drive_operation(args.drive, 'calibrate'):
        return _run(args)


def _run(args) -> None:
    from .works_link import check_work
    check_work(args)
    if args.media != 'dvd' and getattr(args, 'completion_sectors', None) is not None:
        raise SystemExit('--completion-sectors is for DVD')
    geo = getattr(args, 'geo', None)
    resume = getattr(args, 'resume', None)
    skip_unreadable = getattr(args, 'skip_unreadable', False)
    if skip_unreadable and (geo or args.iso or resume or getattr(args, 'erase', False) or not args.avoid_mm):
        raise SystemExit('--skip-unreadable needs --avoid-mm and a read-only measurement from the start')
    if geo:
        return save_preset(args)
    if not args.drive:
        raise SystemExit("--drive is required unless exporting an existing --geo run")
    if resume and (args.iso or args.avoid_mm):
        raise SystemExit('--resume is a read-only continuation; use the same disc and its saved read settings')
    cancel = threading.Event()
    previous = signal.signal(signal.SIGINT, lambda *_: cancel.set())
    marker = os.environ.get("DISCPROBE_BURN_CANCEL")          # the page's cancel, as for a burn job
    stop_watch = threading.Event()

    def watch():
        while not stop_watch.wait(.2):
            if marker and Path(marker).exists():
                cancel.set()
    threading.Thread(target=watch, daemon=True).start()
    measure = ('geo',) if resume else ('timing', 'geo')
    steps = (["burn"] if args.iso else []) + ["check", *measure] + (["preset"] if args.preset else [])
    found: dict = {}
    child_reason = None

    def step(name):
        if cancel.is_set():
            raise Stopped("cancelled before " + name)
        i = steps.index(name)
        ui.event("step", name=name, index=i, total=len(steps))
        ui.say(f"\n[{i + 1}/{len(steps)}] {name}", "bold")

    def child(*a, env=None) -> int:
        """One step's command, its output on ours; stopped if the run is cancelled (a burn stops itself
        through the same marker, at a point where stopping is safe)."""
        nonlocal child_reason
        child_reason = None
        # A rotation stop precedes geo's first fit, so there may be no summary.json.
        # Relay stdout while retaining its plain stop sentence for the job event.
        lease_env = child_env(args.drive)
        if a[0] in ("timing", "geo"):
            lease_env.update(measurement_jobs.child_env())
        if env is not None:
            lease_env.update(env)
        proc = subprocess.Popen(_argv(*a), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                env=lease_env)

        def relay():
            nonlocal child_reason
            for line in proc.stdout:
                print(line, end="", flush=True)
                if line.startswith("stopped: "):
                    child_reason = line[len("stopped: "):].strip()
                elif a[0] == "burn" and line.strip() == str(disc_identity.DiscChanged()):
                    child_reason = line.strip()

        reader = threading.Thread(target=relay, daemon=True) if getattr(proc, "stdout", None) else None
        if reader:
            reader.start()
        while proc.poll() is None:
            if cancel.is_set() and a[0] != "burn":
                proc.terminate()
            time.sleep(.2)
        if reader:
            reader.join()
            proc.stdout.close()
        if cancel.is_set():
            raise Stopped("cancelled during " + a[0])
        return proc.returncode

    def measured(kind, since, before) -> guide.Result | None:
        runs = [r for r in guide.scan(args.out) if r.kind == kind and r.when >= since
                and r.path not in before and (args.sim or not r.simulated)]
        return runs[0] if runs else None

    def record(ok, reason=None):
        # Keep the outcome with the measured files, including a refusal after a fit.
        from .works import atomic, encoded
        part = (found.get('geo') or {}).get('path') or (found.get('timing') or {}).get('path')
        if part:
            atomic(Path(part) / 'calibration.json', encoded(dict(
                ok=ok, reason=reason, drive_id=args.drive, avoid_mm=args.avoid_mm, **found)))

    def common():
        return ["--drive", args.drive, *(["--transport", args.transport] if args.transport != "auto" else []),
                *(["--sim", args.sim] if args.sim else [])]

    def read_disc() -> dict:
        seen = subprocess.run(_argv("disc", *common()), stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=120,
                              env=child_env(args.drive))
        line = next((ln for ln in reversed(seen.stdout.splitlines()) if ln.startswith("{")), None)
        if line is None and seen.returncode == DriveBusy.exit_code:
            # The child already emitted the structured error for the web client.
            raise Stopped(seen.stderr.strip())
        return (json.loads(line) if line else {}).get("disc") or {}

    # READ CAPACITY on a written disc is its readable length, never a preset capacity.
    capacity = args.sectors
    capacity_source = '--sectors' if capacity is not None else None
    try:
        if capacity is not None and not positive_sectors(capacity):
            raise Stopped('--sectors must be a positive sector count below 4294967295')
        expected_mid = args.mid
        if args.iso:
            step("burn")
            if not args.yes_write:
                raise Stopped("burning needs --yes-write")
            erase = getattr(args, "erase", False)
            expected = disc_identity.expected_for_write(args.drive, erasing=erase)
            from .works_link import MEASUREMENT_ENV
            allow_other_batch = getattr(args, 'allow_other_batch', False)
            burn_env = {disc_identity.EXPECTED_ENV: disc_identity.encode_expected(args.drive, expected),
                        MEASUREMENT_ENV: "1"}
            if args.mid:
                from .burn_gate import EXPECTED_MID_ENV
                burn_env[EXPECTED_MID_ENV] = args.mid
            blank = read_disc()
            ui.event('disc', **blank)
            if capacity is None:
                capacity = blank.get('capacity_sectors') if blank.get('blank') is True or erase and blank.get('rewritable') else None
                capacity_source = 'blank disc before burning' if capacity else None
            code = child("burn", "--drive", args.drive, f"--iso={args.iso}", "--media", args.media, "--yes-write",
                         *(['--erase'] if erase else []),
                         *(["--allow-other-batch"] if allow_other_batch else []),
                         *(["--speed", args.burn_speed] if args.burn_speed else []),
                         *(["--work", args.work] if getattr(args, "work", None) else []),
                         *([f"--disc-code={args.disc_id_code}"] if getattr(args, "disc_id_code", None) else []),
                         env=burn_env)
            if code:
                raise Stopped(child_reason or "the burn did not finish")
            if allow_other_batch:
                expected_mid = expected.get('mid')

        step("check")
        disc = read_disc()
        ui.event("disc", **disc)
        if not disc.get("present"):
            raise Stopped("no disc is ready in the drive")
        if disc.get("blank") is True:
            raise Stopped("the disc in the drive is blank, not a measurement disc")
        if disc.get("media") != args.media:
            raise Stopped(f"the disc is a {disc.get('media')} disc, not {args.media}")
        if expected_mid and (disc.get("mid") or "").casefold() != expected_mid.casefold():
            raise Stopped(f"the disc's maker code is {disc.get('mid')}, not {expected_mid}")
        found["disc"] = disc
        from .measurement_disc import recorded_length, short_recording
        issue = short_recording(disc, capacity)
        if issue:
            ui.event('measurement_disc_rejected', reason='short_recording', sectors=recorded_length(disc))
            raise Stopped(issue)
        if capacity is None and positive_sectors(disc.get('capacity_sectors')):
            capacity, capacity_source = disc['capacity_sectors'], disc.get('capacity_source')
        if capacity is None:
            known = catalogue_capacity(disc.get('mid'), args.media)
            if known:
                capacity, capacity_source = known
        if args.preset and not positive_sectors(capacity):
            raise Stopped("recordable capacity is unknown; give --sectors with the blank disc's whole capacity "
                          "(not the burned length), or record it by MID in presets/catalogue.json")
        if capacity:
            found["sectors"] = capacity
            found["capacity_source"] = capacity_source
        ui.say(f"{disc.get('kind')} · {disc.get('mid') or 'unknown maker code'} · {disc.get('sectors')} sectors")

        for kind in measure:
            step(kind)
            # a multiple stays a multiple ("4x": its kB/s follow the disc's kind in timing/geo)
            speed = "keep" if args.speed is None else f"{args.speed:g}x" if type(args.speed).__name__ == "_SpeedX" else str(args.speed)
            print(f"Read speed for {kind}: {speed} (kB/s unless given as a multiple)", flush=True)
            ranges = []
            if kind == 'geo' and skip_unreadable:
                ranges = [flag for a, b in args.avoid_mm for flag in ('--skip-mm', f'{a}-{b}')]
            elif kind == "geo" and args.avoid_mm:
                timing = found["timing"]["path"]
                with open(Path(timing) / "summary.json", encoding="utf-8") as stream:
                    setup = json.load(stream).get("setup") or {}
                ranges = ["--ranges", _geo_ranges(args.media, setup, args.avoid_mm)]
                print("Geo readable LBA ranges after --avoid-mm: " + ranges[1], flush=True)
            since = datetime.datetime.now().replace(microsecond=0) - datetime.timedelta(seconds=1)
            completion = getattr(args, 'completion_sectors', None)
            if kind == 'geo' and completion is not None:
                ranges += ['--completion-sectors', str(completion)]
            if resume:
                ranges += ['--resume', resume]
            before = {r.path for r in guide.scan(args.out) if r.kind == kind} if resume else set()
            try:
                code = child(kind, *common(), "--media", args.media, f"--out={args.out}",
                             "--speed", speed, *ranges)
            except Stopped:
                result = measured(kind, since, before)
                if result:
                    found[kind] = dict(path=result.path, verdict='stopped_early')
                raise
            result = measured(kind, since, before)
            verdict = guide.result_verdict(result, args.media) if result else None
            found[kind] = dict(path=result.path if result else None, verdict=verdict or "unknown", exit=code)
            ui.event("step_result", name=kind, path=found[kind]["path"], verdict=found[kind]["verdict"])
            if code or verdict not in GOOD:
                reason = getattr(result, "stopped", None) if result else None
                raise Stopped(reason or child_reason or f"the {kind} measurement was not usable ({verdict or 'no result'})")
            if kind == 'geo' and (args.preset or resume or skip_unreadable):
                from .coverage import calibration_gaps
                if calibration_gaps(result.fit, args.media):
                    raise Stopped('the geometry does not cover the default picture and preset radii')

        if args.preset:
            step("preset")
            sectors = capacity
            Path(args.preset).parent.mkdir(parents=True, exist_ok=True)
            if getattr(args, "photo", None):
                # The explicit photo path is checked against the newly measured
                # geometry, so a previous run's L will be refused.
                saved = save_preset(argparse.Namespace(**{**vars(args), "geo": found["geo"]["path"],
                                                          "sectors": sectors, "iso": None}))
                code = 0 if saved else 1
            else:
                code = child("disexport", "--geo", found["geo"]["path"], "--sectors", sectors, f"--output={args.preset}")
            if code or not Path(args.preset).is_file():
                raise Stopped("the preset was not written")
            found["preset"] = args.preset
        record(True)
        ui.event("calibrated", ok=True, **found)
        ui.say("\nCalibrated.", "green")
    except (Stopped, disc_identity.DiscChanged) as why:
        gate = None
        message = str(why)
        if getattr(why, 'not_ready', None):
            from .burn_gate import medium_problem
            gate = medium_problem({'not_ready': why.not_ready}, args.media)
            message = f"{gate['zh']} / {gate['en']}"
        record(False, message)
        ui.event("calibrated", ok=False, reason=message, **found)
        ui.event("error", message=message, **({'burn_gate': gate} if gate else {}))
        raise SystemExit(message) from None
    finally:
        stop_watch.set()
        signal.signal(signal.SIGINT, previous)


def save_preset(args):
    """Drive-free CLI parity with the photo step's save, including the quality gate.

    The main disexport parser is outside this task's edit scope. It discovers
    photo.json beside --geo automatically; calibrate --geo provides explicit
    photo selection and a selected-device check without a parser monkey patch.
    """
    from . import disexport
    from .__main__ import _export_gate
    from .coverage import DVD_PRESET_MM
    if not args.preset or not positive_sectors(args.sectors):
        raise SystemExit("saving --geo needs --preset and --sectors (whole blank capacity)")
    if getattr(args, "iso", None):
        raise SystemExit("--geo exports an existing run; it cannot be combined with --iso")
    args.geo = guide.resolve_geo(args.geo, getattr(args, "media", None))
    args.install = False
    outcome = guide._load(str(Path(args.geo).with_name('calibration.json'))) or {}
    if isinstance(outcome, dict) and outcome.get('ok') is False:
        raise SystemExit("calibration did not pass; complete the measurement before saving a preset")
    with open(args.geo, encoding="utf-8") as stream:
        fit = json.load(stream)["fit"]
    media = fit.get("media", "dvd")
    if getattr(args, "media", None) and args.media != media:
        raise SystemExit("--media does not match the geo run")
    span = (fit.get("measured_span_mm") or DVD_PRESET_MM) if media == "cd" else DVD_PRESET_MM
    lo = getattr(args, "r_min", None)
    hi = getattr(args, "r_max", None)
    lo, hi = span[0] if lo is None else lo, span[1] if hi is None else hi
    if not (math.isfinite(lo) and math.isfinite(hi) and 0 < lo < hi):
        raise SystemExit("fit radii must be finite, positive and --r-min less than --r-max")
    args._radius_range = (lo, hi)
    _export_gate(args)
    Path(args.preset).parent.mkdir(parents=True, exist_ok=True)
    out = disexport.export(args.geo, args.sectors, None, args.preset,
                           lo, hi,
                           "discprobe-" + media, media.upper() + " (drive-timing calibration)",
                           photo_path=getattr(args, "photo", None), device_id=getattr(args, "drive", None),
                           completion_sectors=getattr(args, 'completion_sectors', None))
    if out['source'].get('completion_method'):
        print(f"DVD completion offset: {out['source']['completion_sectors']} sectors; "
              f"{out['source']['completion_method']}")
    decision = out["source"].get("photo_shift", dict(written=False, reason="not_cd"))
    ui.event("result", step="preset", path=args.preset, verdict="unknown", photo_shift=decision)
    print(f"Preset saved: {args.preset}", flush=True)
    if decision.get("origin") in ("manual-slider", "manual-cli"):
        print(f"Along-track constant written: {decision['L_mm']:g} mm ({decision['origin']})", flush=True)
    elif decision["written"] and "frames" not in decision:      # a DVD: millimetres, already in the preset
        print(f"Photo L {decision['L_mm']:g} mm applied to the inner radius, the same way `image` applies it. "
              "It was measured on a disc that disc-probe burned with this drive.", flush=True)
    else:
        print(f"Along-track constant written: {decision['frames']:g} frames (from photo; independent of disc batch; "
              "rephotograph after changing drives)" if decision["written"] else
              f"Along-track constant not written: {decision['reason']}", flush=True)
    return out


def add_parser(sub) -> None:
    from .__main__ import _speed

    sp = sub.add_parser("calibrate", help="calibrate a disc batch end to end: (burn,) check, timing, geo(, preset)")
    sp.add_argument('--erase', action='store_true', help='erase recorded rewritable media before burning')
    from .read_completion import HELP, argument
    sp.add_argument('--completion-sectors', type=argument, help=HELP)
    sp.add_argument("--drive", help="selected drive identity; required for measuring, checked when saving photo L")
    sp.add_argument("--media", choices=("dvd", "cd"), default="dvd")
    sp.add_argument("--iso", help="burn this measurement image first (needs --yes-write and a blank in the drive)")
    sp.add_argument("--yes-write", action="store_true", help="confirm the irreversible burn of --iso")
    sp.add_argument("--burn-speed", type=float, help="write multiple for the burn (default: DVD nearest supported to 8x, CD lowest)")
    sp.add_argument("--speed", type=_speed, default=DEFAULT_READ_SPEED,
                    help="read speed for timing and geo, in kB/s or a multiple like 4x (default: 4x of the disc's kind)")
    sp.add_argument("--avoid-mm", action="append", type=_avoid_band, default=[], metavar="A-B",
                    help="exclude radius band A-B in mm from geo rungs (repeatable; uses geo's nominal radius/LBA model)")
    sp.add_argument('--skip-unreadable', action='store_true',
                    help='read-only remeasurement with --avoid-mm; allow interpolation across bracketed skips')
    sp.add_argument("--mid", help="the maker code the disc must have (the batch's)")
    sp.add_argument("--allow-other-batch", action="store_true",
                    help="explicitly allow writing to a different disc batch")
    sp.add_argument("--preset", help="also write a DiscImageStudio preset here")
    sp.add_argument("--geo", help="export this existing geo run without accessing a drive; needs --preset and --sectors")
    sp.add_argument("--resume", metavar="GEO", help="use the same disc and drive to finish missing radii or angle correction checks")
    sp.add_argument("--photo", help="photo.json to apply only for verdict ok, the same geo run and specific drive; "
                    "refusals save without L. With --geo this is drive-free. Without --photo, calibrate/disexport "
                    "discover photo.json beside the geo summary; unknown L is never assumed zero")
    sp.add_argument("--r-min", type=float, help="with --geo: lower fit radius in mm")
    sp.add_argument("--r-max", type=float, help="with --geo: upper fit radius in mm")
    sp.add_argument("--sectors", type=int, help="whole blank capacity for the preset (default: read-only media capacity, then MID catalogue)")
    sp.add_argument("--transport", choices=["auto", "spti", "imapi"], default="auto")
    sp.add_argument("--sim", choices=["cav", "clv", "cav-nofua", "cav-flush", "cav-audio"],
                    help="run every step on the simulated drive (no burn)")
    sp.add_argument("--out", default="results", help="output directory (default: results)")
    sp.set_defaults(func=run)
