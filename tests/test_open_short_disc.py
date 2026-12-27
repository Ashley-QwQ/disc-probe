"""A measurement burn that stopped partway leaves the disc open; it is refused at the first check (ZeonMok, v1.0.2)."""
import argparse
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from discprobe import calibrate, i18n, timing, webui_catalog
from discprobe.measurement_disc import short_recording
from test_fault_fixes import Disc


def report(*, lra=287, tracks=1, status='incomplete', lra_valid=True, last_lba=2297887):
    return {key: dict(parsed=value) for key, value in dict(
        configuration=dict(current_profile=0x11, current_profile_name='DVD-R'),
        disc_information=dict(disc_status=status, last_track_last_session=tracks),
        track_1=dict(blank=False, track_start=0, lra_valid=lra_valid, last_recorded=lra, nwa_valid=True, next_writable=lra + 1),
        capacity=dict(last_lba=last_lba)).items()}


def test_an_open_disc_that_holds_only_the_beginning_is_reported():
    disc = webui_catalog.disc_report(report())
    assert disc['closed'] is False and disc['recorded_sectors'] == 288
    assert disc['measurement_issue']['reason'] == 'short_recording'
    assert '288 sectors' in disc['measurement_issue']['message']


@pytest.mark.parametrize('kw', [
    dict(lra=2295103),              # a full disc left open
    dict(tracks=2),                 # only the first track was read
    dict(lra=0),                    # a drive that leaves the field at zero
    dict(lra_valid=False),          # length unknown
    dict(status='complete'),        # closed: judged by its readable length as before
])
def test_other_discs_are_left_alone(kw):
    assert 'measurement_issue' not in webui_catalog.disc_report(report(**kw))


def test_an_open_disc_without_a_recorded_end_is_not_judged():
    assert short_recording(dict(closed=False, blank=False, sectors=288)) is None


def test_calibrate_stops_before_timing(monkeypatch, tmp_path):
    parser = argparse.ArgumentParser(); calibrate.add_parser(parser.add_subparsers())
    args = parser.parse_args(['calibrate', '--drive', 'TEST', '--out', str(tmp_path)])
    disc = webui_catalog.disc_report(report())
    monkeypatch.setattr(calibrate.subprocess, 'run', lambda *a, **kw: SimpleNamespace(stdout=json.dumps(dict(disc=disc))))
    child = Mock(); monkeypatch.setattr(calibrate.subprocess, 'Popen', child)
    events = []; monkeypatch.setattr(calibrate.ui, 'event', lambda name, /, **kw: events.append(dict(kw, type=name)))
    with pytest.raises(SystemExit, match='288 sectors.*blank disc'):
        calibrate.run(args)
    child.assert_not_called()
    assert any(e['type'] == 'measurement_disc_rejected' and e['sectors'] == 288 for e in events)


def test_timing_alone_says_the_burn_stopped_in_both_languages():
    dev = Disc(closed=False, session_closed=False, written=100, reported=4096, track_reported=288)
    with pytest.raises(timing.NoReadableDisc) as stop:
        timing.TimingProbe(dev, log=lambda *a: None).setup()
    said = str(stop.value)
    assert 'LBA 287 is out of range' in said and 'first 288 sectors' in said and 'stopped partway' in said
    zh = i18n._zh(said)
    assert '只刻了开头 288 个扇区' in zh and '末尾扇区 287 读不到' in zh


def test_a_closed_disc_keeps_the_advice_to_read_it_again():
    dev = Disc(reported=5120, track_reported=5120)
    with pytest.raises(timing.NoReadableDisc) as stop:
        timing.TimingProbe(dev, log=lambda *a: None).setup()
    assert 'Re-read this same disc' in str(stop.value)
    assert i18n._zh(str(stop.value)).startswith('盘的长度对不上')
