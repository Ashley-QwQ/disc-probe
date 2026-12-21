"""A pass-through call the driver never finishes is cancelled by io_watchdog (DomeraWind, UJ272 on USB).

No drive is opened: DeviceIoControl and the IMAPI2 command are replaced by calls that block until
cancelled, or for good. The pipe tests use the real CancelIoEx / CancelSynchronousIo on a real
synchronous handle, so the cancel path itself runs against the kernel.
"""

from __future__ import annotations

import ctypes
import subprocess
import sys
import textwrap
import threading
import time
from ctypes import wintypes
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows SPTI/IMAPI watchdog")

ERROR_OPERATION_ABORTED = 995
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def fast(monkeypatch):
    from discprobe import io_watchdog
    monkeypatch.setattr(io_watchdog, "GRACE_S", 0.2)
    monkeypatch.setattr(io_watchdog, "STUCK_S", 0.6)
    monkeypatch.setattr(io_watchdog, "POLL_S", 0.05)
    return io_watchdog


def _spti_device(monkeypatch, freed, closed, handle=123):
    from discprobe import io_watchdog, spti
    monkeypatch.setattr(spti, "_VirtualFree", lambda ptr, size, flags: freed.append(ptr) or 1)
    monkeypatch.setattr(spti, "_CloseHandle", lambda h: closed.append(h) or 1)
    dev = object.__new__(spti.SptiDevice)
    dev.name = "Q:"
    buf = ctypes.create_string_buffer(spti.BUFFER_BYTES)
    dev._keep = buf
    dev._handle, dev._buf = handle, ctypes.addressof(buf)
    dev._req = spti.SPTD_WITH_SENSE()
    dev._returned = wintypes.DWORD()
    dev._watch = io_watchdog.CommandWatch(handle)
    io_watchdog.watchdog.register(dev._watch)
    return dev


def _blocking_ioctl(release, entered):
    def ioctl(*args):
        entered.set()
        release.wait(30)
        ctypes.set_last_error(ERROR_OPERATION_ABORTED)
        return False
    return ioctl


def test_hung_spti_call_is_cancelled_with_cancel_io_ex(monkeypatch, fast):
    from discprobe import info, mmc, spti
    freed, closed, cancels = [], [], []
    release, entered = threading.Event(), threading.Event()
    dev = _spti_device(monkeypatch, freed, closed)
    monkeypatch.setattr(spti, "_DeviceIoControl", _blocking_ioctl(release, entered))
    monkeypatch.setattr(fast, "_CancelIoEx", lambda h, ov: cancels.append(h) or release.set() or 1)
    start = time.monotonic()
    with pytest.raises(TimeoutError) as exc:
        dev.execute(mmc.read_capacity(), 8, timeout_s=1)
    took = time.monotonic() - start
    assert 1.2 <= took < 5, took
    assert cancels == [123]
    assert isinstance(exc.value, fast.CommandTimeout)
    assert exc.value.errno == fast.ERROR_TIMEOUT and info._timed_out(exc.value)
    text = str(exc.value)
    assert "READ CAPACITY" in text and "USB" in text and "重新插拔" in text and "unplug" in text
    assert dev._watch.deadline == 0.0
    dev.close()
    assert len(freed) == 1 and closed == [123]
    assert dev._watch not in fast.watchdog._watches


def test_cancel_falls_back_to_the_calling_thread(monkeypatch, fast):
    from discprobe import mmc, spti
    freed, closed, opened = [], [], []
    release, entered = threading.Event(), threading.Event()
    dev = _spti_device(monkeypatch, freed, closed)
    monkeypatch.setattr(spti, "_DeviceIoControl", _blocking_ioctl(release, entered))
    monkeypatch.setattr(fast, "_CancelIoEx", lambda h, ov: 0)        # ERROR_NOT_FOUND
    monkeypatch.setattr(fast, "_OpenThread", lambda access, inherit, tid: opened.append(tid) or 77)
    monkeypatch.setattr(fast, "_CancelSynchronousIo", lambda h: release.set() or 1)
    monkeypatch.setattr(fast, "_CloseHandle", lambda h: 1)
    with pytest.raises(fast.CommandTimeout):
        dev.execute(mmc.inquiry(), 36, timeout_s=1)
    assert opened == [threading.get_native_id()]
    dev.close()
    assert len(freed) == 1


def test_call_that_ignores_cancel_is_reported_and_close_waits_for_it(monkeypatch, fast):
    """The buffer and handle stay alive while the call is in the driver; the calling thread frees them."""
    from discprobe import mmc, spti
    freed, closed, stuck = [], [], []
    release, entered = threading.Event(), threading.Event()
    dev = _spti_device(monkeypatch, freed, closed)
    monkeypatch.setattr(spti, "_DeviceIoControl", _blocking_ioctl(release, entered))
    monkeypatch.setattr(fast, "_CancelIoEx", lambda h, ov: 0)
    monkeypatch.setattr(fast, "_OpenThread", lambda *a: 0)
    reported = threading.Event()
    monkeypatch.setattr(fast, "on_stuck", lambda w: stuck.append((w.name, w.tid)) or reported.set())
    errors, tids = [], []

    def worker():
        tids.append(threading.get_native_id())
        try:
            dev.execute(mmc.read_capacity(), 8, timeout_s=1)
        except BaseException as e:
            errors.append(e)

    t = threading.Thread(target=worker)
    t.start()
    try:
        assert entered.wait(5)
        assert reported.wait(6), "the watchdog did not report a call that ignored the cancel"
        assert stuck == [("READ CAPACITY", tids[0])]
        dev.close()                       # another thread, call still in the driver
        assert freed == [] and closed == []
        assert dev._close_pending
    finally:
        release.set()                     # the driver finally lets go
        t.join(5)
    assert not t.is_alive()
    assert len(errors) == 1 and isinstance(errors[0], TimeoutError)
    assert len(freed) == 1 and closed == [123]
    assert not dev._close_pending and dev._buf is None


def test_unwatched_path_returns_the_same_result(monkeypatch, fast):
    """No timeout: identical ScsiResult, and the watch is idle again afterwards."""
    from discprobe import mmc, spti
    freed, closed, calls = [], [], []
    dev = _spti_device(monkeypatch, freed, closed)
    payload = bytes(range(8))

    def ioctl(handle, code, inp, insize, out, outsize, returned, overlapped):
        calls.append(dev._watch.deadline)
        ctypes.memmove(dev._buf, payload, len(payload))
        return True

    monkeypatch.setattr(spti, "_DeviceIoControl", ioctl)
    ticks = iter([1000, 2500, 3000, 4700])
    monkeypatch.setattr(spti.time, "perf_counter_ns", lambda: next(ticks))
    r1 = dev.execute(mmc.read_capacity(), 8, timeout_s=7)
    r2 = dev.execute(mmc.read_capacity(), 8, timeout_s=7)
    assert (r1.status, r1.data, r1.sense, r1.t_start_ns, r1.t_end_ns) == (0, payload, None, 1000, 2500)
    assert (r2.t_start_ns, r2.t_end_ns) == (3000, 4700)
    assert all(d > time.monotonic() + 7 for d in calls)    # armed with timeout + grace during the call
    assert dev._watch.deadline == 0.0 and not dev._watch.fired
    dev.close()


def test_python_error_in_the_call_disarms(monkeypatch, fast):
    from discprobe import mmc, spti
    dev = _spti_device(monkeypatch, [], [])

    def broken(*args):
        raise ctypes.ArgumentError("bad")

    monkeypatch.setattr(spti, "_DeviceIoControl", broken)
    with pytest.raises(ctypes.ArgumentError):
        dev.execute(mmc.inquiry(), 36, timeout_s=1)
    assert dev._watch.deadline == 0.0
    dev.close()


def test_late_cancel_never_reaches_the_next_command(fast):
    """check() only cancels the call armed with the deadline it saw."""
    from discprobe import io_watchdog
    watch = io_watchdog.CommandWatch(5)
    hits = []
    old = io_watchdog._CancelIoEx
    try:
        io_watchdog._CancelIoEx = lambda h, ov: hits.append(h) or 1
        watch.deadline = 0.0
        io_watchdog.check(watch, time.monotonic() + 100)
        watch.deadline = time.monotonic() + 50
        io_watchdog.check(watch, time.monotonic())            # not due yet
        assert not hits and not watch.fired
        assert not io_watchdog.cancel(watch, watch.deadline - 1)  # a deadline of an earlier call
        assert not hits
        io_watchdog.check(watch, watch.deadline + 0.01)
        assert hits == [5] and watch.fired
    finally:
        io_watchdog._CancelIoEx = old


def test_hung_imapi_call_is_cancelled(monkeypatch, fast):
    from discprobe import imapi, mmc
    monkeypatch.setattr(imapi._kernel32, "VirtualFree", lambda ptr, sz, fl: 1)
    monkeypatch.setattr(imapi._ole32, "CoUninitialize", lambda: None)
    monkeypatch.setattr(imapi, "_release", lambda ptr: None)
    idev = imapi.ImapiDevice.__new__(imapi.ImapiDevice)
    idev._thread_id = threading.get_ident()
    idev._io_lock = threading.RLock()
    idev._close_event = threading.Event()
    idev._closed = False
    idev._rec = None
    idev._ex, idev._buf = 1, 12345
    idev._cdb = (ctypes.c_ubyte * 16)()
    idev._sense = (ctypes.c_ubyte * imapi.SENSE_BYTES)()
    idev._fetched = ctypes.c_ulong()
    idev._mcn_off = idev._locked = idev._com = False
    idev._watch = fast.CommandWatch()
    fast.watchdog.register(idev._watch)
    release = threading.Event()

    def hung(*args):
        release.wait(30)
        return 0x800703E3 - (1 << 32)              # HRESULT_FROM_WIN32(ERROR_OPERATION_ABORTED)

    idev._no_data = hung
    monkeypatch.setattr(fast, "_CancelIoEx", lambda *a: pytest.fail("IMAPI has no handle of ours"))
    monkeypatch.setattr(fast, "_OpenThread", lambda access, inherit, tid: 88)
    monkeypatch.setattr(fast, "_CancelSynchronousIo", lambda h: release.set() or 1)
    monkeypatch.setattr(fast, "_CloseHandle", lambda h: 1)
    try:
        with pytest.raises(fast.CommandTimeout, match="TEST UNIT READY"):
            idev.execute(mmc.test_unit_ready(), 0, timeout_s=1)
    finally:
        idev.close()
    assert idev._closed and idev._watch not in fast.watchdog._watches


# --- the real kernel calls, on a synchronous pipe instead of a drive ---------------------------------

def _blocked_pipe_read(arm):
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreatePipe.argtypes = [ctypes.POINTER(wintypes.HANDLE), ctypes.POINTER(wintypes.HANDLE), ctypes.c_void_p,
                               wintypes.DWORD]
    k32.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                             ctypes.c_void_p]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    rd, wr = wintypes.HANDLE(), wintypes.HANDLE()
    assert k32.CreatePipe(ctypes.byref(rd), ctypes.byref(wr), None, 0)
    out = {}

    def reader():
        buf, n = ctypes.create_string_buffer(1), wintypes.DWORD()
        arm(rd.value, threading.get_native_id())
        ok = k32.ReadFile(rd, buf, 1, ctypes.byref(n), None)      # blocks: nothing is ever written
        out["ok"], out["err"] = ok, ctypes.get_last_error()

    t = threading.Thread(target=reader, daemon=True)
    t.start()
    return t, out, (k32, rd, wr)


@pytest.mark.parametrize("by_handle", [True, False])
def test_real_cancel_unblocks_a_synchronous_read(by_handle):
    from discprobe import io_watchdog
    watch = io_watchdog.CommandWatch()

    def arm(handle, tid):
        watch.handle = handle if by_handle else None
        watch.tid = tid
        watch.deadline = 1.0

    t, out, (k32, rd, wr) = _blocked_pipe_read(arm)
    try:
        time.sleep(0.3)
        assert t.is_alive(), "ReadFile returned without data"
        io_watchdog.check(watch, 2.0)
        t.join(5)
        assert not t.is_alive(), "the cancel did not unblock ReadFile"
        assert watch.fired and not out["ok"] and out["err"] == ERROR_OPERATION_ABORTED
    finally:
        k32.CloseHandle(wr)
        t.join(5)
        k32.CloseHandle(rd)


# --- process level ---------------------------------------------------------------------------------

def test_release_held_frees_the_drive_lock_from_another_thread(tmp_path, monkeypatch):
    from discprobe import drive_lock
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    holding, done = threading.Event(), threading.Event()

    def owner():
        with drive_lock.drive_operation("Q:", "geo"):
            holding.set()
            done.wait(10)

    t = threading.Thread(target=owner)
    t.start()
    try:
        assert holding.wait(5)
        with pytest.raises(drive_lock.DriveBusy):
            drive_lock.require_available("Q:")
        drive_lock.release_held()
        drive_lock.require_available("Q:")            # free now, while the owner still runs
    finally:
        done.set()
        t.join(5)


def test_stuck_main_thread_exits_and_releases_the_lock(tmp_path):
    """The process DomeraWind could not end: the main thread never returns from the call."""
    script = tmp_path / "stuck.py"
    marker = tmp_path / "lock-free"
    script.write_text(textwrap.dedent(f"""
        import ctypes, os, sys, threading
        sys.path.insert(0, {str(ROOT)!r})
        os.environ["LOCALAPPDATA"] = {str(tmp_path)!r}
        from ctypes import wintypes
        from discprobe import drive_lock, io_watchdog, mmc, spti
        io_watchdog.GRACE_S, io_watchdog.STUCK_S, io_watchdog.POLL_S = 0.2, 0.5, 0.05
        io_watchdog._CancelIoEx = lambda h, ov: 0          # the driver ignores the cancel
        io_watchdog._OpenThread = lambda *a: 0
        real_exit = os._exit

        def check_then_exit(code):
            # Runs after release_held(): another thread must get the drive now.
            def probe():
                try:
                    drive_lock.require_available("Q:")
                    open({str(marker)!r}, "w").close()
                except Exception as e:
                    print("still locked", e, file=sys.stderr)
            t = threading.Thread(target=probe); t.start(); t.join(5)
            real_exit(code)
        os._exit = check_then_exit
        spti._VirtualFree = lambda *a: 1
        spti._CloseHandle = lambda *a: 1
        spti._DeviceIoControl = lambda *a: threading.Event().wait()   # never returns
        dev = object.__new__(spti.SptiDevice)
        buf = ctypes.create_string_buffer(spti.BUFFER_BYTES)
        dev._handle, dev._buf = 1, ctypes.addressof(buf)
        dev._req, dev._returned = spti.SPTD_WITH_SENSE(), wintypes.DWORD()
        dev._watch = io_watchdog.CommandWatch(1)
        io_watchdog.watchdog.register(dev._watch)
        with drive_lock.drive_operation("Q:", "geo"):
            dev.execute(mmc.read_capacity(), 8, timeout_s=1)
        print("returned", file=sys.stderr)
    """), encoding="utf-8")
    start = time.monotonic()
    done = subprocess.run([sys.executable, "-X", "utf8", str(script)], capture_output=True, timeout=60,
                          encoding="utf-8", errors="replace")
    took = time.monotonic() - start
    assert done.returncode == 74, done.stderr
    assert "returned" not in done.stderr
    assert "READ CAPACITY" in done.stderr and "卡住" in done.stderr and "is stuck" in done.stderr
    assert marker.exists(), done.stderr
    assert took < 30
