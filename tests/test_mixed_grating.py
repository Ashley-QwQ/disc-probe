import base64
from io import BytesIO
import json
import math

import numpy as np
from PIL import Image
from pathlib import Path

import pytest

from discprobe.synth.holo_text import ANGLES, motion_views, recipe_path
from discprobe.synth.target import Geometry, SECTOR_BITS, _CENTRE, _LIVE
from discprobe.webui import APIError, Backend


def png(colour):
    out = BytesIO()
    Image.new('RGBA', (20, 20), colour).save(out, 'PNG')
    return base64.b64encode(out.getvalue()).decode('ascii')


def shape(ident, name, x, *, group=None, angle=None, width=3):
    return dict(id=ident, name=name, kind='image', x=x, y=0, width=width, height=3, shape={'type':'rectangle'},
                **({'group':group, 'angle':angle} if group else {}))


def work():
    return dict(media='dvd', cell=.02, annulus_mm=[25, 54], layers=[shape(1, 'Ordinary artwork', -38.5),
                shape(2, 'Second image', 38.2, group='flip', angle=6),
                shape(3, 'First image', 39, group='flip', angle=0),
                dict(shape(4, '3D text', 0), holo={'text':'A'}, y=38.6)],
                groups=[dict(id='flip', name='Flip', mode='grating', axis='x')],
                materials=[dict(id='background', spec='B9'), dict(id='dark', spec='54')])


def state(backend, response):
    job = backend.get_job(response['job'])
    assert job.finished.wait(150)
    report = backend.job_state(job.id)
    assert report['exit'] == 0, (report, job.output.read_text(encoding='utf-8'))
    return job, report['result']


def geometry(tmp_path):
    path = tmp_path / 'summary.json'
    path.write_text(json.dumps(dict(fit=dict(u=38.44/.0001333, v=5.5, bit_nm_assumed=133.3, media='dvd'))), encoding='utf-8')
    (tmp_path / 'correction.json').write_text(json.dumps(dict(radius_valid_mm=[25, 55], poly_in_x=[-90.1])), encoding='utf-8')
    return path


def export(backend, layers, **args):
    return state(backend, backend.start(dict(action='holo-text-export', args=dict(layers=layers,
                 geo='summary.json', output='iso/sample.iso', **args))))


def test_compose_holo_and_grating_sample(tmp_path, monkeypatch):
    monkeypatch.setenv('DISCPROBE_HOLO_SAMPLE_SECTORS', '64')
    monkeypatch.setenv('DISCPROBE_WORKERS', '1')
    geometry(tmp_path)
    backend = Backend(root=tmp_path, drive_provider=lambda: pytest.fail('opened drive listing'))
    document = work()
    document['materials'].extend(dict(id=f'unused-{i}', spec='A5') for i in range(254))
    base = backend.compose_mixed(dict(document=document, synth=True))
    text, _ = state(backend, backend.start(dict(action='holo-text-solve'), holo_upload=dict(
        frames=[png('white')] * len(ANGLES), centre_mm=[0, -38.6], size_mm=[.8, .8])))
    job, result = export(backend, [text.id], base_design=base['design_npy'])
    assert result['sectors'] == 64
    channel = result['channels']
    assert 0 <= channel['baseline_dsv_max'] <= 100 and channel['design_frames'] > 0
    with np.load(job.folder / 'target.npz') as target:
        meta = json.loads(target['meta'].item())
        radius, a = Geometry.load(tmp_path / 'summary.json', tmp_path / 'correction.json').polar(
            np.arange(64)[:, None] * SECTOR_BITS + _CENTRE)
        x, y = radius * np.cos(a), radius * np.sin(a)
        tex, freq = target['tex'][:, _LIVE], target['freq'][:, _LIVE]
        ordinary = (x < -38.4) & (abs(y) < 1)
        optical = (x > 38.4) & (abs(y) < 1)
        synthesized = (abs(x) < .35) & (abs(y + 38.6) < .35)
        assert ordinary.any() and optical.any() and synthesized.any()
        assert np.all(tex[ordinary] == meta['textures'].index('54'))
        assert np.all(freq[ordinary | optical] == 0) and np.all(tex[optical] >= 0)
        assert np.any(freq[synthesized] > 0)
        print(dict(ordinary_cells=int(ordinary.sum()), grating_cells=int(optical.sum()),
                   grating_textures=np.unique(tex[optical]).size, synthesized_slots=int((freq[synthesized] > 0).sum()),
                   channels=channel))
    image = tmp_path / result['path']
    assert image.stat().st_size == 64 * 2048
    assert backend.iso_file(result['path'])['grating_view']['views'][1]['angle_deg'] == 6
    image.unlink()


def test_drift_reports_the_painted_layer(tmp_path):
    document = work()
    document['groups'] = []
    document['layers'] = document['layers'][:1]
    document['materials'][1]['spec'] = 'AAEF'
    backend = Backend(root=tmp_path)
    with pytest.raises(APIError, match='Ordinary artwork.*AAEF'):
        backend.compose_mixed(dict(document=document, synth=True))


def test_ordinary_writer_keeps_grating_guide_and_alignment_arrow(tmp_path):
    document = work()
    document['layers'].pop()
    backend = Backend(root=tmp_path, drive_provider=lambda: [])
    base = backend.compose_mixed(dict(document=document, synth=False))
    with (tmp_path / base['design_npy']).open('rb') as stream:
        labels = np.load(stream)
    assert base['textures'][labels[450, 3000]].startswith('MIX:')  # Near 12 o'clock, at 51 mm.
    u, bit = 180518.44062237992, 133.3
    v = math.pi * ((54.6 / (bit * 1e-6))**2 - u*u) / (8192 * SECTOR_BITS)
    (tmp_path / 'summary.json').write_text(json.dumps(dict(fit=dict(u=u, v=v, bit_nm_assumed=bit,
                                                              measured_span_mm=[24, 58]))), encoding='utf-8')
    _, _ = state(backend, backend.start(dict(action='image', args=dict(geo='summary.json', output='iso/sample.iso',
                 design_npy=base['design_npy'], no_photo_l=True, r_max=54))))
    iso = backend.iso_file('iso/sample.iso')
    assert iso['bytes'] > 0 and iso['grating_view'] == base['grating_view']
    (tmp_path / iso['path']).unlink()


def test_motion_crop_holds_and_cut():
    pictures = [Image.new('RGBA', (10, 10), colour) for colour in ('white', 'red', 'blue')]
    settings = dict(spans=[[0, 3, 'blend'], [6, 9, 'cut'], [12, 15, 'blend']], rect=[.2, .2, .8, .8])
    views = motion_views(pictures, settings)
    assert len(views) == len(ANGLES) == 16
    assert all(view.getpixel((0, 0)) == (255, 255, 255, 255) for view in views)
    assert views[4].getpixel((5, 5)) == (255, 170, 170, 255)
    assert views[11].getpixel((5, 5)) == (255, 0, 0, 255)
    assert views[12].getpixel((5, 5)) == (0, 0, 255, 255)
    with pytest.raises(ValueError, match='at least 3 views'):
        motion_views(pictures, dict(settings, spans=[[0, 1, 'blend'], *settings['spans'][1:]]))


def test_motion_submit_expand_solve_predict_and_sample(tmp_path, monkeypatch):
    monkeypatch.setenv('DISCPROBE_HOLO_SAMPLE_SECTORS', '64')
    monkeypatch.setenv('DISCPROBE_WORKERS', '1')
    geometry(tmp_path)
    backend = Backend(root=tmp_path, drive_provider=lambda: pytest.fail('opened drive listing'))
    frames = [png(colour) for colour in ('white', 'lightgray', 'gray')]
    payload = dict(frames=frames, centre_mm=[0, -38.6], size_mm=[.8, .8], mode='free',
                   motion=dict(spans=[[0, 3, 'blend'], [6, 9, 'cut'], [12, 15, 'blend']], rect=[.2, .2, .8, .8]))
    job, solved = state(backend, backend.start(dict(action='holo-text-solve'), holo_upload=payload))
    assert len(list(job.folder.glob('target-*.png'))) == len(list(job.folder.glob('prediction-*.png'))) == len(ANGLES)
    with Image.open(job.folder / 'prediction-0.png') as left, Image.open(job.folder / 'prediction-15.png') as right:
        assert left.size == right.size and left.tobytes() != right.tobytes()
    _, result = export(backend, [job.id])
    channels = result['channels']
    assert result['sectors'] == 64 and channels['design_frames'] > 0 and channels['baseline_dsv_max'] <= 100
    print(dict(states=len(frames), views=len(ANGLES), lit_pixels=solved['report']['lit_pixels'], channels=channels))
    (tmp_path / result['path']).unlink()


def test_synthesis_recipes_ship_with_the_package(tmp_path, monkeypatch):
    """A packaged install has no development drive: both recipes resolve inside discprobe/synth."""
    import hashlib
    import discprobe.synth.holo_text as holo
    monkeypatch.delenv('DISCPROBE_SYNTH_DICTIONARY', raising=False)
    monkeypatch.delenv('DISCPROBE_SYNTH_MIXES', raising=False)
    monkeypatch.chdir(tmp_path)
    expected = {'dict-v1.npz': '6f48a3606efda7a066192d090c8980a46ef18e56a2f3b683f1dcc92b2d154425',
                'mixes.json': '5c54dc0b3bcb916914c94baaafd74c0f6b13edd765ef25c128c9097fa77e9ddf'}
    for name, digest in expected.items():
        path = recipe_path('X_UNSET', name)
        assert path == Path(holo.__file__).with_name(name) and path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    override = tmp_path / 'presets' / 'synth' / 'mixes.json'
    override.parent.mkdir(parents=True)
    override.write_text('{}', encoding='utf-8')
    assert recipe_path('X_UNSET', 'mixes.json') == override.resolve()
