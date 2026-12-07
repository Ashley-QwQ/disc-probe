"""Windows frame tweaks for the desktop window: square corners and a fixed aspect ratio."""
import os
import sys

RATIO = 16 / 9              # client area width : height; the desk scenes are drawn at 2560x1440
MIN_CLIENT_W = 960          # at 96 dpi; scaled by the window's dpi

WM_SIZING = 0x0214
LEFT, RIGHT, TOP, TOPLEFT, TOPRIGHT, BOTTOM, BOTTOMLEFT, BOTTOMRIGHT = range(1, 9)


def fit_aspect(rect, edge, frame, ratio=RATIO, min_w=0):
    """Return (left, top, right, bottom) so the client area keeps `ratio`.

    `rect` is the proposed window rectangle, `frame` the (width, height) the
    border and caption add, and `edge` the WMSZ_* edge being dragged. The
    edges opposite the dragged one stay put.
    """
    left, top, right, bottom = rect
    fw, fh = frame
    cw, ch = right - left - fw, bottom - top - fh
    if edge in (TOP, BOTTOM):
        cw = ch * ratio
    elif edge in (LEFT, RIGHT) or cw >= ch * ratio:
        ch = cw / ratio
    else:
        cw = ch * ratio
    if cw < min_w:
        cw, ch = min_w, min_w / ratio
    w, h = round(cw) + fw, round(ch) + fh
    if edge in (LEFT, TOPLEFT, BOTTOMLEFT):
        left = right - w
    else:
        right = left + w
    if edge in (TOP, TOPLEFT, TOPRIGHT):
        top = bottom - h
    else:
        bottom = top + h
    return left, top, right, bottom


def place_in(rect, frame, work, ratio=RATIO):
    """Shrink (keeping the client ratio) and shift `rect` to fit the monitor work area."""
    left, top, right, bottom = rect
    wl, wt_, wr, wb = work
    fw, fh = frame
    cw = min(right - left - fw, wr - wl - fw, (wb - wt_ - fh) * ratio)
    w, h = round(cw) + fw, round(cw / ratio) + fh
    left = min(max(left, wl), wr - w)
    top = min(max(top, wt_), wb - h)
    return left, top, left + w, top + h


_keep = []  # The window procedure must outlive the window.


def _own_window(ctypes, user32, wt):
    """The visible top-level window this process created (pywebview's form)."""
    pid, found = os.getpid(), []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def visit(hwnd, _):
        owner = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd) and not user32.GetWindow(hwnd, 4):
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(visit, 0)
    return found[0] if found else None


def apply(hwnd=None):
    """Square the corners and lock the client aspect ratio. Never raises."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes as wt
        user32 = ctypes.windll.user32
        user32.SetWindowLongPtrW.restype = ctypes.c_void_p
        user32.SetWindowLongPtrW.argtypes = (wt.HWND, ctypes.c_int, ctypes.c_void_p)
        user32.CallWindowProcW.restype = ctypes.c_ssize_t
        user32.CallWindowProcW.argtypes = (ctypes.c_void_p, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
        user32.DefWindowProcW.restype = ctypes.c_ssize_t
        user32.MonitorFromWindow.restype = ctypes.c_void_p
        user32.MonitorFromWindow.argtypes = (wt.HWND, wt.DWORD)
        user32.GetMonitorInfoW.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
        user32.DefWindowProcW.argtypes = (wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
        hwnd = hwnd or _own_window(ctypes, user32, wt)
        if not hwnd:
            return False
        # DWMWA_WINDOW_CORNER_PREFERENCE = DWMWCP_DONOTROUND; ignored before Windows 11.
        corner = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wt.HWND(hwnd), 33, ctypes.byref(corner), 4)

        def frame():
            outer, inner = wt.RECT(), wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(outer))
            user32.GetClientRect(hwnd, ctypes.byref(inner))
            return (outer.right - outer.left - inner.right, outer.bottom - outer.top - inner.bottom)

        proc_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

        @proc_type
        def proc(h, msg, wparam, lparam):
            if msg == WM_SIZING:
                try:
                    r = wt.RECT.from_address(lparam)
                    dpi = user32.GetDpiForWindow(h) or 96
                    r.left, r.top, r.right, r.bottom = fit_aspect(
                        (r.left, r.top, r.right, r.bottom), wparam, frame(),
                        min_w=MIN_CLIENT_W * dpi / 96)
                    return 1
                except Exception:
                    pass
            if previous[0] is None:
                return user32.DefWindowProcW(h, msg, wparam, lparam)
            return user32.CallWindowProcW(previous[0], h, msg, wparam, lparam)

        previous = [None]
        _keep.append(proc)
        previous[0] = user32.SetWindowLongPtrW(hwnd, -4, ctypes.cast(proc, ctypes.c_void_p))
        if not user32.IsZoomed(hwnd):
            # Snap the opening size so the client area already has the locked ratio.
            r = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            fw, fh = frame()
            info = (ctypes.c_ulong * 10)(40)  # MONITORINFO: cbSize, rcMonitor, rcWork, dwFlags
            user32.GetMonitorInfoW(user32.MonitorFromWindow(hwnd, 2), ctypes.byref(info))
            work = [ctypes.c_long(v).value for v in info[5:9]]
            left, top, right, bottom = place_in(
                fit_aspect((r.left, r.top, r.right, r.bottom), RIGHT, (fw, fh)), (fw, fh), work)
            user32.SetWindowPos(hwnd, None, left, top, right - left, bottom - top, 0x4 | 0x10)
        return bool(previous[0])
    except Exception:
        return False
