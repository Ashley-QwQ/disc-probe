import http.client
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading

import pytest

from discprobe import cd, image_output, import_data, photo
from discprobe.drive_lock import file_lock
from discprobe.works import Store
from tests.iso_fixture import write_checked_iso
from tests.test_photo_l_image import run_files


def put(root, relative, data):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


@pytest.fixture
def folders(tmp_path, monkeypatch):
    monkeypatch.delenv("DISCPROBE_HOME", raising=False)
    monkeypatch.setattr(import_data, "user_state", lambda: tmp_path / "state")
    source, target = (tmp_path / name for name in ("disc-probe-0.9.1", "disc-probe-1.0.0"))
    source.mkdir()
    target.mkdir()
    return source, target


def test_discovery(folders):
    source, target = folders
    older = source.with_name("disc-probe-other")
    put(older, "presets/old.json", b"old")
    put(source, "results/log.csv", b"test")
    put(source, "discprobe/version.py", b'__version__ = "0.9.1.0-alpha"\n')
    put(target, "presets/drives.json", b"{}")
    put(target, "presets/catalogue.json", b"{}")
    put(target, "works/.lock", b"0")
    put(target.parent / "other-app", "works/work.json", b"{}")
    os.utime(older, (100, 100))
    os.utime(source, (200, 200))
    result = import_data.discovery(target, target)
    assert result["empty"]
    assert [(Path(row["path"]), row["version"], row["bytes"]) for row in result["candidates"]] == [
        (source, "0.9.1.0-alpha", 4), (older, None, 3)]
    put(target, "works/.trash/work.json", b"{}")
    assert not import_data.discovery(target, target)["empty"]


def test_preview_and_conflicts_are_repeatable(folders):
    source, target = folders
    put(source, "results/same.txt", b"same")
    put(target, "results/same.txt", b"same")
    put(source, "presets/old.json", b"old")
    put(target, "presets/old.json", b"new")
    put(source, "works/.trash/saved.json", b"{}")
    put(source, "iso/output.iso", b"image")
    before = sorted(target.rglob("*"))
    preview = import_data.transfer(source, target, dry_run=True)
    assert sorted(target.rglob("*")) == before
    assert preview["required_bytes"] == 5
    assert [(row["action"], row["target"]) for row in preview["files"]] == [
        ("rename", "presets/old-imported.json"), ("skip", "results/same.txt"),
        ("copy", "works/.trash/saved.json")]
    report = import_data.transfer(source, target, revision=preview["revision"])
    assert (report["written_files"], report["written_bytes"]) == (2, 5)
    assert (target / "presets/old.json").read_bytes() == b"new"
    assert (target / "presets/old-imported.json").read_bytes() == b"old"
    assert (source / "presets/old.json").read_bytes() == b"old"
    assert (target / "works/.trash/saved.json").read_bytes() == b"{}"
    assert not (target / "iso").exists()
    assert import_data.transfer(source, target, include_iso=True)["written_files"] == 1
    assert (target / "iso/output.iso").read_bytes() == b"image"
    assert import_data.transfer(source, target, include_iso=True)["written_files"] == 0


def test_catalogue_merges_by_key_and_updates_preset_link(folders):
    source, target = folders
    put(source, "presets/catalogue.json", b'{"MID":{"capacity_sectors":3},"OLD":{"capacity_sectors":5}}')
    put(target, "presets/catalogue.json", b'{"MID":{"capacity_sectors":4},"NEW":{"capacity_sectors":7}}')
    put(source, "catalogue.json", b'{"old":{"preset":"presets/p.json","left":3}}')
    put(source, "presets/p.json", b'{"correction":"p-correction.json"}')
    put(target, "presets/p.json", b'{"correction":"p-correction.json"}')
    put(source, "presets/p-correction.json", b'{"v":1}')
    put(target, "presets/p-correction.json", b'{"v":2}')
    result = import_data.transfer(source, target)
    assert result["catalogue_conflicts"] == [{"path": "presets/catalogue.json", "key": "MID"}]
    assert json.loads((target / "presets/catalogue.json").read_bytes()) == {
        "MID": {"capacity_sectors": 4}, "OLD": {"capacity_sectors": 5}, "NEW": {"capacity_sectors": 7}}
    assert json.loads((target / "catalogue.json").read_bytes()) == {
        "old": {"preset": "presets/p-imported.json", "left": 3}}
    assert json.loads((target / "presets/p-imported.json").read_bytes()) == {"correction": "p-correction-imported.json"}


def test_work_and_result_collisions_keep_independent_records(folders):
    source, target = folders
    run = "results/geo-H-20261201-120000"
    old = Store(source / "results").new("Old work", raw=json.dumps({
        "format": "disc-probe design", "version": 2, "media": "dvd", "layers": [], "geo": run,
    }).encode())
    ident = old["id"]
    current = {**old, "name": "New work"}
    put(target, f"works/{ident}/work.json", json.dumps(current).encode())
    for folder, raw in ((source, b'{"old":true}'), (target, b'{"old":false}')):
        put(folder, "results/geo-H-20261201-120000/summary.json", raw)
    put(source, "results/geo-H-20261201-120000/targets.csv", b"old points")
    import_data.transfer(source, target)
    works = {row["name"]: row for row in Store(target / "results").list()}
    assert works["New work"]["id"] == ident
    assert works["Old work"]["id"] != ident
    design = target / "works" / works["Old work"]["id"] / "design.discdesign"
    assert json.loads(design.read_bytes())["geo"] == works["Old work"]["geo_run"] == run + "_1"
    assert (target / "results/geo-H-20261201-120000_1/targets.csv").read_bytes() == b"old points"
    assert import_data.transfer(source, target)["written_files"] == 0


@pytest.mark.parametrize("collision", [False, True])
def test_imported_photo_keeps_accepted_offset(folders, collision):
    source, target = folders
    summary, original, record, _ = run_files(source / "results")
    assert photo.photo_l(summary)["L_mm"] == 20.0
    relative = summary.relative_to(source)
    if collision:
        put(target, relative, b'{"unrelated": true}')
    preview = import_data.transfer(source, target, dry_run=True)
    report = import_data.transfer(source, target, revision=preview["revision"])
    assert not preview["photo_warnings"] and not report["photo_warnings"]
    assert report["written_files"] == 2
    folder = target / relative.parent
    if collision:
        folder = folder.with_name(folder.name + "_1")
        assert (target / relative).read_bytes() == b'{"unrelated": true}'
    migrated = json.loads((folder / "photo.json").read_bytes())
    assert migrated["path"] == str(folder) and migrated["source_geo"]["run_id"] == folder.name
    assert migrated["source_geo"]["drive_identity"] == record["source_geo"]["drive_identity"]
    assert photo.photo_l(folder / "summary.json")["L_mm"] == 20.0
    assert json.loads(original.read_bytes()) == record
    assert import_data.transfer(source, target)["written_files"] == 0


@pytest.mark.parametrize("field, reason", [("path", "source_measurement_mismatch"),
    ("sha256", "source_measurement_mismatch"), ("device_id", "source_drive_mismatch"),
    ("machine", "different_machine")])
def test_import_reports_photo_reapplication(folders, field, reason):
    source, target = folders
    summary, original, record, _ = run_files(source / "results")
    document = json.loads(summary.read_bytes())
    document["identity"]["disc"] = "RITEKF1"
    summary.write_text(json.dumps(document), encoding="utf-8")
    record["source_geo"]["sha256"] = import_data._digest(summary)
    where = (record if field == "path" else record["source_geo"] if field == "sha256"
             else record["source_geo"]["drive_identity"])
    where[field] = "unrelated"
    original.write_text(json.dumps(record), encoding="utf-8")
    preview = import_data.transfer(source, target, dry_run=True)
    report = import_data.transfer(source, target, revision=preview["revision"])
    warning, = report["photo_warnings"]
    assert preview["photo_warnings"] == report["photo_warnings"]
    assert warning["batch"] == "RITEKF1" and warning["reason"] == reason
    assert "这一批需要重新采用或重新拍照" in warning["message"]
    imported = target / original.relative_to(source)
    if field == "machine":
        migrated = json.loads(imported.read_bytes())
        assert migrated["source_geo"]["drive_identity"]["machine"] == "unrelated"
    else:
        assert imported.read_bytes() == original.read_bytes()
    assert not photo.photo_l(imported.with_name("summary.json"))["written"]


def test_import_preserves_manual_photo_offset(folders):
    source, target = folders
    summary, _, _, _ = run_files(source / "results")
    photo.save_manual_l(summary.parent, "dvd", -2.291)
    assert not import_data.transfer(source, target)["photo_warnings"]
    decision = photo.photo_l(target / summary.relative_to(source))
    assert decision["L_mm"] == -2.291 and decision["origin"] == "manual-cli"


@pytest.mark.parametrize("collision", [False, True])
def test_imported_iso_group_keeps_verification(folders, collision):
    source, target = folders
    (source / "iso").mkdir()
    (target / "iso").mkdir()
    image = source / "iso/picture.iso"
    image.write_bytes(b"A" * 2048)
    os.utime(image, (1760000000, 1760000000))
    image_output.mark_checked(image, [])
    source_receipt = image.with_suffix(".iso.verification.json")
    if not collision:
        # Portable releases originally recorded only the file size and timestamp.
        legacy = json.loads(source_receipt.read_bytes())
        del legacy["sha256"]
        source_receipt.write_text(json.dumps(legacy), encoding="utf-8")
    image.with_suffix(".image.json").write_bytes(b'{"cd_sector_layout": "mode2form1"}')
    image.with_suffix(".preview.png").write_bytes(b"preview")
    cd.write_cdrdao_toc(str(image), "mode2form1")
    if collision:
        preserved = write_checked_iso(target / "iso/picture.iso", b"B" * 2048)
    preview = import_data.transfer(source, target, include_iso=True, dry_run=True)
    result = import_data.transfer(source, target, include_iso=True, revision=preview["revision"])
    dest = target / ("iso/picture-imported.iso" if collision else "iso/picture.iso")
    assert result["written_files"] == 5
    assert dest.read_bytes() == image.read_bytes()
    assert dest.with_suffix(".image.json").read_bytes() == image.with_suffix(".image.json").read_bytes()
    assert dest.with_suffix(".preview.png").read_bytes() == b"preview"
    assert f'DATAFILE "{dest}"' in dest.with_suffix(".toc").read_text(encoding="utf-8")
    image_output.require_checked(dest, dest.stat())
    receipt = json.loads(dest.with_suffix(".iso.verification.json").read_bytes())
    assert receipt["sha256"] == import_data._digest(image)
    assert receipt["mtime_ns"] == dest.stat().st_mtime_ns != image.stat().st_mtime_ns
    if collision:
        assert preserved.read_bytes() == b"B" * 2048
        image_output.require_checked(preserved, preserved.stat())
    assert import_data.transfer(source, target, include_iso=True)["written_files"] == 0


def test_import_rejects_receipt_with_wrong_hash_even_when_stat_matches(folders):
    source, target = folders
    (source / "iso").mkdir()
    image = write_checked_iso(source / "iso/picture.iso", b"A" * 2048)
    info = image.stat()
    image.write_bytes(b"B" * 2048)
    os.utime(image, ns=(info.st_atime_ns, info.st_mtime_ns))
    report = import_data.transfer(source, target, include_iso=True)
    assert report["skipped_paths"] == ["iso/picture.iso.verification.json"]
    dest = target / "iso/picture.iso"
    assert dest.read_bytes() == b"B" * 2048
    with pytest.raises(ValueError, match="Image verification is missing"):
        image_output.require_checked(dest, dest.stat())


def test_import_does_not_attach_an_orphan_receipt_to_a_target_image(folders):
    source, target = folders
    image = put(target, "iso/picture.iso", b"B" * 2048)
    info = image.stat()
    receipt = dict(status="passed", size=info.st_size, mtime_ns=info.st_mtime_ns)
    put(source, "iso/picture.iso.verification.json", json.dumps(receipt).encode())
    report = import_data.transfer(source, target, include_iso=True)
    assert report["skipped_paths"] == ["iso/picture.iso.verification.json"]
    assert not image.with_suffix(".iso.verification.json").exists()


def test_same_and_nested_roots_are_rejected(folders):
    source, target = folders
    for old, new in ((source, source), (source, source / "child"), (target / "child", target)):
        with pytest.raises(import_data.DataImportError, match="separate"):
            import_data.transfer(old, new)


def test_insufficient_space_stops_before_copy(folders, monkeypatch):
    source, target = folders
    put(source, "iso/output.iso", b"0123456789")
    monkeypatch.setattr(shutil, "disk_usage", lambda path: shutil._ntuple_diskusage(20, 15, 5))
    plan = import_data.transfer(source, target, include_iso=True, dry_run=True)
    assert not plan["enough_space"] and plan["required_bytes"] == 10
    with pytest.raises(import_data.DataImportError, match="Need 10 bytes, have 5 bytes") as caught:
        import_data.transfer(source, target, include_iso=True)
    assert caught.value.code == "import_space"
    assert list(target.iterdir()) == []


def test_links_are_skipped_or_rejected(folders):
    source, target = folders
    external = put(source.parent, "outside/secret.txt", b"external")
    path = put(source, "results/ok.txt", b"ok")
    try:
        (path.parent / "linked").symlink_to(external.parent, target_is_directory=True)
        (source.parent / "alias").symlink_to(source, target_is_directory=True)
        (target / "presets").symlink_to(external.parent, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Cannot create symbolic links: {exc}")
    report = import_data.transfer(source, target)
    assert report["skipped_paths"] == ["results/linked"]
    assert not (target / "results/linked").exists()
    with pytest.raises(import_data.DataImportError, match="Linked path"):
        import_data.transfer(source.parent / "alias", target)
    put(source, "presets/new.txt", b"must not escape")
    with pytest.raises(import_data.DataImportError, match="Linked path"):
        import_data.transfer(source, target)
    assert list(external.parent.iterdir()) == [external]


@pytest.mark.skipif(os.name != "nt", reason="Windows junctions")
def test_junction_never_followed(folders):
    source, target = folders
    external = put(source.parent, "outside/secret.txt", b"external")
    folder = put(source, "results/real.txt", b"real").parent
    junction = folder / "junction"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(external.parent)],
                   capture_output=True, check=True)
    try:
        assert import_data.transfer(source, target)["skipped_paths"] == ["results/junction"]
        assert not (target / "results/junction").exists()
    finally:
        junction.rmdir()


def test_active_leases_and_stale_preview(folders):
    source, target = folders
    path = put(source, "results/log.txt", b"first")
    with file_lock(source / "works/.lock"):
        with pytest.raises(import_data.DataImportError, match="in use"):
            import_data.transfer(source, target)
    with import_data.workspace_use(target):
        with pytest.raises(import_data.DataImportError, match="in use"):
            import_data.transfer(source, target)
    assert list(target.iterdir()) == []
    preview = import_data.transfer(source, target, dry_run=True)
    path.write_bytes(b"second")
    with pytest.raises(import_data.DataImportError, match="after preview"):
        import_data.transfer(source, target, revision=preview["revision"])
    assert list(target.iterdir()) == []


def test_cli_json(folders):
    source, target = folders
    put(source, "results/log.txt", b"data")
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]),
               LOCALAPPDATA=str(target.parent / "appdata"))
    prefix = [sys.executable, "-B", "-m", "discprobe", "import-data"]
    for args, key in (([], "candidates"), (["--from", str(source), "--dry-run"], "files")):
        result = subprocess.run(prefix + args + ["--json"], cwd=target, env=env, check=True, capture_output=True)
        assert json.loads(result.stdout)[key]


def test_dismissal_survives_server_restart(folders):
    from discprobe import webui

    source, target = folders
    put(source, "results/log.txt", b"data")
    for dismiss in (True, False):
        backend = webui.Backend(target, drive_provider=lambda: [])
        with webui.Server(backend, 0) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                client.request("GET", "/api/import-data")
                response = client.getresponse()
                assert response.status == 200
                assert bool(json.loads(response.read())["candidates"]) is dismiss
                if dismiss:
                    client.request("POST", "/api/import-data", '{"operation":"dismiss"}',
                                   {"Content-Type": "application/json"})
                    response = client.getresponse()
                    assert response.status == 200 and json.loads(response.read()) == {"dismissed": True}
            finally:
                client.close()
                server.shutdown()
                worker.join()
