import hashlib
import http.client
import json
import math
import os
import subprocess
import threading
from datetime import datetime

import numpy as np
import pytest

from discprobe import cd, guide, image_output, imagedisc, iso9660, iso_recipes, photo_burns, randomdisc, webui


windows = pytest.mark.skipif(os.name != "nt", reason="Windows file sharing")


@pytest.fixture
def backend(tmp_path, monkeypatch):
    monkeypatch.delenv("DISCPROBE_KEEP_ISOS", raising=False)
    monkeypatch.delenv("DISCPROBE_DISCLAB", raising=False)
    monkeypatch.setenv("DISCPROBE_WORKERS", "1")
    monkeypatch.setattr(guide, "optical_drives", lambda: [])
    server = webui.Backend(tmp_path, drive_provider=lambda: [])
    yield server
    server.close()


def random_image(backend, monkeypatch, name, *, seed=4):
    ident = "j-" + os.urandom(8).hex()
    folder = backend.folder / (ident + "-test")
    folder.mkdir(parents=True)
    job = webui.Job(ident, None, folder)
    job.action = "random"
    job.work = None
    image = backend.root / "iso" / name
    job.args = dict(output=str(image))
    with monkeypatch.context() as env:
        env.setenv(iso_recipes.ENV, str(job.folder))
        env.setenv("DISCPROBE_JOB", ident)
        randomdisc.write_iso(str(image), 64, seed=seed, log=lambda _: None)
    recipe = iso_recipes.publish(backend.root, job)
    return image, recipe, job


def ready(backend, action, args, *, media="dvd", exit_code=0):
    ident = backend.start(dict(action=action, media=media, args=args))["job"]
    job = backend.jobs[ident]
    assert job.finished.wait(45)
    assert job.exit == exit_code, job.output.read_text(encoding="utf-8")
    return job


def geometry(root, media, *, check=False):
    sector_bits = cd.SECTOR_BITS if media == "cd" else imagedisc.SECTOR_BITS
    bit = 133.3e-6
    pitch = math.pi * ((28 / bit) ** 2 - (27 / bit) ** 2) / (128 * sector_bits)
    if check:
        pitch = .74 / .1333
    fit = dict(media=media, u=27 / bit, v=pitch, bit_nm_assumed=133.3,
               coverage=dict(measured_intervals_mm=[[26, 58]]))
    path = root / "summary.json"
    path.write_text(json.dumps(dict(fit=fit, setup=dict(last_lba=127))), encoding="utf-8")
    return path


@pytest.mark.parametrize("action,media,dsv_safe", [("image", "dvd", False), ("image", "cd", False),
                                                   ("checkdisc", "dvd", False), ("checkdisc", "dvd", True)])
def test_real_images_replay_exactly(backend, monkeypatch, action, media, dsv_safe):
    root = backend.root
    geometry(root, media, check=action == "checkdisc")
    work = backend.works.new("Recipe", media)["id"]
    image = root / "iso" / "old.iso"
    args = dict(geo="summary.json", output="iso/old.iso", work=work)
    if action == "image":
        design = np.zeros((6000, 6000), dtype=bool)
        design[2990:3010, 4378:4392] = True
        np.save(root / "design.npy", design)
        args.update(design_npy="design.npy", r_max=27.4, dark="01", light="0D")
    else:
        (root / "summary.json").write_text(json.dumps(dict(
            fit=dict(json.loads((root / "summary.json").read_text())["fit"], correction_file="correction.json"),
            setup=dict(last_lba=127))), encoding="utf-8")
        (root / "correction.json").write_text(json.dumps(dict(
            radius_valid_mm=[26, 58], poly_in_x=[.1, 0.])), encoding="utf-8")
    if dsv_safe:
        args["dsv_safe"] = True
    job = ready(backend, action, args, media=media)
    assert job.result["iso_recipe"]["job"] == job.id
    assert json.loads(image.with_suffix(".image.json").read_text(encoding="utf-8")).get("dsv_safe", False) is dsv_safe
    original = image.read_bytes()
    digest = hashlib.sha256(original).hexdigest()
    assert backend.works.show(work)["discs"][0]["iso_sha256"] == digest
    if action == "checkdisc":
        spec = image.with_suffix(".image.json")
        log = image.with_name(image.name + ".burn.jsonl")
        log.write_text(json.dumps(dict(type="burn_result", result="completed", time=12345, media="dvd",
                                       image=str(image), log_path=str(log), burner="test burner", path="test path",
                                       mode="test mode", disc_id="24",
                                       check_spec_sha256=hashlib.sha256(spec.read_bytes()).hexdigest())) + "\n",
                       encoding="utf-8")
        backend.works.link(work, image, kind="burn", drive="X:")
    sidecars = {p: p.read_bytes() for p in image.parent.iterdir() if p != image}
    newer = ready(backend, "random", dict(output="iso/new.iso", sectors=64))
    if os.name == "nt":
        assert newer.result["iso_cleanup"] == dict(count=1, bytes=len(original))
        assert not image.exists()
        if action == "image":
            state = backend.image_job(work=work)
            assert state["phase"] == "unverified" and state["cleaned"]["sha256"] == digest
        with pytest.raises(webui.APIError) as error:
            backend.iso_file("iso/old.iso")
        assert error.value.code == "iso_cleaned"
    else:
        image.unlink()
    if action == "checkdisc":
        assert photo_burns.listing(root, root)["burns"][0]["disc_id"] == "24"
        assert backend.works.after_burn(work)["record"]["iso_sha256"] == digest
        assert backend.works.export(work)
        (root / "correction.json").unlink()
    else:
        (root / "design.npy").unlink()
    rebuilt = ready(backend, "iso-regenerate", dict(work=work, record=0))
    assert rebuilt.result["status"] == "match"
    assert rebuilt.result["sha256"] == digest
    assert image.read_bytes() == original
    assert backend.iso_file("iso/old.iso")["bytes"] == len(original)
    assert all(p.read_bytes() == raw for p, raw in sidecars.items())


def test_cli_default_bytes_and_sidecars(backend, monkeypatch):
    monkeypatch.setattr(iso9660, "now", lambda: datetime(2026, 12, 15, 1, 2, 3))
    old, recipe, _ = random_image(backend, monkeypatch, "web.iso")
    cli = old.with_name("cli.iso")
    randomdisc.write_iso(str(cli), 64, seed=4, log=lambda _: None)
    assert old.read_bytes() == cli.read_bytes()
    assert old.with_suffix(".capacity.json").read_bytes() == cli.with_suffix(".capacity.json").read_bytes()
    web_check = iso_recipes._read(iso_recipes._verify_path(old))
    cli_check = iso_recipes._read(iso_recipes._verify_path(cli))
    assert dict(web_check, mtime_ns=cli_check["mtime_ns"]) == cli_check
    assert recipe["sha256"] == web_check["sha256"]


@windows
@pytest.mark.parametrize("reason", ["command_line", "user_file", "size", "mtime", "verification", "open",
                                    "lock", "running", "pending", "files", "missing", "disabled", "lab", "hardlink"])
def test_cleanup_skips_unsafe_images(backend, monkeypatch, reason):
    if reason in ("command_line", "user_file"):
        old = backend.root / "iso" / "old.iso"
        if reason == "command_line":
            randomdisc.write_iso(str(old), 64, log=lambda _: None)
        else:
            old.parent.mkdir()
            old.write_bytes(b"a user-owned file".ljust(64 * 2048, b"\0"))
    else:
        old, recipe, job = random_image(backend, monkeypatch, "old.iso")
        entry = job.folder / iso_recipes.RECIPE
    target = webui.BurnTarget("burn", "X:", "dvd", (old, old.stat().st_size, old.stat().st_mtime_ns))
    with webui.ExitStack() as stack:
        if reason == "size":
            with old.open("ab") as stream:
                stream.write(b"other contents")
        elif reason == "mtime":
            os.utime(old, ns=(old.stat().st_atime_ns, old.stat().st_mtime_ns + 10000000))
        elif reason == "verification":
            iso_recipes._verify_path(old).unlink()
        elif reason == "open":
            stack.enter_context(old.open("rb"))
        elif reason == "lock":
            stack.enter_context(image_output.exclusive(old))
        elif reason == "running":
            job.action = "burn"
            job.args = dict(iso="iso/old.iso")
            backend.jobs[job.id] = job
        elif reason == "pending":
            webui.issue_permit(backend.tokens, (target, ({}, 0)), 30)
        elif reason == "files":
            # Even a receipt claiming a replay kind must not override disc-file provenance.
            recipe["spec"]["disc_files"] = {"count": 1}
            iso_recipes._write(entry, recipe)
        elif reason == "missing":
            recipe["dependencies"] = [dict(path=str(backend.root / "correction.json"))]
            iso_recipes._write(entry, recipe)
        elif reason == "disabled":
            monkeypatch.setenv("DISCPROBE_KEEP_ISOS", "1")
        elif reason == "lab":
            monkeypatch.setenv("DISCPROBE_DISCLAB", str(backend.root))
        elif reason == "hardlink":
            os.link(old, backend.root / "other.iso")
        try:
            if reason in ("running", "pending"):
                result = ready(backend, "random", dict(output="iso/new.iso", sectors=64)).result["iso_cleanup"]
            else:
                _, newer, _ = random_image(backend, monkeypatch, "new.iso")
                result = iso_recipes.cleanup(backend.root, newer, set())
            assert result == dict(count=0, bytes=0)
        finally:
            if reason == "running":
                backend.jobs.pop(job.id, None)
    assert old.is_file()


@windows
@pytest.mark.parametrize("junction", [False, True])
def test_redirected_paths_are_never_deleted(backend, monkeypatch, junction):
    root = backend.root
    old, recipe, job = random_image(backend, monkeypatch, "old.iso")
    moved = root / "safe"
    if junction:
        old.parent.rename(moved)
        old.parent.mkdir()
        redirect = old.parent / "redirect"
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(redirect), str(moved)], check=True,
                       capture_output=True)
        recipe["path"] = "iso/redirect/old.iso"
    else:
        moved.mkdir()
        old.rename(moved / old.name)
        try:
            old.symlink_to(moved / old.name)
        except OSError as exc:
            if exc.winerror == 1314:
                pytest.skip("symlink creation privilege unavailable")
            raise
    iso_recipes._write(job.folder / iso_recipes.RECIPE, recipe)
    _, newer, _ = random_image(backend, monkeypatch, "new.iso")
    assert iso_recipes.cleanup(root, newer, set()) == dict(count=0, bytes=0)
    assert (moved / old.name).is_file()


def test_mismatch_is_never_published(backend, monkeypatch):
    image, recipe, job = random_image(backend, monkeypatch, "old.iso")
    image.unlink()
    entry = job.folder / iso_recipes.RECIPE
    recipe["params"]["seed"] += 1
    iso_recipes._write(entry, recipe)
    with webui.Server(backend, port=0) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        try:
            connection.request("POST", "/api/iso-regenerate", json.dumps(dict(job=job.id)),
                               {"Content-Type": "application/json"})
            response = connection.getresponse()
            payload = json.loads(response.read())
            assert response.status == 200, payload
            replay = backend.jobs[payload["job"]]
            assert replay.finished.wait(45)
            assert replay.exit == 2
        finally:
            connection.close()
            server.shutdown()
            thread.join()
    assert replay.result["status"] == "mismatch"
    assert replay.result["sha256"] != replay.result["expected_sha256"]
    assert not image.exists()


@windows
def test_failed_new_image_cannot_trigger_cleanup(backend, monkeypatch):
    old, _, _ = random_image(backend, monkeypatch, "old.iso")
    ready(backend, "random", dict(output="iso/short.iso", sectors=8), exit_code=1)
    assert old.is_file()


def test_synth_snapshot_replays_target_and_dictionary(backend, monkeypatch):
    from discprobe.synth import layout
    from tests.test_synth_layout import stub_dictionary, stub_target

    root = backend.root
    image = root / "iso" / "synth.iso"
    ident = "j-" + os.urandom(8).hex()
    folder = backend.folder / (ident + "-test")
    folder.mkdir(parents=True)
    job = webui.Job(ident, None, folder)
    job.action, job.work = "holo-text-export", None
    geo = geometry(root, "dvd")
    target = stub_target(folder / "target.npz")
    dictionary = stub_dictionary(root / "dict.npz")
    with monkeypatch.context() as env:
        env.setenv(iso_recipes.ENV, str(folder))
        env.setenv("DISCPROBE_JOB", ident)
        snapshot = iso_recipes.save_dictionary(dictionary)
        spec = layout.write_iso(image, target, dictionary, geo, None, dictionary_snapshot=snapshot)
        iso_recipes.capture(image, "synth", spec=spec, sources=(target, dictionary), dictionary=snapshot)
    record = iso_recipes.publish(root, job)
    original = image.read_bytes()
    image.unlink()
    geo.unlink()
    dictionary.unlink()
    replay = ready(backend, "iso-regenerate", dict(job=ident))
    assert replay.result["sha256"] == record["sha256"]
    assert image.read_bytes() == original
