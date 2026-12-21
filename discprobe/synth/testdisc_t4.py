"""Generate the T4 target (SYNTH-FLIP-A): flip-book counters that measure how many separate pictures a disc shows.

T3's model says one synthesized line lights over about x1.17 in delta under white light, so a disc turned through the
white and sunset range (delta 0.22-0.66) should show some 6-8 separate pictures. T4 counts them on a real disc.

Each box is a counter: turning (or nodding) the disc shows 1, 2, 3, ... (hex, up to F), one character per frame, and a
row of small cells under it lights cell k at frame k. Frame k sits at delta 0.22 * ratio**k at the box centre. Layers
come from compose_t4.py (same format as T3's); this module draws them, plus:

* 12 o'clock, turn: six "rainbow" boxes (one line per frame), ratios 1.08 1.12 1.17 / 1.22 1.30 1.40.
* 6 o'clock, turn: the same six ratios solved for white (T3's LP, with each frame's own reachable level).
* 3 o'clock, nod: rainbow 1.17 (upper) and 1.30 (lower). 9 o'clock, nod: white 1.17 and 1.30.
* Every box: a thin outline and 1-6 dots above it (its place in the group), both in eight synthesized periods
  (7-15 cb) mixed per 20 µm cell like the arrow, so they show at most angles and let a camera find the boxes.
* 12 o'clock rim: the arrow. 8 o'clock rim (r 49.5-55): left neutral for the disc number.

Pictures pick one component per track and pixel, stratified along the radius as in T3. Phase is continuous.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, PngImagePlugin

from .. import imagedisc
from .target import Geometry, SlotField, write_target
from .testdisc import EDGE_MM, OUTPUT
from .testdisc_t2 import _cell_hash
from .testdisc_t3 import ARROW_P, T3, _preview

SEED = 20261202
LAYERS = Path("D:/dp-overflow/synth/t4/compose/layers.npz")
OUTLINE = dict(gap=0.15, width=0.3)
DOTS = dict(above=0.8, size=0.5, pitch=0.9)


class T4(T3):
    def __init__(self, layers=LAYERS):
        super().__init__(layers)
        z = np.load(self.layers_path)
        for L in self.layers:
            xc, yc, ratio, index = z[f"{L['name']}__box"]
            L.update(xc=float(xc), yc=float(yc), ratio=float(ratio), index=int(index))

    def _marks(self, x, y):
        """Outlines and index dots around every box."""
        m = np.zeros(x.shape, bool)
        g, w = OUTLINE["gap"], OUTLINE["width"]
        for L in self.layers:
            hw, hh = L["W"] * L["px"] / 2, L["H"] * L["px"] / 2
            dx, dy = np.abs(x - L["xc"]), np.abs(y - L["yc"])
            outer = (dx <= hw + g + w) & (dy <= hh + g + w)
            inner = (dx < hw + g) & (dy < hh + g)
            m |= outer & ~inner
            n = L["index"]
            y0 = L["yc"] + hh + g + w + DOTS["above"]
            for k in range(n):
                cx = L["xc"] + (k - (n - 1) / 2) * DOTS["pitch"]
                m |= (np.abs(x - cx) <= DOTS["size"] / 2) & (y >= y0) & (y <= y0 + DOTS["size"])
        return m

    def __call__(self, radius, angle):
        x, y = radius * np.cos(angle), radius * np.sin(angle)
        period = np.zeros(radius.shape)
        tex = np.full(radius.shape, -1, dtype=np.int16)
        self._pictures(radius, x, y, period, tex)
        marks = self._marks(x, y)
        if marks.any():
            pick = (_cell_hash(x[marks], y[marks]) % np.uint64(len(ARROW_P))).astype(np.int64)
            period[marks] = np.array(ARROW_P)[pick]
            tex[marks] = -1
        self._arrow(radius, x, y, period, tex)
        keep = self.stamp_zone(radius, angle)
        period[keep] = 0
        tex[keep] = -1
        return SlotField(period, phase_jump_um=0.0, tex=tex)

    def metadata(self):
        return dict(
            name="T4 (SYNTH-FLIP-A)", layers=self.layers_path.resolve().as_posix(),
            boxes=[dict(name=L["name"], centre_mm=[L["xc"], L["yc"]], ratio=L["ratio"], index=L["index"],
                        canvas_mm=[L["x0"], L["y1"], L["px"], L["W"], L["H"]]) for L in self.layers],
            periods_cb=dict(first=round(float(self.periods[0]), 4), last=round(float(self.periods[-1]), 4),
                            count=len(self.periods), spacing="log"),
            black=self.textures[0], phase="continuous",
            mixing="one component per track and pixel, golden-ratio stratified along the radius",
            marks=dict(outline=OUTLINE, dots=DOTS, periods_cb=list(ARROW_P), cell_um=20),
            stamp_zone=dict(clock=8.0, r=(49.5, 55.0), half_deg=13.0), background="neutral")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--geo", type=Path, required=True)
    ap.add_argument("--layers", type=Path, default=LAYERS)
    ap.add_argument("--correction", type=Path)
    ap.add_argument("--no-correction", action="store_true")
    ap.add_argument("--allow-no-photo-l", action="store_true")
    ap.add_argument("--out", type=Path, default=OUTPUT / "t4")
    args = ap.parse_args(argv)
    correction = None if args.no_correction else (
        args.correction or (args.geo if args.geo.is_dir() else args.geo.parent) / "correction.json")
    geometry = Geometry.load(args.geo, correction)
    if not geometry.photo_l["written"] and not args.allow_no_photo_l:
        ap.error(f"photo L was not applied: {geometry.photo_l['reason']}")
    field = T4(args.layers)
    count = imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16
    count -= count % 16
    args.out.mkdir(parents=True, exist_ok=True)
    path = write_target(args.out / "target-T4.npz", geometry, field, lba0=0, count=count,
                        textures=field.textures, design=field.metadata(), seed=SEED)
    _preview(args.out / "target-T4.png", field, geometry.polar(0)[0], "T4")
    print(f"{path} ({count:,} sectors)")


if __name__ == "__main__":
    main()
