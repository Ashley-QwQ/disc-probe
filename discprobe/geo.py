"""`geo`: measure the spiral geometry of a burned DVD from read timing ("ladder").

Under constant rotation, the spindle phase of a target read's completion relative to
a reference read's is the track angle between the ends of the two ECC blocks, plus a
constant c (decode latency difference, ideally ~0):

    phi(X) = Theta(n_X) - Theta(n_R) + c  (mod 360),   Theta(n) = 2n / (S + u),  S = sqrt(u^2 + v n / pi)

with n the channel bit at the end of the block and u = r0/b, v = p/b as in calib.py.
Only the phase modulo 360 is measured, and the nominal geometry mispredicts the angle
between distant sectors by thousands of turns, so targets are taken as a ladder:

  1. Settle the spindle (repeat the reference until its period stops changing).
  2. Measure a target one or two turns from the reference: the nominal model predicts
     it to within a few degrees, which fixes c.
  3. Fit u, v, c (with loose priors on u and v) and take as the next target the
     farthest candidate whose predicted phase is uncertain by less than SAFE_DEG; its
     whole-turn count follows from the prediction. Refit and repeat.

Each new rung shrinks the rate uncertainty, so the reach grows geometrically and some
twenty targets span the readable radius. Every target block re-measures the reference
period; a block taken while the spindle speed changed is retried after settling.

CD audio (a DiscImageStudio picture burn, one CD-DA track): reads use READ CD, each after
one far read that moves the head and the read-ahead away (READ CD has no FUA). The origin
is DiscImageStudio's own: sector k ends at byte 2352 (k + 1) of the burned audio stream,
24.5 channel bits per byte, so u and v are directly the ri and pitch DiscImageStudio uses.
Where a drive's READ CD completes relative to that end is a property of the reading drive,
given as read_offset_bytes x (completion at byte 2352 (k + 1) - x): 0 on an HP BU20N,
-603 on a PLDS DU-8A5LH. Timing cannot see it; check it once per drive with a burned
straight line. None of the Mode 2 data path's 108 + 206 frames apply here.
"""

from __future__ import annotations

import csv
from bisect import bisect_left, bisect_right
import json
import math
import os
from pathlib import Path
import time

import numpy as np

from . import analysis, geo_checkpoint, geo_speed, ui
from .calib import SECTOR_BITS, CalLayout, theta
from .coverage import RADIUS_TOL_MM, assess_range, default_range, uncovered_gaps, wanted_range

BD_SECTOR_PER_UNIT = 32           # a Blu-ray recording unit is 32 sectors, the way a DVD block is 16
BD_SECTOR_BITS = 962136 / 32.0    # channel bits per Blu-ray sector
from .calscan import _dtheta, _report
from .timing import READ_AHEAD_OFFSETS, READ_AHEAD_STOP, TimingProbe, read_ahead_hits

SAFE_DEG = 25.0
TURN_ABORT_DEG = 90.0       # any rung this far from the refit means a likely whole-turn error
CHI2_ABORT = 25.0           # healthy runs: 0.3-2 simulated, 0.27-0.64 on real discs
CHI2_BEND_MAX_DEG = 20.0    # leave a wide margin before the whole-turn limit
# Where to put the reference point when a whole-turn count went wrong from the default one, as fractions of
# the readable span. On MyMedia DVD-R the default stopped at the third rung twice; ~0.435 of the disc
# measured normally (Disc Studio, TS-L633B, 2026-11-28).
TURN_RETRY_FRACTIONS = (0.435, 0.30, 0.60)
MIN_SIGMA_DEG = 0.2         # floor on a target's phase uncertainty (systematics)
# Reference period must match the settled one this closely. Each block's phases use
# that block's own period fit, so this only rejects blocks where the speed jumped. The
# GH70N spins 0.03-0.07 % slower while seeking back and forth than while settling.
PERIOD_TOL = 2e-3
FIRST_TURNS = (1.5, 4.0)    # first rungs, in turns from the reference
SETTLE_READS = 16
# Period-fit coherence is about exp(-sigma^2 / 2) for a phase scatter sigma, so these allow about
# 18 and 22 deg per read. A BW-16D1H-U (12-14 deg, coherence 0.97) never passed 0.99.
SETTLE_COHERENCE = 0.95
MEASURE_COHERENCE = 0.93
MAX_PHASE_STD_DEG = 30.0
MIN_SPACING_SECTORS = 4000  # about a third of a millimetre of radius
SENTINEL_REPS = 3            # check points take this many times the usual reads: two readings are compared
STATE_TOL_DEG = 0.25        # a rung measured again may move this much before the run counts as changed
STATE_SIGMAS = 3.5          # ... and by more than this many standard errors of the difference (3 points at 3 sigma
                            # would call about 1 % of steady runs changed; at 3.5 about 0.14 %)
# Default readable range of a CD-DA picture burn, as fractions of the recorded area: about
# 25.6-57.7 mm on an 80-minute disc. A picture fills the whole disc, so the ladder can reach
# the outer edge (the HP BU20N at 1241 rpm showed no outer-radius read artefacts there).
CD_AUDIO_RANGE = (0.0125, 0.99)
ROTATION_READS = 24
ROTATION_COHERENCE = 0.8    # one outlier takes a clear period to about 0.93 in 24 reads
MIN_ROTATION_RATIO = 1.1    # a span narrower than this can't tell CLV from constant rotation
MAX_COVERAGE_READS = 12     # rung attempts, including unsuccessful reads and retries at a different LBA
MAX_COVERAGE_SECONDS = 120
MAX_DENSE_POINTS = 384      # distinct attempted LBAs, including independent checks
MAX_DENSE_SECONDS = 4500    # stop starting drive reads after 75 minutes
# An independent check between every CHECK_EVERY-th pair of neighbouring probes, and the share of the address
# budget kept for them. At 0.7 mm every fifth pair would leave 10-13 checks, too few to judge a high-noise run, so
# a DVD with leave-one-out refinement checks every third pair and keeps a quarter of the addresses (288 + 96).
CHECK_EVERY = 5
DVD_LOO_CHECK_EVERY = 3
DENSE_POINTS_PER_FIRST = 2.4  # progress only: expected repeated points per first-round point, from simulation
DENSE_LOO_POINTS_PER_FIRST = 1.04  # 2730 repeated points / 2619 first-round points in simulation (0.35 mm)
DVD_LOO_POINTS_PER_FIRST = 1.15  # median over 18 simulated bent DVDs at 0.7 mm (1.04-1.39, 2026-12-05)
READ_NOISE_WARN_DEG = 1.0
CLV_RATIO_SLACK = 0.03      # one report's CLV was 0.3 % off the nominal radii, and a period read as twice the turn must not pass
CAV_RATIO_SLACK = 0.05      # outer/inner periods must agree within 5 % for constant rotation


class _DenseDeadlineReached(Exception):
    pass


def looks_clv(ratio: float, expected: float) -> bool:
    """Outer over inner period against the radii. A span near a whole ratio can't be told from a period read as whole turns."""
    near_whole = abs(expected - round(expected)) / expected < CLV_RATIO_SLACK
    return not near_whole and abs(ratio - expected) / expected < CLV_RATIO_SLACK


class Ladder:
    def __init__(self, dev, ranges=None, r0_mm=None, pitch_um=None, bit_nm=None, reps=None,
                 max_targets=None, sigma_u=None, sigma_v=None, speed_kbs="default", ref_lba=None,
                 host_delay_ms=25.0, log=print, seed=1, media="dvd", chi2_abort=CHI2_ABORT, sectors=1,
                 read_offset_bytes: float = 0.0, state_check: bool = True, completion_sectors: int = 0,
                 auto_correct: bool = True, resume=None, ref_fraction=None, skip_mm=()):
        self.media = media
        from .read_completion import sectors as check_completion
        self.completion_sectors = check_completion(completion_sectors)
        if media != 'dvd' and completion_sectors:
            raise ValueError('--completion-sectors is for DVD')
        self.state_check = state_check
        self.state = None
        self.auto_correct = auto_correct
        # Leave-one-out refinement is the default; DISCPROBE_GEO_REFINE=slope restores the older slope rule.
        self.refine_loo = os.environ.get('DISCPROBE_GEO_REFINE', 'loo') == 'loo'
        self.free_mode = os.environ.get('DISCPROBE_GEO_FREE', 'off')
        self.free_state = self.free_summary = None
        self.resume = resume
        self._saved_fit = None
        self._phase_shift = 0.
        self.checkpoint = None
        self.pending_identity_lbas = set()
        self.bend = None
        self.correction = None
        self.probes = []
        self.probe_failures = []
        self.correction_checks = []
        self.prediction_checks = []
        self.progress_probe_done = 0
        self.progress_dense_budget = 0
        self._dense_points_reserved = self._dense_points_planned = 0
        self._dense_deadline = None
        self.chi2_abort = chi2_abort
        self.read_offset_bytes = float(read_offset_bytes)
        self.audio = False  # set by run() when the CD turns out to be a CD-DA track
        is_cd = media == "cd"
        is_bd = media == "bd"
        from . import cd
        from .geometry import NOMINAL as NOM
        r0_mm = r0_mm if r0_mm is not None else (cd.R0_MM if is_cd else NOM["bd" if is_bd else "dvd"].r0_mm)
        pitch_um = pitch_um if pitch_um is not None else (
            cd.PITCH_UM if is_cd else NOM["bd"].pitch_mm * 1000.0 if is_bd else 0.74)
        bit_nm = bit_nm if bit_nm is not None else (cd.BIT_NM if is_cd else 74.5 if is_bd else 133.3)
        reps = reps if reps is not None else (32 if is_cd else 24)
        max_targets = max_targets if max_targets is not None else (36 if is_cd else 22)
        sigma_u = sigma_u if sigma_u is not None else (0.08 if is_cd else 0.01)
        sigma_v = sigma_v if sigma_v is not None else (0.15 if is_cd else 0.03)
        if speed_kbs == "default":
            speed_kbs = 1411 if is_cd else 8990 if is_bd else 5540
        self.block = 1 if is_cd else BD_SECTOR_PER_UNIT if is_bd else 16
        self.spacing = 64 if is_cd else MIN_SPACING_SECTORS
        self.first_turns = (0.5, 1.5) if is_cd else FIRST_TURNS
        self.dev = dev
        self.ranges_arg = ranges
        self.skip_mm = (resume[0]['fit'].get('skipped_mm', ()) if resume and
                        (resume[0].get('_saved_probes') or {}).get('free_state') else skip_mm)
        self.skipped_lbas = []
        self.prior = CalLayout(r0_mm=r0_mm, pitch_um=pitch_um, bit_nm=bit_nm)
        self.u0, self.v0 = self.prior.u0, self.prior.v0
        self.sig_u, self.sig_v = sigma_u * self.u0, sigma_v * self.v0
        self.reps = reps
        self.max_targets = max_targets
        self.ref_arg = ref_lba
        self.ref_fraction = ref_fraction   # reference point as a fraction of the readable span
        self.log = log
        self.tp = TimingProbe(dev, log=lambda *_: None, reps=reps, speed_kbs=speed_kbs,
                              host_delay_ms=host_delay_ms, seed=seed, media=media, sectors=sectors, cd_audio=is_cd)
        self.targets: list[dict] = []
        self.u, self.v, self.c = self.u0, self.v0, 0.0
        self.cov = None
        # Progress counts reference/target pairs, not sectors or all device pauses.
        # Settling and retries are elapsed time, not additional completed work.
        self.progress_total = 0
        self.progress_checks_done = 0
        self.progress_current = 0
        self.progress_stage = "starting"
        self.progress_finished = False
        self.auto_ranges = None   # random stretches found on a disc that isn't all random data

    # ------------------------------------------------------------ geometry helpers

    def _n_end(self, lba: int) -> float:
        """Channel bit at the end of the ECC block holding lba (where the read completes)."""
        if self.audio:
            from .cd import RAW_BYTES, SECTOR_BITS as CD_BITS
            return float((lba + 1) * CD_BITS - self.read_offset_bytes * CD_BITS / RAW_BYTES)
        if self.media == "cd":
            from .cd import read_end_bits
            return float(read_end_bits(lba))
        if self.media == "bd":
            return float((lba // BD_SECTOR_PER_UNIT + 1) * BD_SECTOR_PER_UNIT * BD_SECTOR_BITS)
        return float(((lba // 16 + 1) * 16 + self.completion_sectors) * SECTOR_BITS)

    def _lba_at_turns(self, turns: float) -> int:
        th = theta(self.n_ref, self.u, self.v) + 2 * math.pi * turns
        s = self.u + self.v * th / (2 * math.pi)
        n = math.pi * (s * s - self.u * self.u) / self.v
        if self.audio:
            from .cd import RAW_BYTES, SECTOR_BITS as CD_BITS
            return int((n + self.read_offset_bytes * CD_BITS / RAW_BYTES) // CD_BITS) - 1
        if self.media == "cd":
            from .cd import SECTOR_BITS as CD_BITS, FRAME_BITS, READ_TAIL_FRAMES
            return int((n - READ_TAIL_FRAMES * FRAME_BITS) // CD_BITS) - 1
        if self.media == "bd":
            return int(n // BD_SECTOR_BITS) // BD_SECTOR_PER_UNIT * BD_SECTOR_PER_UNIT
        if not self.completion_sectors:
            return int(n // SECTOR_BITS) // 16 * 16
        return int((n / SECTOR_BITS - self.completion_sectors) // 16) * 16

    def _predict(self, n):
        base = float(theta(n, self.u, self.v) - theta(self.n_ref, self.u, self.v)) + self.c
        return base if self.bend is None else base + math.radians(float(self.bend(self._fit_radius(n))))

    def _fit_radius(self, n):
        return self.prior.bit_nm * 1e-6 * np.sqrt(self.u ** 2 + self.v * np.asarray(n) / math.pi)

    def _sigma_pred_deg(self, n) -> float:
        if self.cov is None:
            return float("inf")
        if self.bend is not None:
            return self.bend.uncertainty(float(self._fit_radius(n)))
        du, dv = _dtheta(n, self.u, self.v)
        du0, dv0 = _dtheta(self.n_ref, self.u, self.v)
        g = np.array([du - du0, dv - dv0, 1.0])
        return math.degrees(math.sqrt(max(float(g @ self.cov @ g), 0.0)))

    def _span_variance_after(self, lba: int) -> float:
        """Variance of the accumulated angle across the readable range if lba were measured
        next with the typical per-rung uncertainty (rank-one covariance update)."""
        lo = self._n_end(min(a for a, _ in self.ranges))
        hi = self._n_end(max(b for _, b in self.ranges) - self.block)
        du_lo, dv_lo = _dtheta(lo, self.u, self.v)
        du_hi, dv_hi = _dtheta(hi, self.u, self.v)
        g = np.array([du_hi - du_lo, dv_hi - dv_lo, 0.0])
        n = self._n_end(lba)
        du, dv = _dtheta(n, self.u, self.v)
        du0, dv0 = _dtheta(self.n_ref, self.u, self.v)
        h = np.array([du - du0, dv - dv0, 1.0])
        s2 = math.radians(float(np.median([t["sigma_deg"] for t in self.targets]))) ** 2
        ch = self.cov @ h
        cov = self.cov - np.outer(ch, ch) / (s2 + h @ ch)
        return float(g @ cov @ g)

    def _allowed(self, lba: int) -> int | None:
        """Nearest block-aligned LBA inside the readable ranges."""
        best = None
        span = math.ceil(getattr(self.tp, 'sectors', 1) / self.block) * self.block
        for a, b in self.ranges:
            if b-a < span:
                continue
            x = min(max(lba, a), b - span)
            x -= x % self.block
            if best is None or abs(x - lba) < abs(best - lba):
                best = x
        return best

    # ------------------------------------------------------------ measurement

    def _ref_period(self, times):
        return analysis.estimate_period(times, prior_s=self.T, prior_window=0.02) if self.T else \
            analysis.estimate_period(times)

    def _radius(self, lba: int) -> float:
        return self.prior.bit_nm * 1e-6 * math.sqrt(self.u0 * self.u0 + self.v0 * self._n_end(lba) / math.pi)

    def check_rotation(self) -> None:
        """Stop on clear CLV or inconsistent speeds before fitting any rungs.

        A period too unclear to compare stops nothing here. Whole-turn aliases must
        not be mistaken for CLV; they also cannot establish constant rotation.
        """
        tp = self.tp
        inner = self._allowed(min(a for a, _ in self.ranges))
        outer = self._allowed(max(b for _, b in self.ranges) - self.block)
        expected = self._radius(outer) / self._radius(inner)
        if expected < MIN_ROTATION_RATIO:
            return
        periods = []
        for lba in (inner, outer):
            for _ in range(2):      # the first round may catch the spindle changing speed after the seek
                times = [r.t_end_ns for r in (tp._measure(lba, "rotation") for _ in range(ROTATION_READS)) if tp._usable(r)]
            fit = analysis.estimate_period(times) if len(times) >= 8 else None
            if not fit or fit.coherence < ROTATION_COHERENCE:
                return
            periods.append(fit.period_s)
        ratio = periods[1] / periods[0]
        tp.summary["rotation_check"] = {"inner_lba": inner, "outer_lba": outer, "period_ms": [p * 1e3 for p in periods], "ratio": ratio, "expected_clv": expected}
        if looks_clv(ratio, expected):
            tp.summary["rotation_check"]["mode"] = "CLV"
            raise RuntimeError(f"the drive is not turning at a constant speed here ({periods[0] * 1e3:.2f} ms a turn at "
                               f"{self._radius(inner):.0f} mm, {periods[1] * 1e3:.2f} ms at {self._radius(outer):.0f} mm), and geo needs it to")
        # A whole-turn alias (one estimate locked onto every n-th turn) gives a ratio of n or 1/n.
        # It says nothing against constant rotation, so fold it before calling the speed unsteady.
        folds = round(ratio) if ratio >= 1 else round(1 / ratio)
        if folds >= 2 and abs((ratio / folds if ratio >= 1 else ratio * folds) - 1) <= CAV_RATIO_SLACK:
            tp.summary["rotation_check"]["alias_turns"] = folds
            tp.summary["rotation_check"]["mode"] = "CAV"
            return
        if abs(ratio - 1) > CAV_RATIO_SLACK:
            raise RuntimeError(f"the drive's speed is not steady ({periods[0] * 1e3:.2f} ms a turn at "
                               f"{self._radius(inner):.0f} mm, {periods[1] * 1e3:.2f} ms at {self._radius(outer):.0f} mm): "
                               "the two periods differ and are not a whole number of turns apart")
        tp.summary["rotation_check"]["mode"] = "CAV"

    def settle(self, max_rounds: int = 10) -> float:
        tp, prev = self.tp, None
        read = tp._measure if self._dense_deadline is None else self._dense_read
        self.T = None
        for i in range(max_rounds):
            times = [r.t_end_ns for r in (read(self.ref, "settle") for _ in range(SETTLE_READS))
                     if tp._usable(r)]
            fit = analysis.estimate_period(times) if len(times) >= 8 else None
            if fit and fit.coherence > SETTLE_COHERENCE and prev and abs(fit.period_s / prev - 1) < PERIOD_TOL:
                self.T = fit.period_s
                tp.reject_fake_period(self.T * 1e3)
                tp.cover_one_turn(fit.period_s)
                self.log(f"Spindle settled: T = {fit.period_s * 1e3:.4f} ms ({60 / fit.period_s:.1f} rpm), "
                         f"jitter {fit.residual_std_s * 1e6:.1f} us")
                return self.T
            prev = fit.period_s if fit and fit.coherence > SETTLE_COHERENCE else None
        raise RuntimeError("the spindle speed never settled; is the read speed fixed (--speed)?")

    def measure(self, lba: int, reps: int | None = None) -> dict | None:
        tp = self.tp
        read = tp._measure if self._dense_deadline is None else self._dense_read
        ref_t, x_t, pairs = [], [], []
        for _ in range(reps or self.reps):
            r = read(self.ref, "ref")
            if tp._usable(r):
                ref_t.append(r.t_end_ns)
            x = read(lba, "target")
            if tp.strategy == "plain" and self.media in READ_AHEAD_OFFSETS:
                pairs.append((r, x))
            if tp._usable(x):
                x_t.append(x.t_end_ns)
            self.progress_current += 1
        if self.T and read_ahead_hits(pairs, self.T * 1e6):
            raise RuntimeError(READ_AHEAD_STOP.format(lba=lba))
        fit = self._ref_period(ref_t) if len(ref_t) >= 8 else None
        if not fit or fit.coherence < MEASURE_COHERENCE or abs(fit.period_s / self.T - 1) > PERIOD_TOL or len(x_t) < 8:
            return None
        # Clipped about the median: real drives return some reads late, and a window centred on the
        # mean lets part of that tail in (tools/geo_reanalyse.py compares the two on a finished run).
        ph = analysis.robust_median_mean(analysis.phase_offsets(fit, x_t))
        if ph["mean_deg"] is None or ph["std_deg"] > MAX_PHASE_STD_DEG:
            return None
        self.T = fit.period_s  # follow slow drift of the regulated speed
        return {"lba": lba, "n": self._n_end(lba), "phase_deg": ph["mean_deg"],
                "sigma_deg": max(ph["sem_deg"], MIN_SIGMA_DEG), "sem_deg": ph["sem_deg"], "std_deg": ph["std_deg"],
                "used": ph["used"], "period_ms": round(fit.period_s * 1e3, 5)}

    def _measure_retry(self, lba: int, reps: int | None = None) -> dict | None:
        self.progress_current = 0
        m = self.measure(lba, reps)
        if m is None:
            self.log(f"  LBA {lba}: spindle unsteady or reads failing; settling and retrying")
            self.progress_current = 0
            self.settle()
            m = self.measure(lba, reps)
        self.progress_current = 0
        return m

    # ------------------------------------------------------------ fitting

    def fit(self, iters: int = 15) -> None:
        u, v, c = self.u, self.v, self.c
        n = np.array([t["n"] for t in self.targets])
        y = np.radians([t["unwrapped_deg"] for t in self.targets])
        w = 1 / np.radians([t["sigma_deg"] for t in self.targets])
        for _ in range(iters):
            model = theta(n, u, v) - theta(self.n_ref, u, v) + c
            du, dv = _dtheta(n, u, v)
            du0, dv0 = _dtheta(self.n_ref, u, v)
            J = np.column_stack([du - du0, dv - dv0, np.ones_like(n)]) * w[:, None]
            r = (y - model) * w
            J = np.vstack([J, [1 / self.sig_u, 0, 0], [0, 1 / self.sig_v, 0]])
            r = np.concatenate([r, [(self.u0 - u) / self.sig_u, (self.v0 - v) / self.sig_v]])
            sc = np.sqrt((J ** 2).sum(axis=0))
            step, *_ = np.linalg.lstsq(J / sc, r, rcond=None)
            step /= sc
            u, v, c = u + step[0], v + step[1], c + step[2]
            if np.all(np.abs(step * sc) < 1e-9):
                break
        model = theta(n, u, v) - theta(self.n_ref, u, v) + c
        res = (y - model) * w
        chi2 = float(np.sum(res ** 2))
        dof = max(1, len(n) - 3)
        cov = np.linalg.inv((J / sc).T @ (J / sc)) / np.outer(sc, sc)
        self.u, self.v, self.c = float(u), float(v), float(c)
        self.cov = cov * max(1.0, chi2 / dof)
        self.chi2_dof = chi2 / dof
        for t, m in zip(self.targets, model):
            t["model_deg"] = math.degrees(float(m))
            t["residual_deg"] = t["unwrapped_deg"] - t["model_deg"]
        from .varpitch import Bend, TRIGGER_CHI2, exceeds_noise
        # A turn-sized innovation is never explained away as a spline bend.
        if self.auto_correct and (self.bend is not None or self.chi2_dof > TRIGGER_CHI2):
            radii = self._fit_radius(n)
            if ((self.bend is not None or exceeds_noise(self.targets, self.chi2_dof, radii))
                    and len(np.unique(np.round(radii, 1))) >= 4):
                self.bend = Bend(radii, [t['residual_deg'] for t in self.targets],
                                 [t['sigma_deg'] for t in self.targets])

    # ------------------------------------------------------------ the ladder

    def _candidates(self) -> list[int]:
        lo = min(a for a, _ in self.ranges)
        hi = max(b for _, b in self.ranges)
        grid = np.linspace(lo, hi - self.block, 40).astype(int)
        turns = [s * 2 ** k for k in range(0, 18) for s in (1, -1)]
        near = [self._lba_at_turns(t) for t in turns]
        out = set()
        for lba in list(grid) + near:
            x = self._allowed(int(lba))
            if x is not None and abs(x - self.ref) >= self.block:
                out.add(x)
        if self.bend is not None:
            # Smaller bridges when the current bend makes a distant rung unsafe.
            b = self.prior.bit_nm * 1e-6
            for t in self.targets:
                r = float(self._fit_radius(t['n']))
                for delta in (-1., -.5, -.25, .25, .5, 1.):
                    n = math.pi * (((r + delta) / b) ** 2 - self.u ** 2) / self.v
                    # Invert the medium-specific read-end mapping locally.
                    step = self._n_end(t['lba'] + self.block) - t['n']
                    x = self._allowed(t['lba'] + round((n - t['n']) / step) * self.block)
                    if x is not None:
                        out.add(x)
        return sorted(out)

    def _add(self, m: dict, predicted_deg: float) -> None:
        k = round((predicted_deg - m["phase_deg"]) / 360.0)
        m["unwrapped_deg"] = m["phase_deg"] + 360.0 * k
        m["predicted_deg"] = predicted_deg
        self.targets.append(m)

    def _emit_point(self, target):
        if self.checkpoint:
            self.checkpoint.save(self)
        ui.event('geo_point', rung=len(self.targets), lba=target['lba'],
                 radius_mm=float(self._fit_radius(target['n'])),
                 residual_deg=target.get('residual_deg', target['unwrapped_deg'] - target['predicted_deg']),
                 sigma_deg=target['sigma_deg'])

    def _coverage_assessment(self, wanted=False):
        coverage = self.coverage()
        intervals = coverage['measured_intervals_mm']
        span = (intervals[0][0], intervals[-1][1]) if intervals else None
        fit = {'coverage': coverage}
        assessment = assess_range(fit, (wanted_range if wanted else default_range)(
            self.media, span, coverage['readable_end_mm']))
        if self.skipped_lbas or coverage.get('identity_intervals_mm'):
            missing = uncovered_gaps(fit, assessment)
            assessment.update(extrapolated_mm=missing, covered=not missing)
        return assessment

    def _without_skips(self, ranges):
        if not self.skipped_lbas:
            return ranges
        from .reserved import exclude_ranges
        return exclude_ranges(ranges, self.skipped_lbas, self.block, margin=0)

    def _repair_ranges(self, gaps):
        """Extend the default random-data search only as far as the picture needs."""
        if self.ranges_arg or self.auto_ranges is not None:
            return
        tp = self.tp
        radius = lambda lba: float(self._fit_radius(self._n_end(lba)))
        self._free_empty_slots(lambda a: any(lo <= radius(a) <= hi for lo, hi in gaps)
                               and not any(lo <= a < hi for lo, hi in self.skipped_lbas))
        lo, hi = self.base_range
        for a, z in gaps:
            # Limit any expansion to the edge of the requested annulus, with a
            # small buffer for changes in the fit. Every new rung is content-checked.
            if a < radius(lo):
                lo = max(0, min(lo, self._lba_at_radius(a - .03)))
            if z > radius(hi - self.block):
                hi = min(tp.last_lba + 1, max(hi, self._lba_at_radius(z + .03) + self.block))
        self.ranges = [(a, z) for a, z in self._without_skips(tp.safe_ranges([(lo, hi)], self.completion_sectors))
                       if z - a > 64]

    def _free_empty_slots(self, wanted):
        """Lift the guard from identity slots that hold no record and read as plain random data.

        A measurement disc made without an identity record leaves its slots as random data. On a CD
        the guard around each slot is about 0.3 mm wide, so without this the slots at a third and two
        thirds of the disc could never be covered (a user's DH16AFSH, 2026-11-24). Blu-ray is untried.
        `wanted(lba)` says which slots to look at."""
        from .content import is_random
        tp = self.tp
        empty = {c['lba'] // self.block * self.block for c in
                 (tp.summary.get('disc_identity') or {}).get('copies', [])
                 if self.media in ('dvd', 'cd') and c['status'] == 'missing'}
        for a, z in tp.reserved_lba[:]:
            if a not in empty or not wanted(a):
                continue
            # A successful identity read without a header is only a candidate.
            # Check the whole block is random before removing its metadata guard.
            data = tp._read(a, z-a, label='disc-identity')
            if data.ok and all(is_random(lba, data.data[(lba-a)*2048:(lba-a+1)*2048]) for lba in range(a, z)):
                tp.reserved_lba.remove((a, z))
                self.pending_identity_lbas.add(a)
        if 'reserved_lba' in tp.summary:
            tp.summary['reserved_lba'] = list(tp.reserved_lba)

    def _lba_at_radius(self, radius):
        bit = self.prior.bit_nm * 1e-6
        n = math.pi * ((radius / bit)**2 - self.u**2) / self.v
        step = self._n_end(self.ref + self.block) - self.n_ref
        return self.ref + round((n - self.n_ref) / step) * self.block

    def _coverage_candidate(self, assessment, tried):
        inner, outer = assessment['requested_mm']
        for lo, hi in sorted(assessment['extrapolated_mm'], key=lambda band: band[1] - band[0], reverse=True):
            # Sample either side of genuine unreadable areas as closely as the
            # reader allows. Retry a failed rung first if it lies in the hole.
            left, right = self._lba_at_radius(lo), self._lba_at_radius(hi)
            middle = self._lba_at_radius((lo + hi) / 2)
            preferred = left if lo == inner else right if hi == outer else middle
            choices = [*self.pending_identity_lbas, *self.failed_candidates]
            for a, z in self.ranges:
                if left < z and a <= right:
                    choices.extend(min(z - self.block, max(a, lba)) for lba in
                                   np.linspace(left, right, 5, dtype=int) // self.block * self.block)
            for lba in sorted(set(choices), key=lambda x: (x not in self.pending_identity_lbas,
                                                          x not in self.failed_candidates, abs(x-preferred), x)):
                lba = int(lba)
                n = self._n_end(lba)
                if (lba not in tried and self._allowed(lba) == lba
                        and lo - RADIUS_TOL_MM <= self._fit_radius(n) <= hi + RADIUS_TOL_MM
                        and self._sigma_pred_deg(n) < SAFE_DEG):
                    return lba
        return None

    def _fill_coverage(self, retry_lbas=()):
        """Repair only missing intervals. Keep an honest partial result at either limit."""
        missing = self._coverage_assessment(wanted=True)['extrapolated_mm']
        if not missing and not retry_lbas:
            return
        self.progress_stage = 'reading missing radii'
        self.tp.coverage_deadline = time.monotonic() + MAX_COVERAGE_SECONDS
        try:
            if missing:
                self._repair_ranges(missing)
            if retry_lbas:
                self._repair_rungs(retry_lbas)
            else:
                self._repair_rungs()
        except TimeoutError:
            pass
        finally:
            self.tp.coverage_deadline = None
        missing = self._coverage_assessment()['extrapolated_mm']
        if missing:
            self.completion_status = 'coverage_incomplete'
            self.log('Missing radii (mm): ' + ', '.join(f'{a:.3f}-{z:.3f}' for a, z in missing))
        elif short := self._coverage_assessment(wanted=True)['extrapolated_mm']:
            self.log('Not reached for the check disc (mm): ' + ', '.join(f'{a:.3f}-{z:.3f}' for a, z in short))

    def _repair_rungs(self, retry_lbas=()):
        from .content import is_random
        tried = {self.ref, *(t['lba'] for t in self.targets), *(p['lba'] for p in self.probes)}
        pending = iter(lba for lba in retry_lbas if lba not in tried and self._allowed(lba) == lba
                       and self._sigma_pred_deg(self._n_end(lba)) < SAFE_DEG)
        for _ in range(MAX_COVERAGE_READS):
            assessment = self._coverage_assessment(wanted=True)
            lba = next(pending, None)
            if (lba is None and assessment['covered']) or time.monotonic() >= self.tp.coverage_deadline:
                break
            if lba is None:
                lba = self._coverage_candidate(assessment, tried)
            if lba is None:
                break
            tried.add(lba)
            if self.media == 'dvd' and not self.ranges_arg and self.auto_ranges is None:
                data = self.tp._read(lba, 1, label='content')
                if not data.ok or not is_random(lba, data.data):
                    self.failed_candidates = sorted(set(self.failed_candidates) | {lba})
                    continue
            self.progress_total += self.reps
            m = self._measure_retry(lba)
            pred = math.degrees(self._predict(self._n_end(lba)))
            sigma = self._sigma_pred_deg(self._n_end(lba))
            if m is None or abs((m['phase_deg'] - pred + 180) % 360 - 180) > min(
                    TURN_ABORT_DEG, max(SAFE_DEG, 3 * math.hypot(sigma, m['sigma_deg']))):
                self.failed_candidates = sorted(set(self.failed_candidates) | {lba})
                self.progress_probe_done += self.reps
                continue
            original = self.u, self.v, self.c, self.bend
            self._add(m, pred)
            self.fit()
            if original[3] is None and (self.bend is not None or self.chi2_dof > self.chi2_abort
                                       or max(abs(t['residual_deg']) for t in self.targets) > TURN_ABORT_DEG):
                self.targets.pop()
                self.u, self.v, self.c, self.bend = original
                self.fit()
                self.failed_candidates = sorted(set(self.failed_candidates) | {lba})
                self.progress_probe_done += self.reps
                continue
            self.pending_identity_lbas.discard(lba)
            if lba in self.failed_candidates:
                self.failed_candidates.remove(lba)
            self._emit_point(m)
            self.log(f"  rung {len(self.targets):2d}: LBA {lba:>8} predicted +/- {sigma:6.2f} deg, "
                     f"whole turns {round(m['unwrapped_deg'] / 360):>7}, residual {m['residual_deg']:+7.3f} deg, "
                     f"chi2/dof {self.chi2_dof:.2f}")

    def _resume_ladder(self):
        source, targets = self.resume
        old = source['fit']
        saved = source.get('_saved_probes')
        checkpoint = source.get('checkpoint')
        tp = self.tp
        observed = tp.summary.get('identity') or {}
        expected = source.get('identity') or {}
        saved_record = (source.get('disc_identity') or {}).get('record')
        record = (tp.summary.get('disc_identity') or {}).get('record')
        if (tp.last_lba != (source.get('setup') or {}).get('last_lba') or
                bool(source.get('simulated')) != bool(tp.summary.get('simulated')) or
                (old.get('track') == 'audio') != self.audio or
                any(expected.get(k) and expected[k] != observed.get(k) for k in ('drive', 'firmware', 'disc')) or
                (saved_record and (record or {}).get('sha256') != saved_record.get('sha256')) or
                abs(self.T * 1000 / old['period_ms'] - 1) > PERIOD_TOL):
            raise RuntimeError('put the same measurement disc back in the original drive at the original speed')
        self.u, self.v, self.c = old['u'], old['v'], math.radians(old['c_deg'])
        locations = [t['lba'] for t in targets]
        if saved:
            free = saved.get('free_state')
            if free:
                self.refine_loo = free['refine_loo']
                for m in free['screen'] + ([free['first']] if free['first'] else []):
                    if self._n_end(m['lba']) != m['n']:
                        raise RuntimeError('The saved angle measurements are incomplete or invalid.')
                    locations.append(m['lba'])
            if any(self._n_end(m['lba']) != m['n'] for m in saved['independent_checks'] +
                   [p[k] for p in saved['points'] for k in ('first', 'again')]) or any(
                    abs(self._fit_radius(self._n_end(p['lba'])) - p['radius_mm']) > .001 for p in saved['points']):
                raise RuntimeError('The saved angle measurements are incomplete or invalid.')
            locations.extend(p['lba'] for p in saved['points'] + saved['independent_checks'])
            locations.extend(old['coverage']['measured_lbas'])
        restore = [float(self._fit_radius(self._n_end(l))) for l in locations if self._allowed(l) != l]
        if restore:
            self._repair_ranges([(r - .001, r + .001) for r in restore])
        if self.ref != old['reference_lba'] or any(self._allowed(l) != l for l in locations):
            raise RuntimeError('the readable area changed; recheck this disc before measuring')
        # For older discs with no identity record, compare several measured
        # phases across the disc in addition to capacity, MID and reader.
        targets = [{**t, 'n': self._n_end(t['lba'])} for t in targets]
        indexed = sorted(targets, key=lambda t: t['lba'])
        if saved and not indexed:  # A shared run can lack the original targets.csv.
            indexed = sorted((p['first'] for p in saved['points']), key=lambda t: t['lba'])
        anchors = [indexed[i] for i in dict.fromkeys((0, len(indexed) // 2, len(indexed) - 1))]
        if checkpoint and checkpoint.get('sentinels'):
            anchors = checkpoint['sentinels']
        self.progress_stage = 'checking the previous measurement'
        self.progress_total = (len(targets) + 2 * len(anchors)) * self.reps
        self.sentinels = anchors
        self.check_state(reps=self.reps, align=bool(saved))
        if self.state['verdict'] == 'changed' or any(
                p['phase_again_deg'] is None or abs(p['change_deg']) > max(STATE_TOL_DEG, STATE_SIGMAS * p['sigma_deg'])
                for p in self.state['points']):
            raise RuntimeError('the saved check points did not match; put the same measurement disc back in the original drive')
        self.pending_identity_lbas.difference_update(t['lba'] for t in targets)
        self.targets = targets
        if saved:
            return self._resume_correction(old, saved)
        if len(targets) >= len(self.first_turns):
            self.fit()
        self.completion_status = 'target_reached'
        self.failed_candidates = list(old.get('failed_candidates') or [])
        if checkpoint:
            if old.get('varying_pitch') and self.bend is None:
                from .varpitch import Bend
                self.bend = Bend(self._fit_radius([t['n'] for t in targets]),
                                 [t['residual_deg'] for t in targets], [t['sigma_deg'] for t in targets])
            self.max_targets = checkpoint['max_targets']
            self.prediction_checks = (old.get('coverage') or {}).get('prediction_checks', [])
            self.progress_total = self.max_targets * self.reps + 2 * len(anchors) * self.reps
            if self.checkpoint:
                self.checkpoint.save(self)
            return self._measure_ladder()
        if source.get('refresh_excluded_ranges'):
            # Letting two old islands share a readable range would silently
            # bridge the hole. Sample inside each newly reopened gap first.
            islands = (old.get('coverage') or {}).get('measured_intervals_mm') or []
            reopened = [self._lba_at_radius((left[1] + right[0]) / 2)
                        for left, right in zip(islands, islands[1:]) if left[1] < right[0]]
            self.failed_candidates = sorted(set(self.failed_candidates + reopened))
        if self.failed_candidates:
            self._fill_coverage(self.failed_candidates)
            if self.failed_candidates and self.completion_status == 'target_reached':
                self.completion_status = 'partial_readable'
        else:
            self._fill_coverage()
        self.check_state(reps=self.reps)
        self.progress_finished = True
        return self.result()

    def _resume_correction(self, old, saved):
        # Keep the original base geometry exactly. Refitting rounded CSV rows
        # would change the meaning of every saved phi, especially at the rim.
        from .varpitch import Bend
        self._saved_fit = dict(old)
        self.free_state = saved.get('free_state')
        self.probes = saved['points']
        self.probe_failures = saved['failed']
        self.correction_checks = saved['independent_checks']
        self.failed_candidates = list(old.get('failed_candidates') or [])
        self.prediction_checks = old['coverage'].get('prediction_checks', [])
        for t in self.targets:
            t['model_deg'] = math.degrees(self._predict(t['n']))
            t['residual_deg'] = t['unwrapped_deg'] - t['model_deg']
        if self.targets:
            self.bend = Bend(self._fit_radius([t['n'] for t in self.targets]),
                             [t['residual_deg'] for t in self.targets], [t['sigma_deg'] for t in self.targets])
        else:
            # Coverage is the union of rungs, reference and repeated probes.
            # Coincident addresses can only reduce this lower bound.
            self._saved_fit['saved_rungs_min'] = len(set(old['coverage']['measured_lbas'])
                                                    - {self.ref} - {p['lba'] for p in self.probes})
        self.completion_status = 'target_reached'
        self.dense_correction()
        if self.completion_status == 'target_reached':
            if self.failed_candidates or self.probe_failures:
                self.completion_status = 'partial_readable'
            elif not self.ranges_arg and not self._coverage_assessment()['covered']:
                self.completion_status = 'coverage_incomplete'
        self.check_state(reps=self.reps)
        self.progress_finished = True
        return self.result()

    def _aligned(self, m):
        if m is not None and self._phase_shift:
            return dict(m, phase_deg=(m['phase_deg'] - self._phase_shift) % 360)
        return m

    def _random_parts(self, ranges):
        """Leave out what isn't random data (see content.py); a disc of random data keeps the default range."""
        from . import content
        tp = self.tp
        before, tp._experiment = tp._experiment, "content"
        self.log("Checking which parts of the disc hold random data...")

        def read(lba):
            r = tp._read(lba, 1, label="content")
            return r.data if r.ok else None
        try:
            found = content.random_ranges(read, ranges, block=self.block)
        finally:
            tp._experiment = before
        self.auto_ranges = found
        if found is None:
            return ranges
        if not found:
            raise RuntimeError("no random data found in the recorded area")
        self.log(f"Only part of this disc is random data; measuring just those {len(found)} stretches")
        return found

    def _label_parts(self, ranges):
        """Compatibility entry point; all metadata uses the shared reservation path."""
        tp = self.tp
        if getattr(tp, 'reserved_lba', []) or tp.summary.get('random_label'):
            return tp.safe_ranges(ranges, self.completion_sectors)
        return ranges

    def run(self) -> dict:
        self.started = time.monotonic()
        tp = self.tp
        tp.setup()
        if self.media == "dvd" and getattr(tp, "family", None) == "cd":   # or the CD's turns are counted with a DVD's bit length
            raise RuntimeError("this disc is a CD, but the command has DVD settings. Add --media cd and run it again.")
        self.audio = self.media == "cd" and tp.audio
        if self.audio:
            self.log(f"CD-DA track: READ CD, origin at the end of each sector in the burned audio stream, "
                     f"read offset {self.read_offset_bytes:g} bytes")
        elif self.read_offset_bytes:
            raise RuntimeError("--read-offset-bytes is for a CD-DA track (DiscImageStudio picture burn); "
                               "this disc is a data disc")
        tp.cache_test()
        if tp.strategy not in ("fua", "plain", "far"):
            self.log(f"warning: cache strategy {tp.strategy}; phases will be noisier")
        last = tp.last_lba
        if self.ranges_arg:
            self.ranges = [(max(0, a), min(b, last + 1)) for a, b in self.ranges_arg]
        elif self.audio:
            self.ranges = [(int(last * CD_AUDIO_RANGE[0]), int(last * CD_AUDIO_RANGE[1]))]
        elif self.media in ("dvd", "cd"):
            self.ranges = [(int(last * 0.01), int(last * 0.98))]
        else:
            self.ranges = [(int(last * 0.03), int(last * 0.85))]
        self.base_range = self.ranges[0]
        if self.skip_mm:
            merged = []
            for a, b in sorted(self.skip_mm):
                if merged and a <= merged[-1][1]:
                    merged[-1][1] = max(merged[-1][1], b)
                else:
                    merged.append([a, b])
            if any(not self._radius(0) < a < b < self._radius(last) or b - a > 5.1 + 1e-9
                   for a, b in merged):
                raise RuntimeError('skipped bands must be inside the recorded area and at most 5.1 mm wide')
            self.skip_mm = merged
            blocks = range(0, last + self.block + 1, self.block)
            self.skipped_lbas = [(bisect_left(blocks, a, key=self._radius) * self.block,
                                  bisect_right(blocks, b, key=self._radius) * self.block)
                                 for a, b in merged]
            self.ranges = self._without_skips(self.ranges)
        if self.ranges_arg and self.media in ('dvd', 'cd') and not self.audio:
            # An explicit range skips the coverage repair, so a measurement disc burned without an identity
            # record kept two holes in it and image refused the run (Disc Studio, 2026-11-28).
            self._free_empty_slots(lambda a: any(lo <= a < hi for lo, hi in self.ranges))
        if getattr(tp, 'reserved_lba', []) or tp.summary.get('random_label'):
            self.ranges = tp.safe_ranges(self.ranges, self.completion_sectors)
        if not self.ranges_arg and not self.audio and self.media == "dvd":
            self.ranges = self._random_parts(self.ranges)
        self.ranges = [(a - a % self.block, b - b % self.block) for a, b in self.ranges if b - a > 64]
        if not self.ranges:
            raise RuntimeError(f"no readable {self.media.upper()} ranges longer than 64 sectors")
        if self.ref_arg is not None:
            self.ref = self._allowed(self.ref_arg)
        else:
            first, end = min(a for a, _ in self.ranges), max(b for _, b in self.ranges)
            mid = (first + end) // 2 if self.ref_fraction is None else first + int((end - first) * self.ref_fraction)
            if not any(a <= mid < b for a, b in self.ranges):
                # The middle falls in a gap (e.g. between texture rings): take the centre of the
                # nearest range, not its edge, so the first rungs have room on both sides.
                a, b = min(self.ranges, key=lambda r: min(abs(mid - r[0]), abs(mid - r[1])))
                mid = (a + b) // 2
            self.ref = self._allowed(mid)
        self.n_ref = self._n_end(self.ref)
        self.log(f"Reference LBA {self.ref}; readable ranges {self.ranges}")
        self.check_rotation()
        self.settle()
        if self.resume:
            return self._resume_ladder()
        self.sentinels = []
        self.progress_total = self.max_targets * self.reps
        if self.state_check:
            self.sentinels_first()
        return self._measure_ladder()

    def _measure_ladder(self):
        self.progress_stage = "ladder"
        initial_count = len(self.targets)
        # First rungs: a turn or two away, where the nominal model is good to a few degrees.
        used = {self.ref, *(t['lba'] for t in self.targets)}
        for i in range(initial_count, len(self.first_turns)):
            turns = self.first_turns[i]
            lba = self._allowed(self._lba_at_turns(turns))
            if min(abs(lba - t) for t in used) < self.block:
                # Clamped onto the reference (or a rung) at a range edge: go the other way.
                turns = -turns
                lba = self._allowed(self._lba_at_turns(turns))
            if min(abs(lba - t) for t in used) < self.block:
                raise RuntimeError(f"no room for a rung {abs(turns)} turns from the reference")
            used.add(lba)
            m = self._measure_retry(lba)
            if m is None:
                raise RuntimeError(f"could not measure LBA {lba} near the reference")
            pred = math.degrees(self._predict(m["n"]))
            if i == 0:
                self.c = math.radians(((m["phase_deg"] - pred + 180) % 360) - 180)
                pred = math.degrees(self._predict(m["n"]))
            self._add(m, pred)
            if i == 0:
                self._emit_point(m)
            self.log(f"  rung {len(self.targets):2d}: LBA {lba:>8} ({turns:+.1f} turns) phase {m['phase_deg']:8.3f} "
                     f"+/- {m['sigma_deg']:.3f} deg")
        if initial_count < len(self.first_turns):
            self.fit()
            self._emit_point(self.targets[-1])

        self.failed_candidates = getattr(self, 'failed_candidates', [])
        tried = {t["lba"] for t in self.targets} | set(self.failed_candidates)
        self.completion_status = "target_reached"
        bridge_to = None
        while len(self.targets) < self.max_targets:
            # Skip candidates next to one already measured: a second point there adds little.
            cands = [c for c in self._candidates()
                     if c not in tried and min(abs(c - t) for t in tried) >= self.spacing]
            if not cands:
                self.completion_status = "candidates_exhausted"
                break
            sig = {c: self._sigma_pred_deg(self._n_end(c)) for c in cands}
            safe = [c for c in cands if sig[c] < SAFE_DEG]
            if safe and self.bend is not None:
                # Grow towards an unmeasured edge, then fill the widest radius gap.
                # Farthest-from-reference alone can spend every rung at the outer edge.
                measured_r = self._fit_radius([t['n'] for t in self.targets])
                outside = [c for c in safe if not measured_r.min() <= self._fit_radius(self._n_end(c)) <= measured_r.max()]
                lba = max(outside or safe, key=lambda c: min(abs(self._fit_radius(self._n_end(c)) - measured_r)))
            elif safe and len(safe) == len(cands):
                # Reach is no longer the limit. Most rungs go where they shrink the uncertainty
                # of the angle across the whole range the most (that favours the ends); every
                # third fills the widest gap, so the middle is checked too (the first real run
                # left 34.6-42.6 and 44-49 mm empty).
                if len(self.targets) % 3 == 0:
                    lba = max(safe, key=lambda c: min(abs(c - t) for t in tried | {self.ref}))
                else:
                    lba = min(safe, key=self._span_variance_after)
            elif safe:
                lba = max(safe, key=lambda c: abs(self._n_end(c) - self.n_ref))
            else:
                bridge = [c for c in self._candidates()
                          if c not in tried and min(abs(c - t) for t in tried) >= self.block]
                sig.update({c: self._sigma_pred_deg(self._n_end(c)) for c in bridge})
                bridge = [c for c in bridge if sig[c] < SAFE_DEG]
                if not bridge:
                    raise RuntimeError("no rung is within the safe 25-degree prediction limit; "
                                       "the whole-turn count is ambiguous; retry with lower noise")
                lba = max(bridge, key=lambda c: abs(self._n_end(c) - self.n_ref))
            if bridge_to is not None:
                nearest = min([t['lba'] for t in self.targets], key=lambda x: abs(x - bridge_to))
                lba = self._allowed((nearest + bridge_to) // 2)
                while self.bend is not None and self._sigma_pred_deg(self._n_end(lba)) >= SAFE_DEG:
                    closer = self._allowed((nearest + lba) // 2)
                    if closer == lba or abs(closer - nearest) < self.block:
                        self.completion_status = 'unwrap_ambiguous'
                        raise RuntimeError('no safe bridge for ambiguous whole-turn prediction')
                    lba = closer
                # A bridge one block from the nearest rung halves back onto itself: it was just refused,
                # and measuring it again would loop for ever (found by a whole-turn Monte Carlo).
                if lba in tried or lba == bridge_to or abs(lba - nearest) < self.block:
                    self.completion_status = 'unwrap_ambiguous'
                    raise RuntimeError('no closer bridge for ambiguous whole-turn prediction')
                sig[lba] = self._sigma_pred_deg(self._n_end(lba))
            tried.add(lba)
            pred = math.degrees(self._predict(self._n_end(lba)))
            m = self._measure_retry(lba)
            if m is None:
                self.failed_candidates.append(lba)
                self.log(f"  LBA {lba}: skipped (no stable measurement)")
                continue
            innovation = abs((m['phase_deg'] - pred + 180) % 360 - 180)
            innovation_limit = (min(TURN_ABORT_DEG, max(SAFE_DEG, 3 * math.hypot(sig[lba], m['sigma_deg'])))
                                if len(self.targets) >= 7 else TURN_ABORT_DEG)
            if innovation > innovation_limit:
                # This observation supplies no safe whole-turn count yet. Measure a bridge,
                # then revisit it with a better model; do not feed a guessed turn into fit().
                tried.discard(lba)
                self.prediction_checks.append(dict(lba=lba, predicted_deg=pred, phase_deg=m['phase_deg'],
                                                   reason='large innovation; closer rung required'))
                bridge_to = lba
                self.progress_total += self.reps
                self.log(f'  LBA {lba}: prediction differs by {innovation:.1f} deg; placing a closer rung')
                continue
            bridge_to = None
            previous = (self.u, self.v, self.c, self.bend)
            self._add(m, pred)
            self.fit()
            worst = max(abs(x['residual_deg']) for x in self.targets)
            innovation = abs(m['unwrapped_deg'] - pred)
            # A poor flat fit with small residuals can ask for the same closer checks as a detected bend.
            chi2_bend = (self.refine_loo and self.auto_correct and self.bend is None
                         and self.chi2_dof > self.chi2_abort and worst < CHI2_BEND_MAX_DEG
                         and innovation <= TURN_ABORT_DEG
                         and len(np.unique(np.round(self._fit_radius([t['n'] for t in self.targets]), 1))) >= 4)
            if previous[3] is None and (self.bend is not None or chi2_bend):
                # A distant rung can absorb an entire wrong turn into u/v while
                # leaving a small residual (especially on CD). Do not let that
                # first suspicious rung teach the spline its own turn count.
                self.targets.pop()
                self.prediction_checks.append(dict(lba=lba, predicted_deg=pred, phase_deg=m['phase_deg'],
                                                   reason='first bend; turn count not accepted before closer checks'))
                self.u, self.v, self.c, self.bend = previous
                self.fit()
                from .varpitch import Bend
                self.bend = Bend(self._fit_radius([t['n'] for t in self.targets]),
                                 [t['residual_deg'] for t in self.targets],
                                 [t['sigma_deg'] for t in self.targets])
                tried.discard(lba)
                bridge_to = lba
                self.progress_total += (64 - self.max_targets) * self.reps + self.reps if self.max_targets < 64 else self.reps
                self.max_targets = max(self.max_targets, 64)
                self._reserve_dense_progress()
                self.log('The first bend needs closer check points before assigning its whole-turn count.')
                continue
            if self.bend is not None and self.max_targets < 64:
                self.progress_total += (64 - self.max_targets) * self.reps
                self.max_targets = 64
            t = self.targets[-1]
            self.log(f"  rung {len(self.targets):2d}: LBA {lba:>8} predicted +/- {sig[lba]:6.2f} deg, "
                     f"whole turns {round((t['unwrapped_deg']) / 360):>7}, residual {t['residual_deg']:+7.3f} deg, "
                     f"chi2/dof {self.chi2_dof:.2f}")
            # A wrong whole-turn count is partly absorbed by u and v, so the new rung itself can
            # look fine; it shows as an exploding chi2 and large residuals elsewhere. Stop rather
            # than fit through it (simulated: chi2/dof jumps from ~1 to ~360 at the bad rung).
            if (self.bend is None and (self.chi2_dof > self.chi2_abort or worst > TURN_ABORT_DEG)) or innovation > TURN_ABORT_DEG:
                self.completion_status = "unwrap_ambiguous"
                raise RuntimeError(f"after the rung at LBA {lba}: chi2/dof {self.chi2_dof:.1f}, worst residual "
                                   f"{worst:.1f} deg; a whole-turn count is probably wrong, so the fit was stopped")
            self._emit_point(m)
        if self.skipped_lbas and self.completion_status == 'candidates_exhausted':
            self.completion_status = 'target_reached'  # prove coverage below, even if the smaller area ran out of rungs
        check_coverage = self.media in ('dvd', 'cd') and not self.ranges_arg and self.completion_status == 'target_reached'
        if check_coverage:
            self._fill_coverage()
        if self.bend is not None and self.auto_correct:
            self.dense_correction()
            if check_coverage and self.completion_status == 'coverage_incomplete' and self._coverage_assessment()['covered']:
                self.completion_status = 'target_reached'
        elif self.targets:
            scatter = float(np.median([t['std_deg'] for t in self.targets]))
            if scatter >= READ_NOISE_WARN_DEG or self.chi2_dof > 4:
                self.log(f'Read noise is high (median scatter {scatter:.2f} deg per read). '
                         'Use timing to check a lower read speed, or try another USB port or drive.')
        if (self.failed_candidates or self.probe_failures) and self.completion_status == 'target_reached':
            self.completion_status = 'partial_readable'
        if self.sentinels:
            self.check_state()
        result = self.result()
        self.progress_finished = True
        return result

    def _dense_plan(self):
        """First-round spacing (mm), check cadence and the addresses kept for checks."""
        from .varpitch import PROBE_GAP_MM, DVD_LOO_PROBE_GAP_MM
        if self.media == 'dvd' and self.refine_loo:
            return DVD_LOO_PROBE_GAP_MM, DVD_LOO_CHECK_EVERY, MAX_DENSE_POINTS // 4
        return PROBE_GAP_MM, CHECK_EVERY, MAX_DENSE_POINTS // 6

    def _range_index(self, lba):
        """Which readable span a probe belongs to. _allowed aligns down to the block, so the first probe can sit
        up to a block before the span's start (LBA 22512 for a span from 22519 on a simulated DVD)."""
        for i, (a, z) in enumerate(self.ranges):
            if a - a % self.block <= lba < z:
                return i
        return None

    def _reserve_dense_progress(self):
        """Reserve the reads the dense probes are expected to take: every point is read twice, and about
        one in CHECK_EVERY (DVD_LOO_CHECK_EVERY) gets an independent check. Rounds that plan more points add them (_extend_dense_progress).
        Reserving the worst case (MAX_DENSE_POINTS) made the page say two hours left and then jump from
        about half way to 99 % when the probes ended (three users, alpha.1129-1130)."""
        if not self.progress_dense_budget:
            if self.free_state or (self.free_mode == 'on' and not self._saved_fit and self.media != 'bd'):
                from .geo_free import CHECKS, reserve
                reserve(self, CHECKS)
                return
            first = self._dense_first_points()
            # Refinement rounds usually add more points than the first round has: simulated bent discs went
            # from 97 to about 230, and users saw about an hour. Reserving the first round alone made the
            # time left grow from 20 minutes to 50 while the probes ran.
            gap, _, kept = self._dense_plan()
            if not self.refine_loo:
                points_per_first = DENSE_POINTS_PER_FIRST
            else:
                points_per_first = DVD_LOO_POINTS_PER_FIRST if kept == MAX_DENSE_POINTS // 4 else DENSE_LOO_POINTS_PER_FIRST
            points = min(MAX_DENSE_POINTS - kept, round(first * points_per_first))
            self._dense_points_reserved, self._dense_points_planned = points, first
            self.progress_dense_budget = self._dense_reads(points)
            self.progress_total += self.progress_dense_budget

    def _dense_reads(self, points):
        # Two reads per point, and an independent check between every k-th pair of neighbours: ceil((p - 1) / k).
        every = self._dense_plan()[1]
        return (2 * points + max(0, points + every - 2) // every) * self.reps

    def _extend_dense_progress(self, points):
        """Add reads only once the planned points pass what was reserved."""
        before = max(self._dense_points_reserved, self._dense_points_planned)
        self._dense_points_planned += points
        extra = self._dense_reads(max(before, self._dense_points_planned)) - self._dense_reads(before)
        self.progress_dense_budget += extra
        self.progress_total += extra

    def _dense_first_points(self):
        """How many radii the first round of dense probes plans, as dense_correction spaces them."""
        gap, _, kept = self._dense_plan()
        n = 0
        for a, z in self.ranges:
            lo, hi = (float(self._fit_radius(self._n_end(l))) for l in (a, z - self.block))
            n += max(2, math.ceil((hi - lo) / gap) + 1)
        return min(n, MAX_DENSE_POINTS - kept)

    def _dense_read(self, lba, label):
        # A command already in flight still returns normally. Check before
        # starting the next read, including when a block needs a settle retry.
        if time.monotonic() >= self._dense_deadline:
            raise _DenseDeadlineReached
        return self.tp._measure(lba, label)

    def _dense_refinement_mask(self, points):
        from .varpitch import refinement_mask

        if not self.refine_loo:
            return refinement_mask(points)
        # Keep all four neighbours on the same readable span as the omitted point.
        mask = np.zeros(len(points) - 1, dtype=bool)
        spans = np.array([-1 if (i := self._range_index(p['lba'])) is None else i for p in points])
        for i in range(len(self.ranges)):
            local = np.flatnonzero(spans == i)
            if len(local) >= 5:
                first, last = local[0], local[-1]
                mask[first:last] |= refinement_mask(points[first:last + 1], loo=True)
        return mask

    def _dense_edge_midpoints(self, pts, at_radius, probe_gap):
        """Halve the first and last interval of each readable span once. Leave-one-out refinement needs two
        neighbours on each side, so it never refines them, and repeat CV only scores the probed radii: on a
        steep inner bend (simulated I218, 100 us jitter) the smoothing spline swung 68 deg between the first two
        probes 0.7 mm apart while both probes fitted (2026-12-05)."""
        extra = set()
        for i in range(len(self.ranges)):
            local = [p for p in pts if self._range_index(p['lba']) == i]
            if len(local) < 2:
                continue
            for left, right in ((local[0], local[1]), (local[-2], local[-1])):
                if right['radius_mm'] - left['radius_mm'] > probe_gap * .6:
                    extra.add(at_radius((left['radius_mm'] + right['radius_mm']) / 2))
        return extra

    def _dense_queue(self, queue, slots, every, first_round, at_radius):
        """Fit pairs and their single-read checks into the remaining measurement slots.

        The queue is in reverse order. Preserve both ends of each readable span,
        distributing cuts over the as yet unread part of the first pass.
        """
        counts = [0] * len(self.ranges)
        for p in self.probes:
            counts[self._range_index(p['lba'])] += 1
        groups = [[] for _ in counts]
        for lba in reversed(queue):
            groups[self._range_index(lba)].append(lba)
            if not first_round:  # decide one refinement at a time
                break
        sizes = list(map(len, groups))

        def cost():
            return 2 * sum(sizes) + sum(math.ceil((n + k - 1) / every) for n, k in zip(counts, sizes))

        if cost() <= slots:
            return queue
        if not first_round:
            return []
        # Once the plan cannot fit, leave one pair in hand for fluctuations.
        while cost() > slots - 2:
            choices = [i for i, k in enumerate(sizes) if k > (1 if counts[i] else 2)]
            if not choices:
                break
            sizes[max(choices, key=lambda i: sizes[i] / len(groups[i]))] -= 1
        if cost() > slots:
            return []
        result = []
        for group, k in zip(groups, sizes):
            if k == len(group):
                result.extend(group)
                continue
            lo, hi = (float(self._fit_radius(self._n_end(l))) for l in (group[0], group[-1]))
            if k == 1:
                result.append(group[-1])
            else:
                result.extend(at_radius(r) for r in np.linspace(lo, hi, k))
        return sorted(set(result), reverse=True)

    def dense_correction(self):
        """Independent repeated, radius-spaced probes followed by local refinement."""
        from .varpitch import LOO_ERROR_DEG, MIN_CHOICE_CHECKS, MIN_PROBE_GAP_MM, repeated_spline, robust_choice
        from statistics import median
        from scipy.interpolate import BSpline
        start = time.monotonic()
        deadline = start + MAX_DENSE_SECONDS
        gap_mm, check_every, kept = self._dense_plan()
        # Keep part of the address budget for independent checks.
        max_repeated = MAX_DENSE_POINTS - kept
        limit = None
        durations = []
        reduced = unfinished = False
        starting_work = self.progress_probe_done
        self._reserve_dense_progress()
        adaptive = bool(self.free_state) or self.free_mode == 'on'
        if adaptive:
            self.correction_deadline = deadline
        if not adaptive:
            self.log('Track pitch varies: measuring extra points and choosing a smooth correction from repeat reads.')
        self.progress_stage = 'measuring angle correction'
        b = self.prior.bit_nm * 1e-6

        def measure(lba):
            nonlocal limit
            last_period = self.T
            self._dense_deadline = deadline
            before = time.monotonic()
            try:
                result = self._aligned(self._measure_retry(lba))
            except _DenseDeadlineReached:
                self.progress_current = 0
                self.T = last_period  # a settle retry may have cleared it
                limit = 'time'
                return None
            finally:
                self._dense_deadline = None
            durations.append(time.monotonic() - before)
            self.progress_probe_done += self.reps
            return result

        def at_radius(r):
            n = math.pi * ((r / b) ** 2 - self.u ** 2) / self.v
            step = self._n_end(self.ref + self.block) - self.n_ref
            return self._allowed(self.ref + round((n - self.n_ref) / step) * self.block)
        if adaptive:
            from . import geo_free
            if geo_free.attempt(self, measure, start, deadline, durations):
                return
            if not self.free_state and self.media != 'bd' and len(self.targets) >= 6:
                self.free_state = dict(full=True, screen=[], first=None, refine_loo=self.refine_loo)
            self.free_summary = dict(decision='full', reason='bd' if self.media == 'bd' else 'insufficient_evidence')
            self.log('More measurements are needed to check this disc. Measuring the full range.')
            geo_free.reserve(self, self._dense_reads(self._dense_first_points()) // self.reps)
        pending = set()
        for a, z in self.ranges:
            lo, hi = (float(self._fit_radius(self._n_end(l))) for l in (a, z - self.block))
            pending.update(at_radius(r) for r in np.linspace(lo, hi, max(2, math.ceil((hi - lo) / gap_mm) + 1)))
        done = {p['lba'] for p in self.probes}
        if self._saved_fit:
            # Old checks must never become training data, even on a new grid.
            existing = sorted(done)
            done.update(m['lba'] for m in self.correction_checks)
            if self.free_state:
                done.update(m['lba'] for m in self.free_state['screen'])
            max_repeated = min(MAX_DENSE_POINTS, max_repeated + len(self.correction_checks))
            for left, right in zip(existing, existing[1:]):
                if self._fit_radius(self._n_end(right)) - self._fit_radius(self._n_end(left)) <= gap_mm * 1.1:
                    pending = {l for l in pending if not left < l < right}
            total = len(self.probes) + len(pending - done)
            spent = (2 * len(self.probes) + len(self.correction_checks)) * self.reps
            remaining = max(0, self._dense_reads(total) - spent)
            self.progress_total += remaining - self.progress_dense_budget
            self.progress_dense_budget = remaining
        pts = []
        for cycle in range(5):
            queue = sorted(pending - done, reverse=True)
            while queue:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    limit = 'time'
                    break
                if len(done) >= max_repeated:
                    limit = 'points'
                    break
                if not self._saved_fit and len(durations) >= 4 and self.media in ('cd', 'dvd'):
                    seconds = median(durations[-5:])
                    if seconds > 0:
                        shorter = self._dense_queue(queue, int(remaining / seconds), check_every, cycle == 0, at_radius)
                        if not shorter:
                            reduced = True
                            break
                        reduced |= len(shorter) < len(queue)
                        queue = shorter
                lba = queue.pop()
                done.add(lba)
                pair = []
                for repeat in range(2):
                    if time.monotonic() >= deadline:
                        limit = 'time'
                        break
                    m = measure(lba)
                    if limit == 'time':
                        break
                    if m is None:
                        self.probe_failures.append({'lba': lba, 'repeat': repeat, 'reason': 'no stable measurement'})
                        continue
                    pred = math.degrees(self._predict(m['n']))
                    y = m['phase_deg'] + 360 * round((pred - m['phase_deg']) / 360)
                    if abs(y - pred) > TURN_ABORT_DEG:
                        self.completion_status = 'unwrap_ambiguous'
                        raise RuntimeError('dense probe has ambiguous whole-turn count; correction not written')
                    base = math.degrees(theta(m['n'], self.u, self.v) - theta(self.n_ref, self.u, self.v) + self.c)
                    pair.append(dict(m, unwrapped_deg=y, phi_deg=base - y))
                if len(pair) == 2:
                    self.probes.append({'lba': lba, 'radius_mm': float(self._fit_radius(pair[0]['n'])),
                                        'first': pair[0], 'again': pair[1]})
                    if adaptive and self.checkpoint:
                        self.checkpoint.save(self)
            pts = sorted(self.probes, key=lambda p: p['radius_mm'])
            if self._saved_fit:
                break
            if cycle == 0:
                unfinished = bool(queue) and reduced
            pending = set()
            if queue or limit or len(pts) < 2:
                break
            for i in np.flatnonzero(self._dense_refinement_mask(pts)):
                left, right = pts[i:i + 2]
                gap = right['radius_mm'] - left['radius_mm']
                span = self._range_index(left['lba'])
                same_range = span is not None and span == self._range_index(right['lba'])
                if same_range and gap > MIN_PROBE_GAP_MM * 2:
                    pending.add(at_radius((left['radius_mm'] + right['radius_mm']) / 2))
            if self.media == 'dvd' and self.refine_loo:   # the other paths keep their earlier sampling
                pending |= self._dense_edge_midpoints(pts, at_radius, gap_mm)
            if not pending:
                break
            self._extend_dense_progress(min(len(pending - done), max(0, max_repeated - len(done))))
        if len(pts) < 8:
            self.completion_status = 'correction_incomplete'
            if self.free_mode == 'shadow':
                self.free_summary = dict(decision='full', estimated_reads_saved=0)
            self._finish_dense_progress(starting_work, limit, len(done), start)
            self.log('Too few repeated points for an angle correction; keep this as a partial measurement.')
            return
        spline, stats = repeated_spline([p['radius_mm'] for p in pts],
                                        [p['first']['phi_deg'] for p in pts],
                                        [p['again']['phi_deg'] for p in pts],
                                        [max(p['first']['sigma_deg'], p['again']['sigma_deg']) for p in pts])
        radii = np.array([p['radius_mm'] for p in pts])
        gaps = [[float(a), float(z)] for a, z in zip(radii, radii[1:]) if z - a > gap_mm * 1.1]
        curve = BSpline(spline['t'], spline['c'], spline['k'])
        stats.update(points=len(pts), elapsed_s=time.monotonic() - start, thin_intervals_mm=gaps,
                     largest_gap_mm=float(np.max(np.diff(radii))),
                     peak_to_peak_deg=float(np.ptp(curve(np.linspace(radii[0], radii[-1], 1000)))))
        # New radii are independent of spline fitting and of repeat CV. They test
        # interpolation, whereas a repeat at an existing radius only tests noise.
        # Each readable span gets its own checks, so a small island is not left to its neighbours' count.
        planned = {}
        for i in range(len(self.ranges)):
            local = [p['radius_mm'] for p in pts if self._range_index(p['lba']) == i]
            wanted = {at_radius((a + z) / 2) for a, z in zip(local[:-1:check_every], local[1::check_every])} - done
            if wanted:
                planned[i] = wanted
        previous = {m['lba'] for m in self.correction_checks}
        check_lbas = set().union(*planned.values(), previous)
        for lba in sorted(check_lbas - previous):
            if time.monotonic() >= deadline:
                limit = 'time'
                break
            if len(done) >= MAX_DENSE_POINTS:
                limit = 'points'
                break
            done.add(lba)
            m = measure(lba)
            if limit == 'time':
                done.discard(lba)   # the deadline stopped this check before its reads finished: not read
                break
            if m is None:
                self.probe_failures.append({'lba': lba, 'reason': 'independent check failed'})
                continue
            self.correction_checks.append(m)
            if adaptive and self.checkpoint:
                self.checkpoint.save(self)
        for m in self.correction_checks:
            r = float(self._fit_radius(m['n']))
            base = math.degrees(theta(m['n'], self.u, self.v) - theta(self.n_ref, self.u, self.v) + self.c)
            expected = base - float(curve(r))
            error = (m['phase_deg'] - expected + 180) % 360 - 180
            m.update(radius_mm=r, error_deg=error)
        # Probes that scatter more than their stated noise: let the checks choose a smoother curve (varpitch).
        # Otherwise nothing changes, byte for byte. A failure here must not lose the measurement: keep the current curve.
        try:
            choice = robust_choice(radii, [p['first']['phi_deg'] for p in pts], [p['again']['phi_deg'] for p in pts],
                                   [max(p['first']['sigma_deg'], p['again']['sigma_deg']) for p in pts], spline,
                                   [(m['radius_mm'], m['error_deg'], m['sigma_deg']) for m in self.correction_checks])
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as exc:
            self.log(f'Robust correction check failed ({exc}); kept the current curve.')
            choice = None
        if choice is not None:
            record = choice['record']
            if choice['spline'] is not spline:
                chosen = BSpline(choice['spline']['t'], choice['spline']['c'], choice['spline']['k'])
                for m in self.correction_checks:   # errors stay relative to the saved curve
                    at = m['radius_mm']
                    m['error_deg'] = (m['error_deg'] - float(curve(at)) + float(chosen(at)) + 180) % 360 - 180
                mean = np.array([(p['first']['phi_deg'] + p['again']['phi_deg']) / 2 for p in pts])
                record.update(current_residual_rms_deg=stats['residual_rms_deg'],
                              current_peak_to_peak_deg=stats['peak_to_peak_deg'])
                spline, curve = choice['spline'], chosen
                stats.update(residual_rms_deg=float(np.sqrt(np.mean((mean - curve(radii)) ** 2))),
                             residual_max_deg=float(np.max(abs(mean - curve(radii)))),
                             peak_to_peak_deg=float(np.ptp(curve(np.linspace(radii[0], radii[-1], 1000)))))
            stats['robust_choice'] = record
            self.log(f"Probe noise is above its stated {record['stated_sem_deg']:.3f} deg (neighbours "
                     f"{record['neighbour_sem_deg']:.3f}, repeats {record['repeat_sem_deg']:.3f}); "
                     + (f"kept the current curve: {record['reason']}." if 'reason' in record else
                        f"independent checks chose the {record['chosen']} curve."))
        errors = [m['error_deg'] for m in self.correction_checks]
        stats['independent_checks'] = len(errors)
        stats['independent_rms_deg'] = float(np.sqrt(np.mean(np.square(errors)))) if errors else None
        stats['independent_max_deg'] = max(map(abs, errors), default=None)
        stats['elapsed_s'] = time.monotonic() - start
        if limit:
            stats['probe_limit'] = limit
        checked = {self._range_index(m['lba']) for m in self.correction_checks}
        unread = len(check_lbas - done)   # planned checks that the time or address limit left out
        unchecked = [[float(self._fit_radius(self._n_end(a))), float(self._fit_radius(self._n_end(z - self.block)))]
                     for i, (a, z) in enumerate(self.ranges) if i in planned and i not in checked]
        stats.update(checks_planned=len(check_lbas), checks_not_read=unread, unchecked_spans_mm=unchecked)
        if self._saved_fit and previous:
            # New checks must not dilute a failed group. It can pass on a
            # better curve, but must meet the same RMS limit on its own.
            prior = self._saved_fit.get('correction_validation') or {}
            n = prior.get('failed_check_count', len(previous))
            old_rms = np.sqrt(np.mean(np.square(errors[:n])))
            if old_rms > max(.5, 2 * np.median([m['sigma_deg'] for m in self.correction_checks[:n]])):
                stats['failed_check_count'] = n
        # A shortened pass needs enough checks to compare curves. Reject gaps
        # wider than two nominal steps and bends that still need refinement:
        # omitting one point would move the local chord by over the LOO floor.
        sparse = False
        if reduced:
            sparse = len(errors) < MIN_CHOICE_CHECKS
            for i in range(len(self.ranges)):
                x = np.array([p['radius_mm'] for p in pts if self._range_index(p['lba']) == i])
                if len(x) < 2 or np.any(np.diff(x) > 2 * gap_mm + .002):
                    sparse = True
                    break
                y = curve(x)
                chord = y[:-2] + (y[2:] - y[:-2]) * np.diff(x)[:-1] / (x[2:] - x[:-2])
                if np.any(abs(y[1:-1] - chord) > LOO_ERROR_DEG):
                    sparse = True
                    break
        if (not errors or unread or unchecked or sparse or unfinished or 'failed_check_count' in stats
                or (self._saved_fit and limit and pending - done)
                or stats['independent_rms_deg'] > max(.5, 2 * np.median([m['sigma_deg'] for m in self.correction_checks]))):
            # A check the limits left out, or a span with no successful check, is not validation: the outer
            # radii could stay unchecked while the inner checks pass (stress test, 2026-12-05).
            self.completion_status = 'correction_unvalidated'
        self.correction = {'kind': 'angle-correction', 'spline': spline,
                           'radius_valid_mm': [float(radii[0]), float(radii[-1])],
                           'source': 'geo automatic repeated probes', 'geo_fit': {'u': self.u, 'v': self.v},
                           'meaning': 'picture phi(r), degrees counter-clockwise; track angle is base minus phi',
                           'validation': stats}
        self._finish_dense_progress(starting_work, limit, len(done), start)
        if self.free_mode == 'shadow':
            from .geo_free import shadow
            self.free_summary = shadow(self)
        elif adaptive:
            geo_free.check_sharp(self, curve)
        self.log(f"Angle correction: {len(pts)} repeated points, rms {stats['residual_rms_deg']:.3f} deg, "
                 f"max {stats['residual_max_deg']:.3f} deg; repeat CV {stats['repeat_cv_rms_deg']:.3f} deg, "
                 f"{stats['elapsed_s']:.1f} s. Thin intervals: {gaps}")

    def _finish_dense_progress(self, starting_work, limit, points, start):
        self.correction_deadline = None
        self.progress_total -= self.progress_dense_budget - (self.progress_probe_done - starting_work)
        self.progress_dense_budget = 0
        self._dense_points_reserved = self._dense_points_planned = 0
        if limit:
            elapsed = time.monotonic() - start
            if limit == 'time':
                self.log(f'Angle correction reached its time limit after {points} points and {elapsed:.1f} s. '
                         'Kept the available measurements.')
            else:
                self.log(f'Angle correction reached its point limit after {points} points and {elapsed:.1f} s. '
                         'Kept the available measurements.')

    def sentinels_first(self) -> None:
        """Before the ladder: read the raw phase of three far-apart points (near the inner end, a quarter of
        the way and near the outer end of the range); check_state reads them again at the end. Comparing a
        point with itself needs no whole-turn count, so they can be far from the reference from the start.
        The reference is re-read in every block, so a change in timing common to all reads cancels; what
        moves a point is a change that depends on where the head is. Such a change during the run bends
        the geometry and the fit can't show it: three noisy GH70N runs of one disc fitted tidily yet sat
        0.5-0.8 deg from a clean run (evidence/geo/gh70n-20261107). These points are not fitted."""
        lo = min(a for a, _ in self.ranges)
        hi = max(b for _, b in self.ranges)
        self.sentinels = []
        planned = []
        for f in (0.03, 0.25, 0.97):
            lba = self._allowed(int(lo + f * (hi - lo)))
            if lba is None or abs(lba - self.ref) < self.spacing:
                continue
            planned.append(lba)
        cost = SENTINEL_REPS * self.reps
        self.progress_total += 2 * len(planned) * cost
        self.progress_stage = "reading check points"
        for lba in planned:
            if any(abs(lba - s["lba"]) < self.spacing for s in self.sentinels):
                self.progress_total -= 2 * cost
                continue
            m = self._measure_retry(lba, cost)
            self.progress_checks_done += cost
            if m is not None:
                self.sentinels.append(m)
            else:
                # Only successfully read check points will be read again.
                self.progress_total -= cost
        if self.sentinels:
            self.log("Check points read: " + ", ".join(f"{self._radius(s['lba']):.1f} mm" for s in self.sentinels)
                     + " (read again at the end)")

    def check_state(self, reps=None, *, align=False) -> None:
        b = self.prior.bit_nm * 1e-6
        sem = lambda x: x.get("sem_deg") if x.get("sem_deg") is not None else x["sigma_deg"]
        self.log("Reading the check points again, to see that the drive stayed in one state...")
        self.progress_stage = "reading check points again"
        if align:
            # A reload can rotate all phases together. Estimate one rotation,
            # unwrapping about the first anchor even at the +/-180 boundary.
            reads = [self._measure_retry(s['lba'], reps) for s in self.sentinels]
            if all(reads):
                delta = [m['phase_deg'] - s['phase_deg'] for s, m in zip(self.sentinels, reads)]
                weights = [1 / max(1e-6, sem(s)**2 + sem(m)**2) for s, m in zip(self.sentinels, reads)]
                self._phase_shift = delta[0] + float(np.average((np.array(delta) - delta[0] + 180) % 360 - 180,
                                                               weights=weights))
        out = []
        for s in self.sentinels:
            e = {"lba": s["lba"], "radius_mm": round(b * math.sqrt(self.u ** 2 + self.v * s["n"] / math.pi), 2),
                 "phase_first_deg": s["phase_deg"], "phase_again_deg": None, "period_first_ms": s["period_ms"]}
            count = reps or SENTINEL_REPS * self.reps
            m = self._aligned(reads[len(out)] if align else self._measure_retry(s["lba"], count))
            self.progress_checks_done += count
            if m is not None:
                e.update(phase_again_deg=m["phase_deg"],
                         change_deg=round((m["phase_deg"] - s["phase_deg"] + 180.0) % 360.0 - 180.0, 3),
                         sigma_deg=round(math.hypot(sem(s), sem(m)), 3), period_again_ms=m["period_ms"])
                self.log(f"  {e['radius_mm']:.1f} mm: moved {e['change_deg']:+.3f} deg (+/- {e['sigma_deg']:.3f})")
            else:
                self.log(f"  {e['radius_mm']:.1f} mm: no stable measurement this time")
            out.append(e)
        done = [e for e in out if e["phase_again_deg"] is not None]
        # The points together: a shift they share (seen against the reference) is a change too, and
        # their weighted mean shows it with less noise than any one of them.
        w = [1 / max(e["sigma_deg"], 1e-3) ** 2 for e in done]
        mean = sum(wi * e["change_deg"] for wi, e in zip(w, done)) / sum(w) if done else None
        mean_sigma = 1 / math.sqrt(sum(w)) if done else None
        if len(done) < 2:
            verdict = "unmeasured"
        elif any(abs(e["change_deg"]) > max(STATE_TOL_DEG, STATE_SIGMAS * e["sigma_deg"]) for e in done)                 or abs(mean) > max(STATE_TOL_DEG, STATE_SIGMAS * mean_sigma):
            verdict = "changed"
        elif all(abs(e["change_deg"]) <= STATE_TOL_DEG and e["sigma_deg"] <= STATE_TOL_DEG for e in done):
            verdict = "steady"
        else:
            verdict = "inconclusive"     # too noisy to tell a change of STATE_TOL_DEG
        self.state = {"verdict": verdict, "tolerance_deg": STATE_TOL_DEG, "sigmas": STATE_SIGMAS, "points": out,
                      "mean_change_deg": None if mean is None else round(mean, 3),
                      "mean_sigma_deg": None if mean_sigma is None else round(mean_sigma, 3)}

    def result(self) -> dict:
        if self._saved_fit:
            rep = dict(self._saved_fit, coverage=self.coverage(), completion_status=self.completion_status,
                       state_check=self.state, period_ms=self.T * 1e3 if self.T else None,
                       elapsed_s=time.monotonic() - self.started)
            if self.correction:
                rep.update(correction_validation=self.correction['validation'], correction_file='correction.json')
            else:
                rep.pop('correction_file', None)
                rep.pop('correction_validation', None)
            return rep
        rep = _report(self.u, self.v, self.cov, (self.u, self.v), self.prior, None)
        if self.media == 'dvd' and self.completion_sectors:
            rep['completion_sectors'] = self.completion_sectors
            rep['fit_prior'] = dict(r0_mm=self.prior.r0_mm, pitch_um=self.prior.pitch_um,
                                    sigma_u=self.sig_u / self.u0, sigma_v=self.sig_v / self.v0)
            if getattr(self, 'completion_source', None):
                rep['completion_source'] = self.completion_source
        if self.media == "cd":
            from . import cd
            b = self.prior.bit_nm * 1e-6
            rep["media"] = "cd"
            rep["sector_bits"] = cd.SECTOR_BITS
            if self.audio:
                sectors = self.tp.last_lba + 1
                rep["track"] = "audio"
                rep["origin"] = ("DiscImageStudio audio stream: sector k ends at byte 2352 (k + 1), 24.5 channel "
                                 "bits per byte; the read completes read_offset_bytes before that end")
                rep["read_offset_bytes"] = self.read_offset_bytes
                rep["read_offset_note"] = ("a property of the reading drive (HP BU20N 0, PLDS DU-8A5LH -603); "
                                           "timing cannot see it, so check it once per drive with a burned straight line")
                rep["sectors"] = sectors
            else:
                rep["read_tail_frames"] = cd.READ_TAIL_FRAMES
                rep["read_completion_model_measured"] = False
            lo_n = max(0.0, math.pi * ((25.0 / b) ** 2 - self.u ** 2) / self.v)
            hi_n = math.pi * ((58.0 / b) ** 2 - self.u ** 2) / self.v
            du0, dv0 = _dtheta(lo_n, self.u, self.v)
            du1, dv1 = _dtheta(hi_n, self.u, self.v)
            g = np.array([du1 - du0, dv1 - dv0])
            rep["angle_span_mm"] = [25.0, 58.0]
            rep["angle_sigma_deg"] = math.degrees(math.sqrt(float(g @ self.cov[:2, :2] @ g)))
            nn = np.linspace(lo_n, hi_n, 400)
            rep["nominal_error_deg"] = float(np.ptp(np.degrees(
                theta(nn, self.u, self.v) - theta(nn, self.u0, self.v0))))
            if self.audio:
                rep["dis_equivalent"] = {
                    "bit_nm": self.prior.bit_nm, "sectors": sectors, "inner_radius_mm": self.u * b,
                    "outer_radius_mm": b * math.sqrt(self.u ** 2 + self.v * sectors * cd.SECTOR_BITS / math.pi),
                    "note": "DiscImageStudio CD geometry (constant pitch) of this disc for this sector count, "
                            "as burned and read; right as far as read_offset_bytes is right for this drive"}
            else:
                rep["dis_equivalent"] = {
                    "bit_nm": self.prior.bit_nm, "inner_radius_mm": self.u * b,
                    "outer_radius_mm_for_total_sectors": {
                        str(cd.CAPACITY): b * math.sqrt(self.u ** 2 + self.v * cd.CAPACITY * cd.SECTOR_BITS / math.pi)},
                    "note": "CD forward CIRC reference origin, hardware origin unmeasured; not a DVD preset"}
        if self.media == "bd":
            b = self.prior.bit_nm * 1e-6
            rep["media"] = "bd"
            rep["sector_bits"] = BD_SECTOR_BITS
            rep["block_sectors"] = BD_SECTOR_PER_UNIT
            rep["rungs"] = len(self.targets)
            rep["dis_equivalent"] = {
                "bit_nm": self.prior.bit_nm,
                "inner_radius_mm": self.u * b,
                "pitch_um_estimate": self.v * b * 1e3,
                "outer_radius_mm_for_total_sectors": {
                    str(self.tp.last_lba + 1):
                        b * math.sqrt(self.u ** 2 + self.v * (self.tp.last_lba + 1) * BD_SECTOR_BITS / math.pi)},
                "note": "angular measurement of a disc the drive reads at a constant angular velocity: "
                        "inner radius and pitch come from one fit, and the pitch is only as good as "
                        "the prior it was pulled towards"}
        n_meas = [t["n"] for t in self.targets] + [self.n_ref]
        lo, hi = min(n_meas), max(n_meas)
        du_lo, dv_lo = _dtheta(lo, self.u, self.v)
        du_hi, dv_hi = _dtheta(hi, self.u, self.v)
        g = np.array([du_hi - du_lo, dv_hi - dv_lo])
        b_mm = self.prior.bit_nm * 1e-6
        r_of = lambda n: b_mm * math.sqrt(self.u ** 2 + self.v * n / math.pi)
        rep["measured_span_mm"] = [round(r_of(lo), 3), round(r_of(hi), 3)]
        if self.skip_mm:
            rep['skipped_mm'] = self.skip_mm
        radii = sorted(r_of(n) for n in n_meas)
        gap = max(zip(radii, radii[1:]), key=lambda p: p[1] - p[0]) if len(radii) > 1 else (radii[0], radii[0])
        rep["largest_gap_mm"] = [round(gap[0], 2), round(gap[1], 2)]
        if self.state is not None:
            rep["state_check"] = self.state
        rep["angle_sigma_measured_span_deg"] = math.degrees(math.sqrt(float(g @ self.cov[:2, :2] @ g)))
        if hasattr(self, "completion_status"):
            rep["completion_status"] = self.completion_status
            rep["failed_candidates"] = self.failed_candidates
        du_0, dv_0 = _dtheta(0.0, self.u, self.v)
        # The end of the last sector in this medium's own channel bits (a DVD or CD counted in Blu-ray
        # sectors put this figure 9 % and 32 % too high; the 6pro audit of 1f7f92e).
        du_t, dv_t = _dtheta(self._n_end(self.tp.last_lba), self.u, self.v)
        g_full = np.array([du_t - du_0, dv_t - dv_0])
        rep["angle_sigma_full_disc_deg"] = math.degrees(math.sqrt(float(g_full @ self.cov[:2, :2] @ g_full)))
        rep["c_deg"] = math.degrees(self.c)
        rep["chi2_per_dof"] = self.chi2_dof
        rep["residual_rms_deg"] = float(np.sqrt(np.mean([t["residual_deg"] ** 2 for t in self.targets])))
        rep["period_ms"] = self.T * 1e3 if self.T else None  # None if a run stopped while resettling
        rep["reference_lba"] = self.ref
        rep['elapsed_s'] = time.monotonic() - self.started if hasattr(self, 'started') else None
        # Offline completion refits have accepted targets but no probed ranges.
        # Do not invent coverage; callers updating a saved fit keep its coverage.
        if hasattr(self, 'ranges'):
            rep['coverage'] = self.coverage()
        rep['covariance_uv'] = self.cov[:2, :2].tolist()
        if self.bend is not None:
            rep['varying_pitch'] = True
        if self.correction is not None:
            rep['correction_file'] = 'correction.json'
            rep['correction_validation'] = self.correction['validation']
        return rep

    def coverage(self):
        """Measured islands and holes, not a claim that all intervening radii were checked."""
        good = sorted({self.ref} | {t['lba'] for t in self.targets} | {p['lba'] for p in self.probes})
        if self._saved_fit:
            good = sorted(set(good).union(self._saved_fit['coverage']['measured_lbas']))
        failed = sorted(set(getattr(self, 'failed_candidates', [])) |
                        {p['lba'] for p in self.probe_failures} | self.pending_identity_lbas)
        # Failed candidates partition readable islands, even when both outer edges succeeded.
        islands = []
        for a, z in self.ranges:
            local = [x for x in good if a <= x < z]
            group = []
            for x in local:
                if group and any(group[-1] < f < x for f in failed):
                    islands.append(group)
                    group = []
                group.append(x)
            if group:
                islands.append(group)
        radius = lambda l: float(self._fit_radius(self._n_end(l)))
        intervals = [[radius(g[0]), radius(g[-1])] for g in islands]
        gaps = [[radius(a), radius(z)] for a, z in zip(good, good[1:])]
        return dict(measured_intervals_mm=intervals, measured_lbas=good,
                    **({'skipped_intervals_mm': [[radius(a - self.block), radius(z)] for a, z in self.skipped_lbas]}
                       if self.skipped_lbas else {}),
                    **({'identity_intervals_mm': [[radius(a - self.block), radius(z)] for a, z in identity]}
                       if (identity := self._identity_gaps()) else {}),
                    failed=[{'lba': x, 'reason': 'no stable measurement'} for x in failed],
                    requested_intervals_mm=[[radius(a), radius(z - self.block)] for a, z in self.ranges],
                    edge_margins_mm=[radius(good[0]) - radius(min(a for a, z in self.ranges)),
                                     radius(max(z - self.block for a, z in self.ranges)) - radius(good[-1])],
                    largest_unsampled_gap_mm=max((z - a for a, z in gaps), default=0.),
                    gaps_mm=gaps, model_bias='not bounded between samples; smoothness assumed',
                    covariance='conditional on constant pitch; excludes model bias',
                    prediction_checks=self.prediction_checks,
                    independent_check_lbas=[p['lba'] for p in self.correction_checks],
                    readable_end_mm=self._readable_end_mm())

    def _identity_gaps(self):
        """Gaps between ranges left only by the guard around a disc identity slot that holds a record.

        Every guard is at least 3000 sectors a side: a tenth of a millimetre on a DVD, but about 0.3 mm on
        a CD, where the slots at a third and two thirds left holes of 0.6 mm and 0.5 mm. No reading can
        go into them, so every CD or DVD measurement disc burned with an identity record stopped as
        coverage_incomplete (a user's CD-RW, 2026-12-08). Like a skipped band, such a gap counts as
        covered only when readings were taken at both of its edges (coverage.drawable_intervals)."""
        tp = getattr(self, 'tp', None)
        copies = ((getattr(tp, 'summary', None) or {}).get('disc_identity') or {}).get('copies') or []
        # A slot with no record is read through instead (_free_empty_slots), as before.
        slots = [s for s in getattr(tp, 'reserved_lba', None) or []
                 if any(s[0] <= c.get('lba', -1) < s[1] and c.get('status') != 'missing' for c in copies)]
        if not slots:
            return []
        from .reserved import exclude_ranges
        guard = max(3000, tp.sectors + self.block + self.completion_sectors)   # as timing.safe_ranges
        ranges = sorted(self.ranges)
        gaps = []
        for (_, start), (end, _) in zip(ranges, ranges[1:]):
            inside = [s for s in slots if start <= s[0] and s[1] <= end]
            # Nothing but the slots' own guards may lie in the gap: not a skipped band, a label or
            # non-random data. Ranges are block-aligned and drop pieces of 64 sectors or less.
            left = exclude_ranges([(start, end)], inside, self.block, guard)
            if (inside and sum(z - a for a, z in left) <= 64 + self.block
                    and not any(a < end and start < z for a, z in self.skipped_lbas)):
                gaps.append((start, end))
        return gaps

    def _readable_end_mm(self):
        """Radius of the outermost sector this disc lets the ladder read: the recorded end, less guards."""
        whole = [(0, self.tp.last_lba + 1)]
        safe = getattr(self.tp, 'safe_ranges', None)       # stand-in probes without reserved areas lack it
        ends = [z for a, z in (safe(whole, self.completion_sectors) if safe else whole) if z - a > 64]
        return float(self._fit_radius(self._n_end(max(ends) - self.block))) if ends else None

    def output_summary(self, fit, stopped):
        source = self.tp.summary
        extra = {}
        if self.free_summary:
            extra['geo_free'] = self.free_summary
        if self.free_state and (stopped or self.completion_status == 'correction_unvalidated'):
            extra['free_resume'] = dict(free_state=self.free_state, targets=self.targets, points=self.probes,
                                        failed=self.probe_failures, independent_checks=self.correction_checks)
        return {"fit": fit, "cache": source.get("cache"),
                "setup": source.get("setup"), "identity": source.get("identity"),
                "set_cd_speed": source.get("set_cd_speed"),
                **geo_speed.annotations(self.tp, self.media, period_ms=(fit or {}).get("period_ms")),
                "rotation_check": source.get("rotation_check"),
                "args": source.get("args"),
                **{k: source[k] for k in ('random_label', 'disc_identity', 'reserved_lba') if k in source},
                **({"simulated": True} if source.get("simulated") else {}),
                **({"stopped": stopped} if stopped else {}), **extra}


def retryable_read_stop(reason):
    text = reason.lower()
    return any(cause in text for cause in ('medium error', 'spindle speed never settled',
                                           'spindle unsteady or reads failing'))


def resume_supported(summary, media):
    fit = summary.get('fit') or {}
    checkpoint = summary.get('checkpoint')
    stopped = summary.get('stopped')
    status = fit.get('completion_status', 'target_reached')
    dense = (status == 'correction_unvalidated' and fit.get('varying_pitch') and fit.get('correction_file')
             and (fit.get('coverage') or {}).get('measured_lbas'))
    if summary.get('free_resume'):
        resumable = status in ('interrupted', 'correction_unvalidated')
    elif checkpoint:
        resumable = bool(checkpoint.get('targets'))
    elif stopped:
        resumable = status == 'interrupted' and retryable_read_stop(stopped)
    else:
        resumable = bool(dense) or status in ('target_reached', 'coverage_incomplete', 'partial_readable')
    return (resumable and (summary.get('free_resume') or
                           (not fit.get('skipped_mm') and not (summary.get('args') or {}).get('skip_mm')))
            and media in ('dvd', 'cd') and fit.get('media', 'dvd') == media
            and (checkpoint or dense or summary.get('free_resume') or not (fit.get('varying_pitch') or fit.get('correction_file')))
            and (fit.get('state_check') or {}).get('verdict') != 'changed'
            and all(isinstance(fit.get(k), (int, float)) and math.isfinite(fit[k])
                    for k in ('u', 'v', 'c_deg', 'period_ms', 'reference_lba'))
            and fit['period_ms'] > 0)


def resume_source(path, media):
    """Read an existing angle ladder without modifying any of its artifacts."""
    source = geo_checkpoint.source_path(path)
    summary = json.loads(source.read_text(encoding='utf-8'))
    if not resume_supported(summary, media):
        raise ValueError('this geometry cannot be continued; check rotation and measure the disc again')
    summary.pop('_saved_probes', None)
    if summary.get('free_resume'):
        from .geo_free import restore
        return restore(summary)
    if summary.get('checkpoint'):
        return summary, [{**t, 'lba': int(t['lba'])} for t in summary['checkpoint']['targets']]
    if summary['fit'].get('completion_status') == 'correction_unvalidated':
        saved = json.loads(source.with_name('probes.json').read_text(encoding='utf-8'))
        stats = summary['fit'].get('correction_validation') or {}
        try:
            points, checks = saved['points'], saved['independent_checks']
            saved.setdefault('failed', [])
            addresses = {p['lba'] for p in points + checks}
            if (len(points) < 8 or len(addresses) != len(points) + len(checks)
                    or len(points) != stats.get('points', len(points))
                    or ('failed_check_count' in stats and not 0 < stats['failed_check_count'] <= len(checks))
                    or len(checks) != stats.get('independent_checks', len(checks))):
                raise ValueError
            for p in points:
                if not math.isfinite(p['radius_mm']):
                    raise ValueError
                for m in (p['first'], p['again']):
                    if m['lba'] != p['lba'] or not math.isfinite(m['phi_deg']):
                        raise ValueError
            for m in checks + [p[k] for p in points for k in ('first', 'again')]:
                if (not isinstance(m['lba'], int) or m['sigma_deg'] <= 0 or
                        not all(math.isfinite(m[k]) for k in ('n', 'phase_deg', 'sigma_deg', 'period_ms'))):
                    raise ValueError
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ValueError('The saved angle measurements are incomplete or invalid.') from None
        summary['_saved_probes'] = saved
        if not source.with_name('targets.csv').exists():
            return summary, []
    targets = []
    with (source.parent / 'targets.csv').open(encoding='utf-8') as stream:
        for row in csv.DictReader(stream):
            keys = ('phase_deg', 'sigma_deg', 'std_deg', 'predicted_deg', 'unwrapped_deg', 'period_ms')
            target = {k: float(row[k]) for k in keys}
            if not all(map(math.isfinite, target.values())) or target['sigma_deg'] <= 0:
                raise ValueError('invalid saved geometry target')
            phase = target['phase_deg']
            target.update(lba=int(row['lba']), used=int(row['used']),
                          unwrapped_deg=phase + 360 * round((target['unwrapped_deg'] - phase) / 360))
            targets.append(target)
    if not targets and summary.get('_saved_probes'):
        return summary, []
    if len(targets) < 6:
        raise ValueError('too few saved targets to continue geometry')
    if summary.get('stopped'):
        # Recover the interrupted target from the existing trace without changing
        # the original run's artifacts. The fit still rechecks its saved anchors.
        last_target = None
        try:
            with (source.parent / 'events.csv').open(encoding='utf-8') as stream:
                for row in csv.DictReader(stream):
                    if row.get('label') == 'target':
                        last_target = int(row['lba'])
        except (OSError, ValueError, KeyError):
            pass
        fit = summary['fit']
        if last_target is not None and last_target not in {t['lba'] for t in targets}:
            fit['failed_candidates'] = list(dict.fromkeys([last_target, *(fit.get('failed_candidates') or [])]))
    return summary, targets


def write_outputs(ladder: Ladder, out_dir: str, stopped: str | None = None) -> None:
    """Publish the summary after the measurement files have been committed."""
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    writer = ladder.checkpoint or geo_checkpoint.Checkpoint(folder)
    geo_checkpoint.write_targets(folder / 'targets.csv', ladder.targets)
    res = ladder.result()
    if ladder.correction is not None:
        geo_checkpoint.write_json(folder / 'correction.json', ladder.correction)
        geo_checkpoint.write_json(folder / 'probes.json', {
            'points': ladder.probes, 'failed': ladder.probe_failures,
            'independent_checks': ladder.correction_checks,
            **({'selection_checks': ladder.free_state['screen']} if ladder.free_state and ladder.free_state['screen'] else {})})
    if stopped:
        res['completion_status'] = ('unwrap_ambiguous' if 'whole-turn' in stopped else 'interrupted')
    writer.write_events(ladder.tp)
    geo_checkpoint.write_json(folder / 'summary.json', ladder.output_summary(res, stopped))
    writer.finish()
    ui.result_event("geo", out_dir, stopped)
