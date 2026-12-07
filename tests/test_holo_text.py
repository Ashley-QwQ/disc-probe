import base64
from io import BytesIO

import numpy as np
from PIL import Image
import pytest

from discprobe.synth.holo_text import ANGLES, FADE, available, coverage, placement
from discprobe.webui import APIError, Backend, command


def test_coverage_comes_from_fixed_optical_rig():
    counts = available(np.array([(0, -38.6), (40, 0), (-40, 0), (0, 49), (0, 0)]))
    assert counts.tolist() == [16, 0, 0, 0, 0]
    grid = coverage()
    assert len(grid['counts']) == grid['side'] ** 2
    assert len(grid['angles']) == len(grid['fades']) == 16
    assert ANGLES[0] == pytest.approx(-7.527)
    assert FADE[-1] == .2


def test_full_placement_must_be_usable():
    params = dict(centre_mm=[0, -38.6], size_mm=[3, 2], rotation_cw_deg=90)
    assert placement(params)['rotation_cw_deg'] == 90
    with pytest.raises(ValueError, match='usable area'):
        placement({**params, 'centre_mm': [40, 0]})
    with pytest.raises(ValueError, match='usable area'):
        placement({**params, 'centre_mm': [0, -50.5]})
    with pytest.raises(ValueError, match='out of range'):
        placement({**params, 'fade_views': [float('nan')] * 16})
    # Include the horizontal margin reserved for the projected side faces.
    default = placement(dict(centre_mm=[0, -38.6], size_mm=[27.25, 15]))
    assert default['size_mm'] == [27.25, 15]


def test_jobs_require_dvd_and_never_take_a_drive(tmp_path):
    argv, drive = command({'action':'holo-text-solve'}, tmp_path, [])
    assert argv[-3:] == ['-m', 'discprobe.synth.holo_text', 'holo-text-solve']
    assert drive is None
    with pytest.raises(APIError, match='requires DVD'):
        command({'action':'holo-text-export', 'media':'cd'}, tmp_path, [])


def test_browser_png_flows_through_child_and_job_result(tmp_path):
    raw = BytesIO()
    Image.new('RGBA', (6, 6), 'white').save(raw, format='PNG')
    frame = base64.b64encode(raw.getvalue()).decode('ascii')
    backend = Backend(root=tmp_path, drive_provider=lambda: pytest.fail('opened drive listing'))
    submitted = backend.start({'action': 'holo-text-solve'}, holo_upload={
        'centre_mm': [0, -38.6], 'size_mm': [.2, .2], 'frames': [frame] * 16,
    })
    job = backend.get_job(submitted['job'])
    assert job.finished.wait(25)
    state = backend.job_state(job.id, after=0)
    assert state['exit'] == 0, state['events']
    assert state['result']['report']['lit_pixels'] == 36
    assert len(state['result']['report']['views']) == 16
    assert len(list(job.folder.glob('prediction-*.png'))) == 16

    submitted = backend.start({'action': 'holo-text-solve'}, holo_upload={
        'centre_mm': [0, -38.6], 'size_mm': [16, 8], 'frames': [frame] * 16,
    })
    job = backend.get_job(submitted['job'])
    backend.cancel(job.id)
    assert job.finished.wait(15)
    state = backend.job_state(job.id)
    assert state['exit'] != 0
    assert state['cancellation']['by'] == 'user'
    assert state['result'] is None
