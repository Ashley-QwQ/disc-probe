"""Read target photographs without accessing a drive; run-scoped photo storage for webui."""
from __future__ import annotations

import collections
import contextlib
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
import statistics
import threading
import time
from urllib.parse import unquote

from . import guide, i18n, photo_burns, ui

# SHA-256 of the frozen reader source bytes. For v2, replace the single
# `+ float(frac_shift[idx].mean())` in v1 with `- float(frac_shift[idx].mean())`.
READER_SHA256 = "d6375faed8fe489e01854dc09afcbaf057d7042968c5157f5ae56dc8ed4a9f6f"
READER_SHA256_BY_VERSION = {
    "v1": READER_SHA256,
    "v2": "7a097162b8d7cfa94bb05ea4c4deba9529abf1fc5f4679260f62f48fb33a6db5",
}
PHOTO_L_POLICY = "majority-poses-v1"
MANUAL_L_FILE = "photo-manual.json"
MANUAL_L_POLICY = "manual-photo-l-v1"
PHOTO_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/heic": "heic", "image/webp": "webp"}
REASONS = {
    "ok": "The photo passed the reader's checks.",
    "no_rim": "Could not locate the disc. Put the whole disc in the frame and take another photo.",
    "too_few_votes": "Too little readable pattern. Turn the disc and try different lighting.",
    "few_inliers": "Too few consistent parts of the pattern. Take another photo.",
    "rings_not_found": "The target rings could not be located reliably.",
    "weak_peak": "The pattern is too weak to read reliably.",
    "two_peaks": "Two different alignments look plausible. Take another photo.",
    "poor_angle_coverage": "Readable pattern covers too little of the disc. Turn it and take another photo.",
    "poor_radius_coverage": "Readable pattern does not span enough inner and outer rings.",
    "large_residual": "The pattern does not fit the expected geometry.",
    "unstable_L": "The offset changes too much when part of this photo is left out.",
    "shape_not_1_over_r": "Different ring bands do not support one along-track offset.",
    "unreadable_image": "This image could not be decoded. Try exporting it as JPEG or PNG.",
    "duplicate_photo": "This is the same image as another input. Turn the disc and take a different photo.",
}
NOT_READ_REASON = "Reading stopped after several photos could not be read. Run again to read the remaining photos."


def photo_diagnostics(reading):
    """Describe the first failed reader stage without changing the reader's verdict."""
    status = reading["status"]
    rms = reading.get("ring_rms_mm")
    locked = reading.get("ring_locked") is True and (rms is None or rms < 0.145)
    if status in ("ok", "not_read"):
        stage = None
    elif status == "duplicate_photo":
        stage = "consistency"
    elif not locked or status in ("no_rim", "rings_not_found", "unreadable_image"):
        stage = "geometry"
    elif status in ("poor_angle_coverage", "poor_radius_coverage"):
        stage = "visibility"
    elif status in ("weak_peak", "too_few_votes", "few_inliers"):
        stage = "votes"
    else:
        stage = "consistency"
    return dict(geometry_locked=locked, reject_stage=stage)


def rings_arg(values):
    if values is None:
        return None
    if (not isinstance(values, list) or not 2 <= len(values) <= 20
            or any(type(v) not in (int, float) or not math.isfinite(v) or not 25.5 <= v <= 58 for v in values)
            or any(b - a <= 2 for a, b in zip(values, values[1:]))):
        raise ValueError("rings_mm must be increasing radii in 25.5..58 mm, more than 2 mm apart")
    return values


# A Blu-ray has no ECC-block completion point to search around, and a drive that counts from another recording unit
# moves L by 71.7 mm, so the search is wider than the CD/DVD default (research/bd-1210/PLAN.md).
BD_L_RANGE_MM = (-80.0, 80.0)


def add_parser(sub):
    sp = sub.add_parser("photo", help="read the along-track residual from target photos (no drive access)")
    sp.add_argument("--run", required=True, help="calibration result directory")
    sp.add_argument("--media", required=True, choices=("cd", "dvd", "bd"))
    mode = sp.add_mutually_exclusive_group(required=True)
    mode.add_argument("--photos", nargs="+", help="image files")
    mode.add_argument("--manual-l", type=float, metavar="MM", help="save a manual along-track residual in mm")
    mode.add_argument("--list-burns", action="store_true",
                      help="list completed DVD check-disc burns for this geo run, newest first")
    sp.add_argument("--burn-record", metavar="ID",
                    help="with --photos, select the --list-burns ID matching the disc in your hand")
    sp.add_argument("--burn-log", metavar="PATH",
                    help="check-disc .burn.jsonl when the ISO is outside the workspace's iso folder")
    sp.add_argument("--rings-mm", type=float, nargs="+", help="target ring radii; default: the burned PN target")
    sp.add_argument("--burner", help="specific burner identity used for this target (unknown if omitted)")
    sp.add_argument("--burn-path", help="target burn program/path, e.g. DIS or IMAPI (never inferred)")
    sp.add_argument("--burn-mode", help="target burn mode, including sector layout/interleave (never inferred)")
    sp.add_argument("--disc-id", help="physical target disc identifier shared by these photos")
    sp.add_argument("--phi-correction", metavar="OUT.json",
                    help="also read the angle error ring band by ring band and write it as an angle-correction "
                         "file for image --correction; for a target bent like < or > that one L cannot fit")
    sp.add_argument("--phi-base", metavar="PATH",
                    help="with --phi-correction: the angle-correction the target was burned with "
                         "(default: this geo run's automatic correction, if it has one)")
    sp.add_argument("--threads", type=int, metavar="N",
                    help="how many cores to use; several photos are read at once, one on each, as far as free memory "
                         "allows (default: DISCPROBE_PHOTO_THREADS, else half the logical cores, at most 4)")
    sp.add_argument("--stop-after", type=int, metavar="N", default=0,
                    help="stop after N newly read photos fail if none have passed; 0 reads the whole batch")
    sp.epilog = i18n.tr("For later photos, list burns first, then use --photos ... --burn-record ID. Supply --disc-id if the disc number is missing or differs from the number on the disc.")
    sp.set_defaults(func=run)


def drive_identity(geo, folder):
    """Use the model AND the recorded device, never the model as a machine identity.

    Older summaries only have a model. Their run name retains the device selected
    by the page (geo-H-YYYYMMDD-HHMMSS on Windows).
    """
    identity = geo.get("identity") or {}
    device = identity.get("device_id") or identity.get("device")
    match = guide.RESULT_DIR.fullmatch(Path(folder).name)
    if not device and match and match['kind'] == 'geo' and match['tag']:
        tag = match['tag']
        device = tag + ":" if re.fullmatch(r"[A-Za-z]", tag) else tag
    return dict(model=identity.get("drive"), device_id=device,
                serial=identity.get("serial"), firmware=identity.get("firmware"),
                machine=socket.gethostname())


def has_known_reader(record, *, default_version=None):
    """Require one verified reader for the entire batch. Shots inherit the batch stamp."""
    version = record.get("reader_version", default_version)
    fingerprint = READER_SHA256_BY_VERSION.get(version) if isinstance(version, str) else None
    return (fingerprint is not None and record.get("reader_sha256") == fingerprint
            and all(shot.get("reader_version", version) == version
                    and shot.get("reader_sha256", fingerprint) == fingerprint
                    for shot in record.get("photos", [])))


def photo_l(geo_summary, photo_path=None, *, device_id=None, media=None, frozen=None):
    """The application gate for picture ISOs and presets. Refusals retain no L.

    No batch/MID participates in the drive comparison. Missing burn details stay
    unknown, scoped to this exact run; they are never guessed from its read method.
    """
    summary = Path(geo_summary).resolve()
    from . import starter
    if summary.is_dir():
        summary = starter.run_file(summary)
    if starter.is_record(summary):
        return starter.photo_decision(summary, photo_path, device_id=device_id, media=media, frozen=frozen)
    path = Path(photo_path).resolve() if photo_path else summary.parent / "photo.json"
    def refused(reason):
        return dict(written=False, reason=reason)
    try:
        raw = summary.read_bytes()
        geo = json.loads(raw)
        fit = geo.get("fit") or {}
        wanted = media or fit.get("media", "dvd")
        if wanted not in ("cd", "dvd") or fit.get("media") == "bd":
            return refused("unsupported_media: photo L supports CD and DVD only")
        if fit.get("model") == "clv":
            return refused("unsupported_model: CLV has no calibrated angle map")
        manual_path = summary.parent / MANUAL_L_FILE
        if frozen is not None and isinstance(frozen, dict) and frozen.get("origin") in ("manual-slider", "manual-cli"):
            provenance = frozen["provenance"]
            if _provenance_hash(provenance) != frozen.get("provenance_sha256"):
                return refused("invalid_saved_photo_L")
            manual = _manual_decision(summary, raw, fit, wanted, device_id, frozen["provenance"])
            return manual if not manual["written"] or manual == frozen else refused("invalid_saved_photo_L")
        if frozen is None and (photo_path is None or path == summary.parent / "photo.json" or path == manual_path):
            if manual_path.is_file():
                manual = _manual_decision(summary, raw, fit, wanted, device_id, json.loads(manual_path.read_bytes()))
                if manual["written"] or path == manual_path:
                    return manual
        if frozen is None and not path.is_file():
            return refused("no_photo")
        if frozen is not None:
            if not isinstance(frozen, dict) or frozen.get("written") is not True:
                return refused("invalid_saved_photo_L")
            provenance = frozen["provenance"]
            digest = hashlib.sha256(json.dumps(provenance, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            if (digest != frozen.get("provenance_sha256")
                    or provenance.get("policy") not in (PHOTO_L_POLICY, "two-poses-v1")
                    or provenance.get("L_mm") != frozen.get("L_mm")):
                return refused("invalid_saved_photo_L")
            path = Path(provenance["photo_json"]).resolve()
            record = dict(path=str(Path(provenance["geo_summary"]).parent), media=provenance["media"],
                          verdict=provenance["verdict"], offset_mm=provenance["L_mm"],
                          L_frames=frozen.get("frames"), photos=provenance["photos"],
                          reader_version=provenance["reader_version"], reader_sha256=provenance["reader_sha256"],
                          disc_id=provenance["disc_id"], burn_path=provenance["burn_path"],
                          source_geo=dict(run_id=provenance["geo_run_id"], sha256=provenance["geo_sha256"],
                                          drive_identity=provenance["drive_identity"]))
            if "burn_record" in provenance:
                record["burn_record"] = provenance["burn_record"]
            photo_hash = provenance["photo_sha256"]
        else:
            photo_raw = path.read_bytes()
            record = json.loads(photo_raw)
            photo_hash = hashlib.sha256(photo_raw).hexdigest()
        if not isinstance(record, dict):
            return refused("invalid_photo")
        if record.get("media") != wanted or fit.get("media", "dvd") != wanted:
            return refused("different_media")
        if record.get("verdict") != "ok":
            return refused("verdict_not_ok")
        if (record.get("application_agreement") is None
                and record.get("group", {}).get("status") not in (None, "ok")):
            return refused("verdict_not_ok")
        offset = record.get("offset_mm")
        if not _finite(offset):
            return refused("missing_L")
        if wanted == "cd":
            from .pcal import CD_FRAME_MM
            if not _finite(record.get("L_frames")):
                return refused("missing_L")
            if not math.isclose(record["L_frames"] * CD_FRAME_MM, offset, abs_tol=1e-9):
                return refused("inconsistent_L")
        source = record.get("source_geo") or {}
        run = source.get("run_id")
        # The original contract's path is the photo run, not just its basename.
        if (not record.get("path") or Path(record["path"]).resolve() != summary.parent
                or path.parent != summary.parent or (run and run != summary.parent.name)):
            return refused("different_run")
        current = drive_identity(geo, summary.parent)
        original = source.get("drive_identity")
        if not original:
            # A legacy model label cannot establish the original machine.
            return refused("unknown_drive")
        if (not all(isinstance(current[k], str) and current[k] for k in ("model", "device_id"))
                or not all(isinstance(original.get(k), str) and original[k]
                           for k in ("model", "device_id", "machine"))):
            return refused("unknown_drive")
        if original != current or (device_id is not None and device_id != current["device_id"]):
            return refused("different_drive")
        if source.get("sha256") != hashlib.sha256(raw).hexdigest():
            return refused("different_run")
        burn = record.get("burn_path") or {}
        if not all(isinstance(burn.get(k), str) and burn[k].strip() for k in ("burner", "path", "mode")):
            return refused("unknown_burn_path")
        if not isinstance(record.get("disc_id"), str) or not record["disc_id"].strip():
            return refused("unknown_disc")
        for shot in record.get("photos", []):
            if shot.get("status") == "ok":
                if not shot.get("disc_id"):
                    return refused("unknown_disc")
                if shot["disc_id"] != record["disc_id"]:
                    return refused("different_disc")
        if not has_known_reader(record, default_version="v1"):
            return refused("unknown_reader")
        legacy = frozen is not None and provenance["policy"] == "two-poses-v1"
        agreement = (_all_photo_agreement if legacy else photo_agreement)(record.get("photos", []))
        if not agreement["written"]:
            return agreement
        if not math.isclose(offset, agreement["L_mm"], abs_tol=1e-9):
            return refused("inconsistent_L")
        provenance = dict(geo_run_id=summary.parent.name, geo_summary=str(summary),
                          geo_sha256=source["sha256"], photo_json=str(path),
                          photo_sha256=photo_hash, media=wanted,
                          reader_version=record.get("reader_version", "v1"),
                          reader_sha256=record.get("reader_sha256"),
                          policy="two-poses-v1" if legacy else PHOTO_L_POLICY, L_mm=offset,
                          disc_id=record["disc_id"], drive_identity=current, burn_path=burn, verdict="ok",
                          photo_ids=agreement["photo_ids"],
                          input_sha256=agreement["input_sha256"],
                          photos=[{k: p.get(k) for k in ("id", "disc_id", "status", "L_mm", "zone_spread_mm", "c_deg", "input_sha256")}
                                  for p in record["photos"] if p.get("status") == "ok"],
                          scope="this geometry run and burn path; independent of disc batch")
        if not legacy:
            for saved, original in zip(provenance["photos"], (p for p in record["photos"] if p.get("status") == "ok")):
                saved["name"] = original.get("name")
                if "completion_blocks" in original:
                    saved["completion_blocks"] = original["completion_blocks"]
            provenance["outliers"] = agreement["outliers"]
            provenance["common_interval_mm"] = agreement["common_interval_mm"]
        if record.get("burn_record") is not None:
            provenance["burn_record"] = record["burn_record"]
        digest = hashlib.sha256(json.dumps(provenance, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        result = dict(written=True, L_mm=offset, provenance=provenance, provenance_sha256=digest,
                      reader_version=provenance["reader_version"])
        if not legacy:
            result["outliers"] = agreement["outliers"]
        if wanted == "cd":
            from .pcal import CD_FRAME_MM
            result["frames"] = offset / CD_FRAME_MM
            from .cd import FRAME_BITS, SECTOR_BITS
            result["channel_bits"] = result["frames"] * FRAME_BITS
        else:
            from .calib import SECTOR_BITS
            bit = fit.get("bit_nm_assumed")
            if not _finite(bit) or bit <= 0:
                return refused("unknown_channel_bit_length")
            result["channel_bits"] = offset / (bit * 1e-6)
            if any(p.get("completion_blocks") and p["id"] in agreement["photo_ids"] for p in provenance["photos"]):
                from . import dvd, pcal, read_completion
                blocks = pcal.dvd_completion_blocks(offset, bit)
                if blocks is not None:
                    result["completion_blocks"] = blocks
                    try:
                        assumed = read_completion.sectors(fit.get("completion_sectors", 0))
                        result["suggested_completion_sectors"] = read_completion.sectors(assumed + blocks * dvd.BLOCK_SECTORS)
                    except ValueError:
                        pass  # No usable absolute setting; the photo L still applies to this run.
        result["sectors"] = result["channel_bits"] / SECTOR_BITS
        return result
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return refused("invalid_photo")


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _provenance_hash(provenance):
    return hashlib.sha256(json.dumps(provenance, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _photo_json(record):
    return json.dumps(record, ensure_ascii=False, allow_nan=False, indent=2)


# Each photo's reading is kept under the run, keyed by everything the reader is given, so adding a photo reads
# only that photo (a Linux user's 19 photos were all read again for every one added, 2026-12-12).
READING_CACHE = ".photo-readings"
_CODE_SHA = None


def _reader_code_sha():
    """The reader's own source and the libraries that decode and filter: any change makes every reading stale."""
    global _CODE_SHA
    if _CODE_SHA is None:
        import cv2
        import numpy
        import PIL
        import scipy
        from . import pcal, tilephoto
        digest = hashlib.sha256()
        for module in (pcal, tilephoto):
            digest.update(Path(module.__file__).read_bytes())
        for version in (numpy.__version__, cv2.__version__, scipy.__version__, PIL.__version__):
            digest.update(version.encode() + b"\0")
        _CODE_SHA = digest.hexdigest()
    return _CODE_SHA


def _reading_key(digest, design, **inputs):
    from . import pcal
    return dict(format=1, input_sha256=digest, reader_version=pcal.reader_version(), code_sha256=_reader_code_sha(),
                design=design.name, rings=[[float(v) for v in ring] for ring in design.rings], **inputs)


def _plain(value):
    """True when JSON gives this value back as it is (tuples come back as lists, which read the same)."""
    kind = type(value)
    if kind is dict:
        return all(type(k) is str and _plain(v) for k, v in value.items())
    if kind in (list, tuple):
        return all(_plain(v) for v in value)
    return kind in (str, int, float, bool, type(None))


def _reading_file(folder, key):
    name = hashlib.sha256(json.dumps(key, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return folder / READING_CACHE / (name + ".json")


def _cached_reading(folder, key):
    try:
        saved = json.loads(_reading_file(folder, key).read_bytes())
        if isinstance(saved, dict) and saved.get("key") == key and isinstance(saved.get("reading"), dict):
            return saved["reading"]
    except (OSError, ValueError):
        pass
    return None


def _cache_reading(folder, key, reading):
    """Save a fresh reading and give it the values the cache gives back, so a later read gets exactly these.

    The same dict is refilled, not replaced: whoever holds the reader's result still sees what analyze adds to it."""
    if not _plain(reading):
        return reading
    text = json.dumps(dict(key=key, reading=reading))   # key order kept: photo.json lists them as read
    path = _reading_file(folder, key)
    temporary = path.with_name(".new-" + secrets.token_hex(8) + ".json")
    try:
        path.parent.mkdir(exist_ok=True)
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(path)
    except OSError:
        pass
    finally:
        temporary.unlink(missing_ok=True)
    back = json.loads(text)["reading"]
    reading.clear()
    reading.update(back)
    return reading


def photo_threads(threads=None):
    """Cores for reading photos: the number asked for, else DISCPROBE_PHOTO_THREADS, else half the logical cores
    up to 4. One photo gains little from more than one (only OpenCV's blurs and remaps use them: 26.2 s with 12
    threads, 29.0 s with one), so several photos are read at once instead; 12 photos on a 12-thread machine took
    318 s one at a time, 127 s four at once and 119 s six at once. A 2-thread laptop reads one at a time: with both
    kept busy the desktop and the browser had none."""
    if threads is None:
        try:
            threads = int(os.environ.get("DISCPROBE_PHOTO_THREADS", "0"))
        except ValueError:
            threads = 0
    return threads if threads > 0 else max(1, min(4, (os.cpu_count() or 2) // 2))


def _free_memory():
    """Bytes of memory free to use now, or None where the system does not say."""
    if os.name == "nt":
        import ctypes

        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong) for name in ("total", "free", "page_total", "page_free",
                                                        "virtual_total", "virtual_free", "extended")]
        status = Status(length=ctypes.sizeof(Status))
        return status.free if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def photo_workers(threads, pixels, free=None):
    """How many photos of these sizes (in pixels) to read at once with this many threads.

    A reading process takes about 0.25 GiB and 17 bytes a pixel. Half of the free memory stays free: two photos too
    many made an 8 GB laptop swap until it froze (2026-12-12)."""
    count = min(threads, len(pixels))
    if free is None:
        free = _free_memory()
    if count > 1 and free is not None:
        count = min(count, int(free / 2 // (2 ** 28 + 17 * max(pixels))))
    return max(1, count)


def _target(rings_mm):
    from . import pcal
    return pcal.design_burn() if rings_mm is None else pcal.design_pn(rings=rings_mm)


def _read_one(filename, rings_mm, options, threads):
    """In a worker process: one photo's reading and what the reader logged. (A design cannot be sent to a process.)"""
    from PIL import Image, ImageOps
    from . import pcal
    lines = []
    with Image.open(filename) as original:
        image = _decode_rgb(original, ImageOps)
    with _reader_threads(threads):
        return pcal.read_photo(image, _target(rings_mm), log=lambda *p: lines.append(" ".join(map(str, p))),
                               **options), lines


PARALLEL_MIN_PIXELS = 2_000_000     # reading smaller pictures takes less time than starting a process


def _read_together(jobs, rings_mm, threads, begin, done, allowance=None):
    """Read several photos at once, each in a process of its own, and call done(digest, reading, lines) for each.

    jobs: digest -> (filename, pixels, reader options). A photo whose reading fails here is left out, and so are the
    rest if a process dies (out of memory, say): the caller reads those one at a time and reports them as before."""
    if allowance is None:
        jobs = {k: v for k, v in jobs.items() if v[1] >= PARALLEL_MIN_PIXELS}
    count = photo_workers(threads, [v[1] for v in jobs.values()]) if len(jobs) > 1 else 1
    if count < 2:
        return
    from concurrent.futures import ProcessPoolExecutor, as_completed
    from concurrent.futures.process import BrokenProcessPool
    from .qos import keep_full_speed
    log(f"Reading {len(jobs)} photos, {count} at a time")
    begin()
    try:
        with ProcessPoolExecutor(max_workers=count, initializer=keep_full_speed) as pool:
            def submit(job):
                digest, (name, _, options) = job
                return pool.submit(_read_one, str(name), rings_mm, options, max(1, threads // count)), digest

            def completed():
                if allowance is None:
                    waiting = dict(map(submit, jobs.items()))
                    for future in as_completed(waiting):
                        yield future, waiting[future]
                    return
                remaining = iter(jobs.items())
                waiting = collections.deque()
                retry_here = False
                while True:
                    # Reserve a place for each unfinished photo so the same prefix is read at any worker count.
                    while not retry_here and len(waiting) < min(count, allowance()):
                        job = next(remaining, None)
                        if job is None:
                            break
                        try:
                            waiting.append(submit(job))
                        except BrokenProcessPool:
                            retry_here = True
                    if not waiting:
                        break
                    future, digest = waiting.popleft()
                    yield future, digest
                    if future.exception() is not None:
                        retry_here = True
                if retry_here:
                    log(i18n.tr("Reading the remaining photos one at a time"))

            for future, digest in completed():
                try:
                    reading, lines = future.result()
                except BrokenProcessPool:
                    if allowance is None:
                        raise
                    continue
                except Exception as exc:
                    log(f"{Path(jobs[digest][0]).name}: not read in its own process "
                        f"({type(exc).__name__}: {exc}); trying again here")
                    continue
                done(digest, reading, lines)
    except BrokenProcessPool:
        log("A reading process stopped; reading the remaining photos one at a time")


@contextlib.contextmanager
def _reader_threads(threads):
    import cv2
    before = cv2.getNumThreads()
    cv2.setNumThreads(threads)
    try:
        yield
    finally:
        cv2.setNumThreads(before)


def _decode_rgb(original, ImageOps):
    """np.asarray(ImageOps.exif_transpose(original).convert("RGB")) with two fewer full-size copies in between:
    the turn is done in place and an RGB image is not converted to itself. The pixels are the same."""
    import numpy as np
    ImageOps.exif_transpose(original, in_place=True)
    return np.asarray(original if original.mode == "RGB" else original.convert("RGB"))


def forget_readings(folder, digests):
    """Drop the saved readings of photos with these contents."""
    digests = set(digests)
    cache = Path(folder) / READING_CACHE
    if not digests or not cache.is_dir():
        return
    for path in cache.glob("*.json"):
        try:
            if json.loads(path.read_bytes())["key"]["input_sha256"] in digests:
                path.unlink()
        except (OSError, ValueError, KeyError, TypeError):
            continue


def _manual_decision(summary, raw, fit, media, device_id, provenance):
    def refused(reason):
        return dict(written=False, reason=reason)

    if not isinstance(provenance, dict) or provenance.get("policy") != MANUAL_L_POLICY:
        return refused("invalid_photo")
    origin, offset = provenance.get("origin"), provenance.get("L_mm")
    if origin not in ("manual-slider", "manual-cli") or not _finite(offset):
        return refused("invalid_photo")
    if provenance.get("media") != media or media != fit.get("media", "dvd"):
        return refused("different_media")
    if provenance.get("geo_sha256") != hashlib.sha256(raw).hexdigest() or provenance.get("geo_summary") != str(summary):
        return refused("different_run")
    current_drive = drive_identity(json.loads(raw), summary.parent)
    if current_drive != provenance.get("drive_identity") or (device_id is not None and device_id != current_drive["device_id"]):
        return refused("different_drive")
    from .calib import SECTOR_BITS
    result = dict(written=True, L_mm=offset, origin=origin, provenance=provenance,
                  provenance_sha256=_provenance_hash(provenance))
    if media == "cd":
        from .pcal import CD_FRAME_MM
        from .cd import FRAME_BITS, SECTOR_BITS
        result["frames"] = offset / CD_FRAME_MM
        result["channel_bits"] = result["frames"] * FRAME_BITS
    else:
        bit = fit.get("bit_nm_assumed")
        if not _finite(bit) or bit <= 0:
            return refused("unknown_channel_bit_length")
        result["channel_bits"] = offset / (bit * 1e-6)
    result["sectors"] = result["channel_bits"] / SECTOR_BITS
    try:
        shifted_u(fit, result)
    except (ValueError, TypeError, KeyError, OverflowError):
        return refused("invalid_manual_L")
    return result


def save_manual_l(folder, media, offset, *, evidence=None, expected_geo=None):
    """Record an explicit override for one geometry run; leave automatic evidence intact."""
    folder = Path(folder).resolve(strict=True)
    summary = folder / "summary.json"
    raw = summary.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    geo = json.loads(raw)
    fit = geo.get("fit") or {}
    if expected_geo is not None and expected_geo != digest:
        raise ValueError("the measurement changed; read the photo again")
    if media not in ("cd", "dvd") or fit.get("model") == "clv":
        raise ValueError("manual L requires a CD or DVD angle map")
    if not _finite(offset):
        raise ValueError("manual L must be finite")
    provenance = dict(policy=MANUAL_L_POLICY, origin="manual-slider" if evidence else "manual-cli",
                      geo_run_id=folder.name, geo_summary=str(summary), geo_sha256=digest, drive_identity=drive_identity(geo, folder),
                      media=media, L_mm=offset)
    if evidence:
        provenance["alignment"] = evidence
    decision = _manual_decision(summary, raw, fit, media, None, provenance)
    if not decision["written"]:
        raise ValueError(decision["reason"])
    target = folder / MANUAL_L_FILE
    temporary = folder / (".photo-manual-" + secrets.token_hex(8) + ".json")
    try:
        temporary.write_text(json.dumps(provenance, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return decision


def _all_photo_agreement(photos):
    """Validate evidence saved under the original all-photo policy only.

    The stated spread is the full radial-zone spread (not a probability). Each
    interval has half that width. Require overlap for every pair and at least
    10 degrees of measured disc rotation, plus distinct original input hashes.
    """
    use = [p for p in photos if p.get("status") == "ok"]
    def no(reason):
        return dict(written=False, reason=reason)
    if len(use) < 2:
        return no("one_photo_provisional" if use else "no_accepted_photos")
    if any(not all(_finite(p.get(k)) for k in ("L_mm", "zone_spread_mm", "c_deg"))
           or p["zone_spread_mm"] < 0 for p in use):
        return no("unknown_spread_or_pose")
    hashes = [p.get("input_sha256") for p in use]
    if any(not isinstance(h, str) or not re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes):
        return no("unknown_photo_input")
    if len(set(hashes)) != len(use):
        return no("duplicate_photo")
    different = False
    for i, a in enumerate(use):
        for b in use[i + 1:]:
            if abs(a["L_mm"] - b["L_mm"]) > (a["zone_spread_mm"] + b["zone_spread_mm"]) / 2:
                return no("photos_disagree")
            different |= abs((a["c_deg"] - b["c_deg"] + 180) % 360 - 180) >= 10
    if not different:
        return no("same_pose")
    lo = max(p["L_mm"] - p["zone_spread_mm"] / 2 for p in use)
    hi = min(p["L_mm"] + p["zone_spread_mm"] / 2 for p in use)
    # The mean may fall outside a narrow member's interval; use the intersection.
    value = min(hi, max(lo, sum(p["L_mm"] for p in use) / len(use)))
    return dict(written=True, L_mm=value, photo_ids=[p.get("id") for p in use], input_sha256=hashes)


def photo_agreement(photos):
    """Use a unique largest common-point set containing ceil(2*n/3) ok shots.

    Closed intervals use zone_spread_mm as full width. Distinct maximum sets
    occupy separate common-point regions, even when a broad shot bridges them;
    do not break such a tie by input order, pose, hashes, or proximity to zero.
    """
    use = [p for p in photos if p.get("status") == "ok"]
    def no(reason, *, outliers=None, **details):
        return dict(written=False, reason=reason, outliers=outliers or [], **details)
    if len(use) < 2:
        return no("one_photo_provisional" if use else "no_accepted_photos")
    if any(not all(_finite(p.get(k)) for k in ("L_mm", "zone_spread_mm", "c_deg"))
           or p["zone_spread_mm"] < 0 for p in use):
        return no("unknown_spread_or_pose")
    hashes = [p.get("input_sha256") for p in use]
    if any(not isinstance(h, str) or not re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes):
        return no("unknown_photo_input")
    events = {}
    for i, p in enumerate(use):
        lo = p["L_mm"] - p["zone_spread_mm"] / 2
        hi = p["L_mm"] + p["zone_spread_mm"] / 2
        events.setdefault(lo, [set(), set()])[0].add(i)
        events.setdefault(hi, [set(), set()])[1].add(i)
    active, largest, sets = set(), 0, set()
    for point in sorted(events):
        starts, ends = events[point]
        active.update(starts)  # Touching endpoints count, including zero-width intervals.
        if len(active) > largest:
            largest, sets = len(active), {frozenset(active)}
        elif len(active) == largest:
            sets.add(frozenset(active))
        active.difference_update(ends)
    required = (2 * len(use) + 2) // 3
    chosen = next(iter(sets)) if len(sets) == 1 else None
    members = [p for i, p in enumerate(use) if chosen is not None and i in chosen]
    outliers = [dict(id=p.get("id"), name=p.get("name") or p.get("id"),
                     L_mm=p["L_mm"], reason="outside_common_interval",
                     suggestion="Turn the disc and reshoot this photo.")
                for i, p in enumerate(use) if chosen is not None and i not in chosen]
    if largest < max(2, required):
        return no("photos_disagree", outliers=outliers,
                  agreeing_count=largest, ok_count=len(use), required_count=required)
    if len(sets) != 1:
        return no("ambiguous_majority", agreeing_count=largest, ok_count=len(use), required_count=required)
    if len({p["input_sha256"] for p in members}) < 2:
        return no("duplicate_photo", outliers=outliers)
    if not any(abs((a["c_deg"] - b["c_deg"] + 180) % 360 - 180) >= 10
               for i, a in enumerate(members) for b in members[i + 1:]):
        return no("same_pose", outliers=outliers)
    lo = max(p["L_mm"] - p["zone_spread_mm"] / 2 for p in members)
    hi = min(p["L_mm"] + p["zone_spread_mm"] / 2 for p in members)
    value = min(hi, max(lo, statistics.median(p["L_mm"] for p in members)))
    return dict(written=True, L_mm=value, photo_ids=[p.get("id") for p in members],
                input_sha256=[p["input_sha256"] for p in members], outliers=outliers,
                common_interval_mm=[lo, hi], agreeing_count=largest,
                ok_count=len(use), required_count=required)


def photo_shift(geo_summary, photo_path=None, *, device_id=None, dvd=False):
    """Photo L for a DIS preset; eligibility is decided only by photo_l.

    A CD decision carries frames. A DVD decision is used only when the caller can apply it
    (`dvd=True`, as disexport does with shifted_u, the same way image does)."""
    decision = photo_l(geo_summary, photo_path, device_id=device_id)
    if decision["written"] and "frames" not in decision and not dvd:
        return dict(written=False, reason="not_cd")
    return decision


def shifted_u(fit, decision):
    """theta(n-d), modulo a free rotation; d is channel bits, never CD frames on DVD."""
    if not decision.get("written"):
        return fit["u"]
    if fit.get("model") == "clv" or fit.get("media", "dvd") not in ("cd", "dvd"):
        raise ValueError("Photo L needs a CD or DVD constant-pitch angle map")
    if fit.get("media") == "cd":
        from .pcal import CD_FRAME_MM
        from .cd import FRAME_BITS
        d = decision["L_mm"] / CD_FRAME_MM * FRAME_BITS
    else:
        d = decision["L_mm"] / (fit["bit_nm_assumed"] * 1e-6)
    squared = fit["u"] ** 2 - fit["v"] * d / math.pi
    if not math.isfinite(squared) or squared <= 0:
        raise ValueError("Photo L moves the geometry origin outside the supported spiral")
    return math.sqrt(squared)


def image_photo_l(geo_summary, output, *, media, device_id=None, disabled=False, suffix=".image.json"):
    """Reuse this output's immutable accepted evidence when reopening the same run."""
    if disabled:
        return dict(written=False, reason="opted_out")
    saved = Path(output).with_suffix(suffix)
    if saved.is_file():
        try:
            decision = json.loads(saved.read_text(encoding="utf-8")).get("photo_l")
            if decision and decision.get("written"):
                return photo_l(geo_summary, device_id=device_id, media=media, frozen=decision)
        except (OSError, ValueError, TypeError, AttributeError):
            return dict(written=False, reason="invalid_saved_photo_L")
    return photo_l(geo_summary, device_id=device_id, media=media)


def analyze(run_dir, media, photos, rings_mm=None, *, burner=None, burn_path=None, burn_mode=None, disc_id=None,
            burn_record=None, phi_out=None, phi_base=None, threads=None, stop_after=0):
    """Return and persist both the contract result and the original reader diagnostics.

    Geometry is inferred from rings by the frozen reader; geo's fit is not fed back into it.
    Its source summary/hash are retained because this residual belongs to this run and path.
    A provisional reader value never becomes an applicable offset.
    """
    from . import pcal, starter
    import numpy as np
    from PIL import Image, ImageOps, UnidentifiedImageError

    folder = Path(run_dir).resolve(strict=True)
    if not folder.is_dir() or media not in ("cd", "dvd", "bd"):
        raise ValueError("an existing run directory and cd, dvd or bd media are required")
    summary = starter.run_file(folder)
    trial = summary.name == starter.FILE
    starter_evidence = None
    if trial:
        if media != 'dvd' or rings_mm is not None:
            raise ValueError(starter.REFUSAL)
        try:
            document, sha = starter.read(summary)
            starter_evidence = starter.receipt(summary, document, sha, disc_id)
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise ValueError(f'{starter.REFUSAL} ({error})') from None
        expected = starter_evidence['burn_path']
        if any(value is not None and value != expected[key]
               for key, value in (('burner', burner), ('path', burn_path), ('mode', burn_mode))):
            raise ValueError(starter.REFUSAL)
        burner, burn_path, burn_mode = (expected[k] for k in ('burner', 'path', 'mode'))
    if phi_out is not None and trial:
        raise ValueError(starter.REFUSAL)
    rings_mm = rings_arg(rings_mm)
    design = _target(rings_mm)
    source = summary.read_bytes() if summary.is_file() else None
    geo = json.loads(source) if source else {}
    # A starter preset has no local timing measurement to attribute to this drive.
    fit = geo.get("fit")
    is_bd = isinstance(fit, dict) and (fit.get("model") == "clv" or fit.get("media") == "bd")
    if (media == "bd") != is_bd:
        raise ValueError("--media bd is for a Blu-ray geo run, and a Blu-ray geo run needs --media bd")
    bit = (fit.get("bit_nm_assumed") if media == "dvd" and not trial and isinstance(fit, dict)
           and fit.get("media", "dvd") == "dvd" and fit.get("model") != "clv" else None)
    dvd_bit_nm = bit if _finite(bit) and bit > 0 else None
    inputs = list(photos)
    if not inputs:
        raise ValueError("at least one photo is required")
    if type(stop_after) is not int or stop_after < 0:
        raise ValueError(i18n.tr("--stop-after needs a whole number of 0 or more"))
    readings, per_photo, seen = [], [], set()
    cache = os.environ.get("DISCPROBE_PHOTO_CACHE", "1") != "0"
    threads = photo_threads(threads)

    def photo_digest(filename):
        with open(filename, "rb") as stream:
            checksum = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                checksum.update(chunk)
            return checksum.hexdigest()

    def reader_inputs(original, digest):
        """What the reader is told about an opened photo, and the key its reading is saved under."""
        f35 = None
        try:
            f35 = original.getexif().get_ifd(0x8769).get(0xA405)
        except (AttributeError, ValueError, TypeError, KeyError):
            pass
        # Turning the image swaps width and height, so the long side is known before it is decoded.
        focal = float(f35) / 36 * max(original.size) if f35 else None
        key = _reading_key(digest, design, focal_px=focal, media=media, dvd_bit_nm=dvd_bit_nm,
                           L_range=list(BD_L_RANGE_MM if media == "bd" else pcal.DEFAULT_L_RANGE),
                           phi=phi_out is not None)
        options = dict(focal_px=focal, dvd_bit_nm=dvd_bit_nm,
                       **({"L_range": BD_L_RANGE_MM} if media == "bd" else {}),
                       **({"phi": True} if phi_out is not None else {}))
        return key, options

    reached = -1

    def progress(count):
        nonlocal reached
        if count <= reached:       # photos read at once are counted before the loop gets to them
            return
        reached = count
        stage = f"reading photo {min(count + 1, len(inputs))}/{len(inputs)}"
        ui.event("progress", stage=stage, fraction=count / len(inputs))
        print(stage, flush=True)

    # With more than one new photo, read them at once first; the loop below then only puts them in order.
    ready, jobs = {}, {}
    failures = collections.Counter()
    has_ok = False

    def allowance():
        return len(inputs) if has_ok else stop_after - sum(failures.values())

    def tried_new(reading):
        nonlocal has_ok
        status = reading["status"]
        if status == "ok":
            has_ok = True
        elif status not in ("duplicate_photo", "unreadable_image"):
            failures[status] += 1

    if stop_after or (threads > 1 and len(inputs) > 1):
        for _, filename in inputs:
            try:
                digest = photo_digest(filename)
                with Image.open(filename) as original:
                    key, options = reader_inputs(original, digest)
                    if digest in jobs:
                        continue
                    saved = _cached_reading(folder, key) if cache else None
                    if stop_after and saved and saved["status"] == "ok":
                        has_ok = True
                    if not saved:
                        jobs[digest] = (filename, math.prod(original.size), options, key)
            except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
                continue       # reported by the loop below

        def done(digest, reading, lines):
            for line in lines:
                log(line)
            ready[digest] = _cache_reading(folder, jobs[digest][3], reading) if cache else reading
            if stop_after:
                tried_new(reading)
            progress(len(inputs) - len(jobs) + len(ready))

        _read_together({digest: job[:3] for digest, job in jobs.items()}, rings_mm, threads,
                       lambda: progress(len(inputs) - len(jobs)), done,
                       **({"allowance": allowance} if stop_after else {}))
    for i, (ident, filename) in enumerate(inputs, 1):
        digest = None
        progress(i - 1)
        try:
            digest = photo_digest(filename)
            duplicate = digest in seen
            seen.add(digest)
            image = None
            saved = ready.get(digest)
            together = saved is not None
            with Image.open(filename) as original:
                key, options = reader_inputs(original, digest)
                if not duplicate and cache and not together:
                    saved = _cached_reading(folder, key)
                if saved is None and (not stop_after or (not duplicate and allowance())):
                    image = _decode_rgb(original, ImageOps)
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
            reading = {"status": "unreadable_image"}
        else:
            # Copies of one shot cannot satisfy the frozen reader's two-photo requirement.
            if duplicate:
                reading = {"status": "duplicate_photo"}
            elif saved is not None:
                reading = saved
                if not together:
                    log(f"{Path(filename).name}: read before with the same reader; that reading is used")
            elif image is None:
                reading = {"status": "not_read"}
            else:
                try:
                    with _reader_threads(threads):
                        reading = pcal.read_photo(image, design, log=lambda *p: log(" ".join(map(str, p))), **options)
                except Exception as exc:
                    if isinstance(exc, (ValueError, ZeroDivisionError, FloatingPointError)) or type(exc).__module__.startswith("cv2"):
                        log(f"{Path(filename).name}: could not read this photo ({type(exc).__name__}: {exc})")
                        reading = {"status": "unreadable_image"}
                    else:
                        raise
                else:
                    if cache:
                        reading = _cache_reading(folder, key, reading)
                finally:
                    image = None
                if stop_after:
                    tried_new(reading)
        reading["id"] = ident
        reading["name"] = Path(filename).name
        if Path(filename).resolve().parent == folder / "photos":
            # Preserve uploaded display names in the saved evidence, even after deletion.
            try:
                meta = json.loads(Path(filename).with_suffix(".json").read_bytes())
                if meta.get("id") == ident and isinstance(meta.get("name"), str) and meta["name"]:
                    reading["name"] = meta["name"]
            except (OSError, ValueError, AttributeError):
                pass
        reading["disc_id"] = disc_id
        reading["input_sha256"] = None if reading["status"] == "not_read" else digest
        diagnostics = photo_diagnostics(reading)
        if "completion_blocks" in reading:
            diagnostics["completion_blocks"] = reading["completion_blocks"]
        reading.update(diagnostics)
        readings.append(reading)
        status = reading["status"]
        if status == "not_read":
            from .zh import TEXT
            reading.update(reason=NOT_READ_REASON, reason_zh=TEXT[NOT_READ_REASON])
            diagnostics["reason_zh"] = reading["reason_zh"]
        per_photo.append(dict(id=ident, verdict="ok" if status == "ok" else "unsure", status=status,
                              reason=reading["reason"] if status == "not_read" else REASONS.get(
                                  status, "The reader cannot determine a reliable alignment."),
                              **diagnostics))
        log(f"{ident}: {i18n.tr(NOT_READ_REASON) if status == 'not_read' else status}")
    used = [p for p in readings if p["status"] != "not_read"]
    group = pcal.combine(used)
    agreement = photo_agreement(used)
    accepted = agreement["written"]
    offset = agreement.get("L_mm") if accepted else None
    result = dict(verdict="ok" if accepted else "unsure", per_photo=per_photo,
                  rings_mm=[r for r, _, _ in design.rings] if any(p.get("H") for p in readings) else None,
                  offset_mm=offset, L_frames=offset / pcal.CD_FRAME_MM if accepted and media == "cd" else None,
                  confidence=None, path=str(folder), outliers=agreement["outliers"])
    single = [p for p in readings if p.get("status") == "ok"]
    result["provisional_mm"] = single[0].get("L_mm") if len(single) == 1 else None
    if len(used) < len(readings):
        result["stopped_early"] = dict(read=sum(failures.values()), left=len(readings) - len(used),
                                       statuses=dict(sorted(failures.items())))
    if media == "bd":
        # The same L in recording units: a drive whose sector count starts a whole unit off shows as a whole number.
        from .imagedisc import BD_RUB_BITS
        unit_mm = BD_RUB_BITS * float(fit.get("bit_nm_assumed") or 74.5) * 1e-6
        result["recording_unit_mm"] = unit_mm
        result["L_units"] = None if offset is None else offset / unit_mm
    # No calibrated probability was established by the research; keep confidence unknown.
    reader_version = pcal.reader_version()
    reader_sha256 = READER_SHA256_BY_VERSION[reader_version.removesuffix("-candidate")]
    record = dict(**result, media=media, reader_version=reader_version, reader_sha256=reader_sha256,
                  photos=readings, group=group, application_agreement=agreement, disc_id=disc_id,
                  burn_path=dict(burner=burner, path=burn_path, mode=burn_mode),
                  source_geo=dict(sha256=hashlib.sha256(source).hexdigest() if source else None,
                                  run_id=folder.name, drive_identity=drive_identity(geo, folder),
                                  identity=geo.get("identity"), setup=geo.get("setup")))
    if burn_record is not None:
        record["burn_record"] = burn_record
    if phi_out is not None:
        record["phi"] = pcal.combine_phi([p.get("phi") for p in used])
        # Binds the file to this read; named before it exists and dropped below if none is written.
        record["phi"]["read_id"] = secrets.token_hex(8)
        record["phi"]["correction"] = result["phi_correction"] = str(Path(phi_out).resolve())
    if trial:
        del record['source_geo']
        record['source_starter'] = starter_evidence
    target = folder / "photo.json"

    def save():
        temporary = folder / (".photo-" + secrets.token_hex(8) + ".json")
        try:
            temporary.write_text(_photo_json(record), encoding="utf-8")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)

    save()
    if phi_out is not None:
        # Take out only the L a picture made now applies by itself (the photo_l gate), not this read's offset:
        # a refused photo L (unknown drive, no burn details) leaves the whole of it in the file.
        try:
            decision = photo_l(summary)
        except Exception:
            decision = {}
        applied = decision["L_mm"] if decision.get("written") and _finite(decision.get("L_mm")) else None
        try:
            written = write_phi_correction(phi_out, record["phi"], folder=folder, fit=fit, base=phi_base,
                                           applied_L_mm=applied, photos=[p.get("name") for p in used],
                                           read_id=record["phi"]["read_id"])
        except ValueError as exc:
            record["phi"]["correction"] = result["phi_correction"] = None
            record["phi"]["why"] = str(exc)
            save()
            log(f"No angle correction written: {exc}")
        else:
            taken = (f"photo L {applied:+.4f} mm taken out, as image applies it" if applied is not None
                     else "no photo L taken out: image does not apply one for this run")
            log(f"Angle correction from the photos: {Path(phi_out).resolve()} "
                f"({written['bins']} bands, {written['radius_valid_mm'][0]:.2f}-{written['radius_valid_mm'][1]:.2f} mm, "
                f"bend {written['bend_rms_deg']:.3f} deg rms; {taken}). Use it with image --correction.")
    if trial:
        application = starter.photo_decision(summary, target, media=media)
        result['starter'] = dict(written=application['written'], reason=application.get('reason'))
        if not application['written']:
            reason = application['reason']
            log(f'{starter.REFUSAL} ({REASONS.get(reason, reason)})')
    ui.event("progress", stage=f"reading photo {len(inputs)}/{len(inputs)}", fraction=1.0)
    ui.event("result", step="photo", **result)
    log(f"Photo verdict: {result['verdict']}" + (f", offset {offset:+.6f} mm" if offset is not None else
                                              ": " + agreement.get("reason", group.get("why", "take another photo"))))
    if accepted and any(p.get("completion_blocks") for p in readings):
        application = photo_l(summary)
        blocks = application.get("completion_blocks")
        if blocks and "suggested_completion_sectors" in application:
            from .dvd import BLOCK_SECTORS
            direction = i18n.tr("later" if blocks > 0 else "earlier")
            unit = i18n.tr("ECC block" if abs(blocks) == 1 else "ECC blocks")
            log(i18n.tr("This drive reports read completion about {n} {unit} ({delta} sectors) {direction} than assumed. "
                        "The photos include this offset. You can generate the picture now. "
                        "For future measurements use --completion-sectors {sectors} or record it under "
                        "dvd_read_completion in presets/drives.json.").format(
                            n=abs(blocks), unit=unit, delta=abs(blocks) * BLOCK_SECTORS, direction=direction,
                            sectors=application["suggested_completion_sectors"]))
    if media == "bd" and accepted:
        log(i18n.tr("Blu-ray L is {units:+.3f} recording units. It is saved with the photos; nothing applies it yet.")
            .format(units=result["L_units"]))
    if result["provisional_mm"] is not None:
        log(f"Provisional photo L: {result['provisional_mm']:+.6f} mm; take another pose before applying it.")
    for outlier in result["outliers"]:
        log(f"{outlier['name']}: L={outlier['L_mm']:+.6f} mm; {outlier['reason']}. {outlier['suggestion']}")
    return result


PHI_MEANING = ("a byte placed at model angle theta appears at theta + phi(r) (degrees, counter-clockwise "
               "in data-side view); draw with the design sampled at theta + phi(r)")


def write_phi_correction(path, combined, *, folder, fit, base=None, applied_L_mm=None, photos=(), read_id=None):
    """The photos' phi(r) as an angle-correction file, added to the correction the target was burned with.

    The target was laid out with `base`, so the photos show only what it left: the file holds the sum. Any L that
    image applies by itself (applied_L_mm, from photo_l) is taken out, so image does not count it twice. Linear between
    band centres, held constant outside the bands (as every correction file is)."""
    from . import pcal
    from .imagedisc import geometry_fit, load_correction
    import numpy as np

    if combined.get("status") != "ok":
        raise ValueError(f"no usable phi(r) in these photos ({combined.get('status')})")
    r = np.array(combined["radius_mm"], float)
    phi = np.array([np.nan if x is None else x for x in combined["phi_deg"]], float)
    keep = np.isfinite(phi)
    r, phi = r[keep], phi[keep]
    if len(r) < pcal.PHI_MIN_BINS or r[-1] - r[0] < pcal.PHI_MIN_SPAN_MM:
        raise ValueError(f"phi(r) covers {len(r)} bands over {r[-1] - r[0] if len(r) else 0:.1f} mm; "
                         f"need {pcal.PHI_MIN_BINS} over {pcal.PHI_MIN_SPAN_MM:.0f} mm")
    if applied_L_mm is not None:
        phi = phi - np.degrees(applied_L_mm / r)
    if base is None and isinstance(fit, dict) and fit.get("correction_file"):
        name = fit["correction_file"]
        if Path(name).name != name:
            raise ValueError("invalid automatic correction filename")
        if not (folder / name).is_file():
            raise ValueError("the geo run's automatic correction is missing; give --phi-base")
        base = folder / name
    total = phi + (load_correction(str(base))(r) if base is not None else 0.0)
    A = np.column_stack([np.ones_like(r), 1 / r])
    q, *_ = np.linalg.lstsq(A, phi, rcond=None)
    out = {"kind": "angle-correction", "meaning": PHI_MEANING, "source": "photo-phi",
           "radius_valid_mm": [float(r[0]), float(r[-1])],
           "spline": {"t": [float(r[0])] + r.tolist() + [float(r[-1])], "c": total.tolist(), "k": 1},
           "photos": [p for p in photos if p], "n_photos": combined["n_photos"], "bins": int(len(r)),
           "rms_between_photos_deg": combined.get("rms_between_photos_deg"),
           "bend_rms_deg": float(np.sqrt(np.mean((phi - A @ q) ** 2))),
           "applied_L_mm": applied_L_mm, "base": None if base is None else Path(base).name}
    if read_id is not None:
        out["read_id"] = read_id
    if (geo := geometry_fit(str(folder))) is not None:
        out["geo_fit"] = geo
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(path).with_name("." + Path(path).name + "." + secrets.token_hex(4))
    try:
        temporary.write_text(json.dumps(out, indent=2), encoding="utf-8")
        load_correction(str(temporary))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return out


# Where the pages ask the photo read for its angle correction, inside the geo run's folder.
PHI_FILE = "phi.json"


def photo_phi(run_dir):
    """The angle correction the run's latest photo read wrote (PHI_FILE), while it still belongs to that read.

    None when the latest read wrote none, or the file is not the one photo.json names (same path and read_id).
    The file takes out the photo L image applied when it was written (applied_L_mm, None for none), so a picture
    may use it only while the same L is applied; usable_photo_phi() checks that against photo_l(). Reads files only."""
    folder = Path(run_dir)
    path = folder / PHI_FILE
    if not path.is_file():
        return None
    try:
        record = json.loads((folder / "photo.json").read_text(encoding="utf-8"))
        summary = record.get("phi") if isinstance(record, dict) else None
        if not isinstance(summary, dict) or not isinstance(summary.get("correction"), str):
            return None
        if Path(summary["correction"]).resolve() != path.resolve():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict) or data.get("source") != "photo-phi" or not isinstance(data.get("read_id"), str) or data["read_id"] != summary.get("read_id"):
        return None
    out = dict(path=str(path.resolve()), applied_L_mm=data.get("applied_L_mm"))
    for key in ("bend_rms_deg", "n_photos", "bins", "rms_between_photos_deg", "radius_valid_mm"):
        out[key] = data.get(key)
    return out


def usable_photo_phi(run_dir, *, device_id=None, no_photo_l=False):
    """photo_phi() when a picture made now would apply the very photo L its file took out, else None."""
    found = photo_phi(run_dir)
    if found is None:
        return None
    from . import starter
    if starter.run_file(Path(run_dir)).name == starter.FILE:
        return None
    applied = found["applied_L_mm"]
    try:
        decision = {"written": False} if no_photo_l else photo_l(Path(run_dir), device_id=device_id)
    except Exception:
        return None
    if decision.get("written"):
        same = isinstance(applied, (int, float)) and abs(float(decision.get("L_mm")) - applied) <= 1e-9
    else:
        same = applied is None
    return found if same else None


def phi_summary(combined):
    """The pooled phi(r) as the pages show it: its status, how many photos, and whether a correction was written."""
    return {"status": combined.get("status"), "n_photos": combined.get("n_photos"),
            "rms_between_photos_deg": combined.get("rms_between_photos_deg"),
            "correction": bool(combined.get("correction")), "why": combined.get("why")}


def log(message):
    ui.event("log", text=message, level="info")
    print(message, flush=True)


def run(args):
    try:
        list_burns = getattr(args, "list_burns", False)
        selected = getattr(args, "burn_record", None)
        burn_log = getattr(args, "burn_log", None)
        if getattr(args, "phi_base", None) is not None and getattr(args, "phi_correction", None) is None:
            raise ValueError("--phi-base goes with --phi-correction")
        options = ({"phi_out": args.phi_correction, "phi_base": args.phi_base}
               if getattr(args, "phi_correction", None) is not None else {})
        threads = getattr(args, "threads", None)
        if threads is not None and threads < 1:
            raise ValueError("--threads needs a positive number")
        options["threads"] = threads
        stop_after = getattr(args, "stop_after", 0)
        if stop_after:
            if getattr(args, "photos", None) is None:
                raise ValueError(i18n.tr("--stop-after goes with --photos"))
            options["stop_after"] = stop_after
        if list_burns or selected is not None or burn_log is not None:
            if (args.media != "dvd" or any(getattr(args, key, None) is not None
                    for key in ("burner", "burn_path", "burn_mode", "manual_l"))
                    or list_burns and (selected is not None or args.disc_id is not None)
                    or not list_burns and not photo_burns.valid_record_id(selected)):
                raise ValueError(i18n.tr("Use --media dvd with --list-burns or --photos and --burn-record ID."))
            if list_burns:
                _list_burns(args.run, burn_log)
            else:
                evidence = photo_burns.select(Path.cwd(), args.run, selected, disc_id=args.disc_id, burn_log=burn_log)
                result = analyze(args.run, args.media, [(Path(p).stem, p) for p in args.photos], args.rings_mm, **evidence, **options)
                log(i18n.tr("Next: generate the picture with this geo run." if result["verdict"] == "ok"
                            else "Next: take photos at different angles and read them again with this burn record."))
            return
        if getattr(args, "manual_l", None) is not None:
            from .starter import FILE, REFUSAL, run_file
            if run_file(args.run).name == FILE:
                raise ValueError(REFUSAL)
            decision = save_manual_l(args.run, args.media, args.manual_l)
            log(f"Manual along-track L: {args.manual_l:+.6f} mm ({decision['origin']})")
            ui.event("result", step="photo", path=str(Path(args.run).resolve()), photo_l=decision)
            return
        analyze(args.run, args.media, [(Path(p).stem, p) for p in args.photos], args.rings_mm,
                burner=args.burner, burn_path=args.burn_path, burn_mode=args.burn_mode,
                disc_id=getattr(args, "disc_id", None), **options)
    except Exception as exc:
        ui.event("error", message=str(exc))
        raise


def _list_burns(run, burn_log):
    from datetime import datetime, timezone
    listing = photo_burns.listing(Path.cwd(), run, burn_log=burn_log)
    for record in listing["burns"]:
        stamp = datetime.fromtimestamp(record["time"], timezone.utc).isoformat(timespec="seconds")
        number = record["disc_id"] or i18n.tr("disc number not recorded")
        log(f"{record['id']}  {stamp}  {record['burner']}  {record['path']}  {record['mode']}  {number}")
    if listing["burns"]:
        log(i18n.tr("Next: match the disc in your hand, then run photo with --photos and --burn-record ID."))
    if "legacy_burn" in listing["unavailable"]:
        log(i18n.tr(photo_burns.LEGACY_BURN))
    if "unknown_burn" in listing["unavailable"]:
        log(i18n.tr(photo_burns.UNKNOWN_BURN))
    if not listing["burns"] and not listing["unavailable"]:
        log(i18n.tr(photo_burns.NO_BURNS))


def lan_ips():
    """Discover a private interface without sending packets or contacting an Internet service."""
    def _is_private_lan(addr):
        return (addr.is_private and not (addr.is_loopback or addr.is_link_local
                                          or addr.is_unspecified or addr.is_reserved or addr.is_multicast))

    try:
        candidates = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM)
    except OSError:
        return []
    addresses = set()
    for item in candidates:
        try:
            address = ipaddress.IPv4Address(item[4][0])
        except ValueError:
            continue
        if _is_private_lan(address):
            addresses.add(address)
    # A virtual switch (Hyper-V / WSL, often 172.x) sorts before the Wi-Fi address and phones can't reach it.
    # Put first the address the default route leaves from: a UDP connect picks the route and sends nothing.
    first = None
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))           # TEST-NET-1, never contacted
            candidate = ipaddress.IPv4Address(probe.getsockname()[0])
            if _is_private_lan(candidate):
                first = candidate
                if not addresses:
                    addresses.add(candidate)
    except (OSError, ValueError):
        pass
    return [str(address) for address in sorted(addresses, key=lambda a: (a != first, a))]


def lan_ip():
    return next(iter(lan_ips()), None)


UPLOAD_KEYS = 4096


class PhotoRemoved(ValueError):
    """The upload's photo was removed from the page before the upload arrived; nothing is stored."""


def upload_key(key):
    if not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{32}", key):
        raise ValueError("invalid upload key")
    return key


class PhotoStore:
    """One server lifetime, one unguessable capability per existing calibration run.

    Capabilities expire on close, deletion/replacement of the run, or a changed geo summary.
    They grant only this run's photo page and photo endpoints, never the main LAN session.
    """
    def __init__(self, results):
        self.results = Path(results).resolve()
        self.tokens = {}
        self.devices = {}
        self.lock = threading.RLock()
        self._alignment_cache = None
        # The computer's page names each upload with a key of its own before it has an id: a photo removed while
        # it is still uploading is removed by that key. Finished uploads by key, and keys removed before their
        # upload arrived; both only for this server's lifetime, the last UPLOAD_KEYS of each.
        self.uploaded = collections.OrderedDict()
        self.cancelled = collections.OrderedDict()

    def manual_alignment(self, args):
        if not isinstance(args, dict):
            raise ValueError("invalid manual alignment arguments")
        action = args.get("action")
        base = {"action", "run", "photo"}
        adjust = {"token", "L_mm", "c_deg"}
        # the hand-guided reading (pcal_assist): registration from clicks, candidates, a seeded read, its save
        guided = {"lines": {"token"}, "reset": {"token"}, "register": {"token", "clicks", "hub"},
                  "candidates": {"token"}, "read": {"token", "index"}, "save_read": {"token"}}
        if action in guided:
            if set(args) != base | guided[action]:
                raise ValueError("invalid manual alignment arguments")
        elif action not in ("prepare", "score", "save") or set(args) != (base if action == "prepare" else base | adjust):
            raise ValueError("invalid manual alignment arguments")
        folder = self.run_dir(args["run"])
        path, _, _ = self.get(args["run"], args["photo"])
        with self.lock:
            if self._alignment_cache is None:
                from .pcal_manual import AlignmentCache
                self._alignment_cache = AlignmentCache()
        alignment = self._alignment_cache.get(folder, path, args["photo"])
        with self.lock:
            op_lock = getattr(alignment, "_op_lock", None)
            if op_lock is None:
                op_lock = threading.Lock()
                alignment._op_lock = op_lock
        with op_lock:
            if action == "prepare":
                return alignment.overlay()
            if action in guided:
                if args["token"] != alignment.token:
                    raise ValueError("the registration changed; reopen manual alignment")
                return self._guided(folder, alignment, action, args)
            offset, angle = args["L_mm"], args["c_deg"]
            if args["token"] != alignment.token:
                raise ValueError("the registration changed; reopen manual alignment")
            if not _finite(offset) or not _finite(angle) or not 0 <= angle <= 360 or abs(offset) > alignment.limit_mm + 1e-9:
                raise ValueError("manual sliders outside the permitted range")
            score = alignment.score(offset, angle)
            if action == "score":
                return score
            shot, record = alignment.shot, alignment.record
            evidence = dict(photo_id=shot["id"], input_sha256=shot["input_sha256"], c_deg=angle % 360,
                            reader_sha256=record.get("reader_sha256"), ring_locked=bool(shot.get("ring_locked")),
                            score=score)
            return save_manual_l(folder, record["media"], offset, evidence=evidence,
                                 expected_geo=record["source_geo"]["sha256"])

    def _guided(self, folder, alignment, action, args):
        def point(value):
            if not (isinstance(value, (list, tuple)) and len(value) == 2 and all(_finite(v) for v in value)):
                raise ValueError("invalid click")
            x, y = float(value[0]), float(value[1])
            if not (0 <= x <= alignment.width and 0 <= y <= alignment.height):
                raise ValueError("click outside the photo")
            return x, y
        if action == "lines":
            return alignment.lines()
        if action == "reset":
            return alignment.reset()
        if action == "register":
            clicks = args["clicks"]
            if not isinstance(clicks, list) or not 5 <= len(clicks) <= 64:
                raise ValueError("click the outermost ring at least five times")
            return alignment.register([point(c) for c in clicks], point(args["hub"]))
        if action == "candidates":
            return dict(candidates=alignment.candidates())
        if action == "read":
            index = args["index"]
            if not isinstance(index, int) or isinstance(index, bool):
                raise ValueError("invalid candidate")
            return alignment.read(index)
        # save_read: only a reading the reader itself would count (see pcal_manual.Alignment.read)
        last = alignment.last
        if not last or not last.get("trusted"):
            raise ValueError("this reading cannot be used: read a candidate that comes out 'ok' with the rings locked")
        from . import pcal
        shot, record = alignment.shot, alignment.record
        reader_version = pcal.reader_version()
        evidence = dict(photo_id=shot["id"], input_sha256=shot["input_sha256"], method="guided",
                        registration=alignment.source, ring_locked=bool(alignment.ring["ring_locked"]),
                        ring_rms_mm=alignment.ring["ring_rms_mm"], c_deg=last.get("c_deg"), status=last["status"],
                        n_votes=last.get("n_votes"), peak_z=last.get("peak_z"), candidate=last["index"],
                        reader_sha256=READER_SHA256_BY_VERSION[reader_version.removesuffix("-candidate")])
        if reader_version != "v1":
            evidence["reader_version"] = reader_version
        return save_manual_l(folder, record["media"], last["L_mm"], evidence=evidence,
                             expected_geo=record["source_geo"]["sha256"])

    def run_dir(self, run_id):
        if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}", run_id):
            raise ValueError("invalid run id")
        folder = (self.results / run_id).resolve()
        if folder.parent != self.results or not folder.is_dir():
            raise ValueError("run not found")
        return folder

    def _stamp(self, run_id):
        folder = self.run_dir(run_id)
        stat = folder.stat()
        from .starter import run_file
        summary = run_file(folder)
        # Hashing also invalidates links when a run is remeasured in place.
        digest = hashlib.sha256(summary.read_bytes()).hexdigest() if summary.is_file() else None
        return (stat.st_dev, stat.st_ino, getattr(stat, "st_birthtime", None), digest)

    def token(self, run_id, burn_record=None):
        with self.lock:
            stamp = self._stamp(run_id)
            binding = (run_id, stamp, burn_record)
            for token, stored in self.tokens.items():
                if stored == binding:
                    return token
            token = secrets.token_urlsafe(32)
            self.tokens[token] = binding
            return token

    def token_run(self, token):
        with self.lock:
            item = self.tokens.get(token) if isinstance(token, str) else None
            if item:
                try:
                    if self._stamp(item[0]) == item[1]:
                        return item[0]
                except (OSError, ValueError):
                    pass
                self.tokens.pop(token, None)
        raise ValueError("invalid or expired photo token")

    def use(self, token, agent, device_id=None):
        """A random browser cookie distinguishes devices; user-agent is only a display summary."""
        with self.lock:
            run = self.token_run(token)
            row = self.devices.get(device_id)
            if not row or row['token'] != token:
                device_id = secrets.token_hex(16)
                platform = next((p for p in ('iPhone', 'iPad', 'Android', 'Windows', 'Macintosh', 'Linux') if p in agent), None)
                browser = next((name for marker, name in (('Edg/', 'Edge'), ('Firefox/', 'Firefox'),
                    ('Chrome/', 'Chrome'), ('Safari/', 'Safari')) if marker in agent), None)
                summary = ' · '.join(filter(None, (platform, browser))) or '未知设备 / Unknown device'
                row = dict(id=device_id, run=run, token=token, name=summary, kind='phone',
                           first_seen=time.time() * 1000, photos_sent=0)
                self.devices[device_id] = row
            row['last_seen'] = time.time() * 1000
            return device_id

    def token_burn(self, token):
        with self.lock:
            self.token_run(token)
            return self.tokens[token][2]

    def connected(self, run_id, burn_record=None):
        with self.lock:
            self.run_dir(run_id)
            rows = []
            for row in self.devices.values():
                if row['run'] != run_id:
                    continue
                try:
                    if self.token_burn(row['token']) != burn_record:
                        continue
                except ValueError:
                    continue
                rows.append({k: row[k] for k in ('id', 'name', 'kind', 'first_seen', 'last_seen', 'photos_sent')})
            return dict(devices=sorted(rows, key=lambda r: (r['first_seen'], r['id'])))

    def disconnect(self, device_id):
        with self.lock:
            row = self.devices.get(device_id)
            if not row:
                raise ValueError('device not found')
            run = self.token_run(row['token'])
            # The capability is shared by this run: rotate it, revoking every old link.
            self.tokens = {t: item for t, item in self.tokens.items() if item[0] != run}
            self.devices = {i: r for i, r in self.devices.items() if r['run'] != run}
            self.token(run)
            return dict(disconnected=True, run=run)

    def _folder(self, run_id):
        run = self.run_dir(run_id)
        folder = (run / "photos").resolve()
        if folder.parent != run:
            raise ValueError("photo directory must stay inside the run")
        return folder

    def get(self, run_id, ident):
        if not isinstance(ident, str) or not re.fullmatch(r"[0-9a-f]{32}", ident):
            raise ValueError("invalid photo id")
        folder = self._folder(run_id)
        meta = folder / (ident + ".json")
        if meta.is_symlink() or not meta.is_file():
            raise ValueError("photo not found")
        row = json.loads(meta.read_text(encoding="utf-8"))
        kind = row.get("content_type")
        if kind not in PHOTO_TYPES:
            raise ValueError("invalid photo metadata")
        path = folder / (ident + "." + PHOTO_TYPES[kind])
        if path.is_symlink() or not path.is_file():
            raise ValueError("photo not found")
        public = {k: row[k] for k in ("id", "name", "url", "time")}
        if "burn_record" in row:
            public["burn_record"] = row["burn_record"]
        return path, kind, public

    def listing(self, run_id, burn_record=None):
        with self.lock:
            folder = self._folder(run_id)
            rows = [self.get(run_id, p.stem)[2] for p in folder.glob("*.json")]
            rows = [row for row in rows if row.get("burn_record") == burn_record]
            try:
                record = json.loads((folder.parent / "photo.json").read_text(encoding="utf-8"))
                if burn_record is not None and (record.get("burn_record") or {}).get("id") != burn_record:
                    record = {}
                readings = {p["id"]: p for p in record.get("per_photo", [])}
                curves = {p["id"]: p["phi"] for p in record.get("photos", [])
                          if isinstance(p, dict) and isinstance(p.get("phi"), dict)}
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                record, readings, curves = {}, {}, {}
            for row in rows:
                reading = readings.get(row["id"], {})
                row.update({key: reading.get(key) for key in ("verdict", "status", "reason")})
                row.update({key: reading[key] for key in ("geometry_locked", "reject_stage", "completion_blocks", "reason_zh") if key in reading})
                if row["id"] in curves:
                    row["phi"] = {k: curves[row["id"]].get(k) for k in ("status", "bend_rms_deg", "bend_max_deg")}
            result = dict(photos=sorted(rows, key=lambda p: (p["time"], p["id"])))
            if record.get("verdict"):
                result["verdict"] = record["verdict"]
            if isinstance(record.get("phi"), dict):
                result["phi"] = phi_summary(record["phi"])
            result["outliers"] = record.get("outliers", [])
            return result

    def delete(self, run_id, ids, uploads=()):
        """Remove these photos of the run (image and its metadata) and the readings saved for them, and the
        photos still uploading under these upload keys: one that has arrived is removed like the others, one
        that has not is refused when it arrives.

        Every id is checked before anything is removed. A photo already removed (from another tab, say) is
        not an error: removing is done when it is gone. Returns the removed ids, the ids that were already
        gone, and the upload keys whose upload will be refused."""
        if not isinstance(ids, list) or not isinstance(uploads, (list, tuple)) or not 1 <= len(ids) + len(uploads) \
                or len(ids) > 1000 or len(uploads) > 1000 or any(not isinstance(i, str) for i in ids):
            raise ValueError("photos must be a nonempty list of photo ids")
        for key in uploads:
            upload_key(key)
        for ident in ids:
            if not re.fullmatch(r"[0-9a-f]{32}", ident):
                raise ValueError("invalid photo id")
        with self.lock:
            folder = self._folder(run_id)
            run = folder.parent.name
            pending = []
            for key in dict.fromkeys(uploads):
                if (run, key) in self.uploaded:
                    ids = [*ids, self.uploaded[(run, key)]]
                else:
                    pending.append(key)
            found, already = [], []
            for ident in dict.fromkeys(ids):
                if (folder / (ident + ".json")).is_symlink() or (folder / (ident + ".json")).exists():
                    found.append(self.get(run_id, ident))
                else:
                    already.append(ident)
            gone = set()
            for path, _, row in found:
                gone.add(hashlib.sha256(path.read_bytes()).hexdigest())
                # The metadata first: a photo without it is no longer listed, even if its image stays behind.
                (folder / (row["id"] + ".json")).unlink()
                path.unlink(missing_ok=True)
            kept = set()
            for meta in folder.glob("*.json"):
                try:
                    kept.add(hashlib.sha256(self.get(run_id, meta.stem)[0].read_bytes()).hexdigest())
                except (OSError, ValueError):
                    continue
            forget_readings(folder.parent, gone - kept)
            for key in pending:
                self.cancelled[(run, key)] = True
                self.cancelled.move_to_end((run, key))
                while len(self.cancelled) > UPLOAD_KEYS:
                    self.cancelled.popitem(last=False)
            return dict(removed=[row["id"] for _, _, row in found], already_gone=already, cancelled=pending)

    def upload(self, run_id, data, kind, name, *, token=None, device_id=None, burn_record=None, key=None):
        if kind not in PHOTO_TYPES:
            raise ValueError("JPEG, PNG, HEIC or WebP required")
        if key is not None:
            upload_key(key)
        with self.lock:
            if token is not None and self.token_run(token) != run_id:
                raise ValueError('photo token belongs to another run')
            if token is not None:
                burn_record = self.token_burn(token)
            folder = self._folder(run_id)
            if key is not None and (folder.parent.name, key) in self.cancelled:
                raise PhotoRemoved("this photo was removed before it finished uploading")
            folder.mkdir(exist_ok=True)
            ident = secrets.token_hex(16)
            name = unquote(name or "photo").replace("\\", "/").rsplit("/", 1)[-1]
            name = "".join(c for c in name if c.isprintable())[:200] or "photo"
            row = dict(id=ident, name=name, url=f"/api/photos/{run_id}/{ident}", time=time.time(), content_type=kind)
            if burn_record is not None:
                row["burn_record"] = burn_record
            image = folder / (ident + "." + PHOTO_TYPES[kind])
            image.write_bytes(data)
            try:
                (folder / (ident + ".json")).write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
            except Exception:
                image.unlink(missing_ok=True)
                raise
            if key is not None:
                self.uploaded[(folder.parent.name, key)] = ident
                while len(self.uploaded) > UPLOAD_KEYS:
                    self.uploaded.popitem(last=False)
            device = self.devices.get(device_id)
            if device and device['token'] == token:
                device['photos_sent'] += 1
                device['last_seen'] = time.time() * 1000
            return {k: row[k] for k in ("id", "name", "url", "time")}

    def argv(self, args):
        if not isinstance(args, dict) or set(args) - {"run", "media", "photos", "rings_mm", "burner", "burn_path", "burn_mode", "disc_id", "burn_record", "stop_after"}:
            raise ValueError("invalid photo arguments")
        stop_after = args.get("stop_after", 0)
        if type(stop_after) is not int or not 0 <= stop_after <= 100:
            message = "stop_after must be a whole number from 0 to 100"
            from .zh import TEXT
            raise ValueError(f"{TEXT[message]} / {message}")
        folder = self.run_dir(args.get("run"))
        if args.get("media") not in ("cd", "dvd"):
            raise ValueError("photo requires cd or dvd media")
        ids = args.get("photos")
        if not isinstance(ids, list) or not 1 <= len(ids) <= 100 or any(not isinstance(p, str) for p in ids):
            raise ValueError("photos must be a nonempty list of photo ids")
        if len(set(ids)) != len(ids):
            raise ValueError("choose each photo only once")
        photos = [self.get(args["run"], ident) for ident in ids]
        selected = args.get("burn_record")
        if selected is not None and (args["media"] != "dvd" or not photo_burns.valid_record_id(selected)
                or any(args.get(key) is not None for key in ("burner", "burn_path", "burn_mode"))):
            raise ValueError("invalid saved burn selection")
        if any(p[2].get("burn_record") not in (None, selected) for p in photos):
            raise ValueError("a photo belongs to another burn")
        paths = [str(p[0]) for p in photos]
        rings = rings_arg(args.get("rings_mm"))
        argv = ["--run", str(folder), "--media", args["media"], "--photos", *paths]
        if stop_after:
            argv += ["--stop-after", str(stop_after)]
        if rings is not None:
            argv += ["--rings-mm", *map(str, rings)]
        if selected is not None:
            argv += ["--burn-record", selected]
        from . import starter
        if starter.run_file(folder).name != starter.FILE:
            # phi(r) band by band too: a target bent like < or > is then named, not sent back for retakes
            argv += ["--phi-correction", str(folder / PHI_FILE)]
        for key in ("burner", "burn_path", "burn_mode", "disc_id"):
            value = args.get(key)
            if value is not None:
                if (not isinstance(value, str) or not 1 <= len(value) <= 500
                        or any(ord(c) < 32 for c in value)):
                    raise ValueError("invalid " + key)
                argv.append(f"--{key.replace('_', '-')}={value}")
        return argv
