"""Generate the T3 target (SYNTH-3D-A): F4's pseudo-3D pictures with synthesized gratings, and flowing light bands.

T1 and T2 showed the synthesized lines about as bright as the best library textures, and T1's chirp ring put its
colour where the design said to within ~1 %. T3 uses that precision for the pseudo-3D line:

* 12 and 6 o'clock: F4's two Davids and its random-dot block, re-solved by compose_t3.py with a continuous family
  of synthesized lines (6-22 cb) instead of the texture pool. Same renders, poses, viewing rig and places as F4, so
  5-13/5-14 is the side-by-side control.
* 3 o'clock: a band whose period runs 8 -> 15 cb along the azimuth; nodding the disc moves the bright colour along
  the arc. Black (D363) spokes every 4 degrees serve as line art and as a scale.
* 9 o'clock: the same 8 -> 15 cb run across the radius; nodding moves the bright ring in or out. Black rings every 2 mm.
* 12 o'clock rim: the arrow, eight synthesized periods (7-15 cb) mixed per 20 µm cell.
* 8 o'clock rim (r 49.5-55): left neutral for the disc number (burn with --stamp-clock 8).

Pictures pick one component per track and pixel, stratified along the radius (golden-ratio sequence on the track
index with a per-pixel offset), so each pixel's area weights hold over its ~180 tracks. Phase is continuous.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, PngImagePlugin

from .. import imagedisc
from .target import Geometry, SlotField, write_target
from .testdisc import EDGE_MM, MAX_TEXTURE_DRIFT, OUTPUT, texture_drift
from .testdisc_t2 import _cell_hash

SEED = 20261201
LAYERS = Path("D:/dp-overflow/synth/t3/compose/layers.npz")
TRACK_MM = 0.00074
GOLDEN = (math.sqrt(5) - 1) / 2
BLACK = "D363A5A2A327B657EC626262A7A7E29F0E7032"      # F4's measured black
BAND_P = (8.0, 15.0)
BAND_R = (30.0, 48.0)
BAND_HALF_DEG = 32.0
SPOKE_EVERY, SPOKE_DEG = 4.0, 0.4
RING_EVERY, RING_MM = 2.0, 0.25
ARROW = dict(tip=EDGE_MM, base=51.8, half=2.2)
ARROW_P = tuple(np.geomspace(7.0, 15.0, 8).round(4))
STAMP_CLOCK = 8.0
STAMP_KEEP = dict(r=(49.5, 55.0), half_deg=13.0)


def _bearing_deg(angle):
    """Clockwise from 12 o'clock on the data side, degrees."""
    return np.degrees((math.pi / 2 - angle) % math.tau)


def _pixel_offset(i, j):
    with np.errstate(over="ignore"):
        h = (i.astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)) ^ (j.astype(np.uint64) * np.uint64(0xC2B2AE3D27D4EB4F))
        h ^= h >> np.uint64(29)
        h *= np.uint64(0xBF58476D1CE4E5B9)
        h ^= h >> np.uint64(32)
    return (h >> np.uint64(11)).astype(np.float64) * 2.0 ** -53


def _read_layers(path):
    with np.load(path) as z:
        periods = z["periods_cb"].astype(np.float64)
        if str(z["background"]) != BLACK:
            raise ValueError(f"layers use background {z['background']}, expected {BLACK}")
        layers = []
        for name in z["names"]:
            x0, y1, px, W, H = z[f"{name}__canvas"]
            layers.append(dict(name=str(name), x0=float(x0), y1=float(y1), px=float(px), W=int(W), H=int(H),
                               idx=z[f"{name}__idx"], w=z[f"{name}__w"], rot=float(z.get(f"{name}__rot", 0))))
    return periods, layers


class T3:
    def __init__(self, layers=LAYERS):
        self.layers_path = Path(layers)
        self.periods, self.layers = _read_layers(self.layers_path)
        self.bg = len(self.periods)
        self.textures = [BLACK]
        if texture_drift(BLACK) > MAX_TEXTURE_DRIFT:
            raise ValueError(f"{BLACK} drifts beyond {MAX_TEXTURE_DRIFT}")

    def _pictures(self, radius, x, y, period, tex):
        track = np.floor(radius / TRACK_MM)
        for L in self.layers:
            self._paint_picture(L, track, x, y, period, tex)

    def _paint_picture(self, layer, track, x, y, period, tex, *, replace=False):
        j = np.floor((x - layer["x0"]) / layer["px"]).astype(np.int64)
        i = np.floor((layer["y1"] - y) / layer["px"]).astype(np.int64)
        inside = (i >= 0) & (i < layer["H"]) & (j >= 0) & (j < layer["W"])
        ii, jj = i[inside], j[inside]
        idx, w = layer["idx"][ii, jj], layer["w"][ii, jj]
        live = idx[:, 0] >= 0
        u = (track[inside] * GOLDEN + _pixel_offset(ii, jj)) % 1.0
        pick = np.argmax(np.cumsum(w, 1) > u[:, None] * w.sum(1, keepdims=True), 1)
        component = idx[np.arange(len(idx)), pick].astype(np.int64)
        p, t = period[inside], tex[inside]
        black = live & (component == self.bg)
        grating = live & (component >= 0) & (component < self.bg)
        p[grating] = self.periods[component[grating]]
        t[black] = 0
        if replace:
            p[black], t[grating] = 0, -1
        period[inside], tex[inside] = p, t

    @staticmethod
    def _bands(radius, angle, period, tex):
        a = np.degrees((angle + math.pi) % math.tau - math.pi)          # math angle, -180..180, 3 o'clock = 0
        ring = (radius >= BAND_R[0]) & (radius < BAND_R[1])
        lo, hi = BAND_P
        # 3 o'clock: period along the azimuth, black spokes
        east = ring & (np.abs(a) < BAND_HALF_DEG)
        f = (a + BAND_HALF_DEG) / (2 * BAND_HALF_DEG)
        period[east] = (lo * (hi / lo) ** f)[east]
        spoke = east & (np.abs((a + SPOKE_EVERY / 2) % SPOKE_EVERY - SPOKE_EVERY / 2) < SPOKE_DEG / 2)
        # 9 o'clock: period across the radius, black rings
        w = (a + 360) % 360 - 180                                         # 9 o'clock = 0
        west = ring & (np.abs(w) < BAND_HALF_DEG)
        g = (radius - BAND_R[0]) / (BAND_R[1] - BAND_R[0])
        period[west] = (lo * (hi / lo) ** g)[west]
        rings = west & (np.abs((radius - BAND_R[0] + RING_EVERY / 2) % RING_EVERY - RING_EVERY / 2) < RING_MM / 2)
        for m in (spoke, rings):
            period[m] = 0
            tex[m] = 0

    @staticmethod
    def _arrow(radius, x, y, period, tex):
        A = ARROW
        inside = (y >= A["base"]) & (y <= A["tip"]) & (np.abs(x) <= A["half"] * (A["tip"] - y) / (A["tip"] - A["base"]))
        inside &= radius <= EDGE_MM
        if inside.any():
            pick = (_cell_hash(x[inside], y[inside]) % np.uint64(len(ARROW_P))).astype(np.int64)
            period[inside] = np.array(ARROW_P)[pick]
            tex[inside] = -1

    def __call__(self, radius, angle):
        x, y = radius * np.cos(angle), radius * np.sin(angle)
        period = np.zeros(radius.shape)
        tex = np.full(radius.shape, -1, dtype=np.int16)
        self._pictures(radius, x, y, period, tex)
        self._bands(radius, angle, period, tex)
        self._arrow(radius, x, y, period, tex)
        keep = self.stamp_zone(radius, angle)
        period[keep] = 0
        tex[keep] = -1
        return SlotField(period, phase_jump_um=0.0, tex=tex)

    @staticmethod
    def stamp_zone(radius, angle):
        centre = STAMP_CLOCK * 30.0
        d = np.abs((_bearing_deg(angle) - centre + 180) % 360 - 180)
        return (radius >= STAMP_KEEP["r"][0]) & (radius <= STAMP_KEEP["r"][1]) & (d <= STAMP_KEEP["half_deg"])

    def metadata(self):
        return dict(
            name="T3 (SYNTH-3D-A)", layers=self.layers_path.resolve().as_posix(),
            pictures=[dict(name=L["name"], canvas_mm=[L["x0"], L["y1"], L["px"], L["W"], L["H"]]) for L in self.layers],
            periods_cb=[round(float(p), 4) for p in self.periods], black=BLACK, phase="continuous",
            mixing="one component per track and pixel, golden-ratio stratified along the radius",
            bands=dict(period_cb=BAND_P, radius_mm=BAND_R, half_deg=BAND_HALF_DEG,
                       east="period along the azimuth, black spokes every 4 deg",
                       west="period across the radius, black rings every 2 mm"),
            arrow=dict(ARROW, periods_cb=list(ARROW_P), cell_um=20),
            stamp_zone=dict(clock=STAMP_CLOCK, **STAMP_KEEP), background="neutral")


def _preview(path, field, inner_mm, name="T3"):
    x, y = imagedisc._grid_coords(1200)
    radius = np.hypot(x, y)
    angle = np.arctan2(y, x) % math.tau
    s = field(radius, angle)
    rgb = np.full((*radius.shape, 3), (10, 17, 20), dtype=np.uint8)
    rgb[(radius >= inner_mm) & (radius <= EDGE_MM)] = (50, 61, 63)
    stops = np.array([6, 8, 10, 12, 15, 18, 22.0])
    colours = np.array([(120, 120, 255), (120, 170, 255), (90, 220, 220), (140, 225, 140), (245, 210, 90),
                        (245, 140, 90), (220, 80, 90)])
    on = s.period_cb > 0
    rgb[on] = np.column_stack([np.interp(s.period_cb[on], stops, c) for c in colours.T])
    rgb[s.tex == 0] = (0, 0, 0)
    random_arrow = getattr(field, "random_arrow", None)
    if random_arrow is not None:
        rgb[s.tex == field.textures.index("RND")] = (230, 230, 220)
    rgb[field.stamp_zone(radius, angle) & (radius <= EDGE_MM)] = (70, 70, 90)
    info = PngImagePlugin.PngInfo()
    marks = ("black = D363; white = 12 o'clock arrow; slate patch at 7:30 = disc-number zone."
             if random_arrow is not None else "black = D363; slate patch at 8 o'clock = disc-number zone.")
    info.add_text("Description", f"{name}, data side, 120 mm across. Colour = grating period (blue 6 cb .. red 22 cb); " + marks)
    Image.fromarray(rgb).save(path, pnginfo=info)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--geo", type=Path, required=True)
    ap.add_argument("--layers", type=Path, default=LAYERS)
    ap.add_argument("--correction", type=Path)
    ap.add_argument("--no-correction", action="store_true")
    ap.add_argument("--allow-no-photo-l", action="store_true")
    ap.add_argument("--out", type=Path, default=OUTPUT / "t3")
    args = ap.parse_args(argv)
    correction = None if args.no_correction else (
        args.correction or (args.geo if args.geo.is_dir() else args.geo.parent) / "correction.json")
    geometry = Geometry.load(args.geo, correction)
    if not geometry.photo_l["written"] and not args.allow_no_photo_l:
        ap.error(f"photo L was not applied: {geometry.photo_l['reason']}")
    field = T3(args.layers)
    count = imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16
    count -= count % 16
    args.out.mkdir(parents=True, exist_ok=True)
    path = write_target(args.out / "target-T3.npz", geometry, field, lba0=0, count=count,
                        textures=field.textures, design=field.metadata(), seed=SEED)
    _preview(args.out / "target-T3.png", field, geometry.polar(0)[0])
    print(f"{path} ({count:,} sectors)")


if __name__ == "__main__":
    main()
