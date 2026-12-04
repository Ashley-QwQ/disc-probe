"""Generate the CFP-A target (research): which colour encoding holds up when a person finds and holds the colour?

Layers come from research/cfp1204/compose_cfp_stand.py (stand version; compose_cfp.py was the first, tilted-rig
version). Every picture is designed for DP's standard shooting stand with the disc placed as usual (arrow on the
paper arrow): 1x lens 221.6 mm above the aim cross, phone parallel to the table, flash 47.94 mm toward 12 o'clock,
delta scale x1.

* 12 o'clock: DP's orientation arrow (editor direction-arrow.json polygon, r 43.5-52.8 mm, random bytes
  MIX without 0x92 as in gratingcard.ARROW) on a D363 black plate, so it stands out from the neutral filler.
* 1:30 ROBUST: line mixture solved over the viewer-position cone (heights 222/300/450 mm, ring 1.5 % of h,
  delta scale x1.00 and x1.04), viewer adaptation in the loop.
* 10:30 SINGLE: mirror place of 1:30 (same centre delta 0.326), solved at the stand pose only.
* 4:30 LADDER: a DCS-style spatial ladder (30 wavelength rungs cycled over tracks, R/G/B box bands).
* 7:30: eight 4.5 mm patches - D363 black, 3-line neutral white, cast whites (cone gain 1.5 / 2.0), ladder
  all-on white, single 10 cb and 8 cb lines, the ROBUST white.

T3-format layers pick one component per track and pixel (golden-ratio stratified). Ladder layers pick the rung by the
DCS track cycle and switch it on when the pixel's band level beats the rung's quasi-random threshold; off is D363.
Not burned by this research card.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from .. import imagedisc
from .target import Geometry, SlotField, write_target
from .testdisc import EDGE_MM, OUTPUT
from .testdisc_t3 import BLACK, GOLDEN, T3, TRACK_MM, _pixel_offset, _preview

SEED = 20261204
# DP's arrow: discprobe/web/home/design/direction-arrow.json (data side, mm) and gratingcard.ARROW bytes.
ARROW_POLY = np.array([[-0.9, 43.5], [0.9, 43.5], [0.9, 48.59], [3.48, 48.59], [0, 52.8], [-3.48, 48.59], [-0.9, 48.59]])
ARROW_TEX = "MIX:" + ",".join(f"{b:02X}" for b in range(256) if b != 0x92)
PLATE = dict(half=5.0, r=(42.0, 54.0))     # D363 plate around the arrow; 54.0 = end of the measured ring
DCS_SLOTS = [(20.4, 3, 1.0), (19.752, 3, 1.0), (19.125, 3, 1.0), (18.517, 3, 0.945), (17.929, 3, 0.876),
             (17.359, 3, 0.819), (16.808, 3, 0.773), (16.274, 2, 1.0), (15.757, 2, 1.0), (15.257, 2, 0.997),
             (14.772, 2, 0.99), (14.303, 2, 1.0), (13.849, 2, 1.0), (13.409, 2, 1.0), (12.983, 2, 0.997),
             (12.57, 2, 0.996), (12.171, 2, 1.0), (11.785, 2, 1.0), (11.41, 2, 1.0), (11.048, 2, 1.0),
             (10.697, 2, 0.997), (10.357, 2, 0.99), (10.028, 2, 1.0), (9.71, 2, 0.996), (9.401, 2, 1.0),
             (9.103, 2, 1.0), (8.813, 2, 0.998), (8.534, 2, 0.989), (8.262, 2, 1.0), (8.0, 2, 0.939)]


def _cycle():
    slots = sorted(((r + .5) / c, v, r) for v, (_, c, _) in enumerate(DCS_SLOTS) for r in range(c))
    return np.array([v for _, v, _ in slots]), np.array([r for _, _, r in slots])


CYCLE, RANK = _cycle()
RUNG_P = np.array([p for p, _, _ in DCS_SLOTS])
RUNG_COUNT = np.array([c for _, c, _ in DCS_SLOTS])
RUNG_GAIN = np.array([g for _, _, g in DCS_SLOTS])
RUNG_NM = RUNG_P * .31 * 133.3
RUNG_BAND = np.stack([RUNG_NM > 580, (RUNG_NM >= 490) & (RUNG_NM <= 580), RUNG_NM < 490], 1).astype(float)


class CFP(T3):
    def __init__(self, layers):
        self.layers_path = Path(layers)
        z = np.load(self.layers_path)
        self.periods = z["periods_cb"].astype(np.float64)
        if str(z["background"]) != BLACK:
            raise ValueError(f"layers use background {z['background']}, expected {BLACK}")
        self.bg = len(self.periods)
        self.layers, self.ladders = [], []
        for name in z["names"]:
            x0, y1, px, W, H = z[f"{name}__canvas"]
            L = dict(name=str(name), x0=float(x0), y1=float(y1), px=float(px), W=int(W), H=int(H))
            if f"{name}__bands" in z.files:
                L.update(bands=z[f"{name}__bands"], d0=z[f"{name}__d0"])
                self.ladders.append(L)
            else:
                L.update(idx=z[f"{name}__idx"], w=z[f"{name}__w"])
                self.layers.append(L)
        self.textures = [BLACK, ARROW_TEX]

    @staticmethod
    def _arrow(radius, x, y, period, tex):
        """DP's random-data arrow (texture 1) on a D363 plate (texture 0); replaces T3's grating arrow."""
        plate = (np.abs(x) <= PLATE["half"]) & (y > 0) & (radius >= PLATE["r"][0]) & (radius <= PLATE["r"][1])
        (x0, y0), (x1, y1) = ARROW_POLY[1], ARROW_POLY[2]
        tip, base, half = ARROW_POLY[4, 1], ARROW_POLY[3, 1], ARROW_POLY[3, 0]
        shaft = (np.abs(x) <= x1) & (y >= y0) & (y <= y1)
        head = (y >= base) & (y <= tip) & (np.abs(x) <= half * (tip - y) / (tip - base))
        period[plate] = 0
        tex[plate] = 0
        tex[plate & (shaft | head)] = 1

    def _ladders(self, radius, x, y, period, tex):
        track = np.floor(radius / TRACK_MM).astype(np.int64)
        for L in self.ladders:
            j = np.floor((x - L["x0"]) / L["px"]).astype(np.int64)
            i = np.floor((L["y1"] - y) / L["px"]).astype(np.int64)
            inb = (i >= 0) & (i < L["H"]) & (j >= 0) & (j < L["W"])
            if not inb.any():
                continue
            ii, jj, tr = i[inb], j[inb], track[inb]
            slot = tr % len(CYCLE)
            v = CYCLE[slot]
            rank = (tr // len(CYCLE)) * RUNG_COUNT[v] + RANK[slot]
            thr = (.5 + v * .7548776662466927 + rank * .5698402909980532) % 1.0
            level = (RUNG_BAND[v] * L["bands"][ii, jj]).sum(1) * RUNG_GAIN[v]
            on = level > thr
            p, t = period[inb], tex[inb]
            p[on] = RUNG_P[v[on]] * .31 / L["d0"][ii[on], jj[on]]
            p[~on] = 0
            t[~on] = 0
            period[inb], tex[inb] = p, t

    def __call__(self, radius, angle):
        x, y = radius * np.cos(angle), radius * np.sin(angle)
        period = np.zeros(radius.shape)
        tex = np.full(radius.shape, -1, dtype=np.int16)
        self._pictures(radius, x, y, period, tex)
        self._ladders(radius, x, y, period, tex)
        self._arrow(radius, x, y, period, tex)
        keep = self.stamp_zone(radius, angle)
        period[keep] = 0
        tex[keep] = -1
        return SlotField(period, phase_jump_um=0.0, tex=tex)

    def metadata(self):
        return dict(
            name="CFP-A (colour first principles, research)", layers=self.layers_path.resolve().as_posix(),
            pictures=[dict(name=L["name"], canvas_mm=[L["x0"], L["y1"], L["px"], L["W"], L["H"]])
                      for L in self.layers + self.ladders],
            periods_cb=[round(float(p), 4) for p in self.periods], black=BLACK, phase="continuous",
            mixing="T3 layers: one component per track and pixel, golden-ratio stratified; "
                   "ladder layers: DCS track cycle, rung on when band level x gain > quasi-random threshold",
            ladder=dict(rung_period_cb=RUNG_P.tolist(), rung_count=RUNG_COUNT.tolist(), cycle=len(CYCLE)),
            arrow=dict(polygon_mm=ARROW_POLY.tolist(), texture=ARROW_TEX, plate=PLATE, source="DP direction-arrow.json"),
            stamp_zone=dict(clock=8.0), background="neutral")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--geo", type=Path, required=True)
    ap.add_argument("--layers", type=Path, required=True)
    ap.add_argument("--correction", type=Path)
    ap.add_argument("--no-correction", action="store_true")
    ap.add_argument("--allow-no-photo-l", action="store_true")
    ap.add_argument("--out", type=Path, default=OUTPUT / "cfp")
    args = ap.parse_args(argv)
    correction = None if args.no_correction else (
        args.correction or (args.geo if args.geo.is_dir() else args.geo.parent) / "correction.json")
    geometry = Geometry.load(args.geo, correction)
    if not geometry.photo_l["written"] and not args.allow_no_photo_l:
        ap.error(f"photo L was not applied: {geometry.photo_l['reason']}")
    field = CFP(args.layers)
    count = imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16
    count -= count % 16
    args.out.mkdir(parents=True, exist_ok=True)
    path = write_target(args.out / "target-CFP.npz", geometry, field, lba0=0, count=count,
                        textures=field.textures, design=field.metadata(), seed=SEED)
    _preview(args.out / "target-CFP.png", field, geometry.polar(0)[0])
    print(f"{path} ({count:,} sectors)")


if __name__ == "__main__":
    main()
