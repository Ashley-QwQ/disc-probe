"""Generate the T6 target (SYNTH-3D-C, MCC 03RG20): fine against coarse picture pixels, same 5 mm David.

T5 (5-22) looked pixelated next to the competitor discs: its pictures used 0.1333 mm pixels and mixed textures over
2 x 2 pixel cells.  T6 (compose_t6.py) keeps T5's renders recipe (t5_d5 at twice the resolution), rig, pool, solver,
arrow and turn rule, and changes the pixel:

* 12 o'clock "1": 0.0333 mm pixels (one per ~1.2 slots along the track), solved pixel by pixel, white.
* 3 o'clock "2": the same, colour-free, turned 90 degrees clockwise.
* 6 o'clock "3": T5's 0.1333 mm pixels with 2 x 2 cells, white (the control).
* 9 o'clock "4": the same, colour-free, turned 90 degrees clockwise.

First synthesized grating on MCC 03RG20 (box 6): geometry geo-H-20261122-200332 with its track-pitch correction and
photo L.  7:30 rim left neutral for the disc number.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from .. import imagedisc
from .target import Geometry, write_target
from .testdisc import EDGE_MM, OUTPUT
from .testdisc_t3 import _preview
from .testdisc_t5 import T5

SEED = 20261206
LAYERS = Path("D:/dp-overflow/synth/t6/compose/layers.npz")


class T6(T5):
    def metadata(self):
        meta = super().metadata()
        meta["name"] = "T6 (SYNTH-3D-C)"
        meta["depth"] = dict(d5="effective -4.0..+5.0 mm, camera/viewing angle 0.93 (all four pictures)")
        meta["pixels"] = ("12 and 3 o'clock 0.0333 mm, solved per pixel, whole mixture per pixel; "
                          "6 and 9 o'clock 0.1333 mm with 2 x 2 cells (T5)")
        meta["colour"] = "12 and 6 o'clock white-constrained; 3 and 9 o'clock colour-free, turned 90 deg cw"
        return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--geo", type=Path, required=True)
    ap.add_argument("--layers", type=Path, default=LAYERS)
    ap.add_argument("--correction", type=Path)
    ap.add_argument("--no-correction", action="store_true")
    ap.add_argument("--allow-no-photo-l", action="store_true")
    ap.add_argument("--out", type=Path, default=OUTPUT / "t6")
    args = ap.parse_args(argv)
    correction = None if args.no_correction else (
        args.correction or (args.geo if args.geo.is_dir() else args.geo.parent) / "correction.json")
    geometry = Geometry.load(args.geo, correction)
    if not geometry.photo_l["written"] and not args.allow_no_photo_l:
        ap.error(f"photo L was not applied: {geometry.photo_l['reason']}")
    field = T6(args.layers)
    count = imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16
    count -= count % 16
    args.out.mkdir(parents=True, exist_ok=True)
    path = write_target(args.out / "target-T6.npz", geometry, field, lba0=0, count=count,
                        textures=field.textures, design=field.metadata(), seed=SEED)
    _preview(args.out / "target-T6.png", field, geometry.polar(0)[0], "T6")
    print(f"{path} ({count:,} sectors)")


if __name__ == "__main__":
    main()
