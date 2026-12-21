"""Generate the T2 target: phase diversity against continuous phase, texture against diversity, IR-dark rings.

T1 (5-15) showed the synthesized halves about as bright as the best library textures, with continuous
phase. RayInk's real-disc result is that a phase jump every ~20 µm is 2–2.5× brighter under a compact
light than any fixed-phase grating. T2 asks the same question on DVD, with the same half-ring layout
so the photo analysis of T1 (mirror pairs across the 12–6 axis, same frame) applies unchanged.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, PngImagePlugin

from .. import checkdisc, editor_ops, imagedisc
from .target import Geometry, SECTOR_BITS, SlotField, write_target
from .testdisc import (BASELINE_FILE, EDGE_MM, GAP_MM, MAX_TEXTURE_DRIFT, OUTPUT, _arrow_points, _half_gap,
                       texture_drift)

SEED = 20261130
JUMP_UM = 20.0
# Set A: left continuous phase, right a phase jump every 20 µm. Both synthesized.
PHASE_RINGS = (
    (31.10, 31.80, 7.0),
    (32.35, 33.05, 8.0),
    (33.60, 34.30, 9.4),
    (34.85, 35.55, 12.0),
    (36.10, 36.80, 15.0),
)
# Set B: left the T1 library texture, right synthesized with 20 µm jumps.
# Same radii as T1's controls: these textures have no control byte below 0x58 (7, 9.4, 12, 15 cb)
# and passed the channel gate there on T1; at r 31 mm the 7 cb one reached frame-end |DSV| 118.
TEXTURE_RINGS = (
    (24.60, 25.30, 7.0),
    (25.85, 26.55, 9.4),
    (27.10, 27.80, 12.0),
    (28.35, 29.05, 15.0),
    (29.60, 30.30, 17.2),
)
# Set C: IR-dark candidates on the right (continuous phase keeps the line narrow).
# The disc-stamp card's plate candidate (control byte 0x0A, drift 8). A37062 reached |DSV| 154 here.
DARK_PLATE = "A2260AA35152FD8D"
DARK_RINGS = (
    (37.60, 38.80, 21.5, "plate"),     # left: PCAL dark texture
    (39.35, 40.55, 19.5, "neutral"),   # left: neutral filler
)
# Arrow: PCAL-C's eight bright textures mixed per 20 µm cell, so it shows over a wide angle.
BRIGHT = tuple(checkdisc.TEXTURES[1:9])
CELL_MM = 0.02


def _pick(periods, path):
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for period in periods:
        nearby = [r for r in rows if abs(r[0] - period) <= 0.16 and texture_drift(r[4]) <= MAX_TEXTURE_DRIFT]
        if not nearby:
            raise ValueError(f"no baseline within 0.16 cb of {period:g} cb")
        out.append(max(nearby, key=lambda r: (r[2], -abs(r[0] - period), r[1])))
    return out


def _cell_hash(x, y):
    ix = np.floor((x + 60) / CELL_MM).astype(np.uint64)
    iy = np.floor((60 - y) / CELL_MM).astype(np.uint64)
    with np.errstate(over="ignore"):
        h = (ix + iy * np.uint64(6000) + np.uint64(SEED)) * np.uint64(0x9E3779B97F4A7C15)
        h = (h ^ (h >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        h = (h ^ (h >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        h = h ^ (h >> np.uint64(31))
    return h


class T2:
    def __init__(self, baseline_path=BASELINE_FILE):
        self.baseline_path = Path(baseline_path)
        self.baselines = _pick([p for _, _, p in TEXTURE_RINGS], self.baseline_path)
        # Texture indices: 0 dark plate, 1..5 baselines, 6..13 bright arrow textures.
        self.textures = [DARK_PLATE, *(row[4] for row in self.baselines), *BRIGHT]
        for t in self.textures:
            if texture_drift(t) > MAX_TEXTURE_DRIFT:
                raise ValueError(f"texture {t} drifts beyond {MAX_TEXTURE_DRIFT}")
        self.arrow = _arrow_points()
        self.arrow_tail = self.arrow[:, 1].min()
        angles = np.arctan2(self.arrow[:, 1], self.arrow[:, 0])
        self.arrow_angles = (angles.min(), angles.max())

    @staticmethod
    def _halves(radius, bearing, inner, outer):
        ring = (radius >= inner) & (radius < outer)
        margin = _half_gap(inner)
        right = ring & (bearing >= margin) & (bearing < math.pi - margin)
        left = ring & (bearing >= math.pi + margin) & (bearing < math.tau - margin)
        return left, right

    def __call__(self, radius, angle):
        period = np.zeros(radius.shape)
        jump = np.zeros_like(period)
        tex = np.full(radius.shape, -1, dtype=np.int16)
        bearing = (math.pi / 2 - angle) % math.tau        # clockwise from 12 o'clock, data side
        for inner, outer, p in PHASE_RINGS:
            left, right = self._halves(radius, bearing, inner, outer)
            period[left | right] = p
            jump[right] = JUMP_UM
        for i, (inner, outer, p) in enumerate(TEXTURE_RINGS, 1):
            left, right = self._halves(radius, bearing, inner, outer)
            period[left | right] = p
            tex[left] = i
            jump[right] = JUMP_UM
        for inner, outer, p, kind in DARK_RINGS:
            left, right = self._halves(radius, bearing, inner, outer)
            period[right] = p
            if kind == "plate":
                tex[left] = 0
        lo, hi = self.arrow_angles
        possible = (radius >= self.arrow_tail) & (radius <= EDGE_MM) & (angle >= lo) & (angle <= hi)
        r, th = radius[possible], angle[possible]
        x, y = r * np.cos(th), r * np.sin(th)
        inside = editor_ops.polygon(x, y, self.arrow)
        pick = 6 + (_cell_hash(x, y) % np.uint64(len(BRIGHT))).astype(np.int16)
        sub = tex[possible]
        sub[inside] = pick[inside]
        tex[possible] = sub
        return SlotField(period, phase_jump_um=jump, tex=tex)

    def metadata(self):
        return dict(
            name="T2", gap_mm=GAP_MM, jump_um=JUMP_UM,
            phase_rings=[dict(radius_mm=[a, b], period_cb=p, left="synth continuous", right=f"synth {JUMP_UM:g} µm")
                         for a, b, p in PHASE_RINGS],
            texture_rings=[dict(radius_mm=[a, b], period_cb=p, left=row[4], right=f"synth {JUMP_UM:g} µm",
                                baseline_period_cb=row[0], baseline_frame_amplitude=row[2])
                           for (a, b, p), row in zip(TEXTURE_RINGS, self.baselines)],
            dark_rings=[dict(radius_mm=[a, b], right_period_cb=p,
                             left=DARK_PLATE if k == "plate" else "neutral") for a, b, p, k in DARK_RINGS],
            arrow=dict(textures=list(BRIGHT), cell_mm=CELL_MM, data_side_mm=self.arrow.tolist(), tip_mm=EDGE_MM),
            stamp_zone="6 o'clock r 50.5–54.0 mm left neutral for the disc number",
            baseline_source=self.baseline_path.resolve().as_posix(),
            background="neutral (freq=0, weight=0, tex=-1)")


def _preview(path, field, inner_mm):
    x, y = imagedisc._grid_coords(1200)
    radius = np.hypot(x, y)
    angle = np.arctan2(y, x) % math.tau
    s = field(radius, angle)
    rgb = np.full((*radius.shape, 3), (10, 17, 20), dtype=np.uint8)
    rgb[(radius >= inner_mm) & (radius <= EDGE_MM)] = (50, 61, 63)
    periods = [7, 9.4, 12, 15, 17.2, 22]
    colours = np.array([(130, 152, 255), (86, 207, 226), (141, 220, 151), (247, 169, 100), (242, 119, 127),
                        (90, 40, 50)])
    active = (s.period_cb > 0) & (s.tex < 0)
    p = s.period_cb[active]
    rgb[active] = np.column_stack([np.interp(p, periods, c) for c in colours.T])
    dots = active & (s.phase_jump_um > 0) & ((np.floor(x / .3) + np.floor(y / .3)) % 2 == 0)
    rgb[dots] = rgb[dots] * .7
    rgb[(s.tex >= 1) & (s.tex <= 5) & ((x + y) % .6 < .3)] = (200, 200, 200)
    rgb[s.tex == 0] = (25, 25, 30)
    rgb[s.tex >= 6] = (241, 234, 220)
    info = PngImagePlugin.PngInfo()
    info.add_text("Description", "T2, data side, 120 mm across. Colour = period; checker = 20 µm phase jumps; "
                                 "grey stripes = library texture; near-black = A37062; light arrow = PCAL bright mix.")
    Image.fromarray(rgb).save(path, pnginfo=info)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--geo", type=Path, required=True)
    ap.add_argument("--correction", type=Path)
    ap.add_argument("--no-correction", action="store_true")
    ap.add_argument("--allow-no-photo-l", action="store_true")
    ap.add_argument("--out", type=Path, default=OUTPUT / "t2")
    args = ap.parse_args(argv)
    correction = None if args.no_correction else (
        args.correction or (args.geo if args.geo.is_dir() else args.geo.parent) / "correction.json")
    geometry = Geometry.load(args.geo, correction)
    if not geometry.photo_l["written"] and not args.allow_no_photo_l:
        ap.error(f"photo L was not applied: {geometry.photo_l['reason']}")
    field = T2()
    count = imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16
    args.out.mkdir(parents=True, exist_ok=True)
    path = write_target(args.out / "target-T2.npz", geometry, field, lba0=0, count=count,
                        textures=field.textures, design=field.metadata(), seed=SEED)
    _preview(args.out / "target-T2.png", field, geometry.polar(0)[0])
    print(f"{path} ({count:,} sectors)")


if __name__ == "__main__":
    main()
