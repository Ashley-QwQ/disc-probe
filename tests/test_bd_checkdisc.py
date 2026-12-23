"""The Blu-ray photo target: which sector LBA 0 is, which geometry, and that the image says so."""
import json

import numpy as np
import pytest

from discprobe import checkdisc, imagedisc, photo
from discprobe.__main__ import main


def bd_geo(tmp_path, profile='BD-R SRM', **fit):
    fit = fit or dict(model='clv', r0_mm=24.04, pitch_um=.32, v_m_s=4.917, media='bd')
    (tmp_path / 'summary.json').write_text(json.dumps(dict(
        fit=fit, setup=dict(profile_name=profile, family='bd', last_lba=12_219_391))), encoding='utf-8')
    return tmp_path


def test_start_follows_the_disc_type():
    assert checkdisc.bd_start_psn({'profile_name': 'BD-R SRM'}, None) is None
    assert checkdisc.bd_start_psn({'profile_name': 'BD-R SRM'}, True) == imagedisc.BD_SPARE_START_PSN == 0x120000
    assert checkdisc.bd_start_psn({'profile_name': 'BD-RE'}, False) is None
    assert checkdisc.bd_start_psn({'profile_name': 'BD-RE'}, True) == 0x120000
    with pytest.raises(ValueError, match='--bd-re-spare'):
        checkdisc.bd_start_psn({'profile_name': 'BD-RE'}, None)


def test_geometry_from_either_fit():
    u, v, bit = checkdisc.bd_geometry(dict(model='clv', r0_mm=24.04, pitch_um=.32))
    assert bit == 74.5 and u == pytest.approx(24.04 / 74.5e-6) and v == pytest.approx(.32e-3 / 74.5e-6)
    assert checkdisc.bd_geometry(dict(media='bd', u=3.2e5, v=4.3, bit_nm_assumed=74.5)) == (3.2e5, 4.3, 74.5)


def test_target_is_the_cd_target_with_bd_textures():
    target, labels, textures = checkdisc.build_bd_design()
    _, cd_labels, cd_textures = checkdisc.build_cd_design()
    assert textures == ['AA', '44'] and cd_textures == ['AA', '0D']
    np.testing.assert_array_equal(labels, cd_labels)        # same annulus and PN code
    # Nothing but the code: an arrow would cover part of the two outer code rings (a user's photo, 2026-12-22).
    axis = (np.arange(6000) + .5) * .02 - 60
    x, y = axis[2700:3300][None, :], -axis[200:900][:, None]          # 12 o'clock, r 42-56 mm
    r = np.hypot(x, y)
    np.testing.assert_array_equal(labels[200:900, 2700:3300], target.value(r, np.arctan2(y, x)) > .5)


@pytest.mark.parametrize('profile, extra, error', [
    ('BD-RE', [], '--bd-re-spare'),
    ('BD-R SRM', ['--correction', 'x.json'], '--correction'),
])
def test_refusals(tmp_path, profile, extra, error):
    bd_geo(tmp_path, profile)
    path = tmp_path / 'bd.iso'
    with pytest.raises(SystemExit, match=error):
        main(['checkdisc', '--media', 'bd', '--geo', str(tmp_path), '--output', str(path), *extra])
    assert not path.exists()


def test_other_media_refused(tmp_path):
    (tmp_path / 'summary.json').write_text(json.dumps(dict(
        fit=dict(media='dvd', u=1.8e5, v=5.6, bit_nm_assumed=133.3), setup=dict(last_lba=2_295_103))), encoding='utf-8')
    with pytest.raises(SystemExit, match='not measured on a Blu-ray'):
        main(['checkdisc', '--media', 'bd', '--geo', str(tmp_path), '--output', str(tmp_path / 'x.iso')])
    with pytest.raises(SystemExit, match='--media bd'):
        main(['checkdisc', '--geo', str(tmp_path), '--bd-re-spare', '--output', str(tmp_path / 'x.iso')])


def test_short_image_refused(tmp_path):
    bd_geo(tmp_path)
    with pytest.raises(SystemExit, match='outer guard'):
        main(['checkdisc', '--media', 'bd', '--geo', str(tmp_path), '--sectors', '100000',
              '--output', str(tmp_path / 'x.iso')])


def test_written_image_records_its_start_and_verifies(tmp_path, monkeypatch):
    # A whole Blu-ray is 25 GB; let a few recording units stand for it.
    monkeypatch.setattr(checkdisc, 'BD_GUARD_MM', 24.05)
    bd_geo(tmp_path, 'BD-RE')
    path = tmp_path / 'bd.iso'
    main(['checkdisc', '--media', 'bd', '--geo', str(tmp_path), '--sectors', '4100', '--bd-re-spare',
          '--output', str(path)])
    assert path.stat().st_size == 4096 * 2048                # whole recording units
    spec = json.loads(path.with_suffix('.image.json').read_text(encoding='utf-8'))
    assert spec['media'] == 'bd' and spec['bd_start_psn'] == '0x120000' and spec['bd_mapping'] == 'ldc-interleave'
    assert spec['textures'][:2] == ['AA', '44'] and spec['check_disc'] is True
    assert path.with_suffix('.preview.png').is_file()


def test_photo_media_must_match_the_run(tmp_path):
    bd_geo(tmp_path)
    for media in ('dvd', 'cd'):
        with pytest.raises(ValueError, match='--media bd'):
            photo.analyze(tmp_path, media, [('a', str(tmp_path / 'a.jpg'))])
    dvd = tmp_path / 'dvd'
    dvd.mkdir()
    (dvd / 'summary.json').write_text(json.dumps(dict(fit=dict(media='dvd', u=1.8e5, v=5.6))), encoding='utf-8')
    with pytest.raises(ValueError, match='--media bd'):
        photo.analyze(dvd, 'bd', [('a', str(dvd / 'a.jpg'))])
