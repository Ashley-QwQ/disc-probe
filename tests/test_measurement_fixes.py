"""Regression tests for measurement and geometry bug fixes (Branch 4)."""

from __future__ import annotations

import csv
import io
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from discprobe import analysis, capacity, clv, geo, mmc, randomlabel, read_completion as rc, timing, varpitch
from discprobe.calib import SECTOR_BITS, theta
from discprobe.scsi import ScsiResult, Sense
from discprobe.sim import SimDrive


def test_circular_stats_no_math_domain_error_on_identical_angles():
    for angle in (0.0, 0.036, 1.234567, 5.999999):
        mean, r, std = analysis.circular_stats([angle] * 24)
        assert math.isfinite(mean)
        assert r <= 1.0
        assert std < 1e-6


def test_estimate_period_handles_half_turn_outlier_at_first_sample():
    period_s = 0.015
    base_ns = 10**12
    # Normal reads at integer turns k with unit GCD, EXCEPT the very first sample is delayed by ~0.5 turns.
    turns = [0.51] + [float(i * 2 + (i // 3)) for i in range(1, 25)]
    times_ns = [base_ns + round(k * period_s * 1e9) for k in turns]
    fit = analysis.estimate_period(times_ns)
    assert abs(fit.period_s - period_s) < 1e-6
    assert fit.residual_std_s < 1e-5
    assert fit.used == 24


def test_event_phases_prefers_phase_distance_and_breaks_ties_by_saved_count(monkeypatch):
    rows = [dict(lba=100, period_ms=16.75, phase_deg=90.000, unwrapped_deg=450.0, used=20)]
    header = "label,lba,t_end_ns,status,duration_us\n"
    lines = []
    for i in range(8):
        lines.append(f"ref,0,{1000 + i * 10},0,40000")
        lines.append(f"target,100,{2000 + i * 10},0,40000")
    data = header + "\n".join(lines) + "\n"

    def phase(mean, used):
        return dict(mean_deg=mean, std_deg=0.1, sem_deg=0.01, used=used, total=24)

    monkeypatch.setattr(analysis, "estimate_period", lambda *a, **k: SimpleNamespace(coherence=1.0))
    monkeypatch.setattr(analysis, "phase_offsets", lambda fit, xt: [0.0] * len(xt))
    monkeypatch.setattr(analysis, "robust_median_mean", lambda offsets: phase(90.002, 24))
    monkeypatch.setattr(analysis, "robust_circular_mean", lambda offsets: phase(90.000, 20))

    # The 90.002 degree median is within tolerance but farther from the saved 90.000.
    summary = {"fit": {"reference_lba": 0}, "cache": {}}
    out = rc._event_phases(io.StringIO(data), rows, summary)
    assert out[0]["phase_deg"] == 90.000
    assert out[0]["used"] == 20

    # Equal phase error: the saved read count picks the 20-read candidate.
    monkeypatch.setattr(analysis, "robust_median_mean", lambda offsets: phase(90.000, 24))
    out = rc._event_phases(io.StringIO(data), rows, summary)
    assert out[0]["used"] == 20


def test_timing_layout_retry_after_inconclusive_read10_setup():
    marker = randomlabel.marker(randomlabel.Label("LAYOUT-RETRY", 2295104).spec)

    class _Read12OnlyMarker(SimDrive):
        def __init__(self):
            super().__init__(mode="cav", media="dvd", seed=3, jitter_us=0, outlier_rate=0,
                             layout_sectors={randomlabel.START: marker})

        def execute(self, cdb, data_len=0, direction=0, timeout_s=10):
            if cdb[0] == 0x28:
                lba = int.from_bytes(cdb[2:6], "big")
                if lba in (randomlabel.PENDING_LBA, randomlabel.MARKER_LBA, randomlabel.START):
                    return ScsiResult(2, b"", Sense(5, 0x20, 0), 0, 100)
            return super().execute(cdb, data_len, direction, timeout_s)

    class _Probe(timing.TimingProbe):
        def cache_test(self):
            pass

        def settle_spindle(self):
            pass

        def period_test(self):
            self.summary["period"] = {"rotation": {"mode": "CAV"}}

        def phase_test(self):
            pass

    probe = _Probe(_Read12OnlyMarker(), log=lambda *_: None, reps=4, period_reads=20)
    probe.run()
    layout = [e for e in probe.events if e.label == "layout"]
    assert [e.command for e in layout] == ["read10"] * 3 + ["read12"] * 3
    assert probe.summary["random_label"]["text"] == "LAYOUT-RETRY"
    assert probe._layout_loaded is True


def test_timing_layout_success_scans_once():
    marker = randomlabel.marker(randomlabel.Label("LAYOUT-ONCE", 2295104).spec)
    dev = SimDrive(mode="cav", media="dvd", seed=3, jitter_us=0, outlier_rate=0,
                   layout_sectors={randomlabel.START: marker})

    class _Probe(timing.TimingProbe):
        def cache_test(self):
            pass

        def settle_spindle(self):
            pass

        def period_test(self):
            self.summary["period"] = {"rotation": {"mode": "CAV"}}

        def phase_test(self):
            pass

    probe = _Probe(dev, log=lambda *_: None, reps=4, period_reads=20)
    probe.run()
    layout = [e for e in probe.events if e.label == "layout"]
    assert [e.command for e in layout] == ["read10"] * 3
    assert probe.summary["random_label"]["text"] == "LAYOUT-ONCE"
    assert probe._layout_loaded is True


def test_timing_layout_retry_replaces_provisional_fallback_range():
    label = randomlabel.Label("LAYOUT-RANGE", 2295104).spec
    first_session = 1630976
    spec = dict(label, version=2, state="written", marker_lba=randomlabel.MARKER_LBA,
                first_lba=first_session,
                avoid_lba=[[randomlabel.STOP_SECTORS, first_session],
                           [randomlabel.PENDING_LBA, randomlabel.PENDING_LBA + 1]])
    marker = randomlabel.marker(spec)

    class _Read12OnlyMarker(SimDrive):
        def __init__(self):
            super().__init__(mode="cav", media="dvd", seed=3, jitter_us=0, outlier_rate=0,
                             layout_sectors={randomlabel.MARKER_LBA: marker})

        def execute(self, cdb, data_len=0, direction=0, timeout_s=10):
            if cdb[0] == 0x28:
                lba = int.from_bytes(cdb[2:6], "big")
                if lba in (randomlabel.PENDING_LBA, randomlabel.MARKER_LBA, randomlabel.START):
                    return ScsiResult(2, b"", Sense(5, 0x20, 0), 0, 100)
            return super().execute(cdb, data_len, direction, timeout_s)

    class _Probe(timing.TimingProbe):
        def cache_test(self):
            pass

        def settle_spindle(self):
            pass

        def period_test(self):
            self.summary["period"] = {"rotation": {"mode": "CAV"}}

        def phase_test(self):
            pass

    probe = _Probe(_Read12OnlyMarker(), log=lambda *_: None, reps=4, period_reads=20)
    probe.run()
    assert probe.summary["random_label"]["state"] == "written"
    # The provisional outer-band guard from the inconclusive READ(10) setup scan is gone.
    provisional = [min(randomlabel.STOP_SECTORS, randomlabel.START), probe.last_lba + 1]
    assert provisional not in probe.reserved_lba
    # The recovered marker's own bands are what timed targets see.
    assert probe.reserved_lba == [*spec["avoid_lba"], spec["exclude_lba"]]
    safe = probe.safe_ranges([(0, probe.last_lba + 1)])
    outer = randomlabel.END + 4000
    assert any(a <= outer < b for a, b in safe), safe


def test_geo_layout_retry_uses_recovered_reservation():
    label = randomlabel.Label("GEO-RANGE", 2295104).spec
    first_session = 1630976
    spec = dict(label, version=2, state="written", marker_lba=randomlabel.MARKER_LBA,
                first_lba=first_session,
                avoid_lba=[[randomlabel.STOP_SECTORS, first_session],
                           [randomlabel.PENDING_LBA, randomlabel.PENDING_LBA + 1]])
    marker = randomlabel.marker(spec)

    class _Read12OnlyMarker(SimDrive):
        def __init__(self):
            super().__init__(mode="cav", media="dvd", seed=3, jitter_us=0, outlier_rate=0,
                             layout_sectors={randomlabel.MARKER_LBA: marker})

        def execute(self, cdb, data_len=0, direction=0, timeout_s=10):
            if cdb[0] == 0x28:
                lba = int.from_bytes(cdb[2:6], "big")
                if lba in (randomlabel.PENDING_LBA, randomlabel.MARKER_LBA, randomlabel.START):
                    return ScsiResult(2, b"", Sense(5, 0x20, 0), 0, 100)
            return super().execute(cdb, data_len, direction, timeout_s)

    ladder = geo.Ladder(_Read12OnlyMarker(), ranges=[(20000, 2294000)], max_targets=8,
                        state_check=False, log=lambda *_: None)
    ladder.run()
    tp = ladder.tp
    assert tp.summary["random_label"]["state"] == "written"
    provisional = [min(randomlabel.STOP_SECTORS, randomlabel.START), tp.last_lba + 1]
    assert provisional not in tp.reserved_lba
    assert tp.reserved_lba == [*spec["avoid_lba"], spec["exclude_lba"]]
    safe = tp.safe_ranges([(0, tp.last_lba + 1)], ladder.completion_sectors)
    outer = randomlabel.END + 3000 + 16
    assert any(a <= outer < b for a, b in safe), safe
    assert all(not (spec["exclude_lba"][0] <= p["lba"] < spec["exclude_lba"][1]) for p in ladder.probes)


def test_read_completion_replays_median_mean_and_writes_integer_used(tmp_path):
    run = tmp_path / "geo-skew"
    run.mkdir()
    lad = geo.Ladder(None)
    lad.u, lad.v, lad.c = 179983.3, 5.53741687, math.radians(0.23)
    lad.ref = 1000000
    lad.n_ref = lad._n_end(lad.ref)
    lad.T = 0.01675
    lad.tp.last_lba = 2295103
    lad.tp.summary = dict(setup=dict(last_lba=2295103), cache=dict(strategy="fua"))

    rungs = [70000, 900000, 1000096, 1200000, 1600000, 1900000]
    raw = []
    # Inject a strongly one-sided late-read tail (+4 deg..+14 deg on 6/24 samples) so
    # robust_circular_mean shifts past 0.02 deg from robust_median_mean.
    tail_offsets_deg = [0.0] * 18 + [4.0, 6.0, 8.0, 10.0, 12.0, 14.0]
    for k, lba in enumerate(rungs):
        n = lad._n_end(lba)
        unwrapped = math.degrees(theta(n, lad.u, lad.v) - theta(lad.n_ref, lad.u, lad.v) + lad.c)
        lad.targets.append(dict(
            lba=lba, n=n, phase_deg=round(unwrapped % 360, 3),
            unwrapped_deg=unwrapped, sigma_deg=0.2, std_deg=0.2, used=18,
            period_ms=16.75, predicted_deg=unwrapped,
        ))
        for i in range(24):
            end = 10**12 + (k * 200 + i * 5) * 16750000
            raw.append(dict(experiment="phase", label="ref", lba=lad.ref, command="read12", fua=True,
                            t_start_ns=end - 40000000, t_end_ns=end, duration_us=40000, status=0, sense=""))
            off_deg = (unwrapped % 360) + tail_offsets_deg[i]
            t_targ = end + 2 * 16750000 + round(off_deg / 360 * 16750000)
            raw.append(dict(experiment="phase", label="target", lba=lba, command="read12", fua=True,
                            t_start_ns=t_targ - 40000000, t_end_ns=t_targ, duration_us=40000, status=0, sense=""))
    lad.fit()
    geo.write_outputs(lad, str(run))
    with (run / "events.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(raw[0]))
        writer.writeheader()
        writer.writerows(raw)

    doc, rows, method = rc.reapply(run, 16)
    assert method == "events_refit"
    assert len(rows) == len(rungs)

    # Without events.csv, save_reapplied must keep 'used' an integer string for geo --resume.
    (run / "events.csv").unlink()
    out_dir = tmp_path / "reapplied"
    rc.save_reapplied(run, 16, out_dir)
    with (out_dir / "targets.csv").open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            assert "." not in row["used"]
            assert int(row["used"]) == 18


def test_registry_paths_include_packaged_presets_and_catalogue_fallback(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    paths = rc.drive_registry_paths()
    assert any(p.parts[-2:] == ("_presets", "drives.json") for p in paths)
    # Also verify catalogue_capacity falls back cleanly when cwd is an empty temp dir.
    res = capacity.catalogue_capacity("NONEXISTENT_MID", "dvd")
    assert res is None or isinstance(res, tuple)


def test_capacity_words_handles_none_last_lba():
    out = capacity.capacity_words({"capacity": {"status": 0, "parsed": {"last_lba": None, "block_length": None}}})
    assert out["readable_sectors"] is None


def test_varpitch_bend_greedy_thinning_and_repeated_spline_nan_guard(monkeypatch):
    # 100 rungs spaced by 0.015 mm previously collapsed to 1 point -> ValueError: k should be 1 <= k <= 5.
    r = np.arange(100) * 0.015 + 25.0
    y = np.sin(r)
    s = np.full_like(r, 0.2)
    b = varpitch.Bend(r, y, s)
    assert len(b.x) >= 2
    assert np.all(np.isfinite(b(r)))

    # Inject a NaN return from UnivariateSpline at s=0 only; repeated_spline must ignore it.
    real_spline = varpitch.UnivariateSpline

    class _NaNZeroSpline:
        def __init__(self, x, y, w=None, k=3, s=None):
            self._s = s
            self._inner = None if s == 0.0 else real_spline(x, y, w=w, k=k, s=s)
            self._eval_args = (None if s == 0.0 else self._inner._eval_args)

        def __call__(self, x):
            if self._inner is None:
                return np.full_like(np.asarray(x, dtype=float), np.nan)
            return self._inner(x)

    monkeypatch.setattr(varpitch, "UnivariateSpline", _NaNZeroSpline)
    x = np.linspace(25.0, 55.0, 12)
    tck, info = varpitch.repeated_spline(x, 0.2 * np.sin(x), 0.2 * np.sin(x) + 0.01, np.full_like(x, 0.1))
    assert info["smoothing_factor"] > 0.0
    assert math.isfinite(info["repeat_cv_rms_deg"])


def test_geo_check_rotation_alias_is_unknown_and_repair_ranges_persists_base():
    lad = geo.Ladder(None)
    lad.ranges = [(0, 1600)]
    lad.base_range = (0, 1600)
    lad._radius = lambda lba: 26 if lba == 0 else 56
    lad.tp._measure = lambda *_: SimpleNamespace(t_end_ns=1)
    lad.tp._usable = lambda _: True
    fits = iter([SimpleNamespace(period_s=0.06350, coherence=1.0),
                 SimpleNamespace(period_s=0.02118, coherence=1.0)])
    old_est = geo.analysis.estimate_period
    geo.analysis.estimate_period = lambda _: next(fits)
    try:
        lad.check_rotation()
    finally:
        geo.analysis.estimate_period = old_est
    assert lad.tp.summary["rotation_check"]["alias_turns"] == 3
    assert lad.tp.summary["rotation_check"]["mode"] == "unknown"

    lad2 = geo.Ladder(None)
    lad2.u, lad2.v = lad2.u0, lad2.v0
    lad2.ref = 1000000
    lad2.n_ref = lad2._n_end(lad2.ref)
    lad2.tp.last_lba = 2295103
    lad2.tp.block = 16
    lad2.base_range = (100000, 1800000)
    lad2.ranges = [lad2.base_range]
    lad2._repair_ranges([(24.6, 25.0)])
    expanded_lo = lad2.ranges[0][0]
    assert expanded_lo < 100000
    assert lad2.base_range == (100000, 1800000)
    # Subsequent outer gap repair must keep the already-expanded inner range intact.
    lad2._repair_ranges([(52.0, 52.5)])
    assert lad2.ranges[0][0] <= expanded_lo


def test_geo_bend_guard_on_single_or_flat_radii(monkeypatch):
    lad = geo.Ladder(None, reps=4, max_targets=12)
    lad.u, lad.v, lad.c = lad.u0, lad.v0, 0.0
    lad.ref = 1000000
    lad.n_ref = lad._n_end(lad.ref)
    lad.ranges = [(200000, 1800000)]
    lad.ranges_arg = [(200000, 1800000)]
    lad.sentinels = []
    lad.T = 0.010
    lad.tp.last_lba = 2295103
    monkeypatch.setattr(lad, "check_state", lambda **kw: None)
    # Only one accepted rung before a bend-triggering second rung -> len(targets) < 2 after pop().
    n0 = lad._n_end(1004992)
    ph0 = math.degrees(theta(n0, lad.u, lad.v) - theta(lad.n_ref, lad.u, lad.v)) % 360
    lad.targets = [dict(lba=1004992, n=n0, phase_deg=ph0, unwrapped_deg=ph0,
                        sigma_deg=0.2, std_deg=0.2, used=8, period_ms=10.0, predicted_deg=ph0, residual_deg=0.0)]
    lad.cov = np.eye(3)
    lad.first_turns = lad.first_turns[:1]
    lad.chi2_abort = 0.0
    fit_calls = [0]

    def fake_fit():
        fit_calls[0] += 1
        for t in lad.targets:
            t.setdefault("residual_deg", 0.0)
        lad.chi2_dof = 50.0
        # On the first fit (2 targets), simulate Bend detection; after pop() (1 target), stay flat.
        lad.bend = object() if fit_calls[0] == 1 else None

    lad.fit = fake_fit
    monkeypatch.setattr(lad, "_sigma_pred_deg", lambda *_: 1.0)
    monkeypatch.setattr(lad, "_candidates", lambda: [1040000])

    calls = [0]

    def fake_measure(lba):
        calls[0] += 1
        n = lad._n_end(lba)
        if calls[0] == 1:
            ph = (math.degrees(lad._predict(n)) + 5.0) % 360
            return dict(lba=lba, n=n, phase_deg=ph, sigma_deg=0.2, std_deg=0.2, used=8, period_ms=10.0)
        return None

    monkeypatch.setattr(lad, "_measure_retry", fake_measure)
    # After popping to 1 target and setting bend=None, the bridge candidate returns None, then
    # upstream's bridge-collision check raises unwrap_ambiguous (not ValueError from Bend).
    with pytest.raises(RuntimeError, match="no closer bridge"):
        lad._measure_ladder()
    assert lad.bend is None


def test_clv_sigma_r0_velocity_anchor_and_relock_order(monkeypatch):
    pts = [
        clv.Sample(lba=100_000 * i, period_ms=math.sqrt(18.0 + 1.2e-4 * (100_000 * i)) * (1 + (i % 2 - 0.5) * 1e-4))
        for i in range(1, 10)
    ]
    fit = clv.fit_t2(pts, sector_mm=clv.NOMINAL["bd"].sector_mm, v_m_s=10.0)
    a, b = fit.slope_ms2_per_lba, fit.intercept_ms2
    cov = clv._period_fit(np.array([p.lba for p in pts], float),
                          np.array([p.period_ms for p in pts], float), a, b)[2]
    want = fit.r0_mm * math.sqrt(cov[1, 1] / (4 * b * b))
    assert abs(fit.sigma_r0_mm - want) < 1e-12

    order = []
    lad = clv.ClvLadder(SimDrive(mode="clv", media="bd"), media="bd", pitch_um=0.32, log=lambda *_: None)
    monkeypatch.setattr(lad, "precheck_by_measuring", lambda: (order.append("precheck"), {"mode": "CLV"})[1])
    orig_pt = lad.tp.period_test

    def spy_pt(*, zones=None, **kw):
        order.append(("zones", tuple(zones) if zones else None))
        return orig_pt(zones=zones, **kw)

    monkeypatch.setattr(lad.tp, "period_test", spy_pt)
    lad.run()
    assert order[0] == "precheck"
    assert order[1] == ("zones", (lad.zones[0],))
    assert order[2] == ("zones", tuple(lad.zones))


def test_timing_short_disc_bounds_read10_identity_and_layout_restore():
    class _Read12RefusedDisc(SimDrive):
        def __init__(self):
            super().__init__(mode="cav", media="dvd", seed=3)
            self.last_lba_override = 20000

        def execute(self, cdb, data_len=0, direction=0, timeout_s=10):
            op = cdb[0]
            if op == 0x25:
                d = (20000).to_bytes(4, "big") + (2048).to_bytes(4, "big")
                from discprobe.scsi import ScsiResult
                return ScsiResult(0, d[:data_len], None, 0, 100)
            if op == 0x43:
                from discprobe.scsi import ScsiResult
                # TOC header (len=18, first=1, last=1) + Track 1 (LBA 0) + Lead-out 0xAA (LBA 20001)
                hdr = bytes([0, 18, 1, 1])
                t1 = bytes([0, 0x14, 1, 0]) + (0).to_bytes(4, "big")
                aa = bytes([0, 0x14, 0xAA, 0]) + (20001).to_bytes(4, "big")
                return ScsiResult(0, (hdr + t1 + aa)[:data_len], None, 0, 100)
            if op == 0xAD and cdb[7] == 0x0E:
                from discprobe.scsi import ScsiResult
                return ScsiResult(2, b"", Sense(5, 0x24, 0), 0, 100)
            if op == 0x51:
                from discprobe.scsi import ScsiResult
                d = bytearray(34)
                d[2] = 2 | (3 << 2)
                return ScsiResult(0, bytes(d)[:data_len], None, 0, 100)
            if op == 0x52:
                from discprobe.scsi import ScsiResult
                d = bytearray(36)
                d[24:28] = (20001).to_bytes(4, "big")
                d[28:32] = (20000).to_bytes(4, "big")
                return ScsiResult(0, bytes(d)[:data_len], None, 0, 100)
            if op == 0xA8:
                from discprobe.scsi import ScsiResult
                return ScsiResult(2, b"", Sense(5, 0x20, 0), 0, 100)
            return super().execute(cdb, data_len, direction, timeout_s)

    probe = timing.TimingProbe(_Read12RefusedDisc(), log=lambda *_: None, reps=4, period_reads=20, evict_sectors=128)
    probe.setup()
    assert probe.method == "read10"
    assert probe._experiment == "warmup"
    # identity reads should have occurred after switching to read10
    id_events = [e for e in probe.events if e.label == "disc-identity"]
    assert all(e.command == "read10" for e in id_events)
    for i in range(10):
        far = probe._far_lba(2000, i)
        assert 0 <= far <= probe.last_lba
    assert probe.safe_lba(-10) == 0
    assert probe.safe_lba(probe.last_lba + 500) <= probe.last_lba
    probe._evict()
    assert all(0 <= e.lba <= probe.last_lba for e in probe.events if e.label == "evict")

    # Reject definite family mismatch in Ladder & ClvLadder
    cd_lad = geo.Ladder(SimDrive(mode="cav", media="cd"), media="dvd", log=lambda *_: None)
    with pytest.raises(timing.NoReadableDisc, match="--media dvd"):
        cd_lad.run()
    cd_clv = clv.ClvLadder(SimDrive(mode="clv", media="cd"), media="bd", pitch_um=0.32, log=lambda *_: None)
    with pytest.raises(timing.NoReadableDisc, match="--media bd"):
        cd_clv.run()
