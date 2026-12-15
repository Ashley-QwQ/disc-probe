"""The dark theme's paper: turn the rendered lamp-lit sheets into dark ones.

    python -X utf8 tools/night_paper.py SOURCE_DIR

SOURCE_DIR holds the renders with light paper (render_newplan.py, presetio/desk), by their path under web/home.
Only the sheet's colour changes: the lamp's falloff and the transparent edge stay as rendered, and a thin lighter
line runs along the edge, so the sheet is not lost on the night desk. Lossless: a lossy file puts green and blue
bands into a tone this dark. The result is the same on every run.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HOME = Path(__file__).resolve().parents[1] / 'discprobe/web/home'
FILES = ('newplan/paper_dark.webp', 'presetio/desk/desk_doc_paper_dark.webp', 'presetio/desk/desk_sheets_dark.webp')
SHEET = np.array([0x1b, 0x25, 0x29], float)      # --sheet (index.html)
EDGE = np.array([0x4a, 0x54, 0x57], float)
EDGE_PX = 3                                       # about one screen pixel: the pictures are shown at 0.4-0.5


def darken(image):
    rgba = np.asarray(image.convert('RGBA')).astype(float)
    alpha = Image.fromarray(rgba[..., 3].astype('uint8'))
    solid = rgba[..., 3] > 250
    light = rgba[..., :3] @ [.2126, .7152, .0722]
    light = np.where(solid, light, np.median(light[solid]))
    flat, (h, w) = Image.fromarray(light.astype('float32')), light.shape
    smooth = np.asarray(flat.resize((w // 24, h // 24), Image.BOX).resize((w, h), Image.BICUBIC)).astype(float)
    share = (smooth / np.median(light[solid]))[..., None]
    # one small repeated tile of noise, the same in all channels: no steps in the falloff, and it packs well
    tile = np.random.default_rng(7).random((32, 32))
    noise = np.tile(tile, (h // 32 + 1, w // 32 + 1))[:h, :w, None]
    rgb = np.floor(SHEET * share + noise)
    inner = np.asarray(alpha.filter(ImageFilter.MinFilter(2 * EDGE_PX + 1)))
    rgb = np.where((inner < 128)[..., None], EDGE, rgb)
    out = np.dstack([np.clip(rgb, 0, 255), rgba[..., 3]]).round().astype('uint8')
    out[out[..., 3] == 0] = 0
    return Image.fromarray(out)


def main():
    source = Path(sys.argv[1])
    for name in FILES:
        darken(Image.open(source / name)).save(HOME / name, lossless=True, quality=100, method=6)
        print(name, (HOME / name).stat().st_size)


if __name__ == '__main__':
    main()
