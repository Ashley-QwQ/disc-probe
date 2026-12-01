"""E2: colour gamut at a fixed pose, CD-DA library versus DP's DVD library, same calibrated model.

CD library (uniform areas, physical-domain slot phase as DP's cdimage and the atlas):
  all 256 single bytes; the 77 atlas CD3 champions; all 729 pairs of the 27 EFM words that begin and end
  with a transition (their merging bits are forced to 000, so the burner cannot choose them).
Each CD texture is encoded with three merging strategies; its colour at a pose is the mindsv one, and
`merge_dE` is the largest CIELAB difference to the other two (sensitivity to the unknown burner encoder).
DVD library: the 261 textures of DP's A3 v3 table x 1.833 (Card W fit) + background.
Writes out/e2.json.
"""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import cdda
import optics as o
from discprobe.efm_tables import EFM

HERE = Path(__file__).resolve().parent
G = json.loads((HERE / "out" / "calibration.json").read_text())["G"]
POSES = np.array([0.08, 0.10, 0.125, 0.15, 0.175, 0.20, 0.225, 0.25, 0.30, 0.35, 0.40, 0.50, 0.60])
STRATS = ("mindsv", "zero", "random")
ATLAS = ['046B5FD7', '04E32ECF6DF84520', '07', '0720', '07CF4545', '0A5C30857A', '0AE7AD', '0C5DCD', '0DA51C07231515',
         '121702BC59', '12B2ADA9', '133FE1950C', '15100D', '1515308D', '1607', '1659', '1707', '1772954530',
         '1C7509CD8A', '1DEDDE416F', '26924969D13825F3A626', '2A403543BE', '30150D0D', '30152007', '30301515',
         '3328540FA0', '33547783', '37F07AC447', '3920FD0D1530C07D', '3C0D9D', '40DFF63D', '42B5', '450D0C45',
         '451520', '4520160DCB', '45C330', '50AA1B64B3D6D2', '595F15', '59CD01B9', '6AB3C463', '6C5135ED1EDE',
         '6CA103A6', '7519', '754E06C5A189B424', '7E01083E', '7E10C53C95', '7E392001', '8114120F00B959', '84C1',
         '84C1E4C1', '8994', '8DC134', '8F341F5586B1', '9E98', 'A742432A', 'A812AAEFE724', 'B2', 'B2C747FB',
         'B2E449C47B', 'B97CB9CD', 'BB73336F', 'BE595D30CF9A', 'BFCE', 'C1E5856B1657B719', 'C46B', 'C491',
         'C91487893FBEC9E8', 'D7326864', 'D94523', 'DE6C21', 'F247A8', 'F2A847', 'F6F547542AEA', 'FFCE']
FORCED = [b for b in range(256) if f"{EFM[b]:014b}"[0] == "1" and f"{EFM[b]:014b}"[-1] == "1"]


def library():
    specs = {f"{b:02X}": "single" for b in range(256)}
    for s in ATLAS:
        specs.setdefault(s, "atlas")
    for a in FORCED:
        for b in FORCED:
            if a != b:
                specs.setdefault(f"{a:02X}{b:02X}", "forced2")
    return specs


def cd_job(spec):
    out = {}
    for st in STRATS:
        f2 = cdda.steady_f2(lambda n: cdda.repeat_design(spec, n), 196)
        lv = cdda.efm_levels(f2, st, 0)
        f, p = o.psd(lv, "cd")
        xyz, labv = o.colour((f, p), POSES, "cd", gain=G)
        # DSV excursion of the levels: a proxy for read/servo risk (not a threshold)
        run = np.cumsum(lv.astype(np.int64))
        w = 512
        bias = np.abs(np.convolve(lv, np.ones(w) / w, "valid"))
        out[st] = dict(xyz=xyz.tolist(), lab=labv.tolist(), F512=float((bias > 0.125).mean()))
    base = np.array(out["mindsv"]["lab"])
    merge_dE = max(float(np.linalg.norm(np.array(out[s]["lab"]) - base, axis=1).max()) for s in STRATS[1:])
    return spec, dict(xyz=out["mindsv"]["xyz"], lab=out["mindsv"]["lab"], merge_dE=merge_dE,
                      merge_dE_by_pose=[float(max(np.linalg.norm(np.array(out[s]["lab"])[i] - base[i]) for s in STRATS[1:]))
                                        for i in range(len(POSES))],
                      F512=out["mindsv"]["F512"], F512_zero=out["zero"]["F512"])


def main():
    specs = library()
    with ProcessPoolExecutor(11) as ex:
        res = dict(ex.map(cd_job, list(specs), chunksize=8))
    names, delta, xyz = o.a3_table()
    dvd = {}
    for i, n in enumerate(names):
        x = np.stack([np.interp(POSES, delta, o.DVD_GAIN_FIT * xyz[i, :, c], left=np.nan, right=np.nan) for c in range(3)], -1)
        x = x + o.BG * o.WHITE
        dvd[n] = dict(xyz=x.tolist(), lab=o.lab(x).tolist())
    (HERE / "out" / "e2.json").write_text(json.dumps(dict(G=G, poses=POSES.tolist(), cd={k: dict(kind=specs[k], **v) for k, v in res.items()},
                                                          dvd=dvd)))
    print("cd textures", len(res), "dvd textures", len(dvd))


if __name__ == "__main__":
    main()
