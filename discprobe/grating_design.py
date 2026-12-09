"""Render the frames of a grating group in a portable editor work."""
from dataclasses import dataclass
from contextlib import ExitStack
import base64
import io
import math
from pathlib import Path
import secrets
import tempfile

import numpy as np
from PIL import Image

from . import editor_ops
from .gratingcard import GRID, read_json
from .i18n import tr

PITCH = 120 / GRID


@dataclass
class GratingDesign:
    layers: list[tuple[dict, float]]
    angles: list[float]
    titles: list[str]
    axis: str
    box: tuple[int, int, int, int]

    @property
    def width(self):
        return (self.box[2] - self.box[0]) * PITCH

    @property
    def centre(self):
        x0, y0, x1, y1 = self.box
        return ((x0 + x1) * PITCH / 2 - 60, 60 - (y0 + y1) * PITCH / 2)

    def pictures(self):
        for layer, height in self.layers:
            yield _render(layer, height, self.box)


def prepare(document, *, allow_ordinary=False):
    """Validate a saved work or compose document with one DVD grating group."""
    if not isinstance(document, dict) or not isinstance(document.get("layers"), list):
        raise ValueError(tr("Invalid grating design document."))
    if len(document["layers"]) > 16:
        raise ValueError(tr("Invalid grating design document."))
    if document.get("media", "dvd") != "dvd":
        raise ValueError(tr("The grating card requires a DVD design."))
    for layer in document["layers"]:
        if not isinstance(layer, dict):
            raise ValueError(tr("Invalid grating design layer."))
        if layer.get("picture") and not isinstance(layer["picture"], str):
            raise ValueError(tr("Invalid picture in grating design."))
        if raster := layer.get("raster"):
            if any(type(raster[k]) is not int or raster[k] < 1 for k in ("width", "height")):
                raise ValueError(tr("Invalid grating raster dimensions."))
    try:
        d = editor_ops.validate(editor_ops.migrate(document))
    except AttributeError as exc:
        raise ValueError(tr("Invalid grating design document.")) from exc
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError(tr("Invalid picture in grating design.")) from exc

    groups = d.get("groups", [])
    if not isinstance(groups, list) or any(not isinstance(group, dict) for group in groups):
        raise ValueError(tr("Invalid grating design groups."))
    grating = [group for group in groups if group.get("mode") == "grating"]
    if len(grating) != 1 or type(grating[0].get("id")) not in (str, int):
        raise ValueError(tr("The work must contain one grating group."))
    group = grating[0]
    axis = group.get("axis", "x")
    if axis not in ("x", "y"):
        raise ValueError(tr("Invalid grating tilt axis."))
    members = [layer for layer in reversed(d["layers"]) if layer.get("group") == group["id"]]
    if not 2 <= len(members) <= 3 or any(layer.get("kind") != "image" for layer in members):
        raise ValueError(tr("Choose two or three picture layers for the grating group."))
    angles = [layer.get("angle") for layer in members]
    if (any(type(angle) not in (int, float) or not -15 <= angle <= 15 for angle in angles)
            or len(set(angles)) != len(angles)):
        raise ValueError(tr("Choose two or three distinct target angles between −15° and +15°."))
    ids = {layer["id"] for layer in members}
    if not allow_ordinary and (any(layer["visible"] and layer["id"] not in ids for layer in d["layers"])
            or any(fill.get("layer") not in ids for fill in d["assignments"])):
        raise ValueError(tr("Hide the layers and remove the fills outside the grating group."))
    if d.get("files") is not None:
        raise ValueError(tr("Remove the files added to the grating disc."))

    layers = []
    titles = []
    for i, layer in enumerate(members, 1):
        raster = layer.get("raster")
        height = (layer["width"] * raster["height"] / raster["width"] if raster
                  else layer.get("height", layer["width"]))
        if not math.isfinite(height) or height <= 0:
            raise ValueError(tr("Invalid grating layer height."))
        layers.append((layer, height))
        name = "".join(c for c in str(layer.get("name", "")) if ord(c) >= 32)
        titles.append(name.lstrip("-").strip()[:80] or str(i))
    return GratingDesign(layers, angles, titles, axis, _box(layers))


def store_pictures(document, root, directory):
    """Store a complete set of PNGs and return the arguments for a grating job."""
    design = prepare(document)
    folder = root / directory
    if not folder.resolve().is_relative_to(root):
        raise ValueError(tr("Grating pictures must stay inside the workspace."))
    folder.mkdir(exist_ok=True)
    ids = [secrets.token_hex(16) for _ in design.layers]
    with tempfile.TemporaryDirectory(dir=folder) as staged, ExitStack() as rollback:
        paths = [folder / (picture_id + ".png") for picture_id in ids]
        parts = [Path(staged) / path.name for path in paths]
        for picture, part in zip(design.pictures(), parts, strict=True):
            with picture:
                picture.save(part, "PNG")
        for part, path in zip(parts, paths, strict=True):
            part.replace(path)
            rollback.callback(path.unlink, missing_ok=True)
        rollback.pop_all()
    return dict(pictures=ids, angles=design.angles, titles=design.titles, axis=design.axis,
                width=design.width, centre=list(design.centre))


def _box(layers):
    # Match the editor's common bounding box, snapped outwards to the 0.06 mm grid.
    x0 = y0 = GRID
    x1 = y1 = 0
    for layer, height in layers:
        hw, hh = layer["width"] / 2, height / 2
        angle = math.radians(layer["rot"])
        c, s = math.cos(angle), math.sin(angle)
        for u, v in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)):
            x = min(GRID, max(0, (layer["x"] + u*c - v*s + 60) / PITCH))
            y = min(GRID, max(0, (layer["y"] + u*s + v*c + 60) / PITCH))
            x0, x1 = min(x0, math.floor(x)), max(x1, math.ceil(x))
            y0, y1 = min(y0, math.floor(y)), max(y1, math.ceil(y))
    if x1 <= x0 or y1 <= y0:
        raise ValueError(tr("Place the pictures inside the disc."))
    return x0, y0, x1, y1


def _source(layer, height):
    if raster := layer.get("raster"):
        return Image.frombytes("RGBA", (raster["width"], raster["height"]), base64.b64decode(raster["rgba"]))
    if picture := layer.get("picture"):
        # Saved shape layers can have a working PNG even when their compose description is procedural.
        try:
            with Image.open(io.BytesIO(base64.b64decode(picture.split(",", 1)[1])), formats=["PNG"]) as image:
                if image.width * image.height > 36_000_000:
                    raise ValueError(tr("Invalid grating raster dimensions."))
                return image.convert("RGBA")
        except (OSError, IndexError, Image.DecompressionBombError) as exc:
            raise ValueError(tr("Invalid picture in grating design.")) from exc
    shape = layer["shape"]
    rgb = (30, 30, 30)
    w, h = 512, max(1, math.floor(512 * (height / layer["width"]) + .5))
    if shape.get("directionArrow") is True:
        from .editor_colour import DIRECTION_ARROW
        rgb = read_json(DIRECTION_ARROW)["material"]["rgb"]
        dims = layer.get("w"), layer.get("h")
        if all(type(size) is int and 0 < size <= 2048 for size in dims):
            w, h = dims
    if w * h > 36_000_000:
        raise ValueError(tr("Invalid grating raster dimensions."))
    x = (np.arange(w)[None, :] + .5) / w - .5
    y = (np.arange(h)[:, None] + .5) / h - .5
    hit = editor_ops.shape_hit(shape, x, y)
    pixels = np.zeros((h, w, 4), np.uint8)
    pixels[hit] = (*rgb, 255)
    return Image.fromarray(pixels)


def _render(layer, height, box):
    x0, y0, x1, y1 = box
    with _source(layer, height) as source:
        pixels = np.asarray(source.convert("RGBa"))
    hw, hh = (layer["width"] / 2 / PITCH), (height / 2 / PITCH)
    angle = math.radians(layer["rot"] % 360)
    c, s = math.cos(angle), math.sin(angle)
    cx, cy = (layer["x"] + 60) / PITCH - x0, (layer["y"] + 60) / PITCH - y0
    x = np.arange(x1 - x0)[None, :] + .5 - cx
    result = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
    aligned = layer["rot"] % 90 == 0
    if aligned:
        # Canvas snaps axis-aligned rectangle edges to device pixels.
        hx, hy = (hw, hh) if layer["rot"] % 180 == 0 else (hh, hw)
        left, right = np.floor(np.array([cx - hx, cx + hx]) + .5 + 1e-12) - cx
        top, bottom = np.floor(np.array([cy - hy, cy + hy]) + .5 + 1e-12) - cy
    for start in range(0, len(result), 64):
        rows = result[start:start + 64]
        y = (np.arange(start, start + len(rows)) + .5 - cy)[:, None]
        u, v = c*x + s*y, -s*x + c*y
        if aligned:
            coverage = (left <= x) & (x < right) & (top <= y) & (y < bottom)
        else:
            coverage = _coverage(u, v, hw, hh, c, s)
        j, i = np.nonzero(coverage)
        x_sample = (u[j, i] / hw / 2 + .5) * pixels.shape[1] - .5
        y_sample = (v[j, i] / hh / 2 + .5) * pixels.shape[0] - .5
        shade = _bilinear(pixels, x_sample, y_sample)
        shade *= (layer["opacity"] * coverage[j, i])[:, None]
        rows[j, i] = np.floor(shade + .5).astype(np.uint8)
    return Image.fromarray(result, mode="RGBa").convert("RGBA")


def _coverage(u, v, hw, hh, c, s):
    """Estimate rotated edge coverage with 8×8 samples only at boundary pixels."""
    reach = (abs(c) + abs(s)) / 2
    inside = (np.abs(u) <= hw - reach) & (np.abs(v) <= hh - reach)
    edge = (np.abs(u) < hw + reach) & (np.abs(v) < hh + reach) & ~inside
    a, b = u[edge], v[edge]
    count = np.zeros(len(a), dtype=np.uint8)
    steps = (np.arange(8) + .5) / 8 - .5
    for dx in steps:
        for dy in steps:
            count += (np.abs(a + c*dx + s*dy) < hw) & (np.abs(b - s*dx + c*dy) < hh)
    coverage = inside.astype(np.float32)
    coverage[edge] = count / 64
    return coverage


def _bilinear(pixels, x, y):
    """Interpolate premultiplied samples, extending the image's last pixel to the edge."""
    h, w = pixels.shape[:2]
    x, y = np.clip(x, 0, w - 1), np.clip(y, 0, h - 1)
    x0, y0 = x.astype(np.intp), y.astype(np.intp)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    wx, wy = (x - x0)[:, None], (y - y0)[:, None]
    top = (1 - wx) * pixels[y0, x0] + wx * pixels[y0, x1]
    bottom = (1 - wx) * pixels[y1, x0] + wx * pixels[y1, x1]
    return (1 - wy) * top + wy * bottom
