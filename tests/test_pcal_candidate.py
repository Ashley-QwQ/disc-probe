"""Two candidate rules of the photo reader (DISCPROBE_PCAL_CANDIDATE=1), and the default staying v1.

RIM_POWER_FLOOR: the rim search's running RMS no longer turns rounding negatives into NaN.
VOTE_COVERAGE_MASK: a cell's coverage is the usable-pixel mask, so stripes in green or blue still vote.
Synthetic data, no photos.
"""
import warnings

import numpy as np
import pytest

from discprobe import pcal
from test_pcal_assist import synthetic_polar


def zero_tail_profile():
    """Noise, then exact zeros, as past the photo's edge. The running mean of squares dips below zero there."""
    prof = np.zeros((1, 300))
    prof[0, :150] = np.random.default_rng(0).normal(0, 3, 150)
    return prof


def test_v1_running_rms_has_nan_past_the_edge(monkeypatch):
    monkeypatch.setattr(pcal, "RIM_POWER_FLOOR", False)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        loc = pcal._local_rms(zero_tail_profile())
    assert np.isnan(loc).any()
    assert np.isnan(np.percentile(loc, 90, axis=1)).all()   # the sector's threshold is lost with it


def test_candidate_running_rms_is_finite_and_otherwise_unchanged(monkeypatch):
    prof = zero_tail_profile()
    monkeypatch.setattr(pcal, "RIM_POWER_FLOOR", False)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        old = pcal._local_rms(prof)
    monkeypatch.setattr(pcal, "RIM_POWER_FLOOR", True)
    new = pcal._local_rms(prof)
    assert np.isfinite(new).all()
    ok = np.isfinite(old)
    assert np.array_equal(new[ok], old[ok])
    assert (new[~ok] == 0).all()


def read_votes(G, good, design, radii, T, L, c):
    return pcal.votes(G, T, radii, design.zones, c, L, nsec=12, half_win_deg=2.0, good=good)


@pytest.mark.parametrize("dead", [0, 1])
def test_candidate_votes_with_stripes_in_one_channel_only(monkeypatch, dead):
    """Red flat (dead=0) or green flat (dead=1): v1 loses every cell when red is the flat one."""
    L, c = 33.42, 3.6
    design, radii, G, good, T = synthetic_polar(L, c)
    flat = G.copy()
    flat[dead] = 0
    monkeypatch.setattr(pcal, "VOTE_COVERAGE_MASK", False)
    v1 = read_votes(flat, good, design, radii, T, L, c)
    monkeypatch.setattr(pcal, "VOTE_COVERAGE_MASK", True)
    cand = read_votes(flat, good, design, radii, T, L, c)
    full = read_votes(G, good, design, radii, T, L, c)
    assert len(cand) == len(full) > 0
    assert len(v1) == (0 if dead == 0 else len(full))


def test_candidate_votes_match_v1_when_red_is_live(monkeypatch):
    L, c = -12.0, 1.0
    design, radii, G, good, T = synthetic_polar(L, c)
    monkeypatch.setattr(pcal, "VOTE_COVERAGE_MASK", False)
    v1 = read_votes(G, good, design, radii, T, L, c)
    monkeypatch.setattr(pcal, "VOTE_COVERAGE_MASK", True)
    assert read_votes(G, good, design, radii, T, L, c) == v1


def test_candidate_votes_still_skip_unusable_cells(monkeypatch):
    L, c = 20.0, 5.0
    design, radii, G, good, T = synthetic_polar(L, c)
    good = np.zeros_like(good)
    monkeypatch.setattr(pcal, "VOTE_COVERAGE_MASK", True)
    assert read_votes(G * 0, good, design, radii, T, L, c) == []


def test_the_default_is_v1():
    if pcal.CANDIDATE:
        pytest.skip("DISCPROBE_PCAL_CANDIDATE=1 is set")
    assert (pcal.SUBSAMPLE_SIGN, pcal.RIM_POWER_FLOOR, pcal.VOTE_COVERAGE_MASK) == (1, False, False)


@pytest.mark.parametrize("flag,value", [("SUBSAMPLE_SIGN", -1), ("RIM_POWER_FLOOR", True), ("VOTE_COVERAGE_MASK", True)])
def test_any_candidate_rule_marks_the_reading(monkeypatch, flag, value):
    for name, off in (("SUBSAMPLE_SIGN", 1), ("RIM_POWER_FLOOR", False), ("VOTE_COVERAGE_MASK", False)):
        monkeypatch.setattr(pcal, name, off)
    assert pcal.reader_version() == "v1"
    monkeypatch.setattr(pcal, flag, value)
    assert pcal.reader_version() == "v1-candidate"
