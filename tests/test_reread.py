"""Reading a burned disc again when its read-back did not check out (burner.reread, incription 2026-11-28)."""
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from discprobe import burner, photo_burns, webui
from tests.iso_fixture import write_checked_iso

CLEAN = dict(status='completed', sampled_blocks=2, ok=2, differing=0, unreadable=0, untested=0, failures=[])
UNREADABLE = dict(status='completed', sampled_blocks=2, ok=1, differing=0, unreadable=1, untested=0,
                  failures=[dict(lba=16, radius_mm=50.34, kind='unreadable', error='3/11/00')])


@pytest.fixture
def check(tmp_path):
    run = tmp_path / 'results' / 'geo-X-20261128-130000'
    run.mkdir(parents=True)
    (run / 'summary.json').write_text(json.dumps(dict(fit=dict(media='dvd'))), encoding='utf-8')
    image = tmp_path / 'iso' / 'check.iso'
    image.parent.mkdir()
    write_checked_iso(image, bytes(32 * 2048))
    image.with_suffix('.image.json').write_text(json.dumps(dict(check_disc=True,
        geometry_from=str(run / 'summary.json'))), encoding='utf-8')
    return tmp_path, run, image


def burn_with(image, verify, state=None):
    rec = Mock()
    rec.inspect.return_value = dict(blank=True, media='dvd', free_sectors=4096, speeds_x=[8])
    rec.write.return_value = 8
    rec.burn_provenance.return_value = dict(burner='X:', path='Disc Lab', mode='DVD data')
    return burner.burn('FAKE', image, yes_write=True, recorder=rec, verifier=lambda *a, **k: verify,
                       state_checker=lambda *a, **k: state or dict(status='completed'), disc_number='T7')


def rows(image):
    return [json.loads(line) for line in Path(str(image) + '.burn.jsonl').read_text(encoding='utf-8').splitlines()]


def test_a_read_back_failure_keeps_what_a_later_read_needs(check):
    _, _, image = check
    with pytest.raises(burner.BurnError):
        burn_with(image, UNREADABLE)
    last = rows(image)[-1]
    assert last['result'] == 'failed' and last['rereadable'] is True
    assert last['pending_provenance'] == dict(burner='X:', path='Disc Lab', mode='DVD data', disc_id='T7')
    # nothing in the failed row reads as a usable burn
    assert 'burner' not in last and 'disc_id' not in last


def test_a_clean_second_read_makes_the_burn_count(check):
    root, run, image = check
    with pytest.raises(burner.BurnError):
        burn_with(image, UNREADABLE)
    assert photo_burns.listing(root, run)['burns'] == []
    assert burner.reread('FAKE', image, verifier=lambda *a, **k: CLEAN) == CLEAN
    last = rows(image)[-1]
    first_failed = rows(image)[-2]
    assert last['result'] == 'completed' and last['verified'] is True and last['reread_of'] == first_failed['time']
    assert last['selected_speed_x'] == first_failed['selected_speed_x']
    [listed] = photo_burns.listing(root, run)['burns']
    assert (listed['disc_id'], listed['burner'], listed['path']) == ('T7', 'X:', 'Disc Lab')
    # once it counts, there is nothing left to read again
    with pytest.raises(burner.BurnError, match='Nothing to read again'):
        burner.reread('FAKE', image, verifier=lambda *a, **k: CLEAN)


def test_a_second_failure_stays_failed_and_can_be_read_again(check):
    root, run, image = check
    with pytest.raises(burner.BurnError):
        burn_with(image, UNREADABLE)
    with pytest.raises(burner.BurnError, match='Read-back failed again') as error:
        burner.reread('FAKE', image, verifier=lambda *a, **k: UNREADABLE)
    assert error.value.gate['code'] == 'read_back_failed'
    last = rows(image)[-1]
    assert last['result'] == 'failed' and last['rereadable'] is True and 'burner' not in last
    assert photo_burns.listing(root, run)['burns'] == []
    burner.reread('FAKE', image, verifier=lambda *a, **k: CLEAN)
    assert len(photo_burns.listing(root, run)['burns']) == 1


def test_a_write_that_did_not_go_through_is_never_read_again(check):
    _, _, image = check
    with pytest.raises(burner.BurnError):
        burn_with(image, UNREADABLE, state=dict(status='failed', reason='not closed'))
    assert 'rereadable' not in rows(image)[-1]
    with pytest.raises(burner.BurnError, match='Nothing to read again'):
        burner.reread('FAKE', image, verifier=lambda *a, **k: CLEAN)


def test_the_page_may_run_it_on_a_drive(tmp_path):
    drives = [dict(id='X:')]
    (tmp_path / 'iso').mkdir()
    argv, _ = webui.command(dict(action='reread', drive='X:', media='dvd', args=dict(iso='iso/check.iso')), tmp_path, drives)
    assert argv[-7:] == ['reread', '--drive', 'X:', '--media', 'dvd', '--iso', str(tmp_path / 'iso' / 'check.iso')]
    with pytest.raises(webui.APIError, match='drive is required'):
        webui.command(dict(action='reread', media='dvd', args=dict(iso='iso/check.iso')), tmp_path, drives)
