"""File and process failures without an optical drive or a full host disk."""
from contextlib import closing
import errno
from http.client import HTTPConnection
import json
import threading
from types import SimpleNamespace

import pytest

from discprobe import __main__ as cli, job_io, webui
from test_editor_colour import work
from test_webui_grating import pictures


@pytest.fixture
def http(tmp_path):
    backend = webui.Backend(tmp_path, drive_provider=lambda: [])
    server = webui.Server(backend, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def request(path, payload=None):
        with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=10)) as connection:
            connection.request("GET" if payload is None else "POST", path,
                               None if payload is None else json.dumps(payload),
                               {"Content-Type": "application/json"})
            reply = connection.getresponse()
            return reply.status, json.loads(reply.read())

    try:
        yield backend, request
    finally:
        backend.close()
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.parametrize(("number", "win", "code", "zh", "en"), [
    (errno.ENOSPC, None, "disk_full", "磁盘空间不足", "123 bytes"),
    (errno.EINVAL, 112, "disk_full", "磁盘空间不足", "123 bytes"),
    (errno.EINVAL, 39, "disk_full", "磁盘空间不足", "123 bytes"),
    (errno.EACCES, None, "permission_denied", "没有权限", "Permission denied"),
    (errno.EPERM, None, "permission_denied", "没有权限", "Permission denied"),
    (errno.EINVAL, 5, "permission_denied", "没有权限", "Permission denied"),
    (errno.EACCES, 32, "file_in_use", "正被占用", "antivirus"),
    (errno.EACCES, 33, "file_in_use", "正被占用", "antivirus"),
    (errno.ENOENT, None, "path_not_found", "找不到此路径", "This path was not found"),
    (errno.EINVAL, 3, "path_not_found", "找不到此路径", "This path was not found"),
    (errno.ENOENT, 206, "command_line_too_long", "命令行太长", "command line is too long"),
    (errno.E2BIG, None, "command_line_too_long", "命令行太长", "command line is too long"),
    (errno.EIO, None, "job_io_failed", "任务文件读写失败", "Job file I/O failed"),
])
def test_post_os_error(http, monkeypatch, capsys, number, win, code, zh, en):
    backend, request = http
    path = backend.root / "missing.iso"
    error = OSError(number, "system message", str(path))
    if win is not None:
        error.winerror = win

    def fail(_payload):
        raise error

    monkeypatch.setattr(backend, "start", fail)
    monkeypatch.setattr(job_io, "_space", lambda _: ("T:", 123))
    status, reply = request("/api/run", {})
    assert status == 500 and reply["code"] == code
    assert zh in reply["error"] and en in reply["error"]
    assert "system message" in reply["detail"] and str(path) in reply["detail"]
    trace = (backend.folder / "server-errors.log").read_text(encoding="utf-8")
    assert "Traceback" in trace and "system message" in trace
    assert trace in capsys.readouterr().err.replace("\r\n", "\n")


@pytest.fixture
def geometry(tmp_path):
    fit = dict(u=180518.44, v=5.591208, bit_nm_assumed=133.3, measured_span_mm=[24, 58],
               coverage=dict(measured_intervals_mm=[[24, 58]]))
    path = tmp_path / "geo.json"
    path.write_text(json.dumps(dict(fit=fit, setup=dict(last_lba=127))), encoding="utf-8")
    return path


@pytest.mark.parametrize(("action", "media"), [
    ("image", "dvd"), ("random", "dvd"), ("random", "cd"), ("random", "bd"),
    ("checkdisc", "dvd"), ("gratingcard", "dvd"), ("compose", "dvd"),
])
def test_space_preflight_cli_and_http(http, monkeypatch, capsys, geometry, action, media):
    backend, request = http
    root = backend.root
    output = root / "iso" / "tiny.iso"
    monkeypatch.setenv("DISCPROBE_HOME", str(root))
    monkeypatch.setattr(job_io.shutil, "disk_usage", lambda _: SimpleNamespace(free=1234))
    args = dict(output="iso/tiny.iso")
    argv = ["--output", str(output)]
    if action == "random":
        args["sectors"] = 128
        argv += ["--media", media, "--sectors", "128"]
    elif action == "image":
        argv += ["--geo", str(geometry), "--r-max", "25", "--no-photo-l"]
        args.update(geo=geometry.name, r_max=25, no_photo_l=True)
    elif action == "checkdisc":
        argv += ["--geo", str(geometry)]
        args["geo"] = geometry.name
    elif action == "gratingcard":
        ids = pictures(root)
        argv += [*(str(root / webui.GRATING_DIR / f"{i}.png") for i in ids),
                 "--geo", str(geometry), "--angles", "0", "6"]
        args.update(geo=geometry.name, pictures=ids, angles=[0, 6])
    else:
        document = work("nearest")
        source = root / "work.json"
        source.write_text(json.dumps(document), encoding="utf-8")
        output = output.with_suffix(".npy")
        argv = [str(source), "--out", str(output)]
    with pytest.raises(SystemExit) as stopped:
        cli.main([action, *argv])
    assert stopped.value.code == 1
    stderr = capsys.readouterr().err
    assert "1,234 bytes" in stderr and "Free another" in stderr and "iso/" in stderr
    assert not output.exists() and not output.parent.exists()
    if action == "compose":
        status, reply = request("/api/compose", document)
    else:
        status, reply = request("/api/run", dict(action=action, media=media, args=args))
    assert status == 507 and reply["code"] == "disk_full"
    assert "1,234 bytes" in reply["error"] and "Free another" in reply["error"] and "iso/" in reply["error"]
    if action in {"checkdisc", "random"}:
        assert "262,144 bytes" in reply["error"]
        assert "67,369,774 bytes" in reply["error"]
    assert not backend.jobs and not (root / "designs").exists()


def test_real_image_child_reports_io_failure(http, geometry):
    backend, request = http
    payload = dict(action="image", args=dict(geo=geometry.name, design_npy="missing.npy",
                                             output="iso/tiny.iso"))
    status, started = request("/api/run", payload)
    assert status == 200, started
    job = backend.get_job(started["job"])
    assert job.finished.wait(15)
    status, snapshot = request(f"/api/jobs/{job.id}")
    assert status == 200 and snapshot["exit"] == 1
    result = snapshot["result"]
    assert result["code"] == "path_not_found" and "missing.npy" in result["detail"]
    events = snapshot["events"]
    event = next(e for e in events if e["type"] == "error")
    assert event["code"] == result["code"] and event["message"].startswith(result["error"])
    assert event["message"].endswith(result["detail"])
    assert events.index(event) < next(i for i, e in enumerate(events) if e["type"] == "done")
    assert "Traceback" in job.output.read_text(encoding="utf-8")
    assert backend.image_job(ident=job.id)["error"]["code"] == "path_not_found"
    replay = backend.events({}, reconnect=True)
    assert replay.index(event) < next(i for i, e in enumerate(replay) if e["type"] == "done")


def test_disk_fills_after_the_cli_preflight(tmp_path, monkeypatch):
    from discprobe import randomdisc

    output = tmp_path / "tiny.iso"
    events = tmp_path / "events.jsonl"
    available = iter([2**30, 4321])
    monkeypatch.setattr(job_io, "_space", lambda _: ("T:", next(available)))
    monkeypatch.setenv("DISCPROBE_EVENTS", str(events))

    def fail(*args, **kwargs):
        raise OSError(errno.ENOSPC, "write ran out of space")

    monkeypatch.setattr(randomdisc, "write_iso", fail)
    with pytest.raises(SystemExit) as stopped:
        cli.main(["random", "--sectors", "128", "--output", str(output)])
    assert stopped.value.code == 1
    failure = json.loads(events.read_text(encoding="utf-8"))
    assert failure["type"] == "error" and failure["code"] == "disk_full"
    assert "T:" in failure["error"] and "4,321 bytes" in failure["error"] and "262,144 bytes" in failure["error"]
    assert str(output) in failure["detail"]


def test_job_retains_error_when_event_file_cannot_be_written(http, geometry, monkeypatch):
    backend, request = http

    def unwritable_events(argv, **kwargs):
        kwargs["env"]["DISCPROBE_EVENTS"] = str(backend.folder)
        return webui.Child(argv, **kwargs)

    monkeypatch.setattr(backend, "runner", unwritable_events)
    status, started = request("/api/run", dict(action="image", args=dict(geo=geometry.name)))
    assert status == 200
    job = backend.get_job(started["job"])
    assert job.finished.wait(15)
    assert job.result["code"] in {"permission_denied", "job_io_failed"}
