"""E4: route D, radial supergratings made by switching texture every revolution. Order-of-magnitude model.

Tracks k with (k mod N) == 0 carry texture A, the others B. Across tracks this is exact (revolution index is
topological), so it is a coherent radial grating of period N*p: like the groove rainbow it reflects the flash's
image, dispersed, and is seen only where delta_t ~ 0 (camera-flash midpoint above the hub: the whole disc).

  efficiency  eta_m = (W/p)^2 sinc^2(W m/(N p)) |dr|^2 |S_m|^2,   S_m = (1/N) sum_k s_k exp(-2 pi i m k/N)
  luminance   Y/Y_paper ~ eta_m * band(m) * pi / Omega_flash
where |dr| is the difference of the two textures' mean complex reflectance (unknown; the 2026-11-04 600 dpi scan
of the CD ring disc gives ~3 % in intensity between AA and 0D, i.e. |dr| ~ 0.013 if all of it is amplitude),
band(m) is the LED x ybar share of the 'Delta lambda = (N p/m) * flash angle' slice, and Omega_flash the
flash's solid angle. All of this is an estimate to be measured with CDC1's D rings.
"""
import json
import math
from pathlib import Path

import numpy as np

import optics as o

HERE = Path(__file__).resolve().parent
P_UM, W_UM = 1.5049, 0.55
FLASH_D_MM = 6.0                     # emitting aperture of a phone flash, assumed
RINGS = {2: 41.75, 3: 43.1, 4: 44.5, 5: 45.9, 7: 47.3}   # CDC1 ring centres, mm
HEIGHTS = (300, 400, 500, 600)
DR = (0.013, 0.03, 0.075)


def band_share(lam_nm, width_nm):
    sel = np.abs(o.NM - lam_nm) <= width_nm / 2
    w = o.ss.led(o.NM) * o.ss.cmf(o.NM)[:, 1]
    return float(w[sel].sum() / w.sum())


def main():
    rows = []
    for h in HEIGHTS:
        omega = math.pi * (FLASH_D_MM / 2) ** 2 / h ** 2
        alpha = FLASH_D_MM / h
        for N, r in RINGS.items():
            dr = 2 * math.sin(math.atan(r / h))
            groove = dr * P_UM * 1000
            for m in range(1, N * 3):
                if m % N == 0:
                    continue
                lam = dr * N * P_UM * 1000 / m
                if not 400 <= lam <= 700:
                    continue
                S = abs(sum(np.exp(-2j * math.pi * m * k / N) for k in range(1)) / N)   # one A track per period
                eta1 = (W_UM / P_UM) ** 2 * np.sinc(W_UM * m / (N * P_UM)) ** 2 * S ** 2
                width = N * P_UM * 1000 / m * alpha
                share = band_share(lam, width)
                Y = {f"dr={d}": float(eta1 * d * d * share * math.pi / omega) for d in DR}
                rows.append(dict(h_mm=h, N=N, r_mm=r, delta_r=round(dr, 4), groove_nm=round(groove), m=m, lam_nm=round(lam),
                                 band_nm=round(width, 1), Y=Y))
    (HERE / "out" / "e4.json").write_text(json.dumps(dict(model=__doc__, rows=rows), indent=1))
    for x in rows:
        print(f"h {x['h_mm']} N {x['N']} r {x['r_mm']} dr {x['delta_r']:.3f} groove {x['groove_nm']} nm  m {x['m']} -> {x['lam_nm']} nm "
              f"band {x['band_nm']} nm  Y " + " ".join(f"{v:.3f}" for v in x["Y"].values()))
    # alignment: delta_t = 2*offset/h must stay below the flash angle D/h, so offset < D/2 at any height
    print(f"centring tolerance of the lens-flash midpoint over the hub: about +-{FLASH_D_MM / 2:.0f} mm at any height")


if __name__ == "__main__":
    main()
