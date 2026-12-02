"""Lamp-view prediction of a work document with the A3 v3 texture model, seen straight down (no perspective).

The optics are those of Disc Lab's phone photos (disclab/photos.py) on a flat disc:

* each texture's first- and higher-order light against delta_t, the along-track part of (to camera + to flash),
  from the A3 v3 wave model (the same tables as the Disc Neo colour cards, LED lamp); simulate_a3v3.npz;
* the grooves' own rainbow (delta_t ~ 0, lambda = pitch * delta_r) and the flash's mirror glare;
* the mirror showing the room, darkened where marks were written (A5 more than other textures). This is what
  makes a burned DVD-R look purple-brown with darker chips in photos, at poses where no texture diffracts.

Each sample is the share of every material over its own square of burn cells (simulate.coverage), so a dither
mixes as the eye sees it. Prediction only; not checked against photos of this document.
"""
from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from .simulate import CAMERA, FLASH, EDGE_MM, HUB_MM, FINE_SAMPLES, coverage_iter, unit

TABLE = Path(__file__).with_name("simulate_a3v3.npz")
A5_PERIOD_UM = .8528123052898693
PITCH_UM = .74          # DVD track pitch
TEX_GAIN = 1.0
DESATURATE = .4         # phone colour processing, as Disc Lab
VEIL = .04              # the room in the mirror, relative to a bright texture
VEIL_RGB = (.80, .62, 1.0)   # through the dye: DVD-R mirrors look purple
GLARE_GAIN = 60.
RAINBOW_GAIN = 6.
ZERO_ORDER_DARK = .15   # how much of the mirror A5's marks take away (Disc Lab's default disc)
OTHER_DARK = .4         # other textures, relative to A5 (Disc Lab: B9 and recorded data)


@lru_cache(maxsize=2)
def _tables(path, stamp, signature):
    with np.load(path, allow_pickle=False) as z:
        specs = [str(s) for s in z["specs"]]
        result = dict(specs={s: i for i, s in enumerate(specs)}, delta=z["delta"].astype(float), xyz=z["xyz"].astype(float),
                      cmf_nm=z["cmf_nm"].astype(float), cmf=z["cmf"].astype(float), m=z["xyz_to_srgb"].astype(float),
                      signature=str(z["signature"]), fitted=bool(z["fitted"]) if "fitted" in z else False,
                      source_key=(path, stamp, signature))
        if 'reference_y' in z:
            result['reference_y'] = float(z['reference_y'])
        if 'delta_scale' in z:
            result['delta_scale'] = float(z['delta_scale'])
        if 'provenance_json' in z:
            import json
            provenance = json.loads(z['provenance_json'].item())
            if provenance.get('model') == 'Card W background-branch diffraction':
                result['fitted'] = True
                result['delta_scale'] = 1. if provenance['delta_scale_applied'] else float(provenance['parameters']['delta_scale'])
        return result


def load_table(path):
    from .texlib import safe
    path = safe(path)
    stat = path.stat()
    return _tables(str(path), (stat.st_size, stat.st_mtime_ns), 'file')


def tables():
    from .texlib import library
    lib = library()
    if lib:
        path, stamp, signature = lib['table'], lib['token'][:2], lib['token'][2]
    else:
        path = str(TABLE.resolve())
        stat = TABLE.stat()
        stamp, signature = (stat.st_size, stat.st_mtime_ns), 'bundled'
    key=(path,stamp,signature)
    if getattr(tables,'active_key',None)!=key:
        tables.cache_clear()
        tables.active_key=key
    return _tables(*key)


tables.cache_clear = _tables.cache_clear


def canonical(spec):
    if spec.strip().upper() == "RND":
        return "RND"
    seq = bytes.fromhex(spec)
    for period in range(1, len(seq) + 1):
        if len(seq) % period == 0 and seq == seq[:period] * (len(seq) // period):
            return seq[:period].hex().upper()
    return seq.hex().upper()


def material_xyz(material, d_t, table=None):
    """XYZ (LED, A3 v3) a material sends to the camera at along-track factor d_t. A spec the table does not hold
    uses A5's curve stretched to the material's period: an approximation, flagged in the render's record."""
    spec = canonical(material["spec"])
    lookup = _material_curve(material, spec, tables() if table is None else table)
    if lookup is None:
        return np.zeros(np.shape(d_t) + (3,))
    return _interpolate(d_t, *lookup)


def _material_curve(material, spec, t):
    if spec == "RND":
        # recorded random data: no dominant period, its light spread too thin to show; only the mirror darkens
        return None
    if spec not in t['specs'] and 'fallback' in t:
        t = t['fallback']
    if spec in t["specs"]:
        curve, scale = t["xyz"][t["specs"][spec]], 1.
    else:
        period = material.get("period_um") or (material.get("periods_um") or [None])[0]
        if not period or not math.isfinite(period) or period <= 0:
            raise ValueError(f"texture {spec} is not in the A3 v3 table and has no period")
        curve, scale = t["xyz"][t["specs"]["A5"]], period / A5_PERIOD_UM
    return t["delta"], curve, scale


def _interpolate(d_t, delta, curve, scale):
    v = d_t * scale
    return np.stack([np.interp(v, delta, curve[:, k], left=0, right=0) for k in range(3)], -1)


def known(material):
    return canonical(material["spec"]) in tables()["specs"]


def reference_y(table):
    if 'reference_y' in table:
        return table['reference_y']
    return max(float(table["xyz"][table["specs"][s], :, 1].max()) for s in ("A5", "B9"))


def _view_geometry(cam, fl, x, y, flash_dist, radial):
    alpha = np.arctan2(y, x)
    ca, sa = np.cos(alpha), np.sin(alpha)
    cx, cy = unit(cam, x, y)
    lx, ly = unit(fl, x, y)
    svx, svy = cx + lx, cy + ly
    d_t = np.abs(-svx * sa + svy * ca)
    d_r = svx * ca + svy * sa if radial else None
    ldist = np.sqrt((fl[0] - x) ** 2 + (fl[1] - y) ** 2 + fl[2] ** 2)
    return d_t, d_r, (flash_dist / ldist) ** 2


def preview_pose_supported(camera, flash, delta_scale):
    return min(camera[2], flash[2]) >= 1e-30 and np.isfinite(delta_scale)


def render(design, size=800, *, materials, camera=CAMERA, flash=FLASH, rotate=0, fine=True, annulus_mm=None,
           paper=False, edge_mm=EDGE_MM, delta_scale=None, table=None, exposure=0, diffraction_only=False,
           prepared=None):
    """The table's delta calibration affects texture lookup. The viewing geometry itself stays in mm.

    The editor may supply preparation for this exact design, output size and table.
    """
    if size < 200 or size > 4096:
        raise ValueError("size must be between 200 and 4096 pixels")
    if prepared is None and (design.dtype != np.uint8 or not materials or int(design.max()) >= len(materials)):
        raise ValueError("material labels must index the document's material table")
    t = tables() if table is None else table
    scale = t.get('delta_scale', 1.) if delta_scale is None else delta_scale
    cam, fl = np.asarray(camera, float), np.asarray(flash, float)
    k = max(1, math.ceil(FINE_SAMPLES / size)) if fine else 1
    n = size * k
    c = (np.arange(n) + .5) * 120 / n - 60
    if prepared is not None and preview_pose_supported(cam, fl, scale):
        rgb, rs, clear = _preview_samples(prepared, c, k, cam, fl, rotate, annulus_mm, t, scale, diffraction_only)
        return _preview_image(rgb, rs, clear, paper, edge_mm, exposure)

    x, y = np.meshgrid(c, -c)
    a = math.radians(rotate % 360)
    dx = x * math.cos(a) + y * math.sin(a)
    dy = -x * math.sin(a) + y * math.cos(a)
    r = np.hypot(x, y)
    d_t, d_r, irr = _view_geometry(cam, fl, x, y, np.linalg.norm(fl), radial=not diffraction_only)
    lamp_ang = max(3. / np.linalg.norm(cam), .004)

    ref = reference_y(t)
    tex = np.zeros(r.shape + (3,))
    attenuation = np.zeros(r.shape)
    # shares over each output pixel's square (what the eye or a phone pixel mixes), read at its fine samples
    for slot, share in coverage_iter(design, size, dx, dy):
        if diffraction_only and slot == 0:
            continue   # Unassigned cells in the colour picture carry no predicted diffraction.
        m = materials[slot]
        tex += share[..., None] * material_xyz(m, d_t * scale, t)
        attenuation += share * (1. if canonical(m["spec"]) == "A5" else OTHER_DARK)
    tex *= (irr * TEX_GAIN / ref)[..., None]
    blank = np.zeros(r.shape, bool) if annulus_mm is None else (r < annulus_mm[0]) | (r >= annulus_mm[1])
    tex[blank] = 0
    attenuation[blank] = 0

    rgb = np.clip(tex @ t["m"].T, 0, None)
    if diffraction_only:
        clear = np.ones((size, size), bool)
    else:
        rgb, clear = _add_reflection(rgb, attenuation, d_t, d_r, irr, r, lamp_ang, t, size, k)
    rgb = rgb.reshape(size, k, size, k, 3).mean((1, 3))
    rs = r.reshape(size, k, size, k).mean((1, 3))
    return _preview_image(rgb, rs, clear, paper, edge_mm, exposure)


def _add_reflection(rgb, attenuation, d_t, d_r, irr, r, lamp_ang, t, size, k):
    w_t = np.exp(-.5 * (d_t / lamp_ang) ** 2)
    lam = PITCH_UM * np.abs(d_r) * 1000.
    cmf = np.stack([np.interp(lam, t["cmf_nm"], t["cmf"][:, j], left=0, right=0) for j in range(3)], -1)
    grooved = (r > 22.6) & (r < 58.7)
    rain = cmf * (w_t * irr * grooved * RAINBOW_GAIN)[..., None]
    w_g = 1. / (1. + np.exp(np.clip((np.hypot(d_t, d_r) / 2 - lamp_ang) / (.12 * lamp_ang), -60, 60)))
    glare = (GLARE_GAIN * w_g * irr)[..., None] * np.array([.95, 1., 1.05])
    veil = VEIL * np.asarray(VEIL_RGB)
    z0 = np.clip(1 - ZERO_ORDER_DARK * attenuation, 0, 1)
    grey = rgb.mean(-1, keepdims=True)
    rgb = grey + (1 - DESATURATE) * (rgb - grey)
    rgb = rgb + np.clip(rain @ t["m"].T, 0, None) + (glare + veil) * z0[..., None]
    clear = w_g.reshape(-1, k, size, k).max((1, 3)) < .01
    return rgb, clear


def _preview_image(rgb, rs, clear, paper, edge_mm, exposure):
    disc = (rs > 24) & (rs < 58) & clear
    level = float(np.quantile(rgb[disc].mean(-1), .98)) if disc.any() else 1.
    rgb = np.clip(rgb * ((.85 / max(level, 1e-6)) * 2**exposure), 0, 1)
    rgb[(rs < HUB_MM) | (rs >= edge_mm)] = 1 if paper else 0
    enc = np.where(rgb <= .0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - .055)
    return Image.fromarray(np.uint8(np.clip(np.rint(enc * 255), 0, 255)))


@dataclass(frozen=True)
class _PreviewCoverage:
    """Row-major block offsets point into slot-sorted shares. A zero side denotes a uniform design."""

    side: int
    offsets: np.ndarray
    slots: np.ndarray
    shares: np.ndarray
    curves: dict
    darkness: dict
    reference: float
    max_layers: int
    nbytes: int

    def samples(self, x, y, cosine, sine, blank):
        """Return covered sample indices and their material contributions in slot order."""
        if not self.side:
            pixels = np.flatnonzero(~blank) if self.slots.size else np.empty(0, np.intp)
            return pixels, ((int(self.slots[0]), slice(None), self.shares[0]),) if pixels.size else ()
        dx, dy = (x, y) if sine == 0 and cosine == 1 else (x * cosine + y * sine, -x * sine + y * cosine)
        ix = self._axis_index(dx + 60)
        iy = self._axis_index(60 - dy)
        cells = (iy * self.side + ix).ravel()
        starts, stops = self.offsets[cells], self.offsets[cells + 1]
        pixels = np.flatnonzero((starts < stops) & ~blank.ravel())
        entries = [starts[pixels]]
        owners = [np.arange(pixels.size, dtype=np.int32)]
        ends = stops[pixels]
        while True:
            following = entries[-1] + 1
            more = following < ends
            if not more.any():
                break
            entries.append(following[more])
            owners.append(owners[-1][more])
            ends = ends[more]
        entry = np.concatenate(entries) if len(entries) > 1 else entries[0]
        owner = np.concatenate(owners) if len(owners) > 1 else owners[0]
        labels = self.slots[entry]
        # Each sample has at most one contribution from a slot. Sorting keeps
        # the dense renderer's accumulation order and lets each curve use np.interp.
        order = np.argsort(labels, kind='stable')
        ordered_owners = owner[order]
        ordered_shares = self.shares[entry[order]]
        counts = np.bincount(labels)
        start = 0
        groups = []
        for slot in np.flatnonzero(counts):
            end = start + counts[slot]
            groups.append((int(slot), ordered_owners[start:end], ordered_shares[start:end]))
            start = end
        return pixels, groups

    def _axis_index(self, distance):
        distance *= self.side
        distance /= 120
        # After clipping nonnegative values, truncation and floor select the same block.
        np.clip(distance, 0, self.side - 1, out=distance)
        return distance.astype(np.int32)


def prepare_preview(design, size, materials, table, diffraction_only, max_bytes):
    """Build bounded, sparse block coverage and resolve the curves for its material slots."""
    low, high = int(design.min()), int(design.max())
    if design.dtype != np.uint8 or high >= len(materials):
        raise ValueError("material labels must index the document's material table")
    n = design.shape[0]
    step = max(1, n // size)
    side = n // step
    seen = set()
    max_layers = 1
    if low == high:
        side = 0
        offsets = np.empty(0, np.int32)
        slots = np.array([] if diffraction_only and low == 0 else [low], np.uint8)
        shares = np.ones(slots.size)
        seen.add(low)
    else:
        if (side * side + 1) * 4 > max_bytes:
            return None
        offsets = np.empty(side * side + 1, np.int32)
        offsets[0] = 0
        slot_strips, share_strips = [], []
        total = 0
        nslots = high + 1
        rows = max(1, min(32, (512 * 1024) // (side * nslots)))
        for first in range(0, side, rows):
            last = min(first + rows, side)
            blocks = (last - first) * side
            # Encode (block, slot) as a histogram bin, including exactly step² cells per block.
            block = np.arange(blocks).reshape(last - first, 1, side, 1) * nslots
            labels = design[first * step:last * step, :side * step].reshape(last - first, step, side, step)
            hist = np.bincount((block + labels).ravel(), minlength=blocks * nslots).reshape(blocks, nslots)
            if diffraction_only:
                hist[:, 0] = 0
            cells, labels = np.nonzero(hist)
            if offsets.nbytes + (total + labels.size) * 5 > max_bytes:
                return None
            seen.update(np.unique(labels).tolist())
            slot_strips.append(labels.astype(np.uint8))
            share_strips.append((hist[cells, labels] / (step * step)).astype(np.float32))
            bounds = offsets[first * side + 1:last * side + 1]
            block_counts = np.bincount(cells, minlength=blocks)
            max_layers = max(max_layers, int(block_counts.max()))
            np.cumsum(block_counts, out=bounds)
            bounds += total
            total += labels.size
        slots, shares = np.concatenate(slot_strips), np.concatenate(share_strips)
        if side * step != n:
            # The old iterator resolves even the labels on the truncated bottom and right edges.
            seen.update(np.unique(design[side * step:, :]).tolist())
            seen.update(np.unique(design[:, side * step:]).tolist())
    if diffraction_only:
        seen.discard(0)
    curves, axes, darkness = {}, {}, {}
    nbytes = offsets.nbytes + slots.nbytes + shares.nbytes
    ref = reference_y(table)
    if not 1e-30 <= abs(ref) <= 1e100 or not np.isfinite(table['m']).all() or np.max(np.abs(table['m'])) > 1e100:
        return None
    for slot in sorted(seen):
        material = materials[slot]
        spec = canonical(material["spec"])
        darkness[slot] = 1. if spec == "A5" else OTHER_DARK
        lookup = _material_curve(material, spec, table)
        if lookup is None:
            curves[slot] = None
            continue
        delta, curve, scale = lookup
        # Sparse accumulation omits zero-share terms. Keep the dense path for
        # custom curves or periods that could turn those terms into NaN.
        if not np.isfinite(curve).all() or np.max(np.abs(curve)) > 1e100 or scale > 1e100:
            return None
        if id(delta) not in axes:
            if not np.isfinite(delta).all() or np.any(np.diff(delta) < 1e-100):
                return None
            axes[id(delta)] = delta.copy()
            nbytes += delta.nbytes
        curves[slot] = axes[id(delta)], curve.copy(), scale
        nbytes += curve.nbytes
        if nbytes > max_bytes:
            return None
    return _PreviewCoverage(side, offsets, slots, shares, curves, darkness, ref, max_layers, nbytes)


def _preview_samples(coverage, c, k, cam, fl, rotate, annulus, table, scale, diffraction_only):
    size = len(c) // k
    rgb = np.empty((size, size, 3))
    rs = np.empty((size, size))
    clear = np.ones((size, size), bool)
    angle = math.radians(rotate % 360)
    cosine, sine = math.cos(angle), math.sin(angle)
    flash_dist = np.linalg.norm(fl)
    lamp_ang = max(3. / np.linalg.norm(cam), .004)
    x = c[None, :]
    # Whole output rows retain the original linear-light reduction across fine samples.
    # Shrink strips for dense mixes to bound temporary sample-to-material indices.
    sample_budget = min(262144, 1048576 // coverage.max_layers)
    rows = max(1, sample_budget // (len(c) * k))
    starts = range(0, size, rows)

    def shade(first):
        last = min(first + rows, size)
        y = -c[first * k:last * k, None]
        r = np.hypot(x, y)
        blank = np.zeros(r.shape, bool) if annulus is None else (r < annulus[0]) | (r >= annulus[1])
        pixels, groups = coverage.samples(x, y, cosine, sine, blank)
        sx, sy = (c[pixels % len(c)], -c[first * k + pixels // len(c)]) if diffraction_only else (x, y)
        d_t, d_r, irr = _view_geometry(cam, fl, sx, sy, flash_dist, radial=not diffraction_only)
        delta = d_t.ravel() * scale
        if not diffraction_only:
            delta = delta[pixels]
        tex = np.zeros((pixels.size, 3))
        att = None if diffraction_only else np.zeros(pixels.size)
        for slot, owner, share in groups:
            lookup = coverage.curves[slot]
            if lookup is not None:
                tex[owner] += share[..., None] * _interpolate(delta[owner], *lookup)
            if not diffraction_only:
                att[owner] += share * coverage.darkness[slot]
        light = (irr * TEX_GAIN / coverage.reference).ravel()
        tex *= (light if diffraction_only else light[pixels])[:, None]
        xyz = np.zeros(r.shape + (3,))
        xyz.reshape(-1, 3)[pixels] = tex
        linear = np.clip(xyz @ table["m"].T, 0, None)
        if not diffraction_only:
            attenuation = np.zeros_like(r)
            attenuation.ravel()[pixels] = att
            linear, clear[first:last] = _add_reflection(linear, attenuation, d_t, d_r, irr, r, lamp_ang, table, size, k)
        rgb[first:last] = linear.reshape(-1, k, size, k, 3).mean((1, 3))
        rs[first:last] = r.reshape(-1, k, size, k).mean((1, 3))

    try:
        workers = min(4, max(1, int(os.environ.get('DISCPROBE_PREVIEW_THREADS', '2'))))
    except ValueError:
        workers = 2
    if workers > 1 and len(starts) > 1:
        # Threads each own their output rows. Requests are already serialized by Renderer.
        with ThreadPoolExecutor(max_workers=workers) as executor:
            for _ in executor.map(shade, starts):
                pass
    else:
        for first in starts:
            shade(first)
    return rgb, rs, clear


def _patch_light(materials, camera, flash, at, delta_scale):
    """Each material's own light (XYZ) at one point, relative to the brightest of A5 and B9 at their best angle."""
    t = tables()
    cam, fl = np.asarray(camera, float), np.asarray(flash, float)
    x, y = np.array([[at[0]]]), np.array([[at[1]]])
    alpha = np.arctan2(y, x)
    cx, cy = unit(cam, x, y)
    lx, ly = unit(fl, x, y)
    d_t = np.abs(-(cx + lx) * np.sin(alpha) + (cy + ly) * np.cos(alpha))
    ldist = np.sqrt((fl[0] - x) ** 2 + (fl[1] - y) ** 2 + fl[2] ** 2)
    irr = (np.linalg.norm(fl) / ldist) ** 2
    ref = max(float(t["xyz"][t["specs"][s]][:, 1].max()) for s in ("A5", "B9"))
    return [material_xyz(mat, d_t * delta_scale, t)[0, 0] * irr[0, 0] * TEX_GAIN / ref for mat in materials]


def swatch_signal(materials, camera=CAMERA, flash=FLASH, at=(40., 0.), delta_scale=1.):
    """How bright each material's own light is at that point (Y, relative to a bright texture at its best angle).
    Below VEIL it is fainter than the room seen in the mirror, so the patch shows the mirror, not a colour."""
    return {mat["id"]: float(xyz[1]) for mat, xyz in zip(materials, _patch_light(materials, camera, flash, at, delta_scale))}


def swatches(materials, camera=CAMERA, flash=FLASH, at=(40., 0.), delta_scale=1.):
    """Display colour of each material on its own at one point of the disc (default r = 40 mm), with the mirror
    and the exposure of a render of that pose: what the lamp view shows for a patch of it there. delta_scale as
    render()."""
    t = tables()
    m = t["m"]
    linear = {}
    for mat, tex in zip(materials, _patch_light(materials, camera, flash, at, delta_scale)):
        rgb = np.clip(tex @ m.T, 0, None)
        rgb = rgb.mean() + (1 - DESATURATE) * (rgb - rgb.mean())
        att = 1. if canonical(mat["spec"]) == "A5" else OTHER_DARK
        linear[mat["id"]] = rgb + VEIL * np.asarray(VEIL_RGB) * (1 - ZERO_ORDER_DARK * att)
    level = max([float(v.mean()) for v in linear.values()] + [VEIL])
    out = {}
    import colorsys
    for ident, v in linear.items():
        v = np.clip(v * (.85 / level), 0, 1)
        enc = np.where(v <= .0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - .055)
        rgb = [int(c) for c in np.rint(enc * 255)]
        hue = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[0] * 360
        out[ident] = dict(rgb=rgb, hue=hue, dark=max(rgb) < 85 or max(rgb) - min(rgb) < 12)
    return out



def burn_colours(materials, table=None):
    """The colour each material shows when it lights up (its brightest viewing angle in the A3 v3 table), at a
    common display brightness: the colour the Disc Neo card gives it. Keyed by material id and canonical spec.
    RND and textures without light get none."""
    t = tables() if table is None else table
    m = t["m"]
    out = {}
    for mat in materials:
        curve = material_xyz(mat, t["delta"], t)
        if not curve[:, 1].max() > 0:
            continue
        rgb = np.clip(curve[int(np.argmax(curve[:, 1]))] @ m.T, 0, None)
        rgb = rgb.mean() + (1 - DESATURATE) * (rgb - rgb.mean())
        v = np.clip(rgb * (.85 / max(float(rgb.max()), 1e-9)), 0, 1)
        enc = np.where(v <= .0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - .055)
        out[mat["id"]] = out[canonical(mat["spec"])] = [int(c) for c in np.rint(enc * 255)]
    return out
