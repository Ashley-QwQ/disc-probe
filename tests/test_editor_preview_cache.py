import copy
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import numpy as np
import pytest

from discprobe import editor_colour, editor_ops, editor_preview, simulate_a3


@pytest.fixture
def preview(monkeypatch):
    table = simulate_a3.load_table(editor_colour.DEFAULT_TABLE)
    ident, spec = 'picture', next(iter(table['specs']))
    doc = editor_ops.migrate(dict(media='dvd', scene={'rig': {'phone': 'iphone17pro', 'height': '30'}},
        layers=[dict(id=1, kind='image', width=120, w=1, h=1,
                     raster=dict(width=1, height=1, rgba='/////w=='))],
        materials=[dict(id='background', spec='B9'), dict(id=ident, spec=spec)],
        assignments=[dict(layer=1, colour=dict(dither='ordered', materials=[ident]))]))
    y, x = np.ogrid[:431, :431]
    labels = ((x // 5 + y // 7) % 3 != 0).astype(np.uint8)
    calls = []
    prepare = simulate_a3.prepare_preview

    def record(*args):
        calls.append(args[1])
        return prepare(*args)

    monkeypatch.setattr(editor_colour, 'active_table', lambda *_: table)
    monkeypatch.setattr(editor_ops, 'compose', lambda *_args, **_kwargs: labels)
    monkeypatch.setattr(simulate_a3, 'prepare_preview', record)
    return editor_preview.Renderer(), dict(document=doc, size=200, quality='draft'), table, calls


def test_preview_keys_follow_document_size_and_table_revision(preview, monkeypatch):
    renderer, payload, table, calls = preview
    first, meta = renderer.render(payload)
    assert not meta['cache_hit']
    assert renderer.render(payload)[1]['cache_hit']
    renderer.designs.clear()  # Also models a native grid too large to cache.
    _, moved = renderer.render(dict(payload, pose={'rotate': 17}, exposure=.5))
    assert not moved['cache_hit']
    assert calls == [200] and not renderer.designs

    changed = copy.deepcopy(payload)
    changed['document']['layers'][0]['rot'] = 18
    assert renderer.render(changed)[1]['document_hash'] != meta['document_hash']
    renderer.render(dict(payload, size=201))
    assert calls == [200, 200, 201]

    source = dict(table, source_key=(*table['source_key'], 'replaced'))
    monkeypatch.setattr(editor_colour, 'active_table', lambda *_: source)
    assert renderer.render(payload) == (first, meta)
    assert calls == [200, 200, 201, 200]


def test_preview_cache_lru_and_large_entries(preview, monkeypatch):
    renderer, payload, _, calls = preview
    monkeypatch.setattr(editor_preview, '_PREVIEW_CACHE_ENTRIES', 2)
    first, _ = renderer.render(payload)
    first_key = next(iter(renderer.previews))
    entry_bytes = renderer.preview_bytes
    renderer.render(dict(payload, size=201))
    renderer.render(dict(payload, exposure=.25))  # Touch the 200 px preparation.
    renderer.render(dict(payload, size=202))
    assert [key[1] for key in renderer.previews] == [200, 202]
    assert first_key in renderer.previews

    monkeypatch.setattr(editor_preview, '_PREVIEW_CACHE_BYTES', entry_bytes + 10)
    renderer.render(dict(payload, size=203))
    assert [key[1] for key in renderer.previews] == [203]
    assert 0 < renderer.preview_bytes <= entry_bytes + 10

    monkeypatch.setattr(editor_preview, '_PREVIEW_ENTRY_BYTES', 1)
    uncached = editor_preview.Renderer()
    png, _ = uncached.render(payload)
    assert png == first
    uncached.render(dict(payload, exposure=.25))
    assert uncached.preview_bytes == 0 and list(uncached.previews.values()) == [None]
    assert calls == [200, 201, 202, 203, 200]


def test_concurrent_poses_share_one_preparation(preview):
    renderer, payload, _, calls = preview
    barrier = Barrier(3)

    def render(angle):
        barrier.wait(timeout=15)
        return renderer.render(dict(payload, pose={'rotate': angle}))

    with ThreadPoolExecutor(max_workers=3) as pool:
        replies = list(pool.map(render, [17, 17, 75]))
    assert calls == [200]
    assert replies[0][0] == replies[1][0] != replies[2][0]
    assert sum(meta['cache_hit'] for _, meta in replies) == 1


@pytest.mark.parametrize('diffraction_only', [True, False])
def test_sparse_png_matches_dense_with_three_curve_sources(diffraction_only):
    bundled = simulate_a3.load_table(simulate_a3.TABLE)
    fitted = simulate_a3.load_table(editor_colour.DEFAULT_TABLE)
    # Different knot counts and spacing exercise the per-source interpolation axes.
    fallback = dict(bundled, xyz=bundled['xyz'][:, ::3], delta=bundled['delta'][::3])
    table = dict(fitted, fallback=fallback)
    materials = [dict(spec=spec, period_um=1.7) for spec in
                 ('B9', next(iter(fitted['specs'])), '8D8BD7', 'ABCD010203', 'RND')]
    y, x = np.ogrid[:639, :639]
    labels = ((x // 2 + y // 5) % len(materials)).astype(np.uint8)
    size = 211
    kwargs = dict(materials=materials, table=table, diffraction_only=diffraction_only,
                  fine=False, rotate=103.5, annulus_mm=(23.3, 58.0), delta_scale=1.22, exposure=-.5)
    prepared = simulate_a3.prepare_preview(labels, size, materials, table, diffraction_only, 4 * 1024 ** 2)
    assert prepared is not None
    actual = simulate_a3.render(labels, size, prepared=prepared, **kwargs)
    expected = simulate_a3.render(labels, size, **kwargs)
    assert editor_preview.png_bytes(actual) == editor_preview.png_bytes(expected)
