"""Keep the inputs and verification of images produced by completed web jobs."""
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import time

from . import image_output
from .drive_lock import FileLocked, file_lock
from .version import __version__

ENV = "DISCPROBE_ISO_RECIPE"
GENERATORS = {"image", "checkdisc", "random", "gratingcard", "holo-text-export"}
DRAFT = "iso-recipe.pending.json"
RECIPE = "iso-recipe.json"
PIXELS = "iso-design.npz"
DICTIONARY = "iso-dictionary.npz"
JOB_DIR = "j-[0-9a-f]*-*"
KINDS = {"picture", "random", "synth"}
SPEC_FIELDS = ("media", "u", "v", "bit_nm", "total_sectors", "textures", "dark", "light", "first_lba",
               "lead_lba", "user_offset", "bd_start_psn", "geometry_from", "correction", "photo_l",
               "target_path", "dictionary_path", "radius_mm", "data_side_angle_deg", "dsv_safe")
HASH = re.compile(r"[0-9a-f]{64}")
MISSING = "A saved image recipe or one of its files is missing or has changed."
MISSING_BODY = "The ISO file is missing. Rebuild it before reading the disc again."
CLEANED = "The ISO was cleared. Rebuild it to use it again."
UNSAFE = "Choose an image path inside the workspace ISO folder."
OCCUPIED = "An image already exists at that path."
INVALID = "Choose a saved image record."
LOCAL = "Rebuild saved images on the computer running disc-probe."
GENERIC_READ, FILE_READ_ATTRIBUTES, DELETE = 0x80000000, 0x80, 0x10000
FILE_SHARE_READ, FILE_SHARE_WRITE = 1, 2


def _read(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(INVALID)
    return data


def _write(path, value):
    from .works import atomic, encoded
    atomic(path, encoded(value))


def _plain(path, *, missing=False):
    from .works import redirected
    if ".." in path.parts or any(redirected(part) for part in (*reversed(path.parents), path)):
        raise ValueError(UNSAFE)
    if not missing and not path.is_file():
        raise FileNotFoundError(path)
    return path


def iso_path(root, value, *, missing=False):
    if not isinstance(value, (str, Path)) or not value or "\x00" in os.fspath(value):
        raise ValueError(UNSAFE)
    path = root / value
    if (not path.is_relative_to(root / "iso") or path.suffix.lower() != ".iso"
            or any(":" in part for part in path.relative_to(root).parts)):
        raise ValueError(UNSAFE)
    _plain(path, missing=missing)
    if path.resolve() != path:
        raise ValueError(UNSAFE)
    return path


def _stamp(info):
    return [info.st_size, info.st_mtime_ns, info.st_dev, info.st_ino]


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _fingerprint(path):
    path = _plain(Path(os.path.abspath(path)))
    before = _stamp(path.stat())
    digest = _digest(path)
    if _stamp(path.stat()) != before:
        raise ValueError(MISSING)
    return dict(path=str(path), stamp=before, sha256=digest)


def _verify_path(image):
    return image.with_name(image.name + ".verification.json")


def _checked(image, *, writing=False):
    info = image.stat() if writing else image_output.finished_stat(image)
    doc = _read(_plain(_verify_path(image)))
    if ((doc.get("status"), doc.get("size"), doc.get("mtime_ns")) != ("passed", info.st_size, info.st_mtime_ns)
            or not HASH.fullmatch(doc.get("sha256") or "") or not info.st_ino or info.st_nlink != 1):
        raise ValueError(MISSING)
    return info, doc["sha256"]


def _correction(correction):
    from .imagedisc import Correction, SplineCorrection
    if correction is None:
        return None
    data = dict(radius_valid_mm=[correction.lo, correction.hi])
    if isinstance(correction, Correction):
        data["poly_in_x"] = correction.coef.tolist()
    elif isinstance(correction, SplineCorrection):
        spline = correction.spline
        data["spline"] = dict(t=spline.t.tolist(), c=spline.c.tolist(), k=spline.k)
    else:
        raise ValueError(MISSING)
    return data


def capture_picture(path, spec, design, correction, *, sources=()):
    if not os.environ.get(ENV):
        return
    capture(path, "picture", spec=spec, design=design, correction=correction, sources=sources)


def save_dictionary(source):
    if not (folder := os.environ.get(ENV)):
        return None
    snapshot = Path(folder) / DICTIONARY
    try:
        shutil.copyfile(source, snapshot)
    except OSError:
        return None
    return snapshot


def capture(path, kind, *, spec=None, design=None, correction=None, sources=(), params=None, dictionary=None):
    """Run inside the writer's image lock. A receipt becomes eligible only after child exit."""
    if not (folder := os.environ.get(ENV)):
        return
    folder = Path(folder)
    root = folder.parent.parent
    try:
        image = iso_path(root, os.path.abspath(path))
        info, sha = _checked(image, writing=True)
        spec = _read(Path(spec)) if isinstance(spec, (str, Path)) else spec or {}
        flags = {key: True for key in ("disc_files", "disc_identity_layout") if key in spec}
        recipe = dict(version=1, core_version=__version__, job=os.environ["DISCPROBE_JOB"],
                      path=image.relative_to(root).as_posix(), sha256=sha, stamp=_stamp(info),
                      finished_ns=time.time_ns(), kind=None,
                      spec={**flags, **{key: spec[key] for key in SPEC_FIELDS if key in spec}})
        if kind in KINDS and not (flags or spec.get("first_lba")):
            try:
                with image.open("rb") as stream:
                    stream.seek(16 * 2048 + 813)
                    when = datetime.strptime(stream.read(14).decode("ascii"), "%Y%m%d%H%M%S")
                provenance = (spec.get("photo_l") or {}).get("provenance") or {}
                required = [spec.get("geometry_from"), spec.get("correction"), provenance.get("photo_json"),
                            *sources]
                if spec:
                    required.append(image.with_suffix(".image.json"))
                if (spec.get("photo_l") or {}).get("origin") in ("manual-slider", "manual-cli"):
                    from .photo import MANUAL_L_FILE
                    required.append(Path(spec["geometry_from"]).with_name(MANUAL_L_FILE))
                if kind == "picture":
                    import numpy as np
                    np.savez_compressed(folder / PIXELS, design=design)
                    required.append(folder / PIXELS)
                if kind == "synth":
                    if dictionary is None:
                        raise ValueError(MISSING)
                    required.append(dictionary)
                dependencies = [_fingerprint(p) for p in dict.fromkeys(p for p in required if p)]
                recipe.update(kind=kind, iso_time=when.isoformat(), params=params,
                              correction=_correction(correction), dependencies=dependencies)
            except (OSError, ValueError, TypeError, KeyError, AttributeError, MemoryError):
                # A verified output is still usable when saving its recipe fails.
                pass
        _write(folder / DRAFT, recipe)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass


def publish(root, job):
    draft = job.folder / DRAFT
    recipe = _read(_plain(draft))
    image = iso_path(root, recipe["path"])
    if recipe["job"] != job.id or (job.args.get("output") and iso_path(root, job.args["output"]) != image):
        raise ValueError(UNSAFE)
    recipe.update(action=job.action, work=job.work)
    # Match the linked record to the bytes the writer checked, even if another
    # job or a command-line writer reused the same filename before this job exited.
    with image_output.exclusive(image):
        if not _matches(image, recipe):
            raise ValueError(MISSING)
        _write(job.folder / RECIPE, recipe)
        draft.unlink(missing_ok=True)
    return recipe


def _matches(image, recipe):
    info, digest = _checked(image)
    return (_stamp(info) == recipe.get("restored_stamp", recipe["stamp"]) and digest == recipe["sha256"])


def _recipes(root):
    jobs = root / ".webui-jobs"
    try:
        _plain(jobs, missing=True)
    except (OSError, ValueError):
        return
    for folder in jobs.glob(JOB_DIR):
        try:
            path = folder / RECIPE
            data = _read(_plain(path))
            if (data.get("version") == 1 and data.get("action") in GENERATORS
                    and path.parent.name.startswith(data["job"] + "-")
                    and HASH.fullmatch(data.get("sha256", ""))):
                yield path, data
        except (OSError, ValueError, KeyError, TypeError):
            continue


def _dependencies(root, entry, recipe, *, replay=False):
    kind, spec = recipe["kind"], recipe["spec"]
    if kind not in KINDS or spec.get("disc_files") or spec.get("disc_identity_layout") or spec.get("first_lba"):
        raise ValueError(MISSING)
    datetime.fromisoformat(recipe["iso_time"])
    if not recipe["core_version"]:
        raise ValueError(MISSING)
    saved = {Path(item["path"]): item for item in recipe["dependencies"]}
    required = set()
    if kind == "random":
        params = recipe["params"]
        if (params["media"] not in ("cd", "dvd", "bd") or type(params["seed"]) is not int
                or type(params["sectors"]) is not int or params["sectors"] * 2048 != recipe["stamp"][0]):
            raise ValueError(MISSING)
    else:
        if (spec["media"] not in ("cd", "dvd", "bd") or not spec["textures"]
                or spec["total_sectors"] * 2048 != recipe["stamp"][0]
                or not all(math.isfinite(spec[key]) and spec[key] > 0 for key in ("u", "v", "bit_nm"))):
            raise ValueError(MISSING)
        required.add((root / recipe["path"]).with_suffix(".image.json"))
        if kind == "picture":
            required.add(entry.parent / PIXELS)
            if recipe["correction"] is None and spec.get("correction"):
                raise ValueError(MISSING)
        else:
            required.update((entry.parent / DICTIONARY, Path(spec["target_path"])))
        originals = {Path(spec["geometry_from"])}
        if spec.get("correction"):
            originals.add(Path(spec["correction"]))
        if not (required | originals) <= saved.keys():
            raise ValueError(MISSING)
    for item in (saved[path] for path in (required if replay else saved)):
        path = _plain(Path(item["path"]))
        if (_digest(path) != item["sha256"] if replay else _stamp(path.stat()) != item["stamp"]):
            raise ValueError(MISSING)
        yield path


@contextmanager
def _windows_handle(path, access, share, *, directory=False):
    """Open the named entry without following its final reparse point."""
    import ctypes as C
    from ctypes import wintypes as W
    kernel = C.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, W.LPVOID, W.DWORD, W.DWORD, W.HANDLE]
    create.restype = W.HANDLE
    flags = 0x00200000 | (0x02000000 if directory else 0)  # OPEN_REPARSE_POINT, BACKUP_SEMANTICS
    name = str(path)
    if not name.startswith("\\\\"):
        name = "\\\\?\\" + name
    handle = create(name, access, share, None, 3, flags, None)
    if handle == W.HANDLE(-1).value:
        raise C.WinError(C.get_last_error())
    close = kernel.CloseHandle
    close.argtypes = [W.HANDLE]
    try:
        # FileAttributeTagInfo is two DWORDs, including on 64-bit Windows.
        info = (W.DWORD * 2)()
        get = kernel.GetFileInformationByHandleEx
        get.argtypes = [W.HANDLE, C.c_int, W.LPVOID, W.DWORD]
        if not get(handle, 9, C.byref(info), C.sizeof(info)):
            raise C.WinError(C.get_last_error())
        if info[0] & 0x400 or bool(info[0] & 0x10) != directory:
            raise ValueError(UNSAFE)
        yield handle
    finally:
        close(handle)


@contextmanager
def _pinned_parents(image):
    with ExitStack() as stack:
        for parent in reversed(image.parents):
            stack.enter_context(_windows_handle(parent, FILE_READ_ATTRIBUTES, FILE_SHARE_READ, directory=True))
        yield


@contextmanager
def _deletion(image):
    """Obtain delete access with no sharing before the final check."""
    import ctypes as C
    from ctypes import wintypes as W
    with _windows_handle(image, DELETE | FILE_READ_ATTRIBUTES, 0) as handle:
        def delete():
            set_info = C.WinDLL("kernel32", use_last_error=True).SetFileInformationByHandle
            set_info.argtypes = [W.HANDLE, C.c_int, W.LPVOID, W.DWORD]
            remove = C.c_ubyte(1)  # FILE_DISPOSITION_INFO.DeleteFile is a BOOLEAN.
            if not set_info(handle, 4, C.byref(remove), C.sizeof(remove)):
                raise C.WinError(C.get_last_error())

        yield delete


def cleanup(root, newest, protected, *, check_work=None):
    # POSIX unlink cannot enforce Windows-style exclusion of unrelated open readers.
    # A Disc Lab recording uses the ISO itself as the backing data of the virtual disc.
    if os.environ.get("DISCPROBE_KEEP_ISOS") == "1" or os.environ.get("DISCPROBE_DISCLAB") or os.name != "nt":
        return dict(count=0, bytes=0)
    image = iso_path(root, newest["path"])
    count = freed = 0
    with _pinned_parents(image), _windows_handle(image, GENERIC_READ, FILE_SHARE_READ):
        if _matches(image, newest):
            count, freed = _cleanup_older(root, newest, protected, check_work)
    return dict(count=count, bytes=freed)


def _cleanup_older(root, newest, protected, check_work):
    count = freed = 0
    for entry, recipe in _recipes(root):
        try:
            if (recipe["kind"] not in KINDS or recipe["finished_ns"] >= newest["finished_ns"]
                    or recipe["path"] == newest["path"]):
                continue
            image = iso_path(root, recipe["path"])
            if image in protected or (recipe.get("work") and (not check_work or not check_work(recipe))):
                continue
            lock = Path(str(image) + ".lock")
            with _pinned_parents(image), _pinned_parents(entry), ExitStack() as stack:
                stack.enter_context(_windows_handle(lock, FILE_READ_ATTRIBUTES, FILE_SHARE_READ | FILE_SHARE_WRITE))
                if not stat.S_ISREG(_plain(lock).lstat().st_mode) or lock.stat().st_nlink != 1:
                    continue
                stack.enter_context(file_lock(lock, create=False))
                for dependency in _dependencies(root, entry, recipe):
                    stack.enter_context(_windows_handle(dependency, GENERIC_READ, FILE_SHARE_READ))
                list(_dependencies(root, entry, recipe))
                delete = stack.enter_context(_deletion(image))
                if not _matches(image, recipe):
                    continue
                # Record the original attributes before deletion. A journal for a
                # failed deletion is ignored while the image still exists.
                recipe["removed"] = dict(bytes=recipe["stamp"][0], sha256=recipe["sha256"],
                                         time=datetime.now(timezone.utc).isoformat())
                _write(entry, recipe)
                delete()
            freed += recipe["stamp"][0]
            count += 1
        except (OSError, ValueError, TypeError, KeyError, AttributeError, FileLocked):
            continue
    return count, freed


def find(root, *, image=None, sha=None, job=None):
    candidates = ((entry, record) for entry, record in _recipes(root)
                  if (image is None or record["path"] == image)
                  and (sha is None or record["sha256"] == sha)
                  and (job is None or record["job"] == job))
    return max(candidates, key=lambda pair: pair[1]["finished_ns"], default=(None, None))


def removed(root, image, *, sha=None):
    try:
        image = iso_path(root, image, missing=True)
        if image.exists():
            return None
        _, recipe = find(root, image=image.relative_to(root).as_posix(), sha=sha)
        if recipe and recipe.get("removed"):
            return dict(recipe["removed"], job=recipe["job"], path=recipe["path"])
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None


def _render(staged, recipe, entry):
    when = datetime.fromisoformat(recipe["iso_time"])
    if recipe["kind"] == "random":
        from .randomdisc import write_iso
        write_iso(str(staged), **recipe["params"], iso_time=when, log=lambda _: None)
        return
    spec = recipe["spec"]
    if recipe["kind"] == "synth":
        from .synth.layout import write_iso
        geometry = {k: spec[k] for k in ("geometry_from", "correction", "photo_l", "u", "v", "bit_nm",
                                         "radius_mm", "data_side_angle_deg")}
        write_iso(staged, spec["target_path"], spec["dictionary_path"], spec["geometry_from"],
                  spec["correction"], iso_time=when, geometry_snapshot=geometry,
                  dictionary_snapshot=entry.parent / DICTIONARY)
        return
    import numpy as np
    from . import cd, cdimage, imagedisc, starter
    media = spec["media"]
    writer = cdimage if media == "cd" else imagedisc
    if media == "cd":
        cd.set_sector_layout({16: "mode1", 24: "mode2form1"}[spec["user_offset"]])
    options = {} if media == "cd" else {key: spec[key] for key in ("media", "lead_lba", "first_lba")}
    options.update({key: spec[key] for key in ("dark", "light") if key in spec})
    if media == "bd":
        options["start_psn"] = int(spec["bd_start_psn"], 16)
    if spec.get("dsv_safe"):
        options["dsv_safe"] = True
    with np.load(entry.parent / PIXELS, allow_pickle=False) as archive:
        writer.write_iso(str(staged), archive["design"], spec["u"], spec["v"], spec["bit_nm"],
                         spec["total_sectors"], textures=spec["textures"], iso_time=when,
                         correction=starter.correction(recipe), log=lambda _: None, **options)


def regenerate(root, store, selection):
    if not isinstance(selection, dict):
        raise ValueError(INVALID)
    if set(selection) == {"work", "record"} and type(selection["record"]) is int:
        rows = store.show(selection["work"])["discs"]
        index = selection["record"]
        if not 0 <= index < len(rows) or not HASH.fullmatch(rows[index].get("iso_sha256") or ""):
            raise ValueError(INVALID)
        path = iso_path(root, rows[index]["iso_path"], missing=True)
        entry, recipe = find(root, image=path.relative_to(root).as_posix(), sha=rows[index]["iso_sha256"])
    elif set(selection) == {"job"} and isinstance(selection["job"], str):
        entry, recipe = find(root, job=selection["job"])
    else:
        raise ValueError(INVALID)
    if recipe is None or recipe["kind"] not in KINDS:
        raise ValueError(MISSING)
    image = iso_path(root, recipe["path"], missing=True)
    with ExitStack() as stack:
        if os.name == "nt":
            stack.enter_context(_pinned_parents(image))
        stack.enter_context(image_output.exclusive(image))
        # Reload after the lock. Cleanup or another replay may have updated it.
        recipe = _read(entry)
        if image.exists() and not _matches(image, recipe):
            raise ValueError(OCCUPIED)
        try:
            list(_dependencies(root, entry, recipe, replay=True))
            check = _read(_plain(_verify_path(image)))
            if (check.get("status"), check.get("size"), check.get("mtime_ns"), check.get("sha256")) != (
                    "passed", *recipe["stamp"][:2], recipe["sha256"]):
                raise ValueError(MISSING)
        except (OSError, ValueError):
            raise ValueError(MISSING) from None
        from . import job_io
        job_io.check_space(image, recipe["stamp"][0])
        with tempfile.TemporaryDirectory(prefix=".iso-replay-", dir=image.parent) as folder:
            staged = Path(folder) / image.name
            _render(staged, recipe, entry)
            actual = _digest(staged)
            result = dict(status="match" if actual == recipe["sha256"] else "mismatch",
                          sha256=actual, expected_sha256=recipe["sha256"], path=recipe["path"],
                          original_core_version=recipe["core_version"], core_version=__version__)
            if result["status"] == "match" and not image.exists():
                os.utime(staged, ns=(recipe["stamp"][1], recipe["stamp"][1]))
                if _stamp(staged.stat())[:2] != recipe["stamp"][:2]:
                    raise ValueError(MISSING)
                recipe["restored_stamp"] = _stamp(staged.stat())
                _write(entry, recipe)
                # Neither operation replaces an existing destination on the selected platform.
                if os.name == "nt":
                    os.rename(staged, image)
                else:
                    os.link(staged, image)
            return result


def replay_args(selection):
    from .works import valid_id
    if set(selection) == {"job"} and isinstance(selection["job"], str) and re.fullmatch(r"j-[a-f0-9]{16}", selection["job"]):
        return ["--job", selection["job"], "--json"]
    if (set(selection) == {"work", "record"} and type(selection["record"]) is int
            and 0 <= selection["record"] <= 1_000_000):
        return ["--work", valid_id(selection["work"]), "--record", str(selection["record"]), "--json"]
    raise ValueError(INVALID)


def add_parser(sub):
    command = sub.add_parser("iso-regenerate", help="rebuild a saved disc image and compare its SHA-256")
    source = command.add_mutually_exclusive_group(required=True)
    source.add_argument("--work", help="saved work ID")
    source.add_argument("--job", help="web job ID from the saved image")
    command.add_argument("--record", type=int, help="disc record number, starting at zero")
    command.add_argument("--json", action="store_true", help="print the result as JSON")
    command.set_defaults(func=run)


def run(args):
    from . import i18n, ui, works
    selection = dict(job=args.job) if args.job else dict(work=args.work, record=args.record)
    try:
        replay_args(selection)
        if args.job and args.record is not None:
            raise ValueError(INVALID)
        result = regenerate(Path.cwd().resolve(), works.Store(), selection)
    except (OSError, ValueError) as exc:
        message = i18n.tr(str(exc))
        ui.event("error", error=message, code="iso_recipe_unavailable", detail="", message=message)
        raise SystemExit(message) from None
    ui.event("result", step="iso-regenerate", **result)
    print(json.dumps(result, ensure_ascii=False) if args.json else i18n.tr(
        "The image matches the saved SHA-256." if result["status"] == "match"
        else "The image differs from the saved SHA-256. Review the design before creating another image."))
    if result["status"] != "match":
        raise SystemExit(2)
