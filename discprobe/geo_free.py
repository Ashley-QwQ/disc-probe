"""Opt-in angle correction from ladder residuals and checks at new radii."""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import BSpline

from . import geo
from .varpitch import LOO_ERROR_DEG, MIN_PROBE_GAP_MM, probe_noise, smooth_polynomial

CHECKS = 19
MARGIN_MM = 1.5


def rms(values):
    return float(np.sqrt(np.mean(np.square(values))))


def local_curve(x, y, sigma):
    """Penalized cubic regression. The diagonal of the smoother gives the exact
    leave-one-out residual for each penalty, including at the ends of the span.
    """
    grid = np.linspace(x[0], x[-1], max(4, int(np.ptp(x) / .5) + 1))
    t = np.r_[[x[0]] * 3, grid, [x[-1]] * 3]
    basis = BSpline(t, np.eye(len(t) - 4), 3)
    design = basis(x) / sigma[:, None]
    # Penalize changes of curvature, leaving the broad quadratic trend free.
    penalty = np.diff(basis(grid, nu=2), axis=0)
    candidates = []
    for strength in (.0001, .001, .01, .1, 1., 10., 100.):
        weights = np.linalg.solve(design.T @ design + strength * (penalty.T @ penalty), design.T)
        curve = BSpline(t, weights @ (y / sigma), 3)
        leverage = np.sum(design * weights.T, axis=1)
        loo = (y - curve(x)) / (1 - leverage)
        candidates.append((rms(loo), curve, loo))
    return min(candidates, key=lambda item: item[0])[1:]


class Span:
    """One readable interval, in the coordinates of the final u, v fit."""

    def __init__(self, x, y, sigma):
        self.x, self.y, self.sigma = x, y, sigma
        if len(x) < 10 or np.any(np.diff(x) <= 0) or not np.all(np.isfinite([x, y, sigma])) or min(sigma) <= 0:
            raise ValueError('insufficient rungs')
        # Estimate between-address scatter without claiming a second read.
        noise = probe_noise(x, y, y, sigma * np.sqrt(2))
        self.scatter = noise['neighbour']
        sem = np.maximum(sigma, self.scatter)
        spec, degree = smooth_polynomial(x, y, sem)
        self.curve = BSpline(**spec)
        # Fixed degree: deleting one weighted least-squares observation.
        q, _ = np.linalg.qr(np.vander((x - np.mean(x)) / np.ptp(x), degree + 1) / sem[:, None])
        remaining = 1 - np.sum(q * q, axis=1)
        self.loo = (y - self.curve(x)) / remaining
        # Consecutive misses of the same sign indicate a real feature that a
        # low-degree polynomial cannot represent.
        self.local = np.dot(self.loo[1:], self.loo[:-1]) > .25 * np.dot(self.loo, self.loo)
        if self.local:
            self.curve, self.loo = local_curve(x, y, sem)
        if not np.all(np.isfinite(self.loo)):
            raise ValueError('undefined prediction')
        # A jump larger than six times the interpolation tolerance cannot be
        # localized reliably between rungs. Keep the full grid and its repeats.
        # For large within-address jitter, repeats are valuable. When noise
        # is mainly between addresses the polynomial can pool it instead.
        self.full = (max(abs(np.diff(y))) > 6 * LOO_ERROR_DEG or max(np.diff(x)) > 2.
                     or (np.median(sigma) > .3 and not noise['understated'])
                     or (self.local and self.scatter > .25) or rms(self.loo) > LOO_ERROR_DEG)
        # A wide chord exposes a steep bend even when both neighbours happen
        # to sit close to the fitted curve. Test only within this span.
        h = np.minimum(1., np.minimum(x - x[0], x[-1] - x))
        chord = (self.curve(x - h) + self.curve(x + h)) / 2
        # Include the uncertainty of the polynomial prediction itself, most
        # important at the ends. Two adjacent misses need less evidence each.
        threshold = 2.5 * sem if self.local else 3 * sem / np.sqrt(remaining)
        bad = (abs(self.loo) > np.maximum(LOO_ERROR_DEG, threshold)) | (abs(chord - self.curve(x)) > LOO_ERROR_DEG)
        high = abs(self.loo) > np.maximum(LOO_ERROR_DEG, 2 * sem)
        pair = high[:-1] & high[1:] & (self.loo[:-1] * self.loo[1:] > 0)
        bad[:-1] |= pair
        bad[1:] |= pair
        self.bad = x[bad].tolist()
        self.bad.extend(((x[1:] + x[:-1]) / 2)[np.diff(x) > 1.4].tolist())

    def bands(self, checks):
        bad = self.bad.copy()
        errors = [m['error_deg'] for m in checks]
        limit = max(.5, 2 * np.median([m['sigma_deg'] for m in checks])) if checks else .5
        for m in checks:
            if abs(m['error_deg']) > max(LOO_ERROR_DEG, 3 * max(self.scatter, m['sigma_deg'])):
                bad.append(m['radius_mm'])
        if errors and rms(errors) > limit:
            bad.extend(m['radius_mm'] for m in checks if abs(m['error_deg']) > limit)
        bands = []
        for r in sorted(bad):
            a, b = max(self.x[0], r - MARGIN_MM), min(self.x[-1], r + MARGIN_MM)
            if bands and a <= bands[-1][1]:
                bands[-1][1] = b
            else:
                bands.append([a, b])
        return bands

    def refit(self, points):
        if not points:
            return self.curve
        x, y, s = list(self.x), list(self.y), list(self.sigma)
        for p in points:
            a, b = p['first'], p['again']
            x.append(p['radius_mm'])
            y.append((a['phi_deg'] + b['phi_deg']) / 2)
            s.append(max(math.hypot(a['sigma_deg'], b['sigma_deg']) / 2,
                         abs(a['phi_deg'] - b['phi_deg']) / 2))
        order = np.argsort(x)
        x, y, sem = np.array(x)[order], np.array(y)[order], np.maximum(s, self.scatter)[order]
        return local_curve(x, y, sem)[0]


def joined(spans, curves):
    """Piecewise cubic Hermite representation. Only the gap itself uses both
    endpoints. Values and tangents inside each span come from its own fit.
    """
    nodes, values, slopes = [], [], []
    for span, curve in zip(spans, curves):
        x = np.unique(np.r_[span.x, curve.t])
        nodes.extend(x)
        values.extend(curve(x))
        slopes.extend(curve(x, nu=1))
    x, y, d = map(np.asarray, (nodes, values, slopes))
    h = np.diff(x) / 3
    c = np.column_stack((y[:-1], y[:-1] + d[:-1] * h, y[1:] - d[1:] * h))
    if not np.all(np.isfinite(c)) or np.any(np.diff(x) <= 0):
        raise ValueError('invalid correction')
    return BSpline(np.r_[x[0], np.repeat(x, 3), x[-1]], np.r_[c.ravel(), y[-1]], 3)


def prepare(ladder):
    spans = []
    for i in range(len(ladder.ranges)):
        rows = sorted((float(ladder._fit_radius(t['n'])), -t['residual_deg'], t['sigma_deg'])
                      for t in ladder.targets if ladder._range_index(t['lba']) == i and t.get('sigma_deg'))
        if len(rows) < 10:
            raise ValueError('insufficient rungs')
        a, z = ladder.ranges[i]
        if (rows[0][0] - ladder._fit_radius(ladder._n_end(a)) > 1.
                or ladder._fit_radius(ladder._n_end(z - ladder.block)) - rows[-1][0] > 1.):
            raise ValueError('unmeasured edge')
        spans.append(Span(*np.asarray(rows).T))
    return spans


def score(ladder, checks, curve):
    for m in checks:
        r = float(ladder._fit_radius(m['n']))
        base = math.degrees(geo.theta(m['n'], ladder.u, ladder.v) - geo.theta(ladder.n_ref, ladder.u, ladder.v) + ladder.c)
        expected = base - float(curve(np.clip(r, curve.t[0], curve.t[-1])))
        m.update(radius_mm=r, error_deg=(m['phase_deg'] - expected + 180) % 360 - 180)


def select(ladder, spans, checks):
    return [band for i, span in enumerate(spans)
            for band in span.bands([m for m in checks if ladder._range_index(m['lba']) == i])]


def check_plan(ladder, spans, bands=(), excluded=()):
    """Sample gaps between rungs, always including both ends of each island.
    After selection use different addresses, also covering every selected band.
    """
    width = sum(np.ptp(span.x) for span in spans)
    used = {ladder.ref, *excluded, *(t['lba'] for t in ladder.targets)}
    plan = []

    def add(r):
        lba = ladder._allowed(ladder._lba_at_radius(r))
        if lba is None or lba in used:
            raise ValueError('no fresh check')
        plan.append(lba)
        used.add(lba)

    for span in spans:
        x = span.x
        fraction = .35 if bands else .5
        gaps = x[:-1] + fraction * np.diff(x)
        count = max(2, round(CHECKS * np.ptp(x) / width))
        # Give the ends priority if a run is interrupted.
        wanted = np.linspace(gaps[0], gaps[-1], count)
        indices = [int(np.argmin(abs(gaps - r))) for r in wanted]
        for i in dict.fromkeys([0, len(gaps) - 1, *indices]):
            add(gaps[i])
        for a, b in bands or span.bands([]):
            if x[0] <= a <= b <= x[-1]:
                r = (a + b) / 2
                choices = [v for v in gaps if a <= v <= b]
                if not choices:
                    raise ValueError('no check in band')
                candidate = min(choices, key=lambda v: abs(v - r))
                if ladder._allowed(ladder._lba_at_radius(candidate)) not in plan:
                    add(candidate)
    return plan


def grid(ladder, bands):
    gap = ladder._dense_plan()[0]
    return {ladder._allowed(ladder._lba_at_radius(r)) for a, b in bands
            for r in np.linspace(a, b, math.ceil((b - a) / gap) + 1)}


def refinements(ladder, bands, points):
    pending = set()
    gap = ladder._dense_plan()[0]
    at = lambda r: ladder._allowed(ladder._lba_at_radius(r))
    for a, b in bands:
        pts = sorted((p for p in points if a - .001 <= p['radius_mm'] <= b + .001),
                     key=lambda p: p['radius_mm'])
        if len(pts) < 2:
            continue
        for i in np.flatnonzero(ladder._dense_refinement_mask(pts)):
            left, right = pts[i]['radius_mm'], pts[i + 1]['radius_mm']
            if right - left > 2 * MIN_PROBE_GAP_MM:
                pending.add(at((left + right) / 2))
        if ladder.media == 'dvd' and ladder.refine_loo:
            pending |= ladder._dense_edge_midpoints(pts, at, gap)
    return pending


def estimate(ladder, spans, bands):
    n = len(check_plan(ladder, spans))
    if bands:
        n += 2 * len(grid(ladder, bands)) + len(check_plan(ladder, spans, bands))
    return n


def full_grid(spans):
    # When the uncertainty is spread over most of the disc, the preliminary
    # and replacement checks would cost more than the original pass.
    width = sum(np.ptp(s.x) for s in spans)
    return any(s.full for s in spans) or sum(b - a for s in spans for a, b in s.bands([])) > .6 * width


def check_sharp(ladder, curve):
    """A narrow feature and a large independent miss need local evidence.
    A small overall RMS alone can hide a whole degree of error here.
    """
    unresolved = []
    for i in range(len(ladder.ranges)):
        rows = sorted((ladder._fit_radius(t['n']), -t['residual_deg']) for t in ladder.targets
                      if ladder._range_index(t['lba']) == i)
        if len(rows) >= 10:
            x, y = np.array(rows).T
            delta = np.diff(y)
            steep = (abs(delta) > 3) & (np.diff(x) < 1.)
            if not steep.any():
                continue
            # A step can be smoothed away between two checks. The rungs
            # can veto that loss, but never count as independent checks.
            fitted = curve(np.clip(x, *ladder.correction['radius_valid_mm']))
            isolated = steep & ~np.r_[False, steep[:-1]] & ~np.r_[steep[1:], False]
            lost = isolated & (abs(delta) - abs(np.diff(fitted)) > 1.)
            unresolved.extend(((x[1:] + x[:-1]) / 2)[lost].tolist())
        else:
            x = [p['radius_mm'] for p in ladder.probes if ladder._range_index(p['lba']) == i]
            if not x or max(abs(curve(x, nu=1))) <= 3:
                continue
        unresolved.extend(m['radius_mm'] for m in ladder.correction_checks if ladder._range_index(m['lba']) == i
                          and abs(m['error_deg']) > max(1., 3 * m['sigma_deg']))
    if unresolved:
        ladder.correction['validation']['unresolved_mm'] = unresolved
        ladder.completion_status = 'correction_unvalidated'


def shadow(ladder):
    try:
        spans = prepare(ladder)
        checks = [dict(m) for m in ladder.correction_checks]
        curve = joined(spans, [s.curve for s in spans])
        score(ladder, checks, curve)
        errors = [m['error_deg'] for m in checks]
        bands = select(ladder, spans, checks)
        complete = (ladder.correction and not ladder.correction['validation']['checks_not_read']
                    and all(any(ladder._range_index(m['lba']) == i for m in checks) for i in range(len(spans))))
        full = ladder.media == 'bd' or not complete or full_grid(spans)
        old = 2 * len(ladder.probes) + len(checks)
        return dict(decision='full' if full else 'local' if bands else 'ladder',
                    bands_mm=[] if full else bands, estimated_reads_saved=0 if full else old - estimate(ladder, spans, bands),
                    checks=len(errors), ladder_rms_deg=rms(errors) if errors else None,
                    dense_rms_deg=rms([m['error_deg'] for m in ladder.correction_checks]) if errors else None,
                    loo=loo_record(spans))
    except (ValueError, ArithmeticError, np.linalg.LinAlgError):
        return dict(decision='full', estimated_reads_saved=0)


def loo_record(spans):
    return [dict(radius_mm=s.x.tolist(), error_deg=s.loo.tolist(), neighbour_deg=s.scatter) for s in spans]


def reserve(ladder, reads):
    budget = reads * ladder.reps
    ladder.progress_total += budget - ladder.progress_dense_budget
    ladder.progress_dense_budget = budget


def save(ladder):
    if ladder.checkpoint:
        ladder.checkpoint.save(ladder)


def restore(summary):
    """Resume from full-precision observations, even before the first pair."""
    try:
        saved = summary.pop('free_resume')
        state = saved['free_state']
        targets = saved['targets']
        checks, screen = saved['independent_checks'], state['screen']
        points = saved['points']
        first = [state['first']] if state['first'] else []
        addresses = [m['lba'] for m in checks + screen + points + first]
        if (len(targets) < 6 or len(set(addresses)) != len(addresses)
                or not isinstance(state['refine_loo'], bool)
                or (not state.get('full') and {t['lba'] for t in targets}.intersection(m['lba'] for m in checks + screen))
                or bool(screen) != bool(state.get('bands'))):
            raise ValueError
        if screen and (not 0 <= state['cycle'] <= 5 or any(not 0 < a < b < 100 for a, b in state['bands'])):
            raise ValueError
        if not isinstance(saved['failed'], list) or any(not isinstance(l, int) for l in state.get('queue', [])):
            raise ValueError
        for p in points:
            if not math.isfinite(p['radius_mm']) or any(p[k]['lba'] != p['lba'] or not math.isfinite(p[k]['phi_deg'])
                                                       for k in ('first', 'again')):
                raise ValueError
        if first and (not math.isfinite(first[0]['phi_deg']) or not state.get('queue')):
            raise ValueError
        for m in targets + checks + screen + first + [p[k] for p in points for k in ('first', 'again')]:
            if (not isinstance(m['lba'], int) or m['sigma_deg'] <= 0 or
                    not all(math.isfinite(m[k]) for k in ('phase_deg', 'sigma_deg', 'n', 'period_ms'))):
                raise ValueError
        if not all(math.isfinite(t['unwrapped_deg']) for t in targets):
            raise ValueError
        # A completed local pass which failed its final checks has no
        # unfinished queue. Continue with the full grid, keeping those
        # checks out of the fit and testing the failed group separately.
        prior = summary['fit'].get('correction_validation') or {}
        if (summary['fit']['completion_status'] == 'correction_unvalidated'
                and not prior.get('probe_limit') and not prior.get('checks_not_read')):
            state['full'] = True
        summary['_saved_probes'] = saved
        return summary, targets
    except (KeyError, TypeError, ValueError, AttributeError):
        raise ValueError('The saved angle measurements are incomplete or invalid.') from None


def repeated(ladder, m):
    pred = math.degrees(ladder._predict(m['n']))
    y = m['phase_deg'] + 360 * round((pred - m['phase_deg']) / 360)
    if abs(y - pred) > geo.TURN_ABORT_DEG:
        ladder.completion_status = 'unwrap_ambiguous'
        raise RuntimeError('dense probe has ambiguous whole-turn count; correction not written')
    base = math.degrees(geo.theta(m['n'], ladder.u, ladder.v) - geo.theta(ladder.n_ref, ladder.u, ladder.v) + ladder.c)
    return dict(m, unwrapped_deg=y, phi_deg=base - y)


def publish(ladder, spans, curve, plan, limit, start):
    state = ladder.free_state
    checks = ladder.correction_checks
    score(ladder, checks, curve)
    errors = [m['error_deg'] for m in checks]
    unread = len(set(plan) - {m['lba'] for m in checks})
    unchecked = [[s.x[0], s.x[-1]] for i, s in enumerate(spans)
                 if not any(ladder._range_index(m['lba']) == i for m in checks)]
    unchecked.extend([a, b] for a, b in state.get('bands', [])
                     if not any(a <= m['radius_mm'] <= b for m in checks))
    residual = np.concatenate([s.y - curve(s.x) for s in spans])
    stats = dict(points=len(ladder.probes), bands_mm=state.get('bands', []), loo=loo_record(spans),
                 ladder_cv_rms_deg=rms(np.concatenate([s.loo for s in spans])),
                 residual_rms_deg=rms(residual), residual_max_deg=float(max(abs(residual))),
                 thin_intervals_mm=[[s.x[-1], t.x[0]] for s, t in zip(spans, spans[1:])],
                 independent_checks=len(errors), checks_planned=len(plan), checks_not_read=unread,
                 unchecked_spans_mm=unchecked, independent_rms_deg=rms(errors) if errors else None,
                 independent_max_deg=max(map(abs, errors), default=None), elapsed_s=geo.time.monotonic() - start)
    if limit:
        stats['probe_limit'] = limit
    prior = (ladder._saved_fit or {}).get('correction_validation') or {}
    n = prior.get('failed_check_count', prior.get('independent_checks', 0))
    if n and state['screen'] and prior.get('bands_mm') and rms(errors[:n]) > max(.5, 2 * np.median(
            [m['sigma_deg'] for m in checks[:n]])):
        stats['failed_check_count'] = n
    if (limit or unread or unchecked or not errors or 'failed_check_count' in stats or
            rms(errors) > max(.5, 2 * np.median([m['sigma_deg'] for m in checks]))):
        ladder.completion_status = 'correction_unvalidated'
    ladder.correction = dict(kind='angle-correction', spline=dict(t=curve.t.tolist(), c=curve.c.tolist(), k=curve.k),
                             radius_valid_mm=[curve.t[0], curve.t[-1]], source='geo ladder and local probes',
                             geo_fit=dict(u=ladder.u, v=ladder.v),
                             meaning='picture phi(r), degrees counter-clockwise; track angle is base minus phi',
                             validation=stats)


def attempt(ladder, measure, start, deadline, durations):
    """Reuse the dense reader (including retries, alignment and deadline).
    The plan is deterministic from the saved rungs, so even a half pair can
    continue without replaying completed measurements.
    """
    if ladder.media == 'bd' or (ladder._saved_fit and (not ladder.free_state or ladder.free_state.get('full'))):
        return False
    starting = ladder.progress_probe_done
    try:
        spans = prepare(ladder)
        if not ladder.free_state and full_grid(spans):
            return False
        curve = joined(spans, [s.curve for s in spans])
        initial = check_plan(ladder, spans)
        if not ladder.free_state:
            ladder.free_state = dict(screen=[], first=None, refine_loo=ladder.refine_loo)
        state = ladder.free_state
        ladder.log('Checking the angle correction between measured points.')
        plan = initial
        limit = None
        spent = set()
        for group in (state['screen'], ladder.correction_checks, ladder.probes):
            spent.update(p['lba'] for p in group)

        def read(lba):
            nonlocal limit
            if geo.time.monotonic() >= deadline:
                limit = 'time'
            elif len(spent) >= geo.MAX_DENSE_POINTS and lba not in spent:
                limit = 'points'
            if limit:
                return None
            spent.add(lba)
            m = measure(lba)
            if m is None:
                if geo.time.monotonic() >= deadline:
                    limit = 'time'
                else:
                    limit = 'read'
                    ladder.probe_failures.append(dict(lba=lba, reason='no stable measurement'))
            return m

        def checks():
            done = {m['lba'] for m in ladder.correction_checks}
            if not done.issubset(plan):
                raise RuntimeError('The saved angle measurements are incomplete or invalid.')
            reserve(ladder, (ladder.progress_probe_done - starting) // ladder.reps + len(set(plan) - done))
            for lba in plan:
                if lba not in done:
                    m = read(lba)
                    if m is None:
                        break
                    ladder.correction_checks.append(m)
                    save(ladder)

        if not state['screen']:
            checks()
            score(ladder, ladder.correction_checks, curve)
            if not limit:
                bands = select(ladder, spans, ladder.correction_checks)
                if bands:
                    state.update(screen=ladder.correction_checks, bands=bands, cycle=0)
                    ladder.correction_checks = []
        if state['screen']:
            if set(initial) != {m['lba'] for m in state['screen']}:
                raise RuntimeError('The saved angle measurements are incomplete or invalid.')
            ladder.log('Measuring extra points where the angle changes quickly.')
            bands = state['bands']
            plan = check_plan(ladder, spans, bands, initial)
            # Hold out both sets even if a refinement would land on a check.
            blocked = set(plan + initial)
            done = {p['lba'] for p in ladder.probes}
            while state['cycle'] < 5:
                if 'queue' not in state:
                    pending = (refinements(ladder, bands, ladder.probes) if state['cycle'] else grid(ladder, bands))
                    queue = sorted(pending - done - blocked)
                    if not queue:
                        if not done:
                            raise ValueError('no usable extra points')
                        break
                    state['queue'] = queue[:1] + queue[:0:-1]
                queue = state['queue']
                extra = len(set(plan) - spent)
                reserve(ladder, (ladder.progress_probe_done - starting) // ladder.reps
                        + 2 * len(queue) + extra - int(bool(state['first'])))
                # Protect both ends and keep time for all final checks. A cut
                # round remains unfinished until a continuation fills it.
                while queue:
                    lba = queue[0]
                    if ladder._allowed(lba) != lba or lba in blocked or lba in done or (
                            state['first'] and state['first']['lba'] != lba):
                        raise RuntimeError('The saved angle measurements are incomplete or invalid.')
                    seconds = np.median(durations[-5:]) if len(durations) >= 4 else 0.
                    if len(spent) + extra >= geo.MAX_DENSE_POINTS:
                        limit = 'points'
                    elif seconds * (2 + extra) > deadline - geo.time.monotonic():
                        limit = 'time'
                    if limit:
                        break
                    if not state['first']:
                        m = read(lba)
                        if m is None:
                            break
                        state['first'] = repeated(ladder, m)
                        save(ladder)
                    m = read(lba)
                    if m is None:
                        break
                    ladder.probes.append(dict(lba=lba, radius_mm=float(ladder._fit_radius(m['n'])),
                                              first=state['first'], again=repeated(ladder, m)))
                    state['first'] = None
                    done.add(lba)
                    queue.pop(0)
                    save(ladder)
                if limit:
                    break
                del state['queue']
                state['cycle'] += 1
            curves = [s.refit([p for p in ladder.probes if ladder._range_index(p['lba']) == i])
                      for i, s in enumerate(spans)]
            curve = joined(spans, curves)
            unfinished, limit = limit, None
            checks()
            limit = unfinished or limit
        publish(ladder, spans, curve, plan, limit, start)
        ladder._finish_dense_progress(starting, None if limit == 'read' else limit, len(spent), start)
        return True
    except (ValueError, ArithmeticError, np.linalg.LinAlgError):
        ladder.free_state = None
        ladder.correction_checks, ladder.probes = [], []
        return False
