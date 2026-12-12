"""phi(r) read band by band: a target bent like < or > inside a ring band, which one L cannot fit."""
import json
import math

import numpy as np
import pytest

from discprobe import pcal


def zone_bend(amps_deg):
    """A tent in every code zone: 0 at its edges, amps_deg[i] at its middle (a > or < shape), radians."""
    zones = pcal.design_burn().zones

    def bend(r):
        r = np.asarray(r, float)
        out = np.zeros_like(r)
        for (lo, hi), a in zip(zones, amps_deg):
            m = (r >= lo) & (r <= hi)
            out[m] = a * (1 - np.abs(r[m] - (lo + hi) / 2) / ((hi - lo) / 2))
        return np.radians(out)
    return bend


def polar(L, c, bend, noise=0.6, seed=3):
    design = pcal.design_burn()
    radii = np.arange(pcal.R_MIN, pcal.R_MAX + 1e-6, pcal.DR)
    T = pcal._template_f(design, radii)
    nt = T.shape[1]
    k = np.fft.rfftfreq(nt, 1 / nt)
    G = np.zeros((3,) + T.shape, np.float32)
    for i, r in enumerate(radii):
        shift = (c + L / r + float(bend(r))) / (2 * math.pi) * nt
        row = np.fft.irfft(np.fft.rfft(T[i]) * np.exp(-2j * math.pi * k * shift / nt), n=nt)
        for ch, gain in enumerate((1.0, -0.6, 0.4)):
            G[ch, i] = gain * row
    G += np.random.default_rng(seed).normal(0, noise, G.shape).astype(np.float32)
    return design, radii, G, np.ones(T.shape, bool)


def read(monkeypatch, design, radii, G, good, **kw):
    monkeypatch.setattr(pcal, "initial_h", lambda *a, **k: ([np.eye(3)], {}))
    monkeypatch.setattr(pcal, "refine_with_rings",
                        lambda lg, H, d, log=None: (H, {"ring_points": 300, "ring_rms_mm": 0.1, "ring_frac": 0.9}))
    monkeypatch.setattr(pcal, "prepare_polar", lambda lg, H, d=None: (radii, G, good))
    return pcal.read_photo(np.zeros((60, 60, 3), np.uint8), design, **kw)


def tau_error(p, truth):
    rb = np.array(p["radius_mm"])
    tau = np.array([np.nan if x is None else x for x in p["tau_deg"]])
    e = tau - np.degrees(truth(rb))
    return e - np.nanmean(e)


BENT = (0, .4, -.6, .5, -.3, .4)


def test_default_read_is_unchanged(monkeypatch):
    design, radii, G, good = polar(20.0, 1.0, zone_bend(BENT))
    plain = read(monkeypatch, design, radii, G, good)
    with_phi = read(monkeypatch, design, radii, G, good, phi=True)
    assert "phi" not in plain
    assert json.dumps({k: v for k, v in with_phi.items() if k != "phi"}, sort_keys=True) == json.dumps(plain, sort_keys=True)


@pytest.mark.parametrize("amps, status", [((0,) * 6, "ok"), (BENT, "bent")])
def test_phi_follows_the_bend(monkeypatch, amps, status):
    L, c, bend = 20.0, 1.0, zone_bend(amps)
    p = read(monkeypatch, *polar(L, c, bend), phi=True)["phi"]
    assert p["status"] == status and p["n_bins"] >= 15
    e = tau_error(p, lambda r: c + L / r + bend(r))
    assert np.sqrt(np.nanmean(e ** 2)) < 0.04 and np.nanmax(np.abs(e)) < 0.1
    assert p["L_mm"] == pytest.approx(L, abs=0.3)


def test_noise_is_not_called_a_bend(monkeypatch):
    for seed in (10, 12):
        p = read(monkeypatch, *polar(20.0, 1.0, zone_bend((0,) * 6), noise=6.0, seed=seed), phi=True)["phi"]
        assert p["status"] in ("ok", "too_few_bins")


def test_combine_removes_each_photo_rotation():
    rb = [30.0, 35.0, 40.0, 45.0, 50.0, 55.0]
    curve = np.array([0.1, -0.2, 0.3, 0.0, -0.1, 0.2])
    photos = [dict(status="bent", radius_mm=rb, tau_deg=(curve + c).tolist(), sigma_deg=[0.03] * 6) for c in (5.0, -40.0)]
    photos[1]["tau_deg"][0] = None
    out = pcal.combine_phi(photos)
    assert out["status"] == "ok" and out["n_photos"] == 2 and out["photos_per_bin"] == [1, 2, 2, 2, 2, 2]
    got = np.array(out["phi_deg"])
    assert got - got.mean() == pytest.approx(curve - curve.mean(), abs=1e-6)
    assert pcal.combine_phi([dict(status="too_few_bins")])["status"] == "no_curve"


def test_cd_target_photo_to_angle_correction(tmp_path):
    """Burn layout -> rendered photo of a disc that bends the pattern -> correction that undoes it.

    The target is laid out with a base correction, as a geo run's automatic one would be; the photos show only what
    the base left, and the file must hold the disc's own phi(r) again."""
    from PIL import Image
    from discprobe import imagedisc
    from discprobe.__main__ import main
    import test_cd_photo_target as cdt

    fit = cdt.cd_geo(tmp_path)
    base = tmp_path / "base.json"
    base.write_text(json.dumps(dict(kind="angle-correction", radius_valid_mm=[25.0, 58.0], poly_in_x=[0.2, 0.0])),
                    encoding="utf-8")
    path = tmp_path / "target.iso"
    main(["checkdisc", "--media", "cd", "--geo", str(tmp_path), "--output", str(path), "--correction", str(base)])
    offset = 206 * pcal.CD_FRAME_MM
    bend = zone_bend((0, .6, -.8, .7, -.5, .6))

    def disc_phi(r):                     # where a byte placed at model angle theta really lands: theta + this
        return offset / r + bend(r)

    original = cdt.render.__globals__["iso_reflectance"]

    def bent_reflectance(p, f, radius, theta):
        return original(p, f, radius, theta - bend(radius))
    cdt.render.__globals__["iso_reflectance"] = bent_reflectance
    try:
        rgb = cdt.render(path, fit, offset)
    finally:
        cdt.render.__globals__["iso_reflectance"] = original
    photos = []
    for turn in (0, 1):
        image = tmp_path / f"shot-{turn}.png"
        Image.fromarray(np.rot90(rgb, turn)).save(image)
        photos.append(str(image))
    out = tmp_path / "photo-phi.json"
    main(["photo", "--media", "cd", "--run", str(tmp_path), "--photos", *photos,
          "--phi-correction", str(out), "--phi-base", str(base)])
    record = json.loads((tmp_path / "photo.json").read_text(encoding="utf-8"))
    assert all(p["phi"]["status"] == "bent" for p in record["photos"]), [p["phi"]["status"] for p in record["photos"]]
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["kind"] == "angle-correction" and doc["spline"]["k"] == 1 and doc["base"] == "base.json"
    corr = imagedisc.load_correction(str(out))
    r = np.array(doc["spline"]["t"][1:-1])
    applied = doc["applied_L_mm"] or 0.0
    expect = np.degrees(disc_phi(r) - applied / r)
    got = corr(r)
    e = (got - got.mean()) - (expect - expect.mean())
    assert np.sqrt(np.mean(e ** 2)) < 0.08 and np.abs(e).max() < 0.2, np.round(e, 3).tolist()
