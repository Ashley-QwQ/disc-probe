"""Regression tests for export, presets, disinstall, CD layout/capacity, and BD scrambler fixes (Branch 6)."""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from unittest.mock import patch

from discprobe import bd, bdexport, disexport, disinstall, presets


BD_CLV_FIT = {
    "model": "clv",
    "media": "bd",
    "r0_mm": 24.64,
    "pitch_um": 0.318,
    "v_m_s": 7.90,
    "r2": 0.99999,
    "zones_used": 6,
}


def test_bdexport_twist_and_usable_sectors_consistency(tmp_path):
    summary = tmp_path / "summary.json"
    sectors = 12_088_320
    summary.write_text(json.dumps({"fit": BD_CLV_FIT, "setup": {"last_lba": sectors - 1}}), encoding="utf-8")

    usable = sectors - 2048
    twist = 12.0
    out = bdexport.export(str(summary), sectors, None, "bd-twist", "BD Twist", usable_sectors=usable, twist_deg=twist)

    assert out["preset"]["usableSectors"] == usable
    assert out["derived"]["usable_sectors"] == usable

    plain = bdexport.parameters(BD_CLV_FIT, sectors, usable_sectors=usable)
    expected_turns = bdexport.twist_turns(plain["innerRadiusMm"], plain["outerRadiusMm"], 0.318)
    expected_ppm = bdexport.twist_pitch_ppm(plain["innerRadiusMm"], plain["outerRadiusMm"], 0.318, twist)
    assert out["derived"]["twist_turns"] == pytest.approx(expected_turns, rel=1e-12)
    assert out["derived"]["twist_pitch_ppm"] == pytest.approx(expected_ppm, rel=1e-12)

    twisted_p = out["derived"]["pitch_um"]
    assert twisted_p != pytest.approx(0.318)
    assert f"pitch {twisted_p:.4f} um" in out["preset"]["description"]
    assert out["derived"]["outer_from_pitch_mm"] == pytest.approx(out["preset"]["outerRadiusMm"], rel=1e-12)


def test_bdexport_rejects_non_bd_clv_and_domain_errors(tmp_path):
    summary = tmp_path / "summary.json"
    cd_clv = {"model": "clv", "media": "cd", "r0_mm": 25.0, "pitch_um": 1.6, "v_m_s": 1.2}
    summary.write_text(json.dumps({"fit": cd_clv}), encoding="utf-8")
    with pytest.raises(bdexport.BdPresetError, match="not a Blu-ray run"):
        bdexport.export(str(summary), 359840, None, "cd-bad", "CD Bad")

    # Huge negative twist making 1 + eps <= 0 must raise BdPresetError (not math domain error).
    with pytest.raises(bdexport.BdPresetError, match="non-positive track pitch"):
        bdexport.parameters(BD_CLV_FIT, 12_088_320, twist_deg=-20_000_000.0)

    # Very short measured disc with pullback_isa0 must raise clean ISA0 error without failing in pullback_inner_mm.
    with pytest.raises(bdexport.BdPresetError, match="too short to be a spare area"):
        bdexport.parameters(BD_CLV_FIT, 12_088_320, measured_sectors=1024, pullback_isa0=True)


def test_bdexport_install_tolerates_comments_crlf_disabled_and_replace_sanitization(tmp_path):
    preset_obj = bdexport.preset(BD_CLV_FIT, 12_088_320, "bd-custom", "BD Custom", "desc")
    catalog_path = tmp_path / "disc-presets.json"
    # Existing catalog with BOM, comments, trailing commas, CRLF, duplicate disabled ids, and an invalid usableSectors.
    raw = (
        "\ufeff{\r\n"
        '  // user comment\r\n'
        '  "schemaVersion": 4,\r\n'
        '  "cdPresets": [],\r\n'
        '  "dvdPresets": [],\r\n'
        '  "bluRayPresets": [\r\n'
        '    {"id": "bd-custom", "displayName": "BD Custom", "description": "desc", '
        '"totalSectors": 12088320, "innerRadiusMm": 24.64, '
        f'"outerRadiusMm": {preset_obj["outerRadiusMm"]}, "invertMapping": false, "usableSectors": 17, '
        '"contributor": "  ", "pitchLinear": -2, "pitchQuadratic": 0, "pitchCubic": 0}},\r\n'.replace("}}", "}")
        + '\r\n  ],\r\n'
        '  "disabledBluRayPresetIds": ["bd-custom", "other", "bd-custom"],\r\n'
        '}\r\n'
    )
    catalog_path.write_bytes(raw.encode("utf-8"))

    # Replace merges and drops invalid usableSectors (not % 32) and blank contributor, and strips ALL duplicate disabled IDs.
    preset_no_usable = {k: v for k, v in preset_obj.items() if k != "usableSectors"}
    res = bdexport.install({**preset_no_usable, "description": "updated"}, str(catalog_path), replace=True)
    assert res["action"] == "replaced"
    assert res["backup"] and Path(res["backup"]).exists()
    written_bytes = catalog_path.read_bytes()
    assert b"\r\n" in written_bytes
    doc = json.loads(written_bytes.decode("utf-8"))
    assert doc["disabledBluRayPresetIds"] == ["other"]
    entry = doc["bluRayPresets"][0]
    assert "usableSectors" not in entry
    assert "contributor" not in entry
    assert "pitchLinear" not in entry and "pitchQuadratic" not in entry and "pitchCubic" not in entry
    assert res["dropped"] == ["comments", "trailing commas"]
    assert set(res["dropped_fields"]) == {"usableSectors", "contributor",
                                          "pitchLinear", "pitchQuadratic", "pitchCubic"}
    assert res["kept"] == []

    # Re-enabling an unchanged preset that sits twice in disabledBluRayPresetIds returns action='enabled'.
    doc["disabledBluRayPresetIds"] = ["bd-custom", "bd-custom"]
    catalog_path.write_text(json.dumps(doc), encoding="utf-8")
    res2 = bdexport.install({**preset_no_usable, "description": "updated"}, str(catalog_path))
    assert res2["action"] == "enabled"
    assert json.loads(catalog_path.read_text(encoding="utf-8"))["disabledBluRayPresetIds"] == []


def test_disexport_folder_path_range_and_dis_angle_map_guards(tmp_path):
    assert disexport.dis_angle_map(0.0, 58.0, 0, 0, 0, 2295104, 133.3) is None
    assert disexport.dis_angle_map(58.0, 58.0, 0, 0, 0, 2295104, 133.3) is None
    assert disexport.dis_angle_map(59.0, 58.0, 0, 0, 0, 2295104, 133.3) is None

    bit = 133.3
    b = bit * 1e-6
    u = 24.5 / b
    v = math.pi * (58.0 ** 2 - 24.5 ** 2) / (2295104 * 38688 * b * b)

    # r_lo inside u*b clamps n_lo to 0 rather than evaluating negative bit positions.
    fitted = disexport.fit_preset(u, v, bit, 2295104, 24.0, 56.0)
    assert fitted["max_angle_diff_deg"] < 0.05

    geo_dir = tmp_path / "geo-run"
    geo_dir.mkdir()
    summary = geo_dir / "summary.json"
    summary.write_text(json.dumps({
        "fit": {"media": "dvd", "u": u, "v": v, "bit_nm_assumed": bit, "correction_file": "correction.json"},
        "setup": {"last_lba": 2295103},
    }), encoding="utf-8")
    (geo_dir / "correction.json").write_text(
        json.dumps({"poly_in_x": [0.01, 0.0], "radius_valid_mm": [24.0, 58.0]}), encoding="utf-8")

    # Passing the folder directly (not summary.json) resolves correction.json cleanly.
    res = disexport.export(str(geo_dir), 2295104, None, None, 25.0, 56.0, "dvd-dir", "DVD Dir")
    assert res["source"]["geo"] == "summary.json"
    assert res["source"]["correction"] == "correction.json"


def test_disinstall_bd_sanitization_and_null_or_corrupt_lists(tmp_path):
    drop = disinstall._drop_unusable_fields
    bd_bad = {"totalSectors": 12_088_320, "usableSectors": 12_088_304}  # multiple of 16, NOT 32
    assert drop(bd_bad, False, family="bd") == ["usableSectors"]
    bd_ok = {"totalSectors": 12_088_320, "usableSectors": 12_088_288}
    assert drop(bd_ok, False, family="bd") == []

    path = tmp_path / "disc-presets.json"
    path.write_text(json.dumps({
        "schemaVersion": 4,
        "cdPresets": [],
        "dvdPresets": [],
        "bluRayPresets": ["not-a-dict"],
    }), encoding="utf-8")
    with pytest.raises(disinstall.InstallError, match="bluRayPresets entry"):
        disinstall._prepare_document(json.loads(path.read_text(encoding="utf-8")), str(path))


def test_presets_null_lists_zero_sectors_cd_clv_and_orphan_cleanup(tmp_path):
    # Schema 3 with explicit JSON null for optional keys should parse cleanly.
    schema3_null = json.dumps({
        "schemaVersion": 3,
        "cdPresets": [],
        "dvdPresets": [],
        "bluRayPresets": None,
        "disabledCdPresetIds": None,
        "disabledDvdPresetIds": None,
    })
    parsed = presets.parse(schema3_null)
    assert parsed["entries"] == []

    # Schema 4 with bluRayPresets: null still refuses.
    with pytest.raises(ValueError, match="bluRayPresets must be a list"):
        presets.parse(json.dumps({"schemaVersion": 4, "cdPresets": [], "dvdPresets": [], "bluRayPresets": None}))

    # build_export must not mask sectors=0 into last_lba+1, and must handle last_lba=None cleanly.
    geo = tmp_path / "summary.json"
    geo.write_text(json.dumps({
        "fit": {"media": "dvd", "u": 180000.0, "v": 5.5, "bit_nm_assumed": 133.3},
        "setup": {"last_lba": 1000},
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="--sectors"):
        presets.build_export(geo, sectors=0)

    geo.write_text(json.dumps({
        "fit": {"media": "dvd", "u": 180000.0, "v": 5.5, "bit_nm_assumed": 133.3},
        "setup": {"last_lba": None},
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="--sectors"):
        presets.build_export(geo)

    # CD CLV must NOT be silently exported as Blu-ray (even when install_blocker does not stop it)!
    from unittest.mock import patch
    cd_clv = {"media": "cd", "model": "clv", "r0_mm": 25.0, "pitch_um": 1.6, "v_m_s": 1.2}
    geo.write_text(json.dumps({"fit": cd_clv, "setup": {"last_lba": 300000}}), encoding="utf-8")
    with patch("discprobe.guide.install_blocker", return_value=None):
        with pytest.raises(ValueError, match="constant-linear-speed"):
            presets.build_export(geo, sectors=359849)

    # Orphan correction cleanup if main preset creation raises before completion.
    dvd_path = next((Path(__file__).parent / "data" / "dis-presets").glob("*builtin-dvd-0*.json"))
    dvd = presets.parse(dvd_path.read_text(encoding="utf-8"))["entries"][0]["preset"]
    varying_dvd = {**dvd, "pitchLinear": 0.001}
    import hashlib
    digest = hashlib.sha256(("dvd\0" + varying_dvd["id"]).encode()).hexdigest()[:24]
    out_dir = tmp_path / "presets"
    out_dir.mkdir()
    preset_path = out_dir / f"dis-{digest}.json"
    corr_path = out_dir / f"dis-{digest}-correction.json"
    orig_open = Path.open

    def fail_on_preset_write(self, mode="r", *args, **kwargs):
        if self == preset_path and mode == "x":
            raise FileExistsError("simulated race")
        return orig_open(self, mode, *args, **kwargs)

    with patch.object(Path, "open", fail_on_preset_write):
        rep = presets.import_file(json.dumps(varying_dvd), "x.json", out_dir, media="dvd")
    assert len(rep["duplicates"]) == 1
    assert not corr_path.exists()


def test_presets_import_cleans_both_partial_files_and_retry(tmp_path):
    dvd_path = next((Path(__file__).parent / "data" / "dis-presets").glob("*builtin-dvd-0*.json"))
    dvd = presets.parse(dvd_path.read_text(encoding="utf-8"))["entries"][0]["preset"]
    varying_dvd = {**dvd, "pitchLinear": 0.001}
    import hashlib
    digest = hashlib.sha256(("dvd\0" + varying_dvd["id"]).encode()).hexdigest()[:24]
    out_dir = tmp_path / "presets"
    out_dir.mkdir()
    preset_path = out_dir / f"dis-{digest}.json"
    corr_path = out_dir / f"dis-{digest}-correction.json"
    untouched = out_dir / "keep-me.txt"
    untouched.write_text("existing", encoding="utf-8")
    orig_open = Path.open

    def failing(path):
        def open_(self, mode="r", *args, **kwargs):
            if self == path and mode == "x":
                raise OSError("simulated disk full")
            return orig_open(self, mode, *args, **kwargs)
        return open_

    with patch.object(Path, "open", failing(corr_path)):
        with pytest.raises(OSError, match="disk full"):
            presets.import_file(json.dumps(varying_dvd), "x.json", out_dir, media="dvd")
    assert not corr_path.exists() and not preset_path.exists()

    with patch.object(Path, "open", failing(preset_path)):
        with pytest.raises(OSError, match="disk full"):
            presets.import_file(json.dumps(varying_dvd), "x.json", out_dir, media="dvd")
    assert not corr_path.exists() and not preset_path.exists()
    assert untouched.read_text(encoding="utf-8") == "existing"

    # A write that fails after the file was created (not before it opened) must clean up too.
    real_dump = presets.json.dump

    def partial_dump(fail_at):
        calls = {"n": 0}

        def dump(obj, stream, *args, **kwargs):
            calls["n"] += 1
            stream.write("{")
            if calls["n"] == fail_at:
                raise OSError("simulated disk full after a partial write")
            return real_dump(obj, stream, *args, **kwargs)
        return dump

    for fail_at in (1, 2):
        with patch.object(presets.json, "dump", partial_dump(fail_at)):
            with pytest.raises(OSError, match="disk full"):
                presets.import_file(json.dumps(varying_dvd), "x.json", out_dir, media="dvd")
        assert not corr_path.exists() and not preset_path.exists(), fail_at
        assert untouched.read_text(encoding="utf-8") == "existing"

    rep = presets.import_file(json.dumps(varying_dvd), "x.json", out_dir, media="dvd")
    assert len(rep["written"]) == 1
    assert preset_path.exists() and corr_path.exists()
    assert untouched.read_text(encoding="utf-8") == "existing"
    preset_path.unlink()
    corr_path.unlink()

    # A file another writer created between the existence check and open('x') is not ours to delete.
    for winner in ("preset", "correction"):
        target = preset_path if winner == "preset" else corr_path
        sentinel = "another writer was here\n"

        def race(self, mode="r", *args, **kwargs):
            if self == target and mode == "x":
                with orig_open(self, "w", encoding="utf-8") as stream:
                    stream.write(sentinel)
                raise FileExistsError("simulated race")
            return orig_open(self, mode, *args, **kwargs)

        with patch.object(Path, "open", race):
            rep = presets.import_file(json.dumps(varying_dvd), "x.json", out_dir, media="dvd")
        assert len(rep["duplicates"]) == 1 and rep["written"] == [], winner
        assert target.read_text(encoding="utf-8") == sentinel, winner
        other = corr_path if winner == "preset" else preset_path
        assert not other.exists(), winner
        target.unlink()


def test_bd_custom_start_psn_and_texture_range_validation():
    lbas = np.array([0, 31, 32, 100], dtype=np.int64)
    assert bd.seed(0) == bd.seed(0, start_psn=bd.DATA_START_PSN)
    isa0_psn = bd.DATA_START_PSN + 131_072
    assert bd.seed(0, start_psn=isa0_psn) != bd.seed(0)

    m_shifted = bd.masks(lbas, start_psn=isa0_psn)
    for i, lba in enumerate(lbas):
        expected = bd.sequence(bd.seed(int(lba), start_psn=isa0_psn))
        assert np.array_equal(m_shifted[i], expected)
        assert np.array_equal(bd.recorded(bd.payload_for(0xA5, np.array([lba]), start_psn=isa0_psn)[0],
                                          int(lba), start_psn=isa0_psn),
                              np.full(bd.SECTOR_BYTES, 0xA5, dtype=np.uint8))

    for bad in (-1, 0x100, "100", "-01", "1A5"):
        with pytest.raises(ValueError, match="0x00..0xFF"):
            bd.texture_stats(bad)


def test_bdexport_install_keeps_valid_pitch_and_repairs_a_stale_cubic(tmp_path):
    preset_obj = bdexport.preset(BD_CLV_FIT, 12_088_320, "bd-pitch", "BD Pitch", "desc")
    path = tmp_path / "disc-presets.json"
    bdexport.install(preset_obj, str(path))

    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["bluRayPresets"][0]["pitchLinear"] = 0.0002
    path.write_text(json.dumps(doc), encoding="utf-8")
    res = bdexport.install({**preset_obj, "description": "next"}, str(path), replace=True)
    entry = json.loads(path.read_text(encoding="utf-8"))["bluRayPresets"][0]
    assert res["action"] == "replaced"
    assert entry["pitchLinear"] == pytest.approx(0.0002)
    assert "pitchLinear" not in res["dropped_fields"]

    # All exported fields match, but -2 would make DiscImageStudio reject the whole catalog.
    doc["bluRayPresets"][0]["pitchLinear"] = -2
    doc["bluRayPresets"][0]["pitchQuadratic"] = 0
    doc["bluRayPresets"][0]["pitchCubic"] = 0
    doc["bluRayPresets"][0]["description"] = "next"
    path.write_text(json.dumps(doc), encoding="utf-8")
    res = bdexport.install({**preset_obj, "description": "next"}, str(path))
    entry = json.loads(path.read_text(encoding="utf-8"))["bluRayPresets"][0]
    assert res["action"] == "replaced" and res["backup"]
    assert not {"pitchLinear", "pitchQuadratic", "pitchCubic"} & set(entry)
    assert {"pitchLinear", "pitchQuadratic", "pitchCubic"} <= set(res["dropped_fields"])


def test_shared_installer_normalizes_pitch_and_validates_the_merged_record(tmp_path):
    base = bdexport.preset(BD_CLV_FIT, 12_088_320, "bd-shared", "BD Shared", "desc")
    catalog = tmp_path / "disc-presets.json"
    catalog.write_text(json.dumps({
        "schemaVersion": 4, "cdPresets": [], "dvdPresets": [], "bluRayPresets": [base],
        "disabledCdPresetIds": [], "disabledDvdPresetIds": [], "disabledBluRayPresetIds": [],
    }), encoding="utf-8")

    # A valid lone replacement term defines the cubic; stale terms from the file must not merge in.
    doc = json.loads(catalog.read_text(encoding="utf-8"))
    doc["bluRayPresets"][0].update(pitchQuadratic=-2, pitchCubic=0)
    catalog.write_text(json.dumps(doc), encoding="utf-8")
    res = disinstall._install_validated(
        {**base, "description": "new", "pitchLinear": 0.0002}, str(catalog), True, "bd")
    entry = json.loads(catalog.read_text(encoding="utf-8"))["bluRayPresets"][0]
    assert res["action"] == "replaced"
    assert entry["pitchLinear"] == pytest.approx(0.0002)
    assert "pitchQuadratic" not in entry and "pitchCubic" not in entry

    # Matching values with a stale invalid cubic are repaired, not reported as unchanged.
    doc = json.loads(catalog.read_text(encoding="utf-8"))
    doc["bluRayPresets"][0].update(pitchLinear=-2, pitchQuadratic=0, pitchCubic=0)
    catalog.write_text(json.dumps(doc), encoding="utf-8")
    res = disinstall._install_validated(
        {k: v for k, v in entry.items() if k != "pitchLinear"}, str(catalog), False, "bd")
    entry = json.loads(catalog.read_text(encoding="utf-8"))["bluRayPresets"][0]
    assert res["action"] == "replaced" and "pitchLinear" not in entry

    # The merged record goes through bdexport's catalog check, so an invalid merge is refused.
    doc["bluRayPresets"][0].pop("totalSectors", None)
    catalog.write_text(json.dumps(doc), encoding="utf-8")
    invalid = {k: v for k, v in base.items() if k != "totalSectors"}
    invalid["description"] = "other"
    with pytest.raises(disinstall.InstallError, match="merged preset would be invalid"):
        disinstall._install_validated(invalid, str(catalog), True, "bd")
    kept = json.loads(catalog.read_text(encoding="utf-8"))["bluRayPresets"][0]
    assert kept.get("totalSectors") is None

    # An added record cannot carry a cubic either.
    with pytest.raises(disinstall.InstallError, match="pitch does not stay positive"):
        disinstall._install_validated(
            {**base, "id": "bd-new", "pitchLinear": -2}, str(catalog), False, "bd")
    ids = [item["id"] for item in json.loads(catalog.read_text(encoding="utf-8"))["bluRayPresets"]]
    assert ids == ["bd-shared"]


def test_bdexport_rewrite_warning_runs_before_the_file_is_written(tmp_path):
    preset_obj = bdexport.preset(BD_CLV_FIT, 12_088_320, "bd-warn", "BD Warn", "desc")
    path = tmp_path / "disc-presets.json"
    path.write_text('{ // comment\n  "schemaVersion": 4, "cdPresets": [], "dvdPresets": [],\n'
                    '  "bluRayPresets": [], }\n', encoding="utf-8")
    seen = []

    def before_write(catalog, dropped):
        seen.append((catalog, list(dropped), path.read_text(encoding="utf-8").startswith("{ //")))

    res = bdexport.install(preset_obj, str(path), before_write=before_write)
    assert res["dropped"] == ["comments", "trailing commas"]
    assert seen == [(str(path), ["comments", "trailing commas"], True)]

    seen.clear()
    bdexport.install(preset_obj, str(path), before_write=before_write)
    assert seen == []


def test_cli_reports_the_exported_twist_pitch_once(tmp_path):
    summary = tmp_path / "summary.json"
    sectors = 12_088_320
    summary.write_text(json.dumps({"fit": BD_CLV_FIT}), encoding="utf-8")
    out = tmp_path / "preset.json"
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=str(root) + os.pathsep + os.environ.get("PYTHONPATH", ""))
    proc = subprocess.run(
        [sys.executable, "-m", "discprobe", "disexport", "--geo", str(summary),
         "--sectors", str(sectors), "--output", str(out), "--twist-deg", "3600"],
        cwd=root, env=env, capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    printed = re.search(r"pitch is ([+-][\d.]+) ppm \(([\d.]+) um\)", proc.stdout)
    assert printed, proc.stdout
    description = json.loads(out.read_text(encoding="utf-8"))["source"]["description"]
    exported = re.search(r"pitch ([\d.]+) um", description)
    assert exported, description
    assert float(printed.group(2)) == float(exported.group(1))
