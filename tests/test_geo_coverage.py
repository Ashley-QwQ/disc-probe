"""Coverage and continuation against the Disc Lab reader, without full-disc files."""
import contextlib
import json
import math
from pathlib import Path
import tempfile

import numpy as np
import pytest

from disclab.box import make_box
from disclab.drive import LabDrive
from disclab.lab import Lab, atomic_json
from discprobe import coverage
from discprobe.coverage import DVD_CHECK_MM, assess_range, default_range, range_warning
from discprobe import geo
from discprobe.geo import Ladder, resume_source, write_outputs
from discprobe.guide import Result
from discprobe.scsi import ScsiResult, Sense
from discprobe.sim import SimDrive
from discprobe.webui_catalog import catalogue


def test_only_bracketed_explicitly_skipped_gaps_allow_interpolation():
    fit = dict(measured_span_mm=[24, 58], coverage=dict(
        measured_intervals_mm=[[24, 38.48], [40.09, 48.6], [50.13, 54], [55, 58]],
        skipped_intervals_mm=[[38.5, 40.1], [48.75, 50.1]],
    ))
    assert not assess_range(fit, (26, 41))['covered']  # measured coverage is still reported literally
    assert range_warning(fit, (26, 41)) is None
    assert range_warning(fit, (39, 39.5)) is None  # both anchors may be outside the artwork
    assert range_warning(fit, (47, 51))
    assert range_warning(fit, (53, 56))
    assert range_warning(fit, (23, 37))
    assert coverage.calibration_gaps(fit, 'dvd') == [[48.6, 50.13], [54., 55.]]
    assert coverage.drawable_intervals(fit, fit['coverage']['measured_intervals_mm']) == [
        [24, 48.6], [50.13, 54], [55, 58],
    ]


@pytest.mark.parametrize('media', ['cd', 'dvd'])
def test_simulated_bad_bands_can_be_skipped_without_claiming_measured_coverage(media, tmp_path):
    class UnreadableBands(SimDrive):
        def execute(self, cdb, *args, **kwargs):
            if cdb[0] in (0x28, 0xa8):
                lba = int.from_bytes(cdb[2:6], 'big')
                radius = self.spiral.radius(lba)
                if 39 <= radius <= 39.6 or 49.2 <= radius <= 49.6:
                    start = self._clock
                    self.idle(.005)
                    return ScsiResult(2, b'', Sense(3, 0x11, 0), int(start * 1e9), int(self._clock * 1e9))
            return super().execute(cdb, *args, **kwargs)

    bands = [[38.5, 40.1], [48.7, 50.1]]
    ladder = Ladder(UnreadableBands(media=media, jitter_us=12, outlier_rate=0), media=media,
                    skip_mm=bands, speed_kbs=None, log=lambda _: None)
    run_path = tmp_path / 'geo-X-20261130-000000'
    fit = ladder.run()
    write_outputs(ladder, str(run_path))
    run = Result(str(run_path), 'geo', 'X', '20261130-000000')
    assert fit['skipped_mm'] == bands
    assert fit['completion_status'] == 'target_reached'
    assert len(fit['coverage']['measured_intervals_mm']) == 3
    wanted = (26.2, 57) if media == 'dvd' else (26, 56)
    assert run.reliable() and run.reliable(wanted)
    assert len(assess_range(fit, wanted)['extrapolated_mm']) == 2
    assert not coverage.calibration_gaps(fit, media)
    assert not any(event.sense.startswith('3/') for event in ladder.tp.events)
    row, = catalogue(tmp_path, tmp_path)[media]
    assert row['s'] in ('good', 'usable')
    assert row['calibration_issue'] is None
    assert len(row['measured_intervals_mm']) == 3
    assert row['drawable_intervals_mm'] == [[row['measured_intervals_mm'][0][0], row['measured_intervals_mm'][-1][1]]]


def identity_records(total, code):
    """Sectors of the four copies of a disc identity record, as burned on a disc made with --disc-id."""
    from discprobe import discid
    record = discid.create(code=code, command='random')
    slots = {}
    for index, start in enumerate(discid.positions(total)):
        raw = discid.encode_copy(record, index)
        slots.update({start + i: raw[i * 2048:(i + 1) * 2048] for i in range(4)})
    return slots


@contextlib.contextmanager
def lab_disc(tmp_path, *, with_gaps, sectors=2251920, records=False):
    with tempfile.TemporaryDirectory(dir=tmp_path, prefix='geo-lab-') as folder:
        lab = Lab(folder)
        make_box(lab, 'dvd-r', 1, seed=178)
        disc = lab.box()['discs'][0]
        answers = lab.answers()
        truth = answers['discs'][disc]
        truth.update(ecc_um=0.0, varpitch_deg=[0.0] * len(truth['varpitch_r_mm']))
        if not with_gaps:
            # With this inner radius the pre-existing search already reaches 24.5 mm.
            truth['u'] -= 1400
        answers['readers']['gh70n'].update(jitter_us=2, outlier_rate=0)
        atomic_json(lab.answers_path, answers)
        with lab.locked_state() as state:
            state['drives']['X:']['tray'] = disc
            state['burns'][disc] = dict(closed=True, sessions=[
                dict(start_lba=0, sectors=sectors, mode='imapi', iso='unused.iso')])

        slots = identity_records(sectors, 'LAB-DVD') if records else {}

        class Reader(LabDrive):
            def __init__(self):
                super().__init__(lab, 'X:')
                if records:
                    self.identity_sectors = dict(slots)
                elif with_gaps:
                    # The production metadata probe sees an old random-data disc.
                    self.identity_sectors[-1] = b''

            def _content(self, lba, count):
                return b''.join(slots.get(lba + i) or np.random.default_rng(lba + i).bytes(2048)
                                for i in range(count))

        yield lab, Reader


def read_ladder(reader, **kwargs):
    with reader() as drive:
        ladder = Ladder(drive, speed_kbs=5540, log=lambda _: None, **kwargs)
        fit = ladder.run()
    return ladder, fit


def test_repairs_absent_identity_slots_on_lab_disc(tmp_path):
    with lab_disc(tmp_path, with_gaps=True) as (_, reader):
        ladder, fit = read_ladder(reader)
        assert fit['completion_status'] == 'target_reached'
        assert assess_range(fit, default_range('dvd'))['covered']
        assert len(ladder.targets) > 22
        assert {750144, 1501568} <= {t['lba'] for t in ladder.targets[22:]}


def test_continues_saved_rungs_on_same_lab_disc(tmp_path, monkeypatch):
    with lab_disc(tmp_path, with_gaps=True) as (lab, reader):
        with monkeypatch.context() as patch:
            # Record the equivalent of the previous version stopping at 22 rungs.
            patch.setattr(Ladder, '_fill_coverage', lambda self: None)
            ladder, old = read_ladder(reader)
        run = Path(tmp_path) / 'geo-X-20261119-231212'
        write_outputs(ladder, str(run))
        assessment = assess_range(old, (25.8, 54.4))
        assert len(assessment['extrapolated_mm']) == 2
        previous_bytes = (run / 'targets.csv').read_bytes()
        events = Path(tmp_path) / 'events.jsonl'
        monkeypatch.setenv('DISCPROBE_EVENTS', str(events))
        resume = resume_source(run, 'dvd')
        resumed, new = read_ladder(reader, resume=resume, ref_lba=old['reference_lba'])
        assert assess_range(new, default_range('dvd'))['covered']
        assert [r['lba'] for r in resumed.targets[:22]] == [r['lba'] for r in ladder.targets]
        for i, key in enumerate(('u', 'v')):
            assert abs(new[key] - old[key]) <= math.sqrt(old['covariance_uv'][i][i])
        assert (run / 'targets.csv').read_bytes() == previous_bytes
        rows = list(map(json.loads, events.read_text(encoding='utf-8').splitlines()))
        assert [e['rung'] for e in rows if e['type'] == 'geo_point'] == list(range(23, len(resumed.targets) + 1))
        assert lab.root.is_dir()


def test_resumes_interrupted_target_on_same_lab_disc(tmp_path, monkeypatch):
    measure = Ladder._measure_retry
    failed = []

    def stop_on_seventh(ladder, lba, reps=None):
        if len(ladder.targets) == 6:
            ladder.tp._measure(lba, 'target')
            failed.append(lba)
            raise RuntimeError('spindle speed never settled')
        return measure(ladder, lba, reps)

    with lab_disc(tmp_path, with_gaps=False) as (_, reader), reader() as drive:
        ladder = Ladder(drive, speed_kbs=5540, log=lambda _: None)
        with monkeypatch.context() as patch:
            patch.setattr(Ladder, '_measure_retry', stop_on_seventh)
            with pytest.raises(RuntimeError, match='spindle speed never settled'):
                ladder.run()
        run = tmp_path / 'geo-X-20261119-231213'
        write_outputs(ladder, str(run), 'spindle speed never settled')
        original = {name: (run / name).read_bytes() for name in ('summary.json', 'targets.csv', 'events.csv')}
        resume = resume_source(run, 'dvd')
        assert resume[0]['fit']['failed_candidates'] == failed
        resumed, fit = read_ladder(reader, resume=resume, ref_lba=ladder.ref)
        assert [t['lba'] for t in resumed.targets[:7]] == [t['lba'] for t in ladder.targets] + failed
        assert fit['completion_status'] == 'target_reached'
        assert all((run / name).read_bytes() == data for name, data in original.items())


def test_lab_disc_with_coverage_does_not_add_rungs(tmp_path):
    with lab_disc(tmp_path, with_gaps=False) as (_, reader):
        ladder, fit = read_ladder(reader)
        assert fit['completion_status'] == 'target_reached'
        assert assess_range(fit, default_range('dvd'))['covered']
        assert len(ladder.targets) == 22


def test_reaches_the_check_disc_edge_when_the_last_rung_falls_short(tmp_path, monkeypatch):
    # A user's DVD measured to 56.995 mm and could not make a check disc (26.2-57.0 mm); this smaller disc's
    # outermost rung lands at 56.95 mm.
    with lab_disc(tmp_path, with_gaps=False, sectors=2230000) as (_, reader):
        monkeypatch.setattr(geo, 'wanted_range', default_range)
        before, old = read_ladder(reader)
        monkeypatch.undo()
        ladder, fit = read_ladder(reader)
    assert assess_range(old, DVD_CHECK_MM)['extrapolated_mm']
    assert fit['completion_status'] == 'target_reached' and len(ladder.targets) > len(before.targets)
    assert assess_range(fit, DVD_CHECK_MM)['covered']
    assert range_warning(fit, DVD_CHECK_MM) is None


def test_a_check_disc_edge_out_of_reach_still_completes(tmp_path, monkeypatch):
    monkeypatch.setattr(coverage, 'DVD_CHECK_MM', (26.2, 59.5))     # beyond the recorded area
    with lab_disc(tmp_path, with_gaps=False, sectors=2230000) as (_, reader):
        ladder, fit = read_ladder(reader)
    assert fit['completion_status'] == 'target_reached'
    assert assess_range(fit, default_range('dvd'))['covered']


@pytest.mark.parametrize(('limit', 'value', 'rungs'), [('MAX_COVERAGE_READS', 1, 23), ('MAX_COVERAGE_SECONDS', 0, 22)])
def test_lab_disc_at_coverage_budget_keeps_unmeasured_bands(tmp_path, monkeypatch, limit, value, rungs):
    monkeypatch.setattr(geo, limit, value)
    with lab_disc(tmp_path, with_gaps=True) as (_, reader):
        ladder, fit = read_ladder(reader)
        assert len(ladder.targets) == rungs
        assert fit['completion_status'] == 'coverage_incomplete'
        assert assess_range(fit, default_range('dvd'))['extrapolated_mm']


@contextlib.contextmanager
def lab_cd(tmp_path, sectors=352646, records=False):
    """A random-data CD-R burned without an identity record (a user's DH16AFSH, 2026-11-24), or with one."""
    with tempfile.TemporaryDirectory(dir=tmp_path, prefix='geo-lab-cd-') as folder:
        lab = Lab(folder)
        make_box(lab, 'cd-r', 1, seed=178)
        disc = lab.box()['discs'][0]
        answers = lab.answers()
        truth = answers['discs'][disc]
        truth.update(ecc_um=0.0, **({'varpitch_deg': [0.0] * len(truth['varpitch_r_mm'])} if 'varpitch_r_mm' in truth else {}))
        answers['readers']['gh70n'].update(jitter_us=2, outlier_rate=0)
        atomic_json(lab.answers_path, answers)
        with lab.locked_state() as state:
            state['drives']['X:']['tray'] = disc
            state['burns'][disc] = dict(closed=True, sessions=[
                dict(start_lba=0, sectors=sectors, mode='imapi', iso='unused.iso')])

        slots = identity_records(sectors, 'LAB-CD') if records else {}

        class Reader(LabDrive):
            def __init__(self):
                super().__init__(lab, 'X:')
                if records:
                    self.identity_sectors = dict(slots)
                else:
                    self.identity_sectors[-1] = b''   # the identity slots hold random data, not records

            def _content(self, lba, count):
                return b''.join(slots.get(lba + i) or np.random.default_rng(lba + i).bytes(2048)
                                for i in range(count))

        yield Reader


def test_repairs_absent_identity_slots_on_lab_cd(tmp_path):
    with lab_cd(tmp_path) as reader:
        with reader() as drive:
            ladder = Ladder(drive, speed_kbs=None, media='cd', log=lambda _: None)
            fit = ladder.run()
    copies = ladder.tp.summary['disc_identity']['copies']
    assert all(c['status'] == 'missing' for c in copies)
    assert fit['completion_status'] == 'target_reached'
    assert assess_range(fit, default_range('cd'))['covered']
    # the slots at a third and two thirds were measured through, not left as holes
    thirds = [c['lba'] for c in copies[1:3]]
    assert all(not any(a <= lba < z for a, z in ladder.tp.reserved_lba) for lba in thirds)


def _check_identity_slots_bracketed(ladder, fit, media, hole_mm):
    copies = ladder.tp.summary['disc_identity']['copies']
    assert [c['status'] for c in copies] == ['ok'] * 4
    assert fit['completion_status'] == 'target_reached'
    cov = fit['coverage']
    # The slots stay holes in what was measured; they are only bracketed by readings at both edges.
    identity = cov['identity_intervals_mm']
    assert len(identity) == 2 and len(cov['measured_intervals_mm']) == 3
    assert all(lo < hi <= lo + hole_mm for lo, hi in identity)
    assert len(assess_range(fit, default_range(media))['extrapolated_mm']) == 2
    assert not coverage.calibration_gaps(fit, media)
    joined = coverage.drawable_intervals(fit, cov['measured_intervals_mm'])
    assert joined == [[cov['measured_intervals_mm'][0][0], cov['measured_intervals_mm'][-1][1]]]
    assert range_warning(fit, list(default_range(media))) is None


def test_identity_slots_on_cd_do_not_stop_the_measurement(tmp_path):
    # A user's CD-RW burned with an identity record stopped as coverage_incomplete with holes of
    # 38.96-39.55 and 49.50-49.97 mm: the guards around the slots are 0.3 mm a side on a CD (2026-12-08).
    with lab_cd(tmp_path, records=True) as reader:
        ladder, fit = read_ladder(reader, media='cd')
    _check_identity_slots_bracketed(ladder, fit, 'cd', .7)


def test_identity_slots_on_dvd_do_not_stop_the_measurement(tmp_path):
    with lab_disc(tmp_path, with_gaps=True, records=True) as (_, reader):
        ladder, fit = read_ladder(reader)
    _check_identity_slots_bracketed(ladder, fit, 'dvd', .15)


def test_saved_identity_slot_run_continues_on_the_same_cd(tmp_path, monkeypatch):
    # The CD-RW's saved run stopped as coverage_incomplete; continuing it keeps every saved rung.
    with lab_cd(tmp_path, records=True) as reader:
        with monkeypatch.context() as patch:
            patch.setattr(Ladder, '_identity_gaps', lambda self: [])     # the version that stopped
            ladder, old = read_ladder(reader, media='cd')
        assert old['completion_status'] == 'coverage_incomplete'
        run = Path(tmp_path) / 'geo-X-20261208-171142'
        write_outputs(ladder, str(run))
        resumed, new = read_ladder(reader, media='cd', resume=resume_source(run, 'cd'),
                                   ref_lba=old['reference_lba'])
    assert new['completion_status'] == 'target_reached'
    n = len(ladder.targets)
    assert [r['lba'] for r in resumed.targets[:n]] == [r['lba'] for r in ladder.targets]
    assert len(resumed.targets) - n <= 4, len(resumed.targets) - n
    assert not coverage.calibration_gaps(new, 'cd')


def test_identity_slot_needs_readings_at_both_edges():
    fit = dict(coverage=dict(measured_intervals_mm=[[25.0, 38.98], [39.70, 57.0]],
                             identity_intervals_mm=[[38.98, 39.57]]))
    # The reading after the slot is 0.13 mm past its edge: that stretch was not measured.
    assert coverage.calibration_gaps(fit, 'cd') == [[38.98, 39.70]]
    fit['coverage']['measured_intervals_mm'][1][0] = 39.57
    assert not coverage.calibration_gaps(fit, 'cd')


def test_mini_cd_is_complete_at_its_own_edge(tmp_path, monkeypatch):
    # A 22-minute Mini CD-RW (98,850 sectors, issue #50) ends near 37-40 mm; the 56 mm of a full disc is not there.
    with lab_cd(tmp_path, sectors=98850) as reader:
        monkeypatch.setattr(geo, 'default_range', lambda media, span=None, end=None: default_range(media, span))
        monkeypatch.setattr(geo, 'wanted_range', lambda media, span=None, end=None: default_range(media, span))
        _, old = read_ladder(reader, media='cd')
        monkeypatch.undo()
        ladder, fit = read_ladder(reader, media='cd')
    assert old['completion_status'] == 'coverage_incomplete'
    end = fit['coverage']['readable_end_mm']
    assert 36 < end < 41 and fit['coverage']['measured_intervals_mm'][-1][1] >= end - .002
    assert fit['completion_status'] == 'target_reached'
    assert not coverage.calibration_gaps(fit, 'cd')
    # a picture asked for out to 56 mm is still refused at the radii it uses
    assert coverage.range_warning(fit, [26.0, 56.0]).startswith('EXTRAPOLATION')


def test_full_disc_requirement_is_unchanged_by_its_readable_end(tmp_path):
    with lab_disc(tmp_path, with_gaps=False) as (_, reader):
        ladder, fit = read_ladder(reader)
    assert fit['coverage']['readable_end_mm'] > default_range('dvd')[1]
    assert coverage.default_range('dvd', None, coverage.readable_end(fit)) == default_range('dvd')


def test_explicit_ranges_measure_through_absent_identity_slots(tmp_path):
    # Disc Studio passes --ranges 0-(sectors-16), which skips the coverage repair: the empty slots stayed
    # holes and image refused the run (2026-11-28). They are freed when the range is set up instead.
    with lab_cd(tmp_path) as reader:
        with reader() as drive:
            ladder = Ladder(drive, speed_kbs=None, media='cd', log=lambda _: None, ranges=[(0, 352646 - 16)])
            fit = ladder.run()
    copies = ladder.tp.summary['disc_identity']['copies']
    thirds = [c['lba'] for c in copies[1:3]]
    assert fit['completion_status'] == 'target_reached'
    assert all(not any(a <= lba < z for a, z in ladder.tp.reserved_lba) for lba in thirds)
    assert all(any(a <= lba < z for a, z in ladder.ranges) for lba in thirds)


def test_whole_turn_stop_measures_again_from_other_reference_points(tmp_path, monkeypatch, capsys):
    from discprobe.__main__ import main
    original, seen = Ladder.run, []

    def run(self):
        seen.append(self.ref_fraction)
        if self.ref_fraction is None:      # the default reference point loses count, as on MyMedia DVD-R
            self.completion_status = 'unwrap_ambiguous'
            raise RuntimeError('after the rung at LBA 1: chi2/dof 360.0, worst residual 120.0 deg; '
                               'a whole-turn count is probably wrong, so the fit was stopped')
        return original(self)

    monkeypatch.setattr(Ladder, 'run', run)
    main(['geo', '--sim', 'cav', '--seed', '7', '--out', str(tmp_path), '--lang', 'en'])
    out = capsys.readouterr().out
    assert seen == [None, geo.TURN_RETRY_FRACTIONS[0]]
    assert 'Measuring again from another one, 44% of the way across the readable area (1 of 3).' in out
    stopped, finished = sorted(tmp_path.glob('geo-*/summary.json'))
    assert 'whole-turn count' in json.loads(stopped.read_text(encoding='utf-8'))['stopped']
    saved = json.loads(finished.read_text(encoding='utf-8'))
    assert saved['fit']['completion_status'] == 'target_reached' and saved['args']['ref_fraction'] == 0.435


def test_an_asked_for_reference_point_is_not_moved(tmp_path, monkeypatch):
    from discprobe.__main__ import main
    seen = []

    def run(self):
        seen.append(self.ref_fraction)
        self.completion_status = 'unwrap_ambiguous'
        raise RuntimeError('a whole-turn count is probably wrong, so the fit was stopped')

    monkeypatch.setattr(Ladder, 'run', run)
    with pytest.raises(SystemExit):
        main(['geo', '--sim', 'cav', '--seed', '7', '--ref-lba', '1000000', '--out', str(tmp_path), '--lang', 'en'])
    assert seen == [None]
    seen.clear()
    with pytest.raises(SystemExit):           # every retry used: it stops as before
        main(['geo', '--sim', 'cav', '--seed', '7', '--out', str(tmp_path / 'all'), '--lang', 'en'])
    assert seen == [None, *geo.TURN_RETRY_FRACTIONS]


def _ltva_bd_fit(variance_u):
    # BH10LS30 + Ritek BD-R read at a constant 3295 rpm (2026-12-05): nine rungs, three readable
    # ranges, so the measured intervals have holes and stop at 54.3 mm.
    return dict(media='bd', u=321987.287, v=4.3001932, bit_nm_assumed=74.5,
                covariance_uv=[[variance_u, 0.], [0., variance_u * 1e-10]],
                measured_span_mm=[25.674, 54.295],
                coverage=dict(measured_intervals_mm=[[25.674, 36.121], [41.156, 42.509], [54.295, 54.295]]))


def test_blu_ray_preset_is_judged_by_angle_sigma_not_by_holes():
    tight = _ltva_bd_fit(1e-4)
    assert assess_range(tight, coverage.BD_PRESET_MM)['conditional_angle_sigma_deg'] < .6
    assert range_warning(tight, coverage.BD_PRESET_MM) is None
    # The same holes on a DVD angle map are still extrapolation.
    assert range_warning({**tight, 'media': 'dvd'}, coverage.DVD_PRESET_MM).startswith('EXTRAPOLATION')
    loose = _ltva_bd_fit(4e-4)
    assert 'angle sigma' in range_warning(loose, coverage.BD_PRESET_MM)
    assert 'covariance' in range_warning({**tight, 'covariance_uv': None}, coverage.BD_PRESET_MM)


def test_blu_ray_geo_points_at_the_blu_ray_preset_only(tmp_path):
    from argparse import Namespace
    from discprobe import guide
    args = Namespace(media='bd', speed=None, drive='E:', out=str(tmp_path), sim=None)
    run = tmp_path / 'geo-E-20261205-104016'
    run.mkdir()
    res = dict(_ltva_bd_fit(1e-4), chi2_per_dof=1.08, angle_sigma_measured_span_deg=.25)
    text = '\n'.join(guide.after_geo(args, res, str(run)))
    assert 'disexport --media bd --geo' in text
    assert ' image ' not in text and '--r-min' not in text and '--r-max' not in text


def test_installing_a_blu_ray_preset_checks_the_preset_range(tmp_path, monkeypatch):
    # --install skipped the plain export's gate and called install_blocker without a range, so an angular
    # Blu-ray fit too loose to export could still be installed (docs review, 2026-12-06).
    import json
    from discprobe import guide
    from discprobe.__main__ import main
    run = tmp_path / 'geo-E-20261205-104016'
    run.mkdir()
    (run / 'summary.json').write_text(json.dumps({'fit': _ltva_bd_fit(4e-4)}), encoding='utf-8')
    seen = []

    def blocker(geo_summary, allow_simulated=False, radius_range=None):
        seen.append(radius_range)
        return 'stop here'
    monkeypatch.setattr(guide, 'install_blocker', blocker)
    with pytest.raises(SystemExit):
        main(['disexport', '--media', 'bd', '--geo', str(run / 'summary.json'), '--sectors', '12219392',
              '--install', '--dis-presets', str(tmp_path / 'presets.json'), '--lang', 'en'])
    assert seen == [coverage.BD_PRESET_MM]
