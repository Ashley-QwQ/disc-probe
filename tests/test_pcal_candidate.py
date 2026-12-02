"""Synthetic checks for the photo reader's opt-in rules and its v1 default.

RIM_POWER_FLOOR: the rim search's running RMS no longer turns rounding negatives into NaN.
VOTE_COVERAGE_MASK: a cell's coverage is the usable-pixel mask, so stripes in green or blue still vote.
Synthetic data, no photos.
"""
import importlib.util
import warnings

import numpy as np
import pytest
from scipy.ndimage import uniform_filter1d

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


@pytest.mark.parametrize("selected,version,sign", [
    (None, pcal.DEFAULT_READER, {"v1": 1, "v2": -1}[pcal.DEFAULT_READER]),
    ("v1", "v1", 1),
    ("v2", "v2", -1),
])
@pytest.mark.parametrize("candidate", [False, True])
def test_select_reader(monkeypatch, selected, version, sign, candidate):
    monkeypatch.delenv("DISCPROBE_PCAL_READER", raising=False)
    monkeypatch.delenv("DISCPROBE_PCAL_CANDIDATE", raising=False)
    if selected is not None:
        monkeypatch.setenv("DISCPROBE_PCAL_READER", selected)
    if candidate:
        monkeypatch.setenv("DISCPROBE_PCAL_CANDIDATE", "1")
    spec = importlib.util.spec_from_file_location("discprobe._test_reader", pcal.__file__)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    assert reader.reader_version() == version + ("-candidate" if candidate else "")
    assert reader.SUBSAMPLE_SIGN == (-1 if candidate else sign)
    assert (reader.RIM_POWER_FLOOR, reader.VOTE_COVERAGE_MASK,
            reader.FOCAL_INITIAL, reader.TEMPLATE_ANTIALIAS) == (candidate,) * 4


def test_invalid_reader_selection(monkeypatch):
    monkeypatch.setenv("DISCPROBE_PCAL_READER", "v3")
    spec = importlib.util.spec_from_file_location("discprobe._test_reader", pcal.__file__)
    reader = importlib.util.module_from_spec(spec)
    with pytest.raises(ValueError, match="DISCPROBE_PCAL_READER must be v1 or v2"):
        spec.loader.exec_module(reader)


@pytest.mark.parametrize("flag,value", [("SUBSAMPLE_SIGN", -1), ("RIM_POWER_FLOOR", True), ("VOTE_COVERAGE_MASK", True),
                                         ("FOCAL_INITIAL", True), ("TEMPLATE_ANTIALIAS", True)])
def test_any_candidate_rule_marks_the_reading(monkeypatch, flag, value):
    for name, off in (("_READER", "v1"), ("CANDIDATE", False), ("SUBSAMPLE_SIGN", 1),
                      ("RIM_POWER_FLOOR", False), ("VOTE_COVERAGE_MASK", False),
                      ("FOCAL_INITIAL", False), ("TEMPLATE_ANTIALIAS", False)):
        monkeypatch.setattr(pcal, name, off)
    assert pcal.reader_version() == "v1"
    monkeypatch.setattr(pcal, flag, value)
    assert pcal.reader_version() == "v1-candidate"


def test_focal_initial_recovers_the_projected_centre(monkeypatch):
    tp = pcal.tp
    focal, cx, cy = 750, 600, 450
    K = np.array([[focal, 0, cx], [0, focal, cy], [0, 0, 1]])
    tilt = np.deg2rad(30)
    H = K @ np.array([[np.cos(tilt), 0, 6], [0, -1, -12], [-np.sin(tilt), 0, 165]])
    Hinv = np.linalg.inv(H)
    ellipse = tp.conic_ellipse(Hinv.T @ np.diag([1 / 60**2, 1 / 60**2, -1]) @ Hinv)
    hub = np.array(ellipse[:2])
    design = pcal.design_burn()
    image = np.zeros((2 * cy, 2 * cx, 3), np.float32)
    monkeypatch.setattr(pcal, "concentric_hough", lambda *a, **kw:
                        dict(score=1., q=1., ang=0., centre=hub / 2, A=np.eye(2), rad=np.array([])))
    monkeypatch.setattr(pcal, "outer_ellipses", lambda *a: [ellipse])

    def polar(lg, H, radii, *, thetas):
        profile = np.exp(-((radii - 500) / 2)**2)
        return np.broadcast_to(profile[:, None, None], (len(radii), len(thetas), 3))

    monkeypatch.setattr(pcal, "polar_sample", polar)
    monkeypatch.setattr(pcal, "FOCAL_INITIAL", False)
    v1, info = pcal.initial_h(image, image, design, focal)
    assert np.array_equal(v1[0], tp.perspective_h(ellipse, hub, 0., False))
    without_focal, _ = pcal.initial_h(image, image, design, None)
    assert np.array_equal(v1, without_focal)

    monkeypatch.setattr(pcal, "FOCAL_INITIAL", True)
    candidate, new_info = pcal.initial_h(image, image, design, focal)
    true_centre = H[:2, 2] / H[2, 2]
    assert np.linalg.norm(hub - true_centre) > 20
    assert min(np.linalg.norm(guess[:2, 2] / guess[2, 2] - true_centre) for guess in candidate[:2]) < 0.01
    assert np.array_equal(candidate[-len(v1):], v1)
    assert new_info == info
    missing_focal, _ = pcal.initial_h(image, image, design, None)
    assert np.array_equal(missing_focal, v1)


def test_template_antialias_averages_both_sides_of_a_chip_edge(monkeypatch):
    radii = np.array([40., 50.])
    design = pcal.Design("step", lambda r, t: t % (2 * np.pi) < np.pi)
    point = design.template(radii)

    def highpass(template):
        return template - uniform_filter1d(template, 121, axis=1, mode="wrap")

    monkeypatch.setattr(pcal, "TEMPLATE_ANTIALIAS", False)
    assert np.array_equal(pcal._template_f(design, radii), highpass(point))
    monkeypatch.setattr(pcal, "TEMPLATE_ANTIALIAS", True)
    expected = point.copy()
    expected[:, [0, pcal.NT // 2]] = 0.5
    assert np.array_equal(pcal._template_f(design, radii), highpass(expected))
