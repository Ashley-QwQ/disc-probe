"""Offline regression against the original Furina patch solves (opt-in)."""

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pytest

from discprobe.synth.multiview import PIXEL_MM, solve


@pytest.mark.skipif(os.environ.get("DP_MULTIVIEW_PARITY") != "1", reason="requires the original local research inputs")
@pytest.mark.parametrize("patch,reference", [((0, 4), "test"), ((3, 9), "test_hat"), ((-6, -9.3), "test_star")])
@pytest.mark.parametrize("mode", ["white", "colour"])
def test_furina_patch(patch, reference, mode):
    root = Path(os.environ.get("DP_MULTIVIEW_FURINA", "I:/dp-tmp/furina"))
    archives = Path(os.environ.get("DP_MULTIVIEW_ARCHIVES", "D:/dp-overflow/synth/furina"))
    pose_file = Path(os.environ.get("DP_MULTIVIEW_POSES", "F:/dp-dev-tmp/track-mix-f/blender/t6_d5.json"))
    params = json.loads((root / "p27.json").read_text(encoding="utf-8"))
    poses = json.loads(pose_file.read_text(encoding="utf-8"))
    width, height = params["res"]
    scale = height / params["view_h"]
    dw, dh = (dimension * scale / 2 for dimension in params["frame"][:2])
    crop = (round(width / 2 - dw), round(height / 2 - dh), round(width / 2 + dw), round(height / 2 + dh))
    renders = [root / "solveC" / f"view_{k:02d}.png" for k in range(len(poses["orbit"]))]
    result = solve(renders, poses["orbit"], pose_delta=poses["pose_delta"], mode=mode, patch=patch,
                   centre_mm=(0, 38.6), size_mm=(710 * PIXEL_MM, 887 * PIXEL_MM),
                   crop=crop, bottom_fade=params["bottom_fade"], fade_views=params.get("fade_views"))
    with np.load(archives / reference / f"{mode}.npz") as expected:
        # One float32 ULP near 1.0 allows storage rounding. Index changes are failures.
        errors = {key: float(np.max(np.abs(getattr(result, key) - expected[key]))) for key in ("w", "ach")}
        different = int(np.count_nonzero(result.idx != expected["idx"]))
        print(f"{reference}/{mode}: pixels={result.report['lit_pixels']}, idx_diff={different}, "
              f"max_abs_w={errors['w']:.9g}, max_abs_xyz={errors['ach']:.9g}, "
              f"ceiling={result.report['lit']:.16g}, rel_Y_error={result.report['lum_abs_err_rel']:.9g}")
        np.testing.assert_array_equal(result.canvas, expected["canvas"])
        assert different == 0
        assert errors["w"] <= np.finfo(np.float32).eps
        assert errors["ach"] <= np.finfo(np.float32).eps / 16
    expected_report = json.loads((archives / reference / "report.json").read_text(encoding="utf-8"))
    assert result.report["lit"] == pytest.approx(expected_report["lit"], abs=1e-12)


@pytest.mark.skipif(os.environ.get("DP_MULTIVIEW_FIELD_PARITY") != "1", reason="requires the original T7–T9 layers and mixes")
def test_original_multiview_fields():
    from discprobe.synth import testdisc_t7, testdisc_t8, testdisc_t9

    # Hashes of the full little-endian sample arrays from cfa5de3.
    archives = (
        (testdisc_t7.T7, testdisc_t7.LAYERS, "61ff988da9890bd57d50acb21fd9f3690be075b550dfeda9411a42f23810846e",
         "d89b250c3e36be4322637ed8e1259aea264236608bbdd07563eaf9a3133f1900"),
        (testdisc_t8.T8, testdisc_t8.LAYERS, "6ed622851dd4322f3f54386e20fe5ee0845005f6a6f6209b43d901b28c4b6d12",
         "22bb5e9bdad6f340b13a1106f95b53a1b29d326956c81587268bb156df4040e7"),
        (testdisc_t9.T9, testdisc_t9.LAYERS, "4c15f535f0c501ed76d5a1bd3a1b53d9d479c286dacce15a877ac2b199dd6041",
         "29ceedb1ae5cbd059768f32b5970cc59b59b7d0f468c4d58d4a8dda71b22a070"),
    )
    rng = np.random.default_rng(1206)
    radius, angle = np.meshgrid(np.linspace(24, 55, 129), np.radians(np.linspace(0, 360, 721)))
    radius = np.r_[radius.ravel(), rng.uniform(24, 55, 40000)]
    angle = np.r_[angle.ravel(), rng.uniform(0, 2 * np.pi, 40000)]
    baseline = os.environ.get("DP_MULTIVIEW_FIELD_BASELINE")
    for cls, layers, period_hash, tex_hash in archives:
        field = cls(layers)
        current = field(radius, angle)
        name = cls.__name__
        assert hashlib.sha256(current.period_cb.astype("<f8", copy=False).tobytes()).hexdigest() == period_hash
        assert hashlib.sha256(current.tex.astype("<i2", copy=False).tobytes()).hexdigest() == tex_hash
        if baseline:
            with np.load(baseline) as expected:
                np.testing.assert_array_equal(current.period_cb, expected[f"{name}_period"])
                np.testing.assert_array_equal(current.tex, expected[f"{name}_tex"])
                np.testing.assert_array_equal(field.textures, expected[f"{name}_textures"])
                assert json.dumps(field.metadata(), sort_keys=True) == str(expected[f"{name}_meta"])
        print(f"{name}: {len(radius)} coordinates, matching period_cb and tex")
