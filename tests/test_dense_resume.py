"""Continue an unvalidated angle correction with synthetic phases only."""
import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from discprobe import geo, guide, webui_catalog


def instrument(media, resume=None):
    ranges = [(20000, 2294000)] if media == 'dvd' else None
    ladder = geo.Ladder(None, media=media, ranges=ranges, log=lambda *_: None, resume=resume)
    last = 359843 if media == 'cd' else 2295103
    tp = ladder.tp
    tp.setup = tp.cache_test = ladder.check_rotation = ladder.settle = lambda: None
    tp.audio, tp.strategy, tp.block, tp.last_lba = media == 'cd', 'far', ladder.block, last
    tp.summary = dict(setup=dict(last_lba=last), identity=dict(drive='D', firmware='1', disc='A'))
    ladder._random_parts = lambda ranges: ranges
    ladder.T = .02
    ladder.calls = []

    def read(lba, reps=None):
        ladder.calls.append(lba)
        n = ladder._n_end(lba)
        phase = math.degrees(ladder._predict(n)) + (179.98 if resume else 0.)
        return dict(lba=lba, n=n, phase_deg=phase % 360, sigma_deg=.1, std_deg=.5, period_ms=20., used=24)

    ladder._measure_retry = read
    return ladder


def saved_run(folder, media, failed=False):
    a = instrument(media)

    def original():
        a.failed_candidates = []
        a.completion_status = 'target_reached'
        a.cov, a.chi2_dof = np.eye(3) * 1e-16, 1.
        lo, hi = a.ranges[0]
        for lba in np.linspace(lo, hi - a.block, 22):
            m = a._measure_retry(a._allowed(int(lba)))
            pred = math.degrees(a._predict(m['n']))
            a.targets.append(dict(m, predicted_deg=pred, unwrapped_deg=pred, residual_deg=0.))
        # The interrupted first pass never started the DVD edge refinement.
        if not failed:
            a._dense_edge_midpoints = lambda *args: set()
        a.dense_correction()
        if failed:
            m = a.correction_checks[0]
            m.update(phase_deg=(m['phase_deg'] + 1) % 360, error_deg=1.)
            del a.correction_checks[1:]
        else:
            del a.probes[-3:]
            a.correction_checks.clear()
        stats = a.correction['validation']
        stats.update(points=len(a.probes), independent_checks=len(a.correction_checks))
        stats.pop('checks_planned')
        a.completion_status = 'correction_unvalidated'
        a.bend = True
        geo.write_outputs(a, folder)

    a._measure_ladder = original
    a.run()
    return a


@pytest.mark.parametrize('media,legacy', [('dvd', False), ('cd', True)])
def test_resume_rotated_disc_only_reads_missing_radii_and_checks(tmp_path, media, legacy):
    root = tmp_path / 'geo-D-20261215-120000'
    a = saved_run(root, media)
    if legacy:
        (root / 'targets.csv').unlink()
    original = {p: p.read_bytes() for p in root.iterdir()}
    run = guide.Result(str(root), 'geo', 'D', '20261215-120000')
    assert webui_catalog.calibration_issue(run, {})['can_resume'] is True
    detail = webui_catalog.measurement(run)
    assert detail['can_resume'] is True and detail['retry_kind'] == 'rung'
    args = SimpleNamespace(media=media, out=str(tmp_path), drive='D:', sim=None)
    assert '--resume' in ' '.join(guide.after_geo(args, run.fit, str(root)))
    b = instrument(media, geo.resume_source(root, media))
    result = b.run()
    assert result['completion_status'] == 'target_reached'
    assert len(b.targets) == (0 if legacy else len(a.targets))
    assert b.probes[:len(a.probes)] == a.probes
    assert len(b.probes) == len(a.probes) + 3
    assert not set(b.calls[3:-3]).intersection(p['lba'] for p in a.probes)
    assert len(b.calls) == 6 + 6 + len(b.correction_checks)
    assert result['correction_validation']['independent_max_deg'] < .01
    assert result['state_check']['verdict'] == 'steady'
    assert b.correction['radius_valid_mm'][1] >= result['coverage']['measured_intervals_mm'][-1][1]
    geo.write_outputs(b, tmp_path / 'continued')
    assert {p: p.read_bytes() for p in root.iterdir()} == original


def test_bad_saved_check_stays_out_of_fit_and_can_still_fail(tmp_path):
    old = saved_run(tmp_path, 'dvd', failed=True)
    check = old.correction_checks[0]['lba']
    b = instrument('dvd', geo.resume_source(tmp_path, 'dvd'))
    result = b.run()
    assert check not in b.calls[3:-3] and check not in {p['lba'] for p in b.probes}
    assert result['correction_validation']['independent_max_deg'] == pytest.approx(1.)
    assert result['correction_validation']['independent_rms_deg'] < .5
    assert result['completion_status'] == 'correction_unvalidated'
    geo.write_outputs(b, tmp_path / 'second')
    again = instrument('dvd', geo.resume_source(tmp_path / 'second', 'dvd'))
    assert again.run()['completion_status'] == 'correction_unvalidated'
    data = json.loads((tmp_path / 'probes.json').read_text(encoding='utf8'))
    data['independent_checks'] = []
    (tmp_path / 'probes.json').write_text(json.dumps(data), encoding='utf8')
    with pytest.raises(ValueError, match='incomplete'):
        geo.resume_source(tmp_path, 'dvd')


def test_resume_refuses_different_disc_drive_speed_or_inconsistent_anchors(tmp_path):
    saved_run(tmp_path, 'cd')
    for field in ('disc', 'drive', 'firmware', 'period', 'anchor'):
        b = instrument('cd', geo.resume_source(tmp_path, 'cd'))
        if field == 'period':
            b.T *= 1.03
        elif field == 'anchor':
            b.resume[1][0]['phase_deg'] += 5.
        else:
            b.tp.summary['identity'][field] = 'other'
        with pytest.raises(RuntimeError, match='original drive'):
            b.run()
        assert len(b.calls) <= 3
    summary, _ = geo.resume_source(tmp_path, 'cd')
    summary['fit']['state_check'] = dict(verdict='changed')
    assert not geo.resume_supported(summary, 'cd')


@pytest.mark.parametrize('lang', ['en', 'zh'])
def test_resume_and_picture_help_and_explicit_radius_warning(monkeypatch, capsys, lang):
    from discprobe import __main__ as cli, i18n

    monkeypatch.setattr(cli, 'cmd_image', lambda args: None)
    monkeypatch.setattr(i18n, '_lang', lang)
    _, sub, _ = cli._build_parser()
    for command in ('geo', 'calibrate'):
        assert '--resume' in sub.choices[command].format_help()
    assert ('ring' if lang == 'en' else '环带') in sub.choices['image'].format_help()
    args = ['image', '--geo', 'geo.json', '--picture', 'art.png', '--output', 'pic.iso']
    cli._main(args)
    assert '--r-max' not in capsys.readouterr().err
    cli._main(args + ['--r-max=50'])
    warning = capsys.readouterr().err
    assert '--r-max' in warning and '--diameter-mm' in warning
    assert ('resize' if lang == 'en' else '调整图片大小') in warning
