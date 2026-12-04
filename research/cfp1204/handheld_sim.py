"""Hand-held playback of per-pixel line-mixture designs.

Pose generator copied from D:/dp-dev/research/handheld-1204/study.py:poses (free motion),
plus a 'near' scenario: phone flashlight held next to the eye (0-80 mm off the eye line),
which is how the user expects people to play with a disc.
"""
from __future__ import annotations

import numpy as np

from cfp_model import VEIL_Y, AMBIENT_Y, adapt, de2000, sample, table, xyz_to_lab

RATE = 20
TIME = np.arange(10 * RATE) / RATE


def circle(x):
    return np.c_[np.cos(x), np.sin(x)]


def unit(a):
    return np.c_[a, np.ones(len(a))] / np.sqrt(1 + (a ** 2).sum(1, keepdims=True))


def poses(scenario, count, seed, style="free"):
    rng = np.random.default_rng(seed)
    dist_l = rng.uniform(150, 500, count)
    dist_e = rng.uniform(250, 500, count)
    off = rng.uniform(0, 300, count)
    phi = rng.uniform(0, 2 * np.pi, count)
    eye_angle = rng.uniform(-.19, .19, (count, 2))
    if scenario == "near":                       # flashlight next to the eye
        off = rng.uniform(0, 80, count)
        dist_l = np.clip(dist_e - rng.uniform(0, 120, count), 150, None)
    lamp_angle = eye_angle + off[:, None] / dist_l[:, None] * circle(phi)
    signal = (350 / dist_l) ** 2
    eye = dist_e[:, None] * unit(eye_angle)
    light = dist_l[:, None] * unit(lamp_angle)
    phase = rng.uniform(0, 2 * np.pi, (count, 6))
    freq = rng.uniform(.22, .62, (count, 4))
    waves = np.sin(2 * np.pi * freq[:, None, :] * TIME[None, :, None] + phase[:, None, :4])
    random_axis = circle(phase[:, 4])
    orth = random_axis[:, ::-1] * [-1, 1]
    if style == "free":
        tilt = ((.23 * waves[..., 0] + .08 * waves[..., 2])[..., None] * random_axis[:, None]
                + (.16 * waves[..., 1] + .06 * waves[..., 3])[..., None] * orth[:, None])
        spin_rate = rng.uniform(.075, .24, count) * rng.choice([-1, 1], count)
        az = phase[:, 5, None] + spin_rate[:, None] * TIME * 2 * np.pi + .21 * waves[..., 2]
    else:                                        # 'guide': arrow kept up, rock along the tangent
        primary = circle(rng.normal(0, .15, count))
        cross = primary[:, ::-1] * [-1, 1]
        amplitude = rng.uniform(.23, .33, count)
        tilt = (amplitude[:, None] * waves[..., 0])[..., None] * primary[:, None] + (.045 * waves[..., 1])[..., None] * cross[:, None]
        az = rng.normal(0, .17, count)[:, None] + .12 * waves[..., 3]
    tilt += .008 * np.sin(2 * np.pi * 2.8 * TIME[None, :, None] + phase[:, None, 4:6])
    length = np.linalg.norm(tilt, axis=-1, keepdims=True)
    tilt *= np.minimum(1, np.deg2rad(20) / np.maximum(length, 1e-9))
    rotation = np.concatenate((tilt[..., ::-1] * [-1, 1], np.zeros_like(tilt[..., :1])), axis=-1)
    angle = np.linalg.norm(rotation, axis=-1)[..., None, None]
    axis = -rotation / np.maximum(angle[..., 0], 1e-9)
    position = np.stack((eye, light), axis=1)[:, None]
    k = axis[:, :, None]
    v = position * np.cos(angle) + np.cross(k, position) * np.sin(angle) + k * (position * k).sum(-1, keepdims=True) * (1 - np.cos(angle))
    c, s = np.cos(az)[..., None], np.sin(az)[..., None]
    v = np.stack((c * v[..., 0] + s * v[..., 1], -s * v[..., 0] + c * v[..., 1], v[..., 2]), axis=-1)
    return v[:, :, 0], v[:, :, 1], np.broadcast_to(signal[:, None], (count, len(TIME)))  # eye, lamp (C,T,3), signal


def box_pixels(n=32, size=24.0, centre=(0.0, 40.5)):
    s = (np.arange(n) + .5) / n * size - size / 2
    x, y = np.meshgrid(centre[0] + s, centre[1] - s)
    return np.c_[x.ravel(), y.ravel()]


def deltas(xy, eye, lamp):
    """Signed delta_t at pixels xy (P,2) for eye/lamp positions (...,3) -> (...,P)."""
    p = np.c_[xy, np.zeros(len(xy))]
    ue = eye[..., None, :] - p
    ul = lamp[..., None, :] - p
    h = ue / np.linalg.norm(ue, axis=-1, keepdims=True) + ul / np.linalg.norm(ul, axis=-1, keepdims=True)
    t = np.c_[-xy[:, 1], xy[:, 0]] / np.linalg.norm(xy, axis=1, keepdims=True)
    return (h[..., :2] * t).sum(-1)


def design_delta(xy, d0c, dist=300.0, flash_mm=48.0):
    """delta map at the design pose: eye at `dist` mm, flash `flash_mm` beside it (radially),
    view tilted along the box-centre tangent so the centre reads d0c."""
    c = xy.mean(0)
    t = np.array([-c[1], c[0]]) / np.linalg.norm(c)
    th = np.arcsin(d0c / 2)
    for _ in range(30):                          # refine for the flash offset
        eye = np.r_[c, 0] + dist * np.r_[t * np.sin(th), np.cos(th)]
        lamp = eye + np.r_[c / np.linalg.norm(c) * flash_mm, 0]
        d = deltas(c[None], eye, lamp)[0]
        th += (d0c - d) / 2
    return np.abs(deltas(xy, eye, lamp)), eye, lamp


def curves(W, resp):
    return np.einsum("pn,nij->pij", W, resp)                       # (P,341,3)


def play(curve_tab, target, xy, eye, lamp, signal, chroma_min=20.0, lit_min=0.3, chunk=8, step=2):
    """Simulate frames (every `step`-th of 20 Hz). Metrics are NaN on unlit frames."""
    white = table()["white"]
    lab_t = xyz_to_lab(target)
    ct = np.hypot(lab_t[:, 1], lab_t[:, 2])
    chrom = ct > chroma_min
    tc = target[:, 1] - target[:, 1].mean()
    eye, lamp, signal = eye[:, ::step], lamp[:, ::step], signal[:, ::step]
    C, T = eye.shape[:2]
    out = {k: np.full((C, T), np.nan) for k in ("de", "hue_ok", "legib", "cratio")}
    out["dY"] = np.zeros((C, T)); out["dmed"] = np.zeros((C, T))
    for a in range(0, C, chunk):
        d = np.abs(deltas(xy, eye[a:a + chunk], lamp[a:a + chunk]))                  # (c,T,P)
        disp = np.moveaxis(sample(curve_tab, np.moveaxis(d, -1, 0)), 0, -2)           # (c,T,P,3)
        sig = signal[a:a + chunk, :, None, None]
        diff = disp * sig
        base = VEIL_Y * sig[..., 0, 0] + AMBIENT_Y
        dY = diff[..., 1].mean(-1) / base
        out["dY"][a:a + chunk] = dY
        out["dmed"][a:a + chunk] = np.median(d, -1)
        lit = dY > lit_min
        if not lit.any():
            continue
        tot = diff[lit] + base[lit][:, None, None] * white                           # (L,P,3)
        A = adapt(tot, np.broadcast_to(target, tot.shape))
        lab = xyz_to_lab(A)
        de = de2000(lab, lab_t).mean(-1)
        dh = np.degrees(np.angle(np.exp(1j * (np.arctan2(lab[..., 2], lab[..., 1]) - np.arctan2(lab_t[:, 2], lab_t[:, 1])))))
        ca = np.hypot(lab[..., 1], lab[..., 2])
        ok = (np.abs(dh) < 30) & (ca > 0.35 * ct)
        yc = tot[..., 1] - tot[..., 1].mean(-1, keepdims=True)
        legib = (yc * tc).sum(-1) / np.sqrt((yc ** 2).sum(-1) * (tc ** 2).sum() + 1e-30)
        idx = np.nonzero(lit)
        sl = (idx[0] + a, idx[1])
        out["de"][sl] = de
        out["hue_ok"][sl] = ok[:, chrom].mean(-1) if chrom.any() else 1.0
        out["legib"][sl] = legib
        out["cratio"][sl] = np.median(ca[:, chrom] / ct[chrom], -1) if chrom.any() else 1.0
    return out


def render(curve_tab, target, xy, eye, lamp, adapt_limit=1.5):
    """One frame -> (adapted sRGB (P,3), exposure-only sRGB (P,3), mean dE00)."""
    white = table()["white"]
    d = np.abs(deltas(xy, eye, lamp))
    sig = (350 / np.linalg.norm(lamp - np.r_[xy.mean(0), 0])) ** 2
    disp = sample(curve_tab, d) * sig
    tot = disp + (VEIL_Y * sig + AMBIENT_Y) * white
    A = adapt(tot[None], target[None], limit=adapt_limit)[0]
    expo = tot / np.percentile(tot[:, 1], 98)
    from cfp_model import xyz_to_srgb
    return xyz_to_srgb(A), xyz_to_srgb(expo), de2000(xyz_to_lab(A), xyz_to_lab(target)).mean()
