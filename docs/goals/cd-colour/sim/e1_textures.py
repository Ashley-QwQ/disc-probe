"""E1: what single CD-DA textures can show, next to DVD textures, under one calibrated model.

For each texture: colour vs along-track delta (delta_r = 0, flash LED, paper white Y = 1, background 0.049),
for three merging-bit strategies (the burner's choice is unknown) and two parity regimes:
  uniform   the texture fills >= 2x109 frames, so CIRC parity is constant (a large flat area)
  pictured  4 frames of texture, then 4 frames of random bytes, repeating (a 0.65 mm pixel next to others);
            parity is then effectively random; the PSD is taken over the texture's own frames only.
Outputs out/e1.json and prints a summary table.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import cdda
import optics as o

HERE = Path(__file__).resolve().parent
DELTAS = np.round(np.arange(0.04, 0.9001, 0.0025), 4)
G = json.loads((HERE / "out" / "calibration.json").read_text())["G"]

CD_SPECS = {
    "0D": "DIS level 0 (black)", "10": "DIS 4-level", "63": "DIS 4-level", "AA": "DIS level 255 (white)",
    "B2": "atlas CD3 short", "84C1E4C1": "atlas CD3 short", "8994": "atlas CD3 mid", "1707": "atlas CD3 long",
    "42B5": "atlas CD3 two-line", "12B2ADA9": "atlas CD3 two-line", "F7B7": "atlas CD3 dark",
    "RND": "random bytes",
}
DVD_SPECS = ["92", "A5", "B9", "83", "66", "FFB2"]


def cd_psd(spec, strategy, regime, frames=392, seed=0):
    rng = np.random.default_rng(seed)
    if spec == "RND":
        fn = lambda n: rng.integers(0, 256, (n, 24), dtype=np.uint8)
    else:
        base = lambda n: cdda.repeat_design(spec, n)
        if regime == "uniform":
            fn = base
        else:
            def fn(n):
                d = base(n)
                mask = (np.arange(n) // 4) % 2 == 1
                d[mask] = rng.integers(0, 256, (mask.sum(), 24), dtype=np.uint8)
                return d
    f2 = cdda.steady_f2(fn, frames)
    lv = cdda.efm_levels(f2, strategy, seed)
    if regime == "uniform" or spec == "RND":
        return o.psd(lv, "cd")
    # texture frames only: windows of 4 frames (0..3 of every 8), average PSD
    win = 4 * cdda.FRAME_BITS
    acc, f = None, None
    for start in range(0, frames, 8):
        seg = lv[start * cdda.FRAME_BITS:start * cdda.FRAME_BITS + win]
        if len(seg) < win:
            break
        f, p = o.psd(seg, "cd")
        acc = p if acc is None else acc + p
    return f, acc / (frames // 8)


def summarise(xyz, labv):
    C = np.hypot(labv[:, 1], labv[:, 2])
    i = int(C.argmax())
    Y = xyz[:, 1]
    j = int(Y.argmax())
    h = np.degrees(np.arctan2(labv[:, 2], labv[:, 1])) % 360
    # hue sweep: degrees of hue per 0.01 delta around the chroma peak (camera colour changes with ~0.035/deg)
    lo, hi = max(i - 4, 0), min(i + 4, len(DELTAS) - 1)
    dh = (h[hi] - h[lo] + 180) % 360 - 180
    sweep = abs(dh) / (DELTAS[hi] - DELTAS[lo]) * 0.01
    bright = DELTAS[Y > o.BG + 0.5 * (Y.max() - o.BG)]
    return dict(Cmax=float(C[i]), delta_at_Cmax=float(DELTAS[i]), Y_at_Cmax=float(Y[i]), L_at_Cmax=float(labv[i, 0]),
                hue_at_Cmax=float(h[i]), Ymax=float(Y.max()), delta_at_Ymax=float(DELTAS[j]),
                hue_sweep_deg_per_0p01=float(sweep),
                bright_delta_range=[float(bright.min()), float(bright.max())] if len(bright) else None)


def run_cd(args):
    spec, strategy, regime = args
    f, p = cd_psd(spec, strategy, regime)
    xyz, labv = o.colour((f, p), DELTAS, "cd", gain=G)
    # leave the curve out of JSON except for a coarse copy (every 4th delta)
    return dict(media="cd", spec=spec, strategy=strategy, regime=regime, **summarise(xyz, labv),
                curve=dict(delta=DELTAS[::4].tolist(), xyz=np.round(xyz[::4], 5).tolist()))


def run_dvd(spec):
    acc = None
    for lv in o.dvd_levels(spec):
        f, p = o.psd(lv, "dvd")
        acc = p if acc is None else acc + p
    xyz, labv = o.colour((f, acc / 3), DELTAS, "dvd", gain=G)
    return dict(media="dvd", spec=spec, strategy="dvd", regime="uniform", **summarise(xyz, labv),
                curve=dict(delta=DELTAS[::4].tolist(), xyz=np.round(xyz[::4], 5).tolist()))


def main():
    jobs = [(s, st, rg) for s in CD_SPECS for st in ("mindsv", "zero", "random") for rg in ("uniform", "pictured")
            if not (s == "RND" and rg == "pictured")]
    with ProcessPoolExecutor(10) as ex:
        cd = list(ex.map(run_cd, jobs))
        dvd = list(ex.map(run_dvd, DVD_SPECS))
    rows = dvd + cd
    (HERE / "out" / "e1.json").write_text(json.dumps(dict(G=G, deltas=[float(DELTAS[0]), float(DELTAS[-1])], rows=rows)))
    print(f"{'media':5} {'spec':10} {'merge':7} {'regime':9} {'Cmax':>6} {'d@C':>6} {'Y@C':>7} {'Ymax':>7} {'d@Y':>6} "
          f"{'hue':>5} {'sweep':>6}")
    for r in rows:
        print(f"{r['media']:5} {r['spec']:10} {r['strategy']:7} {r['regime']:9} {r['Cmax']:6.1f} {r['delta_at_Cmax']:6.3f} "
              f"{r['Y_at_Cmax']:7.4f} {r['Ymax']:7.4f} {r['delta_at_Ymax']:6.3f} {r['hue_at_Cmax']:5.0f} "
              f"{r['hue_sweep_deg_per_0p01']:6.1f}")


if __name__ == "__main__":
    main()
