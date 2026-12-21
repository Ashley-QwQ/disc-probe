import base64
import json

import numpy as np
from PIL import Image
import pytest

from discprobe import editor_colour as C, editor_ops as E, imagedisc


def grey_xyz(lightness):
    return C.WHITE * ((lightness + 16) / 116)**3


@pytest.fixture
def table(monkeypatch):
    xyz = np.array([[C.WHITE, C.WHITE], [C.WHITE, C.WHITE],
                    [grey_xyz(40), grey_xyz(40)], [grey_xyz(60), grey_xyz(60)]])
    value = dict(specs={'B9': 0, 'A5': 1, '8B00': 2, '92': 3}, delta=np.array([0., 1.5]), xyz=xyz)
    monkeypatch.setattr(C, 'active_table', lambda document: value)
    return value


def work(mode):
    materials = [dict(id=ident,spec=spec) for ident,spec in
                 [('background','B9'),('dark','A5'),('tex:8B00','8B00'),('tex:92','92')]]
    # Opaque on the left, transparent on the right.
    rgba = base64.b64encode(bytes([119,119,119,255,119,119,119,0])).decode()
    return E.migrate(dict(media='dvd', scene={'rig': {'phone': 'iphone17pro', 'height': '30'}},
        layers=[dict(id=1,kind='image',width=120,height=120,raster=dict(width=2,height=1,rgba=rgba))],
        materials=materials, assignments=[dict(layer=1,colour=dict(dither=mode, materials=['tex:8B00','tex:92']))]))


@pytest.mark.parametrize('mode', ['nearest', 'ordered'])
def test_colour_labels_and_clip(mode, table):
    g = E.grid(32)
    doc = work(mode)
    actual = E.compose(doc, g)
    y,x = np.indices(actual.shape)
    axis = (np.arange(32) + .5)*g['cell_mm']-60
    r = np.hypot(axis[:, None], axis[None, :])
    hit = (r >= 24) & (r < 58) & (x < 16)
    # sRGB #777777 is just above L*=50, so L*=60 wins the nearest comparison.
    expected = 3 if mode == 'nearest' else np.where(C.BAYER[y%8, x%8] < .5, 2, 3)
    np.testing.assert_array_equal(actual, np.where(hit, expected, 0))
    np.testing.assert_array_equal(actual, E.compose(doc, g))


def test_colour_rig_and_fill_order(table):
    doc = work('nearest')
    g = E.grid(40)
    colour = E.compose(doc, g)
    doc['assignments'].insert(0, dict(layer=1, material='dark'))
    np.testing.assert_array_equal(E.compose(doc, g), colour)
    doc['assignments'].append(dict(layer=1, material='dark'))
    np.testing.assert_array_equal(E.compose(doc, g), colour != 0)
    del doc['scene']
    with pytest.raises(ValueError, match=r'phone and shooting height in scene\.rig'):
        E.compose(doc, g)


def test_cli_flash_offset_and_legacy_distance(tmp_path, capsys):
    from discprobe import __main__ as cli

    picture = tmp_path / 'custom.png'
    Image.new('RGB', (2, 2), '#c96044').save(picture)
    out = tmp_path / 'work.json'
    args = ['--lang', 'en', 'colour-design', str(picture), '--phone', 'custom', '--height', '30', '-o', str(out)]
    cli.main([*args, '--flash-offset', '-14,2'])
    new = json.loads(out.read_text(encoding='utf-8'))
    assert new['scene']['rig'] == {'phone': 'custom', 'height': '30', 'flash_offset_mm': [-14, 2]}
    assert 'direction is unknown' not in capsys.readouterr().err

    cli.main([*args, '--flash-mm', '14'])
    old = json.loads(out.read_text(encoding='utf-8'))
    assert old['scene']['rig'] == {'phone': 'custom', 'height': '30', 'flash_mm': 14}
    assert 'direction is unknown' in capsys.readouterr().err
    assert C.work_rig(E.validate(new)) == C.work_rig(E.validate(old)) == {
        'camera': (0, 28.45, 298.7), 'flash': (0, 42.45, 298.7),
    }
    np.testing.assert_array_equal(E.compose(new, E.grid(32)), E.compose(old, E.grid(32)))

    for offset, error in [('nan,2', 'Enter two numbers'), ('3,4', '10–60 mm'), ('14', 'Enter two numbers')]:
        with pytest.raises(SystemExit, match=error):
            cli.main([*args, '--flash-offset', offset])


def test_xyz_interpolates_before_lab_and_pose_changes_labels(table):
    # The lower and upper ends swap their lightness. This makes placement follow delta.
    table['xyz'][2, 1] = grey_xyz(65)
    table['xyz'][3, 1] = grey_xyz(35)
    table['delta'] = np.array([0., .6])
    doc = work('nearest')
    g = E.grid(64)
    first = E.compose(doc, g)
    doc['scene']['rig']['height'] = '70'
    assert np.any(first != E.compose(doc, g))
    matcher = C.Matcher(doc['materials'], [2, 3], 'nearest', table, relative=False)
    target = C.xyz_lab((table['xyz'][2, 0]+table['xyz'][2, 1])/2)
    np.testing.assert_array_equal(matcher.row(np.array([.3]), target[None,:], 0, np.array([0])), [2])


def test_colour_design_compose_and_image(tmp_path, monkeypatch):
    from discprobe import __main__ as cli
    from test_editor_texlib import make_library

    library = tmp_path / 'texlib'
    make_library(library)
    monkeypatch.delenv('DISCPROBE_TEXLIB', raising=False)
    monkeypatch.setenv('DISCPROBE_HOME', str(tmp_path))
    monkeypatch.setenv('DISCPROBE_WORKERS', '1')
    picture = tmp_path / 'tiny.png'
    Image.new('RGB', (7, 7), '#ed4915').save(picture)
    mats = tmp_path / 'candidates.json'
    mats.write_text(json.dumps({'greedy_specs':['A5','B9','8B00']}), encoding='utf-8')
    doc, labels, iso = (tmp_path / name for name in ('tiny.json','tiny.npy','tiny.iso'))
    monkeypatch.setitem(imagedisc.CELL_SIDES, 20, 120)
    monkeypatch.setattr(imagedisc, 'sectors_to_radius', lambda *args: 80)
    override = ['--table', str(library / 'colour_table.npz')]
    cli.main(['--lang','en','colour-design',str(picture),'--phone','iphone17pro','--height','22.3','--materials',str(mats), *override,
              '--fit','ring','--dither','nearest','-o',str(doc)])
    saved = json.loads(doc.read_text(encoding='utf-8'))
    assert saved['scene']['rig'] == {'phone':'iphone17pro','height':'21'}
    assert E.validate(saved)['assignments'][0]['colour']['dither'] == 'nearest'
    arrow = saved['layers'][1]
    assert arrow['name'] == 'Direction arrow'
    assert arrow['shape']['type'] == 'polygon' and arrow['shape']['directionArrow']
    assert saved['assignments'][1] == {'layer': arrow['id'], 'material': 'tex:RND'}
    with monkeypatch.context() as patch:
        # Override the label grid size only. Keep the real CLI, composer and writer.
        patch.setattr(E, 'round', lambda _: 120, raising=False)
        cli.main(['compose',str(doc),'--out',str(labels), *override])
    assert np.load(labels).shape == (120,120)
    textures = json.loads(labels.with_suffix('.textures.json').read_text(encoding='utf-8'))['textures']
    assert textures == ['B9','A5','A5','B9','8B00','RND']
    geo = tmp_path / 'geo.json'
    geo.write_text(json.dumps(dict(fit=dict(u=180518.44,v=5.591208,bit_nm_assumed=133.3,
                                          measured_span_mm=[24,58]))), encoding='utf-8')
    cli.main(['image','--geo',str(geo),'--design-npy',str(labels),'--textures',*textures,
              '--no-photo-l','--output',str(iso)])
    with iso.open('rb') as f:
        f.seek(16*2048 + 1)
        assert f.read(5) == b'CD001'
    assert iso.stat().st_size == 80*2048


def test_cli_no_arrow(tmp_path):
    from discprobe import __main__ as cli

    picture = tmp_path / 'tiny.png'
    out = tmp_path / 'tiny.json'
    Image.new('RGB', (7, 7)).save(picture)
    cli.main(['colour-design', str(picture), '--phone', 'iphone17pro', '--height', '21',
              '--no-arrow', '-o', str(out)])
    saved = json.loads(out.read_text(encoding='utf-8'))
    assert len(saved['layers']) == len(saved['assignments']) == 1
    assert all(m['spec'] != 'RND' for m in saved['materials'])
    assert saved == C.design(picture, 'iphone17pro', 21)
    assert 'mapping' not in saved['assignments'][0]['colour']


def test_cli_saves_vivid_mapping(tmp_path):
    from discprobe import __main__ as cli

    picture = tmp_path / 'vivid.png'
    out = tmp_path / 'vivid.json'
    Image.new('RGB', (2, 2), '#ffbf30').save(picture)
    cli.main(['colour-design', str(picture), '--phone', 'iphone17pro', '--height', '22.3',
              '--mapping', 'vivid', '--no-arrow', '-o', str(out)])
    saved = json.loads(out.read_text(encoding='utf-8'))
    colour = E.validate(saved)['assignments'][0]['colour']
    assert colour['mapping'] == 'vivid'
    assert colour['table']['mapping'] == 'perceptual'
    labels = E.compose(saved, E.grid(80))
    del colour['mapping']
    assert np.any(labels != E.compose(saved, E.grid(80)))


@pytest.mark.parametrize('grey, default_slot, vivid_slot', [(89, 2, 3), (0, 2, 2)])
def test_vivid_favours_light_without_lifting_black(table, grey, default_slot, vivid_slot):
    doc = work('nearest')
    doc['layers'][0]['raster']['rgba'] = base64.b64encode(bytes([grey] * 3 + [255] + [0] * 4)).decode()
    fitted = {**table, 'fitted': True}
    g = E.grid(32)
    assert set(np.unique(E.compose(doc, g, colour_table=fitted))) == {0, default_slot}

    colour = doc['assignments'][0]['colour']
    colour['mapping'] = 'vivid'
    assert set(np.unique(E.compose(doc, g, colour_table=fitted))) == {0, vivid_slot}
    with pytest.raises(ValueError, match='requires a fitted colour table'):
        E.compose(doc, g, colour_table=table)
    colour['mapping'] = 'unknown'
    with pytest.raises(ValueError, match='must be perceptual or vivid'):
        E.compose(doc, g, colour_table=fitted)


@pytest.mark.parametrize('ring, expected_tail, expected_tip', [
    ([24, 58], 43.5, 52.8),
    ([24, 53.3], 43.5, 52.8),
    ([40.2, 50], 40.2, 49.5),
    ([40.21, 50], None, None),
])
def test_direction_arrow_annulus(ring, expected_tail, expected_tip):
    doc = work('nearest')
    doc['annulus_mm'] = ring
    skipped = C.add_direction_arrow(doc)
    if expected_tail is None:
        assert skipped == 'The writable ring is too narrow for the direction arrow.'
        assert len(doc['layers']) == len(doc['assignments']) == 1
        assert all(m['spec'] != 'RND' for m in doc['materials'])
        return
    assert skipped is None
    layer = E.validate(doc)['layers'][-1]
    data_side_y = [-(layer['y'] + v * layer['height']) for _, v in layer['shape']['points']]
    assert min(data_side_y) == pytest.approx(expected_tail)
    assert max(data_side_y) == pytest.approx(expected_tip)


def test_relative_lightness_retains_levels_inside_small_range(table):
    table['xyz'][2, :] = grey_xyz(10)
    table['xyz'][3, :] = grey_xyz(30)
    mats = work('nearest')['materials']
    target = np.array([[25, 0, 0], [75, 0, 0]], dtype=np.float32)
    for relative, expected in [(False, [3, 3]), (True, [2, 3])]:
        match = C.Matcher(mats, [2, 3], 'nearest', table, relative=relative)
        np.testing.assert_array_equal(match.row(np.array([.4,.4]), target, 0, np.arange(2)), expected)


def test_packed_fitted_palette_without_texlib(monkeypatch):
    monkeypatch.delenv('DISCPROBE_TEXLIB', raising=False)
    monkeypatch.delenv('DISCPROBE_COLOUR_TABLE', raising=False)
    monkeypatch.delenv('DISCPROBE_COLOUR_MATERIALS', raising=False)
    palette = C.palette()
    table = C.active_table()
    assert palette['table']['fitted'] and palette['table']['mapping'] == 'perceptual'
    assert [m['spec'] for m in palette['materials']] == list(table['specs'])
    assert table['xyz'].shape == (58, 341, 3)
    assert table['delta_scale'] == .93


def test_local_contrast_has_opposite_sides_and_ignores_invisible_edges():
    image = np.full((32,64,4),255,np.uint8)
    image[:,:32,:3] = 64
    codes,_ = C.picture_codes(image,6.4,3.2)
    mid = C.EDGE_LEVELS//2
    levels = codes[16]//C.SOURCE_COLOURS
    assert levels[31]<mid<levels[32]
    assert levels[3]==levels[-4]==mid
    image[:,:32,3] = 0
    codes,_ = C.picture_codes(image,6.4,3.2)
    assert np.all(codes[:,32:]//C.SOURCE_COLOURS == mid)


def test_angle_path_ignores_a_short_score_reversal(monkeypatch):
    monkeypatch.setattr(C,'SWITCH_COST',10.)
    # The brief reversal at node 1 would cost two switches. The final sustained shift is worth one.
    costs = np.array([[[0,20],[3,0],[0,20],[0,20],[20,0],[20,0]]],np.float32)
    np.testing.assert_array_equal(C.stable_path(costs),[[0,0,0,0,1,1]])


def test_fitted_unseen_band_leaves_cells_and_is_hatched(table):
    from discprobe.editor_preview import mark_unseen_angles, pose_options

    doc = work('ordered')
    fitted = {**table,'fitted':True,'delta':np.array([.09,.6])}
    size = 240
    labels = E.compose(doc,E.grid(size),colour_table=fitted)
    axis=(np.arange(size)+.5)*120/size-60
    x,y=np.meshgrid(axis,-axis)
    pose=C.work_rig(doc)
    r=np.hypot(x,y)
    dt=C.simulate.along_track(x,y,**pose)
    unseen=(r>=24)&(r<58)&(dt<.09)
    assert not labels[unseen].any() and labels.any()
    draft=Image.new('RGB',(size,size))
    png=np.asarray(mark_unseen_angles(draft,pose_options(pose),fitted,[24,58]))
    assert unseen.any() and png[unseen].min() > 0
    assert not png[~unseen].any()


def test_fill_unseen_only_changes_the_blank_wedges(tmp_path):
    from discprobe import __main__ as cli, simulate

    picture = tmp_path / 'flat.png'
    out = tmp_path / 'filled.json'
    Image.new('RGB', (8, 8), '#e04020').save(picture)
    base = C.design(picture, 'iphone17pro', 22.3)
    assert 'fill_unseen' not in base['assignments'][0]['colour']
    cli.main(['colour-design', str(picture), '--phone', 'iphone17pro', '--height', '22.3',
              '--fill-unseen', '--no-arrow', '-o', str(out)])
    doc = json.loads(out.read_text(encoding='utf-8'))
    assert E.validate(doc)['assignments'][0]['colour']['fill_unseen'] is True

    g = E.grid(240)
    plain, filled = E.compose(base, g), E.compose(doc, g)
    axis = (np.arange(240) + .5) * g['cell_mm'] - 60
    x, y = np.meshgrid(axis, -axis)
    r = np.hypot(x, y)
    ring = (r >= doc['annulus_mm'][0]) & (r < doc['annulus_mm'][1])
    table = C.active_table(doc)
    dt = simulate.along_track(x, y, **C.work_rig(doc)) * table['delta_scale']
    seen = (dt >= table['delta'][0]) & (dt <= table['delta'][-1])
    assert (ring & ~seen).any()
    np.testing.assert_array_equal(filled[seen | ~ring], plain[seen | ~ring])
    assert not plain[ring & ~seen].any()
    assert filled[ring].all()
    # The wedge continues the textures at its edge instead of adding new ones.
    edge = ring & seen & (dt < table['delta'][0] + .01)
    assert set(np.unique(filled[ring & ~seen])) <= set(np.unique(plain[edge]))

    doc['assignments'][0]['colour']['fill_unseen'] = 'yes'
    with pytest.raises(ValueError, match='fill_unseen'):
        E.validate(doc)
