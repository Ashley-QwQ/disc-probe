"""First-principles colour model for DVD data-side gratings (research, read-only inputs).

Physics used (see REPORT.md section 1):
  * along-track first order: lambda = P * |delta_t|, P = Lambda_cb * 0.1333 um;
  * adjacent tracks have uncontrolled relative phase, so different periods written on
    different tracks / sub-pixels add *incoherently*: every design is a per-pixel
    non-negative mixture of single-line gratings (sum of area fractions <= 1);
  * single-line response = fitted DP operator row (LED spectrum, lamp/pupil kernel,
    pit model) x synthesized-line amplitude^2 x 0.087 (T3 constant);
  * neutral veil Y = 0.049 x illuminance (Card W flash background) + ambient.

Inputs are read-only: F:/dp-dev-tmp/colour-table-fitted (operator, CMF),
D:/dp-overflow/synth/t3/compose/plan.json (line amplitudes),
D:/dp-dev/research/handheld-1204/optics.npz (DP texture table for the DP emulation).
"""
from __future__ import annotations

import json
import os
from functools import lru_cache

import numpy as np
from scipy.optimize import nnls

OPS = "F:/dp-dev-tmp/colour-table-fitted"
T3_PLAN = "D:/dp-overflow/synth/t3/compose/plan.json"
HANDHELD = "D:/dp-dev/research/handheld-1204/optics.npz"
CB_UM = 0.1333
VEIL_Y = float(os.environ.get("CFP_VEIL", "0.049"))  # Card W flash-video background; sensitivity via env
AMBIENT_Y = float(os.environ.get("CFP_AMBIENT", "0.010"))  # room light; dark-room runs set it lower
LINE_C = 0.087

# CAT02 for von Kries adaptation.
CAT02 = np.array([[0.7328, 0.4296, -0.1624], [-0.7036, 1.6975, 0.0061], [0.0030, 0.0136, 0.9834]])
D65 = np.array([0.95047, 1.0, 1.08883])


@lru_cache(None)
def table():
    z = np.load(f"{OPS}/colour_table_fitted.npz")
    grid = z["delta"].astype(float)
    op = np.load(f"{OPS}/fitted_operator.npy", mmap_mode="r")
    plan = json.load(open(T3_PLAN, encoding="utf-8"))
    hh = np.load(HANDHELD)
    white = hh["dp_white"] / hh["dp_white"][1]   # LED white, Y = 1
    return dict(grid=grid, op=op, per=np.array(plan["periods_cb"]), amp=np.array(plan["amp"]),
                m=z["xyz_to_srgb"].astype(float), white=white,
                dp_grid=hh["dp_grid"], dp_xyz=hh["dp_xyz"].astype(float), dp_specs=hh["dp_specs"])


def line_response(period_cb, gain=1.0):
    """XYZ(delta) on table grid for one synthesized line of the given period (cb)."""
    t = table()
    f = 1 / (CB_UM * np.asarray(period_cb, float) * 0.0005)
    i = np.floor(f).astype(int)
    u = (f - i)[..., None, None]
    rows = np.asarray(t["op"][i]).reshape(*i.shape, 341, 3) * (1 - u) + \
        np.asarray(t["op"][i + 1]).reshape(*i.shape, 341, 3) * u
    a = np.interp(period_cb, t["per"], t["amp"])
    return rows * (LINE_C * gain * np.asarray(a)[..., None, None] ** 2)


def dictionary(lo=6.0, hi=26.0, n=96):
    per = np.geomspace(lo, hi, n)
    return per, line_response(per)          # (n,), (n, 341, 3)


def sample(resp, delta):
    """resp: (M,341,3) curves; delta: (M, *E) -> XYZ (M, *E, 3), linear in |delta| on the grid."""
    g = table()["grid"]
    d = np.clip(np.abs(delta), g[0], g[-1])
    q = np.clip(np.searchsorted(g, d), 1, len(g) - 1)
    u = ((d - g[q - 1]) / (g[q] - g[q - 1]))[..., None]
    m = np.arange(len(resp)).reshape((-1,) + (1,) * (d.ndim - 1))
    return resp[m, q - 1] * (1 - u) + resp[m, q] * u


# ---------------------------------------------------------------- colour metrics
def xyz_to_lab(xyz, white=D65):
    r = xyz / white
    f = np.where(r > (6 / 29) ** 3, np.cbrt(np.maximum(r, 0)), r / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def de2000(lab1, lab2):
    L1, a1, b1 = np.moveaxis(lab1, -1, 0)
    L2, a2, b2 = np.moveaxis(lab2, -1, 0)
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cb = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p, h2p = np.degrees(np.arctan2(b1, a1p)) % 360, np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(C1p * C2p == 0, 0, dh)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    hs = h1p + h2p
    hbp = np.where(C1p * C2p == 0, hs, np.where(np.abs(h1p - h2p) <= 180, hs / 2,
                   np.where(hs < 360, (hs + 360) / 2, (hs - 360) / 2)))
    T = 1 - .17 * np.cos(np.radians(hbp - 30)) + .24 * np.cos(np.radians(2 * hbp)) + \
        .32 * np.cos(np.radians(3 * hbp + 6)) - .20 * np.cos(np.radians(4 * hbp - 63))
    dth = 30 * np.exp(-((hbp - 275) / 25) ** 2)
    Rc = 2 * np.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + .015 * (Lbp - 50) ** 2 / np.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + .045 * Cbp, 1 + .015 * Cbp * T
    Rt = -np.sin(np.radians(2 * dth)) * Rc
    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def srgb_to_xyz(rgb):
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return c @ np.linalg.inv(table()["m"]).T


def xyz_to_srgb(xyz):
    c = np.clip(xyz @ table()["m"].T, 0, None)
    return np.clip(np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - .055), 0, 1)


def adapt(disp, target, limit=1.5):
    """Global exposure + bounded von Kries gains mapping displayed XYZ onto the target (frame-wise).

    disp, target: (..., P, 3).  Returns adapted display XYZ in target units (white Y = 1)."""
    d = disp @ CAT02.T
    t = target @ CAT02.T
    g = (d * t).sum(-2) / np.maximum((d * d).sum(-2), 1e-12)      # (..., 3)
    gm = np.exp(np.log(np.maximum(g, 1e-12)).mean(-1, keepdims=True))
    g = gm * np.clip(g / gm, 1 / limit, limit)
    return (d * g[..., None, :]) @ np.linalg.inv(CAT02).T


def lab_jacobian(xyz, eps=1e-4):
    base = xyz_to_lab(xyz)
    J = np.zeros(xyz.shape[:-1] + (3, 3))
    for c in range(3):
        d = np.zeros(3); d[c] = eps
        J[..., :, c] = (xyz_to_lab(xyz + d) - base) / eps
    return J


# ---------------------------------------------------------------- design solver
def solve_weights(target_xyz, delta0, resp, ks, kw=None, white_y=0.10, veil=True, max_out=1.0):
    """Per-pixel NNLS over a line dictionary, minimising the Lab-linearised error of the display
    over pose scale factors k (delta = k * delta0), with a fixed exposure that maps target white
    (Y=1) to diffraction luminance `white_y` on top of the veil.

    target_xyz: (P,3) relative (white Y=1); delta0: (P,); resp: (n,341,3); ks: (K,).
    Returns weights (P, n) with sum <= max_out (the rest is black / unwritten)."""
    P, n = len(target_xyz), len(resp)
    ks = np.asarray(ks, float)
    kw = np.ones(len(ks)) / len(ks) if kw is None else np.asarray(kw, float) / np.sum(kw)
    white = table()["white"]
    v = VEIL_Y * white if veil else np.zeros(3)
    e = 1.0 / (white_y + v[1])
    # target in display units: white -> white_y diffraction + veil (veil is neutral, can't be removed)
    tgt = target_xyz / e
    J = lab_jacobian(np.maximum(target_xyz, 1e-4))                 # (P,3,3), Lab metric at target
    R = sample(resp, np.broadcast_to(ks[None, None, :] * delta0[None, :, None], (n, P, len(ks)))).transpose(1, 0, 2, 3)
    W = np.zeros((P, n))
    sw = np.sqrt(kw)[:, None, None]
    for p in range(P):
        A = np.einsum("ij,nkj->kin", J[p], R[p]) * e * sw                  # (K,3,n)
        b = np.einsum("ij,kj->ki", J[p], (tgt[p][None] - v[None]) * e * np.ones((len(ks), 1))) * sw[..., 0]
        A = A.reshape(-1, n); b = b.reshape(-1)
        lam = 1e3 * (np.abs(A).max() + 1)
        A = np.vstack([np.c_[A, np.zeros(len(A))], lam * np.ones((1, n + 1))])
        W[p] = nnls(A, np.r_[b, lam * max_out], maxiter=5000)[0][:n]
    return W


def vk_gains(disp, target, limit=1.5):
    """Bounded von Kries gains (3,) in CAT02 space, LS fit of disp (P,3) onto target (P,3)."""
    d, t = disp @ CAT02.T, target @ CAT02.T
    g = (d * t).sum(0) / np.maximum((d * d).sum(0), 1e-12)
    gm = np.exp(np.log(np.maximum(g, 1e-12)).mean())
    return gm * np.clip(g / gm, 1 / limit, limit)


def solve_pose_set(target_xyz, dmaps, resp, kw=None, white_y=0.08, adapt_iters=2, limit=1.5, max_out=1.0):
    """Robust design over a set of design poses given as delta maps (K,P).

    Minimises sum_k kw_k * || J_p (M_k (R_k(p) w_p + veil) - t_p) ||^2 per pixel, where M_k is the
    global von Kries adaptation (exposure + bounded cone gains) the viewer applies at pose k.
    M_k starts as the fixed exposure white -> white_y and is refitted after each solve."""
    dmaps = np.atleast_2d(dmaps)
    K, P = dmaps.shape
    n = len(resp)
    kw = np.ones(K) / K if kw is None else np.asarray(kw, float) / np.sum(kw)
    white = table()["white"]
    v = VEIL_Y * white
    J = lab_jacobian(np.maximum(target_xyz, 1e-4))
    R = sample(resp, np.broadcast_to(dmaps.T[None], (n, P, K))).transpose(1, 0, 2, 3)   # (P,n,K,3)
    inv = np.linalg.inv(CAT02)
    M = np.broadcast_to(np.eye(3) / (white_y + v[1]), (K, 3, 3)).copy()
    sw = np.sqrt(kw)
    W = np.zeros((P, n))
    for it in range(adapt_iters + 1):
        JM = np.einsum("pij,kjl->pkil", J, M)                                       # (P,K,3,3)
        for p in range(P):
            A = np.einsum("kil,nkl->kin", JM[p], R[p]) * sw[:, None, None]
            b = (np.einsum("ij,j->i", J[p], target_xyz[p])[None] - JM[p] @ v) * sw[:, None]
            A = A.reshape(-1, n); b = b.reshape(-1)
            lam = 1e3 * (np.abs(A).max() + 1)
            A = np.vstack([np.c_[A, np.zeros(len(A))], lam * np.ones((1, n + 1))])
            W[p] = nnls(A, np.r_[b, lam * max_out], maxiter=5000)[0][:n]
        if it == adapt_iters:
            break
        D = np.einsum("pn,pnkj->kpj", W, R) + v                                     # (K,P,3)
        for k in range(K):
            g = vk_gains(D[k], target_xyz, limit)
            M[k] = inv @ np.diag(g) @ CAT02
    return W


def brightest_white(resp, delta, L):
    """LP: brightest line mixture (sum w <= 1) whose CAT02 cone ratios vs D65 lie within L^2 of each other.
    Returns (weights, XYZ, cone gains that neutralise it)."""
    from scipy.optimize import linprog
    R = sample(resp, np.full(len(resp), delta))
    lms = R @ CAT02.T / (D65 @ CAT02.T)
    A, b = [np.ones(len(R))], [1.0]
    if np.isfinite(L):
        for c in range(3):
            for c2 in range(3):
                if c != c2:
                    A.append(lms[:, c] - L * L * lms[:, c2]); b.append(0.0)
    w = linprog(-R[:, 1], A_ub=np.array(A), b_ub=np.array(b), bounds=(0, None), method="highs").x
    xyz = w @ R
    r = (xyz @ CAT02.T) / (D65 @ CAT02.T)
    return w, xyz, r / np.exp(np.log(r).mean())


def cast_target(t, gains):
    """Apply a von Kries cast (cone gains) to target XYZ: what the disc should emit so that a viewer who
    adapts the cast away sees t."""
    return ((t @ CAT02.T) * gains) @ np.linalg.inv(CAT02).T
