"""Burnable DVD image of a picture, placed with a measured geometry (u = r0/b, v = p/b).

Every byte group of every sector gets the picture's value at its position on the
disc: dark groups are recorded as one texture (A5), light ones as another. Positions
come from the same model the `geo` ladder fits,

    Theta(n) = 2n / (S + u),  S = sqrt(u^2 + v n / pi),  radius = b * S,

so u and v fix every angle exactly; the assumed bit length b only scales the picture
uniformly, which cannot bend a line. The disc turns counter-clockwise as seen by the
optical head (ECMA-267), so seen from the data side the track angle runs clockwise:
the picture is drawn in data-side view with y up, and its rotation on the disc is
arbitrary.
"""

from __future__ import annotations

import json
import math
import os
import re
from functools import lru_cache

import numpy as np

from . import dvd, iso9660
from .qos import keep_full_speed
from .calib import GROUP_BYTES, SECTOR_BITS, SECTOR_BITS_BD, sector_bits

CELL_MM = 0.02
HALF_MM = 60.0
SIZE = int(2 * HALF_MM / CELL_MM)
# The cell sizes a design may have, in micrometres, and its side in cells. 20 um is the default;
# 10 and 5 um were checked under a microscope on an LTVA1 burn (lines part at 5 um, a 10 um
# checkerboard is clear). The cell size is the design's: a square array of one of these sides.
CELL_SIDES = {20: 6000, 10: 12000, 5: 24000}


def cell_mm(design) -> float:
    """The cell size of a design, from its side: the array always spans the 120 mm disc."""
    return 2 * HALF_MM / design.shape[0]


def group_bytes(design, media: str = "dvd") -> int:
    """Sampling step from this design's grid, never from the default CELL_MM.

    20 um keeps the legacy 16 bytes on DVD and BD. A finer grid takes the
    largest power-of-two step whose track length stays below half a cell:
    DVD 2 bytes at 10 um (16 channel bits a byte, 4.27 um; a pair that straddles
    a sync code spans 48 bits, each byte still within 3.2 um of the sample) and
    1 byte at 5 um; BD 4 / 2 bytes (its sector's track in equal slices).
    """
    cell = cell_mm(design)
    if cell > .010 + 1e-12:
        return GROUP_BYTES
    byte_mm = SECTOR_BITS_BD / dvd.SECTOR_BYTES * .0000745 if media == "bd" else 16 * .00013333
    step = GROUP_BYTES
    while step > 1 and step * byte_mm >= cell / 2:
        step //= 2
    return step


def check_cells(design, cell_um: int | None = None) -> int:
    """The design's cell size in um, if it is one of CELL_SIDES (and the one asked for, if any)."""
    n = design.shape[0]
    um = next((u for u, side in CELL_SIDES.items() if side == n), None)
    if design.ndim != 2 or design.shape[1] != n or um is None:
        raise ValueError("a design is a square array of " + ", ".join(f"{s} x {s} ({u} um cells)" for u, s in CELL_SIDES.items()))
    if cell_um is not None and cell_um != um:
        raise ValueError(f"the design has {um} um cells ({n} x {n}), not {cell_um} um")
    return um


def _grid_coords(size: int = SIZE):
    c = (np.arange(size) + 0.5) * (2 * HALF_MM / size) - HALF_MM
    return c[None, :], -c[:, None]  # x right, y up


def grid_design(r_min=24.5, r_max=56.0, spacing=5.0, line=0.3, size: int = SIZE) -> np.ndarray:
    """True = dark. Cartesian grid, radial lines every 30 degrees, circles every
    spacing mm, and a block letter F (asymmetric, so a mirrored burn is obvious)."""
    x, y = _grid_coords(size)
    half = line / 2
    near = lambda v: np.abs((v + spacing / 2) % spacing - spacing / 2) < half
    dark = near(x) | near(y)
    # Letter F, 10 mm tall, in the upper half (stroke 1.2 mm).
    fx, fy, s = -3.0, 33.0, 1.2
    dark |= (x >= fx) & (x < fx + s) & (y >= fy) & (y < fy + 10)
    dark |= (x >= fx) & (x < fx + 6) & (y >= fy + 10 - s) & (y < fy + 10)
    dark |= (x >= fx) & (x < fx + 4.5) & (y >= fy + 5 - s / 2) & (y < fy + 5 + s / 2)
    for start in range(0, size, 64):
        rows = slice(start, start + 64)
        r = np.hypot(x, y[rows])
        dark[rows] |= np.abs(r - np.round(r / spacing) * spacing) < half
        # Only the two adjacent spokes can be closest. Keep the original
        # 0..330 angles and wrap arithmetic on both sides of a tie.
        th = np.degrees(np.arctan2(y[rows], x))
        lower = np.floor(th / 30) * 30
        lower[lower < 0] += 360
        upper = np.where(lower == 330, 0, lower + 30)
        for a in (lower, upper):
            d = np.abs(((th - a + 180) % 360) - 180)
            dark[rows] |= np.radians(d) * r < max(0.2, half)
        dark[rows] &= (r >= r_min) & (r <= r_max)
    return dark


def upright(im):
    """The picture the way up it was taken: a phone stores a sideways frame and a note saying which way to turn it."""
    from PIL import ImageOps
    return ImageOps.exif_transpose(im) if im.getexif().get(0x0112, 1) != 1 else im


def picture_design(path: str, diameter_mm: float = 116.0, threshold: float = 0.5, cell: float = CELL_MM) -> np.ndarray:
    """A grey picture fitted to a circle of the given diameter, thresholded (dark = True).

    Its longer side spans the diameter and it keeps its shape; what it doesn't cover stays light.
    """
    from PIL import Image
    n = round(diameter_mm / cell)
    side = round(2 * HALF_MM / cell)
    limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = None       # Pillow's size limit guards against files from strangers; this one was chosen by hand
    try:
        with Image.open(path) as opened:
            im = upright(opened)
            longer = max(im.size)
            size = tuple(max(1, round(n * side / longer)) for side in im.size)
            g = np.asarray(im.convert("L").resize(size), dtype=np.float32) / 255
    finally:
        Image.MAX_IMAGE_PIXELS = limit
    out = np.zeros((side, side), bool)
    y, x = (side - g.shape[0]) // 2, (side - g.shape[1]) // 2
    out[y:y + g.shape[0], x:x + g.shape[1]] = g < threshold
    return out


def clear_inside(design: np.ndarray, r_mm: float) -> np.ndarray:
    """The design with everything inside this radius turned to background."""
    x, y = _grid_coords(design.shape[0])
    out = design.copy()
    out[np.hypot(x, y) < r_mm] = False
    return out


class Correction:
    """phi(r) in degrees: a polynomial in x = (r - 40) / 15, held constant outside [lo, hi] mm. A class rather than
    a closure so that write_iso can hand it to worker processes."""

    def __init__(self, coef, lo: float, hi: float):
        self.coef, self.lo, self.hi = np.asarray(coef, dtype=np.float64), float(lo), float(hi)

    def __call__(self, r):
        return np.polyval(self.coef, (np.clip(r, self.lo, self.hi) - 40.0) / 15.0)


def drawing_span(design):
    """Actual non-background pixels, in mm; row chunks avoid another full-size grid."""
    coords = (np.arange(design.shape[0]) + .5) * (2 * HALF_MM / design.shape[0]) - HALF_MM
    lo, hi = float('inf'), 0.
    for offset in range(0, len(coords), 128):
        y, x = np.nonzero(design[offset:offset + 128])
        if len(x):
            radii = np.hypot(coords[x], coords[y + offset])
            lo, hi = min(lo, float(radii.min())), max(hi, float(radii.max()))
    half_cell = HALF_MM / len(coords)
    return [max(0., lo - half_cell), hi + half_cell] if math.isfinite(lo) else None


def load_correction(path: str) -> Correction:
    """phi(r) in degrees from an angle-correction file (polynomial, held constant outside its range)."""
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    lo, hi = c["radius_valid_mm"]
    if 'spline' in c:
        return SplineCorrection(c['spline'], lo, hi)
    return Correction(c["poly_in_x"], lo, hi)


class SplineCorrection:
    """Same clipped phi(r) contract as Correction, with a cubic B-spline payload."""
    def __init__(self, spline, lo, hi):
        from scipy.interpolate import BSpline
        self.lo, self.hi = float(lo), float(hi)
        self.spline = BSpline(spline['t'], spline['c'], spline['k'])

    def __call__(self, r):
        return self.spline(np.clip(r, self.lo, self.hi))


def _timing_source(c: dict) -> str | None:
    """The tools/geo_polyfit.py command behind a correction, itself or as the base scans were added to."""
    return next((str(c[k]) for k in ("source", "base_source")
                 if str(c.get(k)).startswith("tools/geo_polyfit.py ")), None)


def correction_from_timing(path: str) -> bool:
    """True for a correction made from a geo run by tools/geo_polyfit.py, False for one from grid scans."""
    with open(path, encoding="utf-8") as f:
        return str(json.load(f).get("source")).startswith(("tools/geo_polyfit.py ", 'geo automatic'))


def geometry_fit(geo: str) -> dict | None:
    """u and v of a geo summary.json (or its folder), or None when it can't be read."""
    path = os.path.join(geo, "summary.json") if os.path.isdir(geo) else geo
    try:
        with open(path, encoding="utf-8") as f:
            fit = json.load(f).get("fit") or {}
        return {"u": float(fit["u"]), "v": float(fit["v"])}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _geometry_name(geometry) -> str:
    g = str(geometry).rstrip("\\/")
    parts = re.split(r"[\\/]", g)
    return parts[-2] if parts[-1].endswith(".json") and len(parts) > 1 else parts[-1]


def correction_unchecked(path: str) -> bool:
    """A grid-scan correction that records no geometry that can be read: which run it fits is unknown."""
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    return (not _timing_source(c) and not c.get("geo_fit")
            and not (c.get("geometry") and geometry_fit(str(c["geometry"]))))


def correction_other_run(path: str, u: float, v: float, geo_path: str) -> str | None:
    """The geo run a correction was made for, if it isn't this one. A timing correction's phi(r) is
    relative to that run's u and v; a grid-scan correction measures what a grid burned with one
    geometry left. With another run's either moves the picture by the wrong amount without any error."""
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    source = _timing_source(c)
    if not source:
        fit = c.get("geo_fit") or (geometry_fit(str(c["geometry"])) if c.get("geometry") else None)
        if not fit:
            return None
        same = math.isclose(fit["u"], u, rel_tol=1e-9) and math.isclose(fit["v"], v, rel_tol=1e-9)
        return None if same else _geometry_name(c.get("geometry") or "the run its grid was burned with")
    run = re.split(r"[\\/]", source.split(" ", 1)[1].rstrip("\\/"))[-1]
    fit = c.get("geo_fit")
    if fit:
        same = math.isclose(fit["u"], u, rel_tol=1e-9) and math.isclose(fit["v"], v, rel_tol=1e-9)
    else:       # written before geo_fit: the folder name is all there is, and "." says nothing
        same = not run.startswith("geo-") or run == os.path.basename(os.path.dirname(os.path.abspath(geo_path)))
    return None if same else run


def sectors_to_radius(u: float, v: float, bit_nm: float, r_mm: float, media: str = "dvd") -> int:
    s = r_mm / (bit_nm * 1e-6)
    n = math.pi * (s * s - u * u) / v
    return int(n // sector_bits(media)[0]) // 16 * 16


CHUNK = 2048

# Column of each user byte in its data-frame row (12 header bytes, 172 bytes per row);
# repeating sequences are phased by column so the period runs on along the recorded row.
_COL = (12 + np.arange(dvd.SECTOR_BYTES)) % 172


def _hash_positions(positions: np.ndarray, salt: int) -> np.ndarray:
    """SplitMix64 at absolute user-byte positions, independent of chunk boundaries."""
    with np.errstate(over="ignore"):
        x = positions + np.uint64(salt) * np.uint64(0x9E3779B97F4A7C15)
        x ^= x >> np.uint64(30)
        x *= np.uint64(0xBF58476D1CE4E5B9)
        x ^= x >> np.uint64(27)
        x *= np.uint64(0x94D049BB133111EB)
        x ^= x >> np.uint64(31)
    return x


def _random_bytes(spec, positions):
    if spec == "RND":
        return _hash_positions(positions, 1).astype(np.uint8)
    pool = np.array([int(b, 16) for b in spec[4:].split(",")], np.uint8)
    return pool[_hash_positions(positions, 2) % np.uint64(len(pool))]


def texture_bytes(spec: str, lbas: np.ndarray) -> np.ndarray:
    """Recorded-domain bytes Q (sectors x 2048) of one texture:
    "A5" one byte; "8B00" a byte sequence repeated along each row; "RND" random bytes;
    "MIX:92,4F" a random choice from the listed bytes."""
    n = len(lbas)
    if spec == "RND" or spec.startswith("MIX:"):
        positions = lbas[:, None].astype(np.uint64) * dvd.SECTOR_BYTES + np.arange(dvd.SECTOR_BYTES, dtype=np.uint64)
        return _random_bytes(spec, positions)
    seq = np.frombuffer(bytes.fromhex(spec), np.uint8)
    return np.broadcast_to(seq[_COL % len(seq)], (n, dvd.SECTOR_BYTES)).copy()


def _design_polar(u, v, bit_mm, n, correction):
    """Radius and angle of channel-bit positions in the data-side design."""
    s = np.sqrt(u * u + v * n / math.pi)
    th = -(2.0 * n / (s + u))  # theta's identical expression, reusing its square root
    r = bit_mm * s
    if correction is not None:
        # A byte at model angle th shows up at th + phi(r): give it the design there.
        th = th + np.radians(correction(r))
    return r, th


# Blu-ray (ISO/IEC 30190). A recording unit is 2760 run-in bits, 496 frames of 1932 channel bits
# and 1104 run-out bits; it carries 32 sectors. The sectors are not laid down one after another:
# each gets a 4-byte EDC, the 65 664 bytes fill a 216 x 304 block column by column (one LDC
# codeword a column), and the block is written row by row, two frames to a row of 304 bytes. So
# consecutive user bytes sit two frames (0.29 mm) apart and one sector is spread over 62 mm of
# track. Frames 432-495 hold the 32 parity rows and no user byte at all.
BD_RUB_BITS = 2760 + 496 * 1932 + 1104
BD_SECTORS = 32
BD_FRAME_BITS = 1932
BD_FRAME_DATA_BITS = 1240       # 152 LDC + 3 BIS bytes; one DC bit after each 45 (sync counts as 20)
BD_USER_FRAMES = 432
# One LDC byte with its share of sync, BIS and DC bits is 0.93 um of track.
BD_BYTE_MM = BD_FRAME_BITS / 155 * 74.5e-6


def _bd_frame_bits(frame, column):
    """Channel bit, from the start of the recording unit, at the middle of LDC byte `column` of `frame`."""
    pos = column + column // 38                 # a BIS byte follows each of the first three runs of 38
    mid = 8 * pos + 4
    dc = np.where(mid < 25, 0, 1 + (mid - 25) // 45)
    return 2760 + BD_FRAME_BITS * frame + 30 + 1.5 * (mid + dc)


@lru_cache(maxsize=4)
def bd_layout():
    """(frame, LDC column) of every user byte of a unit, each a (32, 2048) array; the same for every unit."""
    k = np.arange(BD_SECTORS)[:, None] * (dvd.SECTOR_BYTES + 4) + np.arange(dvd.SECTOR_BYTES)[None, :]
    row, codeword = k % 216, k // 216
    frame = 2 * row + (codeword & 1)
    column = (codeword // 2 - 3 * row) % 152
    frame.flags.writeable = column.flags.writeable = False
    return frame, column


def bd_group_columns(design) -> int:
    """Physical bytes per sample along a frame: the most (8 at most) that stay under half a cell,
    8 (7.4 um) on the 20 um grid, 4 at 10 um, 2 at 5 um."""
    columns = 8
    while columns > 1 and columns * BD_BYTE_MM >= cell_mm(design) / 2:
        columns //= 2
    return columns


@lru_cache(maxsize=4)
def _bd_groups(columns: int):
    """Sample positions (channel bits from the unit start) and the sample each user byte takes."""
    per_frame = 152 // columns
    f = np.repeat(np.arange(BD_USER_FRAMES), per_frame)
    g = np.tile(np.arange(per_frame), BD_USER_FRAMES)
    cols = g[:, None] * columns + np.arange(columns)[None, :]
    centres = _bd_frame_bits(f[:, None], cols).mean(axis=1)
    frame, column = bd_layout()
    index = frame * per_frame + column // columns
    centres.flags.writeable = index.flags.writeable = False
    return centres, index


def _pick(design, r, th):
    size = design.shape[0]
    cell = cell_mm(design)
    ix = np.floor((r * np.cos(th) + HALF_MM) / cell).astype(np.int64)
    iy = np.floor((HALF_MM - r * np.sin(th)) / cell).astype(np.int64)
    ok = (ix >= 0) & (ix < size) & (iy >= 0) & (iy < size)
    return np.where(ok, design[np.clip(iy, 0, size - 1), np.clip(ix, 0, size - 1)], 0).astype(design.dtype)


def _bd_sample(design, u, v, bit_mm, lba0, count, correction=None):
    """Design value for every user byte (count, 2048), each taken where the LDC interleave puts it."""
    centres, index = _bd_groups(bd_group_columns(design))
    first, last = lba0 // BD_SECTORS, (lba0 + count - 1) // BD_SECTORS
    units = np.arange(first, last + 1)
    n = units[:, None].astype(np.float64) * BD_RUB_BITS + centres[None, :]
    labels = _pick(design, *_design_polar(u, v, bit_mm, n, correction))
    lbas = np.arange(lba0, lba0 + count)
    return labels[(lbas // BD_SECTORS - first)[:, None], index[lbas % BD_SECTORS]]


def bd_texture_bytes(spec: str, lbas: np.ndarray) -> np.ndarray:
    """`texture_bytes` for a Blu-ray: a byte sequence runs on along the recorded frame, not the sector."""
    if spec == "RND" or spec.startswith("MIX:") or len(spec) == 2:
        return texture_bytes(spec, lbas)
    seq = np.frombuffer(bytes.fromhex(spec), np.uint8)
    frame, column = bd_layout()
    run = frame * 155 + column + column // 38
    return np.broadcast_to(seq[run[np.asarray(lbas) % BD_SECTORS] % len(seq)], (len(lbas), dvd.SECTOR_BYTES)).copy()


def _sample(design, u, v, bit_mm, lba0, count, correction=None, media="dvd"):
    """Design value at every grid-selected byte group (False / 0 outside); every byte on a Blu-ray."""
    if media == "bd":
        return _bd_sample(design, u, v, bit_mm, lba0, count, correction)
    bits, group_bits = sector_bits(media, group_bytes(design, media))
    # Keep coordinate arrays small without changing the writer's chunks
    # (which also seed the random lead-in). A custom correction may expect
    # the whole array, so only split the built-in pointwise calculations.
    rows = 32768 // len(group_bits)
    if correction is not None and type(correction) not in (Correction, SplineCorrection):
        rows = max(count, 1)
    samples = np.empty((count, len(group_bits)), design.dtype)
    for start in range(0, count, rows):
        lbas = np.arange(lba0 + start, lba0 + min(start + rows, count))
        n = lbas[:, None].astype(np.float64) * bits + group_bits[None, :]
        samples[start:start + rows] = _pick(design, *_design_polar(u, v, bit_mm, n, correction))
    return samples


def _textures(design: np.ndarray, dark: str, light: str, textures):
    """A boolean design picks light/dark; a label design (uint8) indexes `textures`."""
    if design.dtype == bool:
        return [light, dark]
    if not textures or int(design.max()) >= len(textures):
        raise ValueError("a label design needs one texture per label")
    return list(textures)


def _sector_q(design, texs, u, v, bit_mm, lba0, count, correction, media="dvd"):
    lbas = np.arange(lba0, lba0 + count)
    if media == "bd":
        labels = _sample(design, u, v, bit_mm, lba0, count, correction, media)
        labels = labels.astype(np.uint8) if labels.dtype == bool else labels
        if all(len(t) == 2 for t in texs):
            return np.array([bytes.fromhex(t)[0] for t in texs], dtype=np.uint8)[labels]
        stack = np.stack([bd_texture_bytes(t, lbas) for t in texs])
        return np.take_along_axis(stack, labels.astype(np.int64)[None], 0)[0]
    step = group_bytes(design, media)
    samples = _sample(design, u, v, bit_mm, lba0, count, correction, media)
    if all(len(t) == 2 for t in texs):
        # A single-byte texture has no phase: gather once per group, then
        # expand bytes, rather than expanding int64 labels and texture stacks.
        palette = np.array([bytes.fromhex(t)[0] for t in texs], dtype=np.uint8)
        indices = samples.astype(np.uint8) if samples.dtype == bool else samples
        groups = palette[indices]
        if step == 1:
            return groups
        return np.broadcast_to(groups[:, :, None], (*groups.shape, step)).copy().reshape(count, dvd.SECTOR_BYTES)
    # A repeating texture has the same phase at a given column in every
    # sector. Gather whole groups from one sector per texture, then fill
    # only the groups that actually call for random data.
    table = np.stack([texture_bytes(spec, np.array([0]))[0] for spec in texs])
    columns = dvd.SECTOR_BYTES // step
    labels = samples.astype(np.int64, copy=False)
    groups = table.reshape(len(texs), columns, step)[labels, np.arange(columns)].reshape(-1, step)
    for i, spec in enumerate(texs):
        if spec != "RND" and not spec.startswith("MIX:"):
            continue
        at = np.flatnonzero(labels == i)
        # Bound the uint64 scratch space even in an all-random band.
        offsets = np.uint64(lba0) * np.uint64(dvd.SECTOR_BYTES) + np.arange(step, dtype=np.uint64)
        for start in range(0, len(at), 32768):
            index = at[start:start + 32768]
            groups[index] = _random_bytes(spec, index.astype(np.uint64)[:, None] * step + offsets)
    return groups.reshape(count, dvd.SECTOR_BYTES)


# Physical sector of LBA 0 on a Blu-ray formatted with spare areas: after the inner spare area
# (ISA0, 4096 clusters on a single layer). An unformatted BD-R or BD-RE starts at bd.DATA_START_PSN.
BD_SPARE_START_PSN = 0x100000 + 4096 * 32


def check_start_psn(start_psn: int) -> int:
    """A Blu-ray's LBA 0 as a physical sector: a cluster start at or past 0x100000."""
    if (isinstance(start_psn, bool) or not isinstance(start_psn, int) or start_psn < 0x100000
            or start_psn % 32):
        raise ValueError(f"the physical sector of LBA 0 must be a cluster start at or past 0x100000, "
                         f"not {start_psn!r}")
    return start_psn


def _scramble_masks(media: str, lbas: np.ndarray, start_psn: int | None = None) -> np.ndarray:
    """The mask the drive will XOR into these sectors: DVD's preset table or Blu-ray's register
    (start_psn: the physical sector of a Blu-ray's LBA 0; None is the unspared 0x100000)."""
    if media == "bd":
        from . import bd
        if start_psn is None:
            return bd.masks(lbas)
        # The register is seeded from the physical sector, so a later start is the same masks further on.
        return bd.masks(np.asarray(lbas, dtype=np.int64) + (check_start_psn(start_psn) - bd.DATA_START_PSN))
    if start_psn is not None:
        raise ValueError("start_psn is the physical start of a Blu-ray's LBA 0; a DVD has none to choose")
    if media != "dvd":
        raise ValueError(f"no scrambler for {media!r}: a picture disc is dvd or bd")
    return dvd.MASKS[((lbas + dvd.DATA_START_PSN) >> 4) & 0xF]


PARALLEL_MIN_SECTORS = 64 * CHUNK     # below this (tests, small rings) the pool costs more than it saves
_JOB: dict = {}


def workers() -> int:
    """Worker processes for write_iso: DISCPROBE_WORKERS if set (1 = in this process), else half the logical
    cores (about the physical ones), up to 6. On a 12-thread machine a chunk took 52 ms alone and 148 ms with
    twelve at once, and the total stopped improving past four to six. Each worker holds its own copy of the
    design (36 MB for a 6000 x 6000 one)."""
    try:
        n = int(os.environ.get("DISCPROBE_WORKERS", "0"))
    except ValueError:
        n = 0
    return n if n > 0 else max(1, min(6, (os.cpu_count() or 2) // 2))


def _job_init(job: dict) -> None:
    keep_full_speed()       # a worker process is a new process: it opts out of EcoQoS for itself
    _JOB.clear()
    _JOB.update(job)
    if "design_file" in job:
        _JOB["design"] = np.load(job["design_file"], mmap_mode="r")


SHARED_DESIGN_BYTES = 64 << 20     # above this the workers read the design from one file, not a copy each


def shared_design_size(sectors, design_bytes, *, count=None):
    if sectors < PARALLEL_MIN_SECTORS or design_bytes <= SHARED_DESIGN_BYTES:
        return 0
    return design_bytes if (workers() if count is None else count) > 1 else 0


def _job_chunk(span):
    """The recorded bytes of sectors a .. a+n as written to the file: the design (or random data below
    lead_lba, seeded by the chunk start), scrambled as the drive will scramble it."""
    a, n = span
    j = _JOB
    if 'picture_lba' in j:
        # Reserved sectors are initialized to zero, never sent through the pattern
        # encoder. The planned filesystem is copied only after workers finish.
        data = np.zeros((n, dvd.SECTOR_BYTES), dtype=np.uint8)
        for low, high in j['picture_lba']:
            lo, hi = max(a, low), min(a+n, high)
            if lo < hi:
                q = _sector_q(j['design'], j['texs'], j['u'], j['v'], j['bit_mm'], lo, hi-lo, j['correction'], j['media'])
                if j.get('dsv_safe'):
                    from .conditioning import condition_sectors
                    q = condition_sectors(q, lo, j['media'])
                data[lo-a:hi-a] = q ^ _scramble_masks(j['media'], np.arange(lo, hi), j.get('start_psn'))
        return a, n, data.tobytes()
    q = _sector_q(j["design"], j["texs"], j["u"], j["v"], j["bit_mm"], a, n, j["correction"], j["media"])
    k = min(n, j["lead_lba"] - a) if a < j["lead_lba"] else 0
    if k > 0:
        q[:k] = np.random.default_rng(a).integers(0, 256, (k, dvd.SECTOR_BYTES), dtype=np.uint8)
    if j.get("dsv_safe") and k < n:
        from .conditioning import condition_sectors
        q[k:] = condition_sectors(q[k:], a + k, j["media"])
    return a, n, (q ^ _scramble_masks(j["media"], np.arange(a, a + n), j.get("start_psn"))).tobytes()


def _job_chunk_to_file(span):
    """In a worker: compute a chunk and write it at its place in the file, so only (a, n) travels back."""
    a, n, data = _job_chunk(span)
    if "file" not in _JOB:
        _JOB["file"] = open(_JOB["path"], "r+b")
    f = _JOB["file"]
    f.seek((a - _JOB["first_lba"]) * dvd.SECTOR_BYTES)
    f.write(data)
    f.flush()
    return a, n


def _write_chunks(path: str, job: dict, spans, first_lba: int):
    """Write the chunks to path and yield (a, n) as each is done. Chunks are independent, so a large image goes
    to a pool of processes that each write their chunks in place (a full DVD on a 12-thread machine: about
    70 s in one process, 30 s in a pool). The chunk boundaries are the same either way, so the file is
    identical byte for byte."""
    total = sum(n for _, n in spans)
    count = workers()
    if count == 1 or total < PARALLEL_MIN_SECTORS:
        _job_init(job)
        try:
            with open(path, "wb") as f:
                for a, n, data in map(_job_chunk, spans):
                    f.write(data)
                    yield a, n
        finally:
            _JOB.clear()
        return
    print(f"Starting {count} worker processes (DISCPROBE_WORKERS={os.environ.get('DISCPROBE_WORKERS', 'auto')}); preparing image chunks...", flush=True)
    from concurrent.futures import ProcessPoolExecutor, as_completed
    with open(path, "wb") as f:
        f.truncate(total * dvd.SECTOR_BYTES)
    shared = {**job, "path": path, "first_lba": first_lba}
    design_file = None
    try:
        if shared_design_size(total, job["design"].nbytes, count=count):
            design_file = path + ".design.npy"
            np.save(design_file, np.ascontiguousarray(job["design"]))
            shared = {k: v for k, v in shared.items() if k != "design"} | {"design_file": design_file}
        with ProcessPoolExecutor(max_workers=count, initializer=_job_init, initargs=(shared,)) as pool:
            for done in as_completed([pool.submit(_job_chunk_to_file, span) for span in spans]):
                yield done.result()
    finally:
        if design_file:
            try:
                os.remove(design_file)
            except OSError:
                pass


def write_iso(path: str, design: np.ndarray, u: float, v: float, bit_nm: float, total_sectors: int,
              dark: str = "A5", light: str = "B9", log=print, meta: dict | None = None, correction=None,
              textures=None, first_lba: int = 0, lead_lba: int = 0, media: str = "dvd",
              disc_id=False, disc_id_code=None, file_layout=None, start_psn: int | None = None, iso_time=None, dsv_safe: bool = False) -> str:
    """With first_lba, the file holds only sectors first_lba.. for appending to a disc already written up to
    there; it then has no file system of its own. Sectors below lead_lba hold random data instead of the design:
    a GU70N in a USB case failed to write a picture from the first sector on, yet wrote textures after random data."""
    texs = _textures(design, dark, light, textures)
    _scramble_masks(media, np.arange(1), start_psn)     # refuses a start that is not a Blu-ray cluster
    identity = None
    from . import discid
    if file_layout is not None:
        if media != 'dvd' or first_lba or lead_lba:
            raise ValueError('随盘文件只支持完整单层 DVD，不支持追加或随机内圈')
        if total_sectors != file_layout.total_sectors:
            raise ValueError('File layout capacity differs from the image')
        if bool(file_layout.identity_spans) != discid.requested(disc_id, disc_id_code):
            raise ValueError('File layout and disc identity options differ')
        from pathlib import Path
        if Path(path).resolve().is_relative_to(file_layout.folder.resolve()):
            raise ValueError('Output ISO must be outside the source folder')
    if discid.requested(disc_id, disc_id_code):
        if first_lba:
            raise ValueError("Disc identity needs a complete ISO, not --start-lba")
        discid.positions(total_sectors)
        # DVD ECC covers 16 sectors; BD clusters cover 32. Keep the entire
        # containing block/cluster clear, including parity beyond the ID file.
        labels = _sample(design, u, v, bit_nm * 1e-6, 0, 32, correction, media)
        if file_layout is None and np.any(labels[min(32, max(0, lead_lba)):] != 0):
            raise ValueError("Disc identity overlaps the drawing; leave an inner background margin")
        identity = discid.create(code=disc_id_code, design=design, u=u, v=v, bit_nm=bit_nm,
                                 textures=texs, meta=meta, command=(meta or {}).get("identity_command", "image"))
        discid.encode_copy(identity, 0)
        discid.notice()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    job = {"design": design, "texs": texs, "u": u, "v": v, "bit_mm": bit_nm * 1e-6, "correction": correction,
           "media": media, "lead_lba": lead_lba, "dsv_safe": bool(dsv_safe)}
    if start_psn is not None:
        job["start_psn"] = start_psn
    if file_layout is not None:
        job['picture_lba'] = file_layout.picture_lba
    # Bound coordinate/label arrays to the old number of sample points per
    # chunk, even at per-byte resolution (DVD: 128 sectors at 10/5 um).
    chunk = max(1, CHUNK * group_bytes(design, media) // GROUP_BYTES)
    spans = [(a, min(chunk, total_sectors - a)) for a in range(first_lba, total_sectors, chunk)]
    next_report, count, written = 0.0, total_sectors - first_lba, 0
    for a, n in _write_chunks(path, job, spans, first_lba):
        written += n
        if written / count >= next_report - 1e-9:   # (steps of 0.01 add up to a hair over 1)
            log(f"  {100 * written / count:5.1f} %")
            next_report += getattr(log, "every", 0.2)
    file_hashes = None
    if file_layout is not None:
        from .discfiles import write_files
        file_hashes = write_files(path, file_layout, identity)
    elif not first_lba:
        iso9660.add(path, total_sectors, "DISCPROBE_IMAGE", identity, when=iso_time)
    spec = {"kind": "dvd-picture", "media": media, "u": u, "v": v, "bit_nm": bit_nm,
            "total_sectors": total_sectors,
            "first_lba": first_lba, "lead_lba": lead_lba, "textures": texs, "cell_mm": cell_mm(design),
            "group_bytes": group_bytes(design, media), **(meta or {})}
    # The writer owns this key, and leaves it out when off so default sidecars stay byte for byte as before.
    spec.pop("dsv_safe", None)
    if dsv_safe:
        spec["dsv_safe"] = True
    if media == "bd":
        from . import bd
        spec.update(bd_mapping="ldc-interleave", bd_group_columns=bd_group_columns(design),
                    bd_start_psn=f"0x{bd.DATA_START_PSN if start_psn is None else start_psn:X}")
    if file_layout is not None:
        spec['disc_files'] = file_layout.as_dict()
        spec['disc_files']['sha256'] = file_hashes
    spec['capacity_words'] = dict(image_length_sectors=total_sectors - first_lba,
                                   mapping_end_lba_exclusive=total_sectors,
                                   geometric_total_sectors=None, blank_writable_sectors=None,
                                   random_mirror_sectors=None,
                                   uses='image file length; burn checks this blank writable capacity separately')
    if identity is not None:
        spec["disc_identity_layout"] = discid.layout(total_sectors, media)
    if design.dtype == bool:
        spec.update(dark=dark, light=light)
    spec_path = os.path.splitext(path)[0] + ".image.json"
    with open(spec_path, "w", encoding="utf-8") as fh:
        json.dump(spec, fh, indent=2)
    return spec_path


def verify_iso(path: str, design: np.ndarray, u: float, v: float, bit_nm: float, total_sectors: int,
               dark: str = "A5", light: str = "B9", samples: int = 300, seed: int = 3, correction=None,
               textures=None, first_lba: int = 0, lead_lba: int = 0, media: str = "dvd", file_layout=None,
               start_psn: int | None = None, dsv_safe: bool | None = None) -> list[str]:
    """Descramble random sectors and compare every byte with a recomputation from the design (past lead_lba)."""
    problems = []
    if os.path.getsize(path) != (total_sectors - first_lba) * dvd.SECTOR_BYTES:
        return ["size mismatch"]
    if dsv_safe is None:
        spec_path = os.path.splitext(path)[0] + ".image.json"
        try:
            with open(spec_path, encoding="utf-8") as sf:
                document = json.load(sf)
        except (OSError, ValueError):
            dsv_safe = False
        else:
            value = document.get("dsv_safe", False)
            if type(value) is not bool:
                raise ValueError(f"{spec_path}: dsv_safe must be a JSON boolean, not {type(value).__name__}")
            dsv_safe = value
    texs = _textures(design, dark, light, textures)
    from . import discid
    reserved = set(discid.sectors_for(total_sectors)) if not first_lba and discid.read_image(path) else set()
    rng = np.random.default_rng(seed)
    with open(path, "rb") as f:
        for lba in rng.integers(max(32, first_lba, lead_lba), total_sectors, samples):
            if file_layout is not None and not file_layout.is_picture(int(lba)):
                continue
            if lba in reserved:
                continue
            f.seek((int(lba) - first_lba) * dvd.SECTOR_BYTES)
            rec = np.frombuffer(f.read(dvd.SECTOR_BYTES), dtype=np.uint8) ^ _scramble_masks(media, np.array([int(lba)]), start_psn)[0]
            want = _sector_q(design, texs, u, v, bit_nm * 1e-6, int(lba), 1, correction, media)
            if dsv_safe:
                from .conditioning import condition_sectors
                want = condition_sectors(want, int(lba), media)
            want = want[0]
            if not np.array_equal(rec, want):
                problems.append(f"LBA {lba} differs from the design")
    if file_layout is not None:
        from .iso_read import read_tree
        from .discid import file_sha256
        actual = read_tree(path, hashes=True)
        expected = {e.relative: e for e in file_layout.entries if not e.directory and e.source is not None}
        if set(actual) - {'DISCPROBE.ID'} != set(expected):
            problems.append('ISO file tree differs from source')
        for name, entry in expected.items():
            if name not in actual or actual[name]['sha256'] != file_sha256(entry.source):
                problems.append(f'ISO file differs: {name}')
    return problems


def preview(design: np.ndarray, path: str, size: int = 1200) -> None:
    from PIL import Image
    pixels = np.empty(design.shape, np.uint8)
    np.equal(design, 0, out=pixels)
    pixels *= np.uint8(255)
    img = Image.fromarray(pixels).resize((size, size))
    img.save(path)
