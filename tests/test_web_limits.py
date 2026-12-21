"""Check mirrored webpage limits against the installed core's validators."""
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from zipfile import ZipFile
from io import BytesIO

import pytest

from discprobe import editor_ops, editor_pattern, photo, template, works


@pytest.fixture(scope="module")
def limits():
    root = Path(__file__).resolve().parents[1]
    code = """
import * as work from './discprobe/web/home/design/work-limits.mjs';
import * as name from './discprobe/web/home/pastworks/work-name.mjs';
import * as photo from './discprobe/web/home/photo-limits.mjs';
console.log(JSON.stringify({...work, ...name, ...photo}));
"""
    return SimpleNamespace(**json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", code], cwd=root, encoding="utf-8")))


def test_editor_count_mask_and_effect_limits(limits):
    def validate(**patch):
        return editor_ops.validate(editor_ops.migrate({
            "layers": [{"id": 1, "kind": "image", "width": 20, "height": 20,
                        "shape": {"type": "rectangle"}}],
            "maskGrid": editor_ops.grid(1), **patch,
        }))

    masks = [dict(id=i, bits="AA==") for i in range(limits.MAX_SELECTIONS)]
    fills = [dict(layer=1, material="dark") for _ in range(limits.MAX_FILLS)]
    validate(selections=masks, assignments=fills)
    with pytest.raises(ValueError, match="selections and"):
        validate(selections=[*masks, dict(id="extra", bits="AA==")])
    with pytest.raises(ValueError, match="selections and"):
        validate(assignments=[*fills, fills[0]])
    for side in ("width", "height"):
        mask_grid = {**editor_ops.grid(1), side: limits.MAX_MASK_SIDE}
        validate(maskGrid=mask_grid)
        for value in (0, limits.MAX_MASK_SIDE + 1):
            with pytest.raises(ValueError, match="mask grid"):
                validate(maskGrid={**mask_grid, side: value})
    effect = dict(kind="flow", y1=0, y2=limits.EFFECT_MAX_MM)
    validate(assignments=[dict(layer=1, effect=effect)])
    for key, value in [("y1", -1), ("y2", limits.EFFECT_MAX_MM + 1)]:
        with pytest.raises(ValueError, match="invalid effect"):
            validate(assignments=[dict(layer=1, effect={**effect, key: value})])


def test_pattern_pitch_limits_and_one_turn(limits):
    fill = dict(version=1, pattern="dots", coordinates="cartesian", origin_mm=[0, 0],
                phase_mm=[0, 0], materials=[0, 1], size_mm=limits.MIN_PATTERN_PITCH / 4)
    for pitch in (limits.MIN_PATTERN_PITCH, limits.MAX_PATTERN_PITCH):
        for angle in (-limits.MAX_PATTERN_ANGLE, limits.MAX_PATTERN_ANGLE):
            editor_pattern.validate(dict(fill, pitch_mm=pitch, angle_deg=angle))
    for pitch in (limits.MIN_PATTERN_PITCH * 0.75, limits.MAX_PATTERN_PITCH + 1):
        with pytest.raises(ValueError, match="size/pitch out of range"):
            editor_pattern.validate(dict(fill, pitch_mm=pitch, angle_deg=0))


def test_work_name_limit(limits):
    name = "界" * (limits.MAX_WORK_NAME - 1) + "😀"
    works.Store._name(name)
    for bad in ("", " ", "name\x1f", name + "x"):
        with pytest.raises(works.WorkError, match="invalid work name"):
            works.Store._name(bad)


def test_photo_batch_and_rim_limits(limits, tmp_path, monkeypatch):
    store = photo.PhotoStore(tmp_path)
    monkeypatch.setattr(store, "run_dir", lambda *_: tmp_path)
    monkeypatch.setattr(store, "get", lambda _, ident: (tmp_path / ident, None, {}))
    ids = [str(i) for i in range(limits.MAX_READ_PHOTOS)]
    assert len(store.argv(dict(run="run", media="dvd", photos=ids))) == 7 + len(ids)   # + --phi-correction FILE
    with pytest.raises(ValueError, match="list of photo ids"):
        store.argv(dict(run="run", media="dvd", photos=ids + ["extra"]))
    alignment = SimpleNamespace(width=10, height=10, register=lambda points, hub: points)
    for count in (limits.MIN_RIM_CLICKS, limits.MAX_RIM_CLICKS):
        assert len(store._guided(tmp_path, alignment, "register", dict(clicks=[[1, 1]] * count, hub=[5, 5]))) == count
    for count in (limits.MIN_RIM_CLICKS - 1, limits.MAX_RIM_CLICKS + 1):
        with pytest.raises(ValueError, match="click the outermost ring"):
            store._guided(tmp_path, alignment, "register", dict(clicks=[[1, 1]] * count, hub=[5, 5]))


def test_legacy_template_reports_geometry_capacity(tmp_path):
    path = tmp_path / "record.json"
    path.write_text(json.dumps(dict(preset=dict(id="batch", displayName="Batch", totalSectors=2295104,
                                               innerRadiusMm=24, outerRadiusMm=58))), encoding="utf-8")
    with pytest.raises(ValueError, match="sectors exceed this batch capacity"):
        template.geometry(path, media="dvd", sectors=2295105)
    files = template.export_files(path, media="dvd", size=256)
    with ZipFile(BytesIO(template.zip_bytes(files))) as bundle:
        assert "DVD · 2295104 sectors · " in bundle.read("README.txt").decode("utf-8")
