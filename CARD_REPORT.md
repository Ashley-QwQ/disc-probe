# PCAL 照片读取器第二阶段

分支 `fix/pcal-fable-p2`，基点 `09cec79`。

## 提交

- `14870e4` 加入焦距初猜和八点角度平均模板，通过 `DISCPROBE_PCAL_CANDIDATE=1` 启用。任一候选规则单独开启，读数版本也报 `v1-candidate`。
- 同一提交在照片记录、任务结果与照片列表中加了 `geometry_locked` 和 `reject_stage`。现有 `status` 继续决定读数是否可用。照片证据哈希按原 v1 记录内容计算，旧记录继续按其原始字节计算。API 1.10 将两项诊断列为可选字段。中英文重拍提示复用原有页面元素。

## 对照

逐张表的单元格依次是 `status`、L（mm）、圆环 RMS（mm）、`reject_stage`。CD 的 L 同时列出帧数。缺少数值用 —，读通时拒绝阶段为 `null`。统计只使用各栏读通的照片，标准差按样本计算。帧长是 `pcal.CD_FRAME_MM = 0.16326408 mm`。

- DVD 读入 11 张 PCAL-C JPEG，圆环用该组 `run/photo.json` 中的数值配成 `design_pn`。CD 读入卡指定目录中的 6 张 JPEG，采用 `design_burn`。两组按 EXIF 方向读图，用 35 mm 等效焦距计算像素焦距。缺少等效焦距时沿用读取器的 26 mm 初值。
- Disc Lab 用 DVD-R 箱、箱种子 1、两张标靶盘、每盘 6 张、`handheld` 和循环种子 0。两盘真值分别为 +0.124102 和 +0.122121 mm。Disc Lab 的拍摄随机数还受进程中的 `hash(disc_id)` 影响。Fable 报告没有列出这个值，原始仿真照片也未找到。这里重跑同一设置，所得机位是另一批样本。保留的机位、随机盐和 JPEG SHA-256 可核对本次结果。
- 五栏均调用整个 `read_photo`，包括最终门限。实拍的基点和默认版分别独立执行。候选栏在同一照片内复用输入完全相同的初始几何和圆环拟合，展开、扫描、投票和判定仍由该栏读图器执行。

| 来源 | 读取规则 | 读通 | 圆环锁定 | L 极差 mm | L 样本标准差 mm | 仿真平均绝对误差 mm | 仿真最大绝对误差 mm |
|---|---|---:|---:|---:|---:|---:|---:|
| PCAL-C 实拍 DVD | v1 | 6/11 | 7/11 | 0.335 | 0.126 | — | — |
| PCAL-C 实拍 DVD | 只改符号 | 6/11 | 7/11 | 0.143 | 0.054 | — | — |
| PCAL-C 实拍 DVD | 符号 + B1 | 5/11 | 8/11 | 0.088 | 0.034 | — | — |
| PCAL-C 实拍 DVD | 符号 + B1 + 抗混叠 | 5/11 | 8/11 | 0.105 | 0.042 | — | — |
| PCAL-C 实拍 DVD | 全部候选 | 5/11 | 8/11 | 0.086 | 0.037 | — | — |
| 实拍 CD | v1 | 2/6 | 3/6 | 0.156 | 0.110 | — | — |
| 实拍 CD | 只改符号 | 2/6 | 3/6 | 0.166 | 0.117 | — | — |
| 实拍 CD | 符号 + B1 | 4/6 | 5/6 | 0.296 | 0.122 | — | — |
| 实拍 CD | 符号 + B1 + 抗混叠 | 3/6 | 5/6 | 0.215 | 0.108 | — | — |
| 实拍 CD | 全部候选 | 3/6 | 5/6 | 0.215 | 0.108 | — | — |
| Disc Lab 仿真 | v1 | 5/12 | 5/12 | 0.261 | 0.095 | 0.086 | 0.160 |
| Disc Lab 仿真 | 只改符号 | 5/12 | 5/12 | 0.052 | 0.021 | 0.015 | 0.049 |
| Disc Lab 仿真 | 符号 + B1 | 11/12 | 12/12 | 0.077 | 0.021 | 0.024 | 0.047 |
| Disc Lab 仿真 | 符号 + B1 + 抗混叠 | 11/12 | 12/12 | 0.078 | 0.020 | 0.014 | 0.045 |
| Disc Lab 仿真 | 全部候选 | 11/12 | 12/12 | 0.078 | 0.020 | 0.014 | 0.045 |

### PCAL-C 实拍 DVD

| 照片 | v1 | 只改符号 | 符号 + B1 | 符号 + B1 + 抗混叠 | 全部候选 |
|---|---|---|---|---|---|
| IMG_7909 | `ok` / 0.211 / 0.103 / `null` | `ok` / 0.174 / 0.103 / `null` | `ok` / 0.174 / 0.103 / `null` | `ok` / 0.210 / 0.103 / `null` | `ok` / 0.191 / 0.103 / `null` |
| IMG_7910 | `too_few_votes` / — / 0.166 / `geometry` | `too_few_votes` / — / 0.166 / `geometry` | `too_few_votes` / — / 0.148 / `geometry` | `too_few_votes` / — / 0.148 / `geometry` | `too_few_votes` / — / 0.148 / `geometry` |
| IMG_7911 | `ok` / 0.126 / 0.040 / `null` | `ok` / 0.108 / 0.040 / `null` | `ok` / 0.135 / 0.045 / `null` | `ok` / 0.179 / 0.045 / `null` | `ok` / 0.179 / 0.045 / `null` |
| IMG_7912 | `ok` / 0.318 / 0.049 / `null` | `ok` / 0.127 / 0.049 / `null` | `ok` / 0.130 / 0.049 / `null` | `ok` / 0.137 / 0.049 / `null` | `ok` / 0.137 / 0.049 / `null` |
| IMG_7913 | `too_few_votes` / — / 0.167 / `geometry` | `too_few_votes` / — / 0.167 / `geometry` | `too_few_votes` / — / 0.167 / `geometry` | `too_few_votes` / — / 0.167 / `geometry` | `too_few_votes` / — / 0.167 / `geometry` |
| IMG_7914 | `ok` / 0.270 / 0.036 / `null` | `ok` / 0.252 / 0.036 / `null` | `poor_angle_coverage` / 0.127 / 0.035 / `visibility` | `poor_angle_coverage` / 0.156 / 0.035 / `visibility` | `poor_angle_coverage` / 0.156 / 0.035 / `visibility` |
| IMG_7915 | `too_few_votes` / — / 0.165 / `geometry` | `too_few_votes` / — / 0.165 / `geometry` | `poor_angle_coverage` / 0.083 / 0.045 / `visibility` | `poor_angle_coverage` / 0.103 / 0.045 / `visibility` | `poor_angle_coverage` / 0.103 / 0.045 / `visibility` |
| IMG_7916 | `too_few_votes` / — / 0.166 / `geometry` | `too_few_votes` / — / 0.166 / `geometry` | `too_few_votes` / — / 0.166 / `geometry` | `too_few_votes` / — / 0.166 / `geometry` | `too_few_votes` / — / 0.166 / `geometry` |
| IMG_7917 | `ok` / -0.017 / 0.062 / `null` | `ok` / 0.154 / 0.062 / `null` | `ok` / 0.163 / 0.057 / `null` | `ok` / 0.186 / 0.057 / `null` | `ok` / 0.186 / 0.057 / `null` |
| IMG_7918 | `poor_angle_coverage` / 0.203 / 0.102 / `visibility` | `poor_angle_coverage` / 0.276 / 0.102 / `visibility` | `poor_angle_coverage` / 0.276 / 0.102 / `visibility` | `poor_angle_coverage` / 0.419 / 0.102 / `visibility` | `poor_angle_coverage` / 0.419 / 0.102 / `visibility` |
| IMG_7919 | `ok` / 0.072 / 0.042 / `null` | `ok` / 0.111 / 0.042 / `null` | `ok` / 0.086 / 0.044 / `null` | `ok` / 0.105 / 0.044 / `null` | `ok` / 0.105 / 0.044 / `null` |

### 实拍 CD

| 照片 | v1 | 只改符号 | 符号 + B1 | 符号 + B1 + 抗混叠 | 全部候选 |
|---|---|---|---|---|---|
| 5b069a20 | `too_few_votes` / — / 0.162 / `geometry` | `too_few_votes` / — / 0.162 / `geometry` | `too_few_votes` / — / 0.160 / `geometry` | `too_few_votes` / — / 0.160 / `geometry` | `too_few_votes` / — / 0.160 / `geometry` |
| 605f2ac0 | `no_rim` / — / — / `geometry` | `no_rim` / — / — / `geometry` | `ok` / 33.352（204.28 帧） / 0.118 / `null` | `ok` / 33.400（204.58 帧） / 0.118 / `null` | `ok` / 33.400（204.58 帧） / 0.118 / `null` |
| 6a31c6bf | `poor_radius_coverage` / 33.298（203.95 帧） / 0.117 / `visibility` | `poor_radius_coverage` / 33.297（203.94 帧） / 0.117 / `visibility` | `poor_radius_coverage` / 33.297（203.94 帧） / 0.117 / `visibility` | `poor_radius_coverage` / 33.306（204.00 帧） / 0.117 / `visibility` | `poor_radius_coverage` / 33.306（204.00 帧） / 0.117 / `visibility` |
| 8ce39f04 | `ok` / 33.281（203.84 帧） / 0.128 / `null` | `ok` / 33.312（204.04 帧） / 0.128 / `null` | `ok` / 33.312（204.04 帧） / 0.128 / `null` | `ok` / 33.271（203.79 帧） / 0.128 / `null` | `ok` / 33.271（203.79 帧） / 0.128 / `null` |
| cb26b419 | `no_rim` / — / — / `geometry` | `no_rim` / — / — / `geometry` | `ok` / 33.182（203.24 帧） / 0.128 / `null` | `unstable_L` / 33.767（206.82 帧） / 0.126 / `consistency` | `unstable_L` / 33.767（206.82 帧） / 0.126 / `consistency` |
| d3f4066d | `ok` / 33.436（204.80 帧） / 0.113 / `null` | `ok` / 33.478（205.05 帧） / 0.113 / `null` | `ok` / 33.478（205.05 帧） / 0.113 / `null` | `ok` / 33.486（205.10 帧） / 0.113 / `null` | `ok` / 33.486（205.10 帧） / 0.113 / `null` |

### Disc Lab 仿真

| 照片 | v1 | 只改符号 | 符号 + B1 | 符号 + B1 + 抗混叠 | 全部候选 |
|---|---|---|---|---|---|
| LAB-A_1-02-IMG_00000 | `rings_not_found` / 0.854 / 0.160 / `geometry` | `too_few_votes` / — / 0.160 / `geometry` | `ok` / 0.109 / 0.042 / `null` | `ok` / 0.125 / 0.042 / `null` | `ok` / 0.125 / 0.042 / `null` |
| LAB-A_1-02-IMG_00001 | `ok` / 0.225 / 0.044 / `null` | `ok` / 0.118 / 0.044 / `null` | `ok` / 0.153 / 0.046 / `null` | `ok` / 0.169 / 0.046 / `null` | `ok` / 0.169 / 0.046 / `null` |
| LAB-A_1-02-IMG_00002 | `too_few_votes` / — / 0.159 / `geometry` | `too_few_votes` / — / 0.159 / `geometry` | `ok` / 0.100 / 0.040 / `null` | `ok` / 0.132 / 0.040 / `null` | `ok` / 0.132 / 0.040 / `null` |
| LAB-A_1-02-IMG_00003 | `ok` / -0.036 / 0.022 / `null` | `ok` / 0.109 / 0.022 / `null` | `ok` / 0.106 / 0.024 / `null` | `ok` / 0.131 / 0.024 / `null` | `ok` / 0.131 / 0.024 / `null` |
| LAB-A_1-02-IMG_00004 | `ok` / 0.092 / 0.040 / `null` | `ok` / 0.128 / 0.040 / `null` | `ok` / 0.110 / 0.041 / `null` | `ok` / 0.136 / 0.041 / `null` | `ok` / 0.136 / 0.041 / `null` |
| LAB-A_1-02-IMG_00005 | `ok` / 0.047 / 0.048 / `null` | `ok` / 0.076 / 0.048 / `null` | `ok` / 0.083 / 0.045 / `null` | `ok` / 0.111 / 0.045 / `null` | `ok` / 0.111 / 0.045 / `null` |
| LAB-A_1-03-IMG_00100 | `no_rim` / — / — / `geometry` | `no_rim` / — / — / `geometry` | `ok` / 0.096 / 0.059 / `null` | `ok` / 0.114 / 0.059 / `null` | `ok` / 0.114 / 0.059 / `null` |
| LAB-A_1-03-IMG_00101 | `too_few_votes` / — / 0.156 / `geometry` | `too_few_votes` / — / 0.156 / `geometry` | `ok` / 0.105 / 0.033 / `null` | `ok` / 0.129 / 0.033 / `null` | `ok` / 0.129 / 0.033 / `null` |
| LAB-A_1-03-IMG_00102 | `ok` / 0.064 / 0.045 / `null` | `ok` / 0.121 / 0.045 / `null` | `ok` / 0.122 / 0.043 / `null` | `ok` / 0.141 / 0.043 / `null` | `ok` / 0.141 / 0.043 / `null` |
| LAB-A_1-03-IMG_00103 | `too_few_votes` / — / 0.155 / `geometry` | `too_few_votes` / — / 0.155 / `geometry` | `ok` / 0.090 / 0.042 / `null` | `ok` / 0.119 / 0.042 / `null` | `ok` / 0.119 / 0.042 / `null` |
| LAB-A_1-03-IMG_00104 | `too_few_votes` / — / 0.165 / `geometry` | `too_few_votes` / — / 0.165 / `geometry` | `ok` / 0.076 / 0.036 / `null` | `ok` / 0.091 / 0.036 / `null` | `ok` / 0.091 / 0.036 / `null` |
| LAB-A_1-03-IMG_00105 | `too_few_votes` / — / 0.149 / `geometry` | `too_few_votes` / — / 0.149 / `geometry` | `poor_angle_coverage` / 0.113 / 0.036 / `visibility` | `poor_angle_coverage` / 0.157 / 0.036 / `visibility` | `poor_angle_coverage` / 0.157 / 0.036 / `visibility` |

## 读数判断

- PCAL-C DVD 只改符号时读通仍为 6/11。L 极差由 0.335 降至 0.143 mm，标准差由 0.126 降至 0.054 mm。原先四张 `too_few_votes` 的照片都归到 `geometry`。B1 多锁定了 `IMG_7915` 的圆环，该照片仍缺少角度覆盖。`IMG_7914` 从读通变为缺少角度覆盖。DVD 候选栏的散布包含样本变化，不能单用散布判断改进。
- 实拍 CD 默认读通 2/6。加 B1 后多读通 `605f2ac0` 和 `cb26b419`，共 4/6。加抗混叠后，`cb26b419` 在角度扇区留一检查中的 L 变化过大，状态变为 `unstable_L`，读通变为 3/6。五栏中读通的 L 均落在约 +203.24 至 +205.10 帧。`6a31c6bf` 的读数接近，但因径向覆盖不足而被拒。
- 仿真只改符号时读通仍为 5/12。加 B1 后圆环锁定由 5/12 增至 12/12，读通增至 11/12。`IMG_00105` 的圆环已锁定，条纹角度覆盖仍不足。在同样 11 张读通照片上，加抗混叠使平均绝对误差由 0.024 降至 0.014 mm。
- 另用 `template_bias.py` 做了 28 组合成 PN 极坐标纹理。种子为 20261130，L 从 −21.03 到 +7.77 mm，七个取值各配四个转角。用 32 点面积平均生成偏移后的图案，再走三轮投票与拟合。候选符号下，点模板的平均 L 偏差为 −0.0216 mm，八点模板为 −0.0014 mm。

## 转默认建议

- 优先单独审定符号修正。角度补偿的符号有推导和合成真值支持，PCAL-C 的 L 极差缩小约 57%，两组实拍的读通数都保持。CD 只有两张可作同组比较，极差略增，尚未达到 Fable 建议的两组实体盘都缩小至少 30% 的条件。
- B1 继续候选。它救回两张 CD，也让本轮仿真全部锁圈。PCAL-C 的读通少了一张，需要更多不同机位的实拍来检验初猜选择。
- 抗混叠继续候选。合成数据的偏差下降，仿真 11 张的平均绝对误差也下降，CD 少读通一张。实拍还缺少只叠加抗混叠而不改变几何的对照。
- 圆环功率下限和投票覆盖掩码继续候选。只测了两条一起加上的一栏，读通和锁定数量与上一栏相同。

## 验收记录

- 在 `C:/dp-rel/tmp/pcal-fable-p2/` 运行 `python -X utf8 -B compare.py --modes base`，从 `git show 09cec79:discprobe/pcal.py` 装载基点读取器。再运行 `compare.py --modes v1 sign focal antialias all`。默认栏与基点栏都清除了候选环境变量。
- 仿真先运行 `python -X utf8 -B -m disclab box --lab <C 盘临时目录>/lab --count 4 --seed 1`，再运行 `python -X utf8 -B -m disclab loop photo --lab <C 盘临时目录>/lab --targets 2 --photos 6 --workers 2`。用 `archive_sim.py` 保存 JPEG、位姿和真值后，运行 `compare.py --groups sim --modes v1 sign focal antialias all`。
- `python -X utf8 -B summarize.py` 对两版未经删减的 `read_photo` JSON 做字节比较，实拍 **17/17 完全相同**。每张的两个 SHA-256、逐张诊断和统计在 `comparison.json`，原始 JSON 在 `readings/`。
- 相关 Python 用 `python -X utf8 -B -m pytest -n 2 -q "--ignore-glob=*b[l]ind*" --basetemp <C 盘临时目录>/pytest`，显式传入 pcal、photo、starter、along_track、webui_catalog 和 GUI 握手相关测试文件。结果为 **216 通过、18 子测试通过、1 跳过**。跳过的是需要原始封存照片的可选 CLI 重放。已存读数和证据哈希的重放通过。
- 按卡指定脚本更新故障排查引用行号。相同的 pytest 参数运行 `tests/test_troubleshoot.py`，**5 通过**。
- 在设置 `DISCPROBE_PCAL_CANDIDATE=1` 的新进程中，两个新开关均开启，`reader_version()` 返回 `v1-candidate`。
- 通过排除禁区的文件列表，用 `node --test --test-concurrency=1` 运行全部 64 个 `test_*.mjs`。Node 汇总 **94 通过、0 失败、0 跳过**。浏览器使用指定的 chrome-headless-shell。测试期间新增 Windows 4625/4740 事件 0 条。

日志、脚本、读图结果和仿真 JPEG 均在 `C:/dp-rel/tmp/pcal-fable-p2/`。仿真循环已清除其 ISO。主机策略拒绝递归删除已确认的临时 `lab` 目录，约 58 MiB 的仿真记录仍保留在 C 盘。
