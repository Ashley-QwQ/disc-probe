"""A drive that ends a burn with its tray out (growisofs ejects; a laptop drive cannot pull the tray back in).

The read-back waits for the disc instead of calling every spot unreadable (Mistyk, 2026-12-26: 96 of 96)."""
import json
from pathlib import Path
import threading
from unittest.mock import Mock

import pytest

from discprobe import burner, mmc, recorded
from discprobe.scsi import ScsiResult, Sense
from tests.iso_fixture import write_checked_iso

SECTORS = 32
OPEN, EMPTY, LOADING, CHANGED = Sense(2, 0x3A, 2), Sense(2, 0x3A, 1), Sense(2, 4, 1), Sense(6, 0x28, 0)


class Drive:
    """Answers TEST UNIT READY from a list (the last one stays) and reads zeros once it is ready."""
    def __init__(self, *answers, leaves_at=None):
        self.answers, self.reads, self.leaves_at = list(answers), 0, leaves_at

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, cdb, data_len=0, direction=None, timeout_s=None):
        if cdb[0] == 0x00:
            sense = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
            return ScsiResult(2 if sense else 0, b'', sense, 0, 1)
        assert cdb[0] == 0x28
        self.reads += 1
        if self.answers[0] or self.leaves_at is not None and self.reads > self.leaves_at:
            return ScsiResult(2, b'', OPEN, 0, 1)
        return ScsiResult(0, bytes(data_len), None, 0, 1)


class Clock:
    def __init__(self):
        self.now = 0.

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


@pytest.fixture
def events(monkeypatch):
    seen = []
    monkeypatch.setattr(burner.ui, 'event', lambda kind, **fields: seen.append((kind, fields)))
    return seen


def wait(drive, clock=None, cancel=None, **kw):
    clock = clock or Clock()
    return burner.wait_for_disc('FAKE', cancel or threading.Event(), device_factory=lambda _: drive,
                                clock=clock, sleep=clock.sleep, **kw)


def trays(events):
    return [fields['state'] for kind, fields in events if kind == 'tray']


def test_a_ready_disc_is_not_waited_for(events):
    clock = Clock()
    assert wait(Drive(None), clock) is None
    assert clock.now == 0 and trays(events) == []


def test_a_tray_the_drive_pulls_in_itself_asks_for_nothing(events):
    assert wait(Drive(OPEN, OPEN, OPEN, LOADING, LOADING, CHANGED, None)) is None
    assert trays(events) == []


def test_an_open_tray_asks_and_goes_on_once_the_disc_is_back(events, capsys):
    assert wait(Drive(*[OPEN] * 60, *[LOADING] * 10, None)) is None
    assert trays(events) == ['open', 'loading', 'ready']
    assert capsys.readouterr().out.count('Push the tray back in') == 1


def test_a_closed_drive_that_sees_no_disc_says_so(events):
    assert wait(Drive(*[OPEN] * 60, *[EMPTY] * 60, None)) is None
    assert trays(events) == ['open', 'empty', 'ready']


def test_a_tray_left_open_ends_the_wait(events):
    clock = Clock()
    assert wait(Drive(OPEN), clock) == 'open'
    assert clock.now == pytest.approx(burner.TRAY_WAIT_S, abs=2)


def test_stopping_ends_the_wait(events):
    cancel = threading.Event()
    clock = Clock()
    def sleep(seconds):
        clock.now += seconds
        if clock.now > 20:
            cancel.set()
    assert burner.wait_for_disc('FAKE', cancel, device_factory=lambda _: Drive(OPEN), clock=clock, sleep=sleep) == 'open'
    assert clock.now < 30


@pytest.mark.parametrize('drive', [Drive(Sense(3, 0x30, 0)), Mock(side_effect=OSError('access denied'))])
def test_anything_else_is_left_to_the_read_back(events, drive):
    factory = drive if isinstance(drive, Mock) else lambda _: drive
    assert burner.wait_for_disc('FAKE', threading.Event(), device_factory=factory) is None


def test_a_drive_that_never_finishes_loading_is_read_anyway(events):
    clock = Clock()
    assert wait(Drive(LOADING), clock) is None
    assert clock.now <= burner.LOADING_WAIT_S + 2


@pytest.fixture
def image(tmp_path):
    path = tmp_path / 'small.iso'
    write_checked_iso(path, bytes(SECTORS * 2048))
    return path


def test_a_disc_that_leaves_during_the_check_is_not_called_unreadable(image, events):
    got = burner.verify_image('FAKE', image, 'dvd', threading.Event(), device_factory=lambda _: Drive(None, leaves_at=1))
    assert (got['status'], got['ok'], got['unreadable'], got['untested']) == ('unavailable', 1, 0, 1)
    assert got['not_ready'] == 'open' and got['failures'] == [] and got['error'] == mmc.TRAY_OPEN


def burn(image, monkeypatch, drive, **kw):
    clock = Clock()
    monkeypatch.setattr('discprobe.device.Device', lambda _: drive)
    monkeypatch.setattr(burner, '_wait_clock', clock)
    monkeypatch.setattr(burner, '_wait_sleep', clock.sleep)
    rec = Mock()
    rec.inspect.return_value = dict(blank=True, media='dvd', free_sectors=4096, speeds_x=[8])
    rec.write.return_value = 8
    rec.burn_provenance.return_value = dict(burner='X:', path='growisofs', mode='DVD data')
    state = Mock(return_value=dict(status='completed'))
    monkeypatch.setattr(recorded, 'burn_state', state)
    try:
        return burner.burn('FAKE', image, yes_write=True, recorder=rec, **kw), state
    except burner.BurnError as exc:
        return exc, state


def rows(image):
    return [json.loads(line) for line in Path(str(image) + '.burn.jsonl').read_text(encoding='utf-8').splitlines()]


def test_a_burn_waits_for_the_tray_and_then_checks_out(image, monkeypatch, events):
    result, _ = burn(image, monkeypatch, Drive(*[OPEN] * 60, *[LOADING] * 4, None))
    assert result['verified'] is True and result['verification']['ok'] == 2
    waited = next(row for row in rows(image) if row['type'] == 'tray_wait')
    assert waited['ended'] == 'ready' and waited['waited_s'] >= 30


def test_a_tray_left_open_after_a_burn_can_be_read_later(image, monkeypatch, events):
    error, state = burn(image, monkeypatch, Drive(OPEN))
    assert isinstance(error, burner.BurnError)
    state.assert_not_called()                      # nothing in the drive to ask
    last = rows(image)[-1]
    assert last['result'] == 'failed' and last['rereadable'] is True
    assert last['verification']['status'] == 'unavailable' and last['verification']['not_ready'] == 'open'
    assert last['verification']['unreadable'] == 0 and last['verification']['untested'] == 2
    monkeypatch.setattr('discprobe.device.Device', lambda _: Drive(None))
    assert burner.reread('FAKE', image)['ok'] == 2
    assert rows(image)[-1]['result'] == 'completed'


def test_reading_again_waits_for_the_tray_too(image, monkeypatch, events):
    burn(image, monkeypatch, Drive(OPEN))
    drive = Drive(*[OPEN] * 60, None)
    monkeypatch.setattr('discprobe.device.Device', lambda _: drive)
    assert burner.reread('FAKE', image)['ok'] == 2


def test_no_verify_does_not_wait(image, monkeypatch, events):
    result, state = burn(image, monkeypatch, Drive(OPEN), no_verify=True)
    assert result['result'] == 'completed' and trays(events) == []
    state.assert_called_once()
