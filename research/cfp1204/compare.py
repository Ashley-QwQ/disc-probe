"""Put DP, DCS and first-principles designs through the same optics and the same viewer.

Designs (all on the fitted DP operator, same veil, same images):
  dp_emu      DP colour-design rule (58 fitted textures, best + second, mix <= 0.5, relative mapping), single pose
  dcs_emu     DCS spatial ladder: 30 wavelength rungs on interleaved tracks, three box bands (B<490<G<580<R),
              each band level in [0,1], fitted at design pose + two +-0.5 deg views
  line_1      optimal sparse line mixture, single pose (adapt-aware, cone gain <= 1.5)
  line_1c     same with the user's cast idea: viewer may adapt away a cast up to cone gain 2.0
  line_r      robust: k in [1/1.1, 1.1] x eye distance {250,350,500} mm
  line_rc     robust + cast (gain 2.0)
  gray        luminance-only reference: one white mixture everywhere, area = target Y
Metrics: fixed-rig tilt sweep -> 'hold' (user finds the best tilt, holds with tremor sigma), and free play.
Run: python -X utf8 -B compare.py OUT_DIR
"""
from __future__ import annotations

import csv
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
from scipy.optimize import lsq_linear, nnls

N = 24
D0 = float(os.environ.get("CFP_D0", "0.40"))
TILTS = np.round(np.arange(-3.0, 3.01, 0.1), 2)
DISTS = (250.0, 300.0, 400.0, 500.0)
DCS_SLOTS = [(20.4, 3, 1.0), (19.752, 3, 1.0), (19.125, 3, 1.0), (18.517, 3, 0.945), (17.929, 3, 0.876), (17.359, 3, 0.819),
             (16.808, 3, 0.773), (16.274, 2, 1.0), (15.757, 2, 1.0), (15.257, 2, 0.997), (14.772, 2, 0.99), (14.303, 2, 1.0),
             (13.849, 2, 1.0), (13.409, 2, 1.0), (12.983, 2, 0.997), (12.57, 2, 0.996), (12.171, 2, 1.0), (11.785, 2, 1.0),
             (11.41, 2, 1.0), (11.048, 2, 1.0), (10.697, 2, 0.997), (10.357, 2, 0.99), (10.028, 2, 1.0), (9.71, 2, 0.996),
             (9.401, 2, 1.0), (9.103, 2, 1.0), (8.813, 2, 0.998), (8.534, 2, 0.989), (8.262, 2, 1.0), (8.0, 2, 0.939)]


# ------------------------------------------------------------------ generic per-pixel material solver
def solve_mats(t, dmaps, mats, kw, white_y, box=False, adapt_iters=2, limit=1.5):
    """mats: (P,m,341,3) per-pixel material curves.  box: each weight in [0,1]; else simplex (sum<=1)."""
    from cfp_model import CAT02, VEIL_Y, lab_jacobian, sample, table, vk_gains
    dmaps = np.atleast_2d(dmaps); K, P = dmaps.shape; m = mats.shape[1]
    kw = np.asarray(kw, float) / np.sum(kw); sw = np.sqrt(kw)
    v = VEIL_Y * table()["white"]
    J = lab_jacobian(np.maximum(t, 1e-4))
    R = np.stack([sample(mats[p], np.broadcast_to(dmaps[:, p][None], (m, K))) for p in range(P)])   # (P,m,K,3)
    inv = np.linalg.inv(CAT02)
    M = np.broadcast_to(np.eye(3) / (white_y + v[1]), (K, 3, 3)).copy()
    W = np.zeros((P, m))
    for it in range(adapt_iters + 1):
        JM = np.einsum("pij,kjl->pkil", J, M)
        for p in range(P):
            A = (np.einsum("kil,nkl->kin", JM[p], R[p]) * sw[:, None, None]).reshape(-1, m)
            b = ((J[p] @ t[p])[None] - JM[p] @ v) * sw[:, None]
            b = b.reshape(-1)
            if box:
                W[p] = lsq_linear(A, b, bounds=(0, 1)).x
            else:
                lam = 1e3 * (np.abs(A).max() + 1)
                A2 = np.vstack([np.c_[A, np.zeros(len(A))], lam * np.ones((1, m + 1))])
                W[p] = nnls(A2, np.r_[b, lam], maxiter=5000)[0][:m]
        if it == adapt_iters:
            break
        D = np.einsum("pn,pnkj->kpj", W, R) + v
        for k in range(K):
            M[k] = inv @ np.diag(vk_gains(D[k], t, limit)) @ CAT02
    return np.einsum("pm,pmij->pij", W, mats), W


# ------------------------------------------------------------------ designs
def dcs_materials(d0):
    from cfp_model import line_response
    lam = np.array([p * .31 * 133.3 for p, _, _ in DCS_SLOTS])
    share = np.array([c * g for _, c, g in DCS_SLOTS]) / sum(c for _, c, _ in DCS_SLOTS)
    band = np.stack([lam > 580, (lam >= 490) & (lam <= 580), lam < 490], 1).astype(float)   # R,G,B membership
    periods = np.array([p for p, _, _ in DCS_SLOTS])[None] * .31 / d0[:, None]            # (P,30)
    out = np.zeros((len(d0), 3, 341, 3))
    for v in range(len(DCS_SLOTS)):                                                        # rung by rung: bounded memory
        out += np.einsum("pij,c->pcij", line_response(periods[:, v]), share[v] * band[v])
    return out                                                                             # (P,3,341,3)


def dcs_tone(t, white_y):
    """DCS LadderMath.Fit tone curve: luminance goal = floor + (white - floor) * Y^0.85 above the display floor
    (veil here, DCS's off response there), chromaticity kept; returned in solve_mats units (white Y = 1)."""
    from cfp_model import VEIL_Y
    floor = VEIL_Y / (white_y + VEIL_Y)
    y = np.maximum(t[:, 1], 1e-6)
    goal = floor + (1 - floor) * y ** .85
    return t * (goal / y)[:, None]


def dp_design(t, d0):
    """DP Matcher.row rule on DP's packaged 58-material fitted table (approximation: no edge band,
    no Viterbi along delta, Bayer replaced by its area mix)."""
    from cfp_model import sample, xyz_to_lab
    z = np.load("D:/dp-dev/integ/discprobe/colour_print/table.npz")
    curves = z["xyz"].astype(float)
    if not np.allclose(z["delta"], np.linspace(.1, .95, 341), atol=1e-4):
        raise RuntimeError("unexpected DP table grid")
    ref = float(z["reference_y"]); white = np.array([.95047, 1, 1.08883]) * ref
    P = len(t)
    cand = sample(curves, np.broadcast_to(d0[None], (len(curves), P))).transpose(1, 0, 2)   # (P,58,3)
    lab = xyz_to_lab(cand, white)
    tl = xyz_to_lab(t)
    low, high = lab[..., 0].min(1), lab[..., 0].max(1)
    chroma = np.hypot(lab[..., 1], lab[..., 2]).max(1)
    goal = tl.copy()
    goal[:, 0] = low + (high - low) * np.clip(tl[:, 0] / 100, 0, 1)
    goal[:, 1:] *= np.minimum(chroma / 134, 1)[:, None]
    err = ((lab - goal[:, None]) ** 2).sum(-1)
    first = err.argmin(1)
    d0e = np.sqrt(err[np.arange(P), first]); err[np.arange(P), first] = np.inf
    second = err.argmin(1); d1e = np.sqrt(err[np.arange(P), second])
    mix = np.where(d0e + d1e > 0, d0e / (d0e + d1e), 0)
    W = np.zeros((P, len(curves)))
    W[np.arange(P), first] = 1 - mix; W[np.arange(P), second] += mix
    return np.einsum("pm,mij->pij", W, curves), W


def build(name, t, xy):
    from cfp_model import dictionary, line_response, sample
    from handheld_sim import design_delta
    from tiltcheck import pose_set
    d0, e0, l0 = design_delta(xy, D0)
    if name == "dp_emu":
        return dp_design(t, d0)[0]
    if name == "dcs_emu":
        mats = dcs_materials(d0)
        th = np.arcsin(D0 / 2)
        views = [d0] + [design_delta(xy, 2 * np.sin(th + s * np.deg2rad(0.5)), 300.0)[0] for s in (-1, 1)]
        white_y = float(sample(mats.sum(1)[:1], np.array([[D0]]))[0, 0, 1])
        return solve_mats(dcs_tone(t, white_y), np.array(views), mats, [1, .125, .125], white_y, box=True, adapt_iters=0)[0]
    per, resp = dictionary()
    P = len(t)
    if name == "gray":
        # one fixed 3-line white mixture (exact white LP at D0) everywhere, area = relative Y
        from scipy.optimize import linprog
        from cfp_model import CAT02, D65
        R = sample(resp, np.full(len(resp), D0)); lms = R @ CAT02.T / (D65 @ CAT02.T)
        A = [np.ones(len(R))] + [lms[:, c] - lms[:, c2] for c in range(3) for c2 in range(3) if c != c2]
        w = linprog(-R[:, 1], A_ub=np.array(A), b_ub=np.r_[1.0, np.zeros(6)], bounds=(0, None), method="highs").x
        Wp = np.clip(t[:, 1:2], 0, 1) * w[None]
        return np.einsum("pn,nij->pij", Wp, resp)
    if name.startswith("cast"):
        # user's idea: emit the picture under a colour cast the viewer adapts away (cone gain <= L)
        from cfp_model import brightest_white, cast_target
        L = {"n1": 1.0, "c15": 1.5, "c2": 2.0}[name.split("_")[1].rstrip("r")]
        _, wxyz, gains = brightest_white(resp, D0, L)
        robust = name.endswith("r")
        maps = pose_set(xy, D0, 1.1 if robust else 1.0, nk=5, dists=(250., 350., 500.) if robust else (300.,))
        mats = np.broadcast_to(resp[None], (P,) + resp.shape)
        tt = cast_target(t, gains)
        tt *= 1.0 / tt[:, 1].max() if tt[:, 1].max() > 1 else 1.0
        return solve_mats(tt, maps, mats, np.ones(len(maps)), float(wxyz[1]) * (0.85 if robust else 1.0),
                          adapt_iters=0)[0]
    cfg = dict(line_1=(1.0, (300.,), 1.5), line_1c=(1.0, (300.,), 2.0),
               line_r=(1.1, (250., 350., 500.), 1.5), line_rc=(1.1, (250., 350., 500.), 2.0),
               line_r2=(1.2, (250., 350., 500.), 1.5))[name]
    maps = pose_set(xy, D0, cfg[0], nk=5, dists=cfg[1])
    mats = np.broadcast_to(resp[None], (P,) + resp.shape)
    return solve_mats(t, maps, mats, np.ones(len(maps)), 0.08, adapt_iters=2, limit=cfg[2])[0]


# ------------------------------------------------------------------ viewer
def frame_scores(C, t, xy, eye, lamp, limit):
    from cfp_model import AMBIENT_Y, VEIL_Y, adapt, de2000, sample, table, xyz_to_lab
    from handheld_sim import deltas
    white = table()["white"]
    d = np.abs(deltas(xy, eye, lamp))                                     # (F,P)
    sig = (350 / np.linalg.norm(lamp - np.r_[xy.mean(0), 0], axis=-1)) ** 2
    diff = np.moveaxis(sample(C, d.T), 0, 1) * sig[:, None, None]
    base = VEIL_Y * sig + AMBIENT_Y
    tot = diff + base[:, None, None] * white
    A = adapt(tot, np.broadcast_to(t, tot.shape), limit=limit)
    lab, lt = xyz_to_lab(A), xyz_to_lab(t)
    ct = np.hypot(lt[:, 1], lt[:, 2]); chrom = ct > 20
    dh = np.degrees(np.angle(np.exp(1j * (np.arctan2(lab[..., 2], lab[..., 1]) - np.arctan2(lt[:, 2], lt[:, 1])))))
    ca = np.hypot(lab[..., 1], lab[..., 2])
    hue_ok = ((np.abs(dh) < 30) & (ca > .35 * ct))[:, chrom].mean(1)
    yc = tot[..., 1] - tot[..., 1].mean(1, keepdims=True); tc = t[:, 1] - t[:, 1].mean()
    legib = (yc * tc).sum(1) / np.sqrt((yc ** 2).sum(1) * (tc ** 2).sum() + 1e-30)
    lit = diff[..., 1].mean(1) / base > 0.3
    return dict(lit=lit, legib=legib, hue_ok=hue_ok, de=de2000(lab, lt).mean(1),
                cratio=np.median(ca[:, chrom] / ct[chrom], 1), contrast=np.percentile(tot[..., 1], 95, 1) / np.percentile(tot[..., 1], 5, 1))


def hold_metrics(C, t, xy, limit):
    from handheld_sim import design_delta
    from tiltcheck import rot_about
    _, e0, l0 = design_delta(xy, D0)
    c = np.r_[xy.mean(0), 0]; ax = np.r_[c[:2] / np.linalg.norm(c[:2]), 0]
    out = {}
    curves = []
    for dist in DISTS:
        s = dist / 300.0
        e1, l1 = c + (e0 - c) * s, c + (l0 - c) * s
        eye = np.array([rot_about(e1, c, ax, np.deg2rad(a)) for a in TILTS])
        lamp = np.array([rot_about(l1, c, ax, np.deg2rad(a)) for a in TILTS])
        f = frame_scores(C, t, xy, eye, lamp, limit)
        right = f["lit"] & (f["legib"] >= .7) & (f["hue_ok"] >= .6)
        curves.append(dict(dist=dist, right=right, legible=f["lit"] & (f["legib"] >= .7), **{k: f[k] for k in ("de", "hue_ok", "cratio", "contrast", "legib")}))
    for sigma in (0.3, 0.6, 1.0):
        g = np.exp(-.5 * ((TILTS[:, None] - TILTS[None]) / sigma) ** 2); g /= g.sum(0, keepdims=True)
        out[f"hold_s{sigma}"] = float(np.mean([(cv["right"] @ g).max() for cv in curves]))
        out[f"holdleg_s{sigma}"] = float(np.mean([(cv["legible"] @ g).max() for cv in curves]))

    def longest(b):
        best = run = 0
        for x in b:
            run = run + 1 if x else 0; best = max(best, run)
        return best * 0.1
    out["window_deg"] = float(np.mean([longest(cv["right"]) for cv in curves]))
    out["legwindow_deg"] = float(np.mean([longest(cv["legible"]) for cv in curves]))
    i0 = int(np.argmin(np.abs(TILTS)))
    cv = curves[1]                                                         # 300 mm, design distance
    out.update(de_design=float(cv["de"][i0]), hue_design=float(cv["hue_ok"][i0]), cratio_design=float(cv["cratio"][i0]),
               contrast_design=float(cv["contrast"][i0]), legib_design=float(cv["legib"][i0]),
               best_de=float(min(np.nanmin(x["de"]) for x in curves)))
    return out, curves


def free_metrics(C, t, xy, limit):
    from handheld_sim import poses
    res = {}
    for style, seed in (("free", 1204), ("guide", 1205)):
        eye, lamp, sig = poses("near", 64, seed, style)
        e, l = eye[:, ::2].reshape(-1, 3), lamp[:, ::2].reshape(-1, 3)
        f = frame_scores(C, t, xy, e, l, limit)
        right = f["lit"] & (f["legib"] >= .7) & (f["hue_ok"] >= .6)
        res[f"{style}_lit"] = float(f["lit"].mean())
        res[f"{style}_legible"] = float((f["lit"] & (f["legib"] >= .7)).mean())
        res[f"{style}_right"] = float(right.mean())
    return res


def task(job):
    name, img = job
    os.environ["OMP_NUM_THREADS"] = "1"
    from handheld_sim import box_pixels
    from images import targets
    xy = box_pixels(N)
    rgb, t = targets(N)[img]
    C = build(name, t, xy)
    row = dict(design=name, image=img)
    for limit in (1.5, 2.0):
        h, _ = hold_metrics(C, t, xy, limit)
        row.update({f"{k}@{limit}": v for k, v in h.items()})
    row.update(free_metrics(C, t, xy, 1.5))
    np.save(os.path.join(OUT, f"curves_{name}_{img}.npy"), C.astype(np.float32))
    return row


OUT = sys.argv[1] if len(sys.argv) > 1 else "D:/dp-dev-tmp/colour-first-principles-1204/compare"
DESIGNS = tuple(os.environ.get("CFP_DESIGNS", "dp_emu,dcs_emu,line_1,line_1c,line_r,line_rc,line_r2,gray").split(","))
IMAGES = ("portrait", "coffee", "cat", "wheel")

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    jobs = [(d, i) for d in DESIGNS for i in IMAGES]
    if len(sys.argv) > 2:
        jobs = [tuple(sys.argv[2].split(":"))]
        print(json.dumps(task(jobs[0]), indent=1)); sys.exit()
    rows = []
    with Pool(11) as pool:
        for row in pool.imap_unordered(task, jobs):
            rows.append(row); print(row["design"], row["image"], round(row["hold_s0.6@1.5"], 3), round(row["free_right"], 4), flush=True)
            with open(os.path.join(OUT, "compare.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
