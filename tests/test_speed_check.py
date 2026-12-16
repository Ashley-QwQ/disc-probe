"""The release's speed check notices a slower version, and measures the version it says it measures."""
import importlib.util
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("speed_check", ROOT / "tools/speed_check.py")
speed_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(speed_check)


def test_only_a_clear_slowdown_counts():
    base = {"start": .8, "photos": 20., "geo": 40., "geo-drive": 600., "image": 10.}
    now = {"start": 1.05, "photos": 26., "geo": 41., "geo-drive": 500., "image": 12.4}
    slower = {case: bad for case, _, _, bad in speed_check.compare(base, now, 1.25)}
    assert slower == {"start": False, "photos": True, "geo": False, "geo-drive": False, "image": False}
    assert speed_check.compare(base, dict(now, start=1.2), 1.25)[0][3]           # the start is felt sooner


def test_the_timed_code_is_the_version_named(tmp_path):
    other = tmp_path / "other"
    (other / "discprobe").mkdir(parents=True)
    (other / "discprobe/__init__.py").write_text("", encoding="utf-8")
    (other / "discprobe/__main__.py").write_text("import discprobe; print(discprobe.__file__)", encoding="utf-8")
    home = speed_check.run_dir(tmp_path / "home")
    for root in (other, ROOT):
        command = ("-m", "discprobe") if root is other else ("-c", "import discprobe; print(discprobe.__file__)")
        seconds, out = speed_check.python(root, *command, home=home)
        assert seconds > 0 and Path(out.strip()).resolve().is_relative_to(root.resolve())
    with pytest.raises(SystemExit, match="sentinel"):
        speed_check.python(ROOT, "-c", "raise SystemExit('sentinel')", home=home)
