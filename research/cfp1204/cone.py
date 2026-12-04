"""R(h): the viewer-position cone in which a CFP-A (stand version) picture reads right.

For each picture and each viewing height h the phone (lens, flash rigidly 47.94 mm toward 12 o'clock, same
orientation as on the stand) is moved over a square grid of lens positions around the cone axis point (where the
picture centre keeps its stand delta).  A position "reads right" when the comparison viewer's three tests pass
(lit, luminance correlation >= 0.7, >= 60 % of chromatic pixels within 30 deg hue and 35 % chroma).
R(h) = radius of the largest circle of reads-right positions (inscribed, from a distance transform; refined when
small); also the area-equivalent radius.  Delta scale x1.00 and x1.04.

  CFP_VEIL=0.015 python -X utf8 -B research/cfp1204/cone.py LAYERS_DIR OUT_JSON [--stride 3]
"""
import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare                                                       # noqa: E402
import handheld_sim                                                  # noqa: E402
from cfp_model import line_response, srgb_to_xyz                     # noqa: E402
from compose_cfp_stand import FLASH_DY, axis_point                  # noqa: E402

HEIGHTS = (222.0, 300.0, 400.0, 500.0, 700.0)


def pictures(z, stride):
    from PIL import Image
    import skimage.data as sd
    pool = line_response(z["periods_cb"].astype(float))
    pool = np.concatenate([pool, np.zeros((1,) + pool.shape[1:])])
    out = {}
    for name in ("robust", "single", "ladder"):
        x0, y1, px, W, H = z[f"{name}__canvas"]
        n = int(W); s = (np.arange(n) + .5) * px
        x, y = np.meshgrid(x0 + s, y1 - s)
        t = srgb_to_xyz((np.asarray(Image.fromarray(sd.astronaut()[30:290, 120:380]).resize((n, n), Image.LANCZOS),
                                    float) / 255).reshape(n, n, 3))
        if name == "ladder":
            C = np.einsum("pc,pcij->pij", z[f"{name}__bands"].reshape(-1, 3).astype(float),
                          compare.dcs_materials(z[f"{name}__d0"].ravel().astype(float))).reshape(n, n, 341, 3)
        else:
            idx = z[f"{name}__idx"].astype(int); idx[idx < 0] = len(pool) - 1
            C = np.einsum("ijk,ijkab->ijab", z[f"{name}__w"].astype(float), pool[idx])
        sl = (slice(stride // 2, None, stride),) * 2
        xy = np.c_[x[sl].ravel(), y[sl].ravel()]
        out[name] = (C[sl].reshape(-1, 341, 3), t[sl].reshape(-1, 3), xy, ((x0 + W * px / 2), (y1 - H * px / 2)))
    return out


def right_mask(C, t, xy, lens, scale):
    orig = handheld_sim.deltas
    handheld_sim.deltas = lambda p, e, l: orig(p, e, l) * scale
    try:
        flash = lens + np.array([0.0, FLASH_DY, 0.0])
        res = []
        for a in range(0, len(lens), 800):
            f = compare.frame_scores(C, t, xy, lens[a:a + 800], flash[a:a + 800], 1.5)
            res.append(f["lit"] & (f["legib"] >= .7) & (f["hue_ok"] >= .6))
        return np.concatenate(res)
    finally:
        handheld_sim.deltas = orig


def radius(C, t, xy, centre, h, scale, n=49):
    a = axis_point(centre, h)
    E = 0.12 * h
    for _ in range(3):
        g = np.linspace(-E, E, n)
        gx, gy = np.meshgrid(g, g)
        lens = np.c_[a[0] + gx.ravel(), a[1] + gy.ravel(), np.full(gx.size, h)]
        m = right_mask(C, t, xy, lens, scale).reshape(n, n)
        step = g[1] - g[0]
        edt = distance_transform_edt(np.pad(m, 1)) [1:-1, 1:-1] * step
        R = float(edt.max())
        area_r = float(np.sqrt(m.sum() * step * step / np.pi))
        if m.any() and R < 3 * step and E > 3 * step:
            i = np.unravel_index(np.argmax(edt), edt.shape)
            a = a + np.array([gx[i], gy[i]])
            E = max(4 * step, 2.5 * max(R, step))
            continue
        break
    return dict(R_mm=R, area_radius_mm=area_r, grid_step_mm=float(step), any=bool(m.any()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("layers"); ap.add_argument("out"); ap.add_argument("--stride", type=int, default=3)
    args = ap.parse_args()
    z = np.load(Path(args.layers) / "layers.npz")
    pics = pictures(z, args.stride)
    res = {}
    for scale in (1.00, 1.04):
        for name, (C, t, xy, centre) in pics.items():
            for h in HEIGHTS:
                r = radius(C, t, xy, np.array(centre), h, scale)
                res[f"x{scale:.2f}/{name}/{h:.0f}"] = r
                print(f"x{scale:.2f} {name:7s} h={h:.0f} mm  R={r['R_mm']:.2f} mm  area-R={r['area_radius_mm']:.2f} mm  step={r['grid_step_mm']:.2f}", flush=True)
    Path(args.out).write_text(json.dumps(dict(veil=os.environ.get("CFP_VEIL", "0.049"), heights=HEIGHTS, results=res), indent=1))


if __name__ == "__main__":
    main()
