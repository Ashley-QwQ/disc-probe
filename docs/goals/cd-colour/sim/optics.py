"""Scalar along-track diffraction colour for CD and DVD textures, on one footing.

Model (all of it is assumption unless stated):
  * a track is a strip of width W whose reflectance alternates between land and mark along the track;
    marks are lengthened by dl (both ends) and blurred by a Gaussian of s.d. sigma (A3 v3 does the same);
  * neighbouring tracks have unrelated along-track phase, so non-zero along-track orders add in power:
    radiance ~ gain * (W^2 / p) * sinc^2(W*delta_r/lambda) * PSD(f = delta_t / lambda)  (per unit area);
  * the camera sees the flash LED (discprobe.simulate_spectrum.led) through this, plus a neutral background
    Y_bg * paper white (the DVD fit's 0.049, measured on DVD-R only);
  * the absolute scale is tied to DP's fitted DVD model: G is chosen so this model's DVD textures match
    1.833 x the A3 v3 table (Card W fit, 1.833 [1.727, 1.886]). CD then differs only through T, W, p and an
    optional mark-contrast ratio.

Paper white Y = 1. Nothing here has been compared with a CD photograph.
"""
from __future__ import annotations

import numpy as np

from discprobe import simulate_spectrum as ss

NM = ss.NM
_E = ss.led(NM)
_CMF = ss.cmf(NM)
WHITE = (_E[:, None] * _CMF).sum(0)
WHITE = WHITE / WHITE[1]
_YN = (_E[:, None] * _CMF).sum(0)[1]

MEDIA = {
    # T um, track pitch um, mark width um (DVD from the A3 v3 fit; CD-R assumed)
    "dvd": dict(T=0.1333, p=0.74, W=0.35, sigma=0.08, dl=0.06),
    "cd": dict(T=0.27766, p=1.50, W=0.55, sigma=0.12, dl=0.0),   # p: 1.50 um measured on the CMC CD-R (KNOWLEDGE §12)
}
BG = 0.04894
DVD_GAIN_FIT = 1.833


def waveform(levels, T_um, os=8, dl_um=0.0, sigma_um=0.0):
    """+1 = mark. Oversample, lengthen marks by dl (half each end), blur. Returns float array (mean removed)."""
    x = np.repeat(np.asarray(levels, np.float64) > 0, os)
    if dl_um:
        sub = T_um / os
        n = int(round(abs(dl_um) / 2 / sub))
        if n:
            m = x.copy()
            if dl_um > 0:
                for s in range(1, n + 1):
                    m |= np.roll(x, s) | np.roll(x, -s)
            else:
                for s in range(1, n + 1):
                    m &= np.roll(x, s) & np.roll(x, -s)
            x = m
    y = x.astype(np.float64) * 2 - 1
    y -= y.mean()
    if sigma_um:
        f = np.fft.rfftfreq(y.size, d=T_um / os)          # cycles per um
        y = np.fft.irfft(np.fft.rfft(y) * np.exp(-2 * (np.pi * sigma_um * f) ** 2), y.size)
    return y


def psd(levels, media="cd", os=8, **kw):
    m = dict(MEDIA[media]); m.update(kw)
    y = waveform(levels, m["T"], os, m["dl"], m["sigma"])
    F = np.fft.rfft(y)
    p = np.abs(F) ** 2 / y.size * 2
    f = np.fft.rfftfreq(y.size, d=1.0 / os)                 # cycles per T
    keep = (f > 0) & (f < 0.5)
    return f[keep], p[keep]


def spectrum(f, p, delta_t, media="cd", delta_r=0.0, blur_rel=0.02, **kw):
    """Relative spectral radiance s[len(delta_t), NM] (before gain)."""
    m = dict(MEDIA[media]); m.update(kw)
    s = ss.spectrum_from_psd(f, p, delta_t, m["T"], blur_rel)
    lam = NM / 1000.0
    env = np.sinc(m["W"] * np.asarray(delta_r, float)[..., None] / lam) ** 2
    return s * env * (m["W"] ** 2 / m["p"])


def xyz_of(s, gain):
    return gain * (s * _E) @ _CMF / _YN


def lab(xyz, white=WHITE):
    r = np.asarray(xyz) / white
    fn = lambda t: np.where(t > (6 / 29) ** 3, np.cbrt(t), t / (3 * (6 / 29) ** 2) + 4 / 29)
    fx, fy, fz = fn(r[..., 0]), fn(r[..., 1]), fn(r[..., 2])
    L = 116 * fy - 16
    a = 500 * (fx - fy)
    b = 200 * (fy - fz)
    return np.stack([L, a, b], -1)


def colour(levels_or_psd, deltas, media="cd", gain=None, bg=BG, delta_r=0.0, contrast=1.0, **kw):
    """XYZ (paper white Y=1) and Lab of a texture over an array of along-track deltas."""
    if isinstance(levels_or_psd, tuple):
        f, p = levels_or_psd
    else:
        f, p = psd(levels_or_psd, media, **kw)
    s = spectrum(f, p, deltas, media, delta_r, **kw)
    g = (gain if gain is not None else GAIN["dvd"]) * contrast ** 2
    xyz = xyz_of(s, g) + bg * WHITE
    return xyz, lab(xyz)


GAIN = {"dvd": 1.0}   # replaced by calibrate()


def dvd_levels(spec, lbas=(64000, 900000, 1700000)):
    """DVD recording levels for a texture written in the physical domain (Q bytes), as DP's texture tables do."""
    from discprobe import dvd, efmplus
    seq = np.frombuffer(bytes.fromhex(spec), np.uint8)
    col = (12 + np.arange(2048)) % 172
    q = np.broadcast_to(seq[col % len(seq)], (16, 2048)).copy()
    out = []
    for lba in lbas:
        l = np.arange(lba, lba + 16)
        payload = q ^ dvd.MASKS[((l + dvd.DATA_START_PSN) >> 4) & 15]
        levels, _ = efmplus.encode_rows(ss.recording_rows(payload.ravel(), lba))
        out.append(np.asarray(levels, np.int8).ravel() * 2 - 1)
    return out


def a3_table():
    from pathlib import Path
    z = np.load(Path(ss.__file__).with_name("simulate_a3v3.npz"), allow_pickle=False)
    return [str(s) for s in z["specs"]], z["delta"].astype(float), z["xyz"].astype(float)
