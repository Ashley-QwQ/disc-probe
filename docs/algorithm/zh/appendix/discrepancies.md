# 附录 C：不一致清单与未确认事项

源码快照 `1828c0e`。返回[算法参考](../algorithm.md) · [English](../../en/appendix/discrepancies.md)

本附录把所有已知不一致集中在一处，正文只引用这里。
- **R**：本次审阅在原文档中发现的问题，以及做了哪些修改。
- **A / B / P / D**：旧文字（文档、注释、提示信息）与固定提交代码之间的差异，按阶段分组。列为差异不等于已复现缺陷；所有行为描述以固定提交的代码为准。
- **U**：源码无法证实的主张。
- **N / T**：本次重写中符号与术语的改动。

<a id="r"></a>

## R. 本次审阅的发现

| 编号 | 原文位置 | 问题 | 依据 | 处理 |
|---|---|---|---|---|
| R1 | §1，中英两版 | 把阶段 1 的观测量写成"物理读取完成时间戳"，与 §3.1 矛盾 | §3.1 及 [spti.py · SptiDevice.execute · L136–167](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/spti.py#L136-L167) [sg.py · SgDevice.execute · L173–221](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/sg.py#L173-L221)：主机侧 `perf_counter_ns`/ioctl 前后打点 | **已改正**为主机侧 SCSI 命令完成时间戳（导读与算法参考 §2.1） |
| R2 | §6.1 与 §13.3 | 缺失的研究素材名称不一致：`target_round2.npy` 与 `target_B+round2.artifacts` | `checkdisc.py` 第 14 行注释引用 `layout_round2.json`，第 31 行 docstring 引用 "target_B + round2.artifacts"；测试第 32–35 行查找 `target_round2.npy` [checkdisc.py · build_design · L11–60](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/checkdisc.py#L11-L60) [tests/test_checkdisc.py · test_packaged_target_hash · L21–35](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/tests/test_checkdisc.py#L21-L35) | **已改正**：三个名称都列出并注明各自出处（算法参考 §5.1、P8） |
| R3 | §13.4 D10 | 把 `numerics.solution_certificate` 引作 L116–L163，起点落在函数中间 | 定义范围为 L113–L162 [numerics.py · solution_certificate · L113–162](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/numerics.py#L113-L162) | **已改正**（D10） |
| R4 | §2 与 §4.1、§11.2 | $r_0$/$u$ 一处叫"地址原点半径"，其他处叫"内半径" | `calscan._report` 保存 `r0_mm_at_bit = u·b`，`dis_equivalent.inner_radius_mm = u·b` [calscan.py · _report · L311–340](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/calscan.py#L311-L340) | 统一为**起点半径 $r_0$**（$n=0$ 处的半径），并注明源码称作 inner radius |
| R5 | §2 符号表 | 与正文不符：$R$（正文 $\rho$）、$K_i$（正文 $k_i$）、$s_H$（未使用；正文为 $s_r$、$s_\tau$）、$c_2,s_2$（正文 $a_2,b_2$）、模板 $P$（正文 $\hat T$）、$(X,Y)$（正文 $x_{px},y_{px}$） | 原文 §3–7 正文公式 | **已改正**符号表；见 N |
| R6 | §6.1、§7.4、§8.2、§12、§14 | 同一符号引用了不同行号：`build_design` L11/L28/L30–60，`fit_votes` L764/L768–779，`verdict` L914/L919–940，`cmd_timing` L683/L684，`CalLayout` L110/L111 | 较宽的范围从 `def` 上方的装饰器或常量开始（如 L764 是 `_basis`，L915 是 `GATE`，L683 是 `@_locked_read`） | 保留：两种范围都包含定义。入口索引（§10）使用定义范围 |
| R7 | §10.4 与 §10.5 | `DISCPROBE_WORKERS` 一行写"DVD/BD 写入器"，另一行写"DVD 图像生成"进程数 | `imagedisc.workers()` 供 `write_iso` 使用，即通用 DVD/BD 写入器 [imagedisc.py · workers · L345–354](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L345-L354) | 合并为一行：原生 DVD/BD 写入器 |
| R8 | §10.1 与 §10.2 | `timing --speed` 的 DVD"unset"与 `speed_kbs` 的 DVD 5540 看似矛盾 | 两者都对：`timing` 没有 DVD 默认值；`geo`/`Ladder` 默认 5540 [geo.py · Ladder.__init__ · L152–155](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L152-L155) | 两行都写明作用范围 |
| R9 | §10 | 9 行参数重复；§10.4 把 CLI 选项标为"源码常量／函数" | — | 合并为 290 行；改为实际类别（[参数表](parameters.md)） |
| R10 | 标题、流程图 | 阶段名混用 Stage I / Stage 1 / Stage two / Stage II | — | 统一为阶段 1A/1B/1C、阶段 2A/2B/2C、合成输出 |
| R11 | 全文 | $L$ 叫沿轨偏移/残差/距离/位移/photo L；修正叫角度修正/图片修正/随半径变化的修正/样条修正 | — | 统一术语（见 T） |
| R12 | 英文版正文 | 数字前缺空格（如 "enforce1.25T"、"at3600"、"found858680"、"at least2"） | — | 已修正 |
| R13 | 中文版表格 | §10 取值/类别列、§12.3 状态说明、§13.3 条目名残留英文 | — | 已翻译；代码标识符与单位缩写保留源码写法 |
| R14 | §11、§13 | 标题层级错误（11.4 下有未编号的 `###`，11.3 下用 `####`）；§13 各表列不统一，照片部分没有编号 | — | 改为编号的 B.x 标题；照片条目编号为 P1–P10 |
| R15 | §6–8 | 公式写成纯文本（`vartheta`、`tau`、`Delta`、`sigma_sign`），而 §3–5、§9 用 LaTeX | — | 全部改为 LaTeX |
| R16 | 英文版 §1.1 | 英文正文使用中文标记【未在源码中确认】 | — | 英文版用 **[Unconfirmed in source]**；中文版保留【未在源码中确认】 |
| R17 | 多处 | 同一事实重复 2–4 次（打包图案差异、v1 符号、CD 原点、7.51 ppm、DVD 照片 L 不进 DIS、CD 校验器网格、360.0°、圆环"6°"注释、未确认的计时主张） | — | 每条只完整写一次，其他位置引用此处或对应算法章节 |
| R18 | 文末 | 结尾的"完成状态"段落描述的是审计过程，不是算法 | — | 删除；审计范围写在[自检记录](self-checks.md)开头 |

**数值结论。** 核心公式全部重新推导，角度单位换算全部重算；原文没有错误的公式或数值。R1 是唯一一处错误的行为描述。详见[自检记录 §S.5](self-checks.md#s5)。

<a id="a"></a>

## A. 计时

| ID | 原表述／命名 | 固定提交的实际行为 | 本文处理 | 源码 |
|---|---|---|---|---|
| A1 | 初始预读诊断参数名为 `turn_us`。 | `cache_test` 在拟合周期之前传入普通读中位耗时；后续 phase/geo 才传入拟合周期。 | 明确两种时间尺度，不能据此声称已复现故障。 | [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L534-L592)<br>[timing.py · TimingProbe._check_read_ahead · L594–640](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L594-L640)<br>[geo.py · Ladder.measure · L326–353](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L326-L353) |
| A2 | `MAX_LOADING_READS` 的注释使用秒。 | 监视器每次未就绪读加一，按次数上限比较。 | 单位为读取次数，不能解释为秒。 | [timing.py · MAX_LOADING_READS · L64–67](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L64-L67)<br>[timing.py · TimingProbe._watch · L210–231](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L210-L231) |
| A3 | 旧手册将三类缓存实验并列描述。 | 只有普通读命中缓存且 FUA 不被接受时才做 flush；CD-DA 还有独立远处读路径。 | 以算法参考 §2.3 的条件分支顺序为准。 | [docs/MANUAL.md · timing cache experiments · L250–266](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/MANUAL.md#L250-L266)<br>[timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L534-L592)<br>[timing.py · TimingProbe._cache_test_audio · L642–691](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L642-L691) |
| A4 | 旧手册仍把整圈展开与归一化螺旋拟合写成后续另写。 | `Ladder.run`、逐级展开与加权拟合已经实现。 | 该手册表述已过时。 | [docs/MANUAL.md · downstream analysis · L250–266](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/MANUAL.md#L250-L266)<br>[geo.py · Ladder.run · L711–783](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L711-L783)<br>[geo.py · Ladder.fit · L368–405](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L368-L405) |

<a id="b"></a>

## B. 几何

| 编号 | 旧文本 / 上下文 | 固定提交的实际行为 | 本文采用的处理 |
|---|---|---|---|
| B1 | 旧解释文档称无候选满足 25° 时，DVD 可以回退到最小不确定度的不安全点。 [docs/AUTO_CALIBRATION_EXPLAINED.md · §4 · L255](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/AUTO_CALIBRATION_EXPLAINED.md#L255) | 所有介质都寻找更近的安全桥，没有安全桥即停止。 [geo.py · Ladder._measure_ladder · L847–853](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L847-L853) | 删除过时 DVD 例外，写出安全桥接。 |
| B2 | 旧解释文档将卡方大于 25 或任何残差大于 90° 写成无条件中止。 [docs/AUTO_CALIBRATION_EXPLAINED.md · §5 · L313](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/AUTO_CALIBRATION_EXPLAINED.md#L313) | 首次弯曲回滚、LOO 卡方例外、已有弯曲状态会改变判定；90° 创新量保护独立存在。 [geo.py · Ladder._measure_ladder · L894–934](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L894-L934) | 写出完整分支，不把条件判定压成无条件规则。 |
| B3 | LOO 报告将开关视为可选，是否默认留待以后决定。 [docs/cards/geo-loo-refine-report.md · opening · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/cards/geo-loo-refine-report.md#L1-L5)、[docs/cards/geo-loo-refine-report.md · conclusion · L84](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/cards/geo-loo-refine-report.md#L84) | 环境变量缺省已是 `loo`，其他取值走 slope。 [geo.py · Ladder.__init__ · L122–125](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L122-L125) | 以 LOO 为当前默认，报告仅作为历史基准证据。 |
| B4 | 旧 DVD 完成地址公式没有偏移。 [docs/AUTO_CALIBRATION_EXPLAINED.md · §3 · L207–214](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/AUTO_CALIBRATION_EXPLAINED.md#L207-L214) | `_n_end` 在乘每扇区信道位前加 `completion_sectors`。 [geo.py · Ladder._n_end · L185–195](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L185-L195) | 旧公式是零偏移特例。 |
| B5 | 旧概述将 DVD 22 / CD 36 称为最多目标数。 [docs/AUTO_CALIBRATION_EXPLAINED.md · §5 · L351](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/AUTO_CALIBRATION_EXPLAINED.md#L351) | 弯曲处理会把较小预算提高至 64，覆盖修复还可追加目标。 [geo.py · Ladder._measure_ladder · L916–940](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L916-L940)、[geo.py · Ladder._repair_rungs · L568–606](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L568-L606) | 称为普通阶梯预算，不称最终目标总数硬上限。 |
| B6 | 旧变轨距章节主要讲离线多项式比较工具，没有覆盖当前自动样条流水线。 [docs/AUTO_CALIBRATION_EXPLAINED.md · §6 · L353–357](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/AUTO_CALIBRATION_EXPLAINED.md#L353-L357) | 条件满足时 `geo` 自动执行 Bend 预测、重复探点、LOO、重复 CV 和独立检查。 [geo.py · Ladder._measure_ladder · L941–944](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L941-L944)、[geo.py · Ladder.dense_correction · L1017–1157](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L1017-L1157) | 标为覆盖不完整，不误称独立离线工具已不存在。 |
| B7 | `geo.py` 顶部伪公式把模 360 与 rad 值的 `Theta` 写在同一式。 [geo.py · module docstring · L3–9](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L3-L9) | `_predict` 用 rad，折返/展开用度，`fit` 转回 rad。 [geo.py · Ladder._predict · L213–215](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L213-L215)、[geo.py · Ladder._add · L434–438](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L434-L438)、[geo.py · Ladder.fit · L368–372](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L368-L372) | 所有公式标单位并明确换算。 |
| B8 | 一般 `geometry.NOMINAL` 的 CD 轨距为 1.5 µm。 [geometry.py · NOMINAL · L35–39](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geometry.py#L35-L39) | CD 阶梯与 CLI 使用 `cd.PITCH_UM=1.6` µm。 [cd.py · module constants · L32–35](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cd.py#L32-L35)、[geo.py · Ladder.__init__ · L145–148](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L145-L148)、[__main__.py · _build_parser · L2949–2954](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L2949-L2954) | 按调用上下文区分默认，不把两值相互替换。 |
| B9 | `Ladder.__init__` 主机等待默认 25 ms。 [geo.py · Ladder.__init__ · L109–112](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L109-L112) | CLI 对 CD/BD 覆盖为 35 ms。 [__main__.py · _build_parser · L2953–2964](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L2953-L2964) | 分列 API 默认与生效 CLI 默认。 |
| B10 | 新阶梯与完成偏移重放采用不同圆周估计器。 [geo.py · Ladder.measure · L345–353](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L345-L353) | `_event_phases` 用 `robust_circular_mean`，且要求与旧记录差不超过 0.02°。 [read_completion.py · _event_phases · L145–155](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/read_completion.py#L145-L155) | 差异已确认；非对称离群值可能引起重放拒绝属于推断，本次未复现实例。 |

<a id="p"></a>

## P. 照片

| ID | 项目 | 发现 | 来源 |
|---|---|---|---|
| P1 | PCAL 初始化描述 | 模块第 1 步说外缘椭圆→初始单应，但实际 initial_h 从 concentric_hough 开始，随后比例投票与外侧椭圆/透视候选，find_ellipses 不在此路径。 | [pcal.py · initial_h · L424–511](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L424-L511) |
| P2 | 圆环角向平均 | refine_with_rings 注释写 6°，实际 30/720 圈=15°，步长 15 给 7.5°中心间距、48 输出。 | [pcal.py · refine_with_rings · L539–605](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L539-L605) |
| P3 | 外侧椭圆直方图注释 | 注释说按单位圆周边缘数，实际排序是 gaussian_filter(histogram,1)*sqrt(radius)，是乘半径平方根而非除圆周因子，应按实现描述。 | [pcal.py · outer_ellipses · L350–400](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L350-L400) |
| P4 | 亚样本误差幅度注释 | 注释说最多 0.2 个样本；整数舍入代数为 2delta，最大约 1 样本绝对值（3600 点时 0.1°），回归扫动预期峰峰值>0.15°。 | [pcal.py · reader_version · L31–71](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L31-L71) |
| P5 | 模块 phi(r) 表述 | 模块说明提到读取 L 与 phi(r)曲线；read_photo 实际生成六参数拟合与逐区残差诊断，照片应用只提取合格 L，不应用自由照片样条。 | [pcal.py · read_photo · L864–898](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L864-L898) |
| P6 | 旧多图合并 | pcal.combine 描述两好图、0.6 多数或联合拟合，但 photo.analyze 应用采用唯一 ceil(2N/3) 区间共识及姿态/哈希门槛；group 仅诊断。 | [photo.py · analyze · L588–633](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/photo.py#L588-L633) |
| P7 | 候选报告与固定快照 | 旧报告基于 09cec79，把符号/焦距/抗混叠列候选；本快照另支持只改符号的正式 v2，但 DEFAULT_READER 仍是 v1。报告表现不是本轮重跑或精度保证。 | [pcal.py · reader_version · L31–71](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L31-L71)<br>[docs/cards/pcal-fable-p2-report.md · L3–L16 · L3–16](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/cards/pcal-fable-p2-report.md#L3-L16)<br>[docs/cards/pcal-fable-p2-report.md · recommendations · L87–92](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/cards/pcal-fable-p2-report.md#L87-L92) |
| P8 | 原始检查图案素材缺失 | checkdisc 注释引用 docs/goals/calib-simple/layout_round2.json 和 target_B+round2.artifacts，本提交缺失；打包 PNG 及可复现完整图案哈希仍在。原生成器完整来源【未在源码中确认】；回归测试查找的则是 `target_round2.npy`（见 R2）。 | [tests/test_checkdisc.py · test_packaged_target_hash · L21–35](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/tests/test_checkdisc.py#L21-L35) |
| P9 | 打包图案与自动模板 | 全格点实测发现打包 checkdisc 特征与默认 design_burn 相差 858680 个 PN 区点（7.27770899%），圆环核心差异为 0；不能因此证明 L 有偏，物理影响【未在源码中确认】。 | [checkdisc.py · build_design · L11–60](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/checkdisc.py#L11-L60)<br>[pcal.py · design_burn · L175–179](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L175-L179)<br>[photo.py · analyze · L502–567](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/photo.py#L502-L567) |
| P10 | 研究端到端推断 | 任意光驱/介质/相机的物理 L 精度、校准置信概率、各候选规则对未见实拍的影响均【未在源码中确认】；可用证据为代码门槛和有限旧报告。 | [photo.py · analyze · L588–633](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/photo.py#L588-L633) |

<a id="d"></a>

## D. 合成与输出

| 编号 | 原文/语境或对比路径 | 可执行行为与本文处理 | 出处 |
|---|---|---|---|
| D1 | load_correction 文档字符串只描述多项式输入。 | 存在 spline 键时优先样条；两格式均截半径。按两条可执行分支写。 | [imagedisc.py · load_correction · L161–168](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L161-L168)<br>[imagedisc.py · SplineCorrection · L171–179](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L171-L179) |
| D2 | write_iso 注释称 DVD10/5μm 均为 128 扇区块。 | CHUNK2048、GROUP_BYTES16、组大小 2/1 分别得到 256/128 扇区。这是调度注释差异，不改变目标字节。 | [imagedisc.py · write_iso · L479–482](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L479-L482)<br>[imagedisc.py · CHUNK · L247](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L247)<br>[calib.py · GROUP_BYTES · L45](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/calib.py#L45)<br>[imagedisc.py · group_bytes · L43–59](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L43-L59) |
| D3 | CLI 和 CD 写入器接受 20/10/5μm 设计。 | cdimage.verify_iso 仍固定 6000²/每 mm50 像素。明确静态写入器/校验器差异；本审计未做细网格完整 ISO 验证。 | [__main__.py · _build_parser · L2726–2732](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L2726-L2732)<br>[cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cdimage.py#L29-L43)<br>[cdimage.py · verify_iso · L208–216](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cdimage.py#L208-L216) |
| D4 | 原生 image 与 DIS 导出都使用照片配准接口。 | 原生 image 接受自动 DVDL；DIS 的 CD 适配器以 not_cd 拒绝它，但允许明确手动 DVDL。记录接口差异，不写成两路径等价。 | [photo.py · photo_shift · L461–466](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/photo.py#L461-L466)<br>[photo.py · shifted_u · L469–484](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/photo.py#L469-L484)<br>[disexport.py · export · L129–173](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L129-L173) |
| D5 | 照片配准和几何的 CD 物理尺度常数。 | 照片用 277.66nm/位；几何/DIS 用 1200e6/4321800nm/位。保留两者并说明推得 7.51ppm 差异；不编造标定理由。 | [pcal.py · CD_FRAME_MM · L68](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L68)<br>[cd.py · BIT_NM · L32](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cd.py#L32) |
| D6 | 普通 checkdisc 与 image 自动修正、starter 检查盘路径。 | 普通 checkdisc 不传修正或照片 L；starter 传内嵌修正；image 自动加载声明修正。按实际调用参数写。 | [checkdisc.py · run · L107–123](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/checkdisc.py#L107-L123)<br>[__main__.py · _warn_other_run · L1102–1116](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L1102-L1116) |
| D7 | imagedisc.workers 文档称每 worker 持有独立设计副本。 | 超过 SHARED_DESIGN_BYTES64MiB 的大设计由_write_chunks/_job_init 用共享文件/内存映射；需限定独立副本描述。 | [imagedisc.py · workers · L345–354](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L345-L354)<br>[imagedisc.py · _job_init · L357–365](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L357-L365)<br>[imagedisc.py · _write_chunks · L402–438](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L402-L438) |
| D8 | disexport 模块称细轨道近似角差远小于 0.001°。 | 作为普适误差界属【未在源码中确认】：本函数没有参数域证明或精确弧长比较。写明近似与对测量映射的转换检查，不将注释升级为验证保证。 | [disexport.py · L1–14](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L1-L14)<br>[disexport.py · dis_angle_map · L32–46](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L32-L46) |
| D9 | CD 输出原点引用 ECMA 图，计时模型包含 CIRC 尾部。 | 真实固件完成时刻/物理扇区原点仍【未在源码中确认】；read_end_bits 称其为假设，输出写 physical_origin_measured=false。照片 L 估计有效路径配准，不是固件级证明。 | [cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cd.py#L184-L194)<br>[cdimage.py · write_iso · L130–137](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cdimage.py#L130-L137) |
| D10 | 数值最小二乘接口类似 SciPy。 | 实际为仓库 SVD 信赖域求解器；局部诊断明确不证明唯一全局最小值。记录真实后端与有限采样检查。 | [disexport.py · L15–25](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L15-L25)<br>[numerics.py · least_squares · L165–239](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/numerics.py#L165-L239)<br>[numerics.py · solution_certificate · L113–162](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/numerics.py#L113-L162)（由 L116–L163 更正，见 R3） |
| D11 | CLI 音轨导出提示称不需要沿轨常数。 | 核心导出明确允许 DIS 音轨刻录/读取路径的非零照片 L 并实际应用。以照片判定和来源元数据为准，打印声明已过时。 | [__main__.py · cmd_disexport · L1773–1777](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L1773-L1777)<br>[disexport.py · export · L155–169](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L155-L169)<br>[disexport.py · export · L200–233](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L200-L233) |
| D12 | CLI 在 frames 参数为 0 时警告非音轨 CD 未给沿轨常数。 | 原始 CLI 零值可与已通过自动照片偏移同时存在。警告和 after_disexport 引导未检查最终判定；不能由提示推断没有 L。 | [__main__.py · cmd_disexport · L1778–1780](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L1778-L1780)<br>[__main__.py · cmd_disexport · L1813](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L1813)<br>[disexport.py · export · L129–137](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L129-L137) |

<a id="u"></a>

## U. 未确认的主张

源码和已执行的检查都不能建立的主张。源码本身明确标出了模型偏差和 CD 原点限制。[varpitch.py · module contract · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/varpitch.py#L1-L5) [geo.py · Ladder.coverage · L1379–1383](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L1379-L1383) [cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cd.py#L184-L194)

| 未确认的主张 | 源码实际建立的内容 | 源码 |
|---|---|---|
| **【未在源码中确认】** 按耗时过滤绝不会带来相位偏差。 | 注释这样断言，但实现不能证明相位相关保留条件下不存在选择偏差。 | [timing.py · TimingProbe._measure · L322–343](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L322-L343) |
| **【未在源码中确认】** FUA 成功或响应慢即可在任意固件上证明读取来自物理盘面。 | 实现使用命令状态与耗时比较筛查，没有建立任意固件的行为保证。 | [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L534-L592)<br>[mmc.py · read10 · L71–82](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/mmc.py#L71-L82) |
| **【未在源码中确认】** 周期搜索必然唯一恢复基频，且 SEM 具有普适统计覆盖率。 | 候选选择、裁剪和 SEM 公式是明确的，但一般性的唯一性与覆盖率没有被建立。 | [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/analysis.py#L73-L136)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/analysis.py#L169-L186) |

以下同样属于 **【未在源码中确认】**（几何与照片）：
- 未采样半径处的真实硬件误差上界；
- 经验 `Bend` 包络和条件协方差的概率覆盖率；
- 对所有固件都正确的 CD 数据读完成原点（见 D9）；
- 平滑残差只由物理轨距造成；
- 逐个调整阈值对各设备噪声和精度的影响；
- 跨光驱、介质和相机的物理 $L$ 精度、校准的置信概率，以及各候选规则对未见实拍的影响（见 P10）；
- 打包检查图案的完整生成历史，及其 PN 区差异对物理 $L$ 的影响（见 P8、P9）；
- disexport docstring 中"well under 0.001°"的细轨误差界（见 D8）。

历史基准结论仍归属于原报告，没有在实际光驱上重跑。[docs/cards/geo-loo-refine-report.md · scope · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/cards/geo-loo-refine-report.md#L1-L5)

<a id="n"></a>

## N. 本次重写的符号改动

反引号中的代码名不变。只改了数学字母，避免一个字母代表多个量。

| 原符号 | 新符号 | 含义 | 位置 |
|---|---|---|---|
| $R$（表）/ $\rho$（正文） | $\rho$ | 圆周合向量长度 | §1、§2.7 |
| $K_i$（表）/ $k_i$（正文） | $k_i$ | 整圈数 | §1、§3.3 |
| $K$（保留集） | $\mathcal K$ | 周期回归保留的索引 | §2.5 |
| $S$（跨度） | $\Delta t$ | 首末时间跨度 | §2.5 |
| $q$（缓存比值） | $\kappa$ | 缓存比值阈值 3 | §2.3 |
| $h$（预期半径比） | $q_r$ | 转动检查 | §2.6 |
| $h$（带符号圈数） | $\Delta K$ | `_lba_at_turns` | §3.3 |
| $q$（CD 辅助扇区数）、$x$（CD-DA 偏移） | $q_{\mathrm{CD}}$、$x_a$ | 读完成坐标 | §3.2 |
| $h$、$s$（候选行、预期标准差） | $\mathbf g_c$、$s_c$ | 信息增益更新 | §3.4 |
| $a_i$（单读 SEM） | $\bar\sigma_i$ | 弯曲检测器 | §4.1 |
| $U_i$、$V_i$ | $Z^{\min}_i$、$Z^{\mathrm{pair}}_i$ | 个体与组合证据 | §4.1 |
| $s$（局部噪声尺度）、$C$（相干项） | $\lambda$、$C_{\mathrm{sp}}$ | 弯曲检测一般分支 | §4.1 |
| $K$（曲率） | $K_B$ | `Bend` 包络 | §4.2 |
| $d_i$（重复半差） | $d^{\mathrm{rep}}_i$ | 加密噪声 | §4.3 |
| $S_A$、$S_B$ | $\hat\phi_A$、$\hat\phi_B$ | 重复交叉验证样条 | §4.4 |
| $J$（自相关评分） | $\mathcal J$ | PN 码搜索 | §5.2 |
| $q$（轴比） | $q_{\mathrm{ax}}$ | 同心圆 Hough | §5.4 |
| $\rho$（比例投票中的边缘半径） | $\varrho$ | 比例投票 $\varrho/R$ | §5.5 |
| $T$（圆环更新矩阵） | $\mathbf T_{\mathrm{ring}}$ | 圆环精化 | §5.6 |
| $\hat T_{j,k}$（模板） | $\hat P_{j,k}$ | FFT 粗搜 | §6.2 |
| $c$（粗搜转角）、$C_{q,s}$、$S(L)$ | $\gamma$、$\Gamma_{q,s}$、$\mathcal S(L)$ | FFT 粗搜 | §6.2 |
| $s_i$（整数滚动）、$q$（移除的滚动量） | $m_i$、$m_i\Delta$ | 局部投票 | §6.3 |
| $q$（照片系数向量） | $\boldsymbol\beta$ | 六参数拟合 | §6.4 |
| $S$（选中多数集） | $\mathcal M$ | 共识 | §7.3 |
| $s$（写入器半径根式）、$h$（像素尺寸） | $S'$、$\Delta_{px}$ | 绘图坐标 | §8.3 |
| $q_j$、$\bar q_G$、$R$、$C$ | $o_j$、$\bar o_G$、row、col | DVD 字节中心 | §8.4 |
| $U$（CD 用户偏移） | $U_{\mathrm{off}}$ | CD 布局 | §8.5 |
| $q$（DIS 参数）、$\rho$（积分变量） | $\mathbf p_D$、$\varrho$ | DIS 转换 | §8.7 |

<a id="t"></a>

## T. 统一术语（中 ↔ 英）

| 中文 | English | 取代 |
|---|---|---|
| 阶段 1：计时标定（1A 计时测量、1B 螺旋重建、1C 半径修正） | Stage 1 — timing calibration (1A timing measurement, 1B spiral reconstruction, 1C radius-dependent correction) | 第一阶段 / Stage I / Stage 1 |
| 阶段 2：照片配准（2A 检查图案与照片几何、2B L 反演、2C 判定与共识） | Stage 2 — photo registration (2A check target and photo geometry, 2B inverting L, 2C acceptance and consensus) | 第二阶段 / Stage two / Stage II |
| 合成输出 | Synthesis | — |
| 沿轨偏移 $L$ | along-track offset $L$ | 沿轨残差 / 沿轨距离 / residual / distance / displacement |
| 计时截距 $c_t$ | timing intercept $c_t$ | 相位常数 / 计时干扰常数 / timing-phase intercept |
| 照片转角 $c_p$ | photo rotation $c_p$ | 自由转角 / free rotation |
| 角度修正 $\Phi(r)$ | angle correction $\Phi(r)$ | 图片修正 / picture correction / spline correction |
| 起点半径 $r_0$ | origin radius $r_0$ | 内半径 / 地址原点半径 / inner radius |
| 阶梯点 | rung | 级 / 点 / target / point |
| 弯曲模式、`Bend` 预测器 | bend mode, `Bend` predictor | — |
| 检查盘 / 检查图案 | check disc / check target | 图案 / pattern |
| 读取器 v1 / v2 / 候选版 | reader v1 / v2 / candidate | Candidate mode |
| 读完成原点 | read-completion origin | 完成位置 |
| **【未在源码中确认】** | **[Unconfirmed in source]** | — |
