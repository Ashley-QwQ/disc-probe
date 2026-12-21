"""Compose ordinary artwork and one optical grating group onto a label grid."""

import json

import numpy as np

from . import editor_ops, gratingcard as core
from .grating_design import prepare
from .synth.multiview_field import check_base_texture
from .synth.testdisc import MAX_TEXTURE_DRIFT, texture_drift


def _ordinary(document):
    groups = {group['id'] for group in document.get('groups', []) if group['mode'] in ('grating', 'motion')}
    layers = [layer for layer in document['layers'] if not (
        layer.get('group') in groups or layer.get('holo') or (layer.get('shape') or {}).get('directionArrow'))]
    ids = {layer['id'] for layer in layers}
    return {**document, 'layers': layers, 'assignments': [fill for fill in document['assignments']
            if 'layer' not in fill or fill['layer'] in ids]}


def _grating(design, synth, r_max):
    checked = core.checked_textures(core.read_json(core.DEFAULT_CHECKS))
    if synth:
        # Use only textures approved by both writers when solving the group.
        checked = {spec for spec in checked if texture_drift(spec) <= MAX_TEXTURE_DRIFT}
    table, camera, flash, annulus = core.response_setup(checked=checked, r_max=r_max)
    pixels, weights, specs = core.solve(table, design.pictures(), design.angles, design.axis,
                                        camera, flash, annulus, design.centre, design.width)
    labels, specs = core.dither(pixels, weights, specs, 0)
    if not synth:
        core.add_arrow(labels, specs, annulus)
        if not core.gate_passed(core.arrow_channel()):
            raise ValueError(core.tr('The random orientation arrow did not pass the channel gate.'))
    return pixels >= 0, labels, specs, core.describe(design.axis, design.angles, design.titles, camera, flash)


def compose(document, target, *, synth):
    """Write a normal 120 mm label NPY and a compact texture table beside it."""
    document = editor_ops.validate(editor_ops.migrate(document))
    if document.get('media', 'dvd') != 'dvd' or document.get('files') is not None:
        raise ValueError('光栅混合设计需要 DVD，且不能带随盘文件。 / Mixed grating designs require DVD without disc files.')
    group = next((group for group in document.get('groups', []) if group['mode'] == 'grating'), None)
    if not synth and group is None:
        raise ValueError('请选择要混入镜像的光栅组。 / Select the grating group to include in the image.')
    grating = prepare(document, allow_ordinary=True) if group else None
    ordinary = _ordinary(document)
    specs = [material['spec'].upper() for material in ordinary['materials']]
    sources = {}
    rejected = np.zeros(len(specs), dtype=bool)
    if synth:
        for i, spec in enumerate(specs[1:], 1):
            try:
                check_base_texture(spec, '')
            except ValueError:
                rejected[i] = True

    def painted(name, slots):
        for slot in np.unique(slots[rejected[slots]]):
            sources.setdefault(int(slot), name)

    source = target.with_suffix('.json')
    source.write_text(json.dumps(ordinary), encoding='utf-8')
    editor_ops.compose_file(source, target, painted=painted if rejected.any() else None)
    active, optical, palette, view = (_grating(grating, synth, ordinary['annulus_mm'][1]) if grating else
                                      (None, None, [], None))
    labels = np.load(target, mmap_mode='r+', allow_pickle=False)
    group_name = (group.get('name') or '光栅组 / Grating group') if group else ''
    try:
        textures, names = _merge(labels, specs, active, optical, palette, synth, sources, group_name)
        labels.flush()
    finally:
        labels._mmap.close()  # Release the Windows file handle even if the channel check rejects a texture.
    return dict(textures=textures, layers=names, grating_view=view)


def _merge(labels, specs, active, optical, palette, synth, sources, group_name):
    side = labels.shape[0]
    # Expand the palette only for labels still present after the group paints.
    used = np.zeros(len(specs) + len(palette), bool)
    x = (np.arange(side) + .5) / side
    px = np.minimum(core.GRID - 1, (x * core.GRID).astype(np.intp))
    gx = np.minimum(core.RECORD_GRID - 1, (x * core.RECORD_GRID).astype(np.intp))

    def band(start, end):
        row = labels[start:end].astype(np.uint16)
        if optical is not None:
            gy, py = gx[start:end], px[start:end]
            ink = optical[np.ix_(gy, gx)]
            hit = active[np.ix_(py, px)]
            if not synth:
                hit |= ink == len(palette) - 1  # The reserved 12 o'clock arrow.
            row[hit] = ink[hit].astype(row.dtype) + len(specs)
        return row

    for start in range(0, side, 128):
        used[np.unique(band(start, start + 128))] = True
    textures = [specs[0]]
    names = ['']
    remap = np.zeros(len(used), np.uint8)
    for i, spec in enumerate(specs + palette):
        if not i or not used[i]:
            continue
        name = sources.get(i, '普通图层或填充 / Artwork or fill') if i < len(specs) else group_name
        if synth:
            check_base_texture(spec, name)
        # Label zero retains its reserved meaning even if artwork uses the same texture.
        if spec not in textures[1:]:
            if len(textures) == 256:
                raise ValueError('混合设计最多可用 255 种纹理。 / Use at most 255 artwork textures in a mixed design.')
            textures.append(spec)
            names.append(name)
        remap[i] = textures.index(spec, 1)
    for start in range(0, side, 128):
        labels[start:start + 128] = remap[band(start, start + 128)]
    return textures, names
