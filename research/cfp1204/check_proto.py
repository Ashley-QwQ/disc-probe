"""Score the composed CFP-A layers (after pruning to <= 4 lines + black) with the comparison viewer.

  CFP_VEIL=0.015 python -X utf8 -B research/cfp1204/check_proto.py LAYERS_DIR
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cfp_model import line_response, srgb_to_xyz  # noqa: E402
from compare import dcs_materials, hold_metrics  # noqa: E402


def main(folder):
    from PIL import Image
    import skimage.data as sd
    z = np.load(Path(folder) / "layers.npz")
    pool = line_response(z["periods_cb"].astype(float))
    pool = np.concatenate([pool, np.zeros((1,) + pool.shape[1:])])          # black = no diffraction (veil only)
    out = {}
    for name in ("robust", "single", "ladder"):
        x0, y1, px, W, H = z[f"{name}__canvas"]
        n = int(W)
        s = (np.arange(n) + .5) * px
        x, y = np.meshgrid(x0 + s, y1 - s)
        xy = np.c_[x.ravel(), y.ravel()]
        src = sd.astronaut()[30:290, 120:380]
        t = srgb_to_xyz((np.asarray(Image.fromarray(src).resize((n, n), Image.LANCZOS), float) / 255).reshape(-1, 3))
        if name == "ladder":
            mats = dcs_materials(z[f"{name}__d0"].ravel().astype(float))
            C = np.einsum("pc,pcij->pij", z[f"{name}__bands"].reshape(-1, 3).astype(float), mats)
        else:
            idx = z[f"{name}__idx"].reshape(n * n, -1).astype(int)
            w = z[f"{name}__w"].reshape(n * n, -1).astype(float)
            idx[idx < 0] = len(pool) - 1
            C = np.einsum("pk,pkij->pij", w, pool[idx])
        h, _ = hold_metrics(C, t, xy, 1.5)
        out[name] = {k: round(v, 3) for k, v in h.items()}
        print(name, out[name], flush=True)
    (Path(folder) / f"check_veil{os.environ.get('CFP_VEIL', '0.049')}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
