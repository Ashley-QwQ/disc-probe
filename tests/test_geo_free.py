"""Simulated angular reads, including reloads while time is short."""
import json
import math
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.interpolate import BSpline

from discprobe import geo, geo_checkpoint, geo_free, guide
from discprobe.calib import theta
from test_dense_resume import instrument


def smooth(r):
    return 3 * math.sin((r - 24.5) * 2 * math.pi / 33.4)


def bend(r):
    return smooth(r) + 3 * math.exp(-.5 * ((r - 39) / .95) ** 2)


def reader(profile, media='dvd', resume=None, clock=None):
    a = instrument(media, resume)
    a.reservations = []

    def read(lba, reps=None):
        a.calls.append(lba)
        if a._dense_deadline is not None:
            a.reservations.append(a.progress_dense_budget // a.reps)
            if clock is not None:
                clock[0] += 1
        n = a._n_end(lba)
        base = math.degrees(theta(n, a.u, a.v) - theta(a.n_ref, a.u, a.v) + a.c)
        phase = base - profile(a._fit_radius(n)) + (179.98 if resume else 0.)
        return dict(lba=lba, n=n, phase_deg=phase % 360, sigma_deg=.2, std_deg=.4, used=24, period_ms=20.)

    def original():
        a.failed_candidates = []
        a.completion_status = 'target_reached'
        a.cov, a.chi2_dof = np.eye(3) * 1e-16, 10.
        a.sentinels = []
        for lo, hi in a.ranges:
            ends = [a._fit_radius(a._n_end(l)) for l in (lo, hi - a.block)]
            for r in np.linspace(*ends, 64 // len(a.ranges)):
                m = read(a._allowed(a._lba_at_radius(r)))
                pred = math.degrees(a._predict(m['n']))
                a._add(m, pred)
                m['residual_deg'] = m['unwrapped_deg'] - pred
        a.calls.clear()
        a.bend = lambda r: -profile(r)
        a.progress_total = len(a.targets) * a.reps
        a.dense_correction()
        return a.result()

    a._measure_retry = read
    a._measure_ladder = original
    return a


@pytest.mark.parametrize('media', ['cd', 'dvd'])
def test_off_shadow_and_ladder_only(monkeypatch, media, tmp_path):
    monkeypatch.setattr(geo, 'time', SimpleNamespace(monotonic=lambda: 0.))
    results = []
    for mode in ('off', 'shadow', 'on'):
        monkeypatch.setenv('DISCPROBE_GEO_FREE', mode)
        a = reader(smooth, media)
        fit = a.run()
        assert fit['completion_status'] == 'target_reached'
        folder = tmp_path / mode
        geo.write_outputs(a, folder)
        summary = json.loads((folder / 'summary.json').read_bytes())
        if mode == 'shadow':
            record = summary.pop('geo_free')
            assert record['decision'] == 'ladder'
            assert record['checks'] == len(a.correction_checks)
            assert record['dense_rms_deg'] == pytest.approx(fit['correction_validation']['independent_rms_deg'])
            assert record['estimated_reads_saved'] == len(a.calls) - geo_free.CHECKS
        results.append([a.calls, summary, *(folder.joinpath(name).read_bytes()
                                           for name in ('probes.json', 'correction.json'))])
    assert results[0] == results[1]
    assert not a.probes and len(a.calls) == geo_free.CHECKS
    assert not set(a.calls).intersection(t['lba'] for t in a.targets)
    assert a.reservations[0] == geo_free.CHECKS
    assert a.progress_total == len(a.targets) * a.reps + a.progress_probe_done
    assert a.progress_dense_budget == 0
    run = guide.Result(str(folder), 'geo', 'D', '20261215-120000')
    assert run.reliable() and 'independent check' in run.describe()
    assert 'repeat CV' not in ' '.join(guide.after_geo(SimpleNamespace(media=media), fit, str(folder)))


def test_local_pairs_and_new_checks(monkeypatch):
    monkeypatch.setenv('DISCPROBE_GEO_FREE', 'on')
    a = reader(bend)
    assert a.run()['completion_status'] == 'target_reached'
    from discprobe import curve_edit
    curve_edit.begin(a.correction, {})
    screen = {m['lba'] for m in a.free_state['screen']}
    pairs = {p['lba'] for p in a.probes}
    checks = {m['lba'] for m in a.correction_checks}
    assert pairs and screen and checks
    assert not (pairs & checks or screen & pairs or screen & checks)
    assert all(a.calls.count(l) == 2 for l in pairs)
    assert max(a.reservations) == len(a.calls)
    assert all(35 < p['radius_mm'] < 43 for p in a.probes)
    assert any(abs(m['radius_mm'] - 39) < 1 for m in a.correction_checks)
    c = BSpline(**a.correction['spline'])
    for m in a.correction_checks:
        assert m['error_deg'] == pytest.approx(c(m['radius_mm']) - bend(m['radius_mm']), abs=1e-7)


def test_islands_never_share_observations(monkeypatch):
    monkeypatch.setenv('DISCPROBE_GEO_FREE', 'on')
    curves = []
    for shift in (0, 2):
        a = reader(lambda r: smooth(r) + (shift if r > 41 else 0))
        a.ranges_arg = [(20000, 800000), (1050000, 2294000)]
        assert a.run()['completion_status'] == 'target_reached'
        for i, span in enumerate(geo_free.prepare(a)):
            r = [m['radius_mm'] for m in a.correction_checks if a._range_index(m['lba']) == i]
            assert min(r) < span.x[1] and max(r) > span.x[-2]
        curves.append(BSpline(**a.correction['spline'])(np.linspace(25, 38, 150)))
    assert np.array_equal(*curves)


@pytest.mark.parametrize('stop', ['screen', 'half_pair', 'checks', 'budget', 'points'])
def test_resume_with_deadline_or_interruption(monkeypatch, tmp_path, stop):
    monkeypatch.setenv('DISCPROBE_GEO_FREE', 'on')
    clock = [0]
    monkeypatch.setattr(geo, 'time', SimpleNamespace(monotonic=lambda: clock[0]))
    a = reader(bend, clock=clock)
    a.checkpoint = geo_checkpoint.Checkpoint(tmp_path)
    save = a.checkpoint.save

    def interrupt(ladder):
        save(ladder)
        state = ladder.free_state
        if ((stop == 'screen' and len(ladder.correction_checks) == 4)
                or (stop == 'half_pair' and state['first'])
                or (stop == 'checks' and state['screen'] and ladder.correction_checks)):
            raise KeyboardInterrupt

    if stop in ('budget', 'points'):
        with monkeypatch.context() as patch:
            patch.setattr(geo, 'MAX_DENSE_SECONDS' if stop == 'budget' else 'MAX_DENSE_POINTS', 43)
            assert a.run()['completion_status'] == 'correction_unvalidated'
            assert a.probes and a.correction_checks
            assert clock[0] <= 43 or stop == 'points'
            geo.write_outputs(a, tmp_path)
    else:
        a.checkpoint.save = interrupt
        with pytest.raises(KeyboardInterrupt):
            a.run()
    b = reader(bend, resume=geo.resume_source(tmp_path, 'dvd'))
    result = b.run()
    assert result['completion_status'] == 'target_reached'
    assert result['correction_validation']['independent_max_deg'] < .2
    assert not set(b.calls[3:-3]).intersection(p['lba'] for p in a.probes + a.correction_checks)
    total = a.calls + b.calls[3:-3]
    assert all(total.count(p['lba']) == 2 for p in b.probes)
    assert all(total.count(m['lba']) == 1 for m in b.correction_checks + b.free_state['screen'])


def test_full_grid_shortened_then_continued(monkeypatch, tmp_path):
    clock = [0]
    monkeypatch.setattr(geo, 'time', SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(geo, 'MAX_DENSE_SECONDS', 50)

    def singular(*args):
        raise np.linalg.LinAlgError

    monkeypatch.setattr(geo_free, 'smooth_polynomial', singular)
    orders = []
    for mode in ('off', 'on'):
        clock[0] = 0
        monkeypatch.setenv('DISCPROBE_GEO_FREE', mode)
        a = reader(smooth, clock=clock)
        assert a.run()['completion_status'] == 'correction_unvalidated'
        assert max(p['lba'] for p in a.probes) == a.ranges[0][1] - a.block
        assert a.correction_checks and clock[0] <= 50
        orders.append(a.calls)
    assert orders[0] == orders[1]
    geo.write_outputs(a, tmp_path)
    monkeypatch.setattr(geo, 'MAX_DENSE_SECONDS', 4500)
    b = reader(smooth, resume=geo.resume_source(tmp_path, 'dvd'), clock=clock)
    assert b.run()['completion_status'] == 'target_reached'
    assert b.probes[:len(a.probes)] == a.probes
    assert not set(b.calls[3:-3]).intersection(a.calls)


def test_failed_final_check_and_corrupt_resume(monkeypatch, tmp_path):
    monkeypatch.setenv('DISCPROBE_GEO_FREE', 'on')
    a = reader(bend)
    read = a._measure_retry

    def missing(lba, reps=None):
        if a.free_state and a.free_state['screen'] and len(a.correction_checks) == 3:
            return None
        return read(lba, reps)

    a._measure_retry = missing
    assert a.run()['completion_status'] == 'correction_unvalidated'
    assert a.correction['validation']['checks_not_read'] > 0
    geo.write_outputs(a, tmp_path)
    path = tmp_path / 'summary.json'
    saved = json.loads(path.read_bytes())
    resume = saved['free_resume']
    resume['independent_checks'][0] = resume['free_state']['screen'][0]
    path.write_text(json.dumps(saved), encoding='utf-8')
    with pytest.raises(ValueError, match='incomplete'):
        geo.resume_source(tmp_path, 'dvd')


def test_failed_local_validation_continues_without_diluting_old_checks(monkeypatch, tmp_path):
    monkeypatch.setenv('DISCPROBE_GEO_FREE', 'on')
    a = reader(bend)
    read = a._measure_retry

    def biased(lba, reps=None):
        m = read(lba, reps)
        if a.free_state and a.free_state['screen'] and 'queue' not in a.free_state:
            m['phase_deg'] = (m['phase_deg'] + .65) % 360
        return m

    a._measure_retry = biased
    assert a.run()['completion_status'] == 'correction_unvalidated'
    geo.write_outputs(a, tmp_path)
    b = reader(bend, resume=geo.resume_source(tmp_path, 'dvd'))
    result = b.run()
    assert len(b.probes) > len(a.probes)
    assert result['completion_status'] == 'correction_unvalidated'
    assert result['correction_validation']['failed_check_count'] == len(a.correction_checks)
    held = {m['lba'] for m in a.free_state['screen'] + a.correction_checks}
    assert held.isdisjoint(p['lba'] for p in b.probes)


def test_sharp_step_cannot_hide_between_checks(monkeypatch):
    monkeypatch.setenv('DISCPROBE_GEO_FREE', 'on')
    a = reader(lambda r: 4 * (r > 40))
    a.run()
    assert a.free_summary['decision'] == 'full'
    a.completion_status = 'target_reached'
    a.correction_checks.clear()
    geo_free.check_sharp(a, lambda x: np.zeros_like(x))
    assert a.completion_status == 'correction_unvalidated'


def test_estimate_stays_within_deadline(monkeypatch):
    from discprobe import ui
    a = reader(smooth)
    a.progress_total = 4000
    a.progress_stage = 'measuring angle correction'
    a.correction_deadline = 4500
    status = ui.geo_status(a, None)
    monkeypatch.setattr(ui, 'time', SimpleNamespace(monotonic=lambda: 0.))
    status()
    a.progress_probe_done = 24
    monkeypatch.setattr(ui, 'time', SimpleNamespace(monotonic=lambda: 60.))
    assert status()[2] == 4440


def test_angular_bd_keeps_full_pass(monkeypatch):
    monkeypatch.setenv('DISCPROBE_GEO_FREE', 'on')
    a = reader(smooth, media='bd')
    a.tp.last_lba = 12088319
    a.ranges_arg = [(300000, 10500000)]
    a.run()
    assert a.free_summary == dict(decision='full', reason='bd')
    assert a.probes and a.correction_checks
