"""E5: search CD-DA textures for colours stable under all E2 merging models."""

import argparse
import json
import os
import random
import shutil
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from itertools import product, zip_longest
from pathlib import Path
from time import perf_counter

# A controller and up to three single-threaded CPU workers.
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import numpy as np

import cdda
import optics
from e2_analyse import BINS, table
from e2_gamut import FORCED, G, HERE, POSES, cd_job

TARGET = np.flatnonzero((POSES >= 0.10) & (POSES <= 0.25))
LIMIT = 5.0
QUICK_FRAMES = 40
PILOT_SIZE = 50
SEED = 1201
SOURCES = ("forced3", "forced4", "mixed2", "seed_mutation")
QUICK_COUNTS = (4000, 5000, 1400, 2400)
FULL_COUNTS = (390, 500, 170, 380)
BUDGET_SECONDS = 2 * 60 * 60
SERIES = ("e2_robust", "e2_e5_robust", "e2_all")


def load_e2():
    data = json.loads((HERE / "out/e2.json").read_text(encoding="utf-8"))
    if data["poses"] != POSES.tolist() or data["G"] != G:
        raise ValueError("E2 baseline and E5 must share poses and calibration")
    return data["cd"]


def robust(rows):
    return {spec: row for spec, row in rows.items() if row["merge_dE"] <= LIMIT}


def canonical(seq):
    """Use one representative per rotation and reduce repeated motifs."""
    for length in range(1, len(seq) + 1):
        if len(seq) % length == 0 and seq[:length] * (len(seq) // length) == seq:
            motif = seq[:length]
            return min(motif[i:] + motif[:i] for i in range(length))


def candidate_groups(e2):
    """Keep slot phase, but sample only one rotation of each new motif."""
    seen = {canonical(bytes.fromhex(spec)) for spec in e2}
    groups = {name: {} for name in SOURCES}
    rng = random.Random(SEED)

    def add(seq, source, seed=None):
        motif = canonical(seq)
        if motif not in seen:
            seen.add(motif)
            groups[source][motif.hex().upper()] = seed

    for seq in product(FORCED, repeat=3):
        add(bytes(seq), "forced3")
    for seq in product(FORCED, repeat=4):
        add(bytes(seq), "forced4")
    ordinary = sorted(set(range(256)) - set(FORCED))
    for seq in product(FORCED, ordinary):
        add(bytes(seq), "mixed2")

    seeds = robust(e2)
    # Also use strong E2 colours locally stable at their target pose as seeds.
    for i in TARGET:
        champions = {}
        for spec, row in e2.items():
            if row["merge_dE_by_pose"][i] > LIMIT:
                continue
            _, a, b = row["lab"][i]
            hue = int((np.degrees(np.arctan2(b, a)) % 360) // (360 / BINS))
            entry = (np.hypot(a, b), spec)
            if hue not in champions or entry > champions[hue]:
                champions[hue] = entry
        for chroma, spec in champions.values():
            if chroma >= 10:
                seeds[spec] = e2[spec]
    for spec in seeds:
        motif = bytes.fromhex(spec)
        for length in (3, 4, 6, 8, 12):
            if length % len(motif):
                continue
            seq = motif * (length // len(motif))
            for j in range(length):
                for value in range(256):
                    add(seq[:j] + bytes([value]) + seq[j + 1:], "seed_mutation", spec)

    result = {}
    for source, specs in groups.items():
        items = list(specs.items())
        rng.shuffle(items)
        if source == "mixed2":
            # Between a forced word and a word with at most one leading and
            # trailing zero, both data-to-data merges are forced to 000.
            items.sort(key=lambda item: not all(
                "1" in cdda.WORDS[value][:2] and "1" in cdda.WORDS[value][-2:]
                for value in bytes.fromhex(item[0])
            ))
        result[source] = items
    return result


def quick_job(spec):
    f2 = cdda.steady_f2(lambda n: cdda.repeat_design(spec, n), QUICK_FRAMES)
    levels = cdda.efm_levels(f2, "mindsv", 0)
    _, lab = optics.colour(levels, POSES[TARGET], "cd", gain=G)
    return lab[:, 1:].tolist()


def check_disk(checkpoint):
    paths = (HERE, checkpoint.parent) if checkpoint else (HERE,)
    for root in {path.anchor for path in paths}:
        if shutil.disk_usage(root).free < 3 * 1024**3:
            raise SystemExit(f"Disk free space below 3 GiB on {root}; search stopped.")


def save_checkpoint(path, data):
    temporary = path.with_suffix(".tmp")
    write_json(temporary, data, separators=(",", ":"))
    temporary.replace(path)


def evaluate(pool, job, specs, deadline=None, label=None, checkpoint=None):
    started = perf_counter()
    results = {}
    if checkpoint and checkpoint.exists():
        saved = json.loads(checkpoint.read_text(encoding="utf-8"))
        results = {spec: saved[spec] for spec in specs if spec in saved}
    cached = len(results)
    missing = [spec for spec in specs if spec not in results]
    for spec, result in zip(missing, pool.map(job, missing, chunksize=4)):
        results[spec] = result
        if label and len(results) % 100 == 0:
            check_disk(checkpoint)
            if checkpoint:
                save_checkpoint(checkpoint, results)
            if len(results) % 400 == 0:
                print(f"{label}: {len(results)}/{len(specs)}", flush=True)
        if deadline is not None and perf_counter() >= deadline:
            # Windows uses spawned workers. Already queued chunks finish at
            # pool shutdown, so leave time between this cutoff and two hours.
            break
    if checkpoint:
        check_disk(checkpoint)
        save_checkpoint(checkpoint, results)
    return {spec: results[spec] for spec in specs if spec in results}, perf_counter() - started, cached


def benchmark(pool, groups):
    specs = [
        groups[SOURCES[i % len(SOURCES)]][i // len(SOURCES)][0]
        for i in range(PILOT_SIZE)
    ]
    _, quick_seconds, _ = evaluate(pool, quick_job, specs)
    print(f"Pilot: {PILOT_SIZE} quick in {quick_seconds:.2f} s", flush=True)
    _, full_seconds, _ = evaluate(pool, cd_job, specs)
    print(f"Pilot: {PILOT_SIZE} full in {full_seconds:.2f} s", flush=True)
    return dict(size=PILOT_SIZE, quick_seconds=quick_seconds, full_seconds=full_seconds)


def hue_chroma(ab):
    chroma = np.linalg.norm(ab, axis=-1)
    hue = np.degrees(np.arctan2(ab[..., 1], ab[..., 0])) % 360
    return hue, chroma


def shortlist(ab, baseline, count):
    """Interleave the strongest hue-bin and hull-support candidates across poses."""
    hue, chroma = hue_chroma(ab)
    base_hue, base_chroma = hue_chroma(baseline)
    dirs = np.deg2rad(np.arange(0, 360, 15))
    unit = np.stack([np.cos(dirs), np.sin(dirs)])
    projections = ab @ unit
    base_support = (baseline @ unit).max(axis=0)
    queues = ([], [])

    def add(ids, scores, floor):
        order = ids[np.argsort(-scores[ids], kind="stable")]
        reaches = scores[order] > floor
        queues[0].append(deque(order[reaches]))
        queues[1].append(deque(order[~reaches]))

    for pose in range(len(TARGET)):
        for first in range(0, 360, 360 // BINS):
            mask = (hue[:, pose] >= first) & (hue[:, pose] < first + 360 / BINS)
            base_mask = (base_hue[:, pose] >= first) & (base_hue[:, pose] < first + 360 / BINS)
            add(np.flatnonzero(mask), chroma[:, pose], base_chroma[base_mask, pose].max(initial=0))
        for direction in range(len(dirs)):
            add(np.arange(len(ab)), projections[:, pose, direction], base_support[pose, direction])

    selected = {}
    for tier in queues:
        active = deque(queue for queue in tier if queue)
        while active and len(selected) < count:
            queue = active.popleft()
            while queue and queue[0] in selected:
                queue.popleft()
            if queue:
                selected[queue.popleft()] = None
                active.append(queue)
    return list(selected)


def search(pool, groups, e2, pilot, started, checkpoint_dir):
    projected = (sum(QUICK_COUNTS) * pilot["quick_seconds"] + sum(FULL_COUNTS) * pilot["full_seconds"]) / PILOT_SIZE
    scale = min(1.0, (0.8 * BUDGET_SECONDS - (perf_counter() - started)) / projected)
    print(f"Estimated search time: {projected * scale / 60:.1f} min", flush=True)

    samples = [items[:int(count * scale)] for items, count in zip(groups.values(), QUICK_COUNTS)]
    # Interleave sources to retain coverage if the measured pace changes.
    quick_specs = [item[0] for batch in zip_longest(*samples) for item in batch if item is not None]
    # Keep at least 15 minutes for full evaluation even if the short pass slows down.
    quick_checkpoint = checkpoint_dir / "e5-quick.json" if checkpoint_dir else None
    screened, quick_seconds, quick_cached = evaluate(
        pool, quick_job, quick_specs, started + BUDGET_SECONDS - 900, "Quick", quick_checkpoint
    )
    print(f"Quick complete: {len(screened)} ({quick_cached} cached) in {quick_seconds:.2f} s", flush=True)

    baseline = np.array([row["lab"] for row in robust(e2).values()])[:, TARGET, 1:]
    selected = {}
    by_source = []
    for source, items, count in zip(SOURCES, samples, FULL_COUNTS):
        scored = [(spec, seed) for spec, seed in items if spec in screened]
        indices = shortlist(np.array([screened[spec] for spec, _ in scored]), baseline, int(count * scale)) if scored else []
        specs = []
        for i in indices:
            spec, seed = scored[i]
            selected[spec] = {"source": source, **({"seed": seed} if seed else {})}
            specs.append(spec)
        by_source.append(specs)
    full_specs = [spec for batch in zip_longest(*by_source) for spec in batch if spec is not None]
    full_checkpoint = checkpoint_dir / "e5-full.json" if checkpoint_dir else None
    full, full_seconds, full_cached = evaluate(
        pool, cd_job, full_specs, started + BUDGET_SECONDS - 120, "Full", full_checkpoint
    )
    print(f"Full complete: {len(full)} ({full_cached} cached) in {full_seconds:.2f} s", flush=True)
    rows = {spec: {"spec": spec, **selected[spec], **row} for spec, (_, row) in full.items()}
    timings = dict(pilot=pilot, quick_seconds=quick_seconds, full_seconds=full_seconds,
                   compute_seconds=perf_counter() - started, projected_search_seconds=projected * scale,
                   workers=3, quick_frames=QUICK_FRAMES, full_frames=196, seed=SEED,
                   quick_cached=quick_cached, full_cached=full_cached)
    counts = dict(pool={s: len(v) for s, v in groups.items()},
                  quick={s: sum(k in screened for k, _ in v) for s, v in zip(SOURCES, samples)},
                  full=dict(Counter(r["source"] for r in rows.values())),
                  robust=dict(Counter(r["source"] for r in robust(rows).values())))
    return rows, timings, counts


def summarize(e2, rows):
    e2_robust = robust(e2)
    e5_robust = robust(rows)
    libraries = (e2_robust, e2_robust | e5_robust, e2)
    result = {}
    for i, pose in enumerate(POSES):
        result[str(pose)] = {name: table([row["lab"][i] for row in library.values()])
                             for name, library in zip(SERIES, libraries)}
        # Historical E2 table used a separate robust subset at each pose.
        local = table([row["lab"][i] for row in e2.values() if row["merge_dE_by_pose"][i] <= LIMIT])
        result[str(pose)]["e2_pose_robust_hull_ab"] = local["hull_ab"]
    return result


def plot_gamut(tables, destination):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = ("E2 robust", "E2 + E5 robust", "E2 all")
    styles = (("#005a86", "--", "o"), ("#a44b1d", "-", "s"), ("#565c61", ":", "^"))
    fig = plt.figure(figsize=(12, 8), layout="constrained")
    grid = fig.add_gridspec(2, 3, height_ratios=[1, 1.25])
    ax = fig.add_subplot(grid[0, :])
    plot_bins = []
    for name, label, (color, line, marker) in zip(SERIES, labels, styles):
        stats = [row[name] for row in tables.values()]
        ax.plot(POSES, [row["hull_ab"] for row in stats], label=label,
                color=color, linestyle=line, marker=marker, markersize=4)
        plot_bins.append(np.array([row["bins"] for row in stats]))
    ax.axvspan(POSES[TARGET[0]], POSES[TARGET[-1]], color="#eeeeee", zorder=0)
    ax.set(xlabel=r"Along-track pose $\delta_t$", ylabel=r"$a^*b^*$ convex hull area",
           ylim=(0, None), title="CD-DA colour gamut by pose (simulation)")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="upper right")

    panels = []
    chroma_max = max(bins.max() for bins in plot_bins)
    for j, (label, bins) in enumerate(zip(labels, plot_bins)):
        panel = fig.add_subplot(grid[1, j], sharey=panels[0] if panels else None)
        panels.append(panel)
        image = panel.imshow(bins, aspect="auto", cmap="cividis", vmin=0, vmax=chroma_max)
        panel.set(title=label, xlabel="Hue bin start (degrees)", xticks=np.arange(BINS),
                  xticklabels=np.arange(BINS) * 30, yticks=np.arange(len(POSES)),
                  yticklabels=[f"{pose:g}" for pose in POSES])
        panel.tick_params(axis="x", labelrotation=45)
        panel.tick_params(axis="y", labelleft=j == 0)
    panels[0].set_ylabel(r"Along-track pose $\delta_t$")
    fig.colorbar(image, ax=panels, label=r"Maximum chroma $C^*_{ab}$", shrink=0.86)
    fig.savefig(destination, dpi=160)
    plt.close(fig)


def write_json(path, data, **formatting):
    path.write_text(json.dumps(data, allow_nan=False, **formatting) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot-only", action="store_true", help="time 50 candidates in each stage")
    parser.add_argument("--checkpoint-dir", type=Path, help="reuse E5 phase results from a temporary directory")
    args = parser.parse_args()
    checkpoint_dir = args.checkpoint_dir.resolve() if args.checkpoint_dir else None
    check_disk(checkpoint_dir)
    if checkpoint_dir:
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
    started = perf_counter()
    e2 = load_e2()
    groups = candidate_groups(e2)
    print({name: len(items) for name, items in groups.items()}, flush=True)
    with ProcessPoolExecutor(max_workers=3) as pool:
        pilot = benchmark(pool, groups)
        if args.pilot_only:
            return
        rows, timings, counts = search(pool, groups, e2, pilot, started, checkpoint_dir)

    tables = summarize(e2, rows)
    write_json(HERE / "out/e5.json", dict(G=G, poses=POSES.tolist(), cd=rows), separators=(",", ":"))
    write_json(HERE / "out/e5_summary.json", dict(G=G, poses=POSES.tolist(), target_poses=POSES[TARGET].tolist(),
                                                 robust_max_dE=LIMIT, hue_bin_edges=list(range(0, 361, 30)),
                                                 timings=timings, counts=counts, tables=tables), indent=2)
    plot_gamut(tables, HERE / "figs/e5_robust_gamut.png")
    print(f"Robust: {len(robust(rows))}/{len(rows)} new textures", flush=True)


if __name__ == "__main__":
    main()
