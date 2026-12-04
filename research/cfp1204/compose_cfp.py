"""Compose the CFP-A test disc layers (research prototype; not burned, not merged).

One DVD, four places at r = 39 mm on the diagonals (12 o'clock is left to DP's orientation arrow), every picture
designed for the same rig with the disc turned so the picture sits at 12 o'clock (phone 300 mm, flash 47.9 mm
radially outward, centre delta 0.40); 18 mm squares so the diagonal corners stay inside r 26-52 mm:

   1:30  ROBUST  : adapt-aware line mixture, poses k in [1/1.1, 1.1] x eye 250/350/500 mm  (recommended)
   4:30  SINGLE  : adapt-aware line mixture at the single design pose            (sweet-spot optimum)
  10:30  LADDER  : DCS-style spatial ladder (30 wavelength rungs, R/G/B box bands) on synthesized lines
   7:30  PATCHES : 2 x 4 patches (4.5 mm) for veil / white brightness: D363 black, 3-line neutral white,
                        cast white (cone gain 1.5), cast white (2.0), ladder all-on white, single 10 cb line,
                        single 8 cb line, ROBUST white

Output: layers.npz in the T3 format (pool periods 6-22 cb, <= 8 lines + black per pixel) plus ladder layers
(per-pixel R/G/B band levels and design delta) for discprobe.synth.testdisc_cfp, and plan.json.

  python -X utf8 -B research/cfp1204/compose_cfp.py OUTDIR [--px 0.2] [--image portrait]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from cfp_model import brightest_white, dictionary, sample, srgb_to_xyz            # noqa: E402
from compare import DCS_SLOTS, dcs_materials, dcs_tone, solve_mats                         # noqa: E402
from handheld_sim import deltas                                                  # noqa: E402

BLACK = "D363A5A2A327B657EC626262A7A7E29F0E7032"
R_MM, D0, DIST, FLASH = 39.0, 0.40, 300.0, 47.9
BOX_MM = 18.0
DIAG = R_MM / math.sqrt(2)
MAX_LINES = 8          # robust needs >= 6 lines per pixel (4 kills it in simulation)


def rig(centre):
    """Eye and flash for a picture centred at `centre` (data-side mm) turned to the rig."""
    c = np.asarray(centre, float)
    t = np.array([-c[1], c[0]]) / np.linalg.norm(c)
    th = math.asin(D0 / 2)
    for _ in range(40):
        eye = np.r_[c, 0] + DIST * np.r_[t * math.sin(th), math.cos(th)]
        lamp = eye + np.r_[c / np.linalg.norm(c) * FLASH, 0]
        th += (D0 - deltas(c[None], eye, lamp)[0]) / 2
    return eye, lamp


def canvas(centre, size, px):
    n = int(round(size / px))
    s = (np.arange(n) + .5) * px - size / 2
    x, y = np.meshgrid(centre[0] + s, centre[1] - s)
    return n, np.c_[x.ravel(), y.ravel()], (centre[0] - size / 2, centre[1] + size / 2, px, n, n)


def pose_maps(xy, centre, robust):
    eye, lamp = rig(centre)
    c = np.r_[centre, 0]
    maps = []
    ks = np.exp(np.linspace(-math.log(1.1), math.log(1.1), 5)) if robust else [1.0]
    for dist in ((250., 350., 500.) if robust else (DIST,)):
        for k in ks:
            # scale the tilt (delta) by k and the distance by dist/DIST about the picture centre
            e = c + (eye - c) * dist / DIST
            l = c + (lamp - c) * dist / DIST
            d = np.abs(deltas(xy, e, l))
            maps.append(d * k)
    return np.array(maps)


def prune(W, keep=MAX_LINES):
    """Keep the `keep` largest line weights per pixel; rescale so the total area is unchanged."""
    out = np.zeros_like(W)
    top = np.argsort(-W, 1)[:, :keep]
    rows = np.arange(len(W))[:, None]
    out[rows, top] = W[rows, top]
    tot, kept = W.sum(1, keepdims=True), out.sum(1, keepdims=True)
    return out * np.divide(tot, kept, out=np.zeros_like(tot), where=kept > 0)


def to_t3(W, n):
    """(P, pool) weights -> idx/w (n, n, MAX_LINES + 1) with black (index = pool size) taking the rest."""
    pool = W.shape[1]
    idx = np.full((len(W), MAX_LINES + 1), -1, np.int16)
    w = np.zeros((len(W), MAX_LINES + 1), np.float32)
    order = np.argsort(-W, 1)[:, :MAX_LINES]
    for j in range(MAX_LINES):
        v = W[np.arange(len(W)), order[:, j]]
        live = v > 1e-4
        idx[live, j], w[live, j] = order[live, j], v[live]
    rest = np.clip(1 - w.sum(1), 0, 1)
    idx[:, MAX_LINES], w[:, MAX_LINES] = pool, rest
    # T3 treats a pixel whose first slot is empty as "no picture": an all-black pixel keeps black in slot 0.
    empty = idx[:, 0] < 0
    idx[empty, 0], w[empty, 0] = pool, rest[empty]
    idx[empty, MAX_LINES], w[empty, MAX_LINES] = -1, 0
    return idx.reshape(n, n, -1), w.reshape(n, n, -1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("--px", type=float, default=0.2)
    ap.add_argument("--image", default="portrait")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    per, resp = dictionary(6.0, 22.0, 64)          # T3-verified synthesized range
    from images import targets
    places = {"robust": (DIAG, DIAG), "single": (DIAG, -DIAG), "ladder": (-DIAG, DIAG), "patches": (-DIAG, -DIAG)}
    store = dict(periods_cb=per, background=np.array(BLACK))
    names, plan = [], dict(rig=dict(r_mm=R_MM, delta0=D0, eye_mm=DIST, flash_mm=FLASH, flash="radially outward"),
                           pictures={})
    n = int(round(BOX_MM / args.px))
    from PIL import Image
    import skimage.data as sd
    src = {"portrait": sd.astronaut()[30:290, 120:380], "coffee": sd.coffee()[:, 100:500]}[args.image]
    rgb = np.asarray(Image.fromarray(src).resize((n, n), Image.LANCZOS), float) / 255
    t = srgb_to_xyz(rgb.reshape(-1, 3))
    for name in ("robust", "single", "ladder"):
        centre = places[name]
        n, xy, cv = canvas(centre, BOX_MM, args.px)
        if name == "ladder":
            d0 = pose_maps(xy, centre, False)[0]
            mats = dcs_materials(d0)
            th = math.asin(D0 / 2)
            views = [d0] + [d0 * (2 * math.sin(th + s * math.radians(.5)) / D0) for s in (-1, 1)]
            white_y = float(np.median(sample(mats.sum(1), d0[:, None])[:, 0, 1]))
            _, S = solve_mats(dcs_tone(t, white_y), np.array(views), mats, [1, .125, .125], white_y, box=True, adapt_iters=0)
            store[f"{name}__bands"] = S.reshape(n, n, 3).astype(np.float32)
            store[f"{name}__d0"] = d0.reshape(n, n).astype(np.float32)
            store[f"{name}__canvas"] = np.array(cv, float)
        else:
            maps = pose_maps(xy, centre, name == "robust")
            mats = np.broadcast_to(resp[None], (len(t),) + resp.shape)
            _, W = solve_mats(t, maps, mats, np.ones(len(maps)), 0.08, adapt_iters=2, limit=1.5)
            # keep the four strongest lines per pixel and re-solve on that support (one component per track)
            top = np.sort(np.argsort(-W, 1)[:, :MAX_LINES], 1)
            _, W4 = solve_mats(t, maps, resp[top], np.ones(len(maps)), 0.08, adapt_iters=2, limit=1.5)
            Wp = np.zeros_like(W)
            np.put_along_axis(Wp, top, W4, 1)
            idx, w = to_t3(Wp, n)
            store[f"{name}__idx"], store[f"{name}__w"], store[f"{name}__canvas"] = idx, w, np.array(cv, float)
            plan["pictures"][name] = dict(lines_before_prune=float((W > 1e-4).sum(1).mean()),
                                          area_lost_to_prune=float(np.abs(W - Wp).sum(1).mean() / 2))
        names.append(name)
        plan["pictures"].setdefault(name, {}).update(centre_mm=list(centre), canvas=list(cv))
        print(name, "done", flush=True)
    # ---- patches: 2 x 4 grid of 4.5 mm squares at 9 o'clock, each designed at its own centre
    cx, cy = places["patches"]
    patch_specs = []
    for row, kinds in enumerate((("black", "white_n1", "white_c15", "white_c2"),
                                 ("ladder_white", "line_10cb", "line_8cb", "robust_white"))):
        for col, kind in enumerate(kinds):
            centre = (cx + (row - .5) * 5.5, cy + (1.5 - col) * 5.5)
            patch_specs.append((kind, centre))
    for kind, centre in patch_specs:
        name = f"patch_{kind}"
        pn, xy, cv = canvas(centre, 4.5, args.px)
        d0 = float(pose_maps(np.array([centre]), centre, False)[0, 0])
        W = np.zeros(len(per))
        if kind.startswith("white_"):
            Lv = {"n1": 1.0, "c15": 1.5, "c2": 2.0}[kind[6:]]
            W = brightest_white(resp, d0, Lv)[0]
        elif kind.startswith("line_"):
            W[np.argmin(np.abs(per - float(kind[5:-2])))] = 1.0
        elif kind == "robust_white":
            maps = pose_maps(np.array([centre]), centre, True)
            W = solve_mats(np.array([[.95047, 1, 1.08883]]), maps, resp[None], np.ones(len(maps)), 0.08,
                           adapt_iters=2)[1][0]
        if kind == "ladder_white":
            store[f"{name}__bands"] = np.ones((pn, pn, 3), np.float32)
            store[f"{name}__d0"] = np.full((pn, pn), d0, np.float32)
            store[f"{name}__canvas"] = np.array(cv, float)
        else:
            idx, w = to_t3(np.repeat(prune(W[None]), pn * pn, 0), pn)
            store[f"{name}__idx"], store[f"{name}__w"], store[f"{name}__canvas"] = idx, w, np.array(cv, float)
        names.append(name)
        plan["pictures"][name] = dict(centre_mm=list(centre), delta0=d0, canvas=list(cv),
                                      lines={f"{per[i]:.3f}": round(float(W[i]), 4) for i in np.flatnonzero(W > 1e-4)})
    store["names"] = np.array(names)
    np.savez_compressed(args.out / "layers.npz", **store)
    (args.out / "plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
    print(args.out / "layers.npz")


if __name__ == "__main__":
    main()
