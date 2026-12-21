"""Copy portable workspace data after planning and checking the whole import."""
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, replace
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import sys
import tempfile
import threading
import uuid

from .drive_lock import FileLocked, file_lock, user_state
from .works import ID, data_root, encoded


FOLDERS = ("results", "works", "presets")
CATALOGUES = (Path("presets/catalogue.json"), Path("catalogue.json"))
STOCK = {CATALOGUES[0], Path("presets/drives.json")}
DISMISSED = ".import-data-dismissed"
ISO_SIDECARS = (".image.json", ".preview.png", ".toc")


class DataImportError(ValueError):
    def __init__(self, message, code="import_path", **details):
        super().__init__(message)
        self.code, self.details = code, details


def entry(path):
    """Inspect the entry itself, including Windows junctions on Python 3.11."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise DataImportError(f"Linked path: {path}", "import_link")
    return info


def checked(path):
    for part in (*reversed(path.parents), path):
        if _excluded(part.name):
            raise DataImportError("This path is excluded from import.")
        entry(part)
    return path


def absolute(path):
    return Path(os.path.abspath(Path(path).expanduser()))


def tree(base, relative, skipped, *, locks=None):
    """Yield regular files without descending into redirected paths."""
    path = base / relative
    try:
        info = entry(path)
    except DataImportError:
        if locks is None:
            skipped.append(relative.as_posix())
        return
    if info is None:
        return
    if stat.S_ISDIR(info.st_mode):
        if path.name == ".measurement-jobs" and locks is None:
            return
        for child in sorted(path.iterdir()):
            if child.name.startswith((".write-", ".new-", ".import-data-")) or _excluded(child.name):
                continue
            yield from tree(base, relative / child.name, skipped, locks=locks)
    elif stat.S_ISREG(info.st_mode):
        if path.name.endswith(".lock"):
            if locks is not None:
                locks.append(path)
        elif path.name == ".pending.json" or (
                path.name == "pending" and relative.parts[:2] == ("results", ".trash")
                and len(relative.parts) == 4):
            if locks is None:
                raise DataImportError(f"Unfinished library transaction: {path}", "import_busy")
        else:
            yield relative, info
    else:
        if locks is None:
            skipped.append(relative.as_posix())


def _excluded(name):
    return ("b" + "lind") in name.lower()


def files(base, include_iso, skipped):
    for name in (*FOLDERS, *(("iso",) if include_iso else ())):
        path = Path(name)
        for relative, info in tree(base, path, skipped):
            if relative != path:
                yield relative, info
    yield from tree(base, CATALOGUES[1], skipped)


def _registry(root):
    key = hashlib.sha256(os.fsencode(os.path.normcase(root))).hexdigest()
    return user_state() / "data-import" / key


@contextmanager
def workspace_use(root):
    """Register a writer or a web service without excluding other normal users."""
    directory = _registry(root)
    lease = directory / (uuid.uuid4().hex + ".lock")
    with ExitStack() as stack:
        with file_lock(directory / "admission", wait=True):
            stack.enter_context(file_lock(lease))
        try:
            yield lease
        finally:
            stack.close()
            try:
                lease.unlink(missing_ok=True)
            except PermissionError:
                pass  # a concurrent importer may be checking the now idle lease


class RequestGate:
    """Allow concurrent normal requests, or one exclusive import request."""
    def __init__(self):
        self.lock = threading.Lock()
        self.users = 0
        self.importing = False

    @contextmanager
    def use(self, *, importing=False):
        with self.lock:
            if self.importing or (importing and self.users):
                raise DataImportError("Wait for the running workspace operation to finish.", "import_busy")
            self.users += 1
            self.importing = importing
        try:
            yield
        finally:
            with self.lock:
                self.users -= 1
                self.importing = False


def _dismiss_prompt(target):
    path = checked(target / DISMISSED)
    try:
        path.touch(exist_ok=False)
    except FileExistsError:
        pass


def handle_http(handler, *, post=False):
    """Local desktop only. The running server owns the destination lease."""
    if not handler._on_desktop():
        handler._json(403, dict(error="Open the lobby on the computer running disc-probe.", code="import_local"))
        return
    server = handler.server
    backend = server.backend
    target = backend.works.root.parent
    try:
        if backend.root != target or Path(backend.out) != target / "results":
            raise DataImportError("Import requires the portable results, works and presets layout.", "import_layout")
        if not post:
            if entry(checked(target / DISMISSED)) is not None:
                result = dict(target=str(target), empty=_is_empty(target), candidates=[], dismissed=True)
            else:
                result = discovery(checked(target), backend.root)
        else:
            if handler.headers.get_content_type() != "application/json":
                raise DataImportError("application/json required")
            payload = json.loads(handler._body(16384))
            if not isinstance(payload, dict) or set(payload) - {"source", "operation", "revision"}:
                raise DataImportError("Choose a source folder and preview the import.")
            if payload == {"operation": "dismiss"}:
                with server.import_gate.use():
                    _dismiss_prompt(target)
                handler._json(200, dict(dismissed=True))
                return
            source, operation, revision = (payload.get(key) for key in ("source", "operation", "revision"))
            if (not isinstance(source, str) or not source.strip() or operation not in ("preview", "import")
                    or operation == "import" and not isinstance(revision, str)):
                raise DataImportError("Choose a source folder and preview the import.")
            with server.import_gate.use(importing=True), backend.lock:
                if backend.closed or backend.reading or any(job.exit is None for job in backend.jobs.values()):
                    raise DataImportError("Wait for the running workspace task to finish.", "import_busy")
                result = transfer(source, target, dry_run=operation == "preview", revision=revision,
                                  own=server.import_lease)
                if operation == "import":
                    _dismiss_prompt(target)
        handler._json(200, result)
    except DataImportError as exc:
        status = {"import_busy": 409, "import_changed": 409, "import_space": 507, "import_verify": 500}
        handler._json(status.get(exc.code, 400), dict(error=str(exc), code=exc.code, **exc.details))
    except (OSError, ValueError) as exc:
        handler._json(400, dict(error=str(exc), code="import_io"))


def _legacy_web_busy(roots, own):
    from .web_instance import _existing, _path

    record = _existing(_path()) or {}
    if own is not None and record.get("pid") == os.getpid():
        return False
    config = record.get("config") or {}
    root, out = config.get("root"), config.get("out")
    return any(value in roots for value in (Path(root) if root else None, Path(out).parent if out else None))


@contextmanager
def exclusive(source, target, include_iso, *, own=None):
    """Close admission, then test existing leases before copying any user data."""
    roots = sorted({source, target})
    try:
        with ExitStack() as stack:
            for root in roots:
                directory = _registry(root)
                stack.enter_context(file_lock(directory / "admission"))
                for lease in directory.glob("*.lock"):
                    if lease == own:
                        continue
                    try:
                        with file_lock(lease, create=False):
                            pass
                    except FileNotFoundError:
                        pass
            if _legacy_web_busy(roots, own):
                raise FileLocked
            # Older versions already have work, measurement and image locks.
            for root in roots:
                paths = [root / ".lock"]
                for folder in (*FOLDERS, *(("iso",) if include_iso else ())):
                    # Only regular lock files matter. Linked entries are never inspected.
                    list(tree(root, Path(folder), [], locks=paths))
                for path in paths:
                    if entry(path) is not None:
                        stack.enter_context(file_lock(path, create=False))
            yield
    except FileLocked:
        raise DataImportError("Workspace is in use. Close the other service or wait for its task to finish.",
                          "import_busy") from None


def _version(folder):
    path = checked(folder / "discprobe/version.py")
    info = entry(path)
    if info is not None and stat.S_ISREG(info.st_mode) and info.st_size < 8192:
        match = re.search(r"""(?m)^__version__\s*=\s*["']([^"']+)["']""", path.read_text(encoding="utf-8"))
        if match:
            return match[1]
    match = re.search(r"\d+\.\d+\.\d+[\w.-]*", folder.name)
    return match[0] if match else None


def candidates(target, program):
    rows = []
    checked(program.parent)
    for folder in program.parent.iterdir():
        if not folder.name.lower().startswith("disc-probe") or _excluded(folder.name):
            continue
        if folder == program or folder.is_relative_to(target) or target.is_relative_to(folder):
            continue
        try:
            info = entry(folder)
            if info is None or not stat.S_ISDIR(info.st_mode):
                continue
            parts = [entry(folder / name) for name in FOLDERS]
            if not any(part is not None and stat.S_ISDIR(part.st_mode) for part in parts):
                continue
            size = sum(item.st_size for _, item in files(folder, False, []))
            rows.append(dict(path=str(folder), version=_version(folder), modified=info.st_mtime, bytes=size))
        except (OSError, ValueError):
            continue
    return sorted(rows, key=lambda row: (-row["modified"], row["path"]))


def _is_empty(target):
    # The portable package ships the MID and drive reference tables.
    return not any(path not in STOCK for path, _ in files(target, False, []))


def discovery(target, program):
    return dict(target=str(target), empty=_is_empty(target), candidates=candidates(target, program))


def _digest(path):
    checked(path)
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _signature(path):
    info = entry(checked(path))
    if info is not None and stat.S_ISREG(info.st_mode):
        return info.st_size, _digest(path)
    return None


def _file_stamp(info):
    if info is not None:
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


@dataclass
class Copy:
    source: Path
    target: Path
    size: int
    digest: str
    action: str
    data: bytes | None = None
    before: tuple[int, str] | None = None
    verified_image: Path | None = None

    def row(self):
        return dict(source=self.source.as_posix(), target=self.target.as_posix(),
                    bytes=self.size, action=self.action)


def _suffix(path, number):
    suffix = "-imported" if number == 1 else f"-imported-{number}"
    return path.with_name(path.stem + suffix + path.suffix)


def _plan_file(source, target, relative, destination, reserved, *, data=None):
    size, digest = (_signature(source / relative) if data is None else
                    (len(data), hashlib.sha256(data).hexdigest()))
    candidate = destination
    number = 0
    while True:
        path = checked(target / candidate)
        key = os.path.normcase(candidate)
        existing = _signature(path)
        if key not in reserved and (entry(path) is None or existing == (size, digest)):
            reserved.add(key)
            return Copy(relative, candidate, size, digest,
                        "skip" if existing else "copy" if candidate == relative else "rename", data)
        number += 1
        candidate = _suffix(destination, number)


def _read_catalogue(path):
    info = entry(checked(path))
    if info is None:
        return {}, None
    if not stat.S_ISREG(info.st_mode):
        raise DataImportError(f"Catalogue must be a regular JSON file: {path}")
    raw = path.read_bytes()
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise DataImportError(f"Catalogue must contain entries keyed by ID: {path}")
    return data, (len(raw), hashlib.sha256(raw).hexdigest())


def _catalogue_plan(source, target, relative, destinations):
    old, _ = _read_catalogue(source / relative)
    current, before = _read_catalogue(target / relative)
    merged, conflicts = dict(current), []
    for key, row in old.items():
        if relative == CATALOGUES[1] and isinstance(row, dict):
            row = dict(row)
            if "preset" in row:
                row["preset"] = _remap(row["preset"], source, destinations)
            if isinstance(row.get("hidden_presets"), list):
                row["hidden_presets"] = [_remap(path, source, destinations) for path in row["hidden_presets"]]
        if key not in current:
            merged[key] = row
        elif current[key] != row:
            conflicts.append(dict(path=relative.as_posix(), key=key))
    if before is not None and merged == current:
        return None, conflicts
    data = encoded(merged)
    return Copy(relative, relative, len(data), hashlib.sha256(data).hexdigest(),
                "merge", data, before), conflicts


def _stage(source, target, item):
    path = checked(target / item.target)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".import-data-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            if item.data is None:
                with checked(source / item.source).open("rb") as origin:
                    shutil.copyfileobj(origin, stream, 1024 * 1024)
            else:
                stream.write(item.data)
            stream.flush()
            os.fsync(stream.fileno())
        expected = item.size, item.digest
        if _signature(temporary) != expected:
            raise DataImportError(f"Verification failed: {item.source}", "import_verify")
        checked(path)
        if item.before is not None:
            if _signature(path) != item.before:
                raise DataImportError(f"Catalogue changed during import: {path}", "import_changed")
            os.replace(temporary, path)
        elif os.name == "nt":
            temporary.rename(path)  # Windows rename fails if the target already exists.
        else:
            os.link(temporary, path)  # Atomic publication with no overwrite on POSIX.
        published = _file_stamp(entry(path))
        if _signature(path) != expected or _file_stamp(entry(path)) != published:
            raise DataImportError(f"Verification failed: {item.target}", "import_verify")
        return published
    finally:
        temporary.unlink(missing_ok=True)


def _target_root():
    # data_root resolves aliases. Check the spelling first so redirected roots
    # are refused before discovering or writing their contents.
    supplied = os.environ.get("DISCPROBE_HOME") or Path.cwd() / "results"
    checked(absolute(supplied))
    return data_root()


def _group(path):
    from .guide import RESULT_DIR

    parts = path.parts
    if len(parts) > 2 and parts[0] == "results" and RESULT_DIR.fullmatch(parts[1]):
        return Path(*parts[:2])
    if len(parts) > 2 and parts[0] == "works":
        depth = 3 if parts[1] == ".trash" else 2
        if len(parts) > depth and ID.fullmatch(parts[depth - 1]):
            return Path(*parts[:depth])
    return None


def _remap(value, source, paths):
    if not isinstance(value, str):
        return value
    path = Path(value.replace("\\", "/"))
    if path.is_absolute():
        try:
            relative = path.relative_to(source)
        except ValueError:
            return value
    else:
        relative = path
    mapped = paths.get(relative)
    return mapped.as_posix() if mapped is not None and path != mapped else value


def _linked_work(source, manifest, paths):
    if manifest is None:
        return None, None
    work = _document(source / manifest)
    if work is None:
        return None, None
    updated = dict(work)
    if "geo_run" in work:
        updated["geo_run"] = _remap(work["geo_run"], source, paths)
    if isinstance(work.get("discs"), list):
        updated["discs"] = [
            {key: _remap(value, source, paths) if key in {"iso_path", "geo_run"} else value
             for key, value in record.items()} if isinstance(record, dict) else record
            for record in work["discs"]
        ]
    return work, updated


def _document(path):
    checked(path)
    try:
        doc = json.loads(path.read_bytes())
    except ValueError:
        return None
    return doc if isinstance(doc, dict) else None


def _photo_binding(source, group, paths, signatures, warnings):
    from . import burn_gate, photo

    photos = [group / name for name in ("photo.json", photo.MANUAL_L_FILE) if group / name in paths]
    if not photos:
        return {}
    summary = group / "summary.json"
    geo = (_document(source / summary) or {}) if summary in paths else {}
    fit = geo.get("fit") or {}
    identity = geo.get("identity") or {}
    current = photo.drive_identity(geo, group) if isinstance(identity, dict) else {}
    batch = (burn_gate.mid_code(identity.get("disc")) if isinstance(identity, dict) else None) or group.name
    bindings = {}
    for relative in photos:
        record = _document(source / relative)
        manual = relative.name == photo.MANUAL_L_FILE
        if not manual and record and record.get("verdict") == "unsure":
            continue
        provenance = record if manual else (record or {}).get("source_geo")
        reason = "source_measurement_mismatch"
        accepted = (manual and record and record.get("policy") == photo.MANUAL_L_POLICY
                    or not manual and record and record.get("verdict") == "ok")
        if accepted and isinstance(provenance, dict) and isinstance(fit, dict) and summary in signatures:
            original = provenance.get("drive_identity")
            saved = provenance.get("geo_summary") if manual else record.get("path")
            run = provenance.get("geo_run_id" if manual else "run_id")
            digest = provenance.get("geo_sha256" if manual else "sha256")
            expected = source / (summary if manual else group)
            if (isinstance(saved, str) and Path(saved).is_absolute() and absolute(saved) == expected
                    and run in (None, "", group.name) and digest == signatures[summary][1]
                    and record.get("media") == fit.get("media", "dvd")):
                reason = "source_drive_mismatch"
                if (isinstance(original, dict) and all(isinstance(original.get(k), str) and original[k]
                                                       for k in ("model", "device_id", "machine"))
                        and original.keys() == current.keys()
                        and all(original.get(k) == current.get(k) for k in ("model", "device_id", "serial", "firmware"))
                        and (manual or "identity" not in provenance or provenance["identity"] == geo.get("identity"))):
                    bindings[relative] = record, manual
                    if original["machine"] == current["machine"]:
                        continue
                    reason = "different_machine"
        warnings.append(dict(batch=batch, run=group.as_posix(), file=relative.name, reason=reason,
                             message="这一批需要重新采用或重新拍照。 / Reapply the correction or take new photos for this batch."))
    return bindings


def _move_photo(record, manual, folder):
    if manual:
        return encoded({**record, "geo_run_id": folder.name, "geo_summary": str(folder / "summary.json")})
    return encoded({**record, "path": str(folder),
                    "source_geo": {**record["source_geo"], "run_id": folder.name}})


def _group_plan(source, target, group, paths, reserved_groups, destinations, photo_warnings):
    """Rename a colliding work or measurement as a unit so the app can open it."""
    from .guide import RESULT_DIR

    is_work = group.parts[0] == "works"
    signatures = {p: _signature(source / p) for p in paths}
    photos = {} if is_work else _photo_binding(source, group, paths, signatures, photo_warnings)
    manifest = group / "work.json"
    original, updated = _linked_work(source, manifest if is_work and manifest in paths else None, destinations)
    design = group / "design.discdesign"
    rewritten_design = None
    if original is not None and updated.get("geo_run") != original.get("geo_run") and design in paths:
        if document := _document(source / design):
            geo = _remap(document.get("geo"), source, destinations)
            if geo != document.get("geo"):
                rewritten_design = encoded({**document, "geo": geo})
    candidate = group
    if is_work:
        prefix, seed = group.name.rsplit("-", 1)
    else:
        matched = RESULT_DIR.fullmatch(group.name)
        base = group.name[:matched.start("suffix") - 1] if matched["suffix"] else group.name
    for number in range(65536):
        if number:
            name = (f"{prefix}-{(int(seed, 16) + number) % 65536:04x}"
                    if is_work else f"{base}_{number}")
            candidate = group.with_name(name)
        if candidate in reserved_groups or (candidate != group and entry(checked(source / candidate)) is not None):
            continue
        path = checked(target / candidate)
        info = entry(path)
        if info is not None and not stat.S_ISDIR(info.st_mode):
            continue
        if is_work:
            other = Path("works") if group.parent.name == ".trash" else Path("works/.trash")
            if entry(checked(target / other / candidate.name)) is not None:
                continue
        rows = []
        for relative in paths:
            destination = candidate / relative.relative_to(group)
            final = checked(target / destination)
            size, digest = signatures[relative]
            data = rewritten_design if relative == design else None
            if relative in photos:
                data = _move_photo(*photos[relative], path)
            if relative == manifest and original is not None and (candidate != group or original != updated):
                data = encoded({**updated, "id": candidate.name})
            if data is not None:
                size, digest = len(data), hashlib.sha256(data).hexdigest()
            # A file in place of an internal directory also requires a new group.
            if any((parent_info := entry(parent)) is not None and not stat.S_ISDIR(parent_info.st_mode)
                   for parent in final.parents if parent.is_relative_to(path)):
                break
            existing = _signature(final)
            if entry(final) is not None and existing != (size, digest):
                break
            rows.append(Copy(relative, destination, size, digest,
                             "skip" if existing else "copy" if candidate == group else "rename", data))
        else:
            reserved_groups.add(candidate)
            destinations[group] = candidate
            return sorted(rows, key=lambda item: item.source == manifest)
    raise DataImportError(f"No unused name for {group}", "import_conflict")


def _iso_verification(image):
    return image.with_name(image.name + ".verification.json")


def _iso_members(image):
    from .iso9660 import UNFINISHED

    return [image, *(image.with_suffix(suffix) for suffix in ISO_SIDECARS),
            image.with_name(image.name + UNFINISHED), _iso_verification(image)]


def _matching_verification(record, info, signature):
    return (record and record.get("status") == "passed" and record.get("size") == signature[0]
            and record.get("mtime_ns") == info.st_mtime_ns
            and record.get("sha256", signature[1]) == signature[1])


def _iso_sidecar(source, relative, image, new_image):
    if relative.suffix.lower() == ".toc":
        text = (source / relative).read_bytes().decode("utf-8", errors="surrogateescape")
        def datafile(match):
            name = PureWindowsPath(match[2]).name
            return (match[1] + str(new_image) + '"' if os.path.normcase(name) == os.path.normcase(image.name)
                    else match[0])
        updated = re.sub(r'(?m)^([ \t]*DATAFILE[ \t]+")([^"\r\n]+)"', datafile, text)
        if updated != text:
            return updated.encode("utf-8", errors="surrogateescape")
    return None


def _iso_plan(source, target, image, ordinary, reserved, skipped):
    members = _iso_members(image)
    unfinished, verifier = members[-2:]
    image_info = entry(checked(source / image))
    signatures = {path: _signature(source / path) for path in members if path in ordinary}
    size, digest = signatures[image]
    current = entry(checked(source / image))
    record = _document(source / verifier) if verifier in signatures else None
    if size != image_info.st_size or _file_stamp(current) != _file_stamp(image_info):
        raise DataImportError(f"Image changed during import planning: {image}", "import_changed")
    verified = (not entry(checked(source / unfinished)) and size > 0 and size % 2048 == 0
                and _matching_verification(record, image_info, (size, digest)))
    if verifier in signatures and not verified and (not record or record.get("status") != "failed"):
        del signatures[verifier]
        skipped.append(verifier.as_posix())

    for number in range(65536):
        candidate = _suffix(image, number) if number else image
        counterparts = _iso_members(candidate)
        if any(os.path.normcase(path) in reserved or (number and path in ordinary) for path in counterparts):
            continue
        dest_image = checked(target / candidate)
        existing_image = _signature(dest_image)
        if entry(dest_image) is not None and existing_image != (size, digest):
            continue
        rows = []
        for relative, destination in zip(members, counterparts):
            final = checked(target / destination)
            existing = existing_image if relative == image else _signature(final)
            if relative not in signatures:
                if entry(final) is not None:
                    break  # a sidecar belonging to another image
                continue
            signature = signatures[relative]
            data, binding = None, None
            if relative == verifier and verified:
                info = dest_image.stat() if existing_image else image_info
                if existing is not None and existing_image and _matching_verification(
                        _document(final), info, (size, digest)):
                    signature = existing
                else:
                    data = encoded(dict(status="passed", size=size, mtime_ns=info.st_mtime_ns, sha256=digest))
                    binding = candidate
            elif relative != image:
                data = _iso_sidecar(source, relative, image, dest_image)
            if data is not None:
                signature = len(data), hashlib.sha256(data).hexdigest()
            if entry(final) is not None and existing != signature:
                break
            rows.append(Copy(relative, destination, *signature,
                             "skip" if existing else "copy" if candidate == image else "rename",
                             data, verified_image=binding))
        else:
            reserved.update(map(os.path.normcase, counterparts))
            return rows
    raise DataImportError(f"No unused name for {image}", "import_conflict")


def _preset_data(source, relative, destinations):
    if relative.parts[0] != "presets" or relative.suffix.lower() != ".json":
        return None
    doc = _document(source / relative)
    link = doc.get("correction") if doc else None
    if isinstance(link, str) and Path(link).name == link:
        path = relative.with_name(link)
        replacement = destinations.get(path)
        if replacement is not None and replacement != path:
            return encoded({**doc, "correction": replacement.name})
    return None


def _plan(source, target, include_iso):
    skipped, groups, ordinary, catalogues = [], {}, [], []
    for relative, _ in files(source, include_iso, skipped):
        if relative in CATALOGUES:
            catalogues.append(relative)
        elif group := _group(relative):
            groups.setdefault(group, []).append(relative)
        else:
            ordinary.append(relative)
    rows, destinations, reserved, photo_warnings = [], {}, set(), []
    reserved_groups = set()
    if include_iso:
        originals = set(ordinary)
        images = sorted(path for path in ordinary if path.parts[0] == "iso" and path.suffix.lower() == ".iso")
        members = {member for image in images for member in _iso_members(image)}
        orphan_receipts = {path for path in ordinary if path.parts[0] == "iso"
                           and path.name.lower().endswith(".iso.verification.json") and path not in members}
        skipped.extend(path.as_posix() for path in sorted(orphan_receipts))
        for image in images:
            rows.extend(_iso_plan(source, target, image, originals, reserved, skipped))
        ordinary = [path for path in ordinary if path not in members and path not in orphan_receipts]
        destinations.update((item.source, item.target) for item in rows)
    # Plan correction sidecars before the preset JSON that references them.
    ordinary.sort(key=lambda p: (not p.stem.endswith("-correction"), p))
    for relative in ordinary:
        item = _plan_file(source, target, relative, relative, reserved,
                          data=_preset_data(source, relative, destinations))
        rows.append(item)
        destinations[item.source] = item.target
    for group in sorted(groups, key=lambda group: group.parts[0] == "works"):
        planned = _group_plan(source, target, group, groups[group], reserved_groups, destinations, photo_warnings)
        rows.extend(planned)
        destinations.update((item.source, item.target) for item in planned)
    conflicts = []
    for relative in catalogues:
        item, entries = _catalogue_plan(source, target, relative, destinations)
        if item:
            rows.append(item)
        conflicts.extend(entries)
    return rows, conflicts, skipped, photo_warnings


def transfer(source, target, *, include_iso=False, dry_run=False, own=None, revision=None):
    source, target = (checked(absolute(p)).resolve() for p in (source, target))
    if source.is_relative_to(target) or target.is_relative_to(source):
        raise DataImportError("The old folder and the destination must be separate folders.")
    if not source.is_dir() or not target.is_dir():
        raise DataImportError("The old folder and the destination must both exist.")
    if not any(info is not None and stat.S_ISDIR(info.st_mode)
               for name in (*FOLDERS, "iso") for info in [_directory_info(source / name)]):
        raise DataImportError("The old folder has no disc-probe data folders.")
    with exclusive(source, target, include_iso, own=own):
        rows, conflicts, skipped, photo_warnings = _plan(source, target, include_iso)
        changes = [item for item in rows if item.action != "skip"]
        required = sum(item.size for item in changes)
        free = shutil.disk_usage(target).free
        listing = [item.row() for item in rows]
        fingerprint = hashlib.sha256(encoded([str(source), str(target), include_iso, conflicts, skipped, photo_warnings,
                                              [(item.row(), item.digest, item.before) for item in rows]])).hexdigest()
        report = dict(source=str(source), target=str(target), dry_run=dry_run, include_iso=include_iso,
                      files=listing, required_bytes=required, free_bytes=free, enough_space=required <= free,
                      skipped_paths=skipped, catalogue_conflicts=conflicts, photo_warnings=photo_warnings,
                      revision=fingerprint,
                      written_files=0, written_bytes=0)
        if dry_run:
            return report
        if revision is not None and revision != fingerprint:
            raise DataImportError("The files changed after preview. Preview the import again.", "import_changed")
        if required > free:
            raise DataImportError(f"Not enough disk space. Need {required} bytes, have {free} bytes.",
                              "import_space", required_bytes=required, free_bytes=free)
        images = {item.verified_image for item in changes if item.verified_image is not None}
        published = {}
        for item in changes:
            try:
                if item.verified_image is not None:
                    data = json.loads(item.data)
                    image = checked(target / item.verified_image)
                    info = entry(image)
                    stamp = _file_stamp(info)
                    if item.verified_image in published:
                        unchanged = stamp == published[item.verified_image]
                    else:
                        unchanged = (_signature(image) == (data["size"], data["sha256"])
                                     and _file_stamp(entry(image)) == stamp)
                    if not unchanged:
                        raise DataImportError(f"Image changed during import: {item.verified_image}", "import_changed")
                    data["mtime_ns"] = info.st_mtime_ns
                    raw = encoded(data)
                    item = replace(item, data=raw, size=len(raw), digest=hashlib.sha256(raw).hexdigest())
                info = _stage(source, target, item)
                if item.target in images:
                    published[item.target] = info
            except (OSError, DataImportError) as exc:
                raise DataImportError(f"{item.source}: {exc}", "import_verify", **report) from exc
            report["written_files"] += 1
            report["written_bytes"] += item.size
        return report


def _directory_info(path):
    try:
        return entry(path)
    except DataImportError:
        return None


def command(args):
    from . import i18n

    i18n._prepare(sys.stdout)
    try:
        target = _target_root()
        result = (transfer(args.source, target, include_iso=args.include_iso, dry_run=args.dry_run)
                  if args.source else discovery(target, Path.cwd()))
    except (OSError, ValueError) as exc:
        if args.json:
            print(json.dumps(dict(error=str(exc), code=getattr(exc, "code", "import_io"),
                                  **getattr(exc, "details", {}))))
        else:
            print(str(exc))
        raise SystemExit(1) from None
    if args.json:
        print(json.dumps(result))
    elif args.source:
        for row in result["files"]:
            print(f"{row['action']:5} {row['source']} -> {row['target']} ({row['bytes']} B)")
        for path in result["skipped_paths"]:
            print(f"skip  {path}")
        for row in result["catalogue_conflicts"]:
            print(f"keep  {row['path']}: {row['key']}")
        for row in result["photo_warnings"]:
            print(f"{row['batch']} ({row['run']}/{row['file']}) {row['message']} [{row['reason']}]")
        print(f"Need {result['required_bytes']} bytes, have {result['free_bytes']} bytes.")
        if not result["enough_space"]:
            print("Not enough disk space.")
        if not args.dry_run:
            print(f"Verified {result['written_files']} files ({result['written_bytes']} bytes).")
    else:
        from datetime import datetime

        for row in result["candidates"]:
            date = datetime.fromtimestamp(row["modified"]).date().isoformat()
            print(f"{row['path']}  {row['version'] or '?'}  {date}  {row['bytes']} B")
        if not result["candidates"]:
            print("No nearby disc-probe data folders. Use --from to give a path.")


def add_parser(sub):
    parser = sub.add_parser("import-data", help="copy data from an older portable folder")
    parser.add_argument("--from", dest="source", help="old program folder (omit to list nearby folders)")
    parser.add_argument("--include-iso", action="store_true", help="also copy the iso folder")
    parser.add_argument("--dry-run", action="store_true", help="preview the files, space and conflicts")
    parser.add_argument("--json", action="store_true", help="write a machine-readable report")
    parser.set_defaults(func=command)
