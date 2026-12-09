# 附录 C：不一致清单与未确认事项

源码快照 `17a9a6b` (2026-12-07)。返回[算法参考](../algorithm.md) · [English](../../en/appendix/discrepancies.md)

本附录把所有已知不一致集中在一处，正文只引用这里。
- **R**：本次审阅在原文档中发现的问题，以及做了哪些修改。
- **A / B / P / D**：旧文字（文档、注释、提示信息）与固定提交代码之间的差异，按阶段分组。列为差异不等于已复现缺陷；所有行为描述以固定提交的代码为准。
- **X**：外部审计确认、计划在 1.0.0 之后修复的实现问题。
- **U**：源码无法证实的主张。
- **N / T**：本次重写中符号与术语的改动。

<a id="r"></a>

## R. 本次审阅的发现

| 编号 | 原文位置 | 问题 | 依据 | 处理 |
|---|---|---|---|---|
| R1 | §1，中英两版 | 把阶段 1 的观测量写成"物理读取完成时间戳"，与 §3.1 矛盾 | §3.1 及 [spti.py · SptiDevice.execute · L136–167](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/spti.py#L136-L167) [sg.py · SgDevice.execute · L173–221](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/sg.py#L173-L221)：主机侧 `perf_counter_ns`/ioctl 前后打点 | **已改正**为主机侧 SCSI 命令完成时间戳（导读与算法参考 §2.1） |
| R2 | §6.1 与 §13.3 | 缺失的研究素材名称不一致 | 模块注释引用 `layout_round2.json`，`build_design` 的说明引用 target_B + round2.artifacts，研究目标测试检查 `target_round2.npy`。 | **已改正。** §5.1 和 P8 分别注明了出处。 | [checkdisc.py · <module> · L12–14](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L12-L14)<br>[checkdisc.py · build_design · L32–37](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L32-L37)<br>[test_checkdisc.py · test_research_target_and_texture_order · L31–36](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_checkdisc.py#L31-L36) |
| R3 | §13.4 D10 | 把 `numerics.solution_certificate` 引作 L116–L163，起点落在函数中间 | 定义范围为 L113–L162 [numerics.py · solution_certificate · L113–162](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/numerics.py#L113-L162) | **已改正**（D10） |
| R4 | §2 与 §4.1、§11.2 | $r_0$/$u$ 一处叫"地址原点半径"，其他处叫"内半径" | `calscan._report` 保存 `r0_mm_at_bit = u·b`，`dis_equivalent.inner_radius_mm = u·b` [calscan.py · _report · L311–340](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calscan.py#L311-L340) | 统一为**起点半径 $r_0$**（$n=0$ 处的半径），并注明源码称作 inner radius |
| R5 | §2 符号表 | 与正文不符：$R$（正文 $\rho$）、$K_i$（正文 $k_i$）、$s_H$（未使用；正文为 $s_r$、$s_\tau$）、$c_2,s_2$（正文 $a_2,b_2$）、模板 $P$（正文 $\hat T$）、$(X,Y)$（正文 $x_{px},y_{px}$） | 原文 §3–7 正文公式 | **已改正**符号表；见 N |
| R6 | §6.1、§7.4、§8.2、§12、§14 | 同一符号引用了不同行号：`build_design` L11/L28/L30–60，`fit_votes` L764/L768–779，`verdict` L914/L919–940，`cmd_timing` L683/L684，`CalLayout` L110/L111 | 较宽的范围从 `def` 上方的装饰器或常量开始（如 L764 是 `_basis`，L915 是 `GATE`，L683 是 `@_locked_read`） | 保留：两种范围都包含定义。入口索引（§10）使用定义范围 |
| R7 | §10.4 与 §10.5 | `DISCPROBE_WORKERS` 一行写"DVD/BD 写入器"，另一行写"DVD 图像生成"进程数 | `imagedisc.workers()` 供 `write_iso` 使用，即通用 DVD/BD 写入器 [imagedisc.py · workers · L345–354](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L345-L354) | 合并为一行：原生 DVD/BD 写入器 |
| R8 | §10.1 与 §10.2 | `timing --speed` 的 DVD"unset"与 `speed_kbs` 的 DVD 5540 看似矛盾 | 两者都对：`timing` 没有 DVD 默认值；`geo`/`Ladder` 默认 5540 [geo.py · Ladder.__init__ · L158–161](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L158-L161) | 两行都写明作用范围 |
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
| A1 | 初始预读诊断参数名为 `turn_us`。 | `cache_test` 在拟合周期之前传入普通读中位耗时；后续 phase/geo 才传入拟合周期。 | 明确两种时间尺度，不能据此声称已复现故障。 | [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L534-L592)<br>[timing.py · TimingProbe._check_read_ahead · L594–640](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L594-L640)<br>[geo.py · Ladder.measure · L332–359](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L332-L359) |
| A2 | `MAX_LOADING_READS` 的注释使用秒。 | 监视器每次未就绪读加一，按次数上限比较。 | 单位为读取次数，不能解释为秒。 | [timing.py · MAX_LOADING_READS · L66](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L66)<br>[timing.py · TimingProbe._watch · L210–231](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L210-L231) |
| A3 | 旧手册将三类缓存实验并列描述。 | 只有普通读命中缓存且 FUA 不被接受时才做 flush；CD-DA 还有独立远处读路径。 | 以算法参考 §2.3 的条件分支顺序为准。 | [docs/MANUAL.md · timing cache experiments · L288–304](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/MANUAL.md#L288-L304)<br>[timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L534-L592)<br>[timing.py · TimingProbe._cache_test_audio · L642–691](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L642-L691) |
| A4 | 旧手册仍把整圈展开与归一化螺旋拟合写成后续另写。 | `Ladder.run`、逐级展开与加权拟合已经实现。 | 该手册表述已过时。 | [docs/MANUAL.md · downstream analysis · L288–304](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/MANUAL.md#L288-L304)<br>[geo.py · Ladder.run · L717–789](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L717-L789)<br>[geo.py · Ladder.fit · L374–411](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L374-L411) |

<a id="b"></a>

## B. 几何

| 编号 | 旧文本 / 上下文 | 固定提交的实际行为 | 本文采用的处理 |
|---|---|---|---|
| B1 | 旧解释文档称无候选满足 25° 时，DVD 可以回退到最小不确定度的不安全点。 [docs/AUTO_CALIBRATION_EXPLAINED.md · §4 · L255](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/AUTO_CALIBRATION_EXPLAINED.md#L255) | 所有介质都寻找更近的安全桥，没有安全桥即停止。 [geo.py · Ladder._measure_ladder · L853–859](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L853-L859) | 删除过时 DVD 例外，写出安全桥接。 |
| B2 | 旧解释文档将卡方大于 25 或任何残差大于 90° 写成无条件中止。 [docs/AUTO_CALIBRATION_EXPLAINED.md · §5 · L313](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/AUTO_CALIBRATION_EXPLAINED.md#L313) | 首次弯曲回滚、LOO 卡方例外、已有弯曲状态会改变判定；90° 创新量保护独立存在。 [geo.py · Ladder._measure_ladder · L900–940](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L900-L940) | 写出完整分支，不把条件判定压成无条件规则。 |
| B3 | LOO 报告将开关视为可选，是否默认留待以后决定。 [docs/cards/geo-loo-refine-report.md · opening · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/cards/geo-loo-refine-report.md#L1-L5)、[docs/cards/geo-loo-refine-report.md · conclusion · L84](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/cards/geo-loo-refine-report.md#L84) | 环境变量缺省已是 `loo`，其他取值走 slope。 [geo.py · Ladder.__init__ · L128–131](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L128-L131) | 以 LOO 为当前默认，报告仅作为历史基准证据。 |
| B4 | 旧 DVD 完成地址公式没有偏移。 [docs/AUTO_CALIBRATION_EXPLAINED.md · §3 · L207–214](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/AUTO_CALIBRATION_EXPLAINED.md#L207-L214) | `_n_end` 在乘每扇区信道位前加 `completion_sectors`。 [geo.py · Ladder._n_end · L191–201](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L191-L201) | 旧公式是零偏移特例。 |
| B5 | 旧概述将 DVD 22 / CD 36 称为最多目标数。 [docs/AUTO_CALIBRATION_EXPLAINED.md · §5 · L351](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/AUTO_CALIBRATION_EXPLAINED.md#L351) | 弯曲处理会把较小预算提高至 64，覆盖修复还可追加目标。 [geo.py · Ladder._measure_ladder · L922–946](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L922-L946)、[geo.py · Ladder._repair_rungs · L574–612](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L574-L612) | 称为普通阶梯预算，不称最终目标总数硬上限。 |
| B6 | 旧变轨距章节主要讲离线多项式比较工具，没有覆盖当前自动样条流水线。 [docs/AUTO_CALIBRATION_EXPLAINED.md · §6 · L353–357](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/AUTO_CALIBRATION_EXPLAINED.md#L353-L357) | 条件满足时 `geo` 自动执行 Bend 预测、重复探点、LOO、重复 CV 和独立检查。 [geo.py · Ladder._measure_ladder · L947–950](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L947-L950)、[geo.py · Ladder.dense_correction · L1058–1217](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1058-L1217) | 标为覆盖不完整，不误称独立离线工具已不存在。 |
| B7 | `geo.py` 顶部伪公式把模 360 与 rad 值的 `Theta` 写在同一式。 [geo.py · <module> · L3–9](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L3-L9) | `_predict` 用 rad，折返/展开用度，`fit` 转回 rad。 [geo.py · Ladder._predict · L219–221](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L219-L221)、[geo.py · Ladder._add · L440–444](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L440-L444)、[geo.py · Ladder.fit · L374–378](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L374-L378) | 所有公式标单位并明确换算。 |
| B8 | 一般 `geometry.NOMINAL` 的 CD 轨距为 1.5 µm。 [geometry.py · NOMINAL · L35–39](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geometry.py#L35-L39) | CD 阶梯与 CLI 使用 `cd.PITCH_UM=1.6` µm。 [cd.py · <module> · L32–35](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L32-L35)、[geo.py · Ladder.__init__ · L151–154](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L151-L154)、[__main__.py · _build_parser · L2985–2990](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L2985-L2990) | 按调用上下文区分默认，不把两值相互替换。 |
| B9 | `Ladder.__init__` 主机等待默认 25 ms。 [geo.py · Ladder.__init__ · L115–118](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L115-L118) | CLI 对 CD/BD 覆盖为 35 ms。 [__main__.py · _build_parser · L2989–3000](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L2989-L3000) | 分列 API 默认与生效 CLI 默认。 |
| B10 | 新阶梯与完成偏移重放采用不同圆周估计器。 [geo.py · Ladder.measure · L351–359](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L351-L359) | `_event_phases` 用 `robust_circular_mean`，且要求与旧记录差不超过 0.02°。 [read_completion.py · _event_phases · L145–155](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/read_completion.py#L145-L155) | 差异已确认；非对称离群值可能引起重放拒绝属于推断，本次未复现实例。 |

<a id="p"></a>

## P. 照片

| ID | 项目 | 发现 | 来源 |
|---|---|---|---|
| P1 | PCAL 初始化描述 | 模块第 1 步说外缘椭圆→初始单应，但实际 initial_h 从 concentric_hough 开始，随后比例投票与外侧椭圆/透视候选，find_ellipses 不在此路径。 | [pcal.py · initial_h · L424–511](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L424-L511) |
| P2 | 圆环角向平均 | refine_with_rings 注释写 6°，实际 30/720 圈=15°，步长 15 给 7.5°中心间距、48 输出。 | [pcal.py · refine_with_rings · L539–605](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L539-L605) |
| P3 | 外侧椭圆直方图注释 | 注释说按单位圆周边缘数，实际排序是 gaussian_filter(histogram,1)*sqrt(radius)，是乘半径平方根而非除圆周因子，应按实现描述。 | [pcal.py · outer_ellipses · L350–400](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L350-L400) |
| P4 | 亚样本误差幅度注释 | 注释说最多 0.2 个样本；整数舍入代数为 2delta，最大约 1 样本绝对值（3600 点时 0.1°），回归扫动预期峰峰值>0.15°。 | [pcal.py · <module> · L39–42](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L39-L42) |
| P5 | 模块 phi(r) 表述 | 模块说明提到读取 L 与 phi(r)曲线；read_photo 实际生成六参数拟合与逐区残差诊断，照片应用只提取合格 L，不应用自由照片样条。 | [pcal.py · _scan_range · L934–968](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L934-L968) |
| P6 | 旧多图合并 | pcal.combine 描述两好图、0.6 多数或联合拟合，但 photo.analyze 应用采用唯一 ceil(2N/3) 区间共识及姿态/哈希门槛；group 仅诊断。 | [photo.py · analyze · L608–666](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L608-L666) |
| P7 | 候选报告与固定快照 | **符号问题已解决。** 旧报告将符号、焦距、抗混叠规则列为候选。正式 v2 现已默认修正符号；仍可选 v1，其他候选规则仍需显式启用。报告中的实测表现为历史结果。 | [pcal.py · <module> · L31–58](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L31-L58)<br>[docs/cards/pcal-fable-p2-report.md · L3–L16 · L3–16](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/cards/pcal-fable-p2-report.md#L3-L16)<br>[docs/cards/pcal-fable-p2-report.md · recommendations · L87–92](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/cards/pcal-fable-p2-report.md#L87-L92) |
| P8 | 原始检查图案素材缺失 | checkdisc 注释引用 docs/goals/calib-simple/layout_round2.json 和 target_B+round2.artifacts，本提交缺失；打包 PNG 及可复现完整图案哈希仍在。原生成器完整来源【未在源码中确认】；回归测试查找的则是 `target_round2.npy`（见 R2）。 | [test_checkdisc.py · test_packaged_target_hash · L22–28](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_checkdisc.py#L22-L28)<br>[test_checkdisc.py · test_research_target_and_texture_order · L31–36](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_checkdisc.py#L31-L36) |
| P9 | 打包图案与自动模板 | 全格点实测发现打包 checkdisc 特征与默认 design_burn 相差 858680 个 PN 区点（7.27770899%），圆环核心差异为 0；不能因此证明 L 有偏，物理影响【未在源码中确认】。 | [checkdisc.py · <module> · L11–22](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L11-L22)<br>[checkdisc.py · build_design · L32–62](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L32-L62)<br>[pcal.py · design_burn · L175–179](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L175-L179)<br>[photo.py · analyze · L514–585](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L514-L585) |
| P10 | 研究端到端推断 | 任意光驱/介质/相机的物理 L 精度、校准置信概率、各候选规则对未见实拍的影响均【未在源码中确认】；可用证据为代码门槛和有限旧报告。 | [photo.py · analyze · L608–666](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L608-L666) |

<a id="d"></a>

## D. 合成与输出

| 编号 | 原文/语境或对比路径 | 可执行行为与本文处理 | 出处 |
|---|---|---|---|
| D1 | load_correction 文档字符串只描述多项式输入。 | 存在 spline 键时优先样条；两格式均截半径。按两条可执行分支写。 | [imagedisc.py · load_correction · L161–168](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L161-L168)<br>[imagedisc.py · SplineCorrection · L171–179](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L171-L179) |
| D2 | write_iso 注释称 DVD10/5μm 均为 128 扇区块。 | CHUNK2048、GROUP_BYTES16、组大小 2/1 分别得到 256/128 扇区。这是调度注释差异，不改变目标字节。 | [imagedisc.py · write_iso · L485–488](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L485-L488)<br>[imagedisc.py · CHUNK · L247](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L247)<br>[calib.py · GROUP_BYTES · L45](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L45)<br>[imagedisc.py · group_bytes · L43–59](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L43-L59) |
| D3 | CLI 和 CD 写入器接受 20/10/5μm 设计。 | cdimage.verify_iso 仍固定 6000²/每 mm50 像素。明确静态写入器/校验器差异；本审计未做细网格完整 ISO 验证。 | [__main__.py · _build_parser · L2756–2762](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L2756-L2762)<br>[cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L29-L43)<br>[cdimage.py · verify_iso · L208–216](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L208-L216) |
| D4 | 原生 image 与 DIS 导出都使用照片配准接口。 | 原生 image 接受自动 DVDL；DIS 的 CD 适配器以 not_cd 拒绝它，但允许明确手动 DVDL。记录接口差异，不写成两路径等价。 | [photo.py · photo_shift · L473–478](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L473-L478)<br>[photo.py · shifted_u · L481–496](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L481-L496)<br>[disexport.py · export · L129–173](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L129-L173) |
| D5 | 照片配准和几何的 CD 物理尺度常数。 | 照片用 277.66nm/位；几何/DIS 用 1200e6/4321800nm/位。保留两者并说明推得 7.51ppm 差异；不编造标定理由。 | [pcal.py · CD_FRAME_MM · L68](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L68)<br>[cd.py · BIT_NM · L32](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L32) |
| D6 | DVD 检查盘的角度修正 | **已解决。** DVD 检查盘的写入和验证与 image 一样，使用该次 geo 声明并通过验证的修正。starter 路径仍用内嵌修正。 | [checkdisc.py · run · L212–246](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L212-L246)<br>[__main__.py · _warn_other_run · L1104–1118](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1104-L1118) |
| D7 | imagedisc.workers 注释称每个 worker 都持有独立的设计副本。 | 达到并行扇区数门槛且设计超过 64 MiB 时，各 worker 映射同一个共享文件。 | [imagedisc.py · workers · L345–354](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L345-L354)<br>[imagedisc.py · shared_design_size · L368–371](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L368-L371)<br>[imagedisc.py · _write_chunks · L414–444](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L414-L444) |
| D8 | disexport 模块称细轨道近似角差远小于 0.001°。 | 作为普适误差界属【未在源码中确认】：本函数没有参数域证明或精确弧长比较。写明近似与对测量映射的转换检查，不将注释升级为验证保证。 | [disexport.py · <module> · L1–14](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L1-L14)<br>[disexport.py · dis_angle_map · L32–46](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L32-L46) |
| D9 | CD 输出原点引用 ECMA 图，计时模型包含 CIRC 尾部。 | 真实固件完成时刻/物理扇区原点仍【未在源码中确认】；read_end_bits 称其为假设，输出写 physical_origin_measured=false。照片 L 估计有效路径配准，不是固件级证明。 | [cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L184-L194)<br>[cdimage.py · write_iso · L130–137](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L130-L137) |
| D10 | 数值最小二乘接口类似 SciPy。 | 实际为仓库 SVD 信赖域求解器；局部诊断明确不证明唯一全局最小值。记录真实后端与有限采样检查。 | [disexport.py · <module> · L15–25](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L15-L25)<br>[numerics.py · least_squares · L165–239](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/numerics.py#L165-L239)<br>[numerics.py · solution_certificate · L113–162](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/numerics.py#L113-L162)（由 L116–L163 更正，见 R3） |
| D11 | CLI 音轨导出提示称不需要沿轨常数。 | 核心导出明确允许 DIS 音轨刻录/读取路径的非零照片 L 并实际应用。以照片判定和来源元数据为准，打印声明已过时。 | [__main__.py · cmd_disexport · L1800–1804](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1800-L1804)<br>[disexport.py · export · L155–169](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L155-L169)<br>[disexport.py · export · L200–233](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L200-L233) |
| D12 | CLI 在 frames 参数为 0 时警告非音轨 CD 未给沿轨常数。 | 原始 CLI 零值可与已通过自动照片偏移同时存在。警告和 after_disexport 引导未检查最终判定；不能由提示推断没有 L。 | [__main__.py · cmd_disexport · L1805–1807](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1805-L1807)<br>[__main__.py · cmd_disexport · L1840](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1840)<br>[disexport.py · export · L129–137](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L129-L137) |
| D13 | 角度法蓝光的普通导出和安装走不同的覆盖门槛。 | **已解决。** BD 安装现在把 24–58 mm 传给 `install_blocker`，`--install` 和普通导出走同一道角度标准差门槛。 | [__main__.py · cmd_disexport · L1742–1753](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1742-L1753)<br>[__main__.py · _export_gate · L1688–1708](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1688-L1708)<br>[__main__.py · _disexport_bd · L1561–1575](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1561-L1575)<br>[guide.py · install_blocker · L328–373](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/guide.py#L328-L373) |
| D14 | DVD `checkdisc --correction` 的拒绝提示称 DVD 使用原布局。 | 显式选项仅限 CD。DVD 的实现会自动加载该次测量声明的修正。 | [checkdisc.py · command · L264–274](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L264-L274)<br>[checkdisc.py · run · L216–232](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L216-L232) |

<a id="x"></a>

## X. 外部审计确认的实现问题（2026-12-09）

一次外部算法审计对照源码 `17a9a6b` 提出了以下问题；下列各项已逐条对照源码确认属实（所涉文件到 `448304b` 未变）。它们都不在默认流程的常见情况下静默出错，修复排在 1.0.0 之后，并按核心改动规矩过回归门槛。同次审计指出的文档措辞问题（§4.3 不确定度的含义、§6.3 扇区窗、§7.3 区间链、§7.5 应用契约范围与容差、导读 §1/§3/§4/§5/§6）已直接改正。

| 编号 | 问题 | 触发条件 | 依据 | 计划 |
|---|---|---|---|---|
| X1 | 导出时先读取旧的手动 DVD $L$，再按 `--completion-sectors` 改 $u$，最后又应用旧 $L$，完成偏移被补偿两次 | 已保存手动 $L$，导出时又显式给出 `--completion-sectors`；导出不会自动从登记表取完成偏移 | [disexport.py · L129–173](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L129-L173) | 完成约定改变时让旧手动 $L$ 失效并提示重新确认 |
| X2 | 无先验的周期搜索只检查最高峰的 1/2…1/12，基频更低时会锁在谐波上，稳速检查仍可通过 | 转一圈超过约 36 ms（低于约 1670 rpm）；已记录的光驱周期都不超过约 30 ms | [analysis.py · L93–110](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L93-L110) | 检查搜索范围内的全部约数候选 |
| X3 | 照片留一扇区的子拟合不检查秩；子问题不可辨识时 `lstsq` 给最小范数解，jackknife 围绕这些解自己的均值计算，可接近零 | 内点只落在 3 个扇区（门槛允许最大空隙 120°） | [pcal.py · L768–779](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L768-L779)<br>[pcal.py · L941–957](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L941-L957) | 子拟合秩亏时判 `unstable_L`，并比较删一结果与完整拟合的偏差 |
| X4 | 照明边缘检测对含 NaN 的灰度直接滑均，NaN 扩散后置零，可能漏检或误检边缘 | 照片部分区域无有效像素 | [pcal.py · L620–628](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L620-L628) | 有效值与有效掩码分开滑均；作为读取器新版本候选规则，用实拍照片集评估 |
| X5 | 默认 v1/v2 投票以红通道非零代替真实可用掩码（真实掩码是候选开关 `VOTE_COVERAGE_MASK`） | 红通道高通恰为零而绿蓝有信号；实拍几乎不出现 | [pcal.py · L720–739](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L720-L739) | 与 X4 一起评估 |

CD 细网格校验器（D3）同次被再次指出，状态不变。

<a id="u"></a>

## U. 未确认的主张

源码和已执行的检查都不能建立的主张。源码本身明确标出了模型偏差和 CD 原点限制。[varpitch.py · <module> · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L1-L5) [geo.py · Ladder.coverage · L1439–1443](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1439-L1443) [cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L184-L194)

| 未确认的主张 | 源码实际建立的内容 | 源码 |
|---|---|---|
| **【未在源码中确认】** 按耗时过滤绝不会带来相位偏差。 | 注释这样断言，但实现不能证明相位相关保留条件下不存在选择偏差。 | [timing.py · TimingProbe._measure · L322–335](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L322-L335) |
| **【未在源码中确认】** FUA 成功或响应慢即可在任意固件上证明读取来自物理盘面。 | 实现使用命令状态与耗时比较筛查，没有建立任意固件的行为保证。 | [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L534-L592)<br>[mmc.py · read10 · L71–72](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/mmc.py#L71-L72) |
| **【未在源码中确认】** 周期搜索必然唯一恢复基频，且 SEM 具有普适统计覆盖率。 | 候选选择、裁剪和 SEM 公式是明确的，但一般性的唯一性与覆盖率没有被建立。 | [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L73-L136)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L169-L186) |

以下同样属于 **【未在源码中确认】**（几何与照片）：
- 未采样半径处的真实硬件误差上界；
- 经验 `Bend` 包络和条件协方差的概率覆盖率；
- 对所有固件都正确的 CD 数据读完成原点（见 D9）；
- 平滑残差只由物理轨距造成；
- 逐个调整阈值对各设备噪声和精度的影响；
- 跨光驱、介质和相机的物理 $L$ 精度、校准的置信概率，以及各候选规则对未见实拍的影响（见 P10）；
- 打包检查图案的完整生成历史，及其 PN 区差异对物理 $L$ 的影响（见 P8、P9）；
- disexport docstring 中"well under 0.001°"的细轨误差界（见 D8）。

历史基准结论仍归属于原报告，没有在实际光驱上重跑。[docs/cards/geo-loo-refine-report.md · scope · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/cards/geo-loo-refine-report.md#L1-L5)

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
