"""Figure: reachable colour area (CIELAB a*b* hull) vs pose, CD-DA library vs DVD (A3 v3) library; a*b* clouds."""
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "out" / "e2.json").read_text())
s = json.loads((HERE / "out" / "e2_summary.json").read_text())["tables"]
P = d["poses"]
fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
for key, lab, st in (("dvd", "DVD library (A3 v3 x1.833)", "-o"), ("cd_all", "CD-DA library, min-DSV merging", "-s"),
                     ("cd_robust", "CD-DA, only textures within dE76 5 of all 3 merging models", "--^")):
    ax[0].plot(P, [s[str(p)][key]["hull_ab"] if s[str(p)][key] else 0 for p in P], st, label=lab)
ax[0].set_xlabel("along-track delta of the pose")
ax[0].set_ylabel("a*b* hull area (paper white = 100 L*)")
ax[0].legend(fontsize=7)
ax[0].set_title("How many colours one pose can show (simulation)")
for a, (name, pi) in zip(ax[1:], (("CD at delta 0.20", P.index(0.2)), ("DVD at delta 0.35", P.index(0.35)))):
    src = d["cd"] if name.startswith("CD") else d["dvd"]
    lab = np.array([v["lab"][pi] for v in src.values() if np.all(np.isfinite(v["lab"][pi]))])
    M = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    xyz = np.array([v["xyz"][pi] for v in src.values() if np.all(np.isfinite(v["xyz"][pi]))])
    col = np.clip(xyz @ M.T * 5, 0, 1) ** (1 / 2.2)
    a.scatter(lab[:, 1], lab[:, 2], c=col, s=10, edgecolors="none")
    a.set_xlim(-60, 80); a.set_ylim(-80, 70); a.axhline(0, c="0.8", lw=.5); a.axvline(0, c="0.8", lw=.5)
    a.set_xlabel("a*"); a.set_ylabel("b*"); a.set_title(f"{name}: {len(lab)} textures")
fig.tight_layout()
(HERE / "figs").mkdir(exist_ok=True)
fig.savefig(HERE / "figs" / "gamut_vs_pose.png", dpi=120)
print("ok")
