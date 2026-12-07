"""Generate the T5 target (SYNTH-3D-B): T3 with the Davids re-rendered for honest parallax depth.

T4 (5-19) measured a synthesized line at about x1.28 in delta for the camera (about x1.2 for the eye).  The views a
viewer sees at once therefore span a fixed viewing-angle width, and parallax blur grows with depth.  T3's Davids
used a camera angle about 2.2 times the viewing angle plus a frame 18 mm behind the head, i.e. tens of millimetres of
effective depth.  T5 keeps T3's windows, rig, synthesized-grating pool, solver and arrow; the renders and the
layout change (compose_t5.py).  Each depth is solved twice (compose_t5.py): white-constrained as in T3, and colour-free.  The colour-free pictures
are written turned 90 degrees clockwise, so a quarter turn of the disc anticlockwise puts them where the white ones
were and the same left-right turn plays them.

* 12 o'clock "1": effective parallax depth -4.0 .. +5.0 mm, white (camera angle 0.93 x viewing angle, zero
  parallax 40 mm model behind the nose, no frame).
* 3 o'clock "2": the same, colour-free.
* 6 o'clock "3": the deeper control, -6.5 .. +8.0 mm (1.49 x), white.
* 9 o'clock "4": the same, colour-free.
* No 3 / 9 o'clock bands (T3 had them).  12 o'clock rim: the arrow.  7:30 rim (r 49.5-55): left neutral for the
  disc number (burn with --stamp-clock 7.5).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .. import imagedisc
from .multiview_field import MultiviewField
from .target import Geometry, write_target
from .testdisc import EDGE_MM, OUTPUT
from .testdisc_t3 import _preview

SEED = 20261205
LAYERS = Path("D:/dp-overflow/synth/t5/compose/layers.npz")


class T5(MultiviewField):
    replace_pictures = False
    preserve_stamp = False

    def __init__(self, layers=LAYERS, *, mixes=None, background=None, controls=()):
        super().__init__(layers, mixes=mixes, background=background, controls=controls, arrow="grating")

    def metadata(self):
        meta = super().metadata()
        meta["name"] = "T5 (SYNTH-3D-B)"
        meta["depth"] = dict(d5="effective -4.0..+5.0 mm, camera/viewing angle 0.93",
                             d8="effective -6.5..+8.0 mm, camera/viewing angle 1.49",
                             note="T3 renders were ~2.2x with a frame 18 mm behind")
        meta["colour"] = "12 and 6 o'clock white-constrained (T3 rule); 3 and 9 o'clock colour-free, turned 90 deg cw"
        return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--geo", type=Path, required=True)
    ap.add_argument("--layers", type=Path, default=LAYERS)
    ap.add_argument("--correction", type=Path)
    ap.add_argument("--no-correction", action="store_true")
    ap.add_argument("--allow-no-photo-l", action="store_true")
    ap.add_argument("--out", type=Path, default=OUTPUT / "t5")
    args = ap.parse_args(argv)
    correction = None if args.no_correction else (
        args.correction or (args.geo if args.geo.is_dir() else args.geo.parent) / "correction.json")
    geometry = Geometry.load(args.geo, correction)
    if not geometry.photo_l["written"] and not args.allow_no_photo_l:
        ap.error(f"photo L was not applied: {geometry.photo_l['reason']}")
    field = T5(args.layers)
    count = imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16
    count -= count % 16
    args.out.mkdir(parents=True, exist_ok=True)
    path = write_target(args.out / "target-T5.npz", geometry, field, lba0=0, count=count,
                        textures=field.textures, design=field.metadata(), seed=SEED)
    _preview(args.out / "target-T5.png", field, geometry.polar(0)[0], "T5")
    print(f"{path} ({count:,} sectors)")


if __name__ == "__main__":
    main()
