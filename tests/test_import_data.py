import http.client
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading

import pytest

from discprobe import import_data
from discprobe.drive_lock import file_lock
from discprobe.works import Store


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
