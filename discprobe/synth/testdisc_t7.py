"""Generate the T7 target (SYNTH-3D-D, MCC 03RG20): Furina (MMD) pseudo-3D, one picture at 12 o'clock.

Renders: I:/dp-tmp/furina (render_furina.py, p27.json) on glassbox: the MMD model with its hair physics run in
mmd_tools, arms down, head turning with the same 16 camera angles as T5/T6's 5 mm David (pose deltas of t6_d5),
head tilt -8..+8 deg across the views, a blink in the middle three views, four faceted stars at different depths
(spinning, rolling clockwise; one hides behind the head), no frame, 18 % bottom fade.  Solved white-constrained per
pixel at 0.0333 mm (compose_furina.py, T6's fine recipe), D:/dp-overflow/synth/furina/full.

Same geometry, correction, photo L, arrow and 7:30 stamp zone as T6.  3, 6 and 9 o'clock are left empty.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .. import imagedisc
from .target import Geometry, write_target
from .testdisc import EDGE_MM, OUTPUT
from .testdisc_t3 import _preview
from .testdisc_t5 import T5

SEED = 20261207
LAYERS = Path("D:/dp-overflow/synth/t7/compose/layers.npz")


class T7(T5):
    def metadata(self):
        meta = super().metadata()
        meta["name"] = "T7 (SYNTH-3D-D)"
        meta["depth"] = dict(furina="about -4 .. +13 mm effective (front star to back stars), T6 camera angles")
        meta["pixels"] = "0.0333 mm, solved per pixel, up to 20 components (T6 fine)"
        meta["colour"] = "white-constrained (colour targets tested in the model: deep blue unreachable)"
        meta["content"] = "Furina MMD bust, turn + tilt + blink, four stars; 12 o'clock only"
        return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--geo", type=Path, required=True)
    ap.add_argument("--layers", type=Path, default=LAYERS)
    ap.add_argument("--correction", type=Path)
    ap.add_argument("--no-correction", action="store_true")
    ap.add_argument("--allow-no-photo-l", action="store_true")
    ap.add_argument("--out", type=Path, default=OUTPUT / "t7")
    args = ap.parse_args(argv)
    correction = None if args.no_correction else (
        args.correction or (args.geo if args.geo.is_dir() else args.geo.parent) / "correction.json")
    geometry = Geometry.load(args.geo, correction)
    if not geometry.photo_l["written"] and not args.allow_no_photo_l:
        ap.error(f"photo L was not applied: {geometry.photo_l['reason']}")
    field = T7(args.layers)
    count = imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16
    count -= count % 16
    args.out.mkdir(parents=True, exist_ok=True)
    path = write_target(args.out / "target-T7.npz", geometry, field, lba0=0, count=count,
                        textures=field.textures, design=field.metadata(), seed=SEED)
    _preview(args.out / "target-T7.png", field, geometry.polar(0)[0], "T7")
    print(f"{path} ({count:,} sectors)")


if __name__ == "__main__":
    main()
