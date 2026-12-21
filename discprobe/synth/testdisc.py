"""Generate the T1 comparison target and its data-side design preview."""

from __future__ import annotations

import argparse
import functools
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, PngImagePlugin

from .. import editor_ops, imagedisc
from .target import Geometry, SECTOR_BITS, SlotField, write_target


F4_GEO = Path("D:/dp-dev/integ/results/geo-H-20261122-200332")
BASELINE_FILE = Path("D:/dp-dev/cards/synth-fable/baseline_singles.json")
OUTPUT = Path("D:/dp-overflow/synth")
ARROW_FILE = Path(imagedisc.__file__).parent / "web/home/design/direction-arrow.json"
EDGE_MM = 56.3
GAP_MM = 0.5
SEED = 20261129
# Inner radius, outer radius, nominal period, reference optical delta.
CONTROLS = (
    (24.60, 25.30, 7.0, .48),
    (25.85, 26.55, 9.4, .41),
    (27.10, 27.80, 12.0, .34),
    (28.35, 29.05, 15.0, .31),
    (29.60, 30.30, 17.2, .28),
)
CHIRP = (30.85, 32.35)
DIVERSITY = (32.90, 34.60)
DIVERSITY_PERIOD = 9.4
DIVERSITY_DELTA = .41
CHIRP_DELTA = .34
JUMP_LENGTHS = (0., 10., 20., 40.)
V0_RING = (24.96, 25.04, 9.4)
BIT_NM = 133.3


def _arrow_points(tip_mm=EDGE_MM):
    points = np.array(json.loads(ARROW_FILE.read_text(encoding="utf-8"))["data_side_mm"])
    tail, tip = points[:, 1].min(), points[:, 1].max()
    points[:, 1] = tail + (points[:, 1] - tail) * ((tip_mm - tail) / (tip - tail))
    return points


def _half_gap(inner):
    """Half an angular gap whose chord at the inner edge is 0.5 mm."""
    return math.asin(GAP_MM / (2 * inner))


def _pick_baselines(path):
    # The Fable archive rows are (nominal P, coherent amp, frame amp, purity,
    # spec, grade, count of bytes below 0x58, texture byte length).
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    choices = []
    for _, _, period, _ in CONTROLS:
        nearby = [row for row in rows if abs(row[0] - period) <= 0.16]
        nearby = [row for row in nearby if texture_drift(row[4]) <= MAX_TEXTURE_DRIFT]
        if not nearby:
            raise ValueError(f"no single-period baseline within 0.16 cb of {period:g} cb whose frame-end "
                             f"|DSV| stays within {MAX_TEXTURE_DRIFT}")
        choices.append(max(nearby, key=lambda row: (row[2], -abs(row[0] - period), row[1])))
    return choices


# A texture repeated over a ring is only as good as the drive's DSV control lets it be: B0D880 (P 12)
# has no byte below 0x58, drifts to a frame-end |DSV| of 128 and failed gate_iso's 100 on 36 of 600
# blocks of the first T1. Keep the control textures well inside that limit.
MAX_TEXTURE_DRIFT = 80


@functools.lru_cache(maxsize=None)
def texture_drift(spec: str, frames: int = 104) -> int:
    """Worst frame-end |DSV| of a repeated texture under the baseline drive, over three start boundaries."""
    from .drives import Boundary
    from .verify import load_encoder
    seq = np.frombuffer(bytes.fromhex(spec), np.uint8)
    rows = seq[np.arange(frames // 2 * 182) % len(seq)].reshape(-1, 182)
    encoder = load_encoder()
    worst = 0
    for start in (Boundary(1, 0, 1), Boundary(3, 60, -1), Boundary(2, -60, 1)):
        _, ends, _ = encoder.encode_rows(rows, boundary=start)
        worst = max(worst, int(np.abs(ends).max()))
    return worst


class T1:
    def __init__(self, baseline_path=BASELINE_FILE, *, v0=False):
        self.v0 = v0
        self.baseline_path = Path(baseline_path)
        self.baselines = [] if v0 else _pick_baselines(self.baseline_path)
        self.textures = ["RND", *(row[4] for row in self.baselines)]
        self.arrow = _arrow_points()
        self.arrow_tail = self.arrow[:, 1].min()
        angles = np.arctan2(self.arrow[:, 1], self.arrow[:, 0])
        self.arrow_angles = (angles.min(), angles.max())

    def __call__(self, radius, angle):
        period = np.zeros(radius.shape)
        jump = np.zeros_like(period)
        tex = np.full(radius.shape, -1, dtype=np.int16)
        # Bearing in the data-side view increases clockwise, starting at 12 o'clock.
        bearing = (math.pi / 2 - angle) % math.tau
        if self.v0:
            inner, outer, p = V0_RING
            period[(radius >= inner) & (radius < outer)] = p
        else:
            for i, (inner, outer, p, _) in enumerate(CONTROLS, 1):
                ring = (radius >= inner) & (radius < outer)
                margin = _half_gap(inner)
                right = ring & (bearing >= margin) & (bearing < math.pi - margin)
                left = ring & (bearing >= math.pi + margin) & (bearing < math.tau - margin)
                period[right | left] = p
                tex[left] = i

            inner, outer = CHIRP
            margin = _half_gap(inner)
            chirp = ((radius >= inner) & (radius < outer)
                     & (bearing >= margin) & (bearing < math.tau - margin))
            period[chirp] = 7. + 8. * (bearing[chirp] - margin) / (math.tau - 2 * margin)

            inner, outer = DIVERSITY
            margin = _half_gap(inner)
            ring = (radius >= inner) & (radius < outer)
            for i, length in enumerate(JUMP_LENGTHS):
                start = i * math.pi / 2
                sector = ring & (bearing >= start + margin) & (bearing < start + math.pi / 2 - margin)
                period[sector] = DIVERSITY_PERIOD
                jump[sector] = length

        left, right = self.arrow_angles
        possible = (radius >= self.arrow_tail) & (radius <= EDGE_MM) & (angle >= left) & (angle <= right)
        r, th = radius[possible], angle[possible]
        tex[possible] = np.where(editor_ops.polygon(r * np.cos(th), r * np.sin(th), self.arrow), 0, -1)
        return SlotField(period, phase_jump_um=jump, tex=tex)

    def metadata(self):
        arrow = dict(texture="RND", data_side_mm=self.arrow.tolist(), tip_mm=EDGE_MM)
        if self.v0:
            return dict(name="T1-v0", ring_mm=V0_RING[:2], period_cb=V0_RING[2], arrow=arrow)
        controls = [dict(radius_mm=[lo, hi], period_cb=p, delta=delta, texture=row[4],
                         baseline_period_cb=row[0], baseline_frame_amplitude=row[2])
                    for (lo, hi, p, delta), row in zip(CONTROLS, self.baselines)]
        return dict(name="T1", controls=controls, baseline_source=self.baseline_path.resolve().as_posix(),
                    control_baseline_side="left", gap_mm=GAP_MM,
                    chirp=dict(radius_mm=CHIRP, period_cb=[7, 15], direction="clockwise"),
                    diversity=dict(radius_mm=DIVERSITY, period_cb=DIVERSITY_PERIOD,
                                   jumps_um=JUMP_LENGTHS, clockwise_from="12 o'clock"),
                    arrow=arrow, background="neutral (freq=0, weight=0, tex=-1)")


def _sector_count(geometry):
    # sectors_to_radius floors to an ECC block. Include the block that contains
    # the arrow tip, with less than one additional ECC block beyond the design.
    return imagedisc.sectors_to_radius(geometry.u, geometry.v, geometry.bit_nm, EDGE_MM) + 16


def _preview(path, field, inner_mm):
    """Draw the field in data-side view, with texture baselines hatched."""
    x, y = imagedisc._grid_coords(1200)
    radius = np.hypot(x, y)
    angle = np.arctan2(y, x) % math.tau
    samples = field(radius, angle)
    rgb = np.full((*radius.shape, 3), (10, 17, 20), dtype=np.uint8)
    rgb[(radius >= inner_mm) & (radius <= EDGE_MM)] = (50, 61, 63)
    active = samples.period_cb > 0
    periods = [row[2] for row in CONTROLS]
    colours = np.array([(130, 152, 255), (86, 207, 226), (141, 220, 151),
                        (247, 169, 100), (242, 119, 127)])
    p = samples.period_cb[active]
    rgb[active] = np.column_stack([np.interp(p, periods, channel) for channel in colours.T])
    hatch = (samples.tex > 0) & ((x + y) % 0.6 < 0.18)
    rgb[hatch] = rgb[hatch] * .66
    rgb[samples.tex == 0] = (241, 234, 220)
    info = PngImagePlugin.PngInfo()
    info.add_text("Description", "T1, data side, 120 mm across. False colour encodes period; hatching marks baseline textures.")
    Image.fromarray(rgb).save(path, pnginfo=info)


def _design_markdown(field, geometry, count):
    lines = [
        "# DVD 直接合成测试盘 T1",
        "",
        f"LBA 0 到 {count - 1:,}，共 {count:,} 个扇区。"
        f"数据面半径从 {geometry.polar(0)[0]:.6f} 到 {geometry.polar(count * SECTOR_BITS)[0]:.6f} mm。",
        "",
        "预览按数据面绘制，12 点朝上。颜色标记目标周期，左半环斜纹标记纹理库对照，"
        "右半环为直接合成。灰色是中性填充，浅色箭头是 RND。",
        "",
        "下表各行的 δ 是供估算一阶颜色的观测参数。"
        "按 λ = δ × Λ × 133.3 nm 估算，实拍的 δ 取决于方位、光源和机位。",
        "",
        "| 区域 | 半径（mm） | Λ（cb） | δ | λ（nm） | 一阶颜色估算 | 对照 / 用途 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    colour_names = ("蓝", "绿", "绿", "橙红", "红")
    for i, ((lo, hi, period, delta), colour, baseline) in enumerate(zip(CONTROLS, colour_names, field.baselines), 1):
        wl = delta * period * BIT_NM
        lines.append(f"| 对照 {i} | {lo:.2f}–{hi:.2f} | {period:g} | {delta:.2f} | {wl:.1f} | {colour} | "
                     f"`{baseline[4]}`，库记录 {baseline[0]:.4f} cb、逐帧幅度 {baseline[2]:.3f} |")
    lo, hi = CHIRP
    lines.append(f"| 啁啾 | {lo:.2f}–{hi:.2f} | 7→15 | {CHIRP_DELTA:.2f} | "
                 f"{CHIRP_DELTA * 7 * BIT_NM:.1f}→{CHIRP_DELTA * 15 * BIT_NM:.1f} | 紫外→红 | "
                 "从 12 点缺口顺时针连续扫频 |")
    lo, hi = DIVERSITY
    lines.extend([
        f"| 相位分集 | {lo:.2f}–{hi:.2f} | {DIVERSITY_PERIOD:g} | {DIVERSITY_DELTA:.2f} | "
        f"{DIVERSITY_DELTA * DIVERSITY_PERIOD * BIT_NM:.1f} | 绿 | 东北连续，东南 10 µm，西南 20 µm，西北 40 µm |",
        f"| 12 点箭头 | 43.50–{EDGE_MM:.2f} | — | — | — | — | `RND`，尖端贴写入外缘 |",
        "| 其余区域 | — | — | — | — | — | 中性填充，freq=0 |",
        "",
        "对照用目标周期前后 0.16 cb 内逐帧幅度最高的库纹理。两半使用同一标称目标周期，"
        "库纹理的实测模型周期见表。径向环间距 0.55 mm，方位缺口在环内缘至少 0.50 mm。",
        "",
        f"分集按绝对通道位位置划分等长区间，随机种子为 {SEED}。"
        "相位在每个槽首取样。13 字节槽长约 27.73 µm，"
        "10 和 20 µm 的区间边界可能落在槽内，文件只能把分集落实到槽首。"
        "在长槽上这两档均近似逐槽独立，短尾槽仍按实际区间取样。",
        "",
        f"几何取 {geometry.geo_path.as_posix()}，"
        + (f"修正取 {geometry.correction_path.as_posix()}，" if geometry.correction_path else "不用修正，")
        + (f"照片 L 为 {geometry.photo_l['L_mm']:.9f} mm。" if geometry.photo_l["written"]
           else f"不用照片 L（{geometry.photo_l['reason']}）。"),
        "",
    ])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geo", type=Path, default=F4_GEO)
    parser.add_argument("--correction", type=Path)
    parser.add_argument("--no-correction", action="store_true",
                        help="use the geometry fit alone, as the RITEKF1 F4 discs were built")
    parser.add_argument("--allow-no-photo-l", action="store_true",
                        help="accept a geometry run without a photo L decision")
    parser.add_argument("--baseline", type=Path, default=BASELINE_FILE)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    parser.add_argument("--v0", action="store_true", help="write the layout smoke-test target")
    args = parser.parse_args(argv)
    correction = None if args.no_correction else (
        args.correction or (args.geo if args.geo.is_dir() else args.geo.parent) / "correction.json")
    geometry = Geometry.load(args.geo, correction)
    if not geometry.photo_l["written"] and not args.allow_no_photo_l:
        parser.error(f"photo L was not applied: {geometry.photo_l['reason']}")
    field = T1(args.baseline, v0=args.v0)
    count = _sector_count(geometry)
    name = "target-T1-v0.npz" if args.v0 else "target-T1.npz"
    path = write_target(args.out / name, geometry, field, lba0=0, count=count,
                        textures=field.textures, design=field.metadata(), seed=SEED)
    if not args.v0:
        _preview(args.out / "target-T1.png", field, geometry.polar(0)[0])
        (args.out / "DESIGN.md").write_text(_design_markdown(field, geometry, count), encoding="utf-8")
    print(f"{path} ({count:,} sectors)")


if __name__ == "__main__":
    main()
