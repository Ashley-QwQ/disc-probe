"""Tie optics.py's absolute scale to DP's fitted DVD model and report how well its shapes agree.

For short DVD specs in the A3 v3 table: model Y(delta) with gain 1, no background, versus 1.833 x table Y.
G = exp(median over specs of median log ratio where the table is bright). Writes calibration.json.
"""
import json
import sys
from pathlib import Path

import numpy as np

import optics as o

HERE = Path(__file__).resolve().parent


def main():
    specs, delta, xyz = o.a3_table()
    pick = [i for i, s in enumerate(specs) if len(s) <= 8][:24]
    rows = []
    for i in pick:
        levels = o.dvd_levels(specs[i])
        acc = None
        for lv in levels:
            f, p = o.psd(lv, "dvd")
            s = o.spectrum(f, p, delta, "dvd")
            y = o.xyz_of(s, 1.0)
            acc = y if acc is None else acc + y
        model = acc / len(levels)
        table = o.DVD_GAIN_FIT * xyz[i]
        bright = table[:, 1] > 0.25 * table[:, 1].max()
        ratio = np.log(table[bright, 1] / np.maximum(model[bright, 1], 1e-12))
        lab_t = o.lab(table + o.BG * o.WHITE)
        rows.append(dict(spec=specs[i], log_ratio=float(np.median(ratio)), model=model, table=table, lab_t=lab_t))
    G = float(np.exp(np.median([r["log_ratio"] for r in rows])))
    out = []
    for r in rows:
        m = r["model"] * G
        lab_m = o.lab(m + o.BG * o.WHITE)
        de = np.linalg.norm(lab_m - r["lab_t"], axis=-1)
        corr = float(np.corrcoef(np.log(m[:, 1] + 1e-4), np.log(r["table"][:, 1] + 1e-4))[0, 1])
        out.append(dict(spec=r["spec"], scale_vs_G=float(np.exp(r["log_ratio"]) / G), logY_corr=corr,
                        dE76_median=float(np.median(de)), dE76_p90=float(np.percentile(de, 90)),
                        peak_delta_model=float(delta[m[:, 1].argmax()]), peak_delta_table=float(delta[r["table"][:, 1].argmax()])))
    res = dict(G=G, n=len(out), note="G multiplies optics.xyz_of so DVD textures match 1.833 x A3 v3 (Card W fit).",
               median_scale_spread=[float(np.percentile([x["scale_vs_G"] for x in out], q)) for q in (10, 50, 90)],
               median_logY_corr=float(np.median([x["logY_corr"] for x in out])),
               median_dE76=float(np.median([x["dE76_median"] for x in out])), specs=out)
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "calibration.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "specs"}, indent=1))
    for x in out:
        print(f"{x['spec']:>10} scale {x['scale_vs_G']:.2f} corr {x['logY_corr']:.2f} dE {x['dE76_median']:.1f} "
              f"peak {x['peak_delta_model']:.3f}/{x['peak_delta_table']:.3f}")


if __name__ == "__main__":
    main()
