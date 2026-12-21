"""Solve a set of rendered views as area mixtures of DVD gratings."""

from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass
from itertools import repeat
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from scipy.ndimage import shift
from scipy.optimize import linprog

from .testdisc_t3 import BLACK


PIXEL_MM = 0.1333 / 4
MAX_MIX = 20
MODES = ("white", "colour", "free")
CALIBRATION = Path(__file__).with_name("multiview_calibration.npz")
ORBIT = (-5.79, -5.309, -4.786, -4.219, -3.599, -2.925, -2.193, -1.393,
         -0.524, 0.426, 1.464, 2.596, 3.833, 5.19, 6.676, 8.306)
POSE_DELTA = (0.1862, 0.2024, 0.22, 0.2391, 0.2599, 0.2825, 0.307, 0.3337,
              0.3626, 0.3941, 0.4284, 0.4656, 0.506, 0.55, 0.5978, 0.6497)
WHITE_WINDOW = (0.25, 0.50)
WHITE_WEIGHT = 0.2
MAX_SURFACE_CLIPPED = 0.01


@dataclass(frozen=True)
class MultiviewResult:
    canvas: np.ndarray
    idx: np.ndarray
    w: np.ndarray
    ach: np.ndarray
    periods_cb: np.ndarray
    report: dict

    def save(self, path, *, name="picture", rotation_cw_deg=0.0):
        """Write the legacy named-layer format plus the render-order XYZ prediction."""
        if not name or any(char in name for char in "/\\\0") or not math.isfinite(rotation_cw_deg):
            raise ValueError("invalid layer name or rotation")
        path = Path(path)
        with TemporaryDirectory(prefix=".multiview-", dir=path.parent) as folder:
            staged = Path(folder) / "layer.npz"
            np.savez_compressed(staged, names=[name], periods_cb=self.periods_cb, background=BLACK, ach=self.ach,
                                **{f"{name}__canvas": self.canvas, f"{name}__idx": self.idx,
                                   f"{name}__w": self.w, f"{name}__rot": rotation_cw_deg})
            staged.replace(path)


@dataclass(frozen=True)
class _Calibration:
    periods: np.ndarray
    delta: np.ndarray
    xyz: np.ndarray
    white: np.ndarray
    rgb_to_xyz: np.ndarray

    @classmethod
    def load(cls, path):
        with np.load(path) as data:
            periods, delta, xyz = (data[k] for k in ("periods_cb", "delta", "xyz"))
            white = data["paper_white"]
            rgb_to_xyz = np.linalg.inv(data["xyz_to_srgb"])
        if (periods.ndim != 1 or len(periods) == 0 or np.any(periods <= 0) or len(periods) > 32767
                or delta.ndim != 1 or len(delta) < 2 or np.any(np.diff(delta) <= 0)
                or xyz.shape != (len(periods) + 1, len(delta), 3) or np.any(xyz[-1])
                or white.shape != (3,) or np.any(white <= 0) or rgb_to_xyz.shape != (3, 3)
                or not all(np.isfinite(a).all() for a in (periods, delta, xyz, white, rgb_to_xyz))):
            raise ValueError("invalid multiview calibration table")
        return cls(periods, delta, xyz, white / white[1], rgb_to_xyz)

    def response(self, delta, irradiance):
        grid = self.delta
        upper = np.clip(np.searchsorted(grid, delta), 1, len(grid) - 1)
        fraction = (delta - grid[upper - 1]) / (grid[upper] - grid[upper - 1])
        xyz = (1 - fraction)[None, :, None] * self.xyz[:, upper - 1] + fraction[None, :, None] * self.xyz[:, upper]
        xyz[:, (delta < grid[0]) | (delta > grid[-1])] = 0
        attenuation = np.minimum(np.exp(-2.2 * (delta - 0.25)), 1.3)
        return (xyz * attenuation[None, :, None]) * irradiance[None, :, None]


def _rgba(view):
    if isinstance(view, (str, Path)):
        import cv2

        # imdecode handles Unicode paths on Windows. OpenCV preserves all 16 bits.
        with open(view, "rb") as file:
            rgba = cv2.imdecode(np.frombuffer(file.read(), np.uint8), cv2.IMREAD_UNCHANGED)
        if rgba is None or rgba.ndim != 3 or rgba.shape[-1] != 4 or rgba.dtype != np.uint16:
            raise ValueError(f"expected a 16-bit RGBA PNG: {view}")
        return rgba[..., [2, 1, 0, 3]].astype(np.float32) / 65535.0
    rgba = np.asarray(view)
    if rgba.ndim != 3 or rgba.shape[-1] != 4 or min(rgba.shape[:2]) == 0:
        raise ValueError("view arrays must have shape (height, width, 4)")
    if rgba.dtype == np.uint16:
        return rgba.astype(np.float32) / 65535.0
    if np.issubdtype(rgba.dtype, np.floating) and np.all((rgba >= 0) & (rgba <= 1)):
        return rgba.astype(np.float32, copy=False)
    raise ValueError("view arrays must be uint16 or floats in [0, 1]")


def _shift_horizontal(pixels, dx):
    if abs(dx) >= pixels.shape[1]:
        return np.zeros_like(pixels)
    offsets = (0, dx) if pixels.ndim == 2 else (0, dx, 0)
    return shift(pixels, offsets, order=1, mode="grid-constant", cval=0, prefilter=False)


def _renders(views, size, rgb_to_xyz, crop, bottom_fade, *, shifts_mm=None):
    width, height = size
    xyz = np.empty((height, width, len(views), 3), np.float32)
    alpha = np.zeros((height, width), np.float32)
    clipped = [0.0] * len(views)

    def resize(channel):
        return np.asarray(Image.fromarray(channel.astype(np.float32, copy=False)).resize(size, Image.Resampling.BOX))

    for index, view in enumerate(views):
        rgba = _rgba(view)
        if crop is not None:
            left, top, right, bottom = crop
            if not (0 <= left < right <= rgba.shape[1] and 0 <= top < bottom <= rgba.shape[0]):
                raise ValueError("crop must lie inside every render")
            rgba = rgba[top:bottom, left:right]
        rgb = rgba[..., [0, 1, 2]]
        linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        a = rgba[..., 3].copy()
        fade_rows = int(len(a) * bottom_fade)
        if fade_rows:
            a[-fade_rows:] *= (np.arange(fade_rows - 1, -1, -1, dtype=float) / fade_rows).astype(np.float32)[:, None]
        premultiplied = linear @ rgb_to_xyz.T * a[..., None]
        if shifts_mm is not None and shifts_mm[index] != 0:
            # Scale to cropped source pixels before the normal BOX resize. Shift both
            # premultiplied light and coverage so transparent RGB cannot make a fringe.
            dx = float(shifts_mm[index]) / (width * PIXEL_MM) * a.shape[1]
            original = a.sum(dtype=np.float64)
            a = _shift_horizontal(a, dx)
            if original:
                clipped[index] = max(0.0, (original - a.sum(dtype=np.float64)) / original)
            premultiplied = _shift_horizontal(premultiplied, dx)
        for channel in range(3):
            xyz[:, :, index, channel] = resize(premultiplied[..., channel])
        np.maximum(alpha, resize(a), out=alpha)
    return xyz, alpha, clipped


def _view_eyes(xy, eye, lamp):
    points = np.column_stack((xy, np.zeros(len(xy))))
    to_eye, to_lamp = eye - points, lamp - points
    distance_squared = (to_lamp * to_lamp).sum(1)
    directions = to_eye / np.linalg.norm(to_eye, axis=1, keepdims=True) + to_lamp / np.sqrt(distance_squared)[:, None]
    tangent = np.column_stack((-xy[:, 1], xy[:, 0])) / np.linalg.norm(xy, axis=1)[:, None]
    return np.abs((directions[:, :2] * tangent).sum(1)), (lamp ** 2).sum() / distance_squared


def _rig(beta, azimuth):
    tilt = math.radians(25.0)
    st, ct = math.sin(tilt), math.cos(tilt)
    x, z = ct * math.sin(beta), ct * math.cos(beta)
    c, s = math.cos(azimuth), math.sin(azimuth)
    eye = 400.0 * np.array([c * x + s * st, s * x - c * st, z])
    lamp = 2000.0 * np.array([c * x - s * st, s * x + c * st, z])
    return eye, lamp


def _rigs(pose_delta, centre):
    azimuth = math.atan2(-centre[0], centre[1])
    point = np.asarray(centre)[None, :]
    betas = np.radians(np.linspace(0, 45, 9001))
    attainable = np.array([_view_eyes(point, *_rig(beta, azimuth))[0][0] for beta in betas])
    start = int(np.argmin(attainable))
    return [_rig(beta, azimuth) for beta in np.interp(pose_delta, attainable[start:], betas[start:])]


def _chroma_reference(poses, calibration):
    white = calibration.white[[0, 2]]
    refs = np.tile(white, (len(poses), 1))
    weights = np.full(len(poses), 0.15 * WHITE_WEIGHT)
    amber, red = (calibration.rgb_to_xyz @ np.array(rgb) for rgb in ((1, 0.55, 0.12), (1, 0.28, 0.05)))
    amber, red = amber[[0, 2]] / amber[1], red[[0, 2]] / red[1]
    for i, delta in enumerate(poses):
        if 0.25 - 1e-3 <= delta <= 0.50 + 1e-3:
            weights[i] = WHITE_WEIGHT
        elif 0.50 < delta <= 0.70 + 1e-3:
            fraction = (delta - 0.50) / (0.70 - 0.50)
            if fraction <= 0.5:
                refs[i] = white + (fraction / 0.5) * (amber - white)
            else:
                refs[i] = amber + ((fraction - 0.5) / 0.5) * (red - amber)
            weights[i] = WHITE_WEIGHT * (1 - 0.5 * fraction)
    return refs, weights


def _flat_limit(response, white, tolerance):
    x, y, z = response.transpose(2, 1, 0)
    count = len(response)
    constraints = []
    for X, Y, Z in zip(x, y, z):
        constraints.append(np.r_[-Y, 1.0])
        for component, ratio in ((X, white[0]), (Z, white[2])):
            diff = component - ratio * Y
            margin = tolerance * ratio * Y
            constraints.extend((np.r_[diff - margin, 0.0], np.r_[-diff - margin, 0.0]))
    fit = linprog(np.r_[np.zeros(count), -1.0], A_ub=np.array(constraints), b_ub=np.zeros(len(constraints)),
                  A_eq=np.r_[np.ones(count), 0.0][None], b_eq=[1.0], bounds=(0, None), method="highs")
    if not fit.success:
        raise RuntimeError(f"could not solve the brightness ceiling: {fit.message}")
    return float(-fit.fun)


def _lp(response, target, chroma, weight):
    count, views, _ = response.shape
    x, y, z = response.transpose(2, 1, 0)
    a = np.zeros((3 * views + 1, count + 6 * views))
    a[:views, :count] = y
    a[views:2 * views, :count] = x - chroma[:, :1] * y
    a[2 * views:3 * views, :count] = z - chroma[:, 1:] * y
    a[-1, :count] = 1
    eye = np.eye(views)
    for loss in range(3):
        rows = slice(loss * views, (loss + 1) * views)
        start = count + loss * 2 * views
        a[rows, start:start + views] = -eye
        a[rows, start + views:start + 2 * views] = eye
    objective = np.r_[np.zeros(count), np.ones(2 * views), np.tile(weight, 4)]
    fit = linprog(objective, A_eq=a, b_eq=np.r_[target, np.zeros(2 * views), 1.0],
                  bounds=(0, None), method="highs")
    return fit.x[:count] if fit.success else None


def _solve_pixel(response, target, chroma, weight):
    brightness = response[..., 1]
    black = len(response) - 1
    candidates = set(np.argsort(brightness.max(1))[:16]) | {black}
    for view, column in enumerate(brightness.T):
        other = np.delete(brightness, view, axis=1).max(1)
        candidates.update(np.argsort(-(column / (other + 1e-3)))[:16])
        candidates.update(np.argsort(-column)[:4])
    selected = np.array(sorted(candidates))
    shares = _lp(response[selected], target, chroma, weight)
    if shares is None:
        raise RuntimeError("could not solve the per-pixel grating mixture")
    ranked = np.argsort(-shares)
    strongest = selected[ranked[(shares[ranked] > 1e-4) & (selected[ranked] != black)]][:16]
    palette = np.array(sorted({*strongest, black}))
    reduced = _lp(response[palette], target, chroma, weight)
    if reduced is not None:
        selected, shares = palette, reduced
    ranked = sorted(np.flatnonzero(shares > 1e-4), key=lambda k: -shares[k])
    indices = selected[ranked[:MAX_MIX]]
    weights = shares[ranked[:MAX_MIX]].copy()
    weights[0] += sum(shares[k] for k in ranked[MAX_MIX:])
    weights /= weights.sum()
    predicted = (weights[:, None, None] * response[indices]).sum(0).astype(np.float32)
    order = np.argsort(-weights)
    weights = weights[order]
    return indices[order], weights / weights.sum(), predicted


def _solve_chunk(calibration, rigs, scale, job):
    xy, targets, chromas, weights = job
    deltas, irradiances = (np.stack(items, axis=1) for items in zip(*(_view_eyes(xy, *rig) for rig in rigs)))
    return [_solve_pixel(calibration.response(delta, irradiance), scale * target, chroma, weight)
            for delta, irradiance, target, chroma, weight in zip(deltas, irradiances, targets, chromas, weights)]


def _metrics(actual, target, desired, limit):
    mask = target >= 0.05
    if not np.any(mask) or limit == 0:
        return dict(lum_ratio_median=None, lum_abs_err_rel=None, chroma_dxy_median=None, chroma_dxy_p90=None)
    actual, desired = actual[mask], desired[mask]
    goal_y = target[mask] * limit
    actual_y = actual[:, 1]
    with np.errstate(invalid="ignore", divide="ignore"):
        actual_xy = actual[:, :2] / actual.sum(-1, keepdims=True)
        desired_xy = desired[:, :2] / desired.sum(-1, keepdims=True)
    error = np.linalg.norm(actual_xy - desired_xy, axis=-1)
    finite = error[np.isfinite(error)]
    return dict(lum_ratio_median=float(np.median(actual_y / goal_y)),
                lum_abs_err_rel=float(np.mean(np.abs(actual_y - goal_y)) / limit),
                chroma_dxy_median=float(np.median(finite)) if len(finite) else None,
                chroma_dxy_p90=float(np.percentile(finite, 90)) if len(finite) else None)


def solve(views, orbit, *, centre_mm, size_mm, mode="white", fade_views=None, pose_delta=None,
          crop=None, bottom_fade=0.0, patch=None, calibration=CALIBRATION, workers=1,
          rig_centre_mm=None, rotation_cw_deg=0, progress=None, surface_depth_mm=0.0):
    """Solve 16-bit PNG or RGBA arrays, in increasing orbit order (degrees).

    Canvas coordinates are on the data side, x right and y up. Crop is a render
    rectangle (left, top, right, bottom) in pixels. Patch is a 4 mm square at a
    picture-relative x/y, with the full canvas retained in the output.
    Surface depth is measured from the renders' zero-parallax plane at the
    picture's physical scale, with positive depth behind that plane.
    """
    views = tuple(views)
    orbit = np.asarray(orbit, dtype=float)
    if (not views or orbit.shape != (len(views),) or not np.isfinite(orbit).all()
            or np.any(np.diff(orbit) <= 0)):
        raise ValueError("one finite, strictly increasing orbit angle is required per view")
    shifts_mm = None
    surface_depth_mm = float(surface_depth_mm)
    if not math.isfinite(surface_depth_mm):
        raise ValueError("Enter a finite depth in millimetres.")
    if surface_depth_mm:
        if np.any(np.abs(orbit) >= 90):
            raise ValueError("To move a layer onto the disc, use camera angles between −90° and +90°.")
        # For a camera to the right (+orbit), a point behind the original plane
        # (+depth) appears to its right by depth * tan(orbit) in the shear model.
        # Subtract that displacement. If the render camera sweeps g times the
        # viewing angle, this uses tan(g * viewing_angle) directly via orbit.
        # pose_delta only places the frames in the DVD response model.
        with np.errstate(over="ignore"):
            shifts_mm = -surface_depth_mm * np.tan(np.radians(orbit))
        if not np.isfinite(shifts_mm).all():
            raise ValueError("The depth is too large. Enter a smaller depth in millimetres.")
    if pose_delta is None:
        if orbit[0] < ORBIT[0] or orbit[-1] > ORBIT[-1]:
            raise ValueError("orbit outside the T6 calibration requires explicit pose_delta values")
        pose_delta = np.interp(orbit, ORBIT, POSE_DELTA)
    delta = np.asarray(pose_delta, dtype=float)
    if (delta.shape != orbit.shape or not np.isfinite(delta).all() or np.any(np.diff(delta) <= 0)
            or delta[0] <= 0.17 or delta[-1] >= 0.76):
        raise ValueError("pose_delta must increase within the guard poses (0.17, 0.76)")
    if fade_views is None:
        fade_views = np.where(delta < 0.235, 0.3, np.where(delta < 0.249, 0.6, 1.0))
    fade = np.asarray(fade_views, dtype=float)
    if fade.shape != orbit.shape or not np.all((0 <= fade) & (fade <= 1)):
        raise ValueError("one fade multiplier in [0, 1] is required per view")
    if mode not in MODES or workers < 1 or not 0 <= bottom_fade <= 1:
        raise ValueError("invalid mode, worker count or bottom fade")
    centre = np.asarray(centre_mm, dtype=float)
    size = np.asarray(size_mm, dtype=float)
    if (centre.shape != (2,) or not np.isfinite(centre).all() or not 0 < np.linalg.norm(centre) <= 60
            or size.shape != (2,) or not np.all((PIXEL_MM / 2 < size) & (size <= 120))):
        raise ValueError("expected a nonzero disc centre offset and a positive picture size in mm")
    width, height = (round(value / PIXEL_MM) for value in size)
    x0 = centre[0] - width * PIXEL_MM / 2
    y1 = centre[1] + height * PIXEL_MM / 2
    x, y = np.meshgrid(x0 + (np.arange(width) + 0.5) * PIXEL_MM, y1 - (np.arange(height) + 0.5) * PIXEL_MM)
    rotation = math.radians(rotation_cw_deg)
    c, s = math.cos(rotation), math.sin(rotation)
    world_x, world_y = c * x + s * y, -s * x + c * y
    world_centre = np.array([c * centre[0] + s * centre[1], -s * centre[0] + c * centre[1]])
    radius = np.hypot(world_x, world_y)
    azimuth = np.degrees(np.arctan2(world_y, world_x))
    centre_azimuth = np.degrees(np.arctan2(world_centre[1], world_centre[0]))
    inside = (radius >= 25.9) & (radius < 51.3) & (np.abs((azimuth - centre_azimuth + 180) % 360 - 180) < 40)
    if patch is not None:
        px, py = patch
        if not np.isfinite([px, py]).all():
            raise ValueError("patch offsets must be finite")
        inside &= (np.abs(x - (centre[0] + px)) < 2) & (np.abs(y - (centre[1] + py)) < 2)

    model = _Calibration.load(calibration)
    xyz, alpha, clipped = _renders(views, (width, height), model.rgb_to_xyz, crop, bottom_fade, shifts_mm=shifts_mm)
    if shifts_mm is not None:
        worst = int(np.argmax(clipped))
        if clipped[worst] > MAX_SURFACE_CLIPPED:
            raise ValueError(f"View {worst + 1} would lose {clipped[worst]:.2%} of its picture "
                             f"(limit {MAX_SURFACE_CLIPPED:.0%}). Add transparent space on both sides of every render "
                             "and use a wider canvas.")
    body = (alpha > 0.5) & inside
    frame_xyz = xyz[body]
    del xyz
    y_values = frame_xyz[..., 1]
    p995 = np.percentile(y_values, 99.5) if y_values.size else 0.0
    normalization = p995 if p995 > 0 else y_values.max(initial=0)
    intensity = np.clip(y_values / normalization, 0, 1) * fade if normalization > 0 else np.zeros_like(y_values, dtype=float)
    active = intensity.max(axis=1) >= 0.02
    locations = np.flatnonzero(body)[active]
    frame_xyz, intensity = frame_xyz[active], intensity[active]
    xy = np.column_stack((world_x.flat[locations], world_y.flat[locations]))

    guarded = np.r_[0.13, 0.17, delta, 0.76, 0.82]
    poses = np.empty(2 * len(guarded) - 1)
    poses[::2] = guarded
    poses[1::2] = [math.sqrt(a * b) for a, b in zip(guarded[:-1], guarded[1:])]
    real = np.arange(4, 4 + 2 * len(delta), 2)
    padded = np.pad(intensity, ((0, 0), (2, 2)))
    targets = np.empty((len(xy), len(poses)))
    targets[:, ::2] = padded
    targets[:, 1::2] = 0.5 * (padded[:, :-1] + padded[:, 1:])
    refs, weight = _chroma_reference(poses, model)
    chromas = np.broadcast_to(refs, (len(xy), *refs.shape))
    weights = np.broadcast_to(weight, targets.shape)
    if mode == "free":
        weights = np.zeros_like(weights)
    elif mode == "colour":
        lum = frame_xyz[..., 1:2]
        with np.errstate(invalid="ignore", divide="ignore"):
            source = frame_xyz[..., [0, 2]] / lum
        source[lum[..., 0] < 1e-6] = np.nan
        padded_chroma = np.pad(source.astype(float), ((0, 0), (2, 2), (0, 0)), constant_values=np.nan)
        chromas = np.empty((len(xy), len(poses), 2))
        chromas[:, ::2] = padded_chroma
        left, right = padded_chroma[:, :-1], padded_chroma[:, 1:]
        chromas[:, 1::2] = np.where(np.isnan(left), right, np.where(np.isnan(right), left, 0.5 * (left + right)))
        pad = np.isnan(chromas[..., 0])
        chromas = np.where(pad[..., None], refs, chromas)
        weights = np.where(pad, weight, np.where(targets >= 0.02, WHITE_WEIGHT, 0.0))

    rigs = _rigs(poses, world_centre if rig_centre_mm is None else rig_centre_mm)
    d, e = (np.concatenate(values) for values in zip(*(_view_eyes(world_centre[None, :], *rig) for rig in rigs)))
    white = (d >= WHITE_WINDOW[0] - 1e-3) & (d <= WHITE_WINDOW[1] + 1e-3)
    at_centre = model.response(d[white], e[white])
    lit = _flat_limit(at_centre, model.white, 0.10) if np.any(white) else 0.0
    lit_free = _flat_limit(at_centre, model.white, 1e6) if np.any(white) else 0.0
    ceiling = lit_free if mode == "free" else lit

    idx = np.full((height * width, MAX_MIX), -1, np.int16)
    w = np.zeros(idx.shape, np.float32)
    ach = np.zeros((height * width, len(orbit), 3), np.float32)
    idx[inside.ravel(), 0], w[inside.ravel(), 0] = len(model.periods), 1.0
    # Bound queued work even on Python versions where Executor.map eagerly consumes its input.
    chunk = 128
    window = chunk * max(1, 2 * workers)
    if len(xy) and ceiling > 0:
        with ProcessPoolExecutor(workers) if workers > 1 else nullcontext() as executor:
            run = executor.map if executor is not None else map
            for offset in range(0, len(xy), window):
                slices = (slice(start, min(start + chunk, offset + window))
                          for start in range(offset, min(len(xy), offset + window), chunk))
                jobs = ((xy[s], targets[s], chromas[s], weights[s]) for s in slices)
                batches = run(_solve_chunk, repeat(model), repeat(rigs), repeat(ceiling), jobs)
                for batch in batches:
                    for indices, shares, prediction in batch:
                        p = locations[offset]
                        idx[p, :len(indices)], w[p, :len(shares)] = indices, shares
                        ach[p] = prediction[real]
                        offset += 1
                    if progress:
                        progress(offset / len(xy))
    report = dict(mode=mode, lit=lit, lit_free=lit_free, brightness_limit=ceiling, input_y_p995=float(p995),
                  inside_pixels=int(inside.sum()), body_pixels=int(body.sum()), lit_pixels=len(xy),
                  orbit=orbit.tolist(), pose_delta=poses.tolist(), real_poses=real.tolist(), fade_views=fade.tolist())
    report.update(_metrics(ach[locations], intensity, frame_xyz, ceiling))
    if shifts_mm is not None:
        report["surface_depth_mm"] = surface_depth_mm
        report["surface_shift_mm"] = shifts_mm.tolist()
        report["surface_clipped_fraction"] = clipped
    if rig_centre_mm is not None:
        report["views"] = []
        for i, angle in enumerate(orbit):
            metrics = _metrics(ach[locations, i], intensity[:, i], frame_xyz[:, i], ceiling)
            ratio = metrics['lum_ratio_median']
            report["views"].append(dict(angle=float(angle), requested_pixels=int((intensity[:, i] >= .05).sum()),
                                        below_target=bool((ratio is not None and ratio < .65)
                                                          or (ceiling == 0 and np.any(intensity[:, i] >= .05))), **metrics))
    return MultiviewResult(np.array([x0, y1, PIXEL_MM, width, height]), idx.reshape(height, width, MAX_MIX),
                           w.reshape(height, width, MAX_MIX), ach.reshape(height, width, len(orbit), 3),
                           model.periods, report)
