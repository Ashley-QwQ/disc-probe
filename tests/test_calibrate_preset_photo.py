"""`calibrate --geo --preset` after the check disc's photos: a DVD's correction is in millimetres, not CD frames."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

FIXTURE = Path(__file__).with_name("issue54_lab_fixture.py")
GEO = "results/geo-X-20261204-131245"


def run(*args):
    env = {**os.environ, "PYTHONPATH": str(FIXTURE.parents[1])}
    done = subprocess.run([sys.executable, "-X", "utf8", "-B", *map(str, args)], env=env, text=True, encoding="utf-8",
                          capture_output=True)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


@pytest.mark.parametrize("lang,words", [("en", "Photo L 1.25 mm applied to the inner radius"), ("zh", "1.25 mm")])
def test_a_dvd_preset_is_saved_with_its_photo_correction(tmp_path, lang, words):
    run(FIXTURE, "seed", tmp_path)
    run(FIXTURE, "photo", tmp_path, json.dumps({"disc_id": "T54"}))
    out = run("-m", "discprobe", "--lang", lang, "calibrate", "--geo", tmp_path / GEO, "--sectors", 2295104,
              "--preset", tmp_path / "presets/after.json", "--drive", "X:")
    assert words in out and "None" not in out
    before, after = (json.loads((tmp_path / "presets" / name).read_text(encoding="utf-8"))
                     for name in ("before.json", "after.json"))
    assert after["source"]["photo_shift"]["written"] is True
    assert after["preset"]["innerRadiusMm"] != before["preset"]["innerRadiusMm"]
