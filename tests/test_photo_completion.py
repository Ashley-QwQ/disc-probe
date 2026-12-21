"""DVD photo search and drive advice, measured relative to the geo run."""
import json
import os
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PIL import Image, ImageOps

from discprobe import dvd, i18n, pcal, photo, webui
from discprobe.calib import SECTOR_BITS
from tests.test_photo_l_image import run_files


def test_retry_only_for_a_missing_dvd_peak():
    design = pcal.design_burn()
    for status, options in [
        ("ok", {"dvd_bit_nm": 133.3}), ("two_peaks", {"dvd_bit_nm": 133.3}),
        ("unstable_L", {"dvd_bit_nm": 133.3}), ("no_rim", {"dvd_bit_nm": 133.3}),
        ("weak_peak", {}), ("too_few_votes", {"L_range": (-80, 80), "dvd_bit_nm": 133.3}),
    ]:
        first = {"status": status}
        with patch.object(pcal, "_read_range", return_value=first) as scan:
            assert pcal.read_photo(None, design, **options) is first
            scan.assert_called_once()


@pytest.mark.parametrize("blocks", [-2, -1, 1, 2])
def test_global_retry_and_off_block_or_refused_peak(blocks):
    # Deliberately use a non-nominal geo bit length. All block hypotheses compete.
    bit = 130.
    expected = blocks * dvd.BLOCK_SECTORS * SECTOR_BITS * bit * 1e-6
    design = pcal.design_burn()
    first = dict(status="weak_peak")
    for status, offset in [("ok", expected + 0.7), ("ok", expected + 8), ("unstable_L", expected)]:
        wide = dict(status=status, L_scan_mm=offset, L_mm=offset)
        with patch.object(pcal, "_read_range", side_effect=[first, wide]) as scan:
            result = pcal.read_photo(None, design, dvd_bit_nm=bit)
        grid = scan.call_args.args[3]
        assert min(grid) < -2 * abs(expected / blocks) and max(grid) > 2 * abs(expected / blocks)
        if status == "ok" and offset == expected + 0.7:
            assert result["completion_blocks"] == blocks and result["L_mm"] == offset
        else:
            assert result is first


def test_registered_gt32n_one_block_photos():
    for L_mm in (79., 80.):
        assert pcal.dvd_completion_blocks(L_mm, 133.3) == 1


@pytest.mark.parametrize("name,offset,blocks", [("normal-cmc", -0.94037, None), ("late-block-1", 81.252, 1)])
def test_original_dvd_photos(name, offset, blocks):
    directory = Path(os.environ.get("DISCPROBE_COMPLETION_PHOTOS", "C:/dp-rel/tmp/photo-block-1205/photos"))
    path = directory / (name + ".jpg")
    if not path.is_file():
        pytest.skip("Original DVD photo unavailable")
    with Image.open(path) as image:
        rgb = np.asarray(ImageOps.exif_transpose(image).convert("RGB"))
        focal = image.getexif().get_ifd(0x8769).get(0xA405)
    with patch.object(pcal, "_read_range", wraps=pcal._read_range) as scan:
        result = pcal.read_photo(rgb, pcal.design_burn(), dvd_bit_nm=133.3,
                                 focal_px=focal / 36 * max(rgb.shape[:2]) if focal else None)
    assert scan.call_count == (2 if blocks else 1)
    assert result["status"] == "ok" and result["L_mm"] == pytest.approx(offset, abs=.02)
    assert result.get("completion_blocks") == blocks
    assert result["n_inliers"] == result["n_votes"] == (52 if blocks else 46)


@pytest.mark.parametrize("blocks", [1, -2])
def test_adopted_offset_and_absolute_drive_setting(tmp_path, capsys, blocks):
    summary, target, _, fit = run_files(tmp_path)
    geo = json.loads(summary.read_bytes())
    geo["fit"]["completion_sectors"] = 16
    summary.write_text(json.dumps(geo), encoding="utf-8")
    offset = blocks * dvd.BLOCK_SECTORS * SECTOR_BITS * fit["bit_nm_assumed"] * 1e-6 - 1
    images, reads = [], []
    for i, value in enumerate([offset - .02, offset + .02, 0.]):
        path = tmp_path / f"pose-{i}.png"
        Image.new("RGB", (32, 32), (51 + i, 0, 0)).save(path)
        images.append((path.stem, path))
        reading = dict(status="ok", L_mm=value, c_deg=30 * i, zone_spread_mm=.25)
        if i < 2:
            reading["completion_blocks"] = blocks
        reads.append(reading)
    with patch.object(pcal, "read_photo", side_effect=reads) as reader:
        result = photo.analyze(summary.parent, "dvd", images, burner="X:", burn_mode="dao", burn_path="IMAPI", disc_id="D1")
    assert reader.call_args.kwargs["dvd_bit_nm"] == fit["bit_nm_assumed"]
    assert result["per_photo"][0]["completion_blocks"] == blocks
    assert result["offset_mm"] == pytest.approx(offset)
    assert [outlier["id"] for outlier in result["outliers"]] == ["pose-2"]
    assert photo.photo_agreement([reads[0], reads[2]])["reason"] == "photos_disagree"
    decision = photo.photo_l(summary)
    assert decision["written"] and decision["completion_blocks"] == blocks
    absolute = 16 + 16 * blocks
    assert decision["suggested_completion_sectors"] == absolute
    assert webui.photo_application(summary.parent)["suggested_completion_sectors"] == absolute
    output = capsys.readouterr().out
    line = next(line for line in output.splitlines() if line.startswith("This drive reports"))
    for message in (line, i18n._zh(line)):
        assert f"--completion-sectors {absolute}" in message
    assert ("later" if blocks > 0 else "earlier") in line
    assert ("晚" if blocks > 0 else "早") in i18n._zh(line)
    target.unlink()
    assert photo.photo_l(summary, frozen=decision) == decision
