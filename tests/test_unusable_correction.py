"""A run whose angle correction is not usable is never skipped in silence (Pioneer DVR-S21 CD-R report, 2026-12-15)."""
import json

import pytest

from discprobe import guide, i18n, webui_catalog


def run(root, name, media="cd", rungs=30, **fit):
    folder = root / name
    folder.mkdir()
    fit = {"u": 91046.86, "v": 5.42, "bit_nm_assumed": 277.662, "chi2_per_dof": 1.0, "measured_span_mm": [25.95, 58.05],
           "angle_sigma_measured_span_deg": 0.2, "media": media, **fit}
    (folder / "summary.json").write_text(json.dumps({"fit": fit}), encoding="utf-8")
    (folder / "targets.csv").write_text("header\n" + "row\n" * rungs, encoding="utf-8")
    return folder


UNVALIDATED = dict(completion_status="correction_unvalidated", correction_file="correction.json", varying_pitch=True,
                   correction_validation=dict(points=90, independent_checks=0, probe_limit="time", repeat_cv_rms_deg=0.43))


@pytest.mark.parametrize("status", guide.UNUSABLE_CORRECTION)
def test_latest_stops_at_a_newer_run_with_an_unusable_correction(tmp_path, status):
    old = run(tmp_path, "geo-E-20261214-100000")
    new = run(tmp_path, "geo-E-20261215-100000", **{**UNVALIDATED, "completion_status": status})
    with pytest.raises(ValueError) as stopped:
        guide.resolve_geo("latest", "cd", str(tmp_path))
    assert old.name in str(stopped.value) and new.name in str(stopped.value)
    assert guide.resolve_geo(str(old), "cd", str(tmp_path)) == str(old / "summary.json")


def test_latest_says_why_when_there_is_no_other_run(tmp_path):
    new = run(tmp_path, "geo-E-20261215-100000", **UNVALIDATED)
    with pytest.raises(ValueError, match="independent checks") as stopped:
        guide.resolve_geo("latest", "cd", str(tmp_path))
    assert new.name in str(stopped.value) and "simulated" not in str(stopped.value)


def test_latest_is_unchanged_by_older_other_media_and_simulated_runs(tmp_path):
    run(tmp_path, "geo-E-20261213-100000", **UNVALIDATED)
    good = run(tmp_path, "geo-E-20261214-100000")
    run(tmp_path, "geo-E-20261215-100000", **{**UNVALIDATED, "media": "dvd"})
    run(tmp_path, "geo-SIM-cav-20261215-110000", **UNVALIDATED)
    assert guide.resolve_geo("latest", "cd", str(tmp_path)) == str(good / "summary.json")


def test_the_install_refusal_names_the_correction_not_the_ladder(tmp_path):
    timed_out = guide.install_blocker(str(run(tmp_path, "geo-E-20261215-100000", **UNVALIDATED) / "summary.json"))
    failed = {**UNVALIDATED, "correction_validation": dict(points=90, independent_checks=20, independent_rms_deg=0.9)}
    failed = guide.install_blocker(str(run(tmp_path, "geo-E-20261215-110000", **failed) / "summary.json"))
    few = guide.install_blocker(str(run(tmp_path, "geo-E-20261215-120000", completion_status="correction_incomplete") / "summary.json"))
    ladder = guide.install_blocker(str(run(tmp_path, "geo-E-20261215-130000", completion_status="candidates_exhausted") / "summary.json"))
    assert "time" in timed_out and "did not pass" in failed and "too few repeated points" in few
    assert "exhausted its candidates" in ladder
    assert not any("exhausted" in text for text in (timed_out, failed, few))


def test_the_new_messages_are_translated(tmp_path):
    old, new = run(tmp_path, "geo-E-20261214-100000"), run(tmp_path, "geo-E-20261215-100000", **UNVALIDATED)
    with pytest.raises(ValueError) as both:
        guide.resolve_geo("latest", "cd", str(tmp_path))
    texts = [str(both.value), guide.install_blocker(str(new / "summary.json"))]
    i18n.use("zh")
    try:
        chinese = [i18n.tr(text) for text in texts]
    finally:
        i18n.use("en")
    assert old.name in chinese[0] and new.name in chinese[0]
    assert all("独立检查" in text and "measure" not in text.lower() for text in chinese)


def test_the_library_is_told_the_reason_only_for_an_unusable_correction(tmp_path):
    good = run(tmp_path, "geo-E-20261214-100000")
    bad = run(tmp_path, "geo-E-20261215-100000", **UNVALIDATED)
    issues = {r.path: webui_catalog.calibration_issue(r, {}) for r in guide.scan(str(tmp_path))}
    said, other = issues[str(bad)], issues[str(good)] or {}
    assert said["completion_status"] == "correction_unvalidated"
    assert said["correction_validation"]["probe_limit"] == "time"
    assert not {"completion_status", "correction_validation"} & other.keys()
