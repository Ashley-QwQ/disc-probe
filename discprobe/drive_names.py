"""The model of an optical drive, for the web page's drive list: "HL-DT-ST DVDRAM GH70N".

Asks the operating system, never the drive: Windows answers from the storage driver's own copy of the inquiry
data (a handle with no access rights, so no elevation), Linux from sysfs. Each drive is asked once while it
stays listed, so the page's polling adds nothing to a running burn or measurement.
"""

from __future__ import annotations

import ctypes
import os
import re
import struct
import sys

IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400
OPEN_EXISTING, SHARE_READ_WRITE = 3, 3


def _windows(drive: str) -> str:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = ctypes.c_void_p
    kernel32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                     ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    kernel32.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                                         ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.CreateFileW(f"\\\\.\\{drive[0]}:", 0, SHARE_READ_WRITE, None, OPEN_EXISTING, 0, None)
    if handle in (None, ctypes.c_void_p(-1).value):
        raise OSError(ctypes.get_last_error(), f"cannot open {drive}")
    try:
        query = (ctypes.c_ubyte * 12)()                  # StorageDeviceProperty, PropertyStandardQuery
        out, got = (ctypes.c_ubyte * 1024)(), ctypes.c_uint32()
        if not kernel32.DeviceIoControl(handle, IOCTL_STORAGE_QUERY_PROPERTY, query, len(query),
                                        out, len(out), ctypes.byref(got), None):
            raise OSError(ctypes.get_last_error(), f"cannot query {drive}")
    finally:
        kernel32.CloseHandle(handle)
    return parse_descriptor(bytes(out[:got.value]))


def parse_descriptor(data: bytes) -> str:
    """Vendor and product of a STORAGE_DEVICE_DESCRIPTOR (offsets of NUL-ended strings; 0 means none)."""
    def text(at):
        offset = struct.unpack_from("<I", data, at)[0] if len(data) >= at + 4 else 0
        return data[offset:].split(b"\0")[0].decode("ascii", "replace") if 0 < offset < len(data) else ""
    return f"{text(12)} {text(16)}"


def _linux(drive: str) -> str:
    folder = f"/sys/block/{os.path.basename(drive)}/device"
    words = []
    for field in ("vendor", "model"):
        with open(f"{folder}/{field}", encoding="ascii", errors="replace") as stream:
            words.append(stream.read())
    return " ".join(words)


def model(drive: str) -> str | None:
    """The drive's vendor and product, or None if the system does not say."""
    try:
        words = _windows(drive) if sys.platform == "win32" else _linux(drive)
    except (OSError, ValueError):
        return None
    return re.sub(r"\s+", " ", words).strip() or None


class DriveNames:
    """What `drive_provider` lists: each drive with its model, asked for once while it stays connected."""

    def __init__(self, ask=model):
        self._ask, self._known = ask, {}

    def __call__(self, drives) -> list[dict]:
        self._known = {d: self._known[d] if d in self._known else self._ask(d) for d in drives}
        return [dict(id=d, name=self._known[d] or d, disc=None) for d in drives]
