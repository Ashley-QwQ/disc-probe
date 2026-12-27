"""A geometry measured to the end whose repeat reads disagree is too noisy, not "stopped early"."""
import argparse
import json

import pytest

from discprobe import guide, i18n, webui_catalog


def _run(tmp_path, cv, chi2=1613.0, rungs=64, **changes):
    folder = tmp_path / "geo-sr0-20261227-013505"
    folder.mkdir()
    fit = {"u": 1.0, "v": 1.0, "chi2_per_dof": chi2, "measured_span_mm": [24.49, 57.25], "varying_pitch": True,
           "angle_sigma_measured_span_deg": 0.1, "completion_status": "target_reached", "correction_file": "correction.json",
           "correction_validation": {"residual_rms_deg": 0.3, "residual_max_deg": 0.9, "repeat_cv_rms_deg": cv, "independent_rms_deg": 0.66,
                                     "independent_checks": 17, "elapsed_s": 900.0, "thin_intervals_mm": []}}
    summary = {"fit": {**fit, **changes.pop("fit", {})}, **changes}
    (folder / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    (folder / "targets.csv").write_text("lba,residual_deg,sigma_deg\n" + "1,2,0.3\n" * rungs, encoding="utf-8")
    return guide.scan(str(tmp_path))[0]


def test_a_finished_noisy_run_is_too_noisy_and_still_not_used(tmp_path):
    run = _run(tmp_path, 0.75)
    assert run.quality() == "too noisy"
    assert guide.result_verdict(run) == "too_noisy"
    assert run.describe().endswith("(too noisy)")
    assert not run.geo_complete() and not run.reliable()       # no gate opens because of the new name
    assert webui_catalog.measurement(run)["correction_validation"]["repeat_cv_rms_deg"] == 0.75


@pytest.mark.parametrize("changes", [
    {"stopped": "interrupted"}, {"rungs": 5}, {"fit": {"completion_status": "candidates_exhausted"}},
    {"fit": {"correction_validation": {}}}, {"fit": {"completion_status": "correction_unvalidated"}}])
def test_a_run_that_really_broke_off_keeps_its_name(tmp_path, changes):
    assert _run(tmp_path, 0.75, **changes).quality() == "stopped early"


def test_a_quiet_run_is_unchanged(tmp_path):
    run = _run(tmp_path, 0.3)
    assert run.quality() == "usable" and run.geo_complete()


@pytest.mark.parametrize("speed", [5540, None])            # 4x, and "keep"
def test_the_terminal_does_not_offer_a_noisy_run_for_a_picture(tmp_path, speed):
    run = _run(tmp_path, 0.75)
    args = argparse.Namespace(drive="/dev/sr0", media="dvd", speed=speed, out=str(tmp_path), sim=None)
    text = "\n".join(str(line) for line in guide.after_geo(args, run.fit, run.path))
    assert "too noisy to rely on" in text and "--speed" in text
    assert " image " not in text


def test_chinese(tmp_path):
    before = i18n.active()
    i18n.use("zh")
    try:
        assert "噪声太大" in i18n.tr(_run(tmp_path, 0.75).describe())
    finally:
        i18n.use(before)
