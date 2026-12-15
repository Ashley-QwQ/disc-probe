"""Command-line entry points for solving pictures and sampling DVD targets."""

import json
from pathlib import Path
import sys


def add_parsers(subparsers):
    solve = subparsers.add_parser("synth-multiview", help="求解多视角光栅图层 / solve a multiview grating layer")
    solve.add_argument("views", type=Path, nargs="+", help="按机位顺序排列的 16 位 RGBA PNG / ordered 16-bit RGBA PNGs")
    angles = solve.add_mutually_exclusive_group(required=True)
    angles.add_argument("--orbit", type=float, nargs="+", help="每幅图的相机角度（度） / orbit angles in degrees")
    angles.add_argument("--poses", type=Path, help="包含 orbit 和可选 pose_delta 的 JSON / orbit and optional pose_delta JSON")
    solve.add_argument("--centre-mm", nargs=2, type=float, metavar=("X", "Y"),
                       help="盘面上的画面中心，右和上为正 / picture centre, right and up positive")
    solve.add_argument("--size-mm", nargs=2, type=float, metavar=("W", "H"), help="画面宽高 / picture width and height")
    solve.add_argument("--surface-depth-mm", type=float, default=0.0, metavar="MM",
                       help="Put a chosen layer on the disc surface (default 0). Use positive depth behind the layer "
                            "that stays put across the renders and negative depth in front. Try the depth of a face "
                            "to sharpen it, or a depth near the middle to share blur across the picture.")
    solve.add_argument("--mode", choices=("white", "colour", "free"), default="white",
                       help="白色参考、渲染色度或仅亮度 / reference white, rendered chroma or luminance only")
    solve.add_argument("--fade-views", nargs="+", type=float, help="每个视角的亮度倍率（0–1） / per-view fade multipliers")
    solve.add_argument("--crop", nargs=4, type=int, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"),
                       help="渲染图裁切框（像素） / render crop in pixels")
    solve.add_argument("--bottom-fade", type=float, help="底部渐暗所占高度比例 / fraction of height faded at the bottom")
    solve.add_argument("--render-params", type=Path, help="旧渲染参数 JSON（裁切与渐暗） / legacy render settings JSON")
    solve.add_argument("--patch", type=float, nargs=2, metavar=("X", "Y"),
                       help="仅解画面相对坐标处的 4×4 mm 区域 / solve a 4×4 mm patch relative to the picture centre")
    solve.add_argument("--calibration", type=Path, help="覆盖随包光栅响应表 / override the bundled calibration NPZ")
    solve.add_argument("--workers", type=int, default=1, help="求解进程数 / solver worker processes")
    solve.add_argument("--name", default="picture", help="图层名 / layer name")
    solve.add_argument("--rotate-cw", type=float, default=0.0, help="写盘时顺时针旋转（度） / clockwise placement rotation")
    solve.add_argument("--report", type=Path, help="亮度和色度报告 JSON / luminance and chroma report JSON")
    solve.add_argument("--output", type=Path, required=True, help="图层和预测 XYZ / layer and predicted XYZ NPZ")
    solve.set_defaults(func=solve_command)

    target = subparsers.add_parser("synth-multiview-target", help="生成多视角 DVD 光栅目标 / generate a multiview DVD target")
    target.add_argument("--layers", type=Path, nargs="+", required=True, help="按绘制顺序排列的图层 NPZ / layer NPZs in drawing order")
    target.add_argument("--mixes", type=Path, help="暗混铺配方 JSON / dark-mix recipes JSON")
    target.add_argument("--background", help="混铺配方名称 / recipe name for the background")
    target.add_argument("--control-arcs", nargs="+", default=(), help="6 点对照弧配方名 / recipe names for the six-o'clock arcs")
    target.add_argument("--geo", type=Path, required=True, help="测量结果目录或 summary.json / geometry run or summary.json")
    target.add_argument("--correction", type=Path, help="角度修正 JSON / angle-correction JSON")
    target.add_argument("--allow-no-photo-l", action="store_true", help="允许未应用照片 L / allow missing photo L")
    target.add_argument("--lba0", type=int, default=0, help="首个扇区，16 的倍数 / first sector, a multiple of 16")
    target.add_argument("--count", type=int, help="扇区数，16 的倍数，默认到达外缘 / sector count, a multiple of 16, default to rim")
    target.add_argument("--preview", type=Path, help="盘面预览 PNG / data-side preview PNG")
    target.add_argument("--output", type=Path, required=True, help="供 synth-image 使用的目标 NPZ / target NPZ for synth-image")
    target.set_defaults(func=target_command)


def _json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path else {}


def _distinct_outputs(outputs, inputs):
    resolved = [path.resolve() for path in outputs if path is not None]
    if len(resolved) != len(set(resolved)) or set(resolved).intersection(path.resolve() for path in inputs if path is not None):
        raise ValueError("output paths must differ from each other and the inputs")


def solve_command(args):
    from ..i18n import tr
    from .multiview import CALIBRATION, PIXEL_MM, solve

    try:
        params, poses = _json(args.render_params), _json(args.poses)
        centre = args.centre_mm or (0.0, params.get("yc_mm", 38.6))
        size = args.size_mm or params.get("canvas_mm")
        if size is None and args.render_params:
            size = (710 * PIXEL_MM, 887 * PIXEL_MM)
        if size is None:
            raise ValueError("--size-mm is required without --render-params")
        crop = args.crop
        if crop is None and "frame" in params:
            w, h = params["res"]
            scale = h / params["view_h"]
            dw, dh = (extent * scale / 2 for extent in params["frame"][:2])
            crop = (round(w / 2 - dw), round(h / 2 - dh), round(w / 2 + dw), round(h / 2 + dh))
        report = args.report or args.output.with_suffix(".report.json")
        _distinct_outputs((args.output, report), (*args.views, args.render_params, args.poses, args.calibration or CALIBRATION))
        result = solve(args.views, args.orbit if args.orbit is not None else poses["orbit"],
                       pose_delta=poses.get("pose_delta"), centre_mm=centre, size_mm=size, mode=args.mode,
                       crop=crop, bottom_fade=args.bottom_fade if args.bottom_fade is not None else params.get("bottom_fade", 0),
                       fade_views=args.fade_views if args.fade_views is not None else params.get("fade_views"),
                       patch=args.patch, calibration=args.calibration or CALIBRATION, workers=args.workers,
                       surface_depth_mm=args.surface_depth_mm)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        report.parent.mkdir(parents=True, exist_ok=True)
        result.save(args.output, name=args.name, rotation_cw_deg=args.rotate_cw)
        report.write_text(json.dumps(result.report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (OSError, KeyError, ValueError, RuntimeError) as exc:
        detail = tr(str(exc)) if args.surface_depth_mm else str(exc)
        sys.exit(f"多视角求解中止 / Multiview solve stopped. {detail}")
    if args.surface_depth_mm:
        clipped = result.report["surface_clipped_fraction"]
        worst = max(range(len(clipped)), key=clipped.__getitem__)
        print(tr(f"Shifting the views cropped up to {clipped[worst]:.2%} of the picture (view {worst + 1})."))
    print(f"图层 / Layer {args.output}\n报告 / Report {report}")


def target_command(args):
    from .. import imagedisc
    from .multiview_field import MultiviewField
    from .target import Geometry, write_target
    from .testdisc import EDGE_MM
    from .testdisc_t3 import _preview

    try:
        if args.lba0 < 0 or args.lba0 % 16:
            raise ValueError("--lba0 must be a nonnegative multiple of 16")
        geometry = Geometry.load(args.geo, args.correction)
        if not geometry.photo_l["written"] and not args.allow_no_photo_l:
            raise ValueError(f"photo L was not applied: {geometry.photo_l['reason']}")
        _distinct_outputs((args.output, args.preview), (*args.layers, args.mixes, geometry.geo_path, args.correction))
        field = MultiviewField(args.layers, mixes=args.mixes, background=args.background, controls=args.control_arcs)
        count = args.count
        if count is None:
            end = imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16
            count = end - end % 16 - args.lba0
        output = write_target(args.output, geometry, field, lba0=args.lba0, count=count,
                              textures=field.textures, design=field.metadata())
        if args.preview is not None:
            args.preview.parent.mkdir(parents=True, exist_ok=True)
            _preview(args.preview, field, geometry.polar(0)[0], "Multiview")
    except (OSError, KeyError, ValueError) as exc:
        sys.exit(f"光栅目标生成中止 / Multiview target stopped. {exc}")
    print(f"光栅目标 / Target {output} ({count:,} sectors)")
