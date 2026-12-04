"""Fixed-rig tilt sweep: dE00 (adapted) vs tilt about the radial axis, plus contact sheet."""
import sys, json
import numpy as np
from PIL import Image
from cfp_model import *
from handheld_sim import *
from images import targets


def rot_about(v, c, ax, th):
    v = v - c
    return c + v * np.cos(th) + np.cross(ax, v) * np.sin(th) + ax * (ax @ v) * (1 - np.cos(th))


def tilt_sweep(C, t, xy, e0, l0, angles):
    c = np.r_[xy.mean(0), 0]; ax = np.r_[c[:2] / np.linalg.norm(c[:2]), 0]
    res = []
    for a in angles:
        th = np.deg2rad(a)
        res.append(render(C, t, xy, rot_about(e0, c, ax, th), rot_about(l0, c, ax, th)))
    return res


def pose_set(xy, d0c, r=1.0, nk=7, dists=(300.0,)):
    maps = []
    ks = np.exp(np.linspace(-np.log(r), np.log(r), nk)) if r > 1 else [1.0]
    for dist in dists:
        for k in ks:
            maps.append(design_delta(xy, d0c * k, dist=dist)[0])
    return np.array(maps)
