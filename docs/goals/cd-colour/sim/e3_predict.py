"""E3: predictions for the CDC1 test-disc rings, per merging strategy, and the byte-order probe choice.

Writes out/e3.json and figs/cdc1_predictions.png (swatches: rows = ring texture x merging strategy,
columns = along-track delta). Display: XYZ -> linear sRGB, x6 exposure, gamma 2.2 (a viewing aid only).
"""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import cdda
import optics as o

HERE = Path(__file__).resolve().parent
G = json.loads((HERE / "out" / "calibration.json").read_text())["G"]
DELTAS = np.round(np.arange(0.04, 0.4001, 0.01), 3)
STRATS = ("mindsv", "zero", "random")
M = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])

RINGS = ["AA", "0D", "10", "63", "RND", "84C1E4C1", "8994", "8994~hop", "A6", "8183", "CD", "0C5DCD"]


def swap_pairs(spec):
    b = bytes.fromhex(spec)
    return bytes(b[i ^ 1] for i in range(len(b))).hex().upper()


def design_fn(name, seed=0):
    rng = np.random.default_rng(seed)
    if name == "RND":
        return lambda n: rng.integers(0, 256, (n, 24), dtype=np.uint8)
    if name.endswith("~hop"):
        spec = name[:-4]
        k = len(spec) // 2

        def fn(n):
            # same texture, its phase advanced by one byte every 4 frames: spectrum kept, CIRC parity scrambled
            seq = np.frombuffer(bytes.fromhex(spec), np.uint8)
            f = np.arange(n)[:, None]
            idx = f * 32 + cdda.core.DATA_SLOTS[None, :] + (f // 4)
            return seq[idx % k]
        return fn
    return lambda n: cdda.repeat_design(name, n)


def curve(args):
    name, strategy = args
    f2 = cdda.steady_f2(design_fn(name), 392)
    lv = cdda.efm_levels(f2, strategy, 0)
    f, p = o.psd(lv, "cd")
    xyz, labv = o.colour((f, p), DELTAS, "cd", gain=G)
    return name, strategy, xyz, labv


def display(xyz):
    rgb = np.clip(xyz @ M.T * 6.0, 0, 1)
    return rgb ** (1 / 2.2)


def byte_order_probe(cands):
    best = []
    jobs = []
    for s in cands:
        jobs += [(s, "mindsv"), (swap_pairs(s), "mindsv")]
    with ProcessPoolExecutor(11) as ex:
        res = {(n, st): (x, l) for n, st, x, l in ex.map(curve, jobs)}
    for s in cands:
        a, b = res[(s, "mindsv")][1], res[(swap_pairs(s), "mindsv")][1]
        sel = (DELTAS >= 0.1) & (DELTAS <= 0.3)
        best.append((float(np.median(np.linalg.norm(a[sel] - b[sel], axis=1))), s, swap_pairs(s)))
    best.sort(reverse=True)
    return best


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    e2 = json.loads((HERE / "out" / "e2.json").read_text())
    four = [k for k, v in e2["cd"].items() if len(k) == 8 and v["merge_dE"] < 15]
    probe = byte_order_probe(four)
    s_probe = probe[0][1]
    rings = list(RINGS)   # byte-order probe too weak (see byte_order_probe), not on the disc
    jobs = [(r, st) for r in rings for st in STRATS]
    with ProcessPoolExecutor(11) as ex:
        res = list(ex.map(curve, jobs))
    out = dict(G=G, deltas=DELTAS.tolist(), byte_order_probe=probe[:8], rings=rings, curves=[])
    for name, st, xyz, labv in res:
        C = np.hypot(labv[:, 1], labv[:, 2])
        out["curves"].append(dict(name=name, strategy=st, xyz=np.round(xyz, 5).tolist(), lab=np.round(labv, 2).tolist(),
                                  Ymax=float(xyz[:, 1].max()), delta_Ymax=float(DELTAS[xyz[:, 1].argmax()]),
                                  Cmax=float(C.max()), delta_Cmax=float(DELTAS[C.argmax()])))
    # merge discrimination: pairwise dE between strategies per ring (median over 0.08-0.30)
    sel = (DELTAS >= 0.08) & (DELTAS <= 0.30)
    disc = {}
    for r in rings:
        labs = {c["strategy"]: np.array(c["lab"]) for c in out["curves"] if c["name"] == r}
        disc[r] = {f"{a}-{b}": float(np.median(np.linalg.norm(labs[a][sel] - labs[b][sel], axis=1)))
                   for i, a in enumerate(STRATS) for b in STRATS[i + 1:]}
    out["merge_discrimination_dE_median"] = disc
    (HERE / "out" / "e3.json").write_text(json.dumps(out))

    fig, ax = plt.subplots(figsize=(12, 0.32 * len(rings) * 3 + 1.2))
    img = np.zeros((len(rings) * 3, len(DELTAS), 3))
    labels = []
    for i, r in enumerate(rings):
        for j, st in enumerate(STRATS):
            c = next(c for c in out["curves"] if c["name"] == r and c["strategy"] == st)
            img[i * 3 + j] = display(np.array(c["xyz"]))
            labels.append(f"{r} [{st}]")
    ax.imshow(img, aspect="auto", interpolation="nearest", extent=(DELTAS[0] - 0.005, DELTAS[-1] + 0.005, len(labels), 0))
    ax.set_yticks(np.arange(len(labels)) + 0.5)
    ax.set_yticklabels(labels, fontsize=7)
    for k in range(1, len(rings)):
        ax.axhline(3 * k, color="w", lw=1.5)
    ax.set_xlabel("along-track delta (flash at camera); 1 degree of tilt ~ 0.035")
    ax.set_title("CDC1 ring textures: predicted colour vs delta, three merging-bit models (simulation, not measured)")
    (HERE / "figs").mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(HERE / "figs" / "cdc1_predictions.png", dpi=130)
    print("byte-order probe:", probe[:5])
    for r in rings:
        print(f"{r:>12}", {k: round(v, 1) for k, v in disc[r].items()},
              [(c["strategy"], round(c["Ymax"], 3), c["delta_Ymax"], round(c["Cmax"], 1), c["delta_Cmax"]) for c in out["curves"] if c["name"] == r])


if __name__ == "__main__":
    main()
