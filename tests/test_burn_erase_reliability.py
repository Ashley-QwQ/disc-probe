"""Regression tests for WebUI and core burn/erase reliability fixes."""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from discprobe import burner, device, disc_identity, eraser, info, recorded, webui, webui_catalog
from discprobe.scsi import ScsiResult, Sense
from tests.iso_fixture import write_checked_iso


class _SettleSimDrive:
    def __init__(self, image: bytes, *, not_ready_count: int = 1, closed: bool = True):
        self.image = image
        self.sectors = len(image) // 2048
        self.not_ready_count = not_ready_count
        self.closed = closed
        self.tur_calls = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def execute(self, cdb, data_len=0, direction=1, timeout_s=None):
        op = cdb[0]
        if op == 0x00:
            self.tur_calls += 1
            if self.tur_calls <= self.not_ready_count:
                return ScsiResult(2, b"", Sense(6, 0x28, 0x00), 0, 10)
            return ScsiResult(0, b"", None, 0, 10)
        if op == 0x51:
            d = bytearray(34)
            d[:2] = (32).to_bytes(2, "big")
            d[2] = (2 if self.closed else 1) | 12
            d[3:7] = bytes([1, 1, 1, 1])
            return ScsiResult(0, bytes(d[:data_len]), None, 0, 10)
        if op == 0x52:
            d = bytearray(48)
            d[:2] = (46).to_bytes(2, "big")
            d[2:4] = bytes([1, 1])
            d[6], d[7] = 1, 2 if self.closed else 3
            d[24:32] = self.sectors.to_bytes(4, "big") + (self.sectors - 1).to_bytes(4, "big")
            return ScsiResult(0, bytes(d[:data_len]), None, 0, 10)
        if op == 0x25:
            d = (self.sectors - 1).to_bytes(4, "big") + (2048).to_bytes(4, "big")
            return ScsiResult(0, d[:data_len], None, 0, 10)
        if op in (0x28, 0xA8):
            lba = int.from_bytes(cdb[2:6], "big")
            count = int.from_bytes(cdb[7:9] if op == 0x28 else cdb[6:10], "big")
            return ScsiResult(0, self.image[lba * 2048:(lba + count) * 2048], None, 0, 10)
        return ScsiResult(2, b"", Sense(5, 0x20, 0x00), 0, 10)


def test_open_device_windows_errno5_falls_back_to_imapi(monkeypatch):
    monkeypatch.setattr(device.sys, "platform", "win32")
    monkeypatch.setattr(device, "Device", Mock(side_effect=OSError(5, "Access is denied")))
    imapi_mod = SimpleNamespace(ImapiDevice=Mock(return_value="imapi-dev"))
    monkeypatch.setitem(sys.modules, "discprobe.imapi", imapi_mod)
    assert device.open_device("H:") == "imapi-dev"
    imapi_mod.ImapiDevice.assert_called_once_with("H:")

    monkeypatch.setattr(device, "Device", Mock(side_effect=OSError(2, "No such file")))
    with pytest.raises(OSError):
        device.open_device("H:")


def test_verify_image_and_burn_state_use_open_device_and_settle(tmp_path, monkeypatch):
    iso = tmp_path / "verify.iso"
    payload = bytes(range(256)) * (32 * 2048 // 256)
    write_checked_iso(iso, payload)

    dev_verify = _SettleSimDrive(payload, not_ready_count=1)
    monkeypatch.setattr(device, "open_device", Mock(return_value=dev_verify))
    summary = burner.verify_image("H:", iso, "dvd", threading.Event())
    assert summary["status"] == "completed"
    assert summary["differing"] == 0 and summary["unreadable"] == 0
    assert dev_verify.tur_calls >= 2

    dev_state = _SettleSimDrive(payload, not_ready_count=1)
    monkeypatch.setattr(device, "open_device", Mock(return_value=dev_state))
    state = recorded.burn_state("H:", 32)
    assert state["status"] == "completed"
    assert dev_state.tur_calls >= 2


def test_eraser_inspect_uses_open_device_and_retries_post_erase(monkeypatch):
    opened = Mock()
    dev = _SettleSimDrive(bytes(4096), not_ready_count=0)
    opened.return_value = dev
    monkeypatch.setattr(device, "open_device", opened)
    eraser.inspect("H:")
    opened.assert_called_once_with("H:")

    rec = eraser.PlatformEraser.__new__(eraser.PlatformEraser)
    rec.drive = "H:"
    calls = {"n": 0}

    def fake_erase(full, cancel, progress, **kw):
        return {"overwrite_ready": False}

    def fake_inspect():
        calls["n"] += 1
        if calls["n"] == 2:
            raise OSError("unit attention")
        return dict(media="dvd", blank=calls["n"] != 1, rewritable=True, capacity_sectors=2295104,
                    mid="RITEKW1", medium_id=None, profile=0x14, closed=calls["n"] == 1, sectors=None)

    rec.erase = fake_erase
    rec.inspect = fake_inspect
    monkeypatch.setattr(eraser.time, "sleep", lambda *_: None)
    monkeypatch.setattr(disc_identity, "expected_for_write", lambda *a, **k: None)
    monkeypatch.setattr(disc_identity, "check_identity", lambda *a, **k: None)
    res = eraser.erase("H:", recorder=rec)
    assert res["result"] == "completed" and res["disc"]["blank"] is True
    assert calls["n"] == 3


def test_disc_identity_after_erase_requires_batch_confirmation_when_did_is_lost():
    exp = dict(media="dvd", profile=0x13, mid="CMC MAG. W02", medium_id="a1b2c3d4", rewritable=True,
               capacity_sectors=2297888, blank=False, closed=True, sectors=1000)
    cur = dict(media="dvd", profile=0x14, mid="CMC MAG. W02", medium_id=None, rewritable=True,
               capacity_sectors=2297888, blank=True, closed=False, sectors=None)
    assert not disc_identity.matches(exp, cur, after_erase=False)
    # A matching MID is batch evidence, not proof that this is the same disc.
    assert not disc_identity.matches(exp, cur, after_erase=True)
    assert disc_identity.matches(exp, cur, after_erase=True, allow_batch=True)

    swapped = dict(cur, mid="OTHERMID")
    assert not disc_identity.matches(exp, swapped, after_erase=True, allow_batch=True)
    different_did = dict(cur, medium_id="deadbeef")
    assert not disc_identity.matches(exp, different_did, after_erase=True, allow_batch=True)


def test_eraser_rejects_overwrite_ready_when_post_erase_profile_is_not_rewritable(monkeypatch):
    rec = SimpleNamespace()
    rec.erase = Mock(return_value={"overwrite_ready": True})
    rec.inspect = Mock(side_effect=[
        dict(media="dvd", blank=False, rewritable=True, profile=0x13,
             capacity_sectors=2295104, mid="RITEKW1", medium_id=None),
        dict(media="dvd", blank=False, rewritable=False, profile=0x08,
             capacity_sectors=2295104, mid="RITEKW1", medium_id=None),
    ])
    monkeypatch.setattr(disc_identity, "expected_for_write", lambda *a, **k: None)
    with pytest.raises(eraser.BurnError, match="did not confirm"):
        eraser.erase("H:", recorder=rec)


def test_linux_burner_inspect_populates_capacity_sectors():
    output = ("Mounted Media: 1Ah, DVD+RW\nDisc status: complete\nFree Blocks: 0*2KB\n"
              "READ CAPACITY: 2295104*2048=4700372992\nWrite Speed #0: 4.0x1385=5540KB/s")
    with patch.object(burner, "tool", side_effect=lambda name: name):
        rec = burner.LinuxBurner("/dev/sr0", "dvd", run=Mock(return_value=Mock(returncode=0, stdout=output, stderr="")), popen=Mock())
    rep = rec.inspect()
    assert rep["capacity_sectors"] == 2295104 and rep["free_sectors"] == 0


def test_linux_burner_inspect_does_not_use_recorded_extent_as_capacity():
    output = ("Mounted Media: 1Ah, DVD+RW\nDisc status: complete\nTrack Size: 64*2KB\n"
              "Free Blocks: 0*2KB\nWrite Speed #0: 4.0x1385=5540KB/s")
    with patch.object(burner, "tool", side_effect=lambda name: name):
        rec = burner.LinuxBurner("/dev/sr0", "dvd", run=Mock(return_value=Mock(returncode=0, stdout=output, stderr="")), popen=Mock())
    rep = rec.inspect()
    assert rep["capacity_sectors"] == 0 and rep["free_sectors"] == 0


def test_info_quick_parses_bd_di_mid():
    di = bytearray(4 + 112)
    di[:2] = (114).to_bytes(2, "big")
    di[4:6] = b"DI"
    di[4 + 100:4 + 106] = b"CMCMAG"
    di[4 + 106:4 + 109] = b"BA5"
    cfg = bytearray(8)
    cfg[6:8] = (0x43).to_bytes(2, "big")

    class FakeBD:
        def execute(self, cdb, data_len=0, direction=1, timeout_s=None):
            op = cdb[0]
            if op in (0x00, 0x12, 0x25, 0x51, 0x52):
                d = bytearray(48)
                if op == 0x25:
                    d = (1000 - 1).to_bytes(4, "big") + (2048).to_bytes(4, "big")
                return ScsiResult(0, bytes(d[:data_len]), None, 0, 10)
            if op == 0x46:
                return ScsiResult(0, bytes(cfg), None, 0, 10)
            if op == 0xAD and (cdb[1] & 0x0F) == 1:
                return ScsiResult(0, bytes(di), None, 0, 10)
            return ScsiResult(2, b"", Sense(5, 0x20, 0x00), 0, 10)

    report = info.quick(FakeBD())
    disc = webui_catalog.disc_report(report)
    assert disc["media"] == "bd"
    assert disc["mid"] == "CMCMAG/BA5"


def test_webui_external_out_watch_burn_check_and_events(tmp_path, monkeypatch):
    assert "sr0" in webui.guide_drive_tags("/dev/sr0")
    assert webui.guide_drive_tags("H:") == {"H"}

    root = tmp_path / "ws"
    ext_out = tmp_path / "external_results"
    root.mkdir()
    ext_out.mkdir()
    (ext_out / "info-sr0-20261201-010203").mkdir()
    (ext_out / "info-sr0-20261201-010203" / "info.json").write_text(json.dumps({}), encoding="utf-8")

    backend = webui.Backend(root, drive_provider=lambda: [{"id": "/dev/sr0", "disc": None}])
    backend.out = str(ext_out)
    (root / "job").mkdir()
    job = webui.Job("j-0001", "/dev/sr0", root / "job")
    job.action = "info"
    job.before = {}
    job.child = Mock(wait=Mock(return_value=0), close=Mock())
    backend.jobs[job.id] = job
    backend._watch(job)
    assert job.finished.is_set()
    assert job.exit == 0 and job.result and "info-sr0-20261201-010203" in job.result["path"]

    job.read = Mock(side_effect=AssertionError("must not re-read finished job"))
    backend.events({})

    # burn_check preserves not_ready gate and falls back to identity capacity on erase
    (root / "iso").mkdir()
    iso = root / "iso" / "p.iso"
    write_checked_iso(iso, bytes(4 * 2048))
    monkeypatch.setattr(backend, "_read_burn_identity",
                        Mock(side_effect=disc_identity.DiscChanged("loading", not_ready=disc_identity.LOADING)))
    chk = backend.burn_check(dict(action="burn", drive="/dev/sr0", media="dvd", args={"iso": "iso/p.iso"}))
    assert chk["gate"]["code"] == "disc_loading"

    monkeypatch.setattr(backend, "_read_burn_identity", Mock(return_value=dict(
        media="dvd", profile=0x14, mid="RITEKW1", medium_id=None, rewritable=True,
        capacity_sectors=2295104, blank=False, closed=True, sectors=100, read_at_ns=1)))
    monkeypatch.setattr(burner, "inspect_drive", Mock(return_value=dict(
        media="dvd", blank=False, rewritable=True, free_sectors=0, capacity_sectors=None, speeds_x=[4])))
    chk2 = backend.burn_check(dict(action="burn", drive="/dev/sr0", media="dvd", args={"iso": "iso/p.iso", "erase": True}))
    assert chk2["gate"] is None

    # A non-blank sequential disc reports only its recorded extent, not capacity.
    big = root / "iso" / "big.iso"
    write_checked_iso(big, bytes(1024 * 2048))
    monkeypatch.setattr(burner, "inspect_drive", Mock(return_value=dict(
        media="dvd", blank=False, rewritable=True, free_sectors=0, capacity_sectors=64, speeds_x=[4])))
    chk3 = backend.burn_check(dict(action="burn", drive="/dev/sr0", media="dvd", args={"iso": "iso/big.iso", "erase": True}))
    assert chk3["gate"] is None


    # burn_token keeps expired verified_blank rejected while extending unexpired ones
    backend2 = webui.Backend(root, drive_provider=lambda: [{"id": "H:", "disc": None}],
                             disc_reader=lambda d: dict(tray="ready", disc=dict(blank=True, media="dvd", profile=0x11, rewritable=False)))
    payload = dict(action="burn", drive="H:", media="dvd", args={"iso": "iso/p.iso"})
    backend2.verified_blank["H:"] = (time.monotonic() - 5, "dvd")
    tok = backend2.burn_token(payload)["token"]
    with pytest.raises(webui.APIError, match="blank"):
        backend2.start(dict(payload, burn_token=tok))
    backend2.verified_blank["H:"] = (time.monotonic() + 5, "dvd")
    tok2 = backend2.burn_token(payload)["token"]
    assert backend2.verified_blank["H:"][0] >= time.monotonic() + webui.BURN_TOKEN_SECONDS - 1
    assert tok2

def test_webui_job_state_keeps_snapshot_when_result_read_fails(tmp_path):
    root = tmp_path / "ws"
    root.mkdir()
    backend = webui.Backend(root, drive_provider=lambda: [{"id": "H:", "disc": None}])
    (root / "job4").mkdir()
    job = webui.Job("j-0004", "H:", root / "job4")
    job.action, job.exit, job.result = "info", 0, {"path": "info.json"}
    job.history = [dict(type="done", job=job.id, exit=0)]
    job.read = Mock(side_effect=ValueError("damaged result"))
    backend.jobs[job.id] = job
    snapshot = backend.job_state(job.id)
    assert snapshot["job"] == job.id and snapshot["exit"] == 0
    assert snapshot["result"] == {"path": "info.json"}
    assert snapshot["events"][0]["type"] == "done"
    assert snapshot["events"][-1]["text"] == "snapshot read error: damaged result"



def test_webui_cancel_releases_lock_before_child_cancel_and_watch_handles_close_error(tmp_path):
    root = tmp_path / "ws"
    root.mkdir()
    backend = webui.Backend(root, drive_provider=lambda: [{"id": "H:", "disc": None}])
    (root / "job2").mkdir()
    job = webui.Job("j-0002", "H:", root / "job2")
    job.action = "burn"
    job.before = {}
    job.child = Mock(wait=Mock(return_value=0), close=Mock(side_effect=OSError("handle closed")))
    backend.jobs[job.id] = job
    backend._watch(job)
    assert job.finished.is_set()
    assert job.exit == 0 or job.exit == 1
    assert any(e["type"] == "done" for e in job.history)

    (root / "job3").mkdir()
    job3 = webui.Job("j-0003", "H:", root / "job3")
    job3.action = "burn"
    lock_acquired_during_cancel = []

    def child_cancel():
        got = backend.lock.acquire(blocking=False)
        lock_acquired_during_cancel.append(got)
        if got:
            backend.lock.release()

    job3.child = Mock(cancel=child_cancel)
    backend.jobs[job3.id] = job3
    backend.cancel(job3.id)
    assert lock_acquired_during_cancel == [True]
