"""Reads the OS gives up on (no SCSI sense): logged with their LBA, and one at warm-up is skipped."""
import errno
import sys

import pytest

from discprobe import timing
from discprobe.sim import SimDrive

WIN = sys.platform == "win32"
SLOW = 1117 if WIN else errno.EIO               # the drive was still retrying when the OS gave up
GONE = 1167 if WIN else errno.ENODEV            # the drive went away


class FlakyDrive(SimDrive):
    """A simulated CD drive that cannot finish reads of some sectors in time."""

    def __init__(self, bad, code=SLOW, **kw):
        super().__init__(mode="clv", media="cd", jitter_us=2, outlier_rate=0, **kw)
        self.bad, self.code = set(bad), code

    def execute(self, cdb, data_len=0, direction=1, timeout_s=30):
        if cdb[0] == 0xA8 and int.from_bytes(cdb[2:6], "big") in self.bad and data_len:
            raise OSError(self.code, "READ(12): DeviceIoControl failed (limit 5s): I/O device error.")
        return super().execute(cdb, data_len, direction, timeout_s)


def probe(dev, logs=None):
    return timing.TimingProbe(dev, media="cd", speed_kbs=1411, reps=8, period_reads=40,
                              log=(logs.append if logs is not None else lambda *a: None))


def warm_lbas(dev):
    """The LBAs warm-up reads on this drive, from a run that goes through."""
    p = probe(SimDrive(mode="clv", media="cd", jitter_us=2, outlier_rate=0))
    p.setup()
    other = {e.lba for e in p.events if e.experiment != "warmup"}
    return [e.lba for e in p.events if e.experiment == "warmup"], other


def test_one_slow_warmup_sector_is_skipped_and_logged():
    lbas, other = warm_lbas(None)
    end = lbas[4]                                   # the read at the end of the recorded area
    assert end not in other
    logs = []
    p = probe(FlakyDrive({end}), logs)
    p.setup()
    failed = [e for e in p.events if e.status == -1]
    assert [(e.experiment, e.lba, e.sense) for e in failed] == [("warmup", end, f"host error {SLOW}")]
    assert p.summary["warmup_failed_lba"] == [end]
    assert any(f"LBA {end}" in line and "skipping" in line for line in logs)
    assert len([e for e in p.events if e.experiment == "warmup" and e.status == 0]) == 5


def test_three_failed_warmup_reads_stop_with_their_lbas():
    lbas, other = warm_lbas(None)
    bad = [lba for lba in lbas if lba not in other][:3]
    assert len(bad) == 3
    p = probe(FlakyDrive(set(bad)))
    with pytest.raises(timing.NoReadableDisc) as stop:
        p.setup()
    text = str(stop.value)
    assert "3 of 6 warm-up reads failed" in text and all(str(lba) in text for lba in bad)
    assert sorted(e.lba for e in p.events if e.status == -1) == sorted(bad)


def test_other_os_errors_still_stop_at_once_and_name_the_lba():
    lbas, other = warm_lbas(None)
    assert lbas[0] not in other
    p = probe(FlakyDrive({lbas[0]}, code=GONE))
    with pytest.raises(timing.HostReadError) as stop:
        p.setup()
    assert stop.value.lba == lbas[0] and f"warmup at LBA {lbas[0]}:" in str(stop.value)
    assert [e.lba for e in p.events if e.status == -1] == [lbas[0]]


def test_a_failed_read_after_warmup_is_logged_before_stopping():
    p = probe(FlakyDrive(set()))
    p.setup()
    target = p._align(0.5)
    p.dev.bad = {target}
    p._experiment = "phase"
    with pytest.raises(timing.HostReadError) as stop:
        p._read(target, label="target")
    assert f"phase at LBA {target}:" in str(stop.value)
    assert p.events[-1].lba == target and p.events[-1].status == -1


def test_whole_run_finishes_after_a_skipped_warmup_read():
    lbas, other = warm_lbas(None)
    summary = probe(FlakyDrive({lbas[4]})).run()
    assert summary["warmup_failed_lba"] == [lbas[4]]
    assert summary["period"]["rotation"]["mode"] == "CLV"


TIMEOUT = 121 if WIN else errno.ETIMEDOUT       # Windows: "the semaphore timeout period has expired"


class HardwareDrive(FlakyDrive):
    """Like a real drive, it has no diagnostic snapshot, so setup's metadata reads go through _cmd."""

    def __init__(self, end_code, **kw):
        super().__init__(set(), **kw)
        self.end_code, self.end_reads = end_code, []

    def __getattribute__(self, name):
        if name == "diagnostic_snapshot":
            raise AttributeError(name)
        return super().__getattribute__(name)

    def execute(self, cdb, data_len=0, direction=1, timeout_s=30):
        if cdb[0] == 0x28 and data_len:              # READ(10): only the capacity check's end read on a CD
            self.end_reads.append(int.from_bytes(cdb[2:6], "big"))
            raise OSError(self.end_code, "READ(10): DeviceIoControl failed (limit 5s): The semaphore timeout period has expired.")
        return super().execute(cdb, data_len, direction, timeout_s)


@pytest.fixture
def closed_disc(monkeypatch):
    """The simulator leaves DISC INFORMATION empty; a closed disc is what makes setup read its last sector."""
    from discprobe import recorded
    real = recorded.metadata

    def metadata(read, **kw):
        report = real(read, **kw)
        report["disc_information"] = dict(status=0, parsed={"disc_status": "complete"})
        return report
    monkeypatch.setattr(recorded, "metadata", metadata)


def test_a_timed_out_end_of_disc_read_at_setup_does_not_stop_the_run(closed_disc):
    logs = []
    p = probe(HardwareDrive(TIMEOUT), logs)
    p.setup()
    assert p.dev.end_reads == [p.last_lba]
    assert p.summary["capacity_end_read"]["lba"] == p.last_lba
    assert "semaphore" in p.summary["capacity_end_read"]["error"]
    assert any("end of the disc" in line and f"error {TIMEOUT}" in line for line in logs)
    assert p.summary["setup"]["last_lba"] == p.last_lba


def test_a_drive_gone_at_the_end_of_disc_read_still_stops(closed_disc):
    p = probe(HardwareDrive(GONE))
    with pytest.raises(timing.NoReadableDisc) as stop:
        p.setup()
    assert str(stop.value).startswith("setup: READ(10) failed")


def test_a_probe_failure_gives_its_advice_once():
    from discprobe.scsi import execute_probe

    class Dev:
        def execute(self, *a, **k):
            raise OSError(121, "READ(10): DeviceIoControl failed (limit 5s): Timeout. "
                               "Reload this same disc and retry; save diagnostics if it repeats.")
    with pytest.raises(TimeoutError) as stop:
        execute_probe(Dev(), bytes([0x28] + [0] * 9), 2048)
    text = str(stop.value)
    assert ".." not in text and text.count("Reload this same disc") == 1 and "Close other drive software" in text
