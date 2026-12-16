"""The photo reader's faster sums give the very numbers the plain ones gave."""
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
