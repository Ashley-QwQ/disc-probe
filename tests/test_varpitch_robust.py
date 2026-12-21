"""Automatic angle correction when the probes scatter more than their stated noise. Synthetic data only."""
import json
import math
from pathlib import Path
import tempfile

import numpy as np
import pytest
from scipy.interpolate import BSpline

from discprobe.calib import theta
from discprobe.geo import write_outputs
from discprobe.imagedisc import load_correction
from discprobe.varpitch import repeated_spline, robust_choice

from test_geo_varpitch import NoisyOracle


def smooth(r):
    return 1.5 * ((r - 40) / 16) ** 3 - .5 * ((r - 40) / 16)


def bend(r):
    return smooth(r) + 2.5 * np.tanh((r - 45) / .4)


def curve(spline):
    return BSpline(spline['t'], spline['c'], spline['k'])


def probes(truth, seed, shared=.3, read=.12, gap=.7):
    """Repeats agree on an error per address (shared), as on the GH24NSB0 DVD-RW of 2026-12-14, plus read noise."""
    rng = np.random.default_rng(seed)
    x = np.arange(24.5, 57.5, gap)
    common = rng.normal(0, shared, len(x))
    a = truth(x) + common + rng.normal(0, read, len(x))
    b = truth(x) + common + rng.normal(0, read, len(x))
    sigma = np.full(len(x), .2)
    current, _ = repeated_spline(x, a, b, sigma)
    at = (x[:-1:2] + x[1::2]) / 2
    measured = truth(at) + rng.normal(0, shared, len(at)) + rng.normal(0, read, len(at))
    # geo's check error: read phase minus (base - curve), so the curve minus the phi the check read
    checks = [(r, float(curve(current)(r) - m), .2) for r, m in zip(at, measured)]
    return x, a, b, sigma, current, checks


def truth_error(spline, truth):
    r = np.linspace(24.5, 57.2, 3000)
    c = curve(spline)
    e = c(r) - truth(r)
    e -= e.mean()   # timing cannot see a common rotation
    return float(np.sqrt(np.mean(e ** 2))), float(np.max(abs(c.derivative()(r) - np.gradient(truth(r), r))))


def test_stated_noise_keeps_the_current_spline():
    for seed in range(4):
        x, a, b, sigma, current, checks = probes(smooth, seed, shared=0., read=.1)
        assert robust_choice(x, a, b, sigma, current, checks) is None


def test_shared_errors_choose_a_smoother_curve_that_is_closer_to_the_truth():
    for seed in range(8):
        x, a, b, sigma, current, checks = probes(smooth, seed)
        choice = robust_choice(x, a, b, sigma, current, checks)
        assert choice is not None, seed
        before, after = truth_error(current, smooth), truth_error(choice['spline'], smooth)
        assert after[0] <= before[0], (seed, before, after)
        if choice['record']['chosen'] != 'current':
            # the slope error is the swing a picture shows; noise-chasing knots made it 1.5-21 deg/mm
            assert after[1] < .2 and after[1] < before[1] / 5, (seed, before, after)
    x, a, b, sigma, current, checks = probes(smooth, 3)
    record = robust_choice(x, a, b, sigma, current, checks)['record']
    assert record['chosen'] == 'polynomial' and record['neighbour_sem_deg'] > record['limit_sem_deg']


def test_a_real_bend_keeps_a_spline():
    for seed in range(8):
        x, a, b, sigma, current, checks = probes(bend, seed)
        choice = robust_choice(x, a, b, sigma, current, checks)
        assert choice is not None and choice['record']['chosen'] != 'polynomial', seed
        assert truth_error(choice['spline'], bend)[0] <= truth_error(current, bend)[0] + 1e-9, seed


def test_too_few_checks_keep_the_current_spline():
    x, a, b, sigma, current, checks = probes(smooth, 3)
    choice = robust_choice(x, a, b, sigma, current, checks[:5])
    assert choice['spline'] is current and choice['record']['chosen'] == 'current'
    assert 'too few' in choice['record']['reason']


class SharedErrorOracle(NoisyOracle):
    """Each address reads with its own repeatable error on top of the read noise."""

    def __init__(self, *args, shared=.3, **kwargs):
        super().__init__(*args, **kwargs)
        self.shared = shared

    def _measure_retry(self, lba, reps=None):
        m = super()._measure_retry(lba, reps)
        m['phase_deg'] = (m['phase_deg'] + np.random.default_rng(lba).normal(0, self.shared)) % 360
        return m


def test_geo_saves_the_chosen_curve_and_checks_against_it():
    from discprobe import curve_edit
    from discprobe.discstamp import _slope_bound

    ladder = SharedErrorOracle(lambda r: 3.0 * math.sin((r - 24.5) * 2 * math.pi / 33.4), .12, .2, 0)
    assert ladder.run()['completion_status'] == 'target_reached'
    record = ladder.correction['validation']['robust_choice']
    assert record['chosen'] == 'polynomial' and record['check_rms_deg']['polynomial'] < record['check_rms_deg']['current']
    chosen = curve(ladder.correction['spline'])
    for m in ladder.correction_checks:
        base = math.degrees(theta(m['n'], ladder.u, ladder.v) - theta(ladder.n_ref, ladder.u, ladder.v) + ladder.c)
        expected = base - float(chosen(m['radius_mm']))
        assert abs((m['phase_deg'] - expected + 180) % 360 - 180 - m['error_deg']) < 1e-6
    errors = [m['error_deg'] for m in ladder.correction_checks]
    assert ladder.correction['validation']['independent_rms_deg'] == pytest.approx(np.sqrt(np.mean(np.square(errors))))
    with tempfile.TemporaryDirectory(prefix='geo-robust-') as temp:
        write_outputs(ladder, temp)
        saved = json.loads((Path(temp) / 'correction.json').read_text(encoding='utf-8'))
        loaded = load_correction(str(Path(temp) / 'correction.json'))
        lo, hi = saved['radius_valid_mm']
        r = np.linspace(lo, hi, 50)
        assert np.allclose(loaded(r), chosen(r)) and loaded(lo - 1) == loaded(lo)
        curve_edit.begin(saved, {})
        assert math.isfinite(_slope_bound(loaded))


def test_a_failing_choice_keeps_the_current_curve(monkeypatch):
    from discprobe import varpitch

    def broken(*args, **kwargs):
        raise np.linalg.LinAlgError('singular')
    monkeypatch.setattr(varpitch, 'robust_choice', broken)
    messages = []
    ladder = SharedErrorOracle(lambda r: 3.0 * math.sin((r - 24.5) * 2 * math.pi / 33.4), .12, .2, 0)
    ladder.log = messages.append
    assert ladder.run()['completion_status'] == 'target_reached'
    assert ladder.correction and 'robust_choice' not in ladder.correction['validation']
    assert any('kept the current curve' in line for line in messages)
