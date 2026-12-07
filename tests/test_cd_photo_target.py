"""Render a written CD target from its Mode 2 payload and read it with photo."""
import json
import math
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
from PIL import Image
import pytest

from discprobe import burn_gate, cd, cdimage, checkdisc, job_io, pcal, tiledisc, webui
from discprobe.__main__ import main


def cd_geo(tmp_path, **changes):
    bit_nm = 277.66208524226016
    fit = dict(media='cd', u=25.28e6 / bit_nm, v=1505 / bit_nm, bit_nm_assumed=bit_nm,
               measured_span_mm=[25.6, 58.0])
    summary = tmp_path / 'summary.json'
    summary.write_text(json.dumps(dict(fit=fit, setup=dict(last_lba=359751, **changes))), encoding='utf-8')
    return fit


@pytest.mark.parametrize('change, error', [('audio', 'data CD'), ('short', 'outer guard')])
def test_target_refuses_incompatible_measurement(tmp_path, change, error):
    cd_geo(tmp_path, first_track_audio=change == 'audio')
    path = tmp_path / 'target.iso'
    args = ['checkdisc', '--media', 'cd', '--geo', str(tmp_path), '--output', str(path)]
    with pytest.raises(SystemExit, match=error):
        main([*args, '--sectors', '1000'])
    assert not path.exists()


def test_cd_target_cli_and_web_use_capped_size_and_output_volume(tmp_path, monkeypatch):
    cd_geo(tmp_path)
    output = tmp_path / 'new' / 'target.iso'
    volumes = []

    def disk_usage(folder):
        volumes.append(folder)
        return SimpleNamespace(free=1234)

    monkeypatch.setattr(job_io.shutil, 'disk_usage', disk_usage)
    monkeypatch.setattr(checkdisc, 'build_cd_design', lambda: pytest.fail('started composing before checking space'))
    args = SimpleNamespace(geo=str(tmp_path), output=str(output), sectors=None, correction=None, work=None)
    with pytest.raises(job_io.SpaceError) as cli:
        checkdisc.run_cd(args)
    with pytest.raises(job_io.SpaceError) as web:
        webui.check_run_space(tmp_path, 'checkdisc', 'cd', dict(geo='summary.json', output='new/target.iso'), None, None)
    for error in (cli.value, web.value):
        assert error.size == burn_gate.cd_image_sectors() * 2048 and error.free == 1234
        assert Path(error.filename) == output
    assert volumes == [tmp_path, tmp_path] and not output.parent.exists()


@pytest.mark.parametrize('explicit', [False, True])
def test_cd_target_uses_geo_correction_by_default(tmp_path, monkeypatch, explicit):
    fit = cd_geo(tmp_path)
    summary = tmp_path / 'summary.json'
    document = json.loads(summary.read_bytes())
    document['fit']['correction_file'] = 'geo-correction.json'
    document['identity'] = dict(disc='ATIP 97:26:66')
    summary.write_text(json.dumps(document), encoding='utf-8')
    for name, value in [('geo-correction.json', 0.15), ('chosen.json', -0.25)]:
        (tmp_path / name).write_text(json.dumps(dict(radius_valid_mm=[26, 58], poly_in_x=[value])), encoding='utf-8')
    used = tmp_path / ('chosen.json' if explicit else 'geo-correction.json')
    output = tmp_path / 'target.iso'

    def write_iso(path, design, u, v, bit, total, *, meta, correction, **kwargs):
        assert (u, v, bit) == (fit['u'], fit['v'], fit['bit_nm_assumed'])
        assert correction(40.) == pytest.approx(-0.25 if explicit else 0.15)
        assert meta['calibration_mid'] == 'ATIP 97:26:66'
        Path(path).write_bytes(bytes(2048))
        spec = Path(path).with_suffix('.image.json')
        spec.write_text(json.dumps(meta), encoding='utf-8')
        return spec

    monkeypatch.setattr(checkdisc, 'build_cd_design', lambda: (pcal.design_burn(), None, ['AA', '0D']))
    monkeypatch.setattr(cdimage, 'write_iso', write_iso)
    monkeypatch.setattr(cdimage, 'verify_iso', lambda *a, **k: [])
    monkeypatch.setattr(tiledisc, 'preview', lambda *a, **k: None)
    argv = ['checkdisc', '--media', 'cd', '--geo', str(tmp_path), '--output', str(output)]
    main(argv + (['--correction', str(used)] if explicit else []))
    assert json.loads(output.with_suffix('.image.json').read_bytes())['correction'] == str(used)


def iso_reflectance(path, fit, r, theta):
    """Read nearby controllable half-frames, using the independent CIRC inverse."""
    layout = cd.sector_layout()
    cd.set_sector_layout('mode2form1')
    try:
        lba, byte, frame, slot = cdimage.inverse_positions(4, 8)
        base = 8 * cd.FRAMES_PER_SECTOR
        middle = (frame >= base) & (frame < base + cd.FRAMES_PER_SECTOR)
        groups = (frame[middle] - base) * 2 + (slot[middle] >= 16)
        indices = np.stack([lba[middle] - 8, byte[middle]], axis=1)
        payload = {group: indices[groups == group] for group in np.unique(groups)}
        # Nearest group that contains user bytes. Each sector repeats the same slots.
        period = 2 * cd.FRAMES_PER_SECTOR
        existing = np.array(sorted(payload))
        nearby = np.concatenate((existing - period, existing, existing + period))
        nearest = nearby[np.abs(np.arange(period)[:, None] - nearby).argmin(axis=1)]
        probes = np.array([np.resize(payload[k % period], (3, 2)) for k in nearest])
        u, v, bit = (fit[k] for k in ('u', 'v', 'bit_nm_assumed'))
        s = r / (bit * 1e-6)
        angle = -2 * math.pi * (s - u) / v
        s += v / (2 * math.pi) * ((angle - theta + math.pi) % (2 * math.pi) - math.pi)
        n = math.pi * (s * s - u * u) / v
        # Midpoints between the two sampled halves, including the previous half-frame.
        n = n + 13.5
        group = 2 * (n // 588).astype(int) + (n % 588 >= 294)
        offsets, columns = probes[group % period].transpose(2, 0, 1)
        sectors = (group // period)[:, None] + offsets + (nearest[group % period] // period)[:, None]
        data = np.memmap(path, dtype=np.uint8, mode='r').reshape(-1, cd.SECTOR_BYTES)
        observed = data[sectors, columns] ^ cd.MASK[columns]
        return np.where((observed == 0x0D).all(axis=1), 203,
                        np.where((observed == 0xAA).all(axis=1), 76, 135))
    finally:
        cd.set_sector_layout(layout)


def render(path, fit, offset):
    """Idealized colour/contrast, full rim and hub, modest keystone and sensor noise."""
    y, x = np.indices((1200, 1200), dtype=float)
    x, y = (x - 600) / 8.4, (599 - y) / 8.4
    perspective = 1 + .0011 * y
    x, y = x / perspective, y / (.96 * perspective)
    radius, theta = np.hypot(x, y), np.arctan2(y, x)
    data = (radius > 26.0) & (radius < 57.55)
    grey = np.where((radius > 7.5) & (radius < 60), 108., 29.)
    grey[data] = iso_reflectance(path, fit, radius[data], theta[data] - offset / radius[data])
    rgb = np.stack((grey, grey * .92 + 8, grey * .80 + 12), axis=-1)
    rgb = cv2.GaussianBlur(rgb, (0, 0), .65)
    rgb += np.random.default_rng(7001).normal(0, 1.5, rgb.shape)
    return rgb.clip(0, 255).astype(np.uint8)


def test_cd_target_iso_to_photo_l(tmp_path, monkeypatch):
    from discprobe import photo

    fit = cd_geo(tmp_path)
    path = tmp_path / 'target.iso'
    # A saved photo correction must not change the target that measures it.
    monkeypatch.setattr(photo, 'image_photo_l', lambda *a, **k: pytest.fail('target used photo L'))
    main(['checkdisc', '--media', 'cd', '--geo', str(tmp_path), '--output', str(path)])
    spec = json.loads(path.with_suffix('.image.json').read_text(encoding='utf-8'))
    assert spec['check_disc'] and spec['design'] == 'pn_burn' and spec['along_track_frames'] == 0
    assert spec['rings_mm'] == [r for r, _, _ in pcal.design_burn().rings]
    assert spec['cd_sector_layout'] == 'mode2form1' and spec['user_offset'] == 24
    assert path.stat().st_size == burn_gate.cd_image_sectors() * cd.SECTOR_BYTES
    assert 'TRACK MODE2_FORM1' in path.with_suffix('.toc').read_text(encoding='utf-8')

    offset = 206 * pcal.CD_FRAME_MM
    rgb = render(path, fit, offset)
    photos = []
    for turn in (0, 1):
        image = tmp_path / f'shot-{turn}.png'
        Image.fromarray(np.rot90(rgb, turn)).save(image)
        photos.append(str(image))
    main(['photo', '--media', 'cd', '--run', str(tmp_path), '--photos', *photos])
    record = json.loads((tmp_path / 'photo.json').read_text(encoding='utf-8'))
    assert record['verdict'] == 'ok', [(p['status'], p.get('L_mm')) for p in record['photos']]
    assert record['L_frames'] == pytest.approx(206, abs=3)


def test_cd_target_fits_the_linux_burner(monkeypatch):
    # The Linux burner keeps 300 sectors back from the lead-out: 359,549 on an 80-minute CD-R. The Windows
    # size, 359,600, would be refused there before writing.
    assert burn_gate.CD_CAPACITY == cd.CAPACITY
    assert burn_gate.cd_image_sectors('win32') == 359_600
    monkeypatch.setattr(burn_gate.sys, 'platform', 'linux')
    assert checkdisc.cd_target_sectors({'setup': {'last_lba': cd.CAPACITY - 1}}, None) == 359_549
