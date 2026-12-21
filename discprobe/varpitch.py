"""Radius-dependent angle residuals. No device access; degrees throughout.

The extrapolation envelope is an assumption, not a proof for arbitrary media.
Independent repeated probes choose smoothing; unsampled gaps remain explicit.
"""
from __future__ import annotations

import numpy as np
from scipy.interpolate import UnivariateSpline

MIN_POINTS = 7
TRIGGER_CHI2 = 4.0
TRIGGER_RMS_DEG = 0.35
CURVATURE_FLOOR = 60.0  # deg/mm^2, conservative against the I218 inner bend
PROBE_GAP_MM = 0.35        # first-round spacing; geo uses DVD_LOO_PROBE_GAP_MM for a DVD with leave-one-out refinement
# 0.35 mm took about 200 measurements, 21 of a 30-minute geo on a GH70N (2026-11-22). With read times fitted to
# that run, 0.7 mm finished every simulated bent DVD by itself about 9 minutes sooner (truth rms +0.014 deg low
# noise, +0.028 deg high noise), and a replay of the run went from 30.5 to 21.6 minutes (two reviews,
# 2026-12-05). CD, angular BD and the slope rule have no such evidence and keep 0.35 mm.
DVD_LOO_PROBE_GAP_MM = 0.7
MIN_PROBE_GAP_MM = 0.025
LOO_ERROR_DEG = 0.5


def exceeds_noise(targets, chi2, radii):
    """Require excess residuals and corroboration across neighbouring radii."""
    if len(targets) < MIN_POINTS or chi2 <= TRIGGER_CHI2 or np.ptp(radii) < 5.:
        return False
    residual = np.array([t['residual_deg'] for t in targets])
    sigma = np.array([t['sigma_deg'] for t in targets])
    if (np.max(abs(residual)) >= 90
            or np.mean(residual ** 2) <= max(TRIGGER_RMS_DEG ** 2, 4 * np.mean(sigma ** 2))):
        return False

    # Keep the measured scatter of each block and guard against a spuriously
    # quiet block by using at least the typical standard error in this run.
    counts = np.sqrt([t.get('used') or 24 for t in targets])
    scatter = np.array([t.get('std_deg', s * count) for t, s, count in zip(targets, sigma, counts)])
    sem = scatter / counts
    noise = np.maximum(sigma, np.maximum(sem, np.median(sem)))
    order = np.argsort(radii)
    gap = np.diff(np.asarray(radii)[order])
    y = residual[order]
    noise = noise[order]
    z = y / noise
    neighbours = (gap >= .02) & (gap <= 8.)
    common = neighbours & (y[:-1] * y[1:] > 0)
    amplitude = (abs(y[:-1]) + abs(y[1:])) / 2
    individual = np.minimum(abs(z[:-1]), abs(z[1:]))
    combined = abs(z[:-1] + z[1:]) / np.sqrt(2)
    # Adjacent rungs must independently support a common deviation. Single
    # outlying rungs, the tight reference pair and gaps across most of the disc
    # cannot establish a bend. Quiet reads can resolve a smaller common offset.
    if np.median(scatter) < .55:
        return bool(np.any(common & (amplitude >= .55) & (individual >= .9) & (combined >= 3.5)))

    # A steep feature can leave opposite-sign residuals at its edges. Require
    # both edges and excess scatter at a third rung before asking for closer
    # turn checks. Never use a turn-sized residual as evidence for a bend.
    steep = neighbours & (np.minimum(abs(y[:-1]), abs(y[1:])) >= 4.) & (y[:-1] * y[1:] < 0)
    if np.any(steep) and np.count_nonzero(abs(y) >= np.maximum(1., 2 * noise)) >= 3:
        return True

    # Local changes between rungs reveal noise that can be missed within a
    # block. Pool the within-block and local estimates on the log scale so a
    # gradual real slope does not set the entire noise floor.
    local = neighbours & (gap <= 3.)
    scatter_ratio = abs(np.diff(y))[local] / np.hypot(noise[:-1], noise[1:])[local]
    scale = np.sqrt(max(1., np.median(scatter_ratio) / .67449)) if len(scatter_ratio) >= 4 else 1.
    # A broader coherent trend can corroborate a smaller local deviation.
    # Clip outliers before calculating this spatial correlation.
    clipped = np.clip(z, -3., 3.)
    weight = np.exp(-gap / 3) * neighbours
    product = np.sum(weight * clipped[:-1] * clipped[1:])
    power = np.sum(weight * (clipped[:-1] ** 2 + clipped[1:] ** 2) / 2)
    coherence = max(0., product / max(1., power))
    return bool(np.any(common & (amplitude + .5 * coherence >= 1.2)
                       & (individual >= 1.3 * scale) & (combined >= 3 * scale)))


def refinement_mask(points, *, loo=False):
    """Mark intervals for another round of measurements."""
    if loo and len(points) < 5:
        return np.zeros(max(0, len(points) - 1), dtype=bool)
    first = np.array([p['first']['phi_deg'] for p in points])
    again = np.array([p['again']['phi_deg'] for p in points])
    mean = (first + again) / 2
    # For equal independent reads, the repeat difference has twice the
    # scatter of their mean. Use the median as a pooled estimate and keep
    # large local differences and the within-block uncertainty as floors.
    repeat = abs(first - again) / 2
    block = np.array([np.hypot(p['first']['sigma_deg'], p['again']['sigma_deg']) / 2 for p in points])
    noise = np.maximum(block, np.maximum(repeat, np.median(repeat) / .67449))
    radius = [p['radius_mm'] for p in points]
    if loo:
        return _loo_refinement_mask(np.asarray(radius), mean, noise)
    refine = abs(np.diff(mean)) > np.maximum(1., 3 * np.hypot(noise[:-1], noise[1:]))

    gap = np.diff(radius)
    left, right = gap[:-1], gap[1:]
    w = right / (left + right)
    line = w * mean[:-2] + (1 - w) * mean[2:]
    line_noise = np.hypot(w * noise[:-2], (1 - w) * noise[2:])
    corner = abs(mean[1:-1] - line) > np.maximum(8 * w * left, 3 * np.hypot(noise[1:-1], line_noise))
    for i in np.flatnonzero(corner):
        refine[max(0, i - 1):i + 3] = True
    return refine


def _loo_refinement_mask(radius, mean, noise):
    refine = np.zeros(len(radius) - 1, dtype=bool)
    for i in range(2, len(radius) - 2):
        neighbours = [i - 2, i - 1, i + 1, i + 2]
        x = radius[neighbours] - radius[i]
        # Lagrange weights at the omitted radius, including uneven spacing
        # after earlier rounds. The same weights propagate the read noise.
        weights = np.empty(4)
        for j, offset in enumerate(x):
            others = np.delete(x, j)
            weights[j] = np.prod(-others / (offset - others))
        prediction = weights @ mean[neighbours]
        error_noise = np.hypot(noise[i], np.linalg.norm(weights * noise[neighbours]))
        if abs(mean[i] - prediction) > max(LOO_ERROR_DEG, 3 * error_noise):
            refine[i - 1:i + 1] = True
    return refine


class Bend:
    """Smooth current residual, with tangent continuation and growing reach error."""
    def __init__(self, radius, residual, sigma):
        order = np.argsort(radius)
        x, y, s = (np.asarray(a)[order] for a in (radius, residual, sigma))
        # Very close initial rungs constrain the base geometry, not spline curvature.
        keep = np.r_[True, np.diff(x) > 0.02]
        self.x, self.y, self.sigma = x[keep], y[keep], s[keep]
        degree = min(3, len(self.x) - 1)
        self.spline = UnivariateSpline(self.x, self.y, w=1 / self.sigma, k=degree, s=len(self.x))
        self.tangent = self.spline.derivative()
        # Model error dominates the small constant-pitch covariance. Cache
        # these spline terms for the subsequent candidate searches.
        self.curvature = CURVATURE_FLOOR
        if degree >= 2:
            self.curvature = max(self.curvature, float(np.max(abs(self.spline.derivative(2)(self.x)))) * 2)
        self.noise = float(np.median(self.sigma))

    def __call__(self, radius):
        x = np.asarray(radius)
        edge = np.clip(x, self.x[0], self.x[-1])
        return self.spline(edge) + self.tangent(edge) * (x - edge)

    def uncertainty(self, radius):
        d = float(np.min(abs(self.x - radius)))
        outside = max(self.x[0] - radius, radius - self.x[-1], 0.)
        return self.noise + self.curvature * (outside ** 2 + 0.15 * d ** 2) + 2 * self.noise * outside


def repeated_spline(radius, first, again, sigma):
    """Two-way repeat CV: fit A, predict B and vice versa, then fit their mean.

    The repeats are not extra independent radii. Scores include repeat read noise;
    report those scores separately from training residuals and coverage.
    """
    order = np.argsort(radius)
    x, a, b, sig = (np.asarray(v)[order] for v in (radius, first, again, sigma))
    scores = []
    for factor in (0., .03, .1, 0.25, 0.5, 1., 2., 4., 8., 16.):
        sa = UnivariateSpline(x, a, w=1 / sig, s=factor * len(x))
        sb = UnivariateSpline(x, b, w=1 / sig, s=factor * len(x))
        score = float(np.mean(np.r_[(sa(x) - b) ** 2, (sb(x) - a) ** 2]))
        scores.append((score, factor))
    score, factor = min(scores)
    mean = (a + b) / 2
    spline = UnivariateSpline(x, mean, w=np.sqrt(2) / sig, s=factor * len(x))
    residual = mean - spline(x)
    t, c, k = spline._eval_args
    return dict(t=t.tolist(), c=c.tolist(), k=int(k)), {
        'smoothing_factor': factor, 'repeat_cv_rms_deg': float(np.sqrt(score)),
        'repeat_difference_rms_deg': float(np.sqrt(np.mean((a - b) ** 2))),
        'residual_rms_deg': float(np.sqrt(np.mean(residual ** 2))),
        'residual_max_deg': float(np.max(abs(residual))),
        'cv_scores': [{'factor': f, 'rms_deg': float(np.sqrt(e))} for e, f in scores],
    }


# Robust choice for under-stated noise (2026-12-14). A user's DVD-RW (GH24NSB0) read single LBAs up to 1 deg
# off their neighbours with both repeats agreeing, and repeats elsewhere disagreeing by up to 0.8 deg against a
# stated 0.15-0.2 deg. Repeat CV compares reads of the same LBA, so it cannot see the first kind of error; the
# spline placed five knots in 1.4 mm and swung 0.78 deg (1.2 deg/mm) across the picture. When the probes scatter
# more than their stated noise, refit with local repeat scatter as weights and smoothing chosen at unseen radii,
# fit a low-degree polynomial, and let the independent checks choose; the smoother curve wins a tie.
# Replay of five real runs and 36 simulated ones: D:/dp-dev/research/varpitch-robust-1214/RESULTS.md.
NOISE_Z = 2.                 # standard errors of a median-based scale before the noise counts as under-stated
MAD_SE = 1.17                # relative standard error of a median-based scale is about 1.17 / sqrt(n)
REPEAT_WINDOW = 2            # probes each side pooled for the local repeat scatter
RADIUS_CV_FOLDS = 5
RADIUS_CV_GRID = (0., .03, .1, .25, .5, 1., 2., 4., 8., 16., 32., 64.)
SMOOTH_DEGREES = (2, 3, 4, 5)
TIE_FRACTION = .1            # of a check read's sigma: within this the smoother curve is kept
MIN_CHOICE_CHECKS = 6


def _quiet_spline(x, y, w, s):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        return UnivariateSpline(x, y, w=w, s=s)


def probe_noise(radius, first, again, sigma):
    """Standard error of each repeat mean: stated, local repeat scatter, and the scatter between neighbours.

    The neighbour term is the median leave-one-out error of a cubic through two probes on each side, so a
    smooth bend does not count as noise; it also sees errors that both reads of one address share.
    """
    order = np.argsort(radius)
    x, a, b, s = (np.asarray(v, dtype=float)[order] for v in (radius, first, again, sigma))
    n = len(x)
    mean = (a + b) / 2
    stated = s / np.sqrt(2)
    half = (a - b) ** 2 / 4
    local = np.sqrt([np.mean(half[max(0, i - REPEAT_WINDOW):i + REPEAT_WINDOW + 1]) for i in range(n)])
    loo = []
    for i in range(2, n - 2):
        near = [i - 2, i - 1, i + 1, i + 2]
        off = x[near] - x[i]
        w = np.array([np.prod(-np.delete(off, j) / (off[j] - np.delete(off, j))) for j in range(4)])
        loo.append(abs(mean[i] - w @ mean[near]) / np.sqrt(1 + w @ w))
    neighbour = float(np.median(loo) / .67449) if loo else 0.
    repeat = float(np.median(np.abs(a - b) / 2) / .67449)
    limit = float(np.median(stated) * (1 + NOISE_Z * MAD_SE / np.sqrt(max(n, 1))))
    return dict(x=x, mean=mean, stated=stated, local=local, neighbour=neighbour, repeat=repeat, limit=limit,
                understated=bool(n >= 8 and (neighbour > limit or repeat > limit)))


def radius_cv_spline(x, mean, sem):
    """Smoothing chosen by predicting held-out radii (interleaved folds, ends never held out)."""
    n = len(x)
    scores = []
    for factor in RADIUS_CV_GRID:
        err = []
        for k in range(RADIUS_CV_FOLDS):
            test = np.arange(n) % RADIUS_CV_FOLDS == k
            test[0] = test[-1] = False
            fit = _quiet_spline(x[~test], mean[~test], 1 / sem[~test], factor * np.count_nonzero(~test))
            err.extend((mean[test] - fit(x[test])) ** 2)
        scores.append((float(np.mean(err)), factor))
    score, factor = min(scores)
    spline = _quiet_spline(x, mean, 1 / sem, factor * n)
    t, c, k = spline._eval_args
    return dict(t=t.tolist(), c=c.tolist(), k=int(k)), factor, float(np.sqrt(score))


def smooth_polynomial(x, mean, sem):
    """Lowest-BIC polynomial of degree 2-5, as a one-piece B-spline (degree at least 3) over the probes."""
    from scipy.interpolate import make_interp_spline
    best = None
    for degree in SMOOTH_DEGREES:
        p = np.polynomial.polynomial.Polynomial.fit(x, mean, degree, w=1 / sem)
        bic = float(np.sum(((mean - p(x)) / sem) ** 2)) + (degree + 1) * np.log(len(x))
        if best is None or bic < best[0]:
            best = bic, degree, p
    _, degree, p = best
    k = max(3, degree)
    t = np.r_[[x[0]] * (k + 1), [x[-1]] * (k + 1)]
    nodes = np.linspace(x[0], x[-1], k + 1)
    b = make_interp_spline(nodes, p(nodes), k=k, t=t)
    return dict(t=b.t.tolist(), c=b.c.tolist(), k=int(k)), degree


def robust_choice(radius, first, again, sigma, current, checks):
    """None when the probe noise is as stated, else the chosen curve and a record of the choice.

    checks: (radius_mm, error_deg against current, sigma_deg) of the independent reads. The current spline,
    a refit and a polynomial are scored there; the smoothest within a tie of the best wins.
    """
    from scipy.interpolate import BSpline
    noise = probe_noise(radius, first, again, sigma)
    if not noise['understated']:
        return None
    x, mean = noise['x'], noise['mean']
    record = dict(stated_sem_deg=float(np.median(noise['stated'])), neighbour_sem_deg=noise['neighbour'],
                  repeat_sem_deg=noise['repeat'], limit_sem_deg=noise['limit'])
    weights = np.maximum(noise['stated'], noise['local'])
    refit, factor, cv = radius_cv_spline(x, mean, weights)
    smooth, degree = smooth_polynomial(x, mean, np.maximum(weights, noise['neighbour']))
    record.update(refit_smoothing_factor=factor, refit_radius_cv_rms_deg=cv, polynomial_degree=degree)
    if len(checks) < MIN_CHOICE_CHECKS:
        record.update(chosen='current', reason='too few independent checks to compare')
        return dict(spline=current, record=record)
    r = np.array([c[0] for c in checks])
    error = np.array([c[1] for c in checks])
    base = BSpline(current['t'], current['c'], current['k'])(r)
    candidates = (('polynomial', smooth), ('refit', refit), ('current', current))
    scores = {}
    for name, spline in candidates:
        e = (error - base + BSpline(spline['t'], spline['c'], spline['k'])(r) + 180) % 360 - 180
        scores[name] = float(np.sqrt(np.mean(e ** 2)))
    tie = TIE_FRACTION * float(np.median([c[2] for c in checks]))
    best = min(scores.values())
    chosen = next(name for name, _ in candidates if scores[name] <= best + tie)
    record.update(chosen=chosen, check_rms_deg=scores, tie_deg=tie)
    return dict(spline=dict(candidates)[chosen], record=record)
