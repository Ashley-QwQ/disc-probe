"""Desktop window for the existing, independently owned web service."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from . import native_frame, web_instance
from .drive_lock import user_state

BACKENDS = {
    "win32": ("edgechromium", "edgechromium", "请检查 WebView2 Runtime 和 .NET Framework 4.6.2+"),
    "darwin": ("cocoa", "wkwebview", "请安装 pywebview 及 PyObjC"),
    "linux": ("gtk", "gtkwebkit2", "请安装 pywebview、python3-gi、python3-gi-cairo、gir1.2-gtk-3.0 和 gir1.2-webkit2-4.1"),
}


def service(config):
    path = web_instance._path()
    existing = web_instance._existing(path)
    if existing is not None:
        return existing
    argv = [sys.executable, "-X", "utf8", "-B", "-m", "discprobe", "webui",
            "--gui", config["gui"], "--media", config["media"], "--out", config["out"],
            "--port", str(config["port"])]
    if config["mode"] == "local-only":
        argv.append("--local-only")
    if config["no_drives"]:
        argv.append("--no-drives")
    for name in ("texlib", "table", "materials"):
        if config[name]:
            argv.extend(("--" + name, config[name]))
    options = ({"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
               if os.name == "nt" else {"start_new_session": True})
    # webui owns the startup lock, including races with simultaneous CLI launches.
    with tempfile.TemporaryFile() as errors:
        child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=errors, **options)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if record := web_instance._existing(path):
                return record
            if child.poll() is not None:
                if record := web_instance._existing(path):
                    return record
                errors.seek(0)
                raise SystemExit("本地服务启动失败。 / Service startup failed. " +
                                 errors.read(4096).decode("utf-8", "replace"))
            time.sleep(.1)
    raise SystemExit("等待本地服务超时。 / Service did not become ready. Run discprobe webui status.")


def show_window(record, url):
    import webview

    gui, renderer, _ = BACKENDS[sys.platform]
    if sys.platform == "linux" and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise RuntimeError("没有图形会话 / no graphical display")
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DiscProbe.Desktop")
    brand = Path(__file__).parent / "web" / "brand" / "probe"
    webview.settings["ALLOW_DOWNLOADS"] = True  # Save projects and templates via the normal GUI.
    webview.settings["ALLOW_FILE_URLS"] = False
    icon = brand / ("disc-probe.ico" if sys.platform == "win32" else "disc-probe-256.png")
    workspace = record.get("config", {}).get("root", str(Path.cwd()))
    profile = user_state() / "desktop" / hashlib.sha256(os.fsencode(workspace)).hexdigest()[:20]
    window = webview.create_window("disc-probe", url + "&desktop=1", width=1200, height=820,
                                   min_size=(390, 480))
    failure = []

    def check_renderer(actual):
        if actual != renderer:
            failure.append(f"{renderer} 不可用 / unavailable")
            return False

    def check_loaded():
        # WebView2 can report an async initialization failure after creating the form.
        if not window.events.loaded.wait(30) and not window.events.closed.is_set():
            failure.append(f"{renderer} 启动超时 / startup timed out")
            window.destroy()

    def closing():
        if failure:
            return
        try:
            code, status = web_instance._request(record, "/api/status", timeout=1)
        except (OSError, ValueError, http.client.HTTPException):
            return
        if code == 200 and status.get("tasks"):
            return window.create_confirmation_dialog("disc-probe",
                "任务会继续。再开 discprobe app 即可查看进度。现在关闭窗口？\n"
                "Tasks will continue. Reopen discprobe app to check progress. Close the window?")

    def shown():
        native_frame.apply()  # Windows: square corners, 1200:820 client area.

    window.events.initialized += check_renderer
    window.events.shown += shown
    window.events.closing += closing
    webview.start(check_loaded, gui=gui, private_mode=False, storage_path=str(profile), icon=str(icon))
    if failure:
        raise RuntimeError(failure[0])


def launch(config):
    record = service(config)
    if changed := web_instance._conflicts(record, config):
        print("沿用已启动服务的设置 / Using running service settings: " + ", ".join(changed), file=sys.stderr)
    url = web_instance._url(record["port"], record["token"])
    print(url, flush=True)
    print("关窗后任务继续。重新运行 discprobe app 或打开上面的地址即可回来。 / "
          "Tasks continue when the window closes. Reopen discprobe app or the address above.", flush=True)
    try:
        if sys.platform.startswith("linux"):
            # The portable Python owns the core. GTK's Python bindings belong to the
            # distribution interpreter. A failed GTK display initialization may exit it.
            python = os.environ.get("DISC_PROBE_WINDOW_PYTHON") or sys.executable
            subprocess.run([python, "-X", "utf8", "-B", "-m", "discprobe.native_app"],
                           input=json.dumps(record).encode("ascii"), check=True)
        else:
            show_window(record, url)
    except Exception as exc:
        hint = BACKENDS.get(sys.platform, ("", "", "请检查 pywebview"))[2]
        print(f"原生窗口不可用（{exc}）；{hint}。正在打开浏览器。 / Opening browser.", file=sys.stderr, flush=True)
        web_instance._open(url)


if __name__ == "__main__":
    instance = json.load(sys.stdin)
    try:
        show_window(instance, web_instance._url(instance["port"], instance["token"]))
    except Exception as error:
        sys.exit(str(error))
