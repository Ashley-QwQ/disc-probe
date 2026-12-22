"""The grating model, its shared ISO weights, and the preview entry points."""
import base64
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from io import BytesIO
import json
import os
import subprocess
import sys
from threading import Event, Thread

import numpy as np
from PIL import Image
import pytest

from discprobe import api, gratingcard as core, webui
from discprobe.grating_design import prepare
from test_grating_design import work
from test_gratingcard import optical_fixture


@pytest.mark.parametrize('same', [True, False])
def test_model_crosstalk_of_identical_and_complementary_frames(same):
    intended = np.tile([0., 1.], 20)
    other = intended if same else 1-intended
    result = core.view_quality([intended, other], .08 + .4*intended, 0)
    [ghost] = result['leakage']
    assert ghost['frame'] == 2
    assert ghost['fraction'] == pytest.approx(.5 if same else 0.)
    assert ghost['warning'] is same
    assert result['contrast'] >= core.CONTRAST_WARNING
    flat = core.view_quality([intended, other], np.ones(intended.size), 0)
    assert flat['low_contrast']


def test_preview_reuses_the_iso_weights_and_response(tmp_path):
    lookup, gates = optical_fixture(tmp_path)
    setup = core.response_setup(lookup, checked=core.checked_textures(core.read_json(gates)))
    table, camera, flash, annulus = setup
    design = prepare(work())
    preview = core.solve_preview(design, *setup)
    pixels, weights, specs = core.solve(table, design.pictures(), design.angles, design.axis,
                                       camera, flash, annulus, design.centre, design.width)
    x0, y0 = preview.origin
    h, w = preview.pixels.shape
    np.testing.assert_array_equal(preview.pixels, pixels[y0:y0+h, x0:x0+w])
    np.testing.assert_array_equal(preview.weights, weights)
    assert preview.names == specs
    labels, _ = core.dither(pixels, preview.weights, preview.names, 0)
    assert labels.dtype == np.uint8
    y, x = np.argwhere(preview.pixels >= 0)[0]
    x_mm, y_mm = (x+x0+.5)*.06-60, 60-(y+y0+.5)*.06
    angle = 2.75
    delta, light = core.illumination(np.array([x_mm]), np.array([y_mm]), camera, flash, design.axis, [angle], table.scale)
    response = table.response(delta[0], [table.specs.index(spec) for spec in specs])[:, 0]
    mix = weights[pixels[y+y0, x+x0]]
    expected = (mix @ response / mix.sum() + table.background) * light[0, 0] / table.white
    np.testing.assert_allclose(preview.xyz(angle, np.array([y]), np.array([x]), lambda: None)[0, 0], expected,
                               rtol=1e-6)
    picture = preview.render(angle, 'quick')
    assert picture.mode == 'RGB' and max(picture.size) <= core.PREVIEW_SIZES['quick']
    metrics = preview.metrics()
    assert len(metrics) == 2
    preview.prepare_exposure()
    assert preview.metrics() == metrics


@pytest.mark.parametrize('peak, gain', [(.02, 16), (.25, 4), (2., 1)])
def test_preview_uses_one_bounded_exposure_for_the_sweep(peak, gain):
    class TestPreview(core.Preview):
        def xyz(self, angle, rows, columns, check):
            check()
            # Neutral greys expose cleanly. Ignore the bright off-disc cells and the lone hotspot.
            level = peak * {0: 1/2, 6: 1., -10: 1/4}[angle]
            xyz = np.full((len(rows), len(columns), 3), level)
            xyz[:, columns < 10] = 100.
            xyz[-1, -1] = 100.
            return xyz

    preview = TestPreview(None, np.zeros((20, 140)), None, [], [], (1500, 990), (30.6, 54.),
                          {'views': [{'angle_deg': 0}, {'angle_deg': 6}]})
    preview.prepare_exposure()
    assert preview.exposure_gain == pytest.approx(gain)
    for angle in (0, 6, -10):
        quick = np.asarray(preview.render(angle, 'quick'))
        fine = np.asarray(preview.render(angle, 'fine'))
        np.testing.assert_array_equal(quick[5, 20], fine[5, 20])
    target = np.asarray(preview.render(6, 'fine'))[5, 20]
    off_angle = np.asarray(preview.render(-10, 'fine'))[5, 20]
    assert (off_angle < target).all()


def test_preview_cli_writes_only_png_and_metrics(tmp_path):
    design = tmp_path / 'card.discdesign'
    design.write_text(json.dumps(work()), encoding='utf-8')
    output = tmp_path / 'preview'
    child = subprocess.run([sys.executable, '-X', 'utf8', '-B', '-m', 'discprobe', 'gratingcard',
                            '--design', str(design), '--preview-angles', '-5', '2.5', '6',
                            '--preview-out', str(output), '--json'],
                           env={**os.environ, 'DISCPROBE_HOME': str(tmp_path), 'DISC_PROBE_NO_DRIVES': '1'},
                           capture_output=True, encoding='utf-8', timeout=60)
    assert child.returncode == 0, child.stdout + child.stderr
    report = json.loads((output / 'metrics.json').read_text(encoding='utf-8'))
    assert report['model_estimate'] is True
    preview = core.solve_preview(prepare(work()), *core.response_setup())
    preview.prepare_exposure()
    assert 1 < report['exposure_gain'] == pytest.approx(preview.exposure_gain)
    for item in report['predictions']:
        with Image.open(output / item['png']) as image:
            np.testing.assert_array_equal(image, preview.render(item['angle_deg'], 'fine'))
    assert [item['angle_deg'] for item in report['predictions']] == [-5, 2.5, 6]
    assert [item['angle_deg'] for item in report['metrics']] == [0, 6]
    assert {path.name for path in output.iterdir() if path.suffix != '.lock'} == {
        'metrics.json', 'view-001.png', 'view-002.png', 'view-003.png',
    }
    assert not (tmp_path / 'iso').exists()


def test_preview_http_validation_renders_and_supersedes(tmp_path, monkeypatch):
    backend = webui.Backend(tmp_path, drive_provider=lambda: [])
    entered, release = Event(), Event()
    render = core.Preview.render
    exposures = []

    def controlled(self, angle, quality, check):
        exposures.append(self.exposure_gain)
        if angle == 5:
            entered.set()
            assert release.wait(10)
        return render(self, angle, quality, check)

    monkeypatch.setattr(core.Preview, 'render', controlled)
    with webui.Server(backend, 0) as server, ThreadPoolExecutor() as pool:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def exchange(payload=None, content='application/json'):
            conn = HTTPConnection('127.0.0.1', server.server_port, timeout=20)
            try:
                if payload is None:
                    conn.request('GET', '/api/version')
                else:
                    conn.request('POST', '/api/grating-preview', json.dumps(payload), {'Content-Type': content})
                response = conn.getresponse()
                return response.status, json.loads(response.read())
            finally:
                conn.close()

        session = dict(session='a'*32)
        first = dict(session, request=1, operation='prepare', document=work())
        frame = dict(session, operation='frame', angle=3, quality='quick')
        try:
            _, version = exchange()
            assert version['api_version'] == api.API_VERSION and 'grating-preview' in version['capabilities']
            assert exchange(first, 'text/plain')[0] == 415
            assert exchange([])[0] == 400
            assert exchange({**first, 'session': 'bad'})[0] == 400
            assert exchange({**first, 'document': {**work(), 'media': 'cd'}})[0] == 400
            status, report = exchange({**first, 'request': 2})
            assert status == 200, report
            assert report['model_estimate'] is True
            assert len(report['metrics']) == len(report['targets']) == 2
            for invalid in [{'angle': None}, {'angle': '0'}, {'angle': True}, {'angle': 16}, {'quality': 'huge'}]:
                assert exchange({**frame, 'request': 3, **invalid})[0] == 400

            old = pool.submit(exchange, {**frame, 'request': 3, 'angle': 5, 'quality': 'fine'})
            assert entered.wait(10)
            status, result = exchange({**frame, 'request': 4})
            assert status == 200 and result['angle_deg'] == 3 and result['quality'] == 'quick'
            with Image.open(BytesIO(base64.b64decode(result['png'].split(',')[1]))) as image:
                assert image.mode == 'RGB'
            release.set()
            assert old.result()[1]['code'] == 'grating_preview_replaced'
            assert 1 < exposures[0] <= 16
            assert exposures == [exposures[0], exposures[0]]
            assert exchange(dict(session, request=5, operation='cancel'))[0] == 200
            assert exchange({**frame, 'request': 6})[1]['code'] == 'grating_preview_expired'
        finally:
            release.set()
            backend.close()
            server.shutdown()
            thread.join()
