# synth-layout 交付记录

分支 `research/synth-layout`，基点 `6c73b8c`。

- `5fc3a0b` 新增 `discprobe/synth/layout.py`、`synth-image` 命令及对应测试。
- `7b84b92` 在字典缺少翻转表时，通过共用的 ECMA-267 转换表推导段翻转。测试覆盖了逐字节状态变化和极性累计。

## 布局

- `imagedisc.sector_bits("dvd", 1)` 返回每扇区 38,688 通道位。槽首位置与现有逐字节位置去掉中心偏移后的值逐一相符。按约定逐帧表共有 166 个实槽和两个空槽 `(0,0,6)`、`(11,1,6)`。正文中的 156 与表不符。2,048 个用户字节中有 1 个重同步字节和 2,047 个槽内字节。
- 取最近频率档，在本段通道采样的中点补偿频差，取最近的环形相位档。选零净 DSV，靠码段和填充段的翻转标志衔接帧内相位。纹理覆盖按 `imagedisc.texture_bytes` 的原始扇区和列坐标取值。任意纹理之后的合成槽无法保证原编码状态，T1 扫描确认没有混合这两种槽位的帧。
- 根据目标 NPZ 的 LBA 写 Q，与 DVD 扰码掩码异或。ISO9660 实际占 5 个扇区，LBA 16–20，预留区不参与 Q 计算。读回时核对卷描述符，并重算抽样扇区的 Q。ISO 在自查通过后发布。
- 几何取 `geo-H-20261122-200332`，使用同目录 `correction.json`，沿用 `image` 的照片 L 决策与 `shifted_u`。照片 L 为 −0.654600410 mm，位长 133.3 nm，应用后 `u=179981.2217596479`、`v=5.537415424767275`。目标文件已按该几何采样。

## T1 区域

半径以数据面为准。五个对照环的右半环直接合成，左半环用表中纹理。每种覆盖纹理和合成槽均进入 ISO 自查抽样。目标设计和预览见 `D:/dp-overflow/synth/DESIGN.md`、`D:/dp-overflow/synth/target-T1.png`。

| 区域 | 半径 (mm) | 直接合成周期 (cb) 或纹理 |
| --- | --- | --- |
| 对照 1 | 24.60–25.30 | 7 / `A19EA1E4` |
| 对照 2 | 25.85–26.55 | 9.4 / `8967FB7FCA867D` |
| 对照 3 | 27.10–27.80 | 12 / `B0D880` |
| 对照 4 | 28.35–29.05 | 15 / `858783EAFB5F8E` |
| 对照 5 | 29.60–30.30 | 17.2 / `92851660BEEAA1` |
| 啁啾 | 30.85–32.35 | 7→15，顺时针 |
| 相位分集 | 32.90–34.60 | 9.4，四档为连续 / 10 / 20 / 40 µm |
| 12 点对准箭头 | 43.50–56.30 | `RND`，尖端贴写入外缘 |
| 其余 | 23.99150–56.30016 内 | 中性字典填充 |

对 `target-T1.npz` 全量扫描得到 41,606,419 个合成槽、14,514,977 个纹理槽，后者含 1,429,707 个箭头槽。目标中有 6,027,251 个帧使用合成槽，0 个帧同时含合成与纹理覆盖。

## 正式 ISO

`D:/dp-overflow/synth/iso/SYNTH-T1.iso` 为 4,384,555,008 字节，2,140,896 个扇区，覆盖半径 23.991497–56.300159 mm。SHA-256 为 `2f13b3157c7a6ac1d0eda31e7e21b836570f83ee9e33f046fe62a4894266989a`。

`SYNTH-T1.image.json` 记录几何、修正、照片 L、区域、字典、极性表和自查结果。`SYNTH-T1.iso.verification.json` 按大小和修改时间绑定当前 ISO。双进程生成和自查共 63.12 秒。447 个扇区反扰码后逐字节相符，抽样覆盖合成与全部 6 种覆盖纹理。ISO9660 卷描述符读回通过。

```powershell
$env:DISCPROBE_WORKERS = '2'
$geo = 'D:/dp-dev/integ/results/geo-H-20261122-200332'
python -X utf8 -u -B -m discprobe synth-image `
  --target D:/dp-overflow/synth/target-T1.npz `
  --dict D:/dp-overflow/synth/dict-v1.npz `
  --geo $geo --correction "$geo/correction.json" `
  --output D:/dp-overflow/synth/iso/SYNTH-T1.iso
Get-FileHash -Algorithm SHA256 -LiteralPath D:/dp-overflow/synth/iso/SYNTH-T1.iso
```

本次在各卡合并前运行。构建进程通过 `PYTHONPATH` 从 D 盘临时目录加载 synth-dict 提交 `9ec9332` 的 `ecma267.py`，从 ECMA-267 主转换表推导各段翻转。构建使用的 `dict-v1.npz` 有 2,884 个频率档、64 个相位档，SHA-256 为 `7232fde2e325abc5aed4f218dd7bedb5c115c805b60ce4a97a820dbde5e0afe0`。字典卡写入验收结果后，该路径的 SHA-256 变为 `f7e256972cc39fb7f307fae257be85d8eee41305de995bc61b4ed002d366b9b3`。用当前文件重新计算 310 个扇区，字节差异为 0。过程日志在 `D:/dp-dev/tmp/synth-layout/build-T1.log`。

## 预跑和回归

- 两份 v0 输入 `target-T1-v0.npz`、`dict-v0.npz` 全盘预跑 83.66 秒（2 个进程）；写入 4,384,555,008 字节，334 个扇区逐字节自查通过。预跑 SHA-256 为 `450e57c44e64d8bc13951f856f9b4dbc9a882d70284d2d2829b7386aead3e554`，预跑 ISO 已清理。v0 是稀疏频率和相位档，预跑时没有翻转表。
- 小桩 ISO 为 98,304 字节。并行桩 SHA-256 为 `92ded24124a7ddf8f47d1061316eabe86dd54b0d57465b0aa596b453b40754b5`。43 个扇区逐字节通过，串行和双进程的全部非文件系统字节相同。对 LBA 22 的字节 0 人为翻位可被自查定位。模拟自查失败时保留原镜像。
- `python -X utf8 -m pytest -n 2 --basetemp D:/dp-dev/tmp/synth-layout/pytest-related tests/test_synth_layout.py tests/test_photo_l_image.py tests/test_discfiles.py tests/test_convert_texture_image.py` 通过 85 项，用时 27.35 秒。最后一次布局测试通过 6 项，用时 7.82 秒。
- `tests/test_*.mjs` 共 64 项通过，用时 1,278.21 秒。逐文件使用 `node --test --test-timeout=150000 --test-concurrency=1`，浏览器为本机 `chrome-headless-shell`，禁用 GPU。测试前十分钟及运行期间，Security 事件 4625 和 4740 的计数均为 0。日志在 `D:/dp-dev/tmp/synth-layout/mjs-summary.log`。
- 测试产生的大镜像和数组已逐个清理。命令审查拒绝了批量删除测试临时目录，少量小夹具仍在 D 盘临时目录。

## 已知边界

帧级 DSV 锁未启用。同步码可能让整帧反相，布局不预测 ID、IED、CPR_MAI、EDC、PI 或 PO。物理写入和观察未测。光栅相干幅度、驱动器变体及 Gate 由独立验收卡核对。

STATUS: DONE
