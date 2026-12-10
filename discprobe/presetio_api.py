"""Small HTTP adapter; interchange itself lives in presets.py."""
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from . import presets, zh


def local(root, value):
    if not isinstance(value, str) or not value:
        raise ValueError("choose a DP preset")
    root = Path(root).resolve()
    path = (root / value).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() != ".json" or not path.is_file():
        raise ValueError("preset must be a JSON file inside the workspace")
    return path


def _saved_at(path):
    """When a preset was saved: the millisecond stamp in calibration-<ms>.json, else the file's time."""
    stem = path.stem.rpartition("-")[2]
    seconds = int(stem) / 1000 if stem.isdigit() and len(stem) == 13 else path.stat().st_mtime
    return datetime.fromtimestamp(seconds).strftime("%Y-%m-%d %H:%M")


def _batch_names(root):
    """The disc-batch name each preset belongs to, from the library's catalogue.json."""
    try:
        data = json.loads((root / "catalogue.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    names = {}
    for row in data.values() if isinstance(data, dict) else ():
        if isinstance(row, dict) and isinstance(row.get("name"), str) and row["name"].strip():
            for value in [row.get("preset"), *(row.get("earlier_presets") or [])]:
                if isinstance(value, str):
                    names.setdefault(Path(value).as_posix(), row["name"].strip())
    return names


def listing(root):
    root = Path(root).resolve()
    items = []
    for path in sorted((root / "presets").glob("*.json")):
        if not path.resolve().is_relative_to(root):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if isinstance(data.get("preset"), dict):
                items.append(dict(path=path.relative_to(root).as_posix(), name=data["preset"].get("displayName", path.stem),
                                  saved=_saved_at(path)))
        except (OSError, ValueError, AttributeError):
            continue
    # Every export of a disc type gets the same display name, so a list of them can't be told apart (Discord,
    # 12-10: three "DVD (drive-timing calibration)"). Name the batch and the save time for those.
    counts = Counter(item["name"] for item in items)
    batches = _batch_names(root)
    for item in items:
        if counts[item["name"]] > 1:
            batch = batches.get(item["path"])
            item["name"] = " · ".join(filter(None, (item["name"], batch, item["saved"])))
    return dict(version=1, presets=items)


def handle(root, payload):
    if not isinstance(payload, dict):
        raise ValueError("preset request must be an object")
    operation = payload.get("operation")
    if operation in ("preview", "import"):
        filename = payload.get("filename", "disc-presets.json")
        if not isinstance(filename, str) or len(filename) > 1024:
            raise ValueError("invalid filename")
        folder = (Path(root) / "presets").resolve()
        if not folder.is_relative_to(Path(root).resolve()):
            raise ValueError("presets folder must stay inside workspace")
        result = presets.import_file(payload.get("text"), filename, folder,
            selected=payload.get("selected"), dry_run=operation == "preview", media=payload.get("media"))
        for row in result["entries"]:
            row["issues_zh"] = [zh.TEXT.get(s, s) for s in row["issues"]]
        return result
    if operation == "export":
        path = local(root, payload.get("path"))
        install = payload.get("install", False)
        if type(install) is not bool:
            raise ValueError("install must be a boolean")
        sectors = payload.get("sectors")
        if sectors is not None and (type(sectors) is not int or sectors <= 0):
            raise ValueError("sectors must be a positive integer")
        name = payload.get("name", "disc-probe")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120:
            raise ValueError("invalid preset name")
        # HTTP clients can select the workspace's temporary/custom DIS file, never arbitrary paths.
        target = payload.get("dis_presets")
        if target is not None:
            if not isinstance(target, str) or Path(target).is_absolute():
                raise ValueError("custom DIS target must be relative to the workspace")
            target = (Path(root) / target).resolve()
            if not target.is_relative_to(Path(root).resolve()) or target.suffix != ".json":
                raise ValueError("custom DIS target must be inside the workspace")
        return presets.export_file(path, install=install, dis_presets=str(target) if target else None,
                                   sectors=sectors, name=name.strip())
    raise ValueError("unknown preset operation")
