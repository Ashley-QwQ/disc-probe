"""Variable pitch, whole turns and actual-use coverage. Synthetic instrument only."""
import contextlib
import io
import json
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest

from discprobe.calib import theta
from discprobe.coverage import assess_range, range_warning
from discprobe.geo import Ladder, write_outputs
from discprobe.guide import Result, install_blocker, latest_geo
from discprobe.imagedisc import load_correction
from discprobe.sim import SimDrive


class PhaseOracle(Ladder):
    def __init__(self, readable=None, perturb=None, **kwargs):
        super().__init__(None, state_check=False, log=lambda *_: None, **kwargs)
        self.tp = SimpleNamespace(setup=lambda: None, cache_test=lambda: None, strategy='fua',
                                  last_lba=2295103, summary={}, audio=False, events_as_rows=lambda: [],
                                  safe_ranges=lambda ranges, extra_guard=0: list(ranges))
        self.rng = np.random.default_rng(0)
        self.readable, self.perturb = readable, perturb
        self.truth_u, self.truth_v = 23.93 / .0001336, .000735 / .0001336

    def _random_parts(self, ranges):
        if self.readable:
            self.auto_ranges = [*self.readable]
        return ranges

    def check_rotation(self):
        pass

    def settle(self, *args, **kwargs):
        self.T = .02
        return self.T

    def _measure_retry(self, lba, reps=None):
        if self.readable and not any(a <= lba <= z for a, z in self.readable):
            return None
        n = self._n_end(lba)
        phase = math.degrees(theta(n, self.truth_u, self.truth_v) - theta(self.n_ref, self.truth_u, self.truth_v))
        phase += self.perturb(lba) if self.perturb else 0
        return dict(lba=lba, n=n, phase_deg=(phase + self.rng.normal(0, .2)) % 360,
                    sigma_deg=.2, std_deg=.2 * math.sqrt(24), used=24, period_ms=20.)


PITCH_SEEDS = (0, 7, 19)


def _pitch_case(profile, jitter, seed):
    dev = SimDrive(phi_profile=profile, rev_period_ms=26, jitter_us=jitter, outlier_rate=0, seed=seed)
    ladder = Ladder(dev, ranges=[(20000, 2294000)], speed_kbs=None, log=lambda *_: None)
    return dev, ladder, ladder.run()


def _assert_independent_quality(rms):
    # Independent residuals include fresh read noise. Compare the median
    # across instruments at each profile and noise level.
    assert np.median(rms) < .5, f'independent median RMS exceeds 0.5 deg: {rms}'


def test_variable_pitch_end_to_end():
    import pickle

    with tempfile.TemporaryDirectory(prefix='geo-variable-') as temp:
        for profile, jitter in ((p, j) for j in (20, 100) for p in ('constant', 'i218', 'mild', 'step')):
            independent_rms = []
            for seed in PITCH_SEEDS:
                dev, ladder, result = _pitch_case(profile, jitter, seed)
                assert result['completion_status'] == 'target_reached'
                if profile == 'constant':
                    assert ladder.bend is None and ladder.correction is None
                else:
                    assert ladder.correction and len(ladder.probes) >= 40
                    validation = result['correction_validation']
                    assert validation['independent_checks'] > 10
                    independent_rms.append(validation['independent_rms_deg'])
                folder = Path(temp) / f'{profile}-{jitter}-{seed}'
                write_outputs(ladder, str(folder))
                lbas = np.linspace(20000, 2293984, 6000).astype(int)
                ns = np.array([ladder._n_end(int(lba)) for lba in lbas])
                model = np.degrees(theta(ns, ladder.u, ladder.v))
                if ladder.correction:
                    corr = load_correction(str(folder / 'correction.json'))
                    model -= corr(ladder._fit_radius(ns))
                    # Clamp contract and process-pickle compatibility.
                    cloned = pickle.loads(pickle.dumps(corr))
                    assert cloned(corr.lo - 1) == cloned(corr.lo)
                    assert cloned(corr.hi + 1) == cloned(corr.hi)
                truth = np.array([math.degrees(dev.track_angle((int(lba) // 16 + 1) * 16)) for lba in lbas])
                assert np.std(model - truth) < .5
                ref_angle = dev.track_angle((ladder.ref // 16 + 1) * 16)
                target_angles = [dev.track_angle((t['lba'] // 16 + 1) * 16) - ref_angle for t in ladder.targets]
                rung_error = np.array([t['unwrapped_deg'] for t in ladder.targets]) - np.degrees(target_angles)
                assert max(abs(rung_error - np.median(rung_error))) < 180
            if independent_rms:
                _assert_independent_quality(independent_rms)


def test_independent_quality_rejects_flat_angle_estimator(monkeypatch):
    from discprobe import varpitch

    fit = varpitch.repeated_spline

    def flat_estimate(radius, first, again, sigma):
        spline, stats = fit(radius, first, again, sigma)
        constant = float(np.median((np.asarray(first) + again) / 2))
        return dict(spline, c=[constant] * len(spline['c'])), stats

    monkeypatch.setattr(varpitch, 'repeated_spline', flat_estimate)
    rms = [_pitch_case('step', 100, seed)[2]['correction_validation']['independent_rms_deg']
           for seed in PITCH_SEEDS]
    with pytest.raises(AssertionError, match='independent median RMS'):
        _assert_independent_quality(rms)


def test_seed4_noise_does_not_start_correction():
    messages = []
    dev = SimDrive(seed=4, reread_delay_ms=35, jitter_us=60, outlier_rate=.01)
    ladder = Ladder(dev, reps=16, max_targets=14, state_check=False, speed_kbs=None, log=messages.append)
    assert ladder.run()['completion_status'] == 'target_reached'
    assert len(ladder.targets) == 16
    assert ladder.bend is None and not ladder.probes
    assert any('Read noise is high (median scatter 3.29 deg' in line for line in messages)


def test_loo_refinement_follows_corners_on_uneven_radii(monkeypatch):
    from discprobe.varpitch import refinement_mask

    radii = np.array([25., 25.2, 25.4, 25.7, 26., 26.2, 26.6, 26.9, 27.])

    def points(angles):
        return [dict(lba=i, radius_mm=r, first=dict(phi_deg=y, sigma_deg=.02),
                     again=dict(phi_deg=y, sigma_deg=.02)) for i, (r, y) in enumerate(zip(radii, angles))]

    slope = points(12 * (radii - 26))
    monkeypatch.setenv('DISCPROBE_GEO_REFINE', 'slope')
    assert Ladder(None)._dense_refinement_mask(slope).all()
    monkeypatch.delenv('DISCPROBE_GEO_REFINE', raising=False)
    ladder = Ladder(None)
    ladder.ranges = [(0, len(radii))]
    assert not ladder._dense_refinement_mask(slope).any()
    assert not refinement_mask(points(4 * (radii - 26) ** 3), loo=True).any()
    bend = points(12 * abs(radii - 26))
    corner = ladder._dense_refinement_mask(bend)
    assert corner[3:5].all() and not corner[[0, -1]].any()
    ladder.ranges = [(0, 4), (4, len(radii))]
    assert not ladder._dense_refinement_mask(bend).any()


@pytest.mark.parametrize('mode,auto_correct,completes', [('slope', True, False), ('loo', False, False),
                                                         ('loo', True, True), (None, True, True)])
def test_chi2_fallback_for_bent_disc(monkeypatch, mode, auto_correct, completes):
    if mode is None:
        monkeypatch.delenv('DISCPROBE_GEO_REFINE', raising=False)
    else:
        monkeypatch.setenv('DISCPROBE_GEO_REFINE', mode)
    dev = SimDrive(phi_profile='i218', rev_period_ms=26, jitter_us=60, outlier_rate=.01,
                   reread_delay_ms=35, seed=0)
    ladder = Ladder(dev, ranges=[(20000, 2294000)], speed_kbs=None, auto_correct=auto_correct, log=lambda *_: None)
    if completes:
        assert ladder.run()['completion_status'] == 'target_reached'
        assert ladder.correction
        assert any(check['reason'].startswith('first bend;') for check in ladder.prediction_checks)
    else:
        with pytest.raises(RuntimeError, match=r'chi2/dof 75\.3, worst residual 3\.1 deg; .*whole-turn'):
            ladder.run()
        assert ladder.completion_status == 'unwrap_ambiguous'


@pytest.mark.parametrize('limit', ['points', 'time'])
def test_dense_limits_keep_existing_reads(monkeypatch, limit):
    from discprobe import geo

    elapsed = 0.
    messages = []
    dev = SimDrive(phi_profile='i218', rev_period_ms=26, jitter_us=20, outlier_rate=0, seed=7)
    ladder = Ladder(dev, ranges=[(20000, 2294000)], speed_kbs=None, log=messages.append)
    original = ladder.tp._measure

    def count_read(lba, label):
        nonlocal elapsed
        m = original(lba, label)
        if ladder.progress_stage == 'measuring angle correction':
            elapsed += 1
        return m

    monkeypatch.setattr(ladder.tp, '_measure', count_read)
    monkeypatch.setattr(geo, 'time', SimpleNamespace(monotonic=lambda: elapsed))
    if limit == 'points':
        monkeypatch.setattr(geo, 'MAX_DENSE_POINTS', 30)
    else:
        retry_after = 49 * 2 * ladder.reps
        deadline = retry_after * 4
        measure = ladder.measure

        def retry_at_deadline(lba, reps=None):
            nonlocal elapsed
            result = measure(lba, reps)
            if elapsed == retry_after:
                elapsed = deadline - 5  # a sudden stall during a read, then a settle retry
                return None
            return result

        monkeypatch.setattr(ladder, 'measure', retry_at_deadline)
        monkeypatch.setattr(geo, 'MAX_DENSE_SECONDS', deadline)
    ladder.run()
    assert len(ladder.targets) == 64
    assert len(ladder.probes) >= 22   # a DVD keeps a quarter of the addresses for checks: 23 of 30
    assert ladder.correction['validation']['probe_limit'] == limit
    assert any(f'reached its {"point" if limit == "points" else "time"} limit' in m for m in messages)
    if limit == 'points':
        assert len(ladder.probes) + len(ladder.correction_checks) <= 30
        assert ladder.correction_checks
    else:
        assert elapsed == deadline
        assert ladder.T is not None and ladder._dense_deadline is None
        assert not ladder.correction_checks


@pytest.mark.parametrize('seconds', [49.5, 125., 20.])
def test_dense_time_reserves_checks_and_outer_edge(monkeypatch, seconds):
    from discprobe import geo

    ladder = Ladder(None, media='cd', log=lambda *_: None)
    ladder.audio = True
    ladder.ranges = [(4498, 356244)]
    ladder.ref, ladder.T = 180371, .0317
    ladder.n_ref = ladder._n_end(ladder.ref)
    ladder.completion_status = 'target_reached'
    elapsed = 0.

    def read(lba):
        nonlocal elapsed
        cost = seconds
        if seconds == 20. and len(ladder.probes) >= 35:
            cost = 68.  # sustained slowdown
        elapsed += cost / 2
        n = ladder._n_end(lba)
        return dict(lba=lba, n=n, phase_deg=math.degrees(ladder._predict(n)) % 360, sigma_deg=.2)

    monkeypatch.setattr(geo, 'time', SimpleNamespace(monotonic=lambda: elapsed))
    monkeypatch.setattr(ladder, '_measure_retry', read)
    ladder.dense_correction()
    assert elapsed <= geo.MAX_DENSE_SECONDS
    assert ladder.correction['radius_valid_mm'] == [ladder._fit_radius(ladder._n_end(l)) for l in (4498, 356243)]
    stats = ladder.correction['validation']
    assert stats['checks_planned'] == stats['independent_checks'] > 0
    assert stats['checks_not_read'] == 0
    assert ladder.completion_status == ('correction_unvalidated' if seconds == 125. else 'target_reached')


def test_partial_run_has_task_scoped_trust():
    ladder = PhaseOracle(readable=[(850000, 1200000)])
    fit = ladder.run()
    # The 1%-98% default moves the reference and candidate grid; this readable
    # island now supplies 16 rungs (the former 3%-85% grid supplied 17).
    assert len(ladder.targets) == 16
    assert fit['completion_status'] == 'candidates_exhausted'
    lo, hi = fit['measured_span_mm']
    local = [lo + .01, hi - .01]
    assert assess_range(fit, local)['covered']
    full = assess_range(fit, [24.5, 56])
    assert not full['covered'] and len(full['extrapolated_mm']) == 2
    assert full['conditional_angle_sigma_deg'] > 10
    with tempfile.TemporaryDirectory(prefix='geo-coverage-') as temp:
        folder = Path(temp) / 'geo-AUDIT-20261107-000000'
        write_outputs(ladder, str(folder))
        summary = str(folder / 'summary.json')
        run = Result(str(folder), 'geo', 'AUDIT', '20261107-000000')
        assert not run.geo_complete() and not run.reliable()
        assert run.reliable(local) and not run.reliable([24.5, 56])
        assert latest_geo(out=temp) is None
        assert latest_geo(out=temp, radius_range=local).path == str(folder)
        assert install_blocker(summary, radius_range=local) is None
        assert 'EXTRAPOLATION' in install_blocker(summary, radius_range=[24.5, 56])
        # Both command paths use the same range assessment before creating a preset.
        from discprobe.__main__ import _export_gate
        args = SimpleNamespace(geo=summary, install=False, force=False, _radius_range=local)
        _export_gate(args)
        args._radius_range = [24.5, 56]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                _export_gate(args)
        except SystemExit:
            pass
        else:
            raise AssertionError('full-range partial export passed')


def test_three_islands_and_unsampled_model_bias():
    ladder = PhaseOracle(readable=[(100000, 500000), (850000, 1200000), (1600000, 1950000)])
    fit = ladder.run()
    islands = fit['coverage']['measured_intervals_mm']
    assert len(islands) >= 3
    assert not assess_range(fit, [islands[0][0], islands[-1][1]])['covered']
    assert range_warning(fit, [islands[0][0], islands[-1][1]])
    # A perturbation wholly between sampled addresses has exactly the same data.
    base = PhaseOracle()
    result = base.run()
    lbas = sorted(t['lba'] for t in base.targets)
    a, z = max(zip(lbas, lbas[1:]), key=lambda pair: pair[1] - pair[0])
    bump = lambda n: math.sin(math.pi * (n-a)/(z-a))**4 if a < n < z else 0.
    other = PhaseOracle(perturb=bump)
    changed = other.run()
    assert [t['lba'] for t in base.targets] == [t['lba'] for t in other.targets]
    assert result['u'] == changed['u'] and result['v'] == changed['v']
    assert changed['coverage']['model_bias'].startswith('not bounded')
    assert bump((a + z)/2) == 1
    assert changed['coverage']['largest_unsampled_gap_mm'] > 1
    # A four-degree local plateau can also sit wholly inside that gap. Its edges
    # have finite slope; sampled endpoints still cannot detect it.
    def local_step(n):
        fraction = (n - a) / (z - a)
        return 4 * min(1., max(0., min((fraction - .2) / .02, (.8 - fraction) / .02)))
    plateau = PhaseOracle(perturb=local_step)
    step_result = plateau.run()
    assert step_result['u'] == result['u'] and step_result['v'] == result['v']
    assert local_step((a+z)/2) == 4


@pytest.mark.parametrize('mode', [None, 'slope', 'loo'])
def test_wrong_turn_is_not_smoothed_away(monkeypatch, mode):
    if mode is None:
        monkeypatch.delenv('DISCPROBE_GEO_REFINE', raising=False)
    else:
        monkeypatch.setenv('DISCPROBE_GEO_REFINE', mode)

    class WrongTurn(PhaseOracle):
        def _add(self, m, predicted_deg):
            super()._add(m, predicted_deg + (360 if len(self.targets) == 5 else 0))
    ladder = WrongTurn()
    try:
        ladder.run()
    except RuntimeError as exc:
        assert 'whole-turn' in str(exc)
        assert ladder.completion_status == 'unwrap_ambiguous'
    else:
        raise AssertionError('wrong turn passed')


def test_disabled_mode_and_legacy_polynomial():
    dev = SimDrive(phi_profile='i218', rev_period_ms=26, jitter_us=20, outlier_rate=0, seed=7)
    ladder = Ladder(dev, ranges=[(20000, 2294000)], auto_correct=False, speed_kbs=None, log=lambda *_: None)
    try:
        ladder.run()
    except RuntimeError:
        pass
    assert ladder.correction is None and not ladder.probes
    with tempfile.TemporaryDirectory(prefix='geo-old-format-') as temp:
        path = Path(temp) / 'correction.json'
        path.write_text(json.dumps({'poly_in_x': [1, 2], 'radius_valid_mm': [25, 55]}))
        c = load_correction(str(path))
        assert c(40) == 2 and c(0) == 1 and c(80) == 3


def test_image_reports_actual_drawing_extrapolation():
    from discprobe import __main__ as cli, imagedisc
    from discprobe.calib import SECTOR_BITS
    with tempfile.TemporaryDirectory(prefix='geo-image-') as temp:
        root = Path(temp)
        geo = root / 'summary.json'
        geo.write_text(json.dumps({'fit': dict(u=24/.0001333, v=.00074/.0001333,
                                              bit_nm_assumed=133.3, measured_span_mm=[40.5,44.6])}))
        design = np.zeros((6000, 6000), bool)
        design[3000, 5100] = True  # 42 mm
        args = cli._build_parser()[0].parse_args(['image', '--geo', str(geo), '--output', str(root/'out.iso')])
        spans = []
        from discprobe.coverage import range_warning as real_warning
        def warning(fit, span, **kwargs):
            spans.append(span)
            return real_warning(fit, span, **kwargs)
        def write_iso(path, *_args, **_kwargs):
            Path(path).write_bytes(bytes(2048))
            return str(root / 'out.json')
        for x, expect_warning in [(5100, False), (5750, True)]:
            design[:] = False
            design[3000, x] = True
            output = io.StringIO()
            with patch.object(imagedisc, 'grid_design', return_value=design), \
                 patch.object(imagedisc, 'write_iso', side_effect=write_iso), \
                 patch.object(imagedisc, 'verify_iso', return_value=[]), \
                 patch.object(imagedisc, 'preview'), \
                 patch('discprobe.coverage.range_warning', side_effect=warning), \
                 patch.object(cli, '_image_ready'), contextlib.redirect_stdout(output):
                if expect_warning:
                    with pytest.raises(SystemExit, match='EXTRAPOLATION'):
                        cli.cmd_image(args)
                else:
                    cli.cmd_image(args)
            assert ('EXTRAPOLATION' in output.getvalue()) == expect_warning


class NoisyOracle(PhaseOracle):
    """Read noise above what each rung reports, over a smoothly varying pitch."""

    def __init__(self, phi, noise, reported, seed):
        super().__init__()
        self.tp.reserved_lba = []
        self.rng = np.random.default_rng(seed)
        self.phi, self.noise, self.reported, self.reads = phi, noise, reported, 0

    def _measure_retry(self, lba, reps=None):
        self.reads += 1
        assert self.reads < 5000, f'geo keeps measuring (last LBA {lba})'
        n = self._n_end(lba)
        r = .0001336 * math.sqrt(self.truth_u ** 2 + self.truth_v * n / math.pi)
        phase = math.degrees(theta(n, self.truth_u, self.truth_v) - theta(self.n_ref, self.truth_u, self.truth_v))
        phase += -self.phi(r) + self.rng.normal(0, self.noise)
        return dict(lba=lba, n=n, phase_deg=phase % 360, sigma_deg=self.reported,
                    std_deg=self.reported * math.sqrt(24), used=24, period_ms=20.)


def test_a_bridge_next_to_a_rung_stops_instead_of_measuring_for_ever():
    # A whole-turn Monte Carlo (2026-11-30) found the bridge one block from its nearest rung halving back onto
    # itself: the same LBA was measured again without end. It must stop as ambiguous.
    ladder = NoisyOracle(lambda r: 30.0 * math.sin((r - 24.5) * 2 * math.pi / 33.4), 1.5, .3, 21)
    with pytest.raises(RuntimeError, match='no closer bridge'):
        ladder.run()
    assert ladder.completion_status == 'unwrap_ambiguous' and ladder.reads < 5000


def test_dense_plan_only_widens_a_dvd_with_leave_one_out(monkeypatch):
    from discprobe import geo
    from discprobe.varpitch import DVD_LOO_PROBE_GAP_MM, PROBE_GAP_MM

    monkeypatch.delenv('DISCPROBE_GEO_REFINE', raising=False)
    assert Ladder(None)._dense_plan() == (DVD_LOO_PROBE_GAP_MM, geo.DVD_LOO_CHECK_EVERY, geo.MAX_DENSE_POINTS // 4)
    assert Ladder(None, media='cd')._dense_plan() == (PROBE_GAP_MM, geo.CHECK_EVERY, geo.MAX_DENSE_POINTS // 6)
    assert Ladder(None, media='bd')._dense_plan() == (PROBE_GAP_MM, geo.CHECK_EVERY, geo.MAX_DENSE_POINTS // 6)
    monkeypatch.setenv('DISCPROBE_GEO_REFINE', 'slope')
    assert Ladder(None)._dense_plan() == (PROBE_GAP_MM, geo.CHECK_EVERY, geo.MAX_DENSE_POINTS // 6)


def test_edge_midpoints_use_the_block_aligned_span():
    # _allowed aligns down: a span from 22519 starts its probes at 22512 (default DVD range, 2026-12-05 review).
    ladder = Ladder(None)
    ladder.ranges = [(22519, 900000), (940000, 942000), (960000, 2220000)]
    point = lambda lba, r: {'lba': lba, 'radius_mm': r}
    pts = [point(22512, 24.40), point(51072, 25.10), point(80000, 25.80), point(850000, 41.0), point(880000, 41.7),
           point(940000, 42.30), point(941000, 42.33),
           point(960000, 42.8), point(990000, 43.5), point(2200000, 57.2), point(2210000, 57.9)]
    assert ladder._range_index(22512) == 0 and ladder._range_index(22511 - 16) is None
    halves = sorted(ladder._dense_edge_midpoints(pts, lambda r: round(r, 3), 0.7))
    # The first interval of the first span (24.40-25.10) is halved, not the second; the 2-point island adds nothing.
    assert halves == [24.75, 41.35, 43.15, 57.55]


def test_checks_left_out_by_the_address_limit_do_not_validate(monkeypatch):
    from discprobe import geo

    messages = []
    dev = SimDrive(phi_profile='i218', rev_period_ms=26, jitter_us=20, outlier_rate=0, seed=7)
    ladder = Ladder(dev, ranges=[(20000, 2294000)], speed_kbs=None, log=messages.append)
    monkeypatch.setattr(geo, 'MAX_DENSE_POINTS', 48)   # 36 repeated points, 12 addresses for about 12 checks
    monkeypatch.setattr(ladder, '_dense_plan', lambda: (0.7, 2, 12))   # every second pair: about 17 checks wanted
    result = ladder.run()
    validation = ladder.correction['validation']
    assert validation['checks_not_read'] > 0 and validation['probe_limit'] == 'points'
    assert result['completion_status'] == 'correction_unvalidated'


def test_a_check_cut_short_by_the_deadline_is_not_read(monkeypatch):
    # A deadline inside a check's reads left its address counted as done, so checks_not_read missed it and a
    # span with another successful check still validated (docs review, 2026-12-06).
    from discprobe import geo

    def run(cut=None):
        dev = SimDrive(phi_profile='i218', rev_period_ms=26, jitter_us=20, outlier_rate=0, seed=7)
        ladder = Ladder(dev, ranges=[(20000, 2294000)], speed_kbs=None, log=lambda *_: None)
        original = ladder._measure_retry

        def cut_short(lba, *args, **kw):
            if lba == cut and ladder._dense_deadline is not None:
                raise geo._DenseDeadlineReached
            return original(lba, *args, **kw)
        monkeypatch.setattr(ladder, '_measure_retry', cut_short)
        return ladder, ladder.run()

    ladder, result = run()
    assert ladder.correction['validation']['checks_not_read'] == 0
    assert result['completion_status'] != 'correction_unvalidated'
    last = ladder.correction_checks[-1]['lba']
    ladder, result = run(cut=last)                 # the deadline arrives during the last independent check
    validation = ladder.correction['validation']
    assert validation['probe_limit'] == 'time' and validation['checks_not_read'] == 1
    assert last not in {m['lba'] for m in ladder.correction_checks}
    assert result['completion_status'] == 'correction_unvalidated'


def test_every_readable_span_with_checks_gets_one():
    dev = SimDrive(phi_profile='mild', rev_period_ms=26, jitter_us=20, outlier_rate=0, seed=0)
    ladder = Ladder(dev, ranges=[(20000, 920000), (940000, 942000), (960000, 2220000)], speed_kbs=None,
                    log=lambda *_: None)
    result = ladder.run()
    validation = ladder.correction['validation']
    spans = {ladder._range_index(m['lba']) for m in ladder.correction_checks}
    assert {0, 2} <= spans
    assert validation['unchecked_spans_mm'] == [] or result['completion_status'] == 'correction_unvalidated'
