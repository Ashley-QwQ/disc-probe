"""Regression tests for hardware transport, MMC parser, drive lock, and EFM fixes (Branch 5)."""

from __future__ import annotations

import ctypes
import errno
import os
import sys
import threading
from types import SimpleNamespace

import numpy as np
import pytest

from discprobe import drive_lock, efm, mmc, scsi


def test_mmc_parse_toc_ignores_trailing_stale_bytes():
    # TOC Data Length = 18 -> 2 header bytes (first/last) + 2*8 track descriptors = 20 total bytes.
    # Append 200 trailing zero/stale bytes (such as from an unzeroed 2048-byte bridge buffer).
    hdr = bytes([0, 18, 1, 1])
    t1 = bytes([0, 0x14, 1, 0]) + (0).to_bytes(4, "big")
    aa = bytes([0, 0x14, 0xAA, 0]) + (20000).to_bytes(4, "big")
    stale = b"\x00\x00\x01\x00" * 50
    parsed = mmc.parse_toc(hdr + t1 + aa + stale)
    assert len(parsed["tracks"]) == 2
    assert parsed["tracks"][0]["track"] == 1
    assert parsed["tracks"][0]["data"] is True
    assert parsed["tracks"][1]["track"] == 0xAA


def test_mmc_parse_mode_page_2a_and_configuration_truncation_guards():
    # ModeSense(10) 8-byte header with bdl=0, followed by 2- or 3-byte truncated page 0x2A -> {}.
    for page in (b"\x2A\x00", b"\x2A\x1E\xFF"):
        d = bytes([0, len(page) + 6, 0, 0, 0, 0, 0, 0]) + page
        assert mmc.parse_mode_page_2a(d) == {}

    # Valid Mode Data Length bounding: extra trailing garbage ignored.
    page = bytearray(34)
    page[0] = 0x2A
    page[1] = 32
    page[2] = 0x3F
    page[3] = 0x07
    hdr = bytearray(8)
    hdr[0:2] = (6 + len(page)).to_bytes(2, "big")
    trailing = b"\xAA" * 64
    res = mmc.parse_mode_page_2a(bytes(hdr) + bytes(page) + trailing)
    assert res["read_caps"] == "0x3F"
    assert res["write_caps"] == "0x07"

    # parse_configuration must cap feature bodies at `end`.
    cfg = bytearray(20)
    cfg[0:4] = (12).to_bytes(4, "big")  # end = 16
    cfg[6:8] = (0x0011).to_bytes(2, "big")
    cfg[8:12] = bytes([0x00, 0x00, 0x01, 40])  # claims length=40 past end=16
    cfg[12:16] = bytes([0x00, 0x11, 0x01, 0x00])
    parsed_cfg = mmc.parse_configuration(bytes(cfg))
    assert parsed_cfg["features"][0]["data"] == "00110100"


def test_efm_rejects_overlapping_false_sync():
    # Symbols ending in '1' + 7 zeros can create an overlapping SYNC if '000' precedes trailing SYNC.
    tail_7z = [s for s in range(256) if f"{efm.EFM[s]:014b}".endswith("10000000")]
    assert tail_7z

    for last_sym in tail_7z:
        word = f"{efm.EFM[last_sym]:014b}"
        for dsv in (-20, 0, 20):
            for level in (-1, 1):
                state = efm.Boundary(level, dsv, word)
                merge = efm._choose(efm.SYNC, state, sync_next=True)
                assert merge == "100"
                assert efm.SYNC not in (state.tail + merge + efm.SYNC)[:-1]
                assert efm._legal(state.tail + merge + efm.SYNC)

    rng = np.random.default_rng(123)
    for last_sym in tail_7z:
        for _ in range(10):
            syms = list(rng.integers(0, 256, 32)) + [last_sym]
            levels, boundary = efm.encode_frame(syms)
            assert len(levels) == 588
            assert efm._legal(boundary.tail + efm.SYNC)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows SPTI/IMAPI test")
def test_spti_and_imapi_safety_guards_on_windows(monkeypatch):
    from discprobe import imapi, info, spti

    # SptiDevice execute guards
    dev = spti.SptiDevice.__new__(spti.SptiDevice)
    dev._handle = None
    dev._buf = None
    with pytest.raises(OSError) as e:
        dev.execute(b"\x00" * 6, 0)
    assert e.value.errno == errno.EBADF

    monkeypatch.setattr(spti, "_VirtualFree", lambda *args: 1)
    monkeypatch.setattr(spti, "_CloseHandle", lambda *args: 1)
    buf = (ctypes.c_ubyte * 64)()
    dev._handle = 1
    dev._buf = ctypes.addressof(buf)
    dev._req = spti.SPTD_WITH_SENSE()
    dev._returned = ctypes.c_ulong()
    try:
        with pytest.raises(ValueError, match="negative"):
            dev.execute(b"\x00" * 6, -1)
        with pytest.raises(ValueError, match="CDB length"):
            dev.execute(b"", 0)
    finally:
        dev._handle = None
        dev._buf = None

    # ImapiDevice execute guards
    freed = []
    com_calls = []
    monkeypatch.setattr(imapi._kernel32, "VirtualFree", lambda ptr, sz, fl: freed.append(ptr) or 1)
    monkeypatch.setattr(imapi._ole32, "CoUninitialize", lambda: com_calls.append("CoUninitialize"))
    monkeypatch.setattr(imapi, "_release", lambda ptr: com_calls.append(("Release", ptr)))

    idev = imapi.ImapiDevice.__new__(imapi.ImapiDevice)
    idev._thread_id = threading.get_ident()
    idev._io_lock = threading.RLock()
    idev._close_event = threading.Event()
    idev._closed = False
    idev._rec = None
    idev._ex = 1
    idev._buf = 12345
    idev._cdb = (ctypes.c_ubyte * 16)()
    idev._sense = (ctypes.c_ubyte * imapi.SENSE_BYTES)()
    idev._fetched = ctypes.c_ulong()
    idev._mcn_off = idev._locked = idev._com = False

    try:
        with pytest.raises(ValueError, match="negative"):
            idev.execute(b"\x00" * 6, -4)

        # Simulate timeout HRESULT -> TimeoutError -> recognised by info._timed_out
        idev._no_data = lambda *args: -0x7FF8FF87  # 0x80070079 signed
        with pytest.raises(TimeoutError) as te:
            idev.execute(b"\x00" * 6, 0)
        assert info._timed_out(te.value)

        # Simulate Win32 HRESULT -> decoded winerror
        idev._no_data = lambda *args: -0x7FF8FB4C  # 0x800704B4 -> winerror 1204
        with pytest.raises(OSError) as oe:
            idev.execute(b"\x00" * 6, 0)
        assert oe.value.errno == 1204

        # An idle device cannot be closed from another thread: the COM
        # apartment, exclusive access and the transfer buffer must be released
        # on the creating thread, so the call is refused rather than leaking.
        idev._com = True
        errors = []

        def foreign_close():
            try:
                idev.close()
            except BaseException as exc:  # pragma: no cover - asserted below
                errors.append(exc)

        t = threading.Thread(target=foreign_close)
        t.start()
        t.join()
        assert isinstance(errors[0], RuntimeError)
        assert freed == []
        assert com_calls == []
        assert not idev._close_event.is_set()

        # The creating thread closes cleanly on its own.
        idev.close()
        assert freed == [12345]
        assert ("Release", 1) in com_calls
        assert "CoUninitialize" in com_calls
    finally:
        idev._ex = None
        idev._buf = None
        idev._rec = None
        idev._com = False


@pytest.mark.skipif(sys.platform != "win32", reason="Windows SPTI/IMAPI test")
def test_spti_virtualalloc_failure_closes_handle_once(monkeypatch):
    from discprobe import spti

    closed = []
    monkeypatch.setattr(spti, "_CreateFileW", lambda *args: 111)
    monkeypatch.setattr(spti, "_VirtualAlloc", lambda *args: 0)
    monkeypatch.setattr(spti, "_CloseHandle", lambda handle: closed.append(handle) or 1)
    with pytest.raises(MemoryError):
        spti.SptiDevice("E:")
    import gc
    gc.collect()
    assert closed == [111]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows SPTI/IMAPI test")
def test_imapi_foreign_close_runs_after_inflight_io(monkeypatch):
    from discprobe import imapi

    freed = []
    com_calls = []
    monkeypatch.setattr(imapi._kernel32, "VirtualFree", lambda ptr, sz, fl: freed.append(ptr) or 1)
    monkeypatch.setattr(imapi._ole32, "CoUninitialize", lambda: com_calls.append("CoUninitialize"))
    monkeypatch.setattr(imapi, "_release", lambda ptr: com_calls.append(("Release", ptr)))

    idev = imapi.ImapiDevice.__new__(imapi.ImapiDevice)
    idev._io_lock = threading.RLock()
    idev._close_event = threading.Event()
    idev._closed = False
    idev._rec = None
    idev._ex = 1
    idev._buf = 12345
    idev._cdb = (ctypes.c_ubyte * 16)()
    idev._sense = (ctypes.c_ubyte * imapi.SENSE_BYTES)()
    idev._fetched = ctypes.c_ulong()
    idev._mcn_off = idev._locked = idev._com = False

    started, release = threading.Event(), threading.Event()
    errors = []

    def slow_command(*args):
        started.set()
        assert release.wait(2)
        idev._fetched.value = 0
        return 0

    idev._no_data = slow_command

    def run():
        idev._thread_id = threading.get_ident()
        try:
            idev.execute(b"\x00" * 6, 0)
        except BaseException as exc:
            errors.append(exc)

    worker = threading.Thread(target=run)
    worker.start()
    try:
        assert started.wait(2)
        idev.close()  # caller is not the creating thread
        assert freed == []
        release.set()
        worker.join(2)
    finally:
        release.set()
        worker.join(2)

    assert not errors
    assert freed == [12345]
    assert idev._closed


@pytest.mark.skipif(sys.platform == "win32", reason="Linux SG_IO test")
def test_sg_symlink_eintr_and_sense_on_linux(monkeypatch):
    from discprobe import sg

    opened = []

    def fake_open(path, flags):
        opened.append(path)
        if path == "/dev/cdrom":
            raise OSError(errno.EBUSY, "Device or resource busy")
        return 99

    monkeypatch.setattr(sg.os, "open", fake_open)
    monkeypatch.setattr(sg.os, "close", lambda fd: None)
    monkeypatch.setattr(sg.os.path, "realpath", lambda p: "/dev/sr0" if p == "/dev/cdrom" else p)
    monkeypatch.setattr(sg, "_sg_for_sr", lambda p: "/dev/sg2" if p == "/dev/sr0" else None)

    dev = sg.SgDevice("/dev/cdrom")
    assert opened == ["/dev/cdrom", "/dev/sg2"]
    assert dev.path == "/dev/sg2"

    # An interrupted SG_IO must reach the caller instead of silently reissuing
    # the command with a fresh timeout and duration measurement.
    calls = {"n": 0}

    def fake_ioctl(fd, req, hdr_ptr):
        calls["n"] += 1
        if calls["n"] == 1:
            ctypes.set_errno(errno.EINTR)
            return -1
        # GOOD status, no sense bytes
        dev._hdr.status = 0
        dev._hdr.driver_status = 0
        dev._hdr.sb_len_wr = 0
        dev._hdr.resid = 0
        return 0

    monkeypatch.setattr(sg._libc, "ioctl", fake_ioctl)
    with pytest.raises(OSError) as ie:
        dev.execute(b"\x00" * 6, 0)
    assert ie.value.errno == errno.EINTR
    assert calls["n"] == 1

    res = dev.execute(b"\x00" * 6, 0)
    assert calls["n"] == 2
    assert res.status == 0
    assert res.ok

    # Sense bytes with GOOD status still reach the caller as CHECK CONDITION,
    # the same as SPTI reports it (kept from 3257e6ec).
    def sense_ioctl(fd, req, hdr_ptr):
        dev._sense[0] = 0x70
        dev._sense[2] = 0x00
        dev._hdr.status = 0
        dev._hdr.driver_status = 0
        dev._hdr.sb_len_wr = 18
        dev._hdr.resid = 0
        return 0

    monkeypatch.setattr(sg._libc, "ioctl", sense_ioctl)
    res = dev.execute(b"\x00" * 6, 0)
    assert res.status == 0x02
    assert not res.ok

    with pytest.raises(ValueError, match="negative"):
        dev.execute(b"\x00" * 6, -1)

    dev.close()
    with pytest.raises(OSError) as ce:
        dev.execute(b"\x00" * 6, 0)
    assert ce.value.errno == errno.EBADF


@pytest.mark.skipif(sys.platform == "win32", reason="Linux SG_IO test")
def test_sg_close_clears_fd_before_os_close_on_interrupt(monkeypatch):
    from discprobe import sg

    calls = []

    def interrupted_close(fd):
        calls.append(fd)
        raise OSError(errno.EINTR, "close interrupted")

    monkeypatch.setattr(sg.os, "close", interrupted_close)
    dev = object.__new__(sg.SgDevice)
    dev._fd = 123
    with pytest.raises(OSError) as exc:
        dev.close()
    assert exc.value.errno == errno.EINTR
    # The descriptor is cleared before os.close, so a later close (from
    # __del__ or an explicit retry) can never close the same fd twice.
    assert dev._fd is None
    dev.close()
    assert calls == [123]
