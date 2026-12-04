"""Target images (sRGB -> relative XYZ, white Y=1) resampled to the sim grid."""
import numpy as np
from PIL import Image
import skimage.data as sd
from cfp_model import srgb_to_xyz


def _resize(a, n):
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.resize((n, n), Image.LANCZOS), float) / 255


def targets(n=32):
    out = {}
    tt = np.asarray(Image.open("D:/dp-dev/research/colour-compare-1204/test-target.png").convert("RGB"), float) / 255
    out["wheel"] = _resize(tt, n)
    a = sd.astronaut() / 255.0
    out["portrait"] = _resize(a[30:290, 120:380], n)
    c = sd.coffee() / 255.0
    out["coffee"] = _resize(c[:, 100:500], n)
    k = sd.chelsea() / 255.0
    out["cat"] = _resize(k[:, 60:360], n)
    return {name: (rgb, srgb_to_xyz(rgb.reshape(-1, 3))) for name, rgb in out.items()}
