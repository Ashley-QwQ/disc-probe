"""Generate the T9 target (SYNTH-3D-F, RITEK): Kasane Teto (MMD) with T8's recipe.

Model: "LAT Teto Kasane Edits" pack by Chee-shep (Regular outfit), based on Lat-style Miku by Lat, Teto edit by ula,
SPAs by AceYoen; Kasane Teto is used under the PCL (non-commercial).  Imported with mmd_tools on glassbox, physics
120 frames, arms down; rendered like Furina (same 16 camera angles, -8..+8 deg head tilt, blink in the middle three
views, four stars, no frame, 18 % bottom fade).  Single-sided MMD materials have their back faces made transparent
(the model's inverted-hull outlines otherwise cover the face).  Solved colour-free at 0.0333 mm per pixel
(compose_furina.py --only free).

Background, control arcs, arrow and disc-number zone exactly as T8 (dark cap015 mixture, D363 / cap020 / cap015 / flat
at 6 o'clock).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .. import imagedisc
from .target import Geometry, write_target
from .testdisc import EDGE_MM, OUTPUT
from .testdisc_t3 import _preview
from .testdisc_t8 import MIXES, T8

SEED = 20261209
LAYERS = Path("D:/dp-overflow/synth/t9/compose/layers.npz")


class T9(T8):
    control_mixes = ()

    def metadata(self):
        meta = super().metadata()
        meta["name"] = "T9 (SYNTH-3D-F)"
        meta["content"] = ("12 o'clock: Kasane Teto MMD bust (LAT Teto Kasane Edits by Chee-shep; Lat / ula / AceYoen), turn + "
                           "tilt + blink, four stars.  6 o'clock: extruded 3D text 'Thank you / Solaris Urbino' (about 8 mm "
                           "deep, camera angle 1.3 x, last views faded)")
        return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--geo", type=Path, required=True)
    ap.add_argument("--layers", type=Path, default=LAYERS)
    ap.add_argument("--mixes", type=Path, default=MIXES)
    ap.add_argument("--correction", type=Path)
    ap.add_argument("--no-correction", action="store_true")
    ap.add_argument("--allow-no-photo-l", action="store_true")
    ap.add_argument("--out", type=Path, default=OUTPUT / "t9")
    args = ap.parse_args(argv)
    correction = None if args.no_correction else (
        args.correction or (args.geo if args.geo.is_dir() else args.geo.parent) / "correction.json")
    geometry = Geometry.load(args.geo, correction)
    if not geometry.photo_l["written"] and not args.allow_no_photo_l:
        ap.error(f"photo L was not applied: {geometry.photo_l['reason']}")
    field = T9(args.layers, args.mixes)
    count = imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16
    count -= count % 16
    args.out.mkdir(parents=True, exist_ok=True)
    path = write_target(args.out / "target-T9.npz", geometry, field, lba0=0, count=count,
                        textures=field.textures, design=field.metadata(), seed=SEED)
    _preview(args.out / "target-T9.png", field, geometry.polar(0)[0], "T9")
    print(f"{path} ({count:,} sectors, {len(field.textures)} textures)")


if __name__ == "__main__":
    main()
