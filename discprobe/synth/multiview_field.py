"""Sample multiview picture layers and alignment marks on the DVD spiral."""

import json
import math
from pathlib import Path

import numpy as np

from ..editor_ops import polygon
from .target import SlotField
from .testdisc import MAX_TEXTURE_DRIFT, _arrow_points, texture_drift
from .testdisc_t3 import STAMP_KEEP, TRACK_MM, T3, _bearing_deg, _read_layers


STAMP_CLOCK = 7.5
BG_R0 = 25.0
CELL_MM = 0.020
MIX_SEED = 20261208
STRIPS = ("d363", "cap020", "cap015", "flat")
STRIP_R = (28.0, 50.0)
STRIP_DEG, GAP_DEG = 14.0, 3.0
ARROW_TIP_MM = 52.8


def check_base_texture(spec, layer):
    try:
        drift = texture_drift(spec) if spec else None
    except (TypeError, ValueError):
        drift = None
    if drift is None or drift > MAX_TEXTURE_DRIFT:
        raise ValueError(f'“{layer}”的纹理 {spec} 未通过光栅通道检查。请换一种纹理。 / '
                         f'Texture {spec} in “{layer}” failed the grating channel check. Choose another texture.')


def _hash01(x, y, salt):
    ix = np.floor((x + 60) / CELL_MM).astype(np.uint64)
    iy = np.floor((60 - y) / CELL_MM).astype(np.uint64)
    h = (ix + iy * np.uint64(6000) + np.uint64(MIX_SEED + salt)) * np.uint64(0x9E3779B97F4A7C15)
    h = (h ^ (h >> 30)) * np.uint64(0xBF58476D1CE4E5B9)
    h = (h ^ (h >> 27)) * np.uint64(0x94D049BB133111EB)
    h ^= h >> 31
    return (h >> 11).astype(np.float64) / float(1 << 53)


class MultiviewField(T3):
    """Ordered, independently rotated pictures with optional dark mix and control arcs.

    ``layers`` accepts one named-layer NPZ or a sequence of NPZs with the same
    period palette. Historical targets keep the T3 grating arrow. New targets
    can request the 12 o'clock random-data arrow. ``base`` optionally supplies
    a ``design_npy`` on the data-side 120 mm grid and its ``textures``. The
    optional ``layers`` array names the origin of each texture for diagnostics.
    """

    replace_pictures = True
    preserve_stamp = True

    def __init__(self, layers, *, mixes=None, background=None, controls=(), arrow="random", base=None):
        paths = [Path(layers)] if isinstance(layers, (str, Path)) else [Path(path) for path in layers]
        if not paths:
            raise ValueError("at least one layer archive is required")
        super().__init__(paths[0])
        self.layer_paths = paths
        for path in paths[1:]:
            periods, pictures = _read_layers(path)
            if not np.array_equal(self.periods, periods):
                raise ValueError(f"{path} uses a different period palette")
            self.layers.extend(pictures)
        for layer in self.layers:
            shape = (layer["H"], layer["W"])
            idx, w = layer["idx"], layer["w"]
            if (not np.isfinite([layer["x0"], layer["y1"], layer["px"], layer["rot"]]).all()
                    or layer["px"] <= 0 or min(shape) <= 0
                    or idx.ndim != 3 or idx.shape[:2] != shape or idx.shape[2] == 0 or w.shape != idx.shape
                    or not np.issubdtype(idx.dtype, np.integer) or np.any((idx < -1) | (idx > self.bg))
                    or not np.all(np.isfinite(w) & (w >= 0))):
                raise ValueError(f"invalid multiview layer: {layer['name']}")
        self.mixes_path = Path(mixes) if mixes is not None else None
        self.background = background
        self.controls = tuple(controls)
        self.mixes = {}
        if self.mixes_path is not None:
            recipes = json.loads(self.mixes_path.read_text(encoding="utf-8"))["mixes"]
            for name, recipe in recipes.items():
                indices, cumulative = [], []
                total = 0.0
                for spec, share in recipe["textures"]:
                    if not math.isfinite(share) or share <= 0:
                        raise ValueError(f"mix {name} has a nonpositive or nonfinite share")
                    if spec not in self.textures:
                        if texture_drift(spec) > MAX_TEXTURE_DRIFT:
                            raise ValueError(f"{spec} drifts beyond {MAX_TEXTURE_DRIFT}")
                        self.textures.append(spec)
                    indices.append(self.textures.index(spec))
                    total += share
                    cumulative.append(total)
                if not indices:
                    raise ValueError(f"mix {name} contains no textures")
                self.mixes[name] = (np.array(indices, np.int16), np.array(cumulative) / total, recipe)
        used = {*self.controls} | ({background} if background is not None else set())
        if used - self.mixes.keys():
            raise ValueError(f"unknown texture mixes: {', '.join(sorted(used - self.mixes.keys()))}")
        if arrow not in ("random", "grating"):
            raise ValueError("arrow must be random or grating")
        if arrow == "random":
            self.random_arrow = _arrow_points(ARROW_TIP_MM)
            self.textures.append("RND")
        else:
            self.random_arrow = None
        self.base = None
        if base is not None:
            labels = np.load(base['design_npy'], mmap_mode='r', allow_pickle=False)
            specs = base['textures']
            layers = base.get('layers', [f'底图格 / Base slot {i}' for i in range(len(specs))])
            if (labels.dtype != np.uint8 or labels.ndim != 2 or labels.shape[0] != labels.shape[1]
                    or not labels.size or not 1 <= len(specs) == len(layers) <= 256
                    or int(labels.max()) >= len(specs)):
                raise ValueError('Invalid multiview base label grid or texture table')
            slots = [-1]  # Label zero leaves the base uncovered.
            for spec, layer in zip(specs[1:], layers[1:], strict=True):
                check_base_texture(spec, layer)
                if spec not in self.textures:
                    self.textures.append(spec)
                slots.append(self.textures.index(spec))
            self.base = labels, np.asarray(slots, dtype=np.int16)

    def _paint_base(self, x, y, period, tex, keep):
        labels, slots = self.base
        side = labels.shape[0]
        free = (period == 0) & (tex == -1) & ~keep & (np.abs(x) < 60) & (np.abs(y) < 60)
        col = np.minimum(side - 1, ((x[free] + 60) * (side / 120)).astype(np.intp))
        row = np.minimum(side - 1, ((60 - y[free]) * (side / 120)).astype(np.intp))
        chosen = slots[labels[row, col]]
        tex[free] = chosen
        free[free] = chosen >= 0
        return free

    def _pictures(self, radius, x, y, period, tex):
        track = np.floor(radius / TRACK_MM)
        for layer in self.layers:
            a = math.radians(layer["rot"])
            c, s = math.cos(a), math.sin(a)
            self._paint_picture(layer, track, x * c - y * s, x * s + y * c, period, tex,
                                replace=self.replace_pictures)

    @staticmethod
    def stamp_zone(radius, angle):
        d = np.abs((_bearing_deg(angle) - STAMP_CLOCK * 30.0 + 180) % 360 - 180)
        return (radius >= STAMP_KEEP["r"][0]) & (radius <= STAMP_KEEP["r"][1]) & (d <= STAMP_KEEP["half_deg"])

    def strip_masks(self, radius, angle):
        gap = np.zeros(radius.shape, bool)
        if not self.controls:
            return [], gap
        bearing = _bearing_deg(angle)
        ring = (radius >= STRIP_R[0]) & (radius <= STRIP_R[1])
        start = 180 + (len(self.controls) * (STRIP_DEG + GAP_DEG) - GAP_DEG) / 2
        masks = []
        for k in range(len(self.controls)):
            high = start - k * (STRIP_DEG + GAP_DEG)
            masks.append(ring & (bearing > high - STRIP_DEG) & (bearing <= high))
            if k:
                gap |= ring & (bearing > high) & (bearing <= high + GAP_DEG)
        return masks, gap

    def _fill(self, mask, x, y, period, tex, name, salt):
        indices, cumulative, _ = self.mixes[name]
        sample = _hash01(x[mask], y[mask], salt)
        tex[mask] = indices[np.minimum(np.searchsorted(cumulative, sample, side="right"), len(indices) - 1)]
        period[mask] = 0

    def __call__(self, radius, angle):
        x, y = radius * np.cos(angle), radius * np.sin(angle)
        period = np.zeros(radius.shape)
        tex = np.full(radius.shape, -1, dtype=np.int16)
        self._pictures(radius, x, y, period, tex)
        if self.random_arrow is None:
            self._arrow(radius, x, y, period, tex)
        else:
            possible = ((y >= self.random_arrow[:, 1].min()) & (y <= ARROW_TIP_MM)
                        & (np.abs(x) <= np.abs(self.random_arrow[:, 0]).max()))
            marked = possible.copy()
            marked[possible] = polygon(x[possible], y[possible], self.random_arrow)
            tex[marked], period[marked] = self.textures.index("RND"), 0

        keep = self.stamp_zone(radius, angle)
        period[keep], tex[keep] = 0, -1
        base = self._paint_base(x, y, period, tex, keep) if self.base is not None else False
        if self.background is not None or self.controls:
            masks, gap = self.strip_masks(radius, angle)
            if self.background is not None:
                background = (radius >= BG_R0) & ~keep & ~gap & (((period == 0) & (tex == -1)) | (tex == 0))
                if self.base is not None:
                    background &= ~base
                for mask in masks:
                    background &= ~mask
                self._fill(background, x, y, period, tex, self.background, 0)
            for k, (name, mask) in enumerate(zip(self.controls, masks), 1):
                if self.preserve_stamp:
                    mask = mask & ~keep
                self._fill(mask, x, y, period, tex, name, k)
        return SlotField(period, phase_jump_um=0.0, tex=tex)

    def metadata(self):
        meta = super().metadata()
        meta["name"] = "Multiview"
        del meta["bands"]
        if len(self.layer_paths) > 1:
            meta["layers"] = [path.resolve().as_posix() for path in self.layer_paths]
        for picture, layer in zip(meta["pictures"], self.layers):
            picture["rotation_cw_deg"] = layer["rot"]
        meta["stamp_zone"] = dict(clock=STAMP_CLOCK, **STAMP_KEEP)
        if self.base is not None:
            meta['base_grid'] = dict(side=self.base[0].shape[0], background_label=0)
        if self.random_arrow is not None:
            meta["arrow"] = dict(texture="RND", data_side_mm=self.random_arrow.tolist(), tip_mm=ARROW_TIP_MM)
        if self.background is not None:
            meta["background"] = dict(mix=self.background, r0_mm=BG_R0, cell_um=CELL_MM * 1000,
                                      mixes=self.mixes_path.as_posix(),
                                      replaces="D363 inside the picture and neutral data outside it")
        if self.controls:
            meta["control_arcs"] = dict(order_clockwise=list(self.controls), radius_mm=STRIP_R,
                                        deg=STRIP_DEG, gap_deg=GAP_DEG, centre="6 o'clock")
        if self.mixes:
            meta["mixes"] = {name: {key: recipe[key] for key in ("textures", "main_max", "overall_max") if key in recipe}
                             for name, (_, _, recipe) in self.mixes.items()}
        return meta
