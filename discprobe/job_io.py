"""Disk-space checks and structured operating-system errors for local jobs."""
from contextlib import contextmanager
from contextvars import ContextVar
import errno
import os
from pathlib import Path
import shutil
import sys
import traceback


SPACE_MARGIN = 64 * 2**20  # sidecars, previews and filesystem overhead
ERROR_LOG_PREFIX = "DISCPROBE_JOB_IO_ERROR "
_output = ContextVar("job_output", default=None)


@contextmanager
def output_scope():
    token = _output.set({})
    try:
        yield
    finally:
        _output.reset(token)


def set_output(path, size=None):
    # a command called without an output (the selftest's partial arguments) has nothing to name
    if path is not None and (output := _output.get()) is not None:
        output.update(path=Path(path).absolute(), size=size)


def iso_size(sectors):
    # The CD, DVD and BD writers all store 2048-byte user-data sectors.
    return sectors * 2048


def _space(path):
    folder = path.parent
    while not folder.is_dir() and folder != folder.parent:
        folder = folder.parent
    free = shutil.disk_usage(folder).free
    while not folder.is_mount() and folder != folder.parent:
        folder = folder.parent
    volume = folder.drive if folder.drive and folder == Path(folder.anchor) else str(folder)
    return volume, free


class SpaceError(OSError):
    def __init__(self, path, volume, free, size):
        super().__init__(errno.ENOSPC, os.strerror(errno.ENOSPC), str(path))
        self.volume, self.free, self.size = volume, free, size


def check_space(path, size):
    """Check the volume of an output, including when its directory is new."""
    set_output(path, size)
    path = Path(path).resolve()
    volume, free = _space(path)
    if free < size + SPACE_MARGIN:
        raise SpaceError(path, volume, free, size)


def _bytes(value):
    return f"{value / 2**20:,.1f} MiB ({value:,} bytes)"


def describe(exc, *, path=None, starting=False):
    output = _output.get() or {}
    name = exc.filename or (path if starting else output.get("path") or path)
    where = f" [{os.fsdecode(name)}]" if name else ""
    detail = exc.strerror or str(exc) or type(exc).__name__
    if where:
        detail += where
    if exc.filename2:
        detail += f" → {os.fsdecode(exc.filename2)}"
    win = getattr(exc, "winerror", None)
    if win in (39, 112) or exc.errno == errno.ENOSPC:
        code = "disk_full"
        zh, en = f"目标磁盘空间不足。{where}", f"Not enough disk space.{where}"
        volume = free = size = None
        if isinstance(exc, SpaceError):
            volume, free, size = exc.volume, exc.free, exc.size
        else:
            target = Path(os.fsdecode(name)).absolute() if name else None
            if target:
                try:
                    volume, free = _space(target.resolve())
                except OSError:
                    volume = target.drive or str(target.parent)
            if output.get("path") and (not exc.filename or target == output["path"] or
                                       target and target.drive and target.drive == output["path"].drive):
                size = output["size"]
        if volume:
            zh, en = f"{volume} 的磁盘空间不足。", f"Not enough disk space on {volume}."
        if free is not None:
            zh += f" 剩余 {_bytes(free)}。"
            en += f" {_bytes(free)} free."
        if size is not None:
            required = size + SPACE_MARGIN
            zh += f" 预计需要 {_bytes(size)}，含余量共 {_bytes(required)}。"
            en += f" This step needs about {_bytes(size)}, or {_bytes(required)} with headroom."
            if isinstance(exc, SpaceError):
                zh += f" 还差 {_bytes(required - free)}。"
                en += f" Free another {_bytes(required - free)}."
        zh += " 请清理 iso/ 里旧的刻录文件。"
        en += " Remove old burn files in iso/."
    elif win in (32, 33):
        code = "file_in_use"
        zh, en = (f"文件正被占用。{where} 请关闭占用它的程序，或等杀毒扫描结束。",
                  f"The file is in use.{where} Close the program using it or wait for the antivirus scan to finish.")
    elif win == 206 or exc.errno == errno.E2BIG:
        code = "command_line_too_long"
        zh, en = "任务命令行太长。", "The job command line is too long."
    elif win == 5 or exc.errno in (errno.EACCES, errno.EPERM, errno.EROFS):
        code = "permission_denied"
        zh, en = f"没有权限访问此路径。{where}", f"Permission denied for this path.{where}"
    elif win in (2, 3) or exc.errno in (errno.ENOENT, errno.ENOTDIR):
        code = "path_not_found"
        zh, en = f"找不到此路径。{where}", f"This path was not found.{where}"
    elif starting:
        code = "job_start_failed"
        zh, en = "无法启动任务进程。", "Could not start the job process."
    else:
        code = "job_io_failed"
        zh, en = f"任务文件读写失败。{where}", f"Job file I/O failed.{where}"
    return dict(error=f"{zh} / {en}", code=code, detail=detail)


def log_traceback(exc, log_path=None, *, root=None):
    """Keep the traceback on stderr even when the job's disk cannot log it."""
    trace = "".join(traceback.format_exception(exc))
    print(trace, file=sys.stderr, end="", flush=True)
    if log_path is not None:
        try:
            if root is not None and not log_path.resolve().is_relative_to(root):
                return
            log_path.parent.mkdir(exist_ok=True)
            with log_path.open("a", encoding="utf-8") as stream:
                stream.write(trace)
        except OSError as log_error:
            print(f"Could not write {log_path}: {log_error}", file=sys.stderr, flush=True)
