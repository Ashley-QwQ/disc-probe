"""Generate the T8 target (SYNTH-3D-E, RITEK): T7's Furina solved colour-free, on a dark mixed background.

User 12-05, after 8-02 (T7): the picture's black rectangle reads as a card stuck on the disc and the contrast is low;
"find a texture that is dark from many angles", then "learn from PCAL-C, but reversed".  PCAL-C lit its bright patches
with 8 textures laid at random in 20 um cells; here several textures are laid the same way so that no single
texture's peak survives: the area shares come from an LP over the Disc Neo texlib colours (dark_mix.py,
D:/dp-overflow/synth/t8/mixes.json).

* 12 o'clock: Furina (compose_furina.py --only free: colour-free, T5/T6 rule), 0.0333 mm per-pixel.
* Background: every slot that would be D363 black (inside the picture) or neutral data (outside it), radius 25 mm
  to the edge, gets the "cap015" mixture (main-window max about 0.0066, every angle <= 0.015 in the model).
* 6 o'clock: four control arcs, r 28-50 mm, 14 deg each with 3 deg neutral gaps, clockwise from 7 to 5 o'clock
  side: D363 alone, cap020, cap015, flat.
* 12 o'clock arrow and the 7:30 disc-number zone stay as in T5-T7.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .. import imagedisc
from .multiview_field import STRIPS
from .target import Geometry, write_target
from .testdisc import EDGE_MM, OUTPUT
from .testdisc_t3 import _preview
from .testdisc_t5 import T5

SEED = 20261208
LAYERS = Path("D:/dp-overflow/synth/t8/compose/layers.npz")
MIXES = Path("D:/dp-overflow/synth/t8/mixes.json")
BG_MIX = "cap015"


class T8(T5):
    control_mixes = STRIPS

    def __init__(self, layers=LAYERS, mixes=MIXES):
        super().__init__(layers, mixes=mixes, background=BG_MIX, controls=self.control_mixes)

    def metadata(self):
        meta = super().metadata()
        meta["name"] = "T8 (SYNTH-3D-E)"
        meta["colour"] = "colour-free (T5 rule)"
        meta["content"] = "Furina MMD bust, turn + tilt + blink, four stars; 12 o'clock"
        for key in ("control_arcs", "mixes"):
            if key in meta:
                meta[key] = meta.pop(key)
        return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--geo", type=Path, required=True)
    ap.add_argument("--layers", type=Path, default=LAYERS)
    ap.add_argument("--mixes", type=Path, default=MIXES)
    ap.add_argument("--correction", type=Path)
    ap.add_argument("--no-correction", action="store_true")
    ap.add_argument("--allow-no-photo-l", action="store_true")
    ap.add_argument("--out", type=Path, default=OUTPUT / "t8")
    args = ap.parse_args(argv)
    correction = None if args.no_correction else (
        args.correction or (args.geo if args.geo.is_dir() else args.geo.parent) / "correction.json")
    geometry = Geometry.load(args.geo, correction)
    if not geometry.photo_l["written"] and not args.allow_no_photo_l:
        ap.error(f"photo L was not applied: {geometry.photo_l['reason']}")
    field = T8(args.layers, args.mixes)
    count = imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16
    count -= count % 16
    args.out.mkdir(parents=True, exist_ok=True)
    path = write_target(args.out / "target-T8.npz", geometry, field, lba0=0, count=count,
                        textures=field.textures, design=field.metadata(), seed=SEED)
    _preview(args.out / "target-T8.png", field, geometry.polar(0)[0], "T8")
    print(f"{path} ({count:,} sectors, {len(field.textures)} textures)")


if __name__ == "__main__":
    main()
