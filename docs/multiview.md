# DVD 多视角光栅 / DVD multiview gratings

同一画面位置可以混合多种光栅周期，让不同机位看到不同的渲染。求解器使用 T6/T7 的 25° 点光源模型，以约 33.325 µm 的网格求解每个像素的面积配比。`white` 用白色窗口和暖色参考，`colour` 跟随每个渲染像素的色度，`free` 只拟合亮度。输出的 XYZ 是模型预测。

The solver accepts one 16-bit sRGB RGBA PNG per orbit angle, in increasing angle order. Python callers can pass `uint16` or normalized floating-point RGBA arrays to `discprobe.synth.multiview.solve`. Transparent pixels use the same black component as the historical grating layers. The data-side coordinates are relative to the disc centre, with x right and y up. Place the picture inside the model's 25.9–51.3 mm radial range. The picture sector extends 40° to each side of its centre bearing.

## 求解与验收 / Solve and verify

```powershell
python -m discprobe synth-multiview view_00.png view_01.png view_02.png --orbit -2.193 0.426 3.833 --centre-mm 0 38.6 --size-mm 20 24 --mode white --output view-layer.npz
python -m discprobe synth-multiview-target --layers view-layer.npz --geo results/geo-run --correction results/geo-run/correction.json --output multiview-target.npz --preview multiview-target.png
python -m discprobe synth-image --target multiview-target.npz --dict dict-v1.npz --geo results/geo-run --correction results/geo-run/correction.json --output multiview.iso
python -m discprobe.synth.verify multiview.iso multiview-target.npz --blocks 32
```

- `--poses` 接受 `orbit` 和可选的 `pose_delta`。省略后者时，在随包的 T6 机位表内插值。表外机位需要明确提供 `pose_delta`，其取值须位于 0.17 和 0.76 两个保护姿态之间。`--fade-views` 接受每个机位一个 0–1 亮度倍率，省略时沿用 T6 的前几帧渐暗。
- `--surface-depth-mm` 把指定深度移到盘面，深度按最终画面的尺寸换算成毫米，以渲染中零视差的那层为 0。后方填正数，前方填负数。优先看清脸就选脸的深度，要兼顾前后就试中间层。平移后若任一视角裁掉超过 1% 的可见面积，请在渲染图两侧加透明留白，适当放宽 `--crop`，并按比例增大画面宽度以维持原有比例尺。
- `--patch X Y` 只解画面相对坐标处的 4×4 mm。输出仍使用原画布，块外为无图层。亮度归一化使用块内样本，所以补丁结果用于对拍和检查局部，整幅画面请一次求解。`--render-params` 可读旧渲染配置中的裁切、渐暗和画布尺寸。`--workers` 控制跨像素并行，默认 1。
- NPZ 沿用 T9 的 `names`、`periods_cb`、`background` 和 `<name>__canvas`、`<name>__idx`、`<name>__w`、`<name>__rot`。`canvas` 为 `[左边界, 上边界, 像素尺寸, 宽像素数, 高像素数]`，`idx=-1` 为空槽，索引 `len(periods_cb)` 为 D363 黑。`ach` 为高 × 宽 × 输入机位数 × XYZ。报告默认写在 `<output-stem>.report.json`，`lum_abs_err_rel` 是目标亮度达到上限 5% 的样本中，平均绝对亮度误差除以亮度上限。
- `--rotate-cw` 把写盘时绕盘心的顺时针角度写入图层。目标可以从多个颜色光栅池相同的 NPZ 读取图层，后面的有内容像素覆盖前面的。同一目标还可用 `--mixes mixes.json --background cap015 --control-arcs d363 cap020 cap015 flat` 加暗背景及 6 点对照弧。新目标使用 12 点随机数据箭头及 7:30 盘号留白。T5/T7/T8/T9 的历史目标沿用各自的光栅箭头。
- `synth-image` 使用相同的 DVD 几何及角度修正。`--allow-no-photo-l` 适用于离线软件测试。`--lba0`、`--count` 可限制目标的 ECC 对齐范围。只需串流计划时给 `synth-image` 加 `--stream`。独立 `synth.verify` 读取生成的 ISO 和同一份目标。

`--surface-depth-mm` uses the render's zero-parallax plane as 0 and measures depth in millimetres at the final picture scale. Enter positive depths behind that plane and negative depths in front. Choose the depth of the detail you want sharpest, or start near the middle of the subject to distribute blur. Supply the actual render camera angles in `--orbit` or `--poses`, with positive angles for cameras to the right. If a view loses more than 1% of its alpha-weighted area after crop and bottom fade, pad both sides with transparency, widen the crop if used, and increase the picture width proportionally to preserve the scale.

如果只有渲染图，可以量同一点横跨两个视角的水平位移，按画面宽度换算成毫米，再除以两幅图相机角度的正切之差。例如从 −5° 到 +5°，某点向右移了 0.7 mm，就填 `--surface-depth-mm 4`。

With only the renders, measure how far the same point moves to the right between two camera angles, convert the distance to millimetres at the picture scale, and divide by the difference between the tangents of the two angles. A point moving 0.7 mm right from −5° to +5° gives `--surface-depth-mm 4`.

## 模型数据 / Model data

The bundled `discprobe/synth/multiview_calibration.npz` contains `periods_cb`, `delta`, `xyz`, `paper_white`, and `xyz_to_srgb`. It is the subset needed for the historical T3/T6/T7 optical response. `--calibration` accepts a replacement with the same schema. The final `xyz` row is the zero-response D363 component. The columns are XYZ at each `delta`, before angular attenuation and lamp-distance scaling. The T6 `ORBIT` and `POSE_DELTA` constants come from the `orbit` and `pose_delta` arrays in `F:/dp-dev-tmp/track-mix-f/blender/t6_d5.json`.

| Source | Data used |
| --- | --- |
| `D:/disc-probe-scratch/flip-pairs/delta-lookup.npz` | `delta`, `paper_white` |
| `F:/dp-archive/texlib/latest/colour_table.npz` | `xyz_to_srgb` only |
| `F:/dp-dev-tmp/colour-table-fitted/fitted_operator.npy` | Fitted first-order XYZ array, with frequency step 0.0005 µm⁻¹ from `flip-pairs/wave.py` |
| `discprobe/synth/dict-v1.npz` (shipped) | `seg13_freq`, `seg13_amp`; also the segment dictionary used by `synth-image` and 3D text export |
| `discprobe/synth/mixes.json` (shipped) | Optional dark mix and control recipes computed by `track-mix/dark_mix.py`. Pass its path or provide a JSON with the same `mixes` and `textures` structure. |

To reconstruct the compact response, take 64 geometrically spaced periods from 6 to 22 channel bits. For each period `p`, find the nearest `seg13_freq` to `1/p` and take the median of that row in `seg13_amp`. Linearly interpolate the fitted operator at frequency `1/(p*0.1333)` in µm⁻¹, reshape its response into XYZ triplets and multiply by `0.087 * median_amplitude**2`. Place those triplets in the delta table starting at index 40 and leave the other samples zero. Append one zero row for D363. The calibration and render sources stay in their original locations and are independently configurable.
## 设计页立体字 / 3D text in the editor

在 DVD 设计页打开 **PRO-Experimental · 立体字**，添加图层。在可用视角图上摆放文字，调深度、视差和各视角亮度，再点 **求解预览**。预测图和目标图共用 16 个机位。视角数以模型中单一光栅的峰值亮度 0.005 为门槛，并给 12 点对准箭头和盘面编号留位置。

生成镜像走现有的预览、作品库和刻录页。先完成 DVD 照片标定。段字典 `dict-v1.npz` 和暗混铺配方 `mixes.json` 随程序附带（`discprobe/synth/`）；要换用别的版本，放在工作区的 `presets/synth/` 下，或用 `DISCPROBE_SYNTH_DICTIONARY`、`DISCPROBE_SYNTH_MIXES` 指定，优先级依次是环境变量、工作区、随附文件。多层立体字按图层顺序输出。生成这类镜像时请隐藏其他图层，清除填充和随盘文件。

Open **PRO-Experimental · 3D text** in the DVD editor. Place the full frame in the usable area, then solve and compare the 16 views. Image generation uses the selected DVD's photo calibration and a local segment dictionary. The optional dark background uses a local mix recipe. The preview and works library use the existing ISO workflow.
