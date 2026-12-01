"""CDC1: one CD-R that tests the candidate colour routes at once. Writes a CD-DA track (bin/cue) and a layout.

Rings need no angle calibration: each ring holds one texture all the way round, so one flash photograph from
an off-axis pose sweeps every along-track delta on every ring. Radii come from the CMC CD-R geometry measured
on 2026-11-04 (r0 25.279 mm, pitch 1.5049 um at b = 277.66 nm); +-200 frames of along-track uncertainty move a
ring edge by < 0.3 um.

The audio track is laid out like DiscImageStudio's "delayed interleave": the 24 bytes meant for physical frame
k + 111 are written to F1 frames k + 111 - DELAY[j], so after the burner's CIRC they sit together. Samples are
written little-endian (DIS converts its big-endian F1 stream the same way before IMAPI). See ../REPORT.md.

  python -X utf8 compose_cdc1.py --out C:/dp-rel/cd-colour/cdc1      # writes cdc1.bin, .cue, .layout.json
  python -X utf8 compose_cdc1.py --check C:/dp-rel/cd-colour/cdc1   # channel check of an existing bin
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "sim"))
sys.path.insert(0, str(HERE.parents[2]))

import cdda  # noqa: E402
from discprobe import cd as core  # noqa: E402

R0_MM = 25.279
PITCH_UM = 1.5049
B_UM = 0.27766
FRAME_MM = 588 * B_UM / 1000.0
SHIFT = 111                       # DIS delayed interleave
SECTOR_FRAMES = 98

RING_START, RING_PITCH, GAP = 26.0, 1.38, 0.25
RINGS = [  # (id, kind, spec-or-params, question)
    ("A1", "tex", "AA", "reference, inner; DIS white; forced merging"),
    ("A2", "tex", "0D", "DIS black; long period, colour at small delta"),
    ("A3", "tex", "10", "merging-model discriminator (min-DSV vs no-DSV vs random)"),
    ("A4", "tex", "63", "DIS 4-level grey; merge-robust"),
    ("A5", "tex", "RND", "random data: background and route-C reference"),
    ("A6", "tex", "84C1E4C1", "atlas CD3 short-period champion"),
    ("A7", "tex", "8994", "atlas CD3 mid-period; parity control partner of A8"),
    ("A8", "hop", "8994", "same texture, phase hop every 4 frames: CIRC parity scrambled (pictures)"),
    ("A9", "tex", "A6", "merge-robust single byte, strong at delta 0.14-0.18"),
    ("A10", "tex", "8183", "forced-merge pair (burner cannot choose merging bits)"),
    ("A11", "tex", "AA", "reference, middle"),
    ("D2", "rad", dict(N=2, a="AA", b="0D"), "radial supergrating, period 2 tracks"),
    ("D3", "rad", dict(N=3, a="AA", b="0D"), "radial supergrating, period 3 tracks"),
    ("D4", "rad", dict(N=4, a="AA", b="0D"), "radial supergrating, period 4 tracks"),
    ("D5", "rad", dict(N=5, a="AA", b="0D"), "radial supergrating, period 5 tracks"),
    ("D7", "rad", dict(N=7, a="AA", b="0D"), "radial supergrating, period 7 tracks"),
    ("A12", "tex", "CD", "merging-model discriminator (random merging kills it)"),
    ("A13", "tex", "0C5DCD", "merging-model discriminator (atlas)"),
    ("A14", "tex", "AA", "reference, outer"),
]
ARROW = dict(r_in=52.5, r_out=56.3, half_width_mm=5.0, ring_spec="AA")


def layout():
    rings = []
    r = RING_START
    for rid, kind, spec, why in RINGS:
        rings.append(dict(id=rid, kind=kind, spec=spec, r_in=round(r, 4), r_out=round(r + RING_PITCH - GAP, 4), why=why))
        r += RING_PITCH
    return rings


def radius(frame):
    """Physical frame index from the track start (float ok) -> radius mm."""
    return np.sqrt(R0_MM ** 2 + np.asarray(frame, np.float64) * (PITCH_UM / 1000.0) * FRAME_MM / math.pi)


def total_frames():
    return int(math.ceil(math.pi * (ARROW["r_out"] ** 2 - R0_MM ** 2) / ((PITCH_UM / 1000.0) * FRAME_MM)))


def _hash_bytes(k, j, salt):
    x = (k.astype(np.uint64) * np.uint64(24) + j.astype(np.uint64) + np.uint64(salt)) * np.uint64(0x9E3779B97F4A7C15)
    x ^= x >> np.uint64(30)
    x *= np.uint64(0xBF58476D1CE4E5B9)
    x ^= x >> np.uint64(27)
    x *= np.uint64(0x94D049BB133111EB)
    x ^= x >> np.uint64(31)
    return (x & np.uint64(255)).astype(np.uint8)


def _seq(spec):
    return np.frombuffer(bytes.fromhex(spec), np.uint8)


def design(k, rings):
    """Bytes [len(k), 24] for physical frames k (F2 data slots in DATA_SLOTS order). k are physical frames."""
    k = np.asarray(k, np.int64)
    out = np.empty((len(k), 24), np.uint8)
    j = np.broadcast_to(np.arange(24), out.shape)
    kk = np.broadcast_to(k[:, None], out.shape)
    out[:] = _hash_bytes(kk, j, 1)                         # RND everywhere first (gaps, inside)
    r = radius(k)
    slot_phase = k[:, None] * 32 + core.DATA_SLOTS[None, :]
    for ring in rings:
        m = (r >= ring["r_in"]) & (r < ring["r_out"])
        if not m.any():
            continue
        if ring["kind"] == "tex":
            if ring["spec"] == "RND":
                continue
            s = _seq(ring["spec"])
            out[m] = s[slot_phase[m] % len(s)]
        elif ring["kind"] == "hop":
            s = _seq(ring["spec"])
            out[m] = s[(slot_phase[m] + (k[m] // 4)[:, None]) % len(s)]
        elif ring["kind"] == "rad":
            p = ring["spec"]
            rev = np.floor((r[m] - R0_MM) / (PITCH_UM / 1000.0)).astype(np.int64)
            a = (rev % p["N"]) == 0
            sa, sb = _seq(p["a"]), _seq(p["b"])
            sp = slot_phase[m]
            block = np.where(a[:, None], sa[sp % len(sa)], sb[sp % len(sb)])
            out[m] = block
    # arrow: AA band with an RND triangle at angle 0 (the burn's own start angle defines 12 o'clock)
    m = (r >= ARROW["r_in"]) & (r < ARROW["r_out"])
    if m.any():
        s = _seq(ARROW["ring_spec"])
        theta = 2 * math.pi * (r[m] - R0_MM) / (PITCH_UM / 1000.0)
        ang = (theta + math.pi) % (2 * math.pi) - math.pi
        half = ARROW["half_width_mm"] * (ARROW["r_out"] - r[m]) / (ARROW["r_out"] - ARROW["r_in"]) / r[m]
        inside = np.abs(ang) <= half
        aa = s[slot_phase[m] % len(s)]
        out[m] = np.where(inside[:, None], out[m], aa)
    return out


def f1_rows(n0, n1, rings):
    """F1 rows n0..n1-1 of the track. CIRC moves F1 row n, column INPUT_SLOT[j] to physical frame n + DELAY[j]
    (data slot DATA_SLOTS[j]); so that byte is design(n + DELAY[j])[j]. This is DIS's delayed interleave
    (DIS numbers the target frame t = n + DELAY[j] - 111)."""
    n = np.arange(n0, n1)
    rows = np.empty((len(n), 24), np.uint8)
    k0 = n0 + int(core.DELAY.min())
    d = design(np.arange(k0, n1 + int(core.DELAY.max())), rings)
    for j in range(24):
        rows[:, core.INPUT_SLOT[j]] = d[n + int(core.DELAY[j]) - k0, j]
    return rows


TOTAL_DESIGN = 0


def build(out):
    global TOTAL_DESIGN
    rings = layout()
    TOTAL_DESIGN = total_frames()
    rows_total = TOTAL_DESIGN
    sectors = int(math.ceil(rows_total / SECTOR_FRAMES))
    rows_total = sectors * SECTOR_FRAMES
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    binp = out.with_suffix(".bin")
    if binp.exists():
        raise SystemExit(f"{binp} exists; refusing to overwrite")
    h = hashlib.sha256()
    chunk = 98 * 4096
    with open(binp, "wb") as fh:
        for n0 in range(0, rows_total, chunk):
            n1 = min(n0 + chunk, rows_total)
            be = f1_rows(n0, n1, rings).reshape(-1)          # big-endian F1 order (DIS RAW)
            le = be.reshape(-1, 2)[:, ::-1].reshape(-1)      # IMAPI / CUE BINARY little-endian samples
            b = le.tobytes()
            fh.write(b)
            h.update(b)
    cue = out.with_suffix(".cue")
    cue.write_text(f'FILE "{binp.name}" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n', encoding="ascii")
    meta = dict(name="CDC1", sectors=sectors, bytes=binp.stat().st_size, sha256=h.hexdigest(),
                geometry=dict(r0_mm=R0_MM, pitch_um=PITCH_UM, b_um=B_UM, source="CMC CD-R timing 2026-11-04 (KNOWLEDGE.md §12)"),
                mapping="DIS delayed interleave: design for physical frame k+111 -> F1 frames k+111-DELAY[j]; little-endian samples",
                rings=rings, arrow=ARROW, ring_pitch_mm=RING_PITCH, gap_mm=GAP,
                note="12 o'clock = angle 0 of the burn = the RND arrow; textures use the physical slot phase (frame*32+slot).")
    out.with_suffix(".layout.json").write_text(json.dumps(meta, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in meta.items() if k != "rings"}, indent=1))
    return meta


def check(out, windows=240, seed=7):
    """Re-read the bin, run the burner's CIRC on it and compare every data slot with the design."""
    global TOTAL_DESIGN
    out = Path(out)
    meta = json.loads(out.with_suffix(".layout.json").read_text(encoding="utf8"))
    rings = meta["rings"]
    TOTAL_DESIGN = total_frames()
    raw = np.memmap(out.with_suffix(".bin"), np.uint8, "r")
    rows = len(raw) // 24
    rng = np.random.default_rng(seed)
    starts = np.r_[rng.integers(SHIFT + 200, rows - 600, windows), [SHIFT + 200, rows - 600]]
    mism = slots = 0
    efm_ok = 0
    per_ring = {r["id"]: [0, 0] for r in rings}
    bias_max = 0.0
    for s in starts:
        a = s - 130
        le = np.asarray(raw[a * 24:(s + 400) * 24]).reshape(-1, 2)[:, ::-1].reshape(-1, 24)   # back to F1 (BE)
        f2 = cdda.circ(le)[130:]                       # physical frames s .. s+399
        phys = np.arange(s, s + 400)
        want = design(phys, rings)
        got = f2[:, core.DATA_SLOTS]
        mism += int((got != want).sum())
        slots += got.size
        r = radius(phys)
        for ring in rings:
            m = (r >= ring["r_in"] + 0.02) & (r < ring["r_out"] - 0.02)
            if m.any() and ring["kind"] == "tex" and ring["spec"] != "RND":
                sq = _seq(ring["spec"])
                exp = sq[(phys[m, None] * 32 + core.DATA_SLOTS[None, :]) % len(sq)]
                per_ring[ring["id"]][0] += int((got[m] == exp).all(1).sum())
                per_ring[ring["id"]][1] += int(m.sum())
        lv = cdda.efm_levels(f2[:60], "mindsv", 0, start_frame=int(s))
        runs = np.diff(np.flatnonzero(np.diff(lv) != 0))
        efm_ok += int(runs.min() >= 3 and runs.max() <= 11)
        bias = np.abs(np.convolve(lv.astype(float), np.ones(512) / 512, "valid"))
        bias_max = max(bias_max, float((bias > 0.125).mean()))
    res = dict(windows=len(starts), data_slots_checked=slots, data_slot_mismatches=mism,
               efm_windows_legal=f"{efm_ok}/{len(starts)}", worst_window_F512=bias_max,
               ring_frames_exact={k: v for k, v in per_ring.items() if v[1]},
               sectors=meta["sectors"], capacity_note="CMC 80-min CD-R: 359,849 sectors ATIP; IMAPI accepted 359,600 for data")
    out.with_suffix(".check.json").write_text(json.dumps(res, indent=1), encoding="utf8")
    print(json.dumps(res, indent=1))
    return res


def preview(out, size=1400):
    """Design preview: each ring coloured by id, RND grey, arrow visible. Not a colour prediction."""
    from PIL import Image, ImageDraw
    global TOTAL_DESIGN
    TOTAL_DESIGN = total_frames()
    rings = layout()
    img = Image.new("RGB", (size, size), (20, 20, 24))
    px = np.zeros((size, size, 3), np.uint8)
    c = size / 2
    yy, xx = np.mgrid[0:size, 0:size]
    rr = np.hypot(xx - c, yy - c) / (size / 2) * 60.0
    ang = np.arctan2(xx - c, -(yy - c))                    # 0 at top, clockwise
    pal = {}
    rng = np.random.default_rng(3)
    for ring in rings:
        pal[ring["id"]] = tuple(int(v) for v in rng.integers(60, 230, 3))
    px[(rr > R0_MM) & (rr < ARROW["r_out"])] = (90, 90, 90)
    for ring in rings:
        m = (rr >= ring["r_in"]) & (rr < ring["r_out"])
        px[m] = pal[ring["id"]]
        if ring["kind"] == "rad":
            px[m & ((np.floor(rr * 4) % 2) == 0)] = (np.array(pal[ring["id"]]) * 0.7).astype(np.uint8)
    m = (rr >= ARROW["r_in"]) & (rr < ARROW["r_out"])
    half = ARROW["half_width_mm"] * (ARROW["r_out"] - rr) / (ARROW["r_out"] - ARROW["r_in"]) / np.maximum(rr, 1)
    px[m] = (200, 200, 200)
    px[m & (np.abs(ang) <= half)] = (90, 90, 90)
    img = Image.fromarray(px)
    d = ImageDraw.Draw(img)
    for i, ring in enumerate(rings):
        rm = (ring["r_in"] + ring["r_out"]) / 2 / 60.0 * (size / 2)
        a = math.radians(200 + (i % 2) * 8)
        d.text((c + rm * math.sin(a) - 10, c - rm * math.cos(a) - 6), ring["id"], fill=(255, 255, 255))
    d.text((10, 10), "CDC1 layout (ids, not colours). Grey = RND. Arrow = RND notch at 12 o'clock.", fill=(255, 255, 255))
    p = HERE / "sim" / "figs" / "cdc1_layout.png"
    p.parent.mkdir(exist_ok=True)
    img.save(p)
    print(p)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--check")
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    if a.preview:
        preview(a.out)
    if a.out and not a.preview:
        build(a.out)
    if a.check:
        check(a.check)
