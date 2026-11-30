"""Remaining burn time comes from the write rate after the first sector, not from the recorder's own figure."""
import pytest

from discprobe.burner import WriteEta


class Clock:
    def __init__(self):
        self.t = 0.

    def __call__(self):
        return self.t


def feed(points):
    clock = Clock()
    eta = WriteEta(clock)
    out = []
    for t, f in points:
        clock.t = t
        out.append(eta(f))
    return out


def test_setup_before_the_first_sector_does_not_count():
    # three minutes of power calibration and lead-in, then 1 % every 9 s (15 minutes for the disc)
    points = [(t, 0.) for t in range(0, 180, 10)] + [(180 + 9 * k, k / 100) for k in range(1, 30)]
    out = feed(points)
    assert all(x is None for x in out[:18])
    t, f = points[-1]
    assert out[-1] == pytest.approx(9 * (100 - 29), rel=1e-6)


def test_hidden_until_two_percent_and_twenty_seconds_are_written():
    fast = feed([(0, .001), (5, .03), (10, .06), (19, .1), (21, .11)])
    assert fast[:4] == [None] * 4 and fast[4] is not None
    slow = feed([(0, .001), (30, .01), (60, .02), (70, .022)])
    assert slow[:3] == [None] * 3 and slow[3] is not None


def test_follows_the_recent_rate_when_the_drive_speeds_up():
    # 1 % a minute for 17 minutes, then 1 % every 6 s: the last minute's rate, not the average since the start
    points = [(60 * k, k / 100) for k in range(1, 18)] + [(1020 + 6 * k, (17 + k) / 100) for k in range(1, 21)]
    out = feed(points)
    assert out[-1] == pytest.approx(6 * (100 - 37), rel=.02)


def test_closing_a_stall_and_the_end():
    out = feed([(0, .01), (30, .1), (60, .2), (130, .2), (140, .999), (150, 1.)])
    assert out[2] is not None
    assert out[3] is None                      # nothing written over the whole window
    assert out[4] is None                      # data written, the disc is being closed
    assert out[5] == 0.


def test_progress_that_goes_back_starts_again():
    out = feed([(0, .01), (30, .2), (40, .3), (50, .05), (55, .07)])
    assert out[2] is not None and out[3] is None and out[4] is None
