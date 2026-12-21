# disc-stamp 任务报告

分支 `feat/disc-stamp`，基点 `6c73b8c`。验收使用只读 ISO、合成夹具、模拟设备和流类。真实刻录、擦除、光驱接触、灯下可读性均未测。

## 提交

- `468c983` 支持通用只读 ISO 补丁流。Python `Overlay` 和 Windows `IdentityStream` 都按段末偏移二分查找。`DPPATCH3` 校验段顺序、重叠、长度及镜像尾部。Windows 保留 8192 字节单份和 `DPIDPAT2` 四份身份包的读取行为。Python 遇到旧单份身份时发送原始 8192 字节包。
- `b20dff9` 接入 DVD 盘号。`burn --stamp-number --disc-number 5-16` 生成盘号补丁，随刻录流应用。支持 `--stamp-clock`、`--stamp-radius-mm` 和 `--stamp-height-mm`。`stamp-preview` 在数据面预览上叠印盘号并输出 PNG。默认关闭，CD 拒绝通用补丁，已有身份记录路径按原约定工作。
- 盘号使用 PCAL-C 第二轮 `A37062` 底板及八种亮纹理，亮纹理按 20 µm 格确定性选取。复用 `imagedisc` 的坐标变换、记录域纹理相位和扰码。`.image.json` 里的 `u` 已经包含生成时应用的照片 L，盘号直接使用它。补丁段只包含底板内的字节。
- 刻录前输出实际半径、钟点、覆盖扇区数及预览位置。刻录日志记录盘号、位置、段数、字节数和盘号 `DPPATCH3` 包的 SHA-256。回读用写入时的视图，并从盘号区补抽最多 8 个块。`reread` 用日志重建视图并核对盘号补丁哈希。

## 只读演示

分别对卡中的两个真实 ISO 执行 `python -X utf8 -m discprobe stamp-preview --iso <ISO> --number 5-16 --output <PNG>`。只保存 PNG。两张 ISO 的 `u`、`v`、`bit_nm` 及角度修正相同，因此盘号补丁也相同。

| ISO | 扇区 | 段 | 补丁字节 | 预览 |
| --- | ---: | ---: | ---: | --- |
| `SYNTH-T1-RITEK.iso` | 15,289 | 5,734 | 20,649,264 | [SYNTH-T1 预览](D:/dp-dev/tmp/disc-stamp/SYNTH-T1-RITEK-stamp.png) |
| `TRACKMIX-F4.iso` | 15,289 | 5,734 | 20,649,264 | [F4 预览](D:/dp-dev/tmp/disc-stamp/TRACKMIX-F4-stamp.png) |

两者补丁包 SHA-256 均为 `c0fc52bd7cb815656f2d9c2b7ec0733cf4bca42fdf8e1f64508ce47b55ea1744`。SYNTH-T1 没有随附 `.preview.png`，预览以空盘为底，作品和对准箭头未显示。F4 的底板压到 6 点图案的外端。按 F4 的 5 µm 标签阵列，底板覆盖的 1,550,400 格中有 194,818 格是图案标签，约 12.6%。其中有 175,416 格已经落在卡写的 `r 50.5–54.0 mm` 带内。重叠最外到 `r 51.37 mm`，12 点箭头在原位可见。

## 通道检查

用 [gate_stamp.py](D:/dp-dev/tmp/disc-stamp/gate_stamp.py) 从补丁视图读出与盘号相交的全部 ECC 块。执行 `python -X utf8 -u D:/dp-dev/tmp/disc-stamp/gate_stamp.py <SYNTH-T1 ISO> <F4 ISO>`。沿用 `gate_iso.py` 的四种编码初始状态和三个判据，F512 < 1.5%、八扇区 lean ≤ 0.15、帧末 |DSV| ≤ 100。原脚本保持原样。[通道检查日志](D:/dp-dev/tmp/disc-stamp/gate-stamp.log)

| ISO | ECC 块 | 最差 F512 | 最差八扇区 lean | 最大帧末 \|DSV\| | 不通过 | \|DSV\| > 80 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SYNTH-T1 | 6,037 | 0.01748% | 0.002972 | 54 | 0 | 0 |
| F4 | 6,037 | 0.10809% | 0.004676 | 148 | 1 | 2 |

F4 的两处超 80 块是 LBA `1910640` 和 `1913536`，原 ISO 的帧末 |DSV| 分别为 `12` 和 `14`，叠印后升至 `94` 和 `148`。`A37062` 没有低于 `0x58` 的控制字节。

从 `F:/dp-archive/texlib/latest/textures.jsonl` 筛到候选 `A2260AA35152FD8D`，库 ID 为 `DVD-2-R7_6-S20_80-B0000-K96-A11c3f3`。LED 模型的峰值相对亮度 `burn_y=0.165`，最小字节为 `0x0A`。同一通道工具测得纯纹理最大帧末 |DSV| 为 `10`，纯纹理和八扇区混合两种布局合计最大值为 `20`。仅在临时视图替换底板后，对 F4 的 202 个块抽样，最大值为 `36`，上述两块降至 `8` 和 `10`。候选全覆盖通道检查和实盘亮度未测。审查后（12-01）底板已换成该候选（`discstamp.BACKING`）。全覆盖通道检查：F4 和 SYNTH-T1 各 6,037 块全部通过，最大帧末 |DSV| 分别为 54 和 52，没有超过 80 的块。实盘亮度仍未测。[候选验证脚本](D:/dp-dev/tmp/disc-stamp/candidate.py) · [数据](D:/dp-dev/tmp/disc-stamp/candidate.log)

## 自动化验证

- `python -X utf8 -m pytest -n 2 --basetemp D:/dp-dev/tmp/disc-stamp/pytest-final -o cache_dir=D:/dp-dev/tmp/disc-stamp/pytest-cache` 跑 `tests/test_discstamp.py`、`tests/test_discid.py`、`tests/test_discid_copies.py`、`tests/test_burner.py`、`tests/test_burn_progress.py`、`tests/test_burn_preflight.py`、`tests/test_burn_cancel.py`、`tests/test_afterburn.py`、`tests/test_checkdisc.py`、`tests/test_reshoot_burn.py`、`tests/test_reread.py`、`tests/test_discfiles.py`、`tests/test_photo_l_image.py`、`tests/test_starter.py`。结果 231 通过，1 跳过。工作树缺少 PCAL-C 参考阵列，打包靶图哈希校验已通过。第一次运行的回读后 HTTP 测试出现一次 Windows `10053`，后续通过。[Python 日志](D:/dp-dev/tmp/disc-stamp/pytest-final.log)
- 旧包和新包长度同为 8192 字节时，原始身份偏移和通用偏移仍可区分。此边界调整后，`python -X utf8 -m pytest -n 2 -rs` 复跑 `test_discstamp.py`、`test_discid.py`、`test_discid_copies.py`，46 通过。PowerShell 只编译提取的 C# 源码，对通用包、两种旧身份包、同长通用包各做 406 次读对拍，含克隆、EOF、跨段和空读。6 个畸形包被拒绝。Linux `growisofs` 的注入进程逐字节核对了 stdin，涉及身份和盘号时也验证了刻后抽样与再次回读。[流测试日志](D:/dp-dev/tmp/disc-stamp/pytest-stream.log)
- 用 `DP_TEST_BROWSER` 指定卡中的 `chrome-headless-shell.exe`，逐文件执行 `node tests/<test_*.mjs>`。64 个文件中 63 个退出码为 0。`test_reshoot_browser.mjs` 的默认夹具生成了 4.70 GB 整盘 ISO，已中止该测试及其写入进程并删除 ISO。这项未完成。在现有补拍目录里只找到小 ISO，缺少可复用的整盘夹具。Security 4625、4740 事件在这轮测试中新增 0 条。[MJS 状态](D:/dp-dev/tmp/disc-stamp/mjs/status.txt) · [Security 检查](D:/dp-dev/tmp/disc-stamp/mjs/security.txt)
- D 盘启动前空余 10.91 GB，最终相关 Python 测试前大于 10 GB。补拍测试中止时测得 5.74 GB，清理该夹具及其他验收镜像后空余 10.82 GB。

## 待审查

- 默认中心取 `r 52.25 mm`。`2.8 mm` 字高加上下各 `0.5 mm` 留边，底板径向中线已需 `3.8 mm`。卡给出的 `50.5–54.0 mm` 宽 `3.5 mm`，无法同时容纳这些尺寸。实现保留字高和留边，`5-16` 的实际底板范围为 `50.35–54.39 mm`，其中外缘为矩形外角。需确定后续是调整半径带、字高还是留边。
- F4 同时存在底板压图和通道峰值超限。刻这张设计前，需要选空白位置，并由审查者确定底板纹理。生成器预留盘号区和设计规范约定 6 点留空，可另开任务处理。
