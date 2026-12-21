"""Fixed viewing rig and worker for experimental DVD text designs."""

import base64
from functools import lru_cache
import io
import json
import math
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

import numpy as np
from PIL import Image

from .. import image_output, imagedisc, ui
from ..editor_ops import polygon
from .multiview import (CALIBRATION, ORBIT, PIXEL_MM, POSE_DELTA, _Calibration,
                        _rigs, _view_eyes, solve)
from .multiview_field import ARROW_TIP_MM, MultiviewField
from .testdisc import _arrow_points


RIG_CENTRE = (0, -38.6)
ORBIT_GAIN = 1.3
ANGLES = tuple(angle * ORBIT_GAIN for angle in ORBIT)
FADE = (.3, .6, .85, 1, 1, 1, 1, 1, 1, 1, 1, .85, .65, .45, .3, .2)
MIN_STATE_VIEWS = 3
MIN_RESPONSE = .005
MAX_PIXELS = 400_000  # Holds the 25 × 15 mm front plane and its default extrusion.
UPLOAD_LIMIT = 12 * 1024**2


@lru_cache(maxsize=1)
def rig_data():
    return _Calibration.load(CALIBRATION), _rigs(POSE_DELTA, RIG_CENTRE)


def available(xy):
    model, rigs = rig_data()
    shape = xy.shape[:-1]
    points = xy.reshape(-1, 2)
    radii = np.linalg.norm(points, axis=1)
    keep = (radii >= 25.9) & (radii < 51.3)
    counts = np.zeros(len(points), dtype=np.uint8)
    for rig in rigs:
        d, e = _view_eyes(points[keep], *rig)
        counts[keep] += model.response(d, e)[..., 1].max(axis=0) >= MIN_RESPONSE
    x, y = points.T
    # The field reserves space for its data-side arrow and disc number.
    counts[polygon(x, y, _arrow_points(ARROW_TIP_MM)) |
           MultiviewField.stamp_zone(radii, np.arctan2(y, x))] = 0
    return counts.reshape(shape)


@lru_cache(maxsize=1)
def coverage():
    x, y = np.meshgrid(np.arange(-60, 61), np.arange(60, -61, -1))
    counts = available(np.stack((x, y), axis=-1))
    return dict(side=121, origin_mm=[-60, 60], step_mm=1, counts=counts.ravel().tolist(),
                angles=ANGLES, fades=FADE, min_state_views=MIN_STATE_VIEWS,
                distance_mm=249, pixel_mm=PIXEL_MM, max_pixels=MAX_PIXELS,
                min_radius_mm=25.9, max_radius_mm=51.3)


def numbers(values, n, low, high):
    if (not isinstance(values, list) or len(values) != n
            or any(type(value) not in (int, float) or not low <= value <= high for value in values)):
        raise ValueError('多视角参数超出范围。 / Multiview values are out of range.')
    return values


def placement(payload):
    centre = numbers(payload.get('centre_mm'), 2, -60, 60)
    size = numbers(payload.get('size_mm'), 2, .1, 40)
    rotation, = numbers([payload.get('rotation_cw_deg', 0)], 1, -180, 180)
    fade = numbers(payload.get('fade_views', list(FADE)), len(ANGLES), 0, 1)
    mode = payload.get('mode', 'white')
    if mode not in ('white', 'free') or not any(fade):
        raise ValueError('请选择有效的亮度和颜色设置。 / Set a nonzero fade and a valid colour mode.')
    w, h = (round(mm / PIXEL_MM) for mm in size)
    if w * h > MAX_PIXELS:
        raise ValueError('立体字的画幅过大。 / The 3D text frame is too large.')
    # Check the whole footprint on a 0.5 mm grid, including the frame edges.
    x, y = np.meshgrid(*(np.linspace(-mm / 2, mm / 2, math.ceil(mm * 2) + 1) for mm in size))
    a = math.radians(rotation)
    c, s = math.cos(a), math.sin(a)
    points = np.stack((centre[0] + c * x + s * y, centre[1] - s * x + c * y), axis=-1)
    counts = available(points)
    motion = 'motion' in payload
    if motion and not (counts == len(ANGLES)).all():
        raise ValueError('请把整幅小动作移到可显示全部视角的区域。 / Move the entire action into an area with all views.')
    if not counts.all():
        raise ValueError('请把整幅立体字移到可用区域。 / Move the entire 3D text frame into a usable area.')
    return dict(centre_mm=centre, size_mm=size, rotation_cw_deg=rotation, mode=mode, fade_views=fade)


def motion_views(frames, settings):
    """Hold each state over its assigned range, then interpolate any intervening views."""
    spans = settings.get('spans') if isinstance(settings, dict) else None
    if not isinstance(spans, list) or len(spans) != len(frames):
        raise ValueError('每个状态需要指定视角。 / Assign views to each state.')
    previous = -1
    for span in spans:
        if (not isinstance(span, list) or len(span) != 3
                or any(type(v) is not int for v in span[:2])
                or not previous < span[0] <= span[1] < len(ANGLES)
                or span[1] - span[0] + 1 < MIN_STATE_VIEWS or span[2] not in ('blend', 'cut')):
            raise ValueError(f'每个状态至少占 {MIN_STATE_VIEWS} 个视角，范围不能重叠。 / '
                             f'Give every state at least {MIN_STATE_VIEWS} views without overlap.')
        previous = span[1]
    rect = settings.get('rect')
    if rect is not None:
        x0, y0, x1, y1 = numbers(rect, 4, 0, 1)
        if not x0 < x1 or not y0 < y1:
            raise ValueError('请选择有面积的区域。 / Select a region with a positive area.')
        w, h = frames[0].size
        box = math.floor(w*x0), math.floor(h*y0), math.ceil(w*x1), math.ceil(h*y1)
        composed = [frames[0]]
        for key in frames[1:]:
            state = frames[0].copy()
            state.paste(key.crop(box), box[:2])
            composed.append(state)
        frames = composed
    result = [frames[0]] * len(ANGLES)
    for i, ((start, end, transition), state) in enumerate(zip(spans, frames, strict=True)):
        result[start:end + 1] = [state] * (end - start + 1)
        if i == len(frames) - 1:
            result[end + 1:] = [state] * (len(ANGLES) - 1 - end)
            break
        next_start = spans[i+1][0]
        for j in range(end + 1, next_start):
            result[j] = (Image.blend(state.convert('RGBa'), frames[i+1].convert('RGBa'),
                                     (j - end) / (next_start - end)).convert('RGBA')
                         if transition == 'blend' else state)
    return result


def save_upload(payload, folder):
    params = placement(payload)
    encoded_frames = payload.get('frames')
    motion = 'motion' in payload
    if motion:
        if not isinstance(encoded_frames, list) or not 2 <= len(encoded_frames) <= len(ANGLES) // MIN_STATE_VIEWS:
            raise ValueError('请添加主图和关键帧。 / Add a main picture and keyframes.')
    elif not isinstance(encoded_frames, list) or len(encoded_frames) != len(ANGLES):
        raise ValueError('需要 16 幅目标图。 / Send all 16 target views.')
    size, frames = None, []
    for encoded in encoded_frames:
        if not isinstance(encoded, str):
            raise ValueError('需要 PNG 目标图。 / Target views must be PNGs.')
        raw = base64.b64decode(encoded, validate=True)
        with Image.open(io.BytesIO(raw), formats=['PNG']) as frame:
            if (frame.mode != 'RGBA' or frame.width * frame.height > MAX_PIXELS
                    or frame.size != (size or frame.size)):
                raise ValueError('目标图尺寸或格式无效。 / Target view size or format is invalid.')
            size = frame.size
            frames.append(frame.copy())
    if motion:
        frames = motion_views(frames, payload['motion'])
        params['motion'] = True
    for i, frame in enumerate(frames):
        frame.save(folder / f'target-{i}.png')
    (folder / 'placement.json').write_text(json.dumps(params), encoding='utf-8')


def solve_text(folder):
    params = json.loads((folder / 'placement.json').read_text(encoding='utf-8'))
    motion = params.pop('motion', False)
    x, y = params.pop('centre_mm')
    rotation = params['rotation_cw_deg']
    a = math.radians(rotation)
    centre = (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))
    # Canvas PNGs are 8-bit. Use the solver's array input to preserve its
    # 16-bit PNG contract for the command-line workflow.
    frames = []
    for i in range(len(ANGLES)):
        with Image.open(folder / f'target-{i}.png') as view:
            frames.append(np.asarray(view, dtype=np.uint16) * 257)
    ui.event('progress', fraction=0, stage='solve')
    result = solve(frames, ANGLES, centre_mm=centre, pose_delta=POSE_DELTA, rig_centre_mm=RIG_CENTRE,
                   progress=lambda fraction: ui.event('progress', fraction=.95 * fraction, stage='solve'), **params)
    if result.report['lit_pixels'] == 0:
        raise ValueError('目标图没有可求解的内容。 / The targets contain no solvable artwork.')
    result.save(folder / 'layer.npz', name='motion' if motion else 'text', rotation_cw_deg=rotation)
    model = rig_data()[0]
    matrix = np.linalg.inv(model.rgb_to_xyz)
    # The lamp's paper white is warmer than sRGB's D65. Balance to it, as the
    # eye does under the lamp, so a solved white shows as white on screen.
    balance = 1 / (matrix @ model.white)
    ceiling = result.report['brightness_limit'] or 1
    for i in range(len(ANGLES)):
        rgb = np.clip(result.ach[:, :, i] @ matrix.T * balance / ceiling, 0, 1)
        srgb = np.where(rgb <= .0031308, 12.92 * rgb, 1.055 * rgb**(1 / 2.4) - .055)
        Image.fromarray(np.rint(255 * srgb).astype(np.uint8)).save(folder / f'prediction-{i}.png')
    ui.event('progress', fraction=1, stage='solve')
    ui.event('result', step='holo-text-solve', report=result.report)


def recipe_path(env, name):
    """An explicit environment path, else a workspace copy in presets/synth/, else the copy shipped with the package."""
    if os.environ.get(env):
        return Path(os.environ[env]).resolve()
    path = Path('presets/synth', name).resolve()
    return path if path.is_file() else Path(__file__).with_name(name)


def export_text(folder, config):
    from .. import iso_recipes
    from .layout import write_iso
    from .target import Geometry, write_target
    from .testdisc import EDGE_MM
    from .verify import load_encoder, verify

    output = Path(config['output'])
    dictionary = recipe_path('DISCPROBE_SYNTH_DICTIONARY', 'dict-v1.npz')
    if not dictionary.is_file():
        raise ValueError(f'缺少光栅段字典。 / Missing segment dictionary ({dictionary}).')
    background = config.get('background')
    mixes = recipe_path('DISCPROBE_SYNTH_MIXES', 'mixes.json') if background else None
    geo = Path(config['geo'])
    correction = geo.parent / 'correction.json'
    correction = correction if correction.is_file() else None
    geometry = Geometry.load(geo, correction)
    if not geometry.photo_l['written'] and not config.get('sample'):
        raise ValueError('先完成照片标定。 / Complete photo calibration before exporting.')
    end = min(2295104, imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16)
    count = config.get('sample') or end - end % 16
    if shutil.disk_usage(folder).free < count * 4400:
        raise ValueError('空间不足，无法生成光栅镜像。 / Insufficient space for the grating image.')
    staging = folder / 'staging'
    staging.mkdir()
    ui.event('progress', fraction=0, stage='target')
    field = MultiviewField(config['layers'], background=background, mixes=mixes, base=config.get('base'))
    target = write_target(staging / 'target.npz', geometry, field, lba0=0, count=count,
                          textures=field.textures, design=field.metadata())
    ui.event('progress', fraction=0, stage='image')
    staged = staging / output.name
    snapshot = iso_recipes.save_dictionary(dictionary)
    spec = write_iso(staged, target, dictionary, geo, correction, dictionary_snapshot=snapshot)
    ui.event('progress', fraction=0, stage='channel-check')
    channels = verify(staged, target, load_encoder(), blocks=2 if config.get('sample') else 24)
    (folder / 'channels.json').write_text(json.dumps(channels, allow_nan=False), encoding='utf-8')
    accepted = channels['acceptance']
    baseline = channels['drives']['baseline']
    dsv_max = baseline['physical_abs_dsv'].get('max')
    # The cross-encoder comparisons measure robustness to alternative recorder
    # policies. Use baseline channel drift and the presence of synthesized
    # frames for publication, and retain the cross-encoder results for review.
    if not channels['design_frames'] or dsv_max is None or dsv_max > 100:
        raise ValueError('光栅通道抽样缺少有效帧或超出 DSV 门槛。 / Channel samples are empty or exceed the DSV limit.')
    check = dict(acceptance=accepted, sample_lbas=channels['sample_lbas'],
                 design_frames=channels['design_frames'], baseline_dsv_max=dsv_max)
    output.parent.mkdir(parents=True, exist_ok=True)
    with image_output.exclusive(output):
        if output.exists():
            raise ValueError('镜像文件已存在。 / The image already exists.')
        saved_target = folder / 'target.npz'
        target.replace(saved_target)
        image_spec = json.loads(spec.read_text(encoding='utf-8'))
        image_spec['target_path'] = str(saved_target)
        image_spec['channel_check'] = check
        spec.write_text(json.dumps(image_spec, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        spec.replace(output.with_suffix('.image.json'))
        Path(str(staged) + '.verification.json').replace(Path(str(output) + '.verification.json'))
        staged.replace(output)
        iso_recipes.capture(output, 'synth', spec=image_spec, dictionary=snapshot,
                            sources=[saved_target, dictionary, *config['layers'],
                                     (config.get('base') or {}).get('design_npy'), mixes])
    from ..works_link import image_completed
    image_completed(SimpleNamespace(work=config['work'], output=output))
    ui.event('progress', fraction=1, stage='channel-check')
    ui.event('result', step='holo-text-export', path=config['relative_output'], sectors=count, channels=check)


def main():
    action, directory = sys.argv[1:]
    folder = Path(directory)
    try:
        if action == 'holo-text-solve':
            solve_text(folder)
        elif action == 'holo-text-export':
            export_text(folder, json.loads((folder / 'export.json').read_text(encoding='utf-8')))
        else:
            raise ValueError('Invalid multiview job')
    except (ValueError, KeyError, OSError, RuntimeError) as exc:
        sys.exit(str(exc))


if __name__ == '__main__':
    main()
