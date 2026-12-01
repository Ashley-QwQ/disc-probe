"""Summarise out/e2.json: per pose, the colours each library can reach (hue bins, chroma, lightness, hull area)."""
import json
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "out" / "e2.json").read_text())
poses = d["poses"]
BINS = 12


def table(lab_list):
    lab = np.array([x for x in lab_list if np.all(np.isfinite(x))])
    if len(lab) < 3:
        return None
    C = np.hypot(lab[:, 1], lab[:, 2])
    h = np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360
    best = []
    for b in range(BINS):
        m = (h >= b * 360 / BINS) & (h < (b + 1) * 360 / BINS)
        best.append(float(C[m].max()) if m.any() else 0.0)
    try:
        area = ConvexHull(lab[:, 1:]).volume
    except Exception:
        area = 0.0
    return dict(n=len(lab), hull_ab=float(area), bins=best, bins_over_15=int(sum(c > 15 for c in best)),
                Lmax=float(lab[:, 0].max()), Cmax=float(C.max()))


def main():
    out = {}
    cd = d["cd"]
    robust = {k: v for k, v in cd.items() if v["merge_dE"] <= 5}
    print(f"cd textures {len(cd)}, robust to merging (max dE76 <= 5 at all poses): {len(robust)}")
    by_kind = {}
    for k, v in robust.items():
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1
    print("robust by kind", by_kind)
    hdr = "pose  lib          n  hull_ab  bins>15  Lmax   Cmax   max C per 30deg hue bin (0=red,90=yellow,180=green,270=blue)"
    print(hdr)
    for i, p in enumerate(poses):
        rows = {
            "dvd": table([v["lab"][i] for v in d["dvd"].values()]),
            "cd_all": table([v["lab"][i] for v in cd.values()]),
            "cd_robust": table([v["lab"][i] for k, v in cd.items() if v["merge_dE_by_pose"][i] <= 5]),
        }
        out[p] = rows
        for name, r in rows.items():
            if r is None:
                print(f"{p:5.3f} {name:10} none")
                continue
            print(f"{p:5.3f} {name:10} {r['n']:4d} {r['hull_ab']:8.0f} {r['bins_over_15']:5d} {r['Lmax']:6.1f} {r['Cmax']:6.1f}   "
                  + " ".join(f"{c:3.0f}" for c in r["bins"]))
    # best robust CD texture per hue bin at the CD-natural poses
    picks = {}
    for i, p in enumerate(poses):
        if p > 0.30:
            continue
        sel = []
        for b in range(BINS):
            best, arg = 0, None
            for k, v in cd.items():
                if v["merge_dE_by_pose"][i] > 5:
                    continue
                L, a, bb = v["lab"][i]
                C = np.hypot(a, bb)
                h = np.degrees(np.arctan2(bb, a)) % 360
                if b * 30 <= h < (b + 1) * 30 and C > best:
                    best, arg = C, k
            sel.append((b * 30, arg, round(best, 1)))
        picks[p] = sel
    (HERE / "out" / "e2_summary.json").write_text(json.dumps(dict(tables={str(k): v for k, v in out.items()},
                                                                  robust_picks={str(k): v for k, v in picks.items()})))
    for p, sel in picks.items():
        print(p, [(h, k, c) for h, k, c in sel if k])


if __name__ == "__main__":
    main()
