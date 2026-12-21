"""Output from burn and erase tools is read as UTF-8 and never stops a run on a stray byte.

On a Chinese Windows, PowerShell 5.1 writes its console output in GBK. disc-probe runs in UTF-8 mode
(`-X utf8`, and Python 3.15 by default), so a localised IMAPI error such as a write error used to end the
burn with "'utf-8' codec can't decode byte 0xc8" and hid the real message (issue #54).
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

from discprobe import burner

ROOT = Path(__file__).resolve().parents[1]
GBK_ERROR = "写入错误：无效的写入地址".encode("gbk")


def _gbk_child(exit_code):
    code = f"import sys; sys.stdout.buffer.write({GBK_ERROR!r}); sys.stdout.flush(); sys.exit({exit_code})"
    return [sys.executable, "-c", code]


@pytest.mark.parametrize("module", ["burner.py", "eraser.py", "completion.py", "discid.py"])
def test_every_text_mode_child_read_names_utf8_and_replaces(module):
    source = (ROOT / "discprobe" / module).read_text(encoding="utf-8")
    calls = re.findall(r"text=True[^)]*", source)
    assert calls
    for call in calls:
        assert 'encoding="utf-8"' in call and 'errors="replace"' in call, call


@pytest.mark.parametrize("script", ["burn_imapi.ps1", "erase_imapi.ps1"])
def test_powershell_tools_write_utf8(script):
    text = (ROOT / "tools" / script).read_text(encoding="utf-8-sig")
    head = text.split("$ErrorActionPreference", 1)[1].splitlines()[1]
    assert head.startswith("[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)")


def test_windows_inspect_reports_a_gbk_failure_instead_of_crashing():
    seen = {}

    def run(argv, **kwargs):
        seen.update(kwargs)
        kwargs.pop("env", None)
        return subprocess.run(_gbk_child(1), **kwargs)

    dvd = burner.WindowsDVD.__new__(burner.WindowsDVD)
    dvd.drive, dvd.run, dvd.base = "E:", run, ["powershell.exe"]
    with pytest.raises(burner.BurnError) as caught:
        dvd.inspect()
    assert seen["encoding"] == "utf-8" and seen["errors"] == "replace"
    assert "Could not inspect inserted disc." in str(caught.value)
    assert "�" in str(caught.value)


def test_gbk_bytes_decode_with_replacement_in_utf8_mode():
    # The same read in a UTF-8-mode interpreter, as the release launcher starts it.
    code = ("import subprocess, sys; "
            f"p = subprocess.run({_gbk_child(0)!r}, capture_output=True, text=True, encoding='utf-8', errors='replace'); "
            "print(p.returncode, '\\ufffd' in p.stdout)")
    done = subprocess.run([sys.executable, "-X", "utf8", "-c", code], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60)
    assert done.stdout.split() == ["0", "True"], done.stdout + done.stderr
