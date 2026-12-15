import json
import math
import subprocess
import sys

import numpy as np
import pytest

from discprobe import __main__ as cli, bd, calibdisc, imagedisc


def test_contrast_picture_has_separate_rings_spokes_and_tick():
    r0 = 24.04
    pic = calibdisc.contrast_picture(r0)

    def at(offset, degrees):
        angle = np.radians(degrees)
        radius = r0 + offset
        col = ((60 + radius * np.cos(angle)) / 0.02).astype(int)
        row = ((60 - radius * np.sin(angle)) / 0.02).astype(int)
        return pic[row, col]

    for inner, outer, label in [(0.6, 1.8, 1), (2.4, 3.6, 2), (4.2, 5.4, 3)]:
        for offset in (inner + 0.03, outer - 0.03):
            assert np.all(at(offset, np.arange(360)) == label)
        for offset in (inner - 0.03, outer + 0.03):
            assert np.all(at(offset, np.arange(360)) == 0)
    for gap in (0.3, 2.1, 3.9, 5.7, 8.35):
        assert np.all(at(gap, np.arange(360)) == 0)
    for offset in (6.03, 8.17):
        spokes = np.array([90, 210, 330])
        assert np.all(at(offset, spokes + np.degrees(0.46 / (r0 + offset))) == 1)
        assert np.all(at(offset, spokes + np.degrees(0.54 / (r0 + offset))) == 0)
    assert np.all(at(7.1, [48, 150, 270]) == 0)
    assert at(6.97, 48 + np.degrees(0.31 / (r0 + 6.97))) == 1
    assert at(6.97, 48 + np.degrees(0.39 / (r0 + 6.97))) == 0
    assert at(6.03, 48) == 1
    assert at(6.5, 132) == 0  # mirror of the tick about the top spoke


def test_contrast_default_length_rounds_up_to_one_recording_unit():
    sectors = calibdisc.contrast_sectors(24.04, 0.32)
    assert sectors == 2_107_872
    assert sectors % bd.BLOCK_SECTORS == 0

    def radius(count):
        bits = count // bd.BLOCK_SECTORS * imagedisc.BD_RUB_BITS
        return math.sqrt(24.04**2 + 0.00032 * 0.0000745 * bits / math.pi)

    assert radius(sectors - bd.BLOCK_SECTORS) < 32.54 <= radius(sectors)


@pytest.mark.parametrize("options, lang, result", [
    ([], "en", "about 8 min at 2x or 4 min at 4x"),
    ([], "zh", "2x 约 8 分钟，4x 约 4 分钟"),
    (["--sectors", "750000"], "en", "about 3 min at 2x or 85 s at 4x"),
])
def test_contrast_burn_estimate_uses_minutes_for_longer_times(tmp_path, monkeypatch, capsys, options, lang, result):
    monkeypatch.setattr(imagedisc, "write_iso", lambda path, *args, **kwargs: path + ".image.json")
    monkeypatch.setattr(calibdisc, "contrast_picture", lambda _: None)
    monkeypatch.setattr(cli.i18n, "_lang", lang)
    cli._main(["calibdisc", "--contrast", "--output", str(tmp_path / "estimate.iso"), *options])
    assert result in capsys.readouterr().out


@pytest.mark.parametrize("lang, result", [("en", "only the darkest ring is visible"), ("zh", "只看见最深的环")])
def test_contrast_short_image_and_help(tmp_path, lang, result):
    image = tmp_path / "contrast.iso"
    preview = tmp_path / "contrast.png"
    proc = subprocess.run([sys.executable, "-m", "discprobe", "calibdisc", "--contrast", "--sectors", "96",
                           "--bd-re-spare", "--output", str(image), "--preview", str(preview), "--lang", lang],
                          capture_output=True, encoding="utf-8", timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert result in proc.stdout
    assert ("2x 约 0 秒，4x 约 0 秒" if lang == "zh" else "about 0 s at 2x or 0 s at 4x") in proc.stdout
    assert ("没有覆盖完整测试区" if lang == "zh" else "stops short of the full test area") in proc.stdout
    assert preview.is_file()
    iso = image.read_bytes()
    assert len(iso) == 96 * 2048
    assert iso[16 * 2048 + 1:16 * 2048 + 6] == b"CD001"
    assert np.all(bd.recorded(np.frombuffer(iso[64 * 2048:65 * 2048], dtype=np.uint8),
                              64, start_psn=0x120000) == 0xB9)
    spec = json.loads(image.with_suffix(".image.json").read_text(encoding="utf-8"))
    assert spec["kind"] == "blu-ray-contrast"
    assert spec["bd_mapping"] == "ldc-interleave"
    assert spec["bd_start_psn"] == "0x120000"
    help_page = subprocess.run([sys.executable, "-m", "discprobe", "calibdisc", "--help", "--lang", lang],
                               capture_output=True, encoding="utf-8", timeout=30, check=True)
    assert "[--split | --contrast]" in " ".join(help_page.stdout.split())
    assert ("在内圈 8.5 mm" if lang == "zh" else "test the inner 8.5 mm") in help_page.stdout
    assert ("约 4.3 GB" if lang == "zh" else "about 4.3 GB") in help_page.stdout


@pytest.mark.parametrize("lang, options, error", [
    ("en", ["--contrast", "--split"], "argument --split: not allowed with argument --contrast"),
    ("zh", ["--split", "--contrast"], "--contrast 和 --split 只能选一个。"),
])
def test_contrast_and_split_conflict(tmp_path, lang, options, error):
    image = tmp_path / "conflict.iso"
    proc = subprocess.run([sys.executable, "-m", "discprobe", "calibdisc", *options, "--output", str(image),
                           "--lang", lang], capture_output=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 2
    assert error in proc.stderr
    assert not image.exists()
    with pytest.raises(ValueError, match="Choose either --contrast or --split"):
        calibdisc.write(str(image), contrast=True, split=True)
    assert not image.exists()
