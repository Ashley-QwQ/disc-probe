# synth-target 交付

基点为 `research/dvd-synth` 的 `6c73b8c`。在 `research/synth-target` 上提交 `df457b1`，新增目标场采样、分块 NPZ 写入、T1 生成入口和 7 项针对性测试。

## 生成与产物

在本 worktree 运行。默认从 F4 的 MCC 版使用的几何目录加载 `summary.json`、`correction.json` 和 `photo.json`。照片 L 走 `discprobe image` 共用的 `photo_l` 和 `shifted_u`，应用值为 −0.6546004097357947 mm。修正后 `u=179981.2217596479`，`v=5.537415424767275`，假定位长 133.3 nm。

```powershell
python -X utf8 -m discprobe.synth.testdisc --v0
python -X utf8 -m discprobe.synth.testdisc
```

| 路径 | 大小 / 内容 | SHA-256 |
| --- | --- | --- |
| `D:/dp-overflow/synth/target-T1-v0.npz` | 22,397,672 字节，9.4 cb 窄环和 RND 箭头 | `5927dc808f78119d8c7fc6421735050899bc0e17f0ee1dbd6e033000c23b8225` |
| `D:/dp-overflow/synth/target-T1.npz` | 250,119,810 字节，正式 T1 | `de812460ad93908df2c7871ce19c0bebd61d270548b97a14819fa8403011618e` |
| `D:/dp-overflow/synth/target-T1.png` | 1,200 × 1,200 数据面伪彩预览 | |
| `D:/dp-overflow/synth/DESIGN.md` | 半径、周期、纹理来源、颜色估算和读图说明 | |

两份目标从 LBA 0 开始，共 2,140,896 个扇区，记录外缘 56.300159 mm，按 16 扇区对齐。v0 先行交给布局卡时用未量化的频率作相位累加，正式版使用写入文件的 float32 频率。两份文件的结构和槽位映射一致。

## T1 设计

同一对照环右半用直接合成，左半用纹理覆盖。同环的两半使用相同标称目标周期。对照的实测模型周期来自 `D:/dp-dev/cards/synth-fable/baseline_singles.json`，在目标 ±0.16 cb 内取逐帧幅度最高者。下表的 δ 用于按 λ = δ × Λ × 133.3 nm 估算到达观察方向的一阶颜色。实拍的 δ 随光源、机位和方位变化。

| 区域 | 半径（mm） | Λ（cb） | δ | λ（nm） | 颜色估算 | 纹理 / 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| 对照 1 | 24.60–25.30 | 7 | 0.48 | 447.9 | 蓝 | `A19EA1E4`，7.1127 cb，幅度 0.973 |
| 对照 2 | 25.85–26.55 | 9.4 | 0.41 | 513.7 | 绿 | `8967FB7FCA867D`，9.3354 cb，幅度 0.975 |
| 对照 3 | 27.10–27.80 | 12 | 0.34 | 543.9 | 绿 | `B0D880`，11.9712 cb，幅度 0.917 |
| 对照 4 | 28.35–29.05 | 15 | 0.31 | 619.8 | 橙红 | `858783EAFB5F8E`，14.9367 cb，幅度 0.946 |
| 对照 5 | 29.60–30.30 | 17.2 | 0.28 | 642.0 | 红 | `92851660BEEAA1`，17.2114 cb，幅度 0.853 |
| 啁啾 | 30.85–32.35 | 7→15 | 0.34 | 317.3→679.8 | 紫外→红 | 从 12 点缺口顺时针增加周期 |
| 相位分集 | 32.90–34.60 | 9.4 | 0.41 | 513.7 | 绿 | 从东北象限顺时针为连续、10、20、40 µm |
| 12 点箭头 | 43.50–56.30 | — | — | — | — | `RND`，尖端到设计外缘 |
| 其余区域 | — | — | — | — | — | 中性填充，`freq=0` |

径向环间留 0.55 mm，各方位分界在环内缘留 0.50 mm。RND 箭头沿用仓库的 CARDB 形状并沿半径拉到 56.30 mm，符合盘记录 4-08 的放置范围。

## 验收与限制

- `sector_bits("dvd")[0] = 38,688`。按约定逐帧表排出的 166 个有数据槽含 154 个 13 字节槽、11 个 3 字节尾槽和 1 个 12 字节尾槽。等式「12×13=156」与表矛盾，以逐帧表和 2,047 个可用用户字节对拍，保留两个空位。行 0 的重同步字节单独留出。
- 逐槽读回正式文件的四个数组并检查形状、类型、频率、相位和纹理。41,606,419 个直接合成槽、13,085,270 个库纹理槽、1,429,707 个箭头槽和 299,267,340 个中性填充槽。43,002,734 对连续相位槽的模 1 误差为 0 周，包括间隔中经过同步位、PI 和 PO 的情况。v0 的最大误差为 8.11×10⁻⁶ 周。箭头实际命中槽中心的半径为 43.500286–56.288516 mm，尖端离记录外缘约 0.012 mm。
- 用 `python -u -X utf8 D:/dp-dev/tmp/synth-target/audit.py` 检查上述数字、PNG 完整性及 UTF-8 设计表。日志在 `D:/dp-dev/tmp/synth-target/target-audit.log`。
- 相关 Python 回归 131 项通过，最终提交的目标卡 7 项通过。

```powershell
python -X utf8 -m pytest -n 2 --basetemp D:/dp-dev/tmp/synth-target/pytest tests/test_synth_target.py tests/test_along_track_grid.py tests/test_photo_l_image.py tests/test_cell_size.py tests/test_random_label.py
python -X utf8 -m pytest -n 2 --basetemp D:/dp-dev/tmp/synth-target/pytest-final tests/test_synth_target.py
```

- JavaScript 回归用 `node --test --test-concurrency=1 --test-timeout=240000 --test-reporter=spec` 串行运行 59 个文件，89 项通过。浏览器为 CPU 模式的 `chrome-headless-shell`，外部域名解析已禁用。运行期间系统安全日志没有新增 4625 或 4740 事件。测试日志在 `D:/dp-dev/tmp/synth-target/js-tests.log`。
- 首轮兼容性测试进入了 `test_burn_cancel_browser.mjs` 的 Disc Lab 虚拟刻录步骤，单独复跑的 `test_afterburn_browser.mjs` 在 Disc Lab 通过 24 项检查并触发了虚拟 `burn`。这些操作仅使用虚拟设备。查明测试调用路径后，后续批次排除了 `afterburn`、`burn_cancel`、`reread`、`reshoot` 和 `rw_discs` 的浏览器测试。
- 自动审查以 `blocked by policy` 拒绝清理中断的 Disc Lab 夹具及单独删除 `stop.iso`。保留路径为 `D:/dp-dev/tmp/synth-target/discprobe-burncancel/browser-3SesVT/lab/iso/stop.iso`，逻辑大小为 1 GiB。
- 13 字节槽长约 27.73 µm。分集以槽首落入的绝对长度区间为准，槽内的 10 或 20 µm 跳变无法写入当前格式。两档在长槽上均近似逐槽独立，短尾槽仍分别按相应长度取样。种子固定为 20261129。
- 左右半环的实测模型周期最大相差 0.113 cb。幅度取自库的逐帧模型结果。可选的两圈激光试验未加入，实拍颜色、亮度、颗粒及成盘通道验收未测。

STATUS: DONE
