"""Compare every score, including unsuccessful candidates, with the ordinary CPU reader."""
import cv2
import numpy as np
import pytest

from discprobe import pcal, photo


def both(monkeypatch, func, *args, **opts):
    monkeypatch.setattr(pcal, "SPARSE", False)
    original = func(*args, **opts)
    monkeypatch.setattr(pcal, "SPARSE", True)
    return original, func(*args, **opts)


@pytest.mark.parametrize('y0', [-90., 0., 167., 344., 500.])
def test_vote_crop_keeps_the_whole_blurred_field(y0):
    rng = np.random.default_rng(4)
    x, y, dx, dy = rng.uniform(-1, 1, (4, 101)).astype(np.float32)
    args = x * 50, y * 30 + y0, dx, dy, np.arange(-40, 41, 1.5, dtype=np.float32), -60., 0., 1., 121, 351
    full = pcal._line_votes(*args)
    cropped, top = pcal._line_votes(*args, crop=True)
    assert len(cropped) < len(full)
    rebuilt = np.zeros_like(full)
    rebuilt[top:top + len(cropped)] = cv2.GaussianBlur(cropped, (0, 0), 1.2)
    assert np.array_equal(rebuilt, cv2.GaussianBlur(full, (0, 0), 1.2))


def test_hough_candidate_and_centre(monkeypatch):
    grey = np.random.default_rng(23).random((107, 135), dtype=np.float32)
    a, b = both(monkeypatch, pcal.concentric_hough, grey, max_edges=300)
    for k in a:
        assert np.array_equal(a[k], b[k])


def test_ring_means_at_mask_boundary(monkeypatch):
    rng = np.random.default_rng(5)
    pol = rng.uniform(-99, 5.6, (35, 720, 3)).astype(np.float32)
    pol[rng.random(pol.shape) < .5] = np.nan
    pol[0] = np.nan
    pol[1, :, :] = 1.
    a, b = both(monkeypatch, pcal._ring_means, pol)
    assert np.array_equal(a, b, equal_nan=True)


@pytest.mark.parametrize("kind", ["pn", "empty", "dense", "one"])
def test_scan_every_peak(monkeypatch, kind):
    rng = np.random.default_rng(120)
    radii = np.arange(25.5, 58.01, .25)
    t = pcal._template_f(pcal.design_burn(), radii)
    g = rng.normal(size=(3, *t.shape)).astype(np.float32)
    mask = rng.random(t.shape) > .2
    mask[:, :800] = False
    g *= mask
    if kind == "dense":
        t = g[0]
    elif kind in ("empty", "one"):
        t[:] = 0
        if kind == "one":
            t[34] = g[0, 34]
    ls = np.array([-201.4, -82.5, -45., -1.e-6, 0., .6, 45., 82.5, 209.])
    a, b = both(monkeypatch, pcal.scan_L, g, mask, t, radii, ls)
    assert np.array_equal(a, b)


def test_same_rules_separate_cache(monkeypatch):
    a, b = both(monkeypatch, photo._reading_key, "abc", pcal.design_burn())
    assert "sparse" not in a
    assert b == dict(a, sparse=True)
