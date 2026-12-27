"""timing says when the angle falls apart between two places, which the jitter at one spot cannot show."""
from argparse import Namespace

import pytest

from discprobe import guide, i18n, webui_catalog


def target(std=0.7, period=25.917, coherence=0.999, **extra):
    return {"ref": {"period_ms": period, "coherence": coherence}, "phase": {"std_deg": std, "mean_deg": 10.0}, **extra}


def summary(targets, mode="CAV", jitter=0.35):
    zones = [{"period_ms": 25.917, "jitter_deg": jitter} for _ in range(3)]
    return {"args": {"speed": 4155}, "period": {"rotation": {"mode": mode}, "zones": zones}, "phase": {"targets": targets}}


def args(tmp_path):
    return Namespace(drive="E:", sim=None, media="dvd", speed=4155, sectors=1, transport="auto", out=str(tmp_path))


# SydneyOwl's Slimtype DS8A3S at 3x, DIS #107: 0.32-0.37 deg at each spot, 80.3 deg between two of them,
# where the reference period came out as a quarter of the 2x turn.
SLIMTYPE_3X = [target(), target(), target(), target(80.3, 8.340, 0.5328), target()]
NO_PERIOD = {"ref": {"coherence": 0.3}, "error": "reference has no clear period; try a fixed speed and measure again"}


@pytest.mark.parametrize("targets, bad", [
    (SLIMTYPE_3X, 1),
    ([target(18.95), NO_PERIOD, NO_PERIOD, target(), target()], 2),
    ([target(102.8)] * 5, 5),
    ([target(period=8.340)] + [target()] * 4, 1),
])
def test_a_speed_that_scatters_is_called_out(tmp_path, targets, bad):
    s = summary(targets)
    assert guide.unsteady_places(s) == (bad, 5)
    text = "\n".join(guide.after_timing(args(tmp_path), s))
    assert "do not measure at this speed" in text and f"{bad} of 5 places" in text
    assert " timing --drive E: " in text and text.endswith("--speed 3324") and " geo " not in text and "looks usable" not in text


@pytest.mark.parametrize("targets", [
    [target(0.735), target(1.358), target(0.9)],          # the same drive at 2x, which measured well
    [target(5.4), target(4.2)],                           # the noisiest good run in our own records
    [target(period=25.917 * 1.002)] * 3,                  # slow drift
    [target(), {"error": "not enough usable reads"}],     # a bad spot on the disc, not the speed
    [],                                                   # stopped before this test
])
def test_a_good_speed_is_left_alone(tmp_path, targets):
    s = summary(targets)
    assert guide.unsteady_places(s)[0] == 0
    text = "\n".join(guide.after_timing(args(tmp_path), s))
    assert "This drive looks usable" in text and " geo " in text


def test_a_drive_that_is_not_cav_keeps_its_own_advice(tmp_path):
    s = summary(SLIMTYPE_3X, mode="CLV")
    assert guide.unsteady_places(s) == (0, 0)
    assert "not CAV" in "\n".join(guide.after_timing(args(tmp_path), s))


def run_of(s, tmp_path):
    return Namespace(kind="timing", stopped=None, media="dvd", summary=s, fit={}, path=str(tmp_path / "timing-E"), simulated=False,
                     rotation=lambda: "CAV")


def test_the_web_page_offers_another_speed_without_blocking(tmp_path):
    bad, good = run_of(summary(SLIMTYPE_3X), tmp_path), run_of(summary([target()] * 5), tmp_path)
    assert (guide.result_verdict(bad), guide.result_verdict(good)) == ("usable", "good")
    assert webui_catalog.measurement_retry(bad, args(tmp_path), [], {}, None)["retry_kind"] == "noisy"
    assert webui_catalog.measurement_retry(good, args(tmp_path), [], {}, None) == {}


def test_the_verdict_is_translated(tmp_path):
    i18n.use("zh")
    try:
        for jitter in (0.35, None):
            line = i18n.tr(guide.after_timing(args(tmp_path), summary(SLIMTYPE_3X, jitter=jitter))[0])
            assert line.startswith("结论：别用这个速度测") and "5 处里有 1 处" in line
    finally:
        i18n.use("en")
