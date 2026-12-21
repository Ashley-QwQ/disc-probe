"""Cancel a Windows pass-through call that the driver never completes.

SPTI hands the drive a TimeOutValue, and IMAPI2 a timeout of its own, but enforcing
them is the storage driver's job. Some USB bridges and their drivers never do: the
DeviceIoControl call then never returns, and the process can neither finish nor be
interrupted (Ctrl+C is only seen when the call returns).

The command path stays synchronous. Before taking t0, execute() writes a deadline into
the device's CommandWatch (plain attribute stores, no system call and no lock), and
clears it after t1. Nothing new runs between the timestamps and the call. One daemon
thread looks at the open watches once per POLL_S, while no command needs it. When a
deadline passes it cancels the call from that thread:

- CancelIoEx(handle, NULL), for SPTI, whose handle DP owns. It also reaches synchronous
  I/O, because the kernel looks for the file object in every thread of the process;
- CancelSynchronousIo(thread), when that found nothing, and always for IMAPI2, whose
  handle is inside imapi2.dll but whose DeviceIoControl runs on our calling thread.

The cancel calls hold the GIL. The calling thread needs the GIL to leave the call and
reach the next command, so a deadline that is still set while the watchdog holds the
GIL can only belong to the call in progress: a late cancel never hits the next command.

If the driver honours the cancel, the call returns with ERROR_OPERATION_ABORTED and
execute() raises CommandTimeout. If it does not honour it either, the call may never
return. After STUCK_S the watchdog reports that, and when the stuck thread is the main
thread (nobody else can) it releases the drive locks and ends the process.
"""

from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
from ctypes import wintypes

GRACE_S = 10.0         # past the command's own timeout before DP cancels the call
STUCK_S = 20.0         # after the cancel, before DP gives up on the call
POLL_S = 1.0           # how often the watchdog thread looks
ERROR_TIMEOUT = 1460   # winerror; info._timed_out treats it as a stuck drive
EXIT_STUCK = 74        # EX_IOERR
THREAD_TERMINATE = 0x0001

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


def _gil_held(name: str, restype, *argtypes):
    """A kernel32 function that keeps the GIL during the call (stdcall, last error kept)."""
    class _Proto(ctypes._CFuncPtr):
        _flags_ = ctypes._FUNCFLAG_STDCALL | ctypes._FUNCFLAG_PYTHONAPI | ctypes._FUNCFLAG_USE_LASTERROR
        _restype_ = restype
        _argtypes_ = argtypes
    return _Proto((name, _kernel32))


_CancelIoEx = _gil_held("CancelIoEx", wintypes.BOOL, wintypes.HANDLE, ctypes.c_void_p)
_CancelSynchronousIo = _gil_held("CancelSynchronousIo", wintypes.BOOL, wintypes.HANDLE)
_OpenThread = _gil_held("OpenThread", wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
_CloseHandle = _gil_held("CloseHandle", wintypes.BOOL, wintypes.HANDLE)


class CommandWatch:
    """The state of one device's command in flight. execute() sets `deadline` last when it
    arms and clears it first after the call; the other slots are only read while it is set."""

    __slots__ = ("deadline", "tid", "name", "timeout_s", "handle", "fired", "fired_at", "stuck",
                 "__weakref__")

    def __init__(self, handle=None):
        self.deadline = 0.0      # time.monotonic() after which the call is cancelled; 0: idle
        self.tid = 0             # native id of the calling thread
        self.name = ""           # command name, for messages
        self.timeout_s = 0
        self.handle = handle     # device handle for CancelIoEx, or None
        self.fired = False       # the watchdog cancelled the current call
        self.fired_at = 0.0
        self.stuck = False       # the cancel did not take within STUCK_S


# Devices built without __init__ (tests) arm this one, which no watchdog watches.
UNWATCHED = CommandWatch()


def _zh_en(name: str, seconds) -> tuple[str, str]:
    return (f"光驱在 {seconds:g} 秒内没有完成 {name}", f"The drive did not finish {name} within {seconds:g}s")


def timeout_message(name: str, timeout_s) -> str:
    zh, en = _zh_en(name, timeout_s + GRACE_S)
    return (f"{zh}，DP 已取消这条命令。光驱或 USB 转接盒没有响应：请重新插拔光驱、换一个 USB 口，或重启电脑后再试。 / "
            f"{en}; DP cancelled the command. The drive or its USB adapter is not responding: unplug and "
            "reconnect the drive, try another USB port, or restart the computer, then try again.")


def stuck_message(name: str, timeout_s) -> str:
    zh, en = _zh_en(name, timeout_s + GRACE_S + STUCK_S)
    return (f"{zh}，取消也没有生效：光驱或 USB 转接盒卡住了。DP 会释放光驱锁并退出；请重新插拔光驱、换一个 USB 口，"
            "或重启电脑后再试。如果这个窗口仍然关不掉，重启电脑即可。 / "
            f"{en}, and cancelling it did not work: the drive or its USB adapter is stuck. DP releases the "
            "drive lock and exits. Unplug and reconnect the drive, try another USB port, or restart the "
            "computer, then try again. If this window still does not close, restarting the computer clears it.")


class CommandTimeout(TimeoutError):
    """The watchdog cancelled a call the driver did not finish in time."""

    def __init__(self, name: str, timeout_s):
        super().__init__(ERROR_TIMEOUT, timeout_message(name, timeout_s))


def cancel(watch: CommandWatch, deadline: float) -> bool:
    """Cancel the call armed with `deadline`, if it is still the one in flight. Holds the GIL throughout."""
    if watch.deadline != deadline or not deadline:
        return False
    if watch.handle and _CancelIoEx(watch.handle, None):
        return True
    thread = _OpenThread(THREAD_TERMINATE, False, watch.tid) if watch.tid else None
    if not thread:
        return False
    try:
        return bool(_CancelSynchronousIo(thread))
    finally:
        _CloseHandle(thread)


def report_stuck(watch: CommandWatch) -> None:
    """Default for a call that ignored the cancel too. Replaceable (tests, embedding)."""
    try:
        sys.stderr.write("\n" + stuck_message(watch.name, watch.timeout_s) + "\n")
        sys.stderr.flush()
    except Exception:
        pass
    if watch.tid != threading.main_thread().native_id:
        return  # the main thread is free: its own timeouts and exit path still work
    # The main thread is inside the driver and will not run Python again. Without this
    # the process would wait there for good, holding the drive lock.
    try:
        from . import drive_lock
        drive_lock.release_held()
    except Exception:
        pass
    os._exit(EXIT_STUCK)


on_stuck = report_stuck


def check(watch: CommandWatch, now: float) -> None:
    """One look at one watch (the watchdog thread calls this; tests call it directly)."""
    deadline = watch.deadline
    if not deadline or now < deadline:
        return
    if not watch.fired:
        watch.fired = True
        watch.fired_at = now
        cancel(watch, deadline)
    elif not watch.stuck and now >= watch.fired_at + STUCK_S:
        if cancel(watch, deadline):
            return  # it took this time; give it another STUCK_S
        if watch.deadline == deadline:
            watch.stuck = True
            on_stuck(watch)


class _Watchdog:
    def __init__(self):
        self._lock = threading.Lock()
        self._watches: set[CommandWatch] = set()
        self._thread: threading.Thread | None = None

    def register(self, watch: CommandWatch) -> None:
        with self._lock:
            self._watches.add(watch)
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="discprobe-io-watchdog", daemon=True)
                self._thread.start()

    def unregister(self, watch: CommandWatch) -> None:
        with self._lock:
            self._watches.discard(watch)

    def _run(self) -> None:
        while True:
            time.sleep(POLL_S)
            with self._lock:
                if not self._watches:
                    self._thread = None
                    return
                watches = list(self._watches)
            now = time.monotonic()
            for watch in watches:
                try:
                    check(watch, now)
                except Exception:
                    pass


watchdog = _Watchdog()
