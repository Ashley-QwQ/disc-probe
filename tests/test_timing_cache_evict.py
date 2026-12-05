"""Simulator tests for the opt-in --cache-evict override.

The default probe must keep its existing cache decision and summary shape.
An explicit --cache-evict forces an existing per-read eviction strategy.
"""
from discprobe.sim import SimDrive
from discprobe import timing


def _cd_readahead_drive():
    # Read-ahead is present, but same-LBA plain/FUA reads are both media-speed
    # (the PLDS DU8AESH 6L6M pattern: read-ahead breaks geo, same-LBA test does not).
    return SimDrive(mode="cav", fua_honoured=False, flush_honoured=True, seed=1, media="cd",
                    read_ahead_sectors=24)


def test_cache_evict_flush_overrides_strategy_and_records_summary():
    dev = _cd_readahead_drive()
    probe = timing.TimingProbe(dev, media="cd", speed_kbs=1411, reps=8, period_reads=40,
                               log=lambda *a: None, cache_evict="flush")
    c = probe.run()["cache"]
    assert c["strategy"] == "flush"
    assert c["cache_evict"] == {"mode": "flush", "forced": True}
    assert c["plain_served_from_cache"] is False
    assert c["fua_reads_media"] is True
    assert c["read_ahead_sectors"] == 24


def test_cache_evict_default_leaves_strategy_and_summary_unchanged():
    dev = _cd_readahead_drive()
    probe = timing.TimingProbe(dev, media="cd", speed_kbs=1411, reps=8, period_reads=40,
                               log=lambda *a: None)
    c = probe.run()["cache"]
    assert c["strategy"] == "plain"
    assert "cache_evict" not in c
    assert c["plain_served_from_cache"] is False
    assert c["fua_reads_media"] is True
    assert c["read_ahead_sectors"] == 24
