"""Compose CFP-A (stand version): every picture designed for DP's standard shooting stand, disc placed as usual.

Stand (pose_1x, focal-corrected): phone parallel to the table, 1x lens over the aim cross (0, 28.45) mm, flash
47.94 mm further toward 12 o'clock, height set by the 3x3 grid on the paper's blue lines: H = 221.6 mm (f = 3355 px).
delta scale x1 (true geometry; DP's delta_map_1x.npy x 0.93).  Disc arrow on the paper arrow (rotation 0).

Places (r = 39 mm, 18 mm squares), chosen so the two pictures that are compared share mirror-identical geometry:
   1:30  ROBUST  (delta 0.326 at the centre)        10:30  SINGLE  (mirror of 1:30, delta 0.326)
   4:30  LADDER  (DCS-style, delta 0.307)            7:30  PATCHES (delta 0.307)

ROBUST is solved over the viewer's position space, the "inverted cone" (user, 12-04): at heights h = 222, 300 and
450 mm the lens sits on the cone axis (the point at that height where the picture centre keeps its design delta,
flash rigidly 47.94 mm toward 12) and on a ring of radius 0.015 h around it; each pose at delta scale x1.00 and x1.04
(centre x1.02, covering both readings of the scale).  SINGLE: the stand pose only, x1.  LADDER: stand pose plus the
lens moved +-1.9 mm along the picture's tangent (DCS's +-0.5 deg views), x1.

  python -X utf8 -B research/cfp1204/compose_cfp_stand.py OUTDIR [--px 0.2]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from cfp_model import brightest_white, dictionary, srgb_to_xyz                    # noqa: E402
from compare import dcs_materials, dcs_tone, solve_mats                          # noqa: E402
from compose_cfp import BLACK, MAX_LINES, canvas, to_t3                          # noqa: E402
from handheld_sim import deltas                                                  # noqa: E402

LENS = np.array([0.0, 28.45])
FLASH_DY = 76.39 - 28.45
H0 = 221.6
R_MM, BOX_MM = 39.0, 18.0
DIAG = R_MM / math.sqrt(2)
PLACES = {"robust": (DIAG, DIAG), "single": (-DIAG, DIAG), "ladder": (DIAG, -DIAG), "patches": (-DIAG, -DIAG)}
HEIGHTS, RING, SCALES = (222.0, 300.0, 450.0), 0.015, (1.00, 1.04)


def phone(lens_xy, h):
    lens = np.r_[lens_xy, h]
    return lens, lens + np.r_[0.0, FLASH_DY, 0.0]


def stand_delta(xy):
    e, l = phone(LENS, H0)
    return np.abs(deltas(xy, e, l))


def axis_point(centre, h):
    """Lens (x, y) at height h on the cone axis: start from the ray picture-centre -> stand lens scaled to h, then
    slide along the picture's tangent until the centre's delta equals its stand value."""
    c = np.asarray(centre, float)
    target = stand_delta(c[None])[0]
    base = c + (LENS - c) * h / H0
    t = np.array([-c[1], c[0]]) / np.linalg.norm(c)
    s = 0.0
    for _ in range(60):
        e, l = phone(base + s * t, h)
        d = abs(deltas(c[None], e, l)[0])
        e2, l2 = phone(base + (s + 0.5) * t, h)
        slope = (abs(deltas(c[None], e2, l2)[0]) - d) / 0.5
        if abs(slope) < 1e-9:
            break
        s += (target - d) / slope
        if abs(target - d) < 1e-6:
            break
    return base + s * t


def maps_for(name, xy, centre):
    c = np.asarray(centre, float)
    if name == "single" or name.startswith("patch"):
        return np.array([stand_delta(xy)])
    if name == "ladder":
        t = np.array([-c[1], c[0]]) / np.linalg.norm(c)
        out = []
        for s in (0.0, -1.9, 1.9):
            e, l = phone(LENS + s * t, H0)
            out.append(np.abs(deltas(xy, e, l)))
        return np.array(out)
    out = []
    for h in HEIGHTS:
        a = axis_point(c, h)
        ring = [np.zeros(2)] + [RING * h * np.array([math.cos(q), math.sin(q)]) for q in np.radians([0, 90, 180, 270])]
        for off in ring:
            e, l = phone(a + off, h)
            d = np.abs(deltas(xy, e, l))
            out.extend(d * k for k in SCALES)
    return np.array(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("--px", type=float, default=0.2)
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    per, resp = dictionary(6.0, 22.0, 64)
    from PIL import Image
    import skimage.data as sd
    store = dict(periods_cb=per, background=np.array(BLACK))
    names = []
    plan = dict(stand=dict(lens_xy=LENS.tolist(), flash_dy=FLASH_DY, height_mm=H0, delta_scale=1.0,
                           robust_heights=HEIGHTS, ring_frac=RING, robust_scales=SCALES), pictures={})
    n = int(round(BOX_MM / args.px))
    rgb = np.asarray(Image.fromarray(sd.astronaut()[30:290, 120:380]).resize((n, n), Image.LANCZOS), float) / 255
    t = srgb_to_xyz(rgb.reshape(-1, 3))
    for name in ("robust", "single", "ladder"):
        centre = PLACES[name]
        n, xy, cv = canvas(centre, BOX_MM, args.px)
        maps = maps_for(name, xy, centre)
        if name == "ladder":
            mats = dcs_materials(maps[0])
            from cfp_model import sample
            white_y = float(np.median(sample(mats.sum(1), maps[0][:, None])[:, 0, 1]))
            _, S = solve_mats(dcs_tone(t, white_y), maps, mats, [1, .125, .125], white_y, box=True, adapt_iters=0)
            store[f"{name}__bands"] = S.reshape(n, n, 3).astype(np.float32)
            store[f"{name}__d0"] = maps[0].reshape(n, n).astype(np.float32)
            store[f"{name}__canvas"] = np.array(cv, float)
        else:
            mats = np.broadcast_to(resp[None], (len(t),) + resp.shape)
            _, W = solve_mats(t, maps, mats, np.ones(len(maps)), 0.08, adapt_iters=2, limit=1.5)
            top = np.sort(np.argsort(-W, 1)[:, :MAX_LINES], 1)
            _, W8 = solve_mats(t, maps, resp[top], np.ones(len(maps)), 0.08, adapt_iters=2, limit=1.5)
            Wp = np.zeros_like(W)
            np.put_along_axis(Wp, top, W8, 1)
            idx, w = to_t3(Wp, n)
            store[f"{name}__idx"], store[f"{name}__w"], store[f"{name}__canvas"] = idx, w, np.array(cv, float)
        names.append(name)
        plan["pictures"][name] = dict(centre_mm=list(centre), canvas=list(cv), poses=int(len(maps)),
                                      centre_delta=float(stand_delta(np.array([centre]))[0]))
        print(name, "done", len(maps), "poses", flush=True)
    cx, cy = PLACES["patches"]
    for row, kinds in enumerate((("black", "white_n1", "white_c15", "white_c2"),
                                 ("ladder_white", "line_10cb", "line_8cb", "robust_white"))):
        for col, kind in enumerate(kinds):
            centre = (cx + (row - .5) * 5.5, cy + (1.5 - col) * 5.5)
            name = f"patch_{kind}"
            pn, xy, cv = canvas(centre, 4.5, args.px)
            d0 = float(stand_delta(np.array([centre]))[0])
            W = np.zeros(len(per))
            if kind.startswith("white_"):
                W = brightest_white(resp, d0, {"n1": 1.0, "c15": 1.5, "c2": 2.0}[kind[6:]])[0]
            elif kind.startswith("line_"):
                W[np.argmin(np.abs(per - float(kind[5:-2])))] = 1.0
            elif kind == "robust_white":
                maps = maps_for("robust", np.array([centre]), centre)
                W = solve_mats(np.array([[.95047, 1, 1.08883]]), maps, resp[None], np.ones(len(maps)), 0.08,
                               adapt_iters=2)[1][0]
            if kind == "ladder_white":
                store[f"{name}__bands"] = np.ones((pn, pn, 3), np.float32)
                store[f"{name}__d0"] = np.full((pn, pn), d0, np.float32)
                store[f"{name}__canvas"] = np.array(cv, float)
            else:
                top = np.argsort(-W)[:MAX_LINES]
                Wk = np.zeros_like(W); Wk[top] = W[top]
                idx, w = to_t3(np.repeat(Wk[None], pn * pn, 0), pn)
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
