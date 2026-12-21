"""The photo reader's faster sums give the very numbers the plain ones gave."""
import cv2
import numpy as np
import pytest
from scipy.ndimage import uniform_filter1d

from discprobe import pcal


def plain_votes(x, y, dx, dy, ts, x0, y0, cell, nx, ny):
    X, Y = x[:, None] + dx[:, None] * ts[None, :], y[:, None] + dy[:, None] * ts[None, :]
    ix, iy = ((X - x0) / cell).astype(np.int32).ravel(), ((Y - y0) / cell).astype(np.int32).ravel()
    ok = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
    return np.bincount(iy[ok] * nx + ix[ok], minlength=nx * ny).reshape(ny, nx).astype(np.float32)


@pytest.mark.parametrize("h, w, n", [(450, 600, 1000), (600, 450, 201), (333, 600, 64), (90, 600, 65)])
@pytest.mark.parametrize("q", [1.0, 0.54])
def test_line_votes_match_a_plain_count(h, w, n, q):
    rng = np.random.default_rng(n)
    side = max(h, w)
    angle = rng.uniform(0, 2 * np.pi, n)
    x, y = rng.uniform(-side, 1.5 * side, n).astype(np.float32), (rng.uniform(-side, 1.5 * side, n) / q).astype(np.float32)
    dx, dy = np.cos(angle).astype(np.float32), np.sin(angle).astype(np.float32)
    dx[0], dy[0] = 1, 0                                                  # along an axis, on cell borders
    ts = np.concatenate([np.arange(-.8 * side, -8, 1.5), np.arange(8, .8 * side, 1.5)]).astype(np.float32)
    for grid in ((-2. * side, -4. * side, 2., 2 * side, 4 * side), (x[0], y[0], 2., side // 3, side // 5)):
        plain, fast = plain_votes(x, y, dx, dy, ts, *grid), pcal._line_votes(x, y, dx, dy, ts, *grid)
        assert fast.dtype == plain.dtype and plain.any() and np.array_equal(plain, fast)


@pytest.mark.parametrize("missing", [0, .3, .5, .9, 1])
def test_ring_means_match_the_running_mean(missing):
    rng = np.random.default_rng(int(10 * missing))
    pol = np.log(rng.uniform(0, 255, (730, 720, 3)) + 2).astype(np.float32)
    pol[:50] -= 99 * rng.random((50, 720, 3)).astype(np.float32)         # blended with the fill past the photo's edge
    pol[rng.random((730, 720)) < missing] = np.nan
    m = np.isfinite(pol)
    s = uniform_filter1d(np.where(m, pol, 0).astype(np.float32), size=30, axis=1, mode="wrap")
    d = uniform_filter1d(m.astype(np.float32), size=30, axis=1, mode="wrap")
    plain, fast = np.where(d > .5, s / np.maximum(d, 1e-3), np.nan)[:, ::15], pcal._ring_means(pol)
    assert fast.dtype == plain.dtype and np.array_equal(plain, fast, equal_nan=True)


def test_polar_sample_matches_one_whole_projection():
    """The projection is made a few rows at a time; positions, gaps and clipped samples stay the same."""
    rng = np.random.default_rng(5)
    image = np.log(rng.uniform(0, 255, (300, 400, 3)) + 2).astype(np.float32)
    H = np.array([[3.1, .2, 190], [-.1, 2.9, 160], [1e-4, -2e-4, 1.]])
    for radii, n in ((np.arange(23.5, 60., .05), 720), (np.arange(25.5, 58., .25), 3600)):
        th = np.arange(n) * 2 * np.pi / n
        x, y = radii[:, None] * np.cos(th), radii[:, None] * np.sin(th)
        w = H[2, 0] * x + H[2, 1] * y + H[2, 2]
        u, v = (((H[i, 0] * x + H[i, 1] * y + H[i, 2]) / w).astype(np.float32) for i in (0, 1))
        plain = cv2.remap(image, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(-1e3,) * 3)
        plain[(plain[..., 0] < -100) | (plain.max(-1) > np.log(250.))] = np.nan
        assert np.isnan(plain).any() and np.array_equal(plain, pcal.polar_sample(image, H, radii, thetas=th), equal_nan=True)
