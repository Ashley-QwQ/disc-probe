"""pcal.votes recovers the same angle wherever the predicted angle falls inside one polar sample.

The frozen reader adds the sub-sample part of its prediction back with the wrong sign (SUBSAMPLE_SIGN = +1),
so its answer follows the prediction; the candidate (-1) does not. Kept as a guard for any later rewrite
of the votes. Synthetic texture, no photos.
"""
import math

import numpy as np
import pytest

from discprobe import pcal

NT = 3600
RADII = np.linspace(30.0, 50.0, 24)
ZONES = [(30.0, 39.9), (40.0, 50.0)]
# L = 0: every radius then shares the same sub-sample remainder, so v1's error is not averaged away.
TRUE_C, TRUE_L = math.radians(12.04), 0.0


def texture():
    rng = np.random.default_rng(3)
    k = np.fft.rfftfreq(NT) * NT
    T = np.fft.irfft(np.fft.rfft(rng.normal(size=(len(RADII), NT)), axis=1) * np.exp(-(k / 400) ** 2), n=NT, axis=1)
    T -= T.mean(1, keepdims=True)
    tau = TRUE_C + TRUE_L / RADII                     # G(theta) = T(theta - tau), shifted exactly in Fourier space
    G = np.fft.irfft(np.fft.rfft(T, axis=1) * np.exp(-1j * k[None, :] * tau[:, None]), n=NT, axis=1)
    return T, np.stack([G, G, G]).astype(np.float32)


def recovered(T, G, c0):
    """Median error (degrees) of the recovered angle against the truth, over all cells."""
    out = pcal.votes(G, T, RADII, ZONES, c0, TRUE_L, nsec=12, half_win_deg=2.0)
    err = [v[2] - (TRUE_C + TRUE_L / v[1]) for v in out]
    return math.degrees(float(np.median(err)))


def sweep(T, G):
    step = 360 / NT
    return [recovered(T, G, TRUE_C + math.radians(f * step)) for f in np.linspace(-0.5, 0.5, 11)]


def test_the_candidate_recovers_the_angle_wherever_the_prediction_falls(monkeypatch):
    monkeypatch.setattr(pcal, "SUBSAMPLE_SIGN", -1)
    errors = sweep(*texture())
    assert max(abs(e) for e in errors) < 0.003, errors


def test_the_frozen_reader_follows_its_prediction(monkeypatch):
    # Documents v1: the error tracks twice the prediction's offset within the sample, up to about 0.1 degree.
    monkeypatch.setattr(pcal, "SUBSAMPLE_SIGN", 1)
    errors = sweep(*texture())
    assert max(errors) - min(errors) > 0.15, errors


def test_the_default_reader_subtracts_the_sub_sample_part():
    # Since 1.0.0 the default reader is v2. DISCPROBE_PCAL_READER=v1 keeps the frozen +1.
    if pcal._READER == "v1" and not pcal.CANDIDATE:
        pytest.skip("DISCPROBE_PCAL_READER=v1 is set")
    assert pcal.DEFAULT_READER == "v2"
    assert pcal.SUBSAMPLE_SIGN == -1
