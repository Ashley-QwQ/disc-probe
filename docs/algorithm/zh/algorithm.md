# disc-probe：算法参考

源码快照：[Ashley-QwQ/disc-probe @ `17a9a6bd5fd3791e0e4b37937495046ad5940c10`](https://github.com/Ashley-QwQ/disc-probe/commit/17a9a6bd5fd3791e0e4b37937495046ad5940c10)（2026-12-07）。

配套文档：[原理导读](overview.md)（为什么方法成立）· [参数表](appendix/parameters.md) · [输出字段](appendix/output-fields.md) · [不一致清单](appendix/discrepancies.md) · [自检记录](appendix/self-checks.md) · [English](../en/algorithm.md)

**目录**

0. [阅读说明](#s0)
1. [符号、单位与正负号](#s1)
2. [阶段 1A：计时测量](#s2)
3. [阶段 1B：螺旋重建](#s3)
4. [阶段 1C：半径相关的角度修正 Φ(r)](#s4)
5. [阶段 2A：检查图案与照片几何](#s5)
6. [阶段 2B：反演沿轨偏移 L](#s6)
7. [阶段 2C：判定与多图共识](#s7)
8. [合成输出：最终映射与生成文件](#s8)
9. [失败模式与处理](#s9)
10. [源码入口索引](#s10)

---

<a id="s0"></a>

## 0. 阅读说明

**流水线一览。**

| 阶段 | 输入 | 输出 | 章节 |
|---|---|---|---|
| 1A 计时测量 | 光驱中的已刻录盘 | 每个目标地址的圈内相位（度）及 SEM | §2 |
| 1B 螺旋重建 | 相位 + 地址 | $u, v, c_t$、协方差、覆盖范围 | §3 |
| 1C 半径修正 | 1B 残差中的结构 | 样条 $\Phi(r)$（度）、验证状态 | §4 |
| 2A 检查图案与照片几何 | 已刻检查盘、照片 | 每张照片的单应矩阵 $H$ | §5 |
| 2B 反演 L | 极坐标图像、已知模板 | $L$、转角 $c_p$、干扰项 | §6 |
| 2C 判定与共识 | 单图结果 + 来源记录 | 一个通过的 $L$，或拒绝 | §7 |
| 合成输出 | $u, v, \Phi, L$ | ISO 载荷、DIS 预设 | §8 |

上表是控制流，不保证每步都成功。失败或不确定的门槛保留明确状态，不会变成"测得零"。普通测量运行的 DVD 检查盘与 starter 检查盘的修正来源不同（§5.3、§8.1）。计时截距 $c_t$、照片自由转角 $c_p$、读完成约定、沿轨偏移 $L$ 是四个不同的量。[geo.py · Ladder.run · L717–789](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L717-L789) [photo.py · analyze · L514–666](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L514-L666) [__main__.py · cmd_image · L1301–1498](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1301-L1498) [disexport.py · export · L120–237](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L120-L237) [photo.py · photo_l · L127–295](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L127-L295) [photo.py · shifted_u · L481–496](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L481-L496) [photo.py · image_photo_l · L499–511](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L499-L511) [checkdisc.py · command · L264–274](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L264-L274) [checkdisc.py · run · L177–261](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L177-L261) [checkdisc.py · run_cd · L98–158](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L98-L158)

**每章开头先写"输入 / 输出 / 目的"**，然后是公式、阈值和**出处**行。完整参数行在[参数表](appendix/parameters.md)，字段约定在[输出字段](appendix/output-fields.md)。

**范围。** 本文跟踪 DVD/CD 角度流水线及其镜像和 DIS 输出，并区分 CD 音轨计时与 CD 数据镜像生成。Blu-ray 和显式 CD-CLV 分派是边界情况：它们的"周期随半径变化"拟合不提供照片流程所需的角度 $u/v$ 契约，不能代入本文公式。[__main__.py · cmd_geo · L889–1003](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L889-L1003) [photo.py · photo_l · L143–150](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L143-L150) [disexport.py · export · L147–173](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L147-L173)

**证据规则。**
- 每条实现陈述都对应固定提交中的文件、具名符号和行号范围。
- 推导是从引用代码得到的数学关系，不声称这些代数步骤逐行出现在 Python 里。
- 参数表中"调整的影响"是数学或控制流后果，不是实测性能保证。
- 缺乏证据的内容标为 **【未在源码中确认】**。
- 历史基准结果只作历史证据，不冒充本次测量。
- [自检记录](appendix/self-checks.md)分别列出可执行数值检查、源码检查和（未做的）硬件验证。

**全文统一术语。**

| 术语 | 含义 | 不要与之混淆 |
|---|---|---|
| 阶段 1（计时标定） | §2–4：光驱计时 → 螺旋 $u,v$ → 修正 $\Phi$ | — |
| 阶段 2（照片配准） | §5–7：已刻检查盘照片 → $L$ | — |
| 沿轨偏移 $L$ | 通过的照片位移，沿轨道方向，单位 mm | 照片转角 $c_p$；计时截距 $c_t$ |
| 计时截距 $c_t$ | 阶梯拟合中参考/目标相位的自由常数（`Ladder.c`） | 样条系数 `c` |
| 角度修正 $\Phi(r)$ | 保存的样条，单位度，图片坐标中逆时针为正 | 照片残差曲线 |
| 阶梯点 | 一个被接受的阶梯目标 | 候选地址 |
| 弯曲模式 | 恒轨距拟合出现结构后的状态，使用临时 `Bend` 预测器 | 最终 $\Phi$ |
| 检查盘 / 检查图案 | 刻有已知图案、供阶段 2 使用的 DVD | 作品图像 |
| 读取器 v1 / v2 / 候选版 | 正式照片读取器与可选候选规则集 | — |
| 起点半径 $r_0$ | 信道位地址 $n=0$（LBA 0 起点）处的半径；源码也把 $u\,b$ 称为 inner radius | 物理盘缘 |

---

<a id="s1"></a>

## 1. 符号、单位与正负号

**输入 / 输出 / 目的。** 每个符号只定义一次并注明单位。信道位、扇区、圈在代码中都是无量纲计数，标签用于区分不同地址尺度。$u$、$v$ 是归一化比值，不是长度；换算成 mm 需要假定的信道位长度。[calib.py · theta · L97–102](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L97-L102) [calib.py · rate · L105–107](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L105-L107) [calib.py · CalLayout.u0 · L132–134](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L132-L134) [calib.py · CalLayout.v0 · L136–138](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L136-L138)

| 符号 / 源码名 | 含义 | 单位 / 约定 | 出处 |
|---|---|---|---|
| $\ell$ / `lba` | 逻辑块地址（起始扇区序号） | 扇区，不是字节 | [geo.py · Ladder._n_end · L191–201](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L191-L201) |
| $n, n_R, n_X$ | 信道位位置；参考、目标读的完成位置 | 信道位 | `_n_end`，§3.2 |
| $B_s$ | 该介质每扇区信道位数 | 位/扇区 | [calib.py · sector_bits · L92–94](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L92-L94) [cd.py · <module> · L26–35](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L26-L35) |
| $b$ / `bit_mm` | 假定信道位长度，`bit_nm * 1e-6` | mm/位 | [imagedisc.py · write_iso · L480–504](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L480-L504) |
| $r_0, p$ | 起点半径（$n=0$ 处）与恒定轨距 | mm；mm/圈 | [calib.py · CalLayout · L110–147](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L110-L147) |
| $u=r_0/b,\ v=p/b$ | 归一化起点半径与轨距 | 无量纲 | `CalLayout.u0/v0` |
| $S(n)=\sqrt{u^2+vn/\pi}$ | 以位长为单位的半径 | 无量纲 | [calib.py · theta · L97–102](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L97-L102) |
| $r(n)=bS(n)$ | 地址 $n$ 的物理半径 | mm | [imagedisc.py · _design_polar · L278–286](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L278-L286) |
| $\Theta(n)$ | 累计轨道角，从不取模 | rad，沿轨道方向增加 | `_design_polar`、`calib.theta` |
| $t_i, t_0, T$ | 相对 `base_ns` 的时间、拟合截距、主轴周期 | s | [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L73-L136) |
| $f, k_i$ | 试探频率；整数圈序号 | Hz；圈 | `estimate_period` |
| $\rho, \mu, \sigma_\alpha$ | 圆周合向量长度、平均相位、圆周标准差 | –；rad；rad | [analysis.py · circular_stats · L139–148](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L139-L148)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L169-L186) |
| $\phi_i, y_i, k_i$ | 实测圈内相位、展开相位、所选整圈数 | 保存为度，求解时为 rad；圈 | `geo.py:Ladder.measure/_add/fit`，§3.3 |
| $c_t$ / `Ladder.c` | 计时截距 | rad；保存为 `c_deg` | `Ladder.fit/result`，§3.4 |
| $\sigma_i, J, C$ | 相位不确定度、雅可比、参数协方差 | rad；各参数单位 | `Ladder.fit`，§3.4 |
| $\Phi(r)$ / `phi_deg` | 加到数据面绘图角上的角度修正 | 度；使用时换算为 rad | [imagedisc.py · Correction · L137–145](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L137-L145)<br>[imagedisc.py · SplineCorrection · L171–179](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L171-L179) [imagedisc.py · _design_polar · L278–286](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L278-L286) |
| $H$；$(x,y)$；$(x_{px},y_{px})$ | 单应矩阵；盘面坐标；图像坐标 | –；mm；px | `pcal.py:polar_sample/initial_h/refine_with_rings`，§5 |
| $\vartheta$ | 照片或绘图中的极角（不是 $\Theta$） | rad；平面 $y$ 向上，图像行向下 | `pcal.polar_sample`、`imagedisc._sample` |
| $G_q(r,\vartheta)$、$\hat P$ | 预处理后的 RGB 通道 $q$；目标模板（及其傅里叶变换） | 归一化；模板值 | `pcal.prepare_polar/_template_f/scan_L` |
| $k, N_\vartheta$ | 傅里叶阶数；角向采样数 | 计数 | `pcal.scan_L` |
| $L, d, u'$ | 沿轨偏移；对应的位平移；平移后的起点比值 | mm；位；– | [photo.py · shifted_u · L481–496](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L481-L496) |
| $c_p, t_x, t_y, a_2, b_2$ | 照片转角；平移项；二阶谐波项（以度保存为 `c2`、`s2`） | rad；mm；mm；rad；rad | `pcal.fit_votes`，§6.4 |
| $e_i, s_r, s_\tau, w_i$ | 残差；圆环与照片的稳健尺度；IRLS 权重 | mm（圆环）或 rad（照片）；同左；– | `pcal.refine_with_rings/fit_votes` |
| $r_i, r_o, x, h(x), p_0$ | DIS 内外半径、归一化半径、三次轨距形状、轨距尺度 | mm；mm；–；–；mm/圈 | [disexport.py · dis_angle_map · L32–46](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L32-L46) |

局部符号在首次出现处定义，只在所在小节有效。原文中一个字母代表多个量的地方，本文已改名，完整对照见[不一致清单 §N](appendix/discrepancies.md#n)。

**单位换算。**
- $\operatorname{rad}(a)=a\pi/180$，$\operatorname{deg}(a)=180a/\pi$。
- 时间戳：ns 差值 × $10^{-9}$ → s。摘要：s × $10^3$ → ms（周期），× $10^6$ → µs（抖动）。
- 圆周相位在插值和统计中保持 rad，保存时转为度。阶梯求解前把保存的度（相位和误差）转回 rad。
- 照片的像素坐标与 mm 坐标不能互换。

[analysis.py · PeriodFit.summary · L67–70](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L67-L70) [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L73-L136) [analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L189-L211)

**正负号规则。**

| 量 | 公式 | 位置 |
|---|---|---|
| 数据面绘图角 | $-\Theta + \operatorname{rad}(\Phi)$ | 原生写入器 |
| DIS 拟合的轨道角 | $\Theta - \operatorname{rad}(\Phi)$ | DIS 导出器 |
| 正 $L$ | 地址平移 $n \to n-d$（§8.2），不是额外的整体转角 | `shifted_u` |

前两者是同一修正映射的相反约定。[imagedisc.py · _design_polar · L278–286](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L278-L286) [disexport.py · target_angle · L49–56](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L49-L56) [photo.py · shifted_u · L481–496](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L481-L496)

---

<a id="s2"></a>

## 2. 阶段 1A：计时测量

**输入**：光驱中的已刻录盘。**输出**：每个目标地址的圈内相位（度）、SEM 与保留读数。**目的**：把主机侧的完成时间换算成某地址相对参考地址的角度。

### 2.1 观测的是什么

- 观测量是 **SCSI 命令完成后主机侧的时间戳**，不是光学传感器看到刻痕的时刻。
- Windows：`SptiDevice.execute` 用 `perf_counter_ns` 夹住 `DeviceIoControl`。Linux：`SgDevice.execute` 夹住 `SG_IO` ioctl。`ScsiResult` 携带起止两个时间戳。
- 命令耗时 = `(t_end_ns − t_start_ns)/1000` µs。周期拟合使用完成时间差 × $10^{-9}$ s。
- 探测封装请求 **5 s** 命令超时；不保证操作系统和光驱恰好在该时间取消。

对一个固定参考地址，模型为

$$
t_i = t_0 + k_i T + e_i,\qquad t_i=(t_{i,\mathrm{end,ns}}-t_{\mathrm{base,ns}})\,10^{-9}.
$$

$i$ 为可用参考读序号；$t_i, t_0, T, e_i$ 单位为秒；$k_i$ 是整数圈数，与地址 $n$ 无关。寻道或缓存驱逐会让 $k_i$ 出现跳跃。"剩余的地址相关延迟都能由相位截距或后续修正表示"作为硬件性质属于 **【未在源码中确认】**：代码只做筛查和拟合，不测量固件延迟。

入口有两条。复现 `geo` 时不能套用 `timing` 的统计方法或常数。

| 路径 | 步骤 | 门槛 |
|---|---|---|
| `timing`（诊断） | `setup → load_layout → cache_test → settle_spindle → period_test → phase_test`；未判为 CAV 时 CLI 跳过相位测试，除非给 `--force` | §2.6"诊断"列 |
| `geo`（重建） | 构造 `TimingProbe`，但使用 `Ladder.check_rotation`、`Ladder.settle`、`Ladder.measure` | §2.6"geo"列，更严格 |

**出处**：[spti.py · SptiDevice.execute · L136–167](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/spti.py#L136-L167) [sg.py · SgDevice.execute · L173–221](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/sg.py#L173-L221) [scsi.py · ScsiResult.duration_us · L70–72](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/scsi.py#L70-L72) [scsi.py · execute_probe · L85–96](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/scsi.py#L85-L96) [analysis.py · estimate_period · L73–110](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L73-L110) [analysis.py · estimate_period · L112–136](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L112-L136) [analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L189-L211) [timing.py · TimingProbe.phase_test · L837–892](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L837-L892) [timing.py · TimingProbe.run · L894–912](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L894-L912) [__main__.py · cmd_timing · L685–741](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L685-L741) [geo.py · Ladder.run · L717–789](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L717-L789) [geo.py · Ladder.settle · L314–330](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L314-L330) [geo.py · Ladder.measure · L332–359](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L332-L359)

### 2.2 可读性、读命令与保留地址

**准备。**
- `TimingProbe.setup` 检查就绪状态、介质 profile、容量、轨道表和已记录范围。
- 确认的记录末端可以缩小可用范围；无法确认记录长度的开放盘会停止。
- 未记录或容量很短的 BD 可查询 `GET PERFORMANCE`；这个回退不代表所有空白盘都能测。
- 可用 `last_lba` 至少为 **1000**。"容量"指可读的记录长度，不是几何总长或空白盘可写容量。

**读命令。**

| 情况 | 命令 | 每扇区分配字节 |
|---|---|---|
| 数据盘，`auto` | `READ(12)`；仅在 sense key `5`（非法请求）时回退到 `READ(10)`，介质错误不回退 | 2048 |
| 音轨（经 `geo` 的 `cd_audio` 选项走 CD-DA） | `READ CD` | 2352 |

`READ(10)`/`READ(12)` 的 FUA 位是 CDB 第 1 字节的 `0x08`；`read_cd` 没有 FUA 参数。请求速度会发送 `SET CD SPEED`；记录的结果只证明请求已发出，不证明转速模式已改变。

**保留地址。**
- 目标按介质块对齐，并限制在允许范围内。
- `safe_ranges` 排除身份、标签、保留区，保护距离为 `max(3000, sectors_per_read + block_sectors + extra_guard)` 扇区。
- 计时地址与排除区相交时，`_read` 直接拒绝，不会偷偷改 LBA。
- `load_identity_layout` 即使遇到旧的或不可读的副本也保留身份块；`load_layout` 可排除 DVD 标签所在外圈。
- 这些排除必须传到重建：样本的地址本身就是观测的一部分。

**错误计数。**

| 阶段 | 规则 |
|---|---|
| 预热 | 依次尝试 `last_lba` 的 **0、0.25、0.5、0.75、1、0.05** 倍；**3** 次介质错误，或介质错误与已识别主机 I/O 失败合计 3 次即停止 |
| 已识别主机错误 | Windows **121 / 1117 / 1460**；POSIX `EIO` / `ETIMEDOUT` |
| 读取期间 | 一次成功同时清零两个计数；介质错误累加一个，not-ready 累加另一个 |
| 停止阈值 | **8** 次介质错误；**100** 次装载读（是次数，不是秒） |
| 盘片取出 | 立即处理 |

**出处**：[timing.py · TimingProbe.setup · L347–492](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L347-L492) [timing.py · TimingProbe.setup · L401–436](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L401-L436) [timing.py · TimingProbe.setup · L438–467](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L438-L467) [timing.py · TimingProbe._read · L180–201](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L180-L201) [mmc.py · read10 · L71–72](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/mmc.py#L71-L72) [__main__.py · _build_parser · L2624–2658](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L2624-L2658) [timing.py · TimingProbe.safe_ranges · L249–257](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L249-L257) [timing.py · TimingProbe.load_identity_layout · L269–289](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L269-L289) [timing.py · TimingProbe.load_layout · L494–532](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L494-L532) [timing.py · TimingProbe.setup · L471–492](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L471-L492) [timing.py · TimingProbe._watch · L210–231](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L210-L231) [timing.py · <module> · L61–80](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L61-L80)

### 2.3 缓存判别与策略顺序

在安全的中部地址，`cache_test(reads=40)` 先计时普通重复读。设 $P$、$F$ 为普通读和 FUA 读的中位耗时（µs）；$C_0 = 3000$ µs；比值阈值 $\kappa = 3$。

- `FUA_reads_media`（`READ CD` 除外）：$F \ge C_0$ **且**全部 FUA 读成功。
- 普通读判为"缓存"：$P < C_0$，或 FUA 通过且 $F \ge \kappa P$。
- 这是代码实现的判别器，不是固件层面绕过缓存的证明。

策略按以下顺序选择：

| 条件 | 策略 | 每次计时读之前 / 之时 |
|---|---|---|
| 普通读未判为缓存 | `plain` | 随机等待，普通读 |
| 普通读有缓存，FUA 通过 | `fua` | 随机等待，FUA 读 |
| 普通读有缓存，FUA 失败，flush 检查通过 | `flush` | 随机等待，零长度 `READ(12)+FUA`，普通读 |
| 以上都不满足 | `evict` | 随机等待，驱逐读，普通读 |

- 只有普通读有缓存且 FUA 未被接受时才做 flush 实验。flush 后普通读中位耗时 ≥ `cache_hit_us` 且全部成功才算通过。
- 驱逐从盘片比例 **0.6** 开始，遍历 **32768 扇区**的循环区域，数据命令每块 **32** 扇区、`READ CD` 每块 **27** 扇区，直到读满 `evict_sectors`（默认 **1024**）。按整块读取，实际数量可能超过预算。

**CD-DA。** `_cache_test_audio` 在计时读之前依次尝试 **1、2、4** 次远处读。
- 第一个远处 LBA 约在盘片三分之一远处；之后每次再隔 **5000** 扇区。
- 即使普通重复读看起来没缓存，也使用已接受的远处读策略，以免相邻目标落进预读窗口。
- 远处读后中位耗时 $D \ge 3000$ µs、$D \ge 3P$ 且全部成功，才确立慢读分支。
- 快慢两组可区分时，可用耗时阈值改为 $\max(3000, \sqrt{PD})$ µs。
- 远处读不能解决缓存时再试驱逐，可能带警告保留 `evict`。
- 通用非音轨 `READ CD` 分支在普通耗时不显示缓存时，也会比较驱逐后的耗时。

**逐读过滤（`_usable`）。** 失败读一律丢弃。对 `flush`、`evict`、`far`，还丢弃短于 `cache_hit_us` 的成功读；`plain`/`fua` 只看是否成功。因此策略名并不能证明每个样本都来自盘面。源码注释称丢样本"never biases the phase"，过滤代码本身没有证明这一点；相位相关延迟下没有选择偏差属于 **【未在源码中确认】**。

**出处**：[timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L534-L592) [timing.py · <module> · L31–44](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L31-L44) [timing.py · TimingProbe._flush · L237–242](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L237-L242) [timing.py · TimingProbe._measure · L322–335](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L322-L335) [timing.py · TimingProbe._evict · L301–309](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L301-L309) [timing.py · TimingProbe.__init__ · L130–167](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L130-L167) [timing.py · TimingProbe._cache_test_audio · L642–691](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L642-L691) [timing.py · TimingProbe._far_lba · L291–295](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L291-L295)

### 2.4 随机等待与预读检测

**随机等待。** `_pause` 用独立的 `random.Random(seed)` 在 `[0, host_delay_s]` 内均匀抽样，默认种子 **1**。
- 初始上限：DVD **25 ms**，CD/BD 的 CLI 默认 **35 ms**。
- 周期稳定后，`cover_one_turn(T)` 把上限提高到 $\max(\text{上限}, 1.25T)$ 秒。这能减轻固定整数倍别名，但不证明基频唯一。
- 顺序：`far` 先远处读再等待；`evict` 先等待再驱逐。

**预读检测。** `read_ahead_hits` 检查参考/目标读对。设候选一圈时长为 $U$（µs）：

$$
D_{\mathrm{fast}}=\min\!\left(\tfrac U2,\ \max\!\left(3000,\tfrac U3\right)\right),\quad
\Delta_j=\frac{t_{X,j,\mathrm{end,ns}}-t_{R,j,\mathrm{end,ns}}}{1000},\quad
S_\Delta=\max_j\left|\operatorname{wrap}_{[-U/2,U/2)}(\Delta_j-\Delta_0)\right|.
$$

判为预读需同时满足：
- 至少 **4** 对尝试；
- 全部读对中至少 **75 %** 的参考和目标都成功，且目标耗时 $< D_{\mathrm{fast}}$；
- **只在快读对上**计算的 $S_\Delta > U/6$。

$\Delta_0$ 是第一个保留快读对的偏移，不是拟合中心。除比例外各量单位均为 µs。这个检测区分"快速但跟随主机等待"的回复与"快速且保持固定主轴相位"的盘面读。

**初始诊断。**
- 扫描间距：CD **2、8、16、24、32、64**；DVD **16、32、64、96、128、256** 扇区，主机等待取 $0, U/4, U/2, 3U/4$；目标地址含向上对齐的读跨度。
- 受影响目标在 FUA 下稳定时，**4** 对成功确认读且跨度 $< U/8$ 即切换为 `fua`。
- **此初始检查中名为 `turn_us` 的参数实际上是普通读中位耗时 $P$**，因为 `cache_test` 发生在周期稳定之前。
- 后续 `phase_test` / `Ladder.measure` 使用拟合周期（$T \cdot 10^6$），检测到预读即停止。

**出处**：[timing.py · TimingProbe._pause · L311–320](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L311-L320) [timing.py · TimingProbe.cover_one_turn · L693–695](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L693-L695) [timing.py · TimingProbe.__init__ · L130–167](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L130-L167) [__main__.py · _build_parser · L2983–3000](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L2983-L3000) [timing.py · TimingProbe._measure · L322–335](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L322-L335) [timing.py · read_ahead_hits · L111–120](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L111-L120) [timing.py · <module> · L31–44](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L31-L44) [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L534-L592) [timing.py · TimingProbe._check_read_ahead · L594–640](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L594-L640) [timing.py · TimingProbe.phase_test · L837–892](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L837-L892) [geo.py · Ladder.measure · L332–359](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L332-L359)

### 2.5 周期估计

以 `base_ns` 为原点的完成时间，用归一化复数幅值评分（是幅值，**不是**平方）：

$$
\mathcal C(f)=\frac1N\left|\sum_{i=1}^{N}\exp(\mathrm i\,2\pi f t_i)\right|.
$$

$f$ 单位 Hz，$t_i$ 单位 s，$2\pi f t_i$ 为 rad，$\mathcal C$ 无量纲。时间戳少于 **5** 个，或首末跨度非正，返回 `None`。

**搜索。**
1. $\Delta t = t_{\text{last}}-t_{\text{first}}$，$\delta f = 1/(8\Delta t)$。无先验时搜索 $[1/0.4,\ 1/0.003]$ Hz。若需超过 **200000** 个间隔，令 $\delta f$ = 频宽 / 200000。`_best_in` 实际使用 `max(2, int(width/δf)+1)` 个含两端点的均匀样本。
2. 对最佳频率细化 **3** 轮：在 $[f-\delta f, f+\delta f]$ 内以请求步长 $\delta f/20$ 扫描，然后 $\delta f$ 除以 **10**。
3. 无先验时，再细化 $f_{\text{best}}/k$，$k = 2\ldots12$，中心低于搜索下界即停止。有先验 $T_{\text{prior}}$ 时，改搜以 $k/T_{\text{prior}}$（$k=1,2,3$）为中心的三个窗口，相对半宽 `prior_window`（默认 **0.05**；`geo` 传 **0.02**）。这是频率窗口，不是周期的 ±5 % / ±2 %。
4. 在相干度 ≥ 最佳候选 **0.9** 倍的候选中取**最低频率**（最长周期）。这偏向基频，但仍可能留下整圈别名。

**整数时间回归。** 从该周期和 $t_0 = 0$ 开始，执行 **3** 轮。对保留集 $\mathcal K$ 令 $k_i = \operatorname{round}((t_i-t_0)/T)$，分母为正时更新

$$
T\leftarrow\frac{\sum_{i\in\mathcal K}(k_i-\bar k)(t_i-\bar t)}{\sum_{i\in\mathcal K}(k_i-\bar k)^2},\qquad t_0\leftarrow\bar t-T\bar k .
$$

再对**所有原始样本**计算

$$
e_i=t_i-t_0-\operatorname{round}\!\left(\frac{t_i-t_0}{T}\right)T,\quad
m_e=\operatorname{median}_{\mathcal K}e_i,\quad
s_e=1.4826\,\operatorname{median}_{\mathcal K}|e_i-m_e| .
$$

- 下一轮 $\mathcal K$ = 满足 $|e_i-m_e| \le \max(5s_e,\ 20\cdot10^{-6}\,\mathrm s)$ 的全部索引；被剔除的点可以重新进入。
- 剩余少于 **4** 个时恢复全部索引并退出，之后不再补拟合。
- 最终散布用总体标准差（`statistics.pstdev`，分母 $N$）。

**摘要值。**
- `PeriodFit.coherence` 是回归**之前**所选频率的 $\mathcal C$，不会在最终周期处重算。
- `rpm = 60/T`，`jitter_us = 10^6 σ_t`，`jitter_deg = 360 σ_t / T`。
- 保存时舍入：`period_ms` 5 位小数；`rpm`、`jitter_us` 2 位；`coherence` 4 位；`jitter_deg` 3 位。内存数组保持完整精度。

**出处**：[analysis.py · coherence · L21–26](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L21-L26) [analysis.py · estimate_period · L73–110](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L73-L110) [analysis.py · _best_in · L29–37](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L29-L37) [analysis.py · _refine · L40–44](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L40-L44) [geo.py · Ladder._ref_period · L268–270](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L268-L270) [analysis.py · <module> · L17–18](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L17-L18) [analysis.py · estimate_period · L112–136](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L112-L136) [analysis.py · PeriodFit.summary · L67–70](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L67-L70)

### 2.6 转动模式与稳速门槛

诊断路径与重建路径门槛不同：

| 检查 | `timing`（诊断） | `geo`（重建） |
|---|---|---|
| 转动测量区 | 盘片比例 **0.05、0.5、0.95**，每区 **60** 读 | 允许的内、外地址，且先验半径比 ≥ **1.1** 时才比较 |
| 每区读数 | 60 | **2 轮 × 24 读**，只拟合第 2 轮 |
| 测量区可用条件 | 相干度 $> 0.5$ | ≥ **8** 个可用样本且相干度 $\ge 0.8$ |
| CAV | $\max T/\min T < 1.03$ | 偏差在 **5 %** 内；能折回容差的整数别名记为 `alias_turns` |
| CLV | 外/内周期比与名义外/内半径比相差 **12 %** 以内，否则为 mixed | 仅当 $\vert q_r-\operatorname{round}(q_r)\vert /q_r \ge 0.03$ **且** $\vert q_T-q_r\vert /q_r < 0.03$ 时判 CLV 并拒绝 |
| 某区缺失或不清晰 | 转动模式为 `unknown` | 预检不明确时直接返回，不声明有效 |
| 稳速 | `settle_spindle`：中部最多 **15** 轮 × **16** 读；≥ **8** 个可用；连续两次拟合相干度 $> 0.9$ 且相对变化 $< 0.002$ | `Ladder.settle`：**10** 轮 × **16** 次参考读；≥ **8** 个可用；连续两次相干度 $> 0.95$；变化 $< 0.002$ |
| 稳速轮数耗尽 | 记录 `steady=false` 并警告，不抛异常 | 抛出错误 |

$q_r$ = 预期半径比，$q_T$ = 实测周期比（均无量纲）。排除近整数的对象是**预期**半径比。

**诊断路径的附加规则。**
- 整圈倍数：某区周期与最短清晰周期的 $k\ge2$ 倍相差在 **0.003** 相对误差内时，以最短周期为先验重拟合；重拟合同样满足容差且相干度 $> 0.5$ 才接受，原完成周期与倍数另行保存。
- 选中 FUA 时记录 **8** 次无等待读。判为 CAV 时，其中位耗时 / 各区周期中位数距最近整数须在 **0.1 圈**内，否则 `_check_period` 拒绝。

**`Ladder.measure` 的块门槛。** ≥ **8** 个可用参考和 ≥ **8** 个可用目标时间戳；相干度 $\ge 0.93$；本地周期相对变化 $\le 0.002$；剔除后目标标准差 $\le 30°$。成功块更新 `self.T`（跟踪慢漂移）；失败块重新稳速后再试一次。

**Windows 定时器别名。** 两条路径都拒绝 `plain`/`evict` 下与 $15.625/k$ ms（$k \in \{1,2,3\}$）相差不到 **0.15 ms** 的周期。

**出处**：[timing.py · <module> · L31–44](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L31-L44) [timing.py · TimingProbe.period_test · L719–749](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L719-L749) [timing.py · TimingProbe._classify · L816–835](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L816-L835) [timing.py · TimingProbe._resolve_multiples · L751–773](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L751-L773) [timing.py · TimingProbe.settle_spindle · L697–717](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L697-L717) [timing.py · TimingProbe._check_period · L775–795](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L775-L795) [geo.py · Ladder.check_rotation · L275–312](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L275-L312) [geo.py · looks_clv · L108–111](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L108-L111) [geo.py · <module> · L63–101](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L63-L101) [geo.py · Ladder.settle · L314–330](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L314-L330) [geo.py · Ladder.measure · L332–359](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L332-L359) [geo.py · Ladder._measure_retry · L361–370](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L361-L370) [timing.py · TimingProbe.reject_fake_period · L797–804](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L797-L804)

### 2.7 目标相位与圆周统计

**读取顺序。** `R, X, R, X, …`；最后一个目标后不自动追加参考读。只有可用的参考完成时刻进入本地周期拟合。

**扣除漂移后的相位。** 令 $\hat e_R(t_X)$ 为保留参考残差在目标时刻的线性插值（秒）；超出首末保留参考时刻时取端点残差（所以最后一个目标可能用端点常值）。被参考 $(t_a,e_a)$、$(t_b,e_b)$ 夹住时，$\hat e_R = e_a + (e_b-e_a)(t_X-t_a)/(t_b-t_a)$。

$$
\alpha_X=\left[2\pi\left(\left(\frac{t_X-t_0}{T}\bmod1\right)-\frac{\hat e_R(t_X)}{T}\right)\right]\bmod2\pi\quad\in[0,2\pi).
$$

它只扣除线性插值的参考残差，不能消除任意速度变化或地址相关延迟。

**圆周统计**（$\alpha_j$ 为 rad）：$z=N^{-1}\sum e^{\mathrm i\alpha_j}$，$\rho=|z|$，$\mu=\operatorname{atan2}(\operatorname{Im}z,\operatorname{Re}z)\bmod 2\pi$，$\sigma_\alpha=\sqrt{-2\ln\rho}$（$\rho=0$ 时为 $\infty$）。$\operatorname{wrap}_\pi(a)=(a+\pi)\bmod2\pi-\pi\in[-\pi,\pi)$。空输入不给估计。

**`geo` 的稳健中心与剔除：**

$$
m_\alpha=\mu+\operatorname{median}_j\operatorname{wrap}_\pi(\alpha_j-\mu),\quad
\delta_j=\operatorname{wrap}_\pi(\alpha_j-m_\alpha),\quad
s_\alpha=1.4826\operatorname{median}_j|\delta_j|,\quad
|\delta_j|\le\max(4s_\alpha,\ 1.5\pi/180).
$$

（$1.5\pi/180$ 即 1.5° 换算为 rad。）然后对保留的 $M$ 个角度：
- 重新计算圆平均与散布，乘 $180/\pi$；`sem_deg` = $(180/\pi)\,\sigma_\alpha/\sqrt M$；
- `mean_deg`、`std_deg`、`sem_deg` 先舍入到 **0.001°**，再交给 `Ladder.measure`；
- 拟合输入 `sigma_deg = max(sem_deg, 0.2°)`：这是权重/噪声下限，不是精度保证。

`timing.phase_test` 则以初始圆平均为中心，按 $\max(5\,\mathrm{MAD}, 1°)$ 剔除。

**局限。** 平均相位只在一圈内有意义；§3 指定整圈数并拟合 $c_t$（rad）。`sem_deg` 不包含共享参考误差、模型偏差、状态变化或整圈数选错；这些由其他检查处理。SEM 具有普适统计覆盖率属于 **【未在源码中确认】**。

**序列化边界。** 内存中的均值在 $[0,2\pi)$，但转度并舍入后可能得到 `mean_deg = 360.0`（例如输入 359°、0°、1°）。下游应按模 360° 处理。

**出处**：[timing.py · TimingProbe.phase_test · L837–892](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L837-L892) [geo.py · Ladder.measure · L332–359](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L332-L359) [analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L189-L211) [analysis.py · circular_stats · L139–148](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L139-L148) [analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L169-L186) [analysis.py · robust_circular_mean · L155–166](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L155-L166) [analysis.py · estimate_period · L112–136](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L112-L136)

---

<a id="s3"></a>

## 3. 阶段 1B：螺旋重建

**输入**：各目标地址相对参考的圈内相位 $\phi_i$（度）及其不确定度。**输出**：归一化螺旋 $u, v$、计时截距 $c_t$、条件协方差、覆盖范围和结束状态。**目的**：安全地展开整圈数，并拟合恒轨距螺旋。

### 3.1 模型与可辨识性

拟合参数：$u$（归一化起点半径）、$v$（归一化轨距）、$c_t$（rad）。取 $b = 10^{-6}b_{\mathrm{nm}}$ mm/位，$p = 10^{-3}p_{\mathrm{µm}}$ mm/圈，$u=r_0/b$，$v=p/b$：

$$
S(n)=\sqrt{u^2+\frac{vn}{\pi}},\qquad r(n)=bS(n),\qquad
\Theta(n;u,v)=\frac{2\pi}{v}\bigl[S(n)-u\bigr]=\frac{2n}{S(n)+u},\qquad
\frac{d\Theta}{dn}=\frac1{S(n)} .
$$

$\Theta$ 为 rad；$d\Theta/dn$ 为 rad/位。代码用第二种角度形式（避免相近大数相减）。$c_t$ 只拟合相对计时，从不加进图像的轨道映射。

**推导。** 恒轨距：$dr/d\Theta = p/2\pi$。薄轨近似：$ds \simeq r\,d\Theta$，且 $ds = b\,dn$。于是 $r\,dr = (pb/2\pi)\,dn$，积分得 $r^2-r_0^2 = pbn/\pi$，归一化即 $S(n)$。把 $S-u$ 有理化为 $(vn/\pi)/(S+u)$，两种角度形式相同。精确的阿基米德弧长元 $ds=\sqrt{r^2+(p/2\pi)^2}\,d\Theta$ **不是** `calib.theta` 计算的量。这是对代码的推导，不是额外算法。

**尺度不可辨识。** 把 $(r_0,p,b)$ 同乘 $\lambda$，所有角度不变。所以报告的 $r_0=ub$、$p=vb$ 用的是假定位长；协方差小并不等于测到了位长。报告保存 `bit_nm_assumed` 和这条说明。

**出处**：[calib.py · theta · L97–102](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L97-L102) [calib.py · rate · L105–107](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L105-L107) [calib.py · CalLayout.u0 · L132–134](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L132-L134) [calib.py · CalLayout.v0 · L136–138](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L136-L138) [geo.py · Ladder._fit_radius · L223–224](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L223-L224) [geo.py · Ladder.fit · L374–403](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L374-L403) [geometry.py · Spiral.radius · L24–25](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geometry.py#L24-L25) [geometry.py · Spiral.angle · L27–29](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geometry.py#L27-L29) [docs/AUTO_CALIBRATION_EXPLAINED.md · §3 thin-track derivation · L184–203](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/AUTO_CALIBRATION_EXPLAINED.md#L184-L203) [calscan.py · _report · L311–340](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calscan.py#L311-L340)

### 3.2 读完成坐标

拟合坐标是建模的**读完成位置**，不是所请求扇区第一个用户位。$\ell$ = 从零开始的 LBA；$q_{\mathrm{CD}}$ = CD 数据辅助函数的扇区数（阶梯用 1）；$\delta_s$ = DVD 完成偏移（扇区）；$x_a$ = CD-DA 读取偏移（音频字节）。

| 路径 | $n_{\mathrm{end}}(\ell)$（信道位） | 原点与出处 |
|---|---|---|
| DVD | $[16(\lfloor\ell/16\rfloor+1)+\delta_s]\cdot38688$ | ECC 块末端加可选扇区偏移 [geo.py · Ladder._n_end · L191–201](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L191-L201) [calib.py · SECTOR_BITS · L44](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L44) |
| CD 数据 | $[(\ell+q_{\mathrm{CD}})\cdot98+108]\cdot588$ | CIRC 尾部是弧长偏移，不是固定角度；真实固件原点明确未测 [cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L184-L194) |
| CD-DA | $(\ell+1)\cdot57624-x_a\cdot(57624/2352)$ | 录制音频流扇区末端；$57624/2352=24.5$ 位/音频字节 [geo.py · Ladder._n_end · L191–198](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L191-L198) [cd.py · <module> · L26–35](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L26-L35) |
| BD（角度） | $32(\lfloor\ell/32\rfloor+1)\cdot(962136/32)$ | 32 扇区记录单元末端 [geo.py · BD_SECTOR_PER_UNIT · L50](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L50)<br>[geo.py · BD_SECTOR_BITS · L51](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L51) [geo.py · Ladder._n_end · L198–201](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L198-L201) |

**BD 与 CLV 边界。** 普通 BD 运行先走独立 CLV 路径。若该探测发现恒角速度，`_geo_clv` 设置内部标记 `args.bd_angular` 并转交角度阶梯，把默认单扇区请求改为 32 扇区。没有公开的 `--bd-angular` 选项。`--cd-clv` 同样选择基于周期的路径，不是本阶梯。

**出处**：[geo.py · Ladder._n_end · L191–201](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L191-L201) [cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L184-L194) [__main__.py · _geo_clv · L376–383](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L376-L383) [__main__.py · cmd_geo · L955–965](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L955-L965)

### 3.3 初始化与整圈展开

**参考点与范围。**
- 完成准备、缓存策略、可读区发现、转动检查和稳速后，参考点默认取可读跨度中点（落在间隙时取最近可读区间中心）。
- 显式参考和所有候选都夹到可读区间内并按块对齐。
- 默认初始范围（last LBA 比例）：DVD/CD 数据 **1–98 %**，CD 音频 **1.25–99 %**，角度 BD **3–85 %**；元数据保留区与 DVD 随机内容发现可能进一步缩小。

**前两个目标。** 距参考 $1.5$、$4$ 圈（DVD/角度 BD）或 $0.5$、$1.5$ 圈（CD）。`_lba_at_turns` 计算 $\Theta_x=\Theta(n_R)+2\pi\,\Delta K$、$S_x = u+v\Theta_x/2\pi$、$n_x=\pi(S_x^2-u^2)/v$，再按介质的完成约定反解（$\Delta K$ = 带符号圈数）。夹紧后与已有点重复则反向；两侧都没空间则停止。

**展开。** 第一个相位用"观测 − 预测"折回 $[-180,180)$° 后转为 rad，初始化 $c_t$。之后，设 $\phi_i$ 为实测圈内相位、$\hat y_i$ 为当前预测（均为度）：

$$
k_i=\operatorname{round}\!\left(\frac{\hat y_i-\phi_i}{360}\right),\qquad y_i^{\circ}=\phi_i+360\,k_i .
$$

`Ladder.fit` 把 $y_i^\circ$ 和 $\sigma_i^\circ$ 转成 rad。预测误差加观测误差严格小于半圈时，最近分支一定正确；25° 门槛是工程判据，不是该误差的上界。

**出处**：[geo.py · Ladder.run · L717–789](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L717-L789) [geo.py · Ladder._allowed · L253–264](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L253-L264) [geo.py · Ladder._random_parts · L688–708](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L688-L708) [geo.py · Ladder.__init__ · L160–165](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L160-L165) [geo.py · Ladder._lba_at_turns · L203–217](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L203-L217) [geo.py · Ladder._measure_ladder · L791–820](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L791-L820) [geo.py · Ladder._measure_ladder · L809–813](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L809-L813) [geo.py · Ladder._add · L440–444](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L440-L444) [geo.py · Ladder.fit · L374–378](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L374-L378) [geo.py · SAFE_DEG · L55](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L55)

### 3.4 加权 Gauss–Newton 拟合

目标 $i$ 的模型：$m_i(u,v,c_t)=\Theta(n_i)-\Theta(n_R)+c_t$（rad）。先验尺度 $s_u=\alpha_u u_0$、$s_v=\alpha_v v_0$，$u_0, v_0$ 为标称值。目标函数：

$$
Q=\sum_{i=1}^{N}\left(\frac{y_i-m_i}{\sigma_i}\right)^2+\left(\frac{u-u_0}{s_u}\right)^2+\left(\frac{v-v_0}{s_v}\right)^2 .
$$

- $y_i, m_i, \sigma_i, c_t$ 均为 rad；$c_t$ 没有先验行。
- $(\alpha_u,\alpha_v)$：DVD/角度 BD 为 **(0.01, 0.03)**；CD 为 **(0.08, 0.15)**。
- 原始相位 SEM 变成权重前先加 **0.2°** 下限。

**雅可比。**

$$
\Theta_u=-\frac{2n}{S(S+u)},\qquad \Theta_v=-\frac{n^2}{\pi S(S+u)^2}.
$$

- 每行 $J_i=[\Theta_u(n_i)-\Theta_u(n_R),\ \Theta_v(n_i)-\Theta_v(n_R),\ 1]/\sigma_i$；先验行 $(1/s_u,0,0)$、$(0,1/s_v,0)$，残差 $(u_0-u)/s_u$、$(v_0-v)/s_v$。
- 列范数 $a_j$；`numpy.linalg.lstsq` 解 $(J\,\mathrm{diag}(a)^{-1})z \simeq r$；$\beta=(u,v,c_t)$ 更新 $\Delta\beta_j = z_j/a_j$。
- 最多 **15** 轮，或所有 $|\Delta\beta_j a_j| < 10^{-9}$ 时停止。

**拟合质量与协方差。**
- 报告的 $\chi^2=\sum_i[(y_i-m_i)/\sigma_i]^2$ 不含先验；$\nu=\max(1,N-3)$。
- $C\simeq(J^{\mathsf T}J)^{-1}\max(1,\chi^2/\nu)$，含先验行。
- 精确复现：$J$ 及其缩放来自最后一次更新**之前**；残差在更新后重算。协方差没有在最终参数处刷新。
- $C$ 是局部、条件性的，不约束共享计时误差、模型偏差、错误整数分支或采样点之间的行为。

**预测与规划。**
- 新点：$\mathbf g=[\Theta_u(n)-\Theta_u(n_R),\ \Theta_v(n)-\Theta_v(n_R),\ 1]$，$\sigma^\circ_{\mathrm{pred}}=180\sqrt{\max(\mathbf gC\mathbf g^{\mathsf T},0)}/\pi$。跨可读范围的角度用导数之差，$c_t$ 分量为零。
- 候选点（导数行 $\mathbf g_c$，预期标准差 $s_c$ = 已接受 `sigma_deg` 中位数，转为 rad）的预期效果：

$$
C_{\mathrm{new}}=C-\frac{(C\mathbf g_c)(C\mathbf g_c)^{\mathsf T}}{s_c^2+\mathbf g_c^{\mathsf T}C\mathbf g_c},\qquad
V_{\mathrm{span,new}}=\mathbf g_{\mathrm{span}}C_{\mathrm{new}}\mathbf g_{\mathrm{span}}^{\mathsf T}\ \ [\mathrm{rad}^2].
$$

这是读盘前的信息增益预测，不是实际读取。弯曲模式下预测不确定度改用 `Bend` 包络（§4.2）而不是 $C$。

**出处**：[geo.py · Ladder.__init__ · L151–172](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L151-L172) [geo.py · Ladder.measure · L353–359](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L353-L359) [geo.py · Ladder.fit · L374–400](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L374-L400) [calscan.py · _dtheta · L50–53](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calscan.py#L50-L53) [geo.py · Ladder.fit · L379–392](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L379-L392) [geo.py · Ladder.fit · L379–411](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L379-L411) [geo.py · Ladder.coverage · L1431–1443](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1431-L1443) [geo.py · Ladder._sigma_pred_deg · L226–234](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L226-L234) [geo.py · Ladder._span_variance_after · L236–251](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L236-L251)

### 3.5 候选点、桥接与停止条件

**候选。** 可读跨度内 40 个均匀 LBA，加上 $k=0\ldots17$ 的 $\pm2^k$ 圈位置，再按范围和块约束。普通间距：DVD/角度 BD ≥ **4000** 扇区，CD ≥ **64**。弯曲模式下，在已接受点周围加 **{−1, −0.5, −0.25, 0.25, 0.5, 1} mm** 的半径偏移候选。

**选择（确定性）。**

| 情况 | 选择 |
|---|---|
| 弯曲模式 | 若有，选测量边缘之外的安全点；否则填最大半径间隙 |
| 无弯曲，全部候选安全 | 加点前若 `len(targets) % 3 == 0`，填最大 LBA 间隙（目标 4、7、10……）；否则选预测跨度方差最小者 |
| 只有部分安全 | 距参考最远（按信道位距离）的安全候选 |
| 没有 $\sigma_{\mathrm{pred}} < 25°$ 的候选 | 把间距放宽到一个块，找安全桥；仍无则停止 |

当前代码没有让 DVD 选不安全点的例外。

**创新量门槛。** $I_i=|\operatorname{wrap}_{180}(\phi_i-\hat y_i)|$（度）。已接受 ≥ 7 点时：

$$
I_{\mathrm{lim}}=\min\Bigl\{90°,\ \max\bigl[25°,\ 3\sqrt{(\sigma^\circ_{\mathrm{pred}})^2+(\sigma^\circ_i)^2}\bigr]\Bigr\};
$$

此前 $I_{\mathrm{lim}} = 90°$。超限的点不进拟合：记录一次预测检查，在它与最近已接受阶梯点之间按 LBA 中点插桥，并不断对半靠近直到安全。对半无进展或重复已拒绝的候选 → 以 `unwrap_ambiguous` 停止。

**进入弯曲与中止。**
- 重新拟合后首次发现弯曲，或触发 LOO 高卡方特例（§4.1），会撤销最新的可疑阶梯点、还原参数并在没有它的情况下重拟合。`Bend` 预测器只用剩余点建立，再通过更近的桥接点接近被拒点。可疑点永远不会用自己证明自己的圈数。
- 弯曲模式把较小的目标预算提高到 **64**。
- 恒轨距拟合在 $\chi^2/\nu >$ `chi2_abort`（默认 **25**）或最大残差 > **90°** 时停止。无论是否弯曲，新展开创新量 > **90°** 都停止。这些检查不能证明每个整数分支都对。

**结束状态。** 循环结束仍可能是 `candidates_exhausted`、`coverage_incomplete`、`partial_readable`、`correction_incomplete` 或 `correction_unvalidated`。用完目标预算不等于覆盖证明。新运行以歧义结束、且没给 `--ref-lba` 或续测来源时，CLI 依次以参考比例 **0.435、0.30、0.60** 重测；这是新的测量，不是给同一记录换整数标签。

**出处**：[geo.py · Ladder.__init__ · L161–165](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L161-L165) [geo.py · Ladder._candidates · L415–438](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L415-L438) [geo.py · Ladder._measure_ladder · L826–860](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L826-L860) [geo.py · Ladder._measure_ladder · L861–895](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L861-L895) [geo.py · Ladder._measure_ladder · L896–940](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L896-L940) [geo.py · Ladder._measure_ladder · L942–962](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L942-L962) [geo.py · TURN_RETRY_FRACTIONS · L62](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L62) [__main__.py · cmd_geo · L1041–1051](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1041-L1051)

---

<a id="s4"></a>

## 4. 阶段 1C：半径相关的角度修正 Φ(r)

**输入**：§3 中显示出结构的恒轨距残差。**输出**：以度为单位的 B 样条 $\Phi(r)$（`correction.json`）、验证统计与状态。**目的**：捕捉单一恒轨距无法描述的部分，并在样条从未见过的半径上证明它。

### 4.1 触发条件

自动修正默认开启。`Ladder.fit` 仅在 `auto_correct` 为真、已有弯曲或 $\chi^2/\nu > 4$、且半径按 0.1 mm 舍入后至少有 **4** 个不同值时，进入或更新弯曲模式。普通首次检测还需通过 `varpitch.exceeds_noise`。

**检测器输入（除注明外均为度）。** 残差 $e_i$；`sigma_deg` $s_i$；保留读数 $N_i$（`used`，缺省 24）；`std_deg` $q_i$（缺省 $s_i\sqrt{N_i}$）。单读 SEM $\bar\sigma_i=q_i/\sqrt{N_i}$；噪声 $\eta_i=\max(s_i,\bar\sigma_i,\operatorname{median}\bar\sigma)$。按拟合半径 $r_i$（mm）排序；$\Delta r_i=r_{i+1}-r_i$；$z_i=e_i/\eta_i$。
- 合格邻点：$0.02 \le \Delta r_i \le 8$ mm。同号：$e_ie_{i+1}>0$。
- 幅度 $A_i=(|e_i|+|e_{i+1}|)/2$；个体证据 $Z^{\min}_i=\min(|z_i|,|z_{i+1}|)$；组合证据 $Z^{\mathrm{pair}}_i=|z_i+z_{i+1}|/\sqrt2$。

**判定步骤。**
1. 不满足以下全部则拒绝：≥ **7** 个目标；$\chi^2/\nu > 4$；半径跨度 ≥ **5 mm**；所有 $|e_i| < 90°$；$\operatorname{mean}(e_i^2) > \max(0.35^2,\ 4\operatorname{mean}(s_i^2))$ deg²。
2. 若 $\operatorname{median} q < 0.55°$（安静块）：存在合格同号邻点对满足 $A_i \ge 0.55°$、$Z^{\min}_i \ge 0.9$、$Z^{\mathrm{pair}}_i \ge 3.5$ 即判定，此分支直接返回。
3. 否则，陡峭特征：存在合格异号邻点对、两侧 $|e| \ge 4°$，且至少 3 个点满足 $|e_i| \ge \max(1°, 2\eta_i)$。
4. 否则，一般分支：
   - 在间距 ≤ 3 mm 的合格邻点上取局部比值 $h_i=|e_{i+1}-e_i|/\sqrt{\eta_i^2+\eta_{i+1}^2}$；至少 4 个时 $\lambda=\sqrt{\max(1,\operatorname{median}h/0.67449)}$，否则 $\lambda=1$；
   - $\tilde z_i=\operatorname{clip}(z_i,-3,3)$；合格邻点权重 $w_i=e^{-\Delta r_i/(3\,\mathrm{mm})}$，其余为 0；
   - $C_{\mathrm{sp}}=\max\!\left[0,\ \dfrac{\sum_iw_i\tilde z_i\tilde z_{i+1}}{\max\bigl(1,\sum_iw_i(\tilde z_i^2+\tilde z_{i+1}^2)/2\bigr)}\right]$；
   - 存在合格同号邻点对满足 $A_i+0.5°\cdot C_{\mathrm{sp}} \ge 1.2°$、$Z^{\min}_i \ge 1.3\lambda$、$Z^{\mathrm{pair}}_i \ge 3\lambda$ 即判定。

**仅 LOO 的首次弯曲入口。** 需要：自动修正与 LOO 都开启、尚无弯曲、$\chi^2/\nu >$ `chi2_abort`、最大残差 $< 20°$、新展开创新量 ≤ 90°、半径按 0.1 mm 至少 4 个不同值。构建预测器前先回滚新点。这不是无条件接受高卡方拟合。

**出处**：[geo.py · Ladder.__init__ · L115–131](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L115-L131) [geo.py · Ladder.fit · L404–411](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L404-L411) [varpitch.py · exceeds_noise · L25–50](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L25-L50) [varpitch.py · exceeds_noise · L25–33](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L25-L33) [varpitch.py · exceeds_noise · L54–55](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L54-L55) [varpitch.py · exceeds_noise · L57–62](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L57-L62) [varpitch.py · exceeds_noise · L64–78](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L64-L78) [geo.py · Ladder._measure_ladder · L900–926](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L900-L926)

### 4.2 临时 `Bend` 预测器

`Bend` 用来估计阶梯能安全延伸多远，**不是**最终交付的修正。
- 对 $(r_i,e_i,s_i)$ 排序；去掉与前一点相距 ≤ 0.02 mm 的点。
- 平滑样条 $B(r)$（度），权重 $1/s_i$，次数 $\min(3,M-1)$，平滑上界 $M$（$M$ = 保留点数）。
- 数据范围外用最近端点切线：$B(r)=B(r_e)+B'(r_e)(r-r_e)$。

延伸包络：$d_r$ = 到最近保留半径的距离，$o_r$ = 超出保留区间的距离（mm），$\eta_B=\operatorname{median}s_i$（度），$K_B=\max(60,\ 2\max_i|B''(r_i)|)$ deg/mm²（导数项仅在次数 ≥ 2 时使用）：

$$
\sigma_B(r)=\eta_B+K_B\,(o_r^2+0.15\,d_r^2)+(2\ \mathrm{mm}^{-1})\,\eta_B\,o_r .
$$

写出 mm⁻¹ 是为了让代码中 `2 * noise * outside` 的量纲清楚。这是平滑性假设，不是已证明覆盖率的置信区间。`Ladder._predict` 把 $\pi B(r)/180$ 加到基础相位（rad），并直接以度使用 $\sigma_B$。

**出处**：[varpitch.py · Bend.__init__ · L130–144](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L130-L144) [varpitch.py · Bend.__call__ · L146–149](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L146-L149) [varpitch.py · Bend.__init__ · L130–144](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L130-L144) [varpitch.py · Bend.uncertainty · L151–154](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L151-L154) [varpitch.py · <module> · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L1-L5) [geo.py · Ladder._predict · L219–221](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L219-L221) [geo.py · Ladder._sigma_pred_deg · L226–234](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L226-L234)

### 4.3 密集重复探点与 LOO 加密

**预算。**
- 阶梯结束后仍有弯曲且自动修正开启时启动。
- 每个可读区间规划 $\max(2,\lceil(r_{\max}-r_{\min})/g\rceil+1)$ 个半径，映射到可读且按块对齐的 LBA，重复地址合并。首轮间距 $g$ 在 DVD 加 LOO 时为 **0.7 mm**，在 CD、角度法 BD 和 slope 模式下为 **0.35 mm**。整个密集阶段都用这个 $g$ 判断边缘区间和稀疏间隙。[geo.py · Ladder._dense_plan · L964–969](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L964-L969) [geo.py · Ladder._range_index · L971–977](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L971-L977)<br>[varpitch.py · PROBE_GAP_MM · L15](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L15) [varpitch.py · DVD_LOO_PROBE_GAP_MM · L20](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L20)
- 每个新地址采两个完整相位块：`first` 与 `again`。
- **384** 个尝试过的不同 LBA（失败也计数）。DVD 加 LOO 时四分之一留给独立验证 → 重复拟合最多 **288** 个；其余路径留六分之一 → 最多 **320** 个。
- 截止 **4500 s**，最多 **5** 轮加密；每次开始读之前检查截止时间，不中断正在执行的命令。

**展开与符号。** 每次重复用当前弯曲预测展开；若 $|y_i^\circ-\hat y_i| > 90°$，停止且不写修正。保存值：

$$
\phi_i^{\circ}=m_i^{\circ}-y_i^{\circ}\quad(\text{基础模型减观测}).
$$

临时弯曲拟合的是 $y-m$；最终**图片**修正是基础减观测。约定：图片坐标中逆时针度数；修正后轨道角 = 基础 − $\pi\phi/180$。只有两次重复都成功的点对进入样条。

**加密噪声。** 半径 $r_i$ 上两次重复为 $A_i, B_i$（度），各自的相位不确定度为 $s_{Ai}, s_{Bi}$（目标的 `sigma_deg`：块内相位均值的标准误，下限 0.2°；不是块内标准差 `std_deg`）：

$$
\bar\phi_i=\frac{A_i+B_i}2,\quad d^{\mathrm{rep}}_i=\frac{|A_i-B_i|}2,\quad
\eta_i=\max\!\left[\frac{\sqrt{s_{Ai}^2+s_{Bi}^2}}2,\ d^{\mathrm{rep}}_i,\ \frac{\operatorname{median}d^{\mathrm{rep}}}{0.67449}\right].
$$

默认 `DISCPROBE_GEO_REFINE=loo`；只有精确字符串 `loo` 才选 LOO。

**LOO 规则。** 对同一可读区间内左右各有两个邻点的内部点，$J_i=\{i-2,i-1,i+1,i+2\}$，$x_j=r_j-r_i$（mm）。对被留出点做三次 Lagrange 预测：

$$
w_j=\prod_{k\in J_i,\,k\ne j}\frac{-x_k}{x_j-x_k},\quad
\hat\phi_i=\sum_{j\in J_i}w_j\bar\phi_j,\quad
\sigma_{e,i}=\sqrt{\eta_i^2+\sum_{j\in J_i}w_j^2\eta_j^2}.
$$

- 若 $|\bar\phi_i-\hat\phi_i| > \max(0.5°, 3\sigma_{e,i})$，标记两侧紧邻区间。
- 每个可读岛的前两个和后两个点不做 LOO；不等间距按实际间距计算。
- **补边中点（DVD 加 LOO）。** 每轮加密检查各可读区间的首、末拟合间隔，宽于 $0.6g$（0.42 mm）就加中点。标称 0.7 mm 的间隔对半一次就低于阈值。重复交叉验证只评估已采半径。源码所述的模拟中，头两个测点之间的样条冲出 68°。[geo.py · Ladder._dense_edge_midpoints · L1043–1056](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1043-L1056)
- 可读区间 $[a,z)$ 的归属判定用 $[a-(a\bmod\mathrm{block}),z)$，取第一个匹配区间。因此从 LBA 22519 开始的可读区间可以包含 DVD 测点 22512。[geo.py · Ladder._range_index · L971–977](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L971-L977)
- LOO 或 slope 标记的加密中点只在两端同属一个可读区间且间距严格大于 $2\times0.025=0.05$ mm 时插入。

**旧 slope 模式**（环境变量为其他任何值）：
- 相邻变化 > $\max(1°,\ 3\sqrt{\eta_i^2+\eta_{i+1}^2})$ 即标记；
- 对三个邻点（左右间距 $a, b$，mm），$w=b/(a+b)$，比较中点值与 $w\bar\phi_{i-1}+(1-w)\bar\phi_{i+1}$；拐角阈值 $\max[(8°/\mathrm{mm})\,wa,\ 3\sqrt{\eta_i^2+w^2\eta_{i-1}^2+(1-w)^2\eta_{i+1}^2}]$；命中则标记 `refine[max(0,i-1):i+3]`；
- 插中点仍受同区间与最小间距约束。

**出处**：[geo.py · Ladder.dense_correction · L1058–1119](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1058-L1119) [geo.py · Ladder._dense_read · L1021–1026](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1021-L1026) [geo.py · MAX_DENSE_POINTS · L89](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L89) [geo.py · MAX_DENSE_SECONDS · L90](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L90) [geo.py · Ladder.dense_correction · L1120–1130](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1120-L1130) [geo.py · Ladder.dense_correction · L1209–1213](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1209-L1213) [varpitch.py · refinement_mask · L81–96](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L81-L96) [geo.py · Ladder.__init__ · L128–131](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L128-L131) [varpitch.py · _loo_refinement_mask · L110–125](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L110-L125) [geo.py · Ladder._dense_refinement_mask · L1028–1041](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1028-L1041) [geo.py · Ladder.dense_correction · L1135–1146](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1135-L1146) [varpitch.py · refinement_mask · L97–107](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L97-L107) [geo.py · Ladder.dense_correction · L1135–1141](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1135-L1141)

### 4.4 最终样条与独立验证

**选择平滑系数。** 至少需要 **8** 个完整重复点对。$M$ 个半径，$s_i=\max(s_{Ai},s_{Bi})$，尝试 $f\in\{0, 0.03, 0.1, 0.25, 0.5, 1, 2, 4, 8, 16\}$：用权重 $1/s_i$、上界 $fM$ 分别对 $A_i$ 拟合 $\hat\phi_A$、对 $B_i$ 拟合 $\hat\phi_B$，评分

$$
E_f=\frac1{2M}\sum_i\Bigl\{[\hat\phi_A(r_i)-B_i]^2+[\hat\phi_B(r_i)-A_i]^2\Bigr\}.
$$

- 取最小的 `(score, factor)`；分数相同取较小系数。
- 最终 $\Phi(r)$：以权重 $\sqrt2/s_i$、上界 $fM$ 拟合 $(A_i+B_i)/2$。导出 SciPy 节点 `t`、系数 `c`、次数 `k`。节点和输入为 mm，输出和残差为度。
- 重复交叉验证检验的是已采半径处的可重复性，不是新半径处的插值。

**独立验证。** 每个区间从第一对相邻拟合半径开始，每隔 $k$ 对取一个中点（DVD 加 LOO 时 $k=3$，其余为 $k=5$）。中点映射到允许的 LBA 后去重，并排除此前尝试过的地址。验证点不参与样条拟合。[geo.py · Ladder.dense_correction · L1163–1212](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1163-L1212)

$$
e_j^{\circ}=\operatorname{wrap}_{180}\bigl\{\phi^{\circ}_{\mathrm{measured},j}-[m_j^{\circ}-\Phi(r_j)]\bigr\}
$$

（$\phi_{\mathrm{measured}}$ 为实测圈内相位。）以下任一情况将修正标为 `correction_unvalidated`：没有成功的验证点；时间或地址预算用尽，仍有计划地址没读完，包括读到一半被截止时间打断的（`checks_not_read`）；某个有验证计划的区间没有一个成功点（`unchecked_spans_mm`）；或独立 RMS 超过 $\max(0.5°,\ 2\operatorname{median}\sigma^\circ_j)$。尝试失败也占地址预算，并记入 `probes.failed`。修正文件和验证统计仍会写出。超过 $1.1g$ 的间隙（DVD 加 LOO 为 0.77 mm，其余为 0.385 mm）记入 `thin_intervals_mm`。

**使用时。** `SplineCorrection` 先把半径夹到 `radius_valid_mm` 再求值；不用 `Bend` 的切线外推。区间外的夹紧值是软件定义的行为，不是该处正确的证据。

**出处**：[geo.py · Ladder.dense_correction · L1147–1161](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1147-L1161) [varpitch.py · repeated_spline · L157–182](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L157-L182) [geo.py · Ladder.dense_correction · L1157–1213](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1157-L1213) [geo.py · write_outputs · L1534–1544](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1534-L1544) [imagedisc.py · SplineCorrection · L171–179](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L171-L179)

### 4.5 前后状态检查

- 开启 `state_check` 时，哨兵点位于可读 LBA 跨度的 **0.03、0.25、0.97**（受对齐和间距约束）。在阶梯前后各读一次，配对数为正常的 **3 倍**，不参与拟合。
- 变化 $\Delta_i=\operatorname{wrap}_{180}(\phi_{i,\mathrm{after}}-\phi_{i,\mathrm{before}})$；$s_{\Delta i}=\sqrt{s_{\mathrm{before}}^2+s_{\mathrm{after}}^2}$，优先用未加下限的 SEM。
- $w_i=1/\max(s_{\Delta i},0.001°)^2$；$\bar\Delta=\sum w_i\Delta_i/\sum w_i$；$s_{\bar\Delta}=1/\sqrt{\sum w_i}$。

| 结论 | 条件（按此顺序判断） |
|---|---|
| `unmeasured` | 前后都成功的比较少于 2 个 |
| `changed` | 任一单点变化或加权均值 > $\max(0.25°, 3.5s)$ |
| `steady` | 所有 $\vert \Delta_i\vert  \le 0.25°$ 且所有 $s_{\Delta i} \le 0.25°$ |
| `inconclusive` | 其他情况 |

它能发现某些随时间变化、依赖地址的偏移，不能发现贯穿整次运行的固定偏差。

**出处**：[geo.py · Ladder.sentinels_first · L1232–1265](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1232-L1265) [geo.py · Ladder.check_state · L1267–1286](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1267-L1286) [geo.py · Ladder.check_state · L1287–1303](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1287-L1303)

### 4.6 覆盖、跳过区间与续测

**覆盖记录。** 测量岛、失败地址、请求区间、未采样间隙。失败点会切断测量岛，即使两侧边缘都成功。输出明确写入 `model_bias='not bounded between samples; smoothness assumed'` 与 `covariance='conditional on constant pitch; excludes model bias'`。
- 默认图片包络含半个单元后到 **56.01 mm**；DVD 在可读时还请求到检查盘边缘 **57 mm**；按记录末端截断。
- 可选覆盖补测：最多 **12** 次阶梯尝试或 **120 s**；失败永远不算测量。

**`--skip-mm A-B`。** 可重复，用于自动范围的新 DVD/CD 角度运行。
- 不能与显式参考、续测、重应用、CLV、范围或环形布局输入组合。
- 重叠段合并；每段必须严格位于记录半径内部，宽度 ≤ **5.1 mm**。
- 边界由标称完成半径确定，向外取整到整块；排除段在输出中保留。
- 两侧测量岛的边缘距排除边界 ≤ **0.05 mm** 时（一般半径容差 **0.002 mm**），才允许跨越排除段绘制。这是允许插值的假设，不是段内的测量。

**警告与续测。**
- `range_warning` 拒绝未知覆盖或报告外推范围。没有修正文件时，请求范围内条件角度不确定度 > **0.6°** 会警告。协方差小不是物理误差上界。
- **蓝光预设。** 整条螺旋使用恒定轨距。角度法 BD 的普通导出只按 **24–58 mm**（`BD_PRESET_MM`）的条件角度标准差检查覆盖，省略 `--media bd`、由拟合识别盘型时也是如此。缺协方差或标准差 > **0.6°** 会警告。已保存覆盖或实测跨度时，该警告默认阻断普通导出，可用 `--force` 覆盖。采样空洞本身可通过这道检查。CLV 按周期拟合的门槛判定。`--install` 也经 `install_blocker` 做同一道 24–58 mm 检查，不通过就拒绝安装；测量质量照常检查。[coverage.py · range_warning · L133–153](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L133-L153) [coverage.py · _bd_range_warning · L156–168](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L156-L168) [__main__.py · cmd_disexport · L1732–1753](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1732-L1753)<br>[__main__.py · _export_gate · L1688–1708](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1688-L1708)<br>[__main__.py · _disexport_bd · L1561–1575](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1561-L1575)<br>[guide.py · install_blocker · L328–373](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/guide.py#L328-L373)
- 普通续测：仅 DVD/CD、合适的结束状态、有限的保存参数、正周期、非 `changed` 状态。跳段运行不能续测；已完成的变轨距/修正运行需要 checkpoint。
- 恢复前核对设备/盘身份、容量、音轨类型、周期一致性和旧哨兵相位，然后才保留旧点。

**出处**：[geo.py · Ladder.coverage · L1411–1443](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1411-L1443) [coverage.py · default_range · L14–25](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L14-L25) [coverage.py · wanted_range · L28–38](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L28-L38) [geo.py · Ladder._fill_coverage · L544–567](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L544-L567) [geo.py · Ladder._repair_rungs · L569–615](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L569-L615) [__main__.py · cmd_geo · L897–900](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L897-L900) [geo.py · Ladder.run · L741–756](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L741-L756) [coverage.py · uncovered_gaps · L58–65](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L58-L65) [coverage.py · drawable_intervals · L68–78](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L68-L78) [coverage.py · RADIUS_TOL_MM · L4](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L4) [coverage.py · SKIP_EDGE_TOL_MM · L5](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L5) [coverage.py · range_warning · L133–153](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L133-L153) [geo.py · resume_supported · L1471–1488](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1471-L1488) [geo.py · Ladder._resume_ladder · L617–670](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L617-L670)

---

<a id="s5"></a>

## 5. 阶段 2A：检查图案与照片几何

**输入**：已刻检查盘的照片与图案定义。**输出**：每张照片配准到圆环上的单应矩阵 $H$（盘面 mm → 图像 px）。**目的**：在找 $L$ 之前，先知道盘面上每个点在照片里的位置。

### 5.1 测量对象

读取器估计一个沿轨偏移 $L$（mm），同时允许任意盘面转角 $c_p$（rad）。模块的局部模型：

$$
\tau(r)=c_p+\frac{L}{r}+\phi_{\mathrm{residual}}(r).
$$

$r$ 为 mm；$\tau$、$\phi_{\mathrm{residual}}$ 为 rad。$\phi_{\mathrm{residual}}$ 是模块模型中的说明性残差项，**不是**计时阶段保存的修正 $\Phi$；读取器既不拟合也不应用任意径向样条。被接受的单图拟合是 §6.4 的六项模型；逐半径残差中位数只作诊断。（模块模型文字：`pcal.py` 第 7–9 行。）

**为什么是 $L/r$。** 取 $d=L/b$ 位（CD 照片路径用 $b=$ `CD_FRAME_MM`/588，见 §8.2），地址平移把 $\Theta(n)$ 变为 $\Theta(n-d)$；通过 $u'$ 表示时严格成立，只差一个自由转角。由 $d\Theta/dn = b/r$，小平移下数据面角 $-\Theta$ 约变化 $+L/r$。所以 $L/r$ 是读取器的局部模型，不是任意有限 $L$ 的严格恒等式。

**两种图案，不要混淆。**

| 图案 | 构造 | 使用者 |
|---|---|---|
| 程序生成的 PN 图案 | `pcal.design_pn`；`design_burn` 换圆环半径并命名为 `pn_burn` | `photo.analyze`：默认 `design_burn()`，显式圆环时用 `design_pn(rings=...)` |
| 打包的 PCAL-C 第二轮图案 | `checkdisc.build_design`：打包的布尔特征图 + 确定性纹理标签 + 径向掩码 | `checkdisc.run` 生成只支持 DVD 的检查 ISO；不调用 `design_burn` |

默认读取器用 `design_burn`，而 DVD 写入器用打包素材。§5.3 的实际比对显示圆环核心完全相同、PN 区有局部差异：两者相关但逐位不等。研究参考文件不在本提交中：`checkdisc.py` 的注释引用 `docs/goals/calib-simple/layout_round2.json`，docstring 引用 "target_B + round2.artifacts"；回归测试查找 `target_round2.npy`，缺失时跳过，并另行检查打包图案哈希。完整的素材生成历史及剩余特征差异对物理 $L$ 的影响属于 **【未在源码中确认】**。

**出处**：[pcal.py · fit_votes · L768–779](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L768-L779) [pcal.py · _scan_range · L934–968](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L934-L968) [photo.py · shifted_u · L481–496](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L481-L496) [pcal.py · votes · L712–761](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L712-L761) [pcal.py · design_pn · L107–126](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L107-L126) [pcal.py · design_burn · L175–179](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L175-L179) [checkdisc.py · <module> · L11–22](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L11-L22) [checkdisc.py · build_design · L32–62](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L32-L62) [photo.py · analyze · L514–585](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L514-L585) [test_checkdisc.py · test_packaged_target_hash · L22–28](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_checkdisc.py#L22-L28) [test_checkdisc.py · test_research_target_and_texture_order · L31–36](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_checkdisc.py#L31-L36)

### 5.2 程序生成的 PN 图案

| 项目 | 值 |
|---|---|
| `design_burn` 圆环 $R_j$（默认刻录） | 27.0、30.5、34.5、39.0、44.0、50.5、56.5 mm |
| `design_pn` 圆环（通用研究默认） | 26.0、29.5、33.5、38.0、43.0、49.5、57.5 mm |
| 圆环半宽 $h$、保护带 $g$ | 0.5 mm、0.5 mm |
| $R_j$ 与 $R_{j+1}$ 之间的 PN 区 | $[R_j+h+g,\ R_{j+1}-h-g)$ |
| 码元长度 $\ell_{\mathrm{chip}}$ | 1.4 mm |
| 码种子 / 每区尝试次数 | `np.random.default_rng(11)` / 300 |

每区码元数（边界 $lo, hi$ 为 mm；$N_j$ 为偶整数）：

$$
N_j=2\operatorname{round}\!\left(\frac{\pi(lo+hi)}{2\,\ell_{\mathrm{chip}}}\right).
$$

每区尝试 300 个恰含 $N_j/2$ 个 1 的二值序列，保留最大非零延迟归一化循环自相关最小的一个：

$$
a_m=\operatorname{IFFT}\bigl(|\operatorname{FFT}(z-\bar z)|^2\bigr)_m,\qquad \mathcal J=\max_{m\ne0}|a_m|/a_0 .
$$

- 特征值 = 码序列第 `floor((ϑ mod 2π)·N_j/(2π))` 项（$\vartheta$ 为 rad）。
- 保护带先置 0，再把圆环核心置 1（后赋值覆盖前者）。
- `radial_free=True` 允许预处理去除所有半径共有的信号。
- 数值实现固定时，码序列是确定的。

**出处**：[pcal.py · design_pn · L107–126](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L107-L126) [pcal.py · _best_code · L90–101](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L90-L101) [pcal.py · design_burn · L175–179](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L175-L179)

### 5.3 打包的 DVD 检查图案与检查 ISO

**构造（`build_design`）。**
- 读入 6000×6000 一位特征图。单元中心以 0.02 mm 覆盖 120 mm 方形：$x_i=(i+\tfrac12)\,0.02-60$（行同理）。
- 每个单元以 `i + 6000j + 20261111` 起始，按源码中的乘数和移位做 uint64 混合。
- 标签按顺序赋值（边界重叠处顺序重要）：
  1. 非特征 → `1 + (hash mod 8)`；特征 → `0`；
  2. $57.1 \le r \le 57.7$ mm 的亮边覆盖；
  3. $24.6 \le r \le 58$ mm 之外，以及随机带 $[24.6, 26.0)$、$[57.85, 58.198)$ mm 内，赋标签 9。
- 标签索引十项 `TEXTURES`；标签 9 为 `RND`。
- 复现必须保留 uint64 溢出、单元中心坐标、不等号方向、纹理顺序和源位图字节。完整 NumPy 数组文件 SHA-256：`052d1835137d0b9173251d14ea44212b85acef2e8eb7c3970957114991565be7`。

**与读取模板的实际比对**（详见[自检记录](appendix/self-checks.md)）。在全部 36,000,000 个单元中心计算 `design_burn().value(r, atan2(−y_row, x))` 并与 `check_target_features.png` 比较（y 符号按数据面 y 向上）：

| 区域 | 单元数 | 不一致 |
|---|---|---|
| 圆环核心（abs(r−R) ≤ h） | 4,429,736 | **0** |
| PN 区（lo ≤ r < hi） | 11,798,768 | **858,680（7.27770899 %）** |

不一致全部在 PN 区内。通用 `design_pn()` 的圆环与这些核心不吻合。另外，把 `build_design()` 用 `np.save(BytesIO(), array)` 保存后求哈希，复现了上述 SHA-256。这些是数值检查，不是实拍或刻录实验；差异本身不能证明 $L$ 有偏或算法失败。可按行分块复现：$x=(i+0.5)\cdot0.02-60$，$y_{\mathrm{row}}=(j+0.5)\cdot0.02-60$，$r=\operatorname{hypot}(x,y_{\mathrm{row}})$。

**检查 ISO（`checkdisc.run`）。**
- 需要正且有限的 $u$、$v$、假定位长；DVD 介质；几何来源不能是导入的 DIS 预设。
- 普通 DVD geo 运行必须覆盖 **26.2–57.0 mm**；starter 记录走自己的门槛。
- 扇区数 = 显式值或 `setup.last_lba + 1`，必须 > 32；starter 必须等于识别到的空盘容量。
- `lead_lba = 0`；生成后抽样验证 300 个扇区。
- DVD geo 拟合声明 `correction_file` 时，从摘要所在目录加载，写入和验证用同一份修正。文件名不合法、文件缺失或状态为 `correction_unvalidated` 时拒绝生成。镜像说明的 `correction` 记绝对路径。starter 分支使用内嵌修正，并加方向箭头。
- 新检查盘不使用照片 $L$。
- 纹理是针对 RITEKF1 DVD-R 选择的，其他批次未验证。


#### CD 照片标定目标（`checkdisc --media cd`）

- 使用已保存的**数据 CD** geo 拟合，$u$、$v$ 和位长须为有限正值，且覆盖 **26.2–57.2 mm**。音轨拟合、starter 记录和导入的 DIS 预设均被拒绝。
- 在 **20 µm** 格点中心采样读取器的打包 PN 模板，裁到该环带内，并以独立纹理加方向箭头。使用显式 `--correction`，省略时加载 geo 声明且通过验证的修正。此步骤没有照片 $L$，`along_track_frames` 为零。
- 显式 `--sectors` 按 CD 容量检查；省略时取 $\min(\mathrm{last\_lba}+1,359600)$。扇区数必须大于 **57.6 mm** 外侧保护圈的映射长度。以 **Mode 2 Form 1** 生成镜像，抽样验证 300 个扇区，并写出相应的 cdrdao TOC。
- Windows IMAPI 的 CD 刻录命令要求盘型为 CD；能取得预期 ATIP 批次时会一并传入。读到其他批次会拒绝刻录，读不到 ATIP 则警告。

**源码** [checkdisc.py · build_cd_design · L65–81](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L65-L81)<br>[checkdisc.py · cd_target_sectors · L84–95](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L84-L95)<br>[checkdisc.py · run_cd · L98–157](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L98-L157)<br>[__main__.py · _warn_other_run · L1104–1130](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1104-L1130)<br>[burner.py · imapi_cd_command · L59–70](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/burner.py#L59-L70)<br>[burn_imapi.ps1 · <script> · L483–525](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tools/burn_imapi.ps1#L483-L525)

**出处**：[checkdisc.py · <module> · L11–22](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L11-L22) [checkdisc.py · build_design · L32–62](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L32-L62) [test_checkdisc.py · test_packaged_target_hash · L22–28](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_checkdisc.py#L22-L28) [test_checkdisc.py · test_research_target_and_texture_order · L31–36](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_checkdisc.py#L31-L36) [pcal.py · design_pn · L107–126](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L107-L126) [pcal.py · design_burn · L175–179](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L175-L179) [checkdisc.py · run · L177–261](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L177-L261)

### 5.4 输入与同心圆初搜

**输入。** `photo.analyze` 对每个原文件求 SHA-256，拒绝同批次重复哈希，按 EXIF 方向转正后解码为 RGB。35 mm 等效焦距换算为像素：

$$
f_{\mathrm{px}}=\frac{f_{35}}{36\ \mathrm{mm}}\max(W,H)\qquad(W,H,f_{\mathrm{px}}\ \text{单位 px}).
$$

没有焦距时，`read_photo` 用长边的 $26/36$。**只有候选版的焦距初始化使用这个值；正式 v1/v2 关闭该规则。** geo 螺旋拟合从不反馈到照片配准中。

**预处理。** `read_photo` 缩放到宽 **1200 px**，计算 $\log(\mathrm{GaussianBlur}(I, 0.7\,\mathrm{px})+2)$；`initial_h` 再缩小一半。

**同心圆 Hough**（`concentric_hough(max_edges=4000)`，不是旧的 `find_ellipses`）：
- 1.2 px 模糊后求 Sobel 梯度；保留第 88 百分位以上的幅值；至少 200 个边缘；必要时用种子 2 抽样。
- 对轴比 $q_{\mathrm{ax}}$ 和方向 $\alpha$（rad）：$A=\mathrm{diag}(1,1/q_{\mathrm{ax}})R(-\alpha)$，$p'=Ap$，$g'\propto A^{-\mathsf T}g$（$p, p'$ 为缩小图像素；$g'$ 再归一化）。
- 边缘法线在校正平面中沿直线投票；经局部背景归一化的累加器最大峰给出共同圆心。
- 轴比 1、0.95、0.9、0.84、0.77、0.7、0.62、0.54；非圆情形每 $\pi/8$ 采样 $\alpha$。两轮细化 $(\Delta q_{\mathrm{ax}},\Delta\alpha)=(0.03, 0.12\ \mathrm{rad})$、$(0.012, 0.05\ \mathrm{rad})$。
- 径向法线余弦绝对值 > 0.97 的边缘为下一步提供半径。
- 这个仿射圆族只为透视拟合提供初值，不是最终相机模型。

**出处**：[photo.py · analyze · L514–585](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L514-L585) [pcal.py · _read_range · L840–883](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L840-L883) [pcal.py · initial_h · L424–511](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L424-L511) [pcal.py · <module> · L31–58](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L31-L58) [pcal.py · reader_version · L61–66](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L61-L66) [pcal.py · concentric_hough · L275–347](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L275-L347)

### 5.5 比例投票、外侧椭圆与单应矩阵

$H$ 把盘面 mm 映到图像 px：$[x_{px},y_{px},1]^{\mathsf T}\sim H[x_{mm},y_{mm},1]^{\mathsf T}$。设计平面 $x$ 向右、$y$ 向上；图像 $y$ 向下。

**比例投票。**
- 初始仿射候选 $A^{-1}\mathrm{diag}(s,-s)$（$s$ 单位 px/mm），平移取估计圆心。
- 极坐标采样 360 个方向、分 12 个扇区；21 点 NaN 感知径向高通。
- 径向边缘须超过局部滑动 RMS 及其底噪，且多个扇区在同一半径上一致。
- 相干半径对比例 $\varrho/R$ 投票，$R$ 取物理半径 7.5 mm、60 mm 及每个圆环核心边缘 $R_j\pm h$。
- 对数比例网格步长 0.004；最多保留 18 个相互分离 > 1.5 % 的局部峰。其余具体阈值见[参数表 §A.3](appendix/parameters.md#a3)。

**外侧椭圆。** `outer_ellipses` 分别拟合各外侧圆弧（不强求共同的投影圆心）：
- Sobel 幅值 > 第 90 百分位、法线对齐 > 0.8、径向直方图分带，每带 600 次六点 RANSAC 假设（种子 3）；
- 内点距离 < 1.5 缩小图像素，轴比 ≥ 0.4，≥ 30 个支持点，最多返回 4 个椭圆；
- 距离 $|\sqrt{(x'/a)^2+(y'/b)^2}-1|\,(a+b)/2$，$a, b$ 为像素半轴。

**透视校正。** `tilephoto.fit_ellipse` 对点集中心化和缩放，构造二次与线性设计矩阵，解约化圆锥特征系统，保留椭圆解（$4ac-b^2>0$），再换算为圆心、半轴和方向。用圆锥矩阵 $Q$ 与物理盘心的图像 $h_c$：

$$
\boldsymbol\ell=Qh_c,\qquad P=\begin{bmatrix}1&0&0\\0&1&0\\\ell_1/\ell_3&\ell_2/\ell_3&1\end{bmatrix}.
$$

$P$ 把估计的消失线送到无穷远，圆锥变为 $P^{-\mathsf T}QP^{-1}$。校正后的椭圆确定 60 mm 参考圆的仿射映射，$H=P^{-1}H_{\mathrm{affine}}$。其他外环半径用比例 $60/R$ 处理。同时尝试基于盘心的透视候选和仿射比例候选。候选版还解两个焦距约束的圆姿态假设，并只保留投影圆心在椭圆内的结果。

**出处**：[pcal.py · initial_h · L424–511](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L424-L511) [pcal.py · polar_sample · L514–526](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L514-L526) [pcal.py · outer_ellipses · L350–400](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L350-L400) [tilephoto.py · _ellipse_dist · L131–136](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/tilephoto.py#L131-L136) [tilephoto.py · fit_ellipse · L47–82](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/tilephoto.py#L47-L82) [tilephoto.py · ellipse_conic · L150–161](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/tilephoto.py#L150-L161) [tilephoto.py · perspective_h · L173–185](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/tilephoto.py#L173-L185) [tilephoto.py · centre_candidates · L188–215](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/tilephoto.py#L188-L215) [pcal.py · _focal_centres · L409–421](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L409-L421)

### 5.6 圆环精化（与 L 无关）

圆环半径不依赖转角和沿轨平移，所以每个候选 $H$ 先在圆环上精化。

**采样。**
- 原分辨率对数图，模糊 $\sigma=\operatorname{round}(\max(0.5,\ 0.08\cdot\text{px\_per\_mm}),1)$ px。
- 半径 $23.5, 23.55, \ldots < 60$ mm（步长 0.05）；720 个角度。
- 四轮搜索半窗：±2.6、±1.0、±0.5、±0.3 mm。
- 30 点角向平均覆盖 **15°**；每隔 15 点取一个，得到 48 个方向，间隔 **7.5°**。源码注释"6 degrees"与这些数值不符。

**圆环检测。**
- 半径 $R$、半宽 $h$、保护带 $g$（mm）的匹配核：$|o| \le h$ 内为 $+1$，核心外为 $-h/\max(g, 0.001\,\mathrm{mm})$，覆盖核心加保护带；去均值、单位范数。
- 去除慢径向趋势后，用 RGB 卷积模定位圆环。
- 候选需 ≥ 90 % 有限样本，峰值 ≥ median + 4·noise，noise $=1.4826\operatorname{median}|m-\operatorname{median}(m)|+10^{-5}$。
- 亚样本峰：$\eta=\tfrac12\,(m_{-1}-m_{+1})/(m_{-1}-2m_0+m_{+1})$（分母为 0 时取 0）；半径 = sample_origin + $(i+\eta)\cdot0.05$ mm。至少需要 30 个观测。

**七参数更新。** 对测得半径 $r_i$、设计半径 $R_i$（mm）和角度 $\vartheta_i$，以 $y_i=R_i-r_i$ 拟合

$$
A_i=\Bigl[r_i,\ r_i\cos2\vartheta_i,\ r_i\sin2\vartheta_i,\ \cos\vartheta_i,\ \sin\vartheta_i,\ (r_i/40\,\mathrm{mm})^2\cos\vartheta_i,\ (r_i/40\,\mathrm{mm})^2\sin\vartheta_i\Bigr].
$$

- 六轮 IRLS，对 $\mathrm{diag}(w)A$、$\mathrm{diag}(w)y$ 求解；$s_r=\max(1.4826\operatorname{median}|e|,\ 0.02\,\mathrm{mm})$；$w_i=\sqrt{\min(1,\ 1.5s_r/\max(|e_i|,10^{-9}\,\mathrm{mm}))}$。
- 系数 $(s,a,b)$ 无量纲，$(t_x,t_y,q_x,q_y)$ 为 mm；$p_x=q_x/1600\,\mathrm{mm}^2$，$p_y=q_y/1600\,\mathrm{mm}^2$（mm⁻¹）：

$$
\mathbf T_{\mathrm{ring}}=\begin{bmatrix}1+s+a&b&t_x\\ b&1+s-a&t_y\\ -p_x&-p_y&1\end{bmatrix},\qquad
H\leftarrow H\,\mathbf T_{\mathrm{ring}}^{-1},\quad H\leftarrow H/H_{33}.
$$

- 内点：$|e_i| < \max(3s_r, 0.15\,\mathrm{mm})$。`ring_frac` = 内点数 /（设计圆环数 × 48），包括没取到观测的方向。圆环 RMS 只用内点。

**选定几何。**
- 按 `ring_frac * max(0, 0.17 − ring_rms_mm)` 排序；RMS < 0.09 mm 且比例 > 0.3 时提前停止。
- 最多 3 个最佳几何进入图案粗搜，取粗搜峰 z 最大者；z > 15 时可提前停止。
- `ring_locked`（诊断）：RMS < 0.145 mm 且比例 > 0.2。它不等于最终 `status='ok'`。

**出处**：[pcal.py · _read_range · L840–883](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L840-L883) [pcal.py · refine_with_rings · L539–605](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L539-L605) [pcal.py · _scan_range · L886–917](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L886-L917)

---

<a id="s6"></a>

## 6. 阶段 2B：反演沿轨偏移 L

**输入**：已配准照片（$H$）与目标模板。**输出**：$L$（mm）、转角 $c_p$、干扰项、残差、形式 $\sigma_L$。**目的**：找到唯一一个能让图案的 $1/r$ 角向位移与照片吻合的 $L$。

### 6.1 极坐标采样与照明抑制

**网格。** 半径 25.5–58.0 mm（含两端），步长 0.25 mm；3600 个角度（每点 0.1° = $2\pi/3600$ rad）。`polar_sample` 把 $x=r\cos\vartheta$、$y=r\sin\vartheta$ 经 $H$ 投影，双线性插值 RGB。重采样红通道 < −100（图外哨兵为 −1000）或任一对数通道 > log 250 时无效——这是在模糊后的 $\log(\text{image}+2)$ 上判断，不是原始 8 位像素。

**滤波。**
- NaN 感知角向高通：减去 121 点滑动均值（12.1°）；窗内有限值比例 > 20 % 才保留。
- 照明边缘：取各通道有效性的交集后，对灰度做 31 点均值，再以 ±30 点差分；斜率按半径取中位数；高于 median + 4·(1.4826·MAD + 10⁻⁴) 的角度被剔除，并以 31 点窗扩张。
- `radial_free` 图案还要减去每个角度在所有半径上的中位数（去掉所有区域共有的成分）。
- 这些操作利用各 PN 区码序列互不相同的特点，把图案与径向照明或衍射结构分开。

**局部归一化。** $G_q$ = 预处理后的通道 $q\in\{R,G,B\}$，$M$ = 有效掩码，高斯平滑 $\mathcal G_{8,80}$ 的 σ = （8 个径向点，80 个角向点）=（2 mm，8°）：

$$
R_{\mathrm{loc}}=\sqrt{\frac{\mathcal G_{8,80}\!\left(\sum_qG_q^2\right)}{\max(\mathcal G_{8,80}(M),0.05)}},\qquad
G_q\leftarrow M\operatorname{clip}\!\left(\frac{G_q}{R_{\mathrm{loc}}+0.25\operatorname{median}_M(R_{\mathrm{loc}})+10^{-5}},-3,3\right).
$$

没有有效像素时底噪取 1。$G_q$ 是无量纲的归一化对数强度。模板也做同样的 121 点高通；正式读取器取单点模板，候选版先对每个角度格内八个中点取平均。

**出处**：[pcal.py · <module> · L68–71](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L68-L71) [pcal.py · polar_sample · L514–526](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L514-L526) [pcal.py · prepare_polar · L608–645](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L608-L645) [pcal.py · _nan_hp · L529–536](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L529-L536) [pcal.py · _template_f · L650–661](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L650-L661)

### 6.2 L 与转角的 FFT 粗搜

- 默认从 $-45$ mm 扫到 $45$ mm 上限，步长为 $\min(0.6\,\mathrm{mm},\ 0.5\cdot$`min_feature_mm`$)$，默认 PN 图案为 0.6 mm。网格为连续拟合提供初值。DVD 满足 [§6.5](#s6-5) 的条件时可扩展网格。
- `scan_L` 把相邻两个半径合并成 0.5 mm 桶，丢弃落单的末行，只保留傅里叶阶数 $k=0\ldots300$，使用 16 个重叠升余弦角窗 $W_s$。扇区加权有效比例 > 0.1 才参与。

$r_j$ 为 mm，DFT 对 $\vartheta$（rad）进行：

$$
X_{q,s,k}(L)=\sum_j\widehat{(G_qW_s)}_{j,k}\ \overline{\hat P_{j,k}}\ \exp\!\left(\mathrm ik\frac{L}{r_j}\right).
$$

长度 1800 的实逆 FFT 给出转角 $\gamma=2\pi m/1800$（rad）上的相关 $\Gamma_{q,s}(\gamma)$。RGB 模 $M_s(\gamma)=\sqrt{\sum_q\Gamma_{q,s}(\gamma)^2}$；减去各扇区的中位数，跨扇区求和，对 $\gamma$ 取最大：

$$
\mathcal S(L)=\frac{\max_\gamma\sum_s\bigl[M_s(\gamma)-\operatorname{median}_{\gamma'}M_s(\gamma')\bigr]}{\sqrt{\sum_{j,k}|\hat P_{j,k}|^2}+10^{-6}} .
$$

- 用 RGB 模，局部明暗反转不会直接抵消其他扇区，也允许纯色度对比。它不是校准过的概率。
- 最佳转角 → `c_scan_rad`；最佳 $L$ → `L_scan_mm`。
- 峰值 $z=(\mathcal S-\operatorname{median}\mathcal S)/(1.4826\operatorname{median}|\mathcal S-\operatorname{median}\mathcal S|+10^{-9})$。
- 竞争峰比 = $|L-L_{\mathrm{best}}| > 6$ mm 处的最大分数 ÷ $\max(\mathcal S_{\mathrm{best}},10^{-9})$——排除了最佳峰附近区域，不是相邻格点之比。

**出处**：[pcal.py · read_photo · L805–816](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L805-L816) [pcal.py · scan_L · L664–701](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L664-L701) [pcal.py · _scan_range · L886–917](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L886-L917) [pcal.py · _z_peak · L704–707](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L704-L707)

### 6.3 局部投票与余数符号

每轮预测 $p_i=c_p+L/r_i$（rad）。$\Delta=2\pi/N_\vartheta$ rad/样本，每个半径按整数滚动：

$$
m_i=\operatorname{round}\!\left(\frac{p_i\bmod2\pi}{\Delta}\right),\qquad
\delta_i=\operatorname{wrap}_{[-\pi,\pi)}(p_i-m_i\Delta).
$$

把 $G$ 滚动 $-m_i$ 以去掉预测位移。然后每个图像扇区 × 径向图案区单元计算全角度模板相关（RGB 模、矩形扇区窗）。扇区窗按该区平均半径 $ar r_z$ 换算到去扭坐标，所以回到照片坐标后，区内半径 $r$ 那一行的窗中心偏移约 $L(1/r-1/ar r_z)$ 弧度；$L$ 越大，这个近似越粗。
- 可用像素不到 50 % 的单元被拒绝。正式 v1/v2 以滚动后红通道非零为可用；候选版在提供时使用真实掩码。
- 区域包含两端半径；$\bar r_z$ = 所含采样半径的平均。
- 三轮局部最大值的半窗为 4°、2°、1°；离峰噪声排除 ±8° 内的延迟。度数窗口按 度/360·$N_\vartheta$ 换成样本数。

设峰值延迟 $\ell$、抛物线偏移 $\eta$（样本），$\sigma_{\mathrm{sign}}\in\{+1,-1\}$，投票严格为

$$
\tau_{s,z}=c_p+\frac{L}{\bar r_z}+(\ell+\eta)\Delta+\sigma_{\mathrm{sign}}\operatorname{mean}_{i\in z}(\delta_i)\quad[\mathrm{rad}].
$$

- $\eta$ 使用与圆环峰相同的抛物线公式；边界峰取 $\eta=0$ 并标记。
- SNR =（峰值 − 离峰中位数）/（1.4826·MAD(离峰) + 10⁻⁹）。保留 SNR ≥ 3.5 且无边界标记的投票。
- 先试 12 个扇区；可用票 < 12 时改用 6 个；仍 < 8 → `too_few_votes`。

**余数符号。** 移除 $m_i\Delta$ 后，用 $m_i\Delta+\ell\Delta=p_i+\ell\Delta-\delta_i$ 恢复峰值。默认读取器 v2 和候选版取 $\sigma_{\mathrm{sign}}=-1$。设 `DISCPROBE_PCAL_READER=v1` 可复现冻结版 $+1$ 的行为，此时余数会计入两次。v1 的误差 $2\delta_i$ 最多可达一个样本（3600 点时为 0.1°）；合成数据的 v1 扫动测试要求峰峰值 > 0.15°。

**出处**：[pcal.py · votes · L712–761](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L712-L761) [pcal.py · _scan_range · L918–940](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L918-L940) [pcal.py · <module> · L31–42](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L31-L42) [test_pcal_subsample.py · sweep · L38–40](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_pcal_subsample.py#L38-L40) [test_pcal_subsample.py · test_the_candidate_recovers_the_angle_wherever_the_prediction_falls · L43–46](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_pcal_subsample.py#L43-L46) [test_pcal_subsample.py · test_the_frozen_reader_follows_its_prediction · L49–53](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_pcal_subsample.py#L49-L53) [test_pcal_subsample.py · test_the_default_reader_subtracts_the_sub_sample_part · L56–61](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_pcal_subsample.py#L56-L61)

### 6.4 六参数稳健拟合

扇区角 $\vartheta_i$（rad）、半径 $r_i$（mm）、位移 $\tau_i$（rad）的投票满足：

$$
\tau_i=c_p+\frac{L}{r_i}+\frac{t_y\cos\vartheta_i-t_x\sin\vartheta_i}{r_i}+a_2\cos2\vartheta_i+b_2\sin2\vartheta_i+e_i .
$$

系数向量 $\boldsymbol\beta=[c_p, L, t_y, -t_x, a_2, b_2]$；$c_p, a_2, b_2, e_i$ 为 rad；$L, t_x, t_y$ 为 mm。后四项是干扰项，用来把类似位姿误差的结构与 $1/r$ 项分开；代码并不把它们当作已标定的机械或相机误差。

**IRLS。** 从 $w=1$（或调用者的 $w_0$）开始，迭代十次：

$$
\hat{\boldsymbol\beta}=\arg\min\sum_i[w_i(\tau_i-A_i\boldsymbol\beta)]^2,\quad
s_\tau=\max\bigl(1.4826\operatorname{median}|e_i|,\ \operatorname{rad}(0.05°)\bigr),\quad
w_i=\sqrt{\min\!\left(1,\frac{1.5s_\tau}{\max(|e_i|,10^{-9}\,\mathrm{rad})}\right)} .
$$

有 $w_0$ 时，每轮更新后的权重都再乘以 $w_0$。记录的协方差（$^+$ 为伪逆）：

$$
\operatorname{Cov}(\boldsymbol\beta)=\bigl(A^{\mathsf T}\mathrm{diag}(w^2)A\bigr)^{+}\ \frac{\sum_i(w_ie_i)^2}{\max(N-6,1)} .
$$

- `sigma_L_formal_mm = sqrt(Cov[1,1])` 以所选单元、$H$、模板和模型为条件，不代表完整物理不确定度。
- 精确复现：$\boldsymbol\beta$、$e$ 来自最后一次求解；协方差使用该次求解后更新的权重。

**外层循环与输出。**
- 三个外层轮次在重新投票前用拟合值替换 $c_p, L$。
- 最终内点：$|e| < \max(3s_\tau, \operatorname{rad}(0.3°))$。
- 保存：转角 `degrees(c_p) mod 360`；$a_2, b_2$ 转为度存为 `c2`、`s2`；RMS 为 `degrees(sqrt(mean(e_inlier²)))`。投票和粗搜转角保持 rad。
- `residual_curve` = [radius_mm, degrees(内点残差中位数)] 对。照片残差永远不会被提升为计时修正。

**出处**：[pcal.py · fit_votes · L768–779](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L768-L779) [pcal.py · _scan_range · L934–968](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L934-L968) [pcal.py · _scan_range · L918–940](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L918-L940)

<a id="s6-5"></a>

### 6.5 DVD 整 ECC 块偏移重试

- 自动重试要求使用默认 $[-45,45]$ mm 搜索范围，且非 starter 的 DVD 计时拟合提供有限正值的假定位长。第一遍只有返回 `too_few_votes` 或 `weak_peak` 才触发。CD 和 starter 照片仍用原搜索范围。
- 一个 ECC 块长 $B=16\cdot38688\cdot b$ mm，在 $b=133.3$ nm/位时约为 **82.5 mm**。按 $-2B$、$-B$、$0$、$B$、$2B$ 各自最接近的整数步数平移原网格，合并后一起扫峰。峰值显著性和次强峰都在合并后的候选中计算。
- 重试时，`_read_range` 把同一份几何状态传给 `_scan_range`，其中有排好序的单应矩阵、平滑后的图像和已算出的极坐标网格与模板。第一遍提前结束时跳过的候选，仍可在重试时补算极坐标网格。
- 扩大搜索的判定须为 `ok`，且粗搜峰严格在默认范围之外、拟合 $L$ 距某个 $kB$ 不超过 $3\,\mathrm{mm}+0.01|kB|$，其中 $k\in\{-2,-1,1,2\}$。满足时输出带符号的 `completion_blocks`（即 $k$），否则保留第一遍结果。显式指定其他 DVD 搜索范围时，首遍成功也可按这条距离规则标出块数，不会自动重试。
- 带块数的照片进入通过的多数共识后，`photo_l` 用同一容差检查共识 $L$。符合时可返回 `completion_blocks`；若扇区数也通过整数范围检查，则给出建议 `--completion-sectors`，为该次测量的假定值（缺省为零）加 $16k$。日志提示本次仍可直接用照片 $L$ 出图，建议值留给后续测量。

**源码** [pcal.py · read_photo · L805–837](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L805-L837)<br>[pcal.py · _dvd_block_mm · L787–790](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L787-L790)<br>[pcal.py · dvd_completion_blocks · L793–802](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L793-L802)<br>[pcal.py · _read_range · L840–883](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L840-L883)<br>[pcal.py · _scan_range · L886–917](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L886-L917)<br>[photo.py · analyze · L546–552](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L546-L552)<br>[photo.py · analyze · L648–661](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L648-L661)<br>[photo.py · photo_l · L279–292](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L279-L292)

---

<a id="s7"></a>

## 7. 阶段 2C：判定与多图共识

**输入**：各照片的拟合结果及来源记录。**输出**：一个通过的 $L$（含策略、区间和来源），或带原因的拒绝。**目的**：只有多个独立视角一致、且证据绑定到确切的测量运行和刻录时，才应用 $L$。

### 7.1 留一检验与覆盖

- 依次去掉每个扇区、每个径向区均值；用上一次拟合的内点重拟合；剩余 ≥ 8 个单元才做。
- 对 $m>2$ 个删扇区估计 $L_{(-j)}$：

$$
\sigma_{L,\mathrm{jack}}=\sqrt{\frac{m-1}{m}\sum_{j=1}^m\bigl(L_{(-j)}-\bar L\bigr)^2}\quad[\mathrm{mm}].
$$

- 删径向区估计超过 2 个时：`zone_spread_mm` = max $L_{(-z)}$ − min $L_{(-z)}$（mm）。
- 估计数不足 → `null`，对应门槛失败。这些是敏感性诊断，不是重复的硬件测量。

**可信覆盖。**
- 只计 SNR ≥ 5 的内点投票；一个扇区至少包含 2 个不同区均值才算覆盖。
- `max_gap_deg` = 这些扇区角之间的最大循环间隙（rad → 度）；没有合格扇区时为 360°。
- `r_span_mm` = 可信投票半径的最大减最小。
- `n_zones` 和 `sectors` 统计全部最终内点，因此可能与门槛所用子集不同。

**出处**：[pcal.py · _scan_range · L934–968](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L934-L968) [pcal.py · verdict · L989–1010](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L989-L1010) [pcal.py · covered_gap_deg · L975–981](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L975-L981)

### 7.2 单图判定

`verdict` 按下表顺序返回**第一个**失败项；等号边界很重要。`no_rim` 和 `too_few_votes` 可能在流程更早阶段返回。

| 状态 | 拒绝条件 | 含义 |
|---|---|---|
| `rings_not_found` | 图案名以 `pn` 开头、圆环未锁定、peak_z < 12 | 圆环未锁定时需要更强的峰 |
| `weak_peak` | peak_z < 7 | 粗搜 $L$ 响应不够突出 |
| `two_peaks` | runner_up_ratio > 0.85 | 远处另一个 $L$ 仍有竞争力 |
| `few_inliers` | 内点 < 12 或 < 0.6·票数 | 一致的局部证据太少 |
| `poor_angle_coverage` | max_gap_deg > 200° | 可信单元覆盖的方向太少 |
| `poor_radius_coverage` | r_span_mm < 15 mm | $1/r$ 的径向杠杆不够 |
| `large_residual` | RMS 为 null 或 > 0.8° | 单元仍与模型不符 |
| `unstable_L` | jackknife 为 null 或 > 0.2 mm | 删扇区后 $L$ 变化过大 |
| `shape_not_1_over_r` | zone spread 为 null 或 > 0.8 mm | 删径向区后 $L$ 变化过大 |
| `ok` | 以上均未失败 | 通过；仍需应用资格检查 |

`geometry_locked` 和 `reject_stage` 只说明失败位置，不取代 `status`。配准良好的照片仍可能因可见性或一致性失败。

**出处**：[pcal.py · _read_range · L840–883](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L840-L883) [pcal.py · _scan_range · L918–940](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L918-L940) [pcal.py · verdict · L989–1010](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L989-L1010) [photo.py · photo_diagnostics · L48–65](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L48-L65)

### 7.3 实际应用的共识：`majority-poses-v1`

实际应用策略是 `photo.photo_agreement`，**不是** `pcal.combine`/`joint` 诊断结果（§7.4）。设 $N$ 为单图 `status='ok'` 的数量，$s_i$ 为其 `zone_spread_mm`。每张给出闭区间

$$
I_i=\bigl[L_i-s_i/2,\ L_i+s_i/2\bigr]\quad[\mathrm{mm}].
$$

**规则（按顺序）。**
1. 输入：$L$ 有限、$s_i$ 非负有限、`c_deg` 有限、输入哈希为合法小写 64 位十六进制。
2. 按端点扫描，找共享同一点的最大集合。先加入起点再移除终点，所以端点相接（及零宽区间）也算。只有相邻区间重叠的链不算（一维闭区间若两两相交必有公共点，所以排除的只是这种链）。
3. 最大成员数 < $\max(2,\lceil 2N/3\rceil)$ → `photos_disagree`。
4. 人数通过后才检查：两个不同的最大集合同样大 → `ambiguous_majority`，即使有宽区间把两者连起来。不按接近零、输入顺序、位姿或哈希打破平局。
5. 多数集内：至少 2 个不同哈希，且至少一对拟合转角的循环差 ≥ 10°（比较 `c_deg`，不是 EXIF 方向、倾角或时间戳）。
6. 未入选的 `ok` 照片记为 outlier。

**通过值。** 对选中集合 $\mathcal M$：$lo=\max_{\mathcal M}(L_i-s_i/2)$，$hi=\min_{\mathcal M}(L_i+s_i/2)$，

$$
L_{\mathrm{accepted}}=\min\Bigl(hi,\ \max\bigl(lo,\ \operatorname{median}_{i\in\mathcal M}L_i\bigr)\Bigr)\quad[\mathrm{mm}].
$$

- 区间是敏感性宽度，不是置信区间；`confidence` 有意为 `null`。
- 只有一张合格照片时只给 provisional，绝不自动应用。
- 冻结的 `two-poses-v1` 记录按旧的"全部照片"策略重验：所有合格照片必须一致、哈希两两不同、使用交集裁剪后的**均值**（不是多数中位数）。

**出处**：[photo.py · photo_agreement · L414–470](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L414-L470) [photo.py · READER_SHA256_BY_VERSION · L22–25](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L22-L25) [photo.py · analyze · L608–666](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L608-L666) [photo.py · _all_photo_agreement · L379–411](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L379-L411)

### 7.4 诊断联合拟合（永不授予应用资格）

- `pcal.combine` 检查单图合格者，必要时调用 `pcal.joint`。旧点估计容差 2·`CD_FRAME_MM`；一致数量需 $\max(2,\lceil0.6\,N_{ok}\rceil)$；选中点取均值。
- `joint` 可汇集 `ok`、`few_inliers`、`too_few_votes` 的单元，要求 peak_z ≥ 7、`(runner_up_ratio or 1) ≤ 0.85`、粗搜 $L$ 距中位数 ≤ 1.5 mm。字面的 `or 1` 把恰好为 0 的比值变成 1（因此在这里被排除）；`verdict` 不做这个替换，0 能通过。
- 拟合一个共享 $L$、每图独立转角，单元 ≥ 10 时每图另有四个干扰项；再做稳健残差/覆盖检查和删一图检查。恰好两张图时只给 provisional，不算验证通过的稳定性。
- 结果存于 `group`。`photo.analyze` 的 `offset_mm`、verdict、outliers 都来自 `photo_agreement`。

**出处**：[pcal.py · joint · L1013–1087](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L1013-L1087) [pcal.py · combine · L1090–1106](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L1090-L1106) [photo.py · analyze · L608–666](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L608-L666)

### 7.5 读取器版本与应用契约

| 规则 | 正式 v1 | 正式 v2 | 候选版 |
|---|---|---|---|
| 选择方式 | `DISCPROBE_PCAL_READER=v1` | 默认（1.0.0 起） | 在任一基础版本上设 `DISCPROBE_PCAL_CANDIDATE=1` |
| 余数符号 | +1 | −1 | −1 |
| 开方前把圆环均方截到 ≥ 0 | 否 | 否 | 是 |
| 投票覆盖使用真实有效像素掩码 | 否 | 否 | 提供时是 |
| 焦距约束的投影圆心候选 | 否 | 否 | 有限正焦距时是 |
| 角度格内模板 | 单点 | 单点 | 8 个中点平均 |
| 版本名 | `v1` | `v2` | `v1-candidate` / `v2-candidate` |
| 自动应用 | 需已注册哈希 | 需已注册哈希 | 拒绝（没有已注册的候选版） |

- 开关在模块导入时读取。任何偏离基础正式开关的设置都会标为候选版。
- 冻结 v1 的 SHA-256 为 `d6375faed8fe489e01854dc09afcbaf057d7042968c5157f5ae56dc8ed4a9f6f`，v2 为 `7a097162b8d7cfa94bb05ea4c4deba9529abf1fc5f4679260f62f48fb33a6db5`。它们标识冻结的规则版本，不是当前 `pcal.py` 文件的哈希。候选记录保留基础指纹，但版本名使 `has_known_reader` 拒绝它们。

**应用契约**（`photo_l`，自动照片结果），以下全部成立。手动给出的 $L$（滑块或 CLI）走单独的路径和来源检查，不要求下列共识与读取器条件：
- CD/DVD 介质匹配，且是支持的非 CLV 角度映射；
- 共识通过，$L$ 单位一致；
- 运行路径与 summary 哈希完全一致；
- 光驱身份完全一致（主机、设备、型号）；
- 刻录机 / 路径 / 模式非空；物理盘号一致；
- 整批使用已识别的读取器；
- 重算的共识与保存的偏移一致（`math.isclose`，`abs_tol=1e-9` mm，同时保留默认相对容差 $10^{-9}$）。

已接受的旧输出通过规范化来源哈希重验。starter 走独立的收据绑定路径：要求 `pn_burn`，重跑单图判定和同样的多数规则，并核对刻录证据。这些门槛防止看似合理的 $L$ 悄悄迁移到别的读写组合。

**出处**：[pcal.py · <module> · L31–58](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L31-L58) [pcal.py · reader_version · L61–66](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L61-L66) [pcal.py · _local_rms · L403–406](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L403-L406) [pcal.py · _template_f · L650–661](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L650-L661) [photo.py · has_known_reader · L117–124](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L117-L124) [photo.py · READER_SHA256_BY_VERSION · L22–25](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L22-L25) [photo.py · analyze · L608–666](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L608-L666) [photo.py · photo_l · L127–295](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L127-L295) [photo.py · drive_identity · L100–114](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L100-L114) [starter.py · photo_decision · L270–330](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/starter.py#L270-L330)

---

<a id="s8"></a>

## 8. 合成输出：最终映射与生成文件

**输入**：$u, v$、`bit_nm_assumed`、已验证的 $\Phi$、通过的 $L$。**输出**：用字节绘图的 ISO 及验证旁车文件，或 DiscImageStudio 预设。**目的**：把每个绘图采样点映射到落在那里的字节。

### 8.1 哪些证据进入写入器

**原生 `image`。** 解析几何拟合 → 检查介质 → 拒绝 CD 音轨拟合 → 检查修正验证与覆盖 → 加载修正 → 取得通过的照片判定 → 写 ISO。
- $u$、$v$、`bit_nm_assumed` 仍来自计时；照片只改变地址原点，不改变轨距。
- 没有非零的旧式手动 CD 帧覆盖时，照片判定失败或缺失则 $u$ 不变。starter 流程要求有匹配的通过 starter 照片。
- 自动照片结果绑定 summary 原始字节、解析后的运行路径、光驱身份、盘身份、刻录路径和已识别读取器。`photo_l` 会重算共识，不只信任 `verdict`。
- 默认路径优先使用手动 `photo-manual.json`，它也绑定几何与光驱；接受它是明确覆盖，不代表通过了自动检验。
- 重新打开已有输出时，会重验保存的判定和来源摘要。这是软件出处关系；$L$ 跨光驱或跨刻录路径沿用并未被证明。

| 路径 | 自动 CD $L$ | 自动 DVD $L$ | 明确手动 DVD $L$ |
|---|---|---|---|
| 原生 `image` → `image_photo_l` → `shifted_u` | 应用 | 应用 | 应用 |
| `disexport` → `photo_shift(..., dvd_manual=True)` | 按信道帧应用 | 以 `not_cd` 拒绝 | 经 `shifted_u` 应用 |
| `checkdisc`（DVD 和数据 CD） | 不应用 | 不应用 | 不应用 |

**旧式 `--along-track-frames`。**
- 原生 image：非零 CD 值直接平移 $u$，并记录 `written=false, reason=manual_along_track_frames`；默认 0 让照片路径继续。明确退出用 `--no-photo-l`。
- DIS：明确给 `photo_path`，或帧值属于 `{None, 0}` 时，采用合格照片判定的帧数；否则有限非零的手动值优先，记为 `origin=manual`。
- 所以 0 既不是退出，也不是测得的零。

**检查盘。** DVD geo 检查盘和数据 CD 标定目标都按计时几何及适用的角度修正排布（§5.3），避免把有规律的弯曲混到照片的 $c_p+L/r$ 拟合中。starter 检查盘用内嵌修正。

**出处**：[__main__.py · cmd_image · L1325–1331](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1325-L1331) [__main__.py · cmd_image · L1373–1395](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1373-L1395) [__main__.py · _refuse_audio_fit · L497–503](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L497-L503) [__main__.py · _require_validated_correction · L1097–1101](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1097-L1101) [photo.py · photo_l · L127–295](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L127-L295) [photo.py · _manual_decision · L310–344](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L310-L344) [photo.py · image_photo_l · L499–511](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L499-L511) [photo.py · photo_shift · L473–478](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L473-L478) [__main__.py · cmd_image · L1377–1385](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1377-L1385) [__main__.py · _image_geometry · L1272–1289](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1272-L1289) [disexport.py · export · L124–173](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L124-L173) [checkdisc.py · run · L212–246](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L212-L246) [__main__.py · _image_geometry · L1272–1289](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1272-L1289) [disexport.py · export · L129–137](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L129-L137) [photo.py · image_photo_l · L499–502](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L499-L502) [__main__.py · _warn_other_run · L1104–1130](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1104-L1130)

### 8.2 从 L 到平移后的螺旋

$b$ = `bit_nm_assumed` × 10⁻⁶ mm/位。DVD 用拟合记录的假定位长。CD 照片路径用固定帧长 $f_{\mathrm{CD}} = 588\times277.66\times10^{-6} = 0.16326408$ mm/帧，再乘每帧 588 位。不取整到帧或扇区。

$$
d_{\mathrm{DVD}}=\frac{L}{b},\qquad f=\frac{L}{f_{\mathrm{CD}}},\qquad d_{\mathrm{CD}}=588f,\qquad
u'=\sqrt{u^2-\frac{vd}{\pi}} .
$$

- $f$ = CD 信道帧数；$u'$ = 写入器使用的平移后起点。$u^2-vd/\pi$ 必须有限且 > 0，否则拒绝照片（绝不截断）。
- 正 $L$ 使 $u'$ 变小（$v>0$）：在原螺旋上按更早的地址求值。
- CD 尺度说明：`cd.BIT_NM` = 1200e6/4321800 = 277.66208524226016 nm/位 → 0.163265306122449 mm/帧。两个固定尺度相差约 **7.51 ppm**（常数比较，不是实测误差）。

**严格等价。** 令 $S(n;u,v)=\sqrt{u^2+vn/\pi}$，$u'^2=u^2-vd/\pi$：

$$
S(n;u',v)=S(n-d;u,v),\qquad r(n;u',v)=r(n-d;u,v),
$$

$$
\Theta(n-d;u,v)=\frac{2\pi}{v}\bigl[S(n;u',v)-u\bigr]=\Theta(n;u',v)+C_d,\qquad C_d=\frac{2\pi}{v}(u'-u).
$$

所以在恒轨距模型内，这个变化严格等于地址平移，**只差一个自由转角** $C_d$（rad，与 $n$ 无关）。省略 $C_d$ 却声称绝对角度相等是错的。写入器不加入照片的任意转角 $c_p$；DIS 拟合减去角差均值。$\Phi$ 在平移后的半径处求值，所以径向自变量也随代换一致。

**DVD 读完成偏移的等价关系。** 改动 $\Delta s$ 扇区时，`corrected_u` 用 $u_{\mathrm{new}}^2=u_{\mathrm{old}}^2-v\,\Delta s\times38688/\pi$。当 $L=b\,\Delta s\times38688$ 时，和 `shifted_u` 得到同一原点，角度仍相差上文的自由转角。照片给原测量应用连续的 $L$，其中可以有整块偏移之外的残差。读完成重应用会改变计时约定，还可用保存的 targets/events 重建地址、重拟合，并记录协方差是否重拟合。按旧约定测出的照片 $L$ 已含这部分偏移。

**出处**：[photo.py · shifted_u · L481–496](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L481-L496) [photo.py · photo_l · L271–291](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L271-L291) [pcal.py · CD_FRAME_MM · L68](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L68) [cd.py · FRAME_BITS · L28](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L28) [photo.py · shifted_u · L487–496](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L487-L496) [cd.py · BIT_NM · L32](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L32) [calib.py · theta · L97–102](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L97-L102) [imagedisc.py · _design_polar · L278–286](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L278-L286) [disexport.py · fit_preset · L69–81](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L69-L81) [read_completion.py · corrected_u · L86–91](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/read_completion.py#L86-L91) [read_completion.py · _reapply · L172–258](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/read_completion.py#L172-L258) [disexport.py · export · L138–178](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L138-L178)

### 8.3 绘图坐标与修正符号

对每个物理采样地址 $n$（$\alpha$ = 图像逆时针角，rad；数据面视图中 $\Theta$ 反向增长；$\Phi$ 为度；$x, y, r$ 为 mm）：

$$
S'=\sqrt{u'^2+\frac{vn}{\pi}},\quad r=bS',\quad
\alpha=-\frac{2n}{S'+u'}+\frac{\pi}{180}\Phi(r),\quad x=r\cos\alpha,\quad y=r\sin\alpha,
$$

$$
\mathrm{col}=\left\lfloor\frac{x+60}{\Delta_{px}}\right\rfloor,\qquad
\mathrm{row}=\left\lfloor\frac{60-y}{\Delta_{px}}\right\rfloor,\qquad
\Delta_{px}=\frac{120}{N_{\mathrm{side}}}\ \mathrm{mm/像素}.
$$

- $N_{\mathrm{side}}$ = 设计图边长（像素）；120 mm 画布以盘心为原点；行号向下；画布外采样为背景标签 0。
- 布尔设计：`False → light`、`True → dark`。整数标签设计须为每个用到的标签提供纹理。这些是取样规则，不是已刻标记的光学模型。
- 两种修正格式都在求值**前**把 $r$ 截到 `[lo, hi] = radius_valid_mm`：多项式 `polyval(poly_in_x, (clip(r) − 40)/15)`，样条 `BSpline(t, c, k)(clip(r))`。两端之外修正保持常数；外推不会复现写入器。样条次数取自保存的 `k`，尽管类文档说是三次。
- DIS 目标用 $\Theta-\operatorname{rad}(\Phi)$，正好是原生角度的相反数；改这个符号会把修正方向颠倒。

**出处**：[imagedisc.py · _design_polar · L278–286](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L278-L286) [cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L29-L43) [imagedisc.py · _sample · L289–300](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L289-L300) [imagedisc.py · _textures · L303–309](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L303-L309) [imagedisc.py · Correction · L137–145](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L137-L145) [imagedisc.py · load_correction · L161–168](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L161-L168) [imagedisc.py · SplineCorrection · L171–179](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L171-L179) [disexport.py · target_angle · L49–56](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L49-L56)

### 8.4 DVD 载荷

**扇区内字节中心**（每扇区 38688 位）。对用户字节 $j\in[0,2047]$ 先加 12 字节数据帧前缀：$a=j+12$，row $=\lfloor a/172\rfloor$，col $=a\bmod172$：

$$
o_j=2976\cdot\mathrm{row}+8+
\begin{cases}32+16\cdot\mathrm{col}, & \mathrm{col}<91\\ 1488+32+16(\mathrm{col}-91), & \mathrm{col}\ge91\end{cases},
\qquad n=38688\cdot\mathrm{LBA}+\bar o_G .
$$

各项单位都是信道位；两种情况处理行内同步码位置；$+8$ 取字节中心。$\bar o_G$ = 连续用户字节组 $G$ 中各字节中心地址的平均；整组取该平均地址处的标签。

**分组大小。**
- 默认 20 µm 网格：直接返回旧的 16 字节分组（不执行半格规则）。
- 只有 `cell ≤ 0.010 + 1e-12` mm 时，`group_bytes` 才把二的幂分组逐次减半，直到名义沿轨长度小于半格或只剩一个字节：10 µm 为 2 字节，5 µm 为 1 字节。
- 选择器用固定的 DVD 名义字节长度 `16 × 0.00013333` mm，而不是本次的 `bit_nm_assumed`；最终坐标用实际 `bit_nm`。

**纹理与扰码。**
- 固定十六进制纹理先按 `(12 + j) mod 172` 定相，再对纹理字节长度取模。
- `RND`（哈希盐 1）和 `MIX:`（盐 2，对池长度取模选条目）是确定性的地址哈希纹理。
- 期望记录字节 $Q$ → ISO 载荷 $P=Q\ \mathrm{XOR}\ M(\mathrm{LBA})$，掩码索引 `((LBA + DATA_START_PSN) >> 4) & 0xF`；`DATA_START_PSN = 0x30000` 是单层 DVD±R 上 LBA 0 的物理扇区号。这是对光驱扰码的预补偿；ISO 里存的不是扰码后的纹理字节。
- 文件系统/身份扇区及随盘文件经各自的布局路径写入。

**出处**：[calib.py · _byte_bit_offsets · L48–58](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L48-L58) [calib.py · SECTOR_BITS · L44](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L44) [calib.py · group_bits · L75–89](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L75-L89) [imagedisc.py · group_bytes · L43–59](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L43-L59) [imagedisc.py · _sample · L289–300](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L289-L300) [imagedisc.py · _sector_q · L312–328](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L312-L328) [imagedisc.py · texture_bytes · L264–275](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L264-L275) [imagedisc.py · _hash · L254–261](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L254-L261) [imagedisc.py · _scramble_masks · L331–338](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L331-L338) [dvd.py · DATA_START_PSN · L18](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/dvd.py#L18) [imagedisc.py · _job_chunk · L374–393](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L374-L393) [imagedisc.py · write_iso · L495–520](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L495-L520)

### 8.5 CD 载荷

**布局。** 这是另一套映射，不是缩放 DVD：原始扇区 2352 字节，载荷 2048，每扇区 98 帧，每帧 588 位，即每扇区 57624 位。用户字节 $j$ 位于原始地址 $a=2352\cdot\mathrm{LBA}+U_{\mathrm{off}}+j$，$U_{\mathrm{off}}=16$（Mode 1）或 24（Mode 2 Form 1）。库初始为 Mode 1；CLI 的 CD image 默认 Mode 2 Form 1，并在写入前调用 `set_sector_layout`。

**CIRC 放置。**
- 字节对交换 $a_s=a\ \mathrm{XOR}\ 1$；输入帧 $F_{\mathrm{in}}=\lfloor a_s/24\rfloor$；输入符号 $a_s\bmod24$。
- 十二个字按 `[0,4,8,1,5,9,2,6,10,3,7,11]` 排列，每字两个字节展开到 `INPUT_SLOT`，映射到物理数据槽 $s\in\{0\ldots11, 16\ldots27\}$。
- 槽 $s$ 的延迟（帧）：$D(s)=4s+2\cdot\mathbb 1[s<12]+\mathbb 1[s\ \text{为偶数}]$；反向表给出 $F=F_{\mathrm{in}}+D(s)$。
- 这些有限查找规则定义了实现。记录的原点是假定的 ECMA-130 图 C.4 约定，并写明 `physical_origin_measured=false`。

**取样。** 每组十二个物理数据符号取一个标签，位置在半帧中心（$F$ 为整数帧号；常数单位为位）：

$$
n_{\mathrm{half}}=588F+\begin{cases}144.5,& s<12\\ 416.5,& s\ge16\end{cases}
$$

- 固定纹理按 `(32F + s) mod texture_length` 定相；`RND`/`MIX:` 使用生成的随机字节输入。
- `_sector_q` 把符号收集回用户字节顺序；`write_iso` 按所选布局写出 `Q XOR cd.MASK`。

**限制。**
- 文件系统的 CIRC 覆盖区必须是背景标签 0：无盘身份时检查扇区 16–20，有身份时检查初始 0–31。
- 图片/设计文件输入时，CLI 在 CD 上清除半径 < 26 mm 的内容；直接给的标签数组仍须通过写入器的精确重叠检查。
- 原生数据 ISO 拒绝音轨几何。DIS 导出允许音轨几何，保留 `track="audio"` 与 `read_offset_bytes`；不会据此认定沿轨常数为零。
- CLI 后面的音轨提示仍说不需要沿轨常数，非音轨警告只检查原始 CLI 帧参数而不是已通过的自动判定。以保存的 `source.photo_shift`/来源记录为准。

**出处**：[cd.py · SECTOR_BYTES · L26](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L26) [cd.py · user_to_physical · L116–121](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L116-L121) [cd.py · set_sector_layout · L150–155](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L150-L155) [__main__.py · _build_parser · L3013–3017](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L3013-L3017) [__main__.py · _main · L3075–3089](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L3075-L3089) [cd.py · DATA_SLOTS · L85](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L85) [cd.py · DATA_SLOTS · L94](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L94) [cd.py · DATA_SLOTS · L96](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L96) [cd.py · raw_to_physical · L99–103](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L99-L103) [cdimage.py · write_iso · L130–137](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L130-L137) [cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L29-L43) [cdimage.py · texture_bytes · L46–55](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L46-L55) [cdimage.py · _sector_q · L58–87](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L58-L87) [cdimage.py · write_iso · L119–145](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L119-L145) [cdimage.py · write_iso · L98–109](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L98-L109) [__main__.py · cmd_image · L1354–1364](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1354-L1364) [__main__.py · _refuse_audio_fit · L497–503](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L497-L503) [disexport.py · export · L155–157](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L155-L157) [disexport.py · export · L200–233](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L200-L233) [__main__.py · cmd_disexport · L1800–1807](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1800-L1807)

### 8.6 文件范围、门槛与生成后检查

**范围。**
- CLI 用 $n(r)=\pi[(r/b)^2-u'^2]/v$ 把 $r_{\max}+0.6$ mm 映射到地址。
- DVD 先向下取整到扇区，再取 16 的倍数；CD 取整到整扇区。
- 上限：DVD **2295104** 扇区；CD **359849 − 249 = 359600** 扇区。这些是代码约定，不是对刻录机中空白盘的测量。
- 非背景绘图范围与实际写入/图片范围取交集，再与拟合的可用测量区间比对；不满足就缩小绘图或扩展测量。

**门槛。**
- DVD 追加输出只含 `[first_lba, total_sectors)`，没有自己的文件系统；非零 `first_lba` 须满足 `32 ≤ first_lba < total_sectors`。
- 随机内圈数据仅限 DVD。公开盘身份需要完整 ISO 和背景预留位置。
- `correction_unvalidated` 默认阻断，除非给 `--allow-unvalidated-correction`。自动声明的修正文件缺失是硬错误；来自其他运行的修正只警告（`_warn_other_run`）。
- 写入前按**每个实际写入扇区 2048 字节**检查输出卷（追加镜像只算 `total − first`），另留 64 MiB。DVD `image` 的并行写入若使用共享设计文件，还会把它计入。两种检查目标按各自的 ISO 大小加同样的余量检查。[job_io.py · iso_size · L32–34](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/job_io.py#L32-L34)<br>[job_io.py · SPACE_MARGIN · L12](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/job_io.py#L12)<br>[job_io.py · check_space · L54–60](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/job_io.py#L54-L60)<br>[imagedisc.py · shared_design_size · L368–371](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L368-L371)<br>[__main__.py · cmd_image · L1413–1429](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1413-L1429)<br>[checkdisc.py · run · L208–213](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L208-L213)<br>[checkdisc.py · run_cd · L128–132](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L128-L132)

**校验。**
- DVD：检查文件大小，以随机种子 3 抽 300 个扇区，撤销掩码后逐个比较抽样用户字节与重算的纹理字节；跳过身份预留/非图片扇区；有随盘文件时另查文件树与哈希。
- CD：独立枚举逆 CIRC 映射并重建逐位扰码器；抽 300 个扇区加选定的边界扇区；`full=True` 检查完整载荷。其设计查找固定为 6000×6000 / 20 µm 网格，而写入器接受更细的网格（见不一致 D3）。
- 这些是字节生成检查，不是光学外观、实际写入校验码、固件计时或刻后配准的测量。
- 包装器在 `<image>.verification.json` 记下状态、大小和修改时戳。抽样扇区验证通过后计算整文件 SHA-256，保存前再核对大小和修改时戳。失败时最多记录五个问题。`cmd_image` 在验证通过后才报告完成。

**出处**：[imagedisc.py · sectors_to_radius · L241–244](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L241-L244) [cdimage.py · sectors_to_radius · L24–26](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L24-L26) [__main__.py · _image_geometry · L1289–1298](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1289-L1298) [__main__.py · cmd_image · L1386–1399](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1386-L1399) [cd.py · CAPACITY · L31](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L31) [__main__.py · cmd_image · L1436–1458](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1436-L1458) [__main__.py · cmd_image · L1395–1419](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1395-L1419) [imagedisc.py · write_iso · L465–479](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L465-L479) [__main__.py · _require_validated_correction · L1097–1101](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1097-L1101) [__main__.py · _warn_other_run · L1104–1130](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1104-L1130) [imagedisc.py · verify_iso · L523–555](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L523-L555) [cdimage.py · inverse_positions · L148–163](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L148-L163) [cdimage.py · verify_iso · L166–245](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L166-L245) [image_output.py · mark_checked · L26–47](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/image_output.py#L26-L47) [image_output.py · verify_generated · L50–56](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/image_output.py#L50-L56) [__main__.py · cmd_image · L1459–1498](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1459-L1498)

<a id="s8-7"></a>

### 8.7 DiscImageStudio 转换（三次轨距，非无损）

导出器拟合另一个模型：$\mathbf p_D=(r_i, r_o, a_1, a_2, a_3)$——半径为 mm，形状系数无量纲（JSON 中为 `pitchLinear`、`pitchQuadratic`、`pitchCubic`；代码中为 `c1, c2, c3`）。总容量 $N_s$ 扇区、每扇区 $B$ 位：

$$
x(r)=\frac{r-r_i}{r_o-r_i},\quad h(r)=1+a_1x+a_2x^2+a_3x^3,\quad p(r)=p_0h(r),
$$

$$
A=N_sBb,\quad I(r)=\int_{r_i}^{r}\frac{2\pi\varrho}{h(\varrho)}d\varrho,\quad p_0=\frac{I(r_o)}{A},\quad
n_D(r)=\frac{I(r)}{p_0b},\quad \Theta_D(r)=\frac1{p_0}\int_{r_i}^{r}\frac{2\pi}{h(\varrho)}d\varrho .
$$

$A$ = 总沿轨长度（mm）；$I$ 为 mm²；$p_0$ 为 mm/圈；$n_D$ 为位；$\Theta_D$ 为 rad。
- 在 **40001** 个均匀半径上做累积梯形积分；任一采样点 $h \le 0$ 即该候选无效（正值性只在网格上检查）。
- 地址 → 角度由 $n_D$ 线性插值。
- docstring 中"well under 0.001 degree"的细轨近似精度作为通用界属于 **【未在源码中确认】**。

**拟合。**
- 目标 $\Theta_{\mathrm{target}}(n)=\Theta(n;u',v)-\operatorname{rad}(\Phi(r(n)))$，取 `r_lo` 与 `r_hi` 对应地址之间的 **600** 个均匀地址。
- 初值：$r_{i0}=bu'$，$r_{o0}=b\sqrt{u'^2+vN_sB/\pi}$，形状为零。变量 $z$：$\mathbf p_D=\mathbf p_{D0}+z\odot(10^{-3}\,\mathrm{mm},10^{-3}\,\mathrm{mm},10^{-4},10^{-4},10^{-4})$。

$$
\Delta_i=\operatorname{interp}(n_i;n_D,\Theta_D)-\Theta_{\mathrm{target}}(n_i),\qquad
e_i=\frac{180}{\pi}\Bigl(\Delta_i-\frac1{600}\sum_j\Delta_j\Bigr),\qquad \min_z\sum_ie_i(z)^2 .
$$

- 残差单位为度；减去均值消除自由转角。无效轨距返回值为 1000 的残差。
- 雅可比：每个缩放坐标取单位步长的中心差分 $(e(z+e_j)-e(z-e_j))/2$——不是求解器默认步长。
- `x_scale=1`，`xtol=ftol=gtol=1e-14`，`max_nfev=400`。解由几何残差评判，不要求 `success` 标志。
- 后端：仓库自己的 `numerics.least_squares`（无边界、线性损失的 SVD 信赖域）。它报告停止状态和局部诊断；不是 SciPy，也不证明全局最小唯一。

**导出保护。**
- 另在 0 到 $N_sB$ 之间用 **20001** 个地址点检查：减去拟合环带内的平均差；报告全容量和环带外最大差；环带内无点则拒绝。
- 600 点最大差或全容量最大差 **> 5°** 即阻止导出（恰好等于 5° 可通过）。这是转换失败保护，不是测量精度或解析界。区间外保持常数的修正与三次轨距可能在环带外分离。
- CLI 先检查源测量的质量与覆盖。DVD 默认环带 **25.8–54.4 mm**；CD 用实测跨度。`--sectors` 必填，表示预设的总映射容量。CD 固定速度 **1200 mm/s**，并要求 $|$`bit_nm_assumed` − `cd.BIT_NM`$| \le 10^{-6}$ nm。转换残差小不能弥补计时拟合差。`--force` 允许检查某些被阻断的普通导出，但绝不绕过 5° 保护。

**输出。** JSON 包含 `preset`、`fit` 诊断和 `source` 来源。DVD 预设用 `totalSectors`、`channelBitLengthNm`；CD 用 `sectors`、`linearVelocityMmPerSecond`。可选安装器默认只把预设并入 `%LOCALAPPDATA%/DiscImageStudio/disc-presets.json`；照片来源也写进预设 description，安装后仍保留。只给 `--install` 时不另写独立导出；否则默认写 `dis_preset.json`。Blu-ray/CLV 交给 `bdexport`，不属于本转换。

**出处**：[disexport.py · dis_angle_map · L32–46](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L32-L46) [disexport.py · preset_json · L108–117](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L108-L117) [disexport.py · GRID · L27](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L27) [disexport.py · dis_angle_map · L35–46](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L35-L46) [disexport.py · <module> · L1–14](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L1-L14) [disexport.py · target_angle · L49–56](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L49-L56) [disexport.py · fit_preset · L59–83](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L59-L83) [disexport.py · fit_preset · L69–89](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L69-L89) [numerics.py · least_squares · L165–239](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/numerics.py#L165-L239) [disexport.py · fit_preset · L91–105](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L91-L105) [disexport.py · MAX_EXPORT_DIFF_DEG · L28](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L28) [disexport.py · export · L178–188](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L178-L188) [__main__.py · cmd_disexport · L1727–1782](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1727-L1782) [__main__.py · _export_gate · L1688–1708](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1688-L1708) [coverage.py · DVD_PRESET_MM · L6](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L6) [disexport.py · export · L158–162](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L158-L162) [disexport.py · CD_VELOCITY_MM_S · L29](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L29) [disexport.py · export · L208–237](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L208-L237) [__main__.py · cmd_disexport · L1739–1784](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1739-L1784) [disinstall.py · default_path · L39–44](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disinstall.py#L39-L44) [disinstall.py · install · L100–112](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disinstall.py#L100-L112)

---

<a id="s9"></a>

## 9. 失败模式与处理

**输入**：失败状态或现象。**输出**：代码层面的原因与处理方式。**目的**：下面任何处理都不会把失败的观测变成成功的测量。"原因"指代码层的条件，不是对物理盘片的唯一诊断；重拍、检查等建议不改变任何门槛。

### 9.1 计时与采集

| 现象 | 源码原因 | 用户能做什么／如何解释 | 源码 |
|---|---|---|---|
| 连续介质错误、未就绪或主机超时 | 成功读取重置计数；连续 sense 错误、移除、主机错误或超时终止采集。 | 使用同批次可读普通数据盘，保留 events 和 sense；延长时限不能修复不可读扇区。 | [timing.py · TimingProbe._read · L180–201](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L180-L201)<br>[timing.py · TimingProbe._watch · L210–231](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L210-L231)<br>[timing.py · UNREADABLE_DISC · L67–69](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L67-L69) |
| 重复读异常快，FUA 无效 | 耗时比较提示缓存；FUA、flush、驱逐和音频远处读的选择分支不同。策略名不能单独证明每次读取来自盘面。 | 先看 `summary.cache`、实际状态与所选策略；可用策略仍无法判断时换光驱复查。 | [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L534-L592)<br>[timing.py · TimingProbe._cache_test_audio · L642–691](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L642-L691) |
| 相邻目标持续触发预读保护 | 快速目标响应跟随主机时序，而非稳定的主轴相位。 | 按源码提示用另一台光驱读取同一张盘；这些响应不能当作角度样本。 | [timing.py · read_ahead_hits · L111–120](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L111-L120)<br>[timing.py · READ_AHEAD_STOP · L37–38](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L37-L38) |
| 相干度很高，但周期是主轴周期的整倍数 | 重复完成可隔若干整圈发生；Rayleigh 候选选择是启发式，不能证明基频唯一。 | 检查 alias 字段及内外圈结果，保留随机延时，并独立验证无法区分的周期。 | [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L73-L136)<br>[timing.py · TimingProbe._resolve_multiples · L751–773](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L751-L773)<br>[timing.py · TimingProbe.cover_one_turn · L693–695](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L693-L695) |
| Windows 下周期类似主机定时器，被拒绝 | plain/evict 路径可能命中源码明确保护的主机定时器别名。 | 结合拒绝原因与缓存证据改用可工作的读取路径或光驱；被拒周期不能作为几何输入。 | [timing.py · TimingProbe.reject_fake_period · L797–804](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L797-L804) |
| 无法稳定转速、局部周期变化或目标离散过大 | 重建路径的相干度、漂移和离散门槛比诊断命令更严格。 | 检查 events、保留数和周期，尝试经验证的转速或光驱后重测；`timing --force` 不能建立 geo 的适用前提。 | [geo.py · Ladder.settle · L314–330](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L314-L330)<br>[geo.py · Ladder.measure · L332–359](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L332-L359)<br>[timing.py · TimingProbe.phase_test · L837–892](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L837-L892) |
| 下游程序拒绝保存的 360.0° 相位 | 略低于整圈的圆周均值可能经舍入保存为 360.0°。 | 比较时对保存的相位取整圈模，并尊重其保存精度。 | [analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L169-L186) |

### 9.2 几何与修正

| 现象 | 源码原因 | 用户可以怎么做 / 如何解释 | 出处 |
|---|---|---|---|
| 起始点没有空间或不可测 | 夹紧后重复参考/起始点，或两次相位块均失败。 | 使用更宽有效范围或把参考移入宽岛内部；检查计时预检。 | [geo.py · Ladder._measure_ladder · L796–808](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L796-L808)<br>[geo.py · Ladder._measure_retry · L361–370](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L361-L370) |
| 无安全候选 / 桥接歧义 | 候选与更近桥点均不满足安全范围，或对半无法前进。 | 保留记录；换经实测确认的速度/设备降噪，或改变参考；不要强行指定整数圈。 | [geo.py · Ladder._measure_ladder · L853–874](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L853-L874) |
| 某级后 `unwrap_ambiguous` | 恒轨距残差/卡方保护或 90° 创新量超限，错误圈数可能被参数吸收。 | 允许 CLI 新参考重测；使用显式参考时，以新证据重新测量。 | [geo.py · Ladder._measure_ladder · L934–940](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L934-L940)<br>[__main__.py · cmd_geo · L1041–1051](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1041-L1051) |
| `correction_incomplete` | 失败或预算之后完整重复半径少于八个。 | 保留部分证据，排查失败区域后改善测量；缺失修正不等于零修正。 | [geo.py · Ladder.dense_correction · L1147–1151](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1147-L1151) |
| `correction_unvalidated` 且已有样条 | 独立验证全未成功、计划点未尝试、有计划的区间未验到，或独立 RMS 超限。 | 查看验证点数、区间、残差和预算状态。 | [geo.py · Ladder.dense_correction · L1192–1213](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1192-L1213) |
| `coverage_incomplete` / 外推警告 | 有界补测后，请求范围仍超出测量岛。 | 缩小图片/预设范围，或补测缺失区域。 | [geo.py · Ladder._fill_coverage · L544–567](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L544-L567)<br>[coverage.py · range_warning · L133–152](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L133-L152) |
| `partial_readable` | 预算完成后仍有失败阶梯或密集点。 | 查看 `coverage.failed`、`probes.failed` 和测量岛，不要只改状态抹掉空洞。 | [geo.py · Ladder._measure_ladder · L956–957](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L956-L957)<br>[geo.py · Ladder.coverage · L1411–1443](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1411-L1443) |
| 跳段被拒绝或插值仍被阻止 | 不是内部段、合并太宽、选项冲突、两侧端点不够近。 | 在新角度运行中提供有效内部段并测两侧边界。 | [__main__.py · cmd_geo · L897–900](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L897-L900)<br>[geo.py · Ladder.run · L741–756](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L741-L756)<br>[coverage.py · drawable_intervals · L68–78](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L68-L78) |
| 状态 `changed` | 单点或整体前后相位变化超阈值。 | 在稳定状态下重测；低拟合残差不修复随时间变化的映射漂移。 | [geo.py · Ladder.check_state · L1293–1303](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1293-L1303) |
| 状态 `inconclusive` / `unmeasured` | 噪声大于稳定性分辨能力，或可比较哨兵太少。 | 视为稳定性未建立并检查单点证据，不等于 steady。 | [geo.py · Ladder.check_state · L1293–1300](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1293-L1300) |
| 续测拒绝 | 身份、容量、速度、范围、锚点不匹配，或跳段/不适合修正运行/事件前缀不完整。 | 原盘、原驱动器、原速度及完整文件恢复；否则新测。 | [geo.py · Ladder._resume_ladder · L617–653](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L617-L653)<br>[geo.py · resume_supported · L1471–1488](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1471-L1488)<br>[geo_checkpoint.py · read_events · L82–90](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo_checkpoint.py#L82-L90) |
| 残差小但与另一光驱/照片不一致 | 相对计时不能独立分开整体尺度、完成原点或模拟几何的固定地址相关延迟。 | 需要独立证据；局部协方差不检验这些假设。 | [calscan.py · _report · L311–316](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calscan.py#L311-L316)<br>[cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L184-L194)<br>[docs/AUTO_CALIBRATION_EXPLAINED.md · §7 identifiability · L410–452](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/docs/AUTO_CALIBRATION_EXPLAINED.md#L410-L452) |

### 9.3 照片与共识

| 现象/状态 | 代码层原因 | 用户能做什么 | 来源 |
|---|---|---|---|
| no_rim | 同心 Hough/比例初值失败；此状态名不能证明物理外缘不存在 | 把整盘放入画面重拍，检查几何叠加 | [pcal.py · initial_h · L424–511](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L424-L511) |
| unreadable_image | 输入无法解码或图像资源保护拒绝 | 导出有效 JPEG/PNG 后重试 | [photo.py · analyze · L514–585](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L514-L585) |
| duplicate_photo | analyze 输入原字节重复，或多数集不足两个不同哈希 | 转动盘片拍摄不同照片，重命名不改变原字节 | [photo.py · photo_agreement · L414–470](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L414-L470) |
| rings_not_found | PN 圆环未锁定且 peak_z<12 | 检查目标和圆环定义，重拍可见圆环 | [pcal.py · verdict · L989–1010](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L989-L1010) |
| weak_peak / two_peaks | 扫描峰弱或远处存在强竞争 L | 调整照明与姿态，检查图案匹配及粗搜候选 | [pcal.py · verdict · L989–1010](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L989-L1010) |
| too_few_votes / few_inliers | 非边界高 SNR 单元不足或一致子集不足 | 让更多圆环区域可见，先查几何锁定再判断对比度问题 | [pcal.py · _scan_range · L918–940](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L918-L940) |
| poor_angle_coverage | 可信扇区最大空隙>200° | 转盘重拍，让其他角区可见 | [pcal.py · verdict · L989–1010](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L989-L1010) |
| poor_radius_coverage | 可信径向跨度<15mm | 让内外分区都可读 | [pcal.py · verdict · L989–1010](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L989-L1010) |
| large_residual | 内点角 RMS 超过 .8° 或未定义 | 检查配准与图案身份，不要手动把状态改为 ok | [pcal.py · verdict · L989–1010](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L989-L1010) |
| unstable_L / shape_not_1_over_r | 删扇区或径向区后 L 变化过大，或诊断缺失 | 扩大可见覆盖后重拍，较小形式 sigma 不足以通过 | [pcal.py · verdict · L989–1010](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L989-L1010) |
| one_photo_provisional / no_accepted_photos | 不足两张单图通过输入 | 添加独立转角的合格照片 | [photo.py · photo_agreement · L414–470](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L414-L470) |
| photos_disagree / ambiguous_majority | 共同点成员不足或多个同样大的最大成员集 | 保留所有证据，重拍被标出离群项或增加清晰不同姿态 | [photo.py · photo_agreement · L414–470](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L414-L470) |
| same_pose | 选中集没有一对拟合转角差≥10° | 转动物理盘片后重拍 | [photo.py · photo_agreement · L414–470](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L414-L470) |
| unknown_spread_or_pose / unknown_photo_input | 缺少有限敏感性/姿态或合法原输入哈希 | 重新分析原图，不要编造元数据 | [photo.py · photo_agreement · L414–470](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L414-L470) |
| 候选版结果不能自动应用 | 版本为 candidate；has_known_reader 只认可已注册 v1/v2 | 保留候选诊断，正式自动应用需要正式读取器证据 | [photo.py · has_known_reader · L117–124](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L117-L124) |
| v1 的亚样本预测依赖 | 冻结读取器的正号把余数重复计入。 | 默认 v2 使用修正后的符号；复现旧读数时选 v1。 | [test_pcal_subsample.py · sweep · L38–40](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_pcal_subsample.py#L38-L40)<br>[test_pcal_subsample.py · test_the_candidate_recovers_the_angle_wherever_the_prediction_falls · L43–46](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_pcal_subsample.py#L43-L46)<br>[test_pcal_subsample.py · test_the_frozen_reader_follows_its_prediction · L49–53](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_pcal_subsample.py#L49-L53)<br>[test_pcal_subsample.py · test_the_default_reader_subtracts_the_sub_sample_part · L56–61](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/tests/test_pcal_subsample.py#L56-L61) |
| 单一 L 之外的径向变化 | 单图模型只有六项；residual_curve 不自动应用 | 检查计时修正与照片拒绝诊断，不能把残差图当标定样条 | [pcal.py · fit_votes · L768–779](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L768-L779) |
| 物理精度或置信度未知 | 形式协方差和删组敏感性不能建立校准概率 | 随版本与来源报告诊断，confidence 保持 null | [photo.py · analyze · L608–666](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L608-L666) |
| 图案素材不一致 | 打包位图在 PN 区与程序 PN 有差异；原研究生成器缺失 | 精确复现打包素材并匹配默认圆环，保留图案哈希 | [checkdisc.py · <module> · L11–22](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L11-L22)<br>[checkdisc.py · build_design · L32–62](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L32-L62) |

### 9.4 合成与输出

| 现象 | 代码层原因 / 限制 | 用户可做什么 | 出处 |
|---|---|---|---|
| 照片结果存在但 image 不应用 | run/哈希/光驱/reader/刻录/盘号或共识失败，判定带 reason。 | 检查 photo_l.reason 及原证据，为当前确切 run/路径重建证据；不要只复制 L 到其他 run。 | [photo.py · photo_l · L194–244](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L194-L244) |
| 自动 DVD 照片 L 进入 image 却未进入 DIS | photo_shift 将非 CD 自动通过判定改为 not_cd。 | 自动结果使用原生 image；或明确记录有依据的手动 DVD 值，并在有记录时检查 source.photo_shift。 | [photo.py · photo_shift · L473–478](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L473-L478)<br>[disexport.py · export · L129–173](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L129-L173) |
| invalid_saved_photo_L / different_run | 冻结摘要/政策/L 不符，旁车格式损坏，或当前几何绑定改变。 | 旧证据与旧输出一同保留；新分析几何使用新输出名并检查新判定。 | [photo.py · image_photo_l · L499–511](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L499-L511)<br>[photo.py · photo_l · L165–193](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L165-L193) |
| 照片 L 使原点越出支持螺旋 | u²−vd/pi 非有限或≤0；单位/符号错误或足够大偏移可导致。 | 核查 mm、CD 帧、信道位、介质和证据；实现拒绝而不截断。 | [photo.py · shifted_u · L481–496](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L481-L496) |
| image 拒绝 CD 音轨拟合 | 数据写入器与 DIS 音轨几何地址原点不同。 | 原生 ISO 选择数据盘几何；音轨拟合走 disexport。 | [__main__.py · _refuse_audio_fit · L497–503](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L497-L503) |
| CD10/5μm 网格字节/设计不一致 | 写入器按实际数组网格；逆校验器固定 6000²与 50 像素/mm。静态差异已确认，本审计未生成完整 ISO。 | 按现有校验路径使用 20μm，或修正并独立验证更细网格后再信任。 | [cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L29-L43)<br>[cdimage.py · verify_iso · L208–216](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L208-L216) |
| CD 几何有效但纹理放置不对 | 原始扇区布局须匹配刻录器；U16/24 改变 CIRC 地址和扰码掩码。代码不能单独确定物理原因。 | 使--cd-sector 匹配实际数据刻录模式，并保存镜像记录 user_offset。 | [cd.py · set_sector_layout · L150–155](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L150-L155)<br>[__main__.py · _build_parser · L3013–3017](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L3013-L3017) |
| ISO9660/身份覆盖绘图 | 所需元数据 CIRC/ECC 覆盖区不是背景；身份还要求完整 ISO。 | 留内圈/背景余量，以写入器检查为准，不只凭近似半径。 | [cdimage.py · write_iso · L102–109](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L102-L109)<br>[imagedisc.py · write_iso · L465–479](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L465-L479) |
| 修正缺失/未验证/来自其他 run | 自动声明修正缺失中止；未验证状态默认阻止；其他 run 匹配发警告。 | 恢复匹配修正或重跑验证，检查确切源 run；明确覆盖时保留失败证据。 | [__main__.py · _warn_other_run · L1104–1130](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1104-L1130)<br>[__main__.py · _require_validated_correction · L1097–1101](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1097-L1101) |
| 作品超出可用实测范围 | 几何平移和输出范围截取后，实际绘图环带未通过 range_warning。 | 缩小作品半径或重读同盘所需区间，不以文件存在推断覆盖。 | [__main__.py · cmd_image · L1445–1458](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1445-L1458) |
| 预设不符合映射/全容量误差超过 5° | 采样转换差超过 5°；常数修正外推与三次轨距可在拟合区外分离。 | 检查总容量与拟合环带，扩展测量或用原生 image 映射，保留误差指标。 | [disexport.py · export · L178–188](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L178-L188) |
| CD DIS 位长不兼容 | 假定位长与固定 DIS 尺度相差超过 1e-6nm。 | 使用按固定 CD 尺度测得的几何或兼容输出路径；不要只改位长标签。 | [disexport.py · export · L158–162](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L158-L162) |
| CD 输出已存在 | CD 写入器拒绝已有镜像、旁车、预览或 tiles 产物。 | 换新输出文件名并保留之前通过的证据。 | [cdimage.py · _new_paths · L90–95](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L90-L95) |
| DIS 安装同文件/ID 冲突 | 导出路径等于目标目录文件，或同 ID 值不同且未给 replace。 | 将导出路径与目录文件分开；换 ID 或明确替换目标预设。 | [disinstall.py · refuse_same_file · L65–76](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disinstall.py#L65-L76)<br>[disinstall.py · _install_validated · L135–150](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disinstall.py#L135-L150) |
| 预设转换误差小但源测量差 | 转换残差只比较两模型，不比较计时观测；CLI 质量门槛仍可拒绝源结果。 | 检查源拟合质量、独立修正验证与覆盖，不将转换残差当精度。 | [__main__.py · _export_gate · L1688–1708](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1688-L1708)<br>[disexport.py · fit_preset · L59–105](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L59-L105) |

---

<a id="s10"></a>

## 10. 源码入口索引

| 文件 | 作用 | 固定提交中的具名入口 |
|---|---|---|
| `discprobe/timing.py` | 设备命令、原始事件与采集分支 | [timing.py · TimingProbe.setup · L347–492](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L347-L492)<br>[timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L534-L592)<br>[timing.py · TimingProbe._check_read_ahead · L594–640](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L594-L640)<br>[timing.py · TimingProbe.settle_spindle · L697–717](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L697-L717)<br>[timing.py · TimingProbe.phase_test · L837–892](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/timing.py#L837-L892) |
| `discprobe/analysis.py` | 周期格点、参考插值与圆周统计 | [analysis.py · coherence · L21–26](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L21-L26)<br>[analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L73-L136)<br>[analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L189-L211)<br>[analysis.py · robust_circular_mean · L155–166](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L155-L166)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/analysis.py#L169-L186) |
| `discprobe/calib.py` | 归一化螺旋与 DVD 地址分组 | [calib.py · CalLayout · L111–194](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L111-L194)<br>[calib.py · theta · L97–102](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L97-L102)<br>[calib.py · rate · L105–107](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L105-L107)<br>[calib.py · group_bits · L75–89](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calib.py#L75-L89) |
| `discprobe/calscan.py` | 解析雅可比与物理单位报告 | [calscan.py · _dtheta · L50–53](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calscan.py#L50-L53)<br>[calscan.py · _report · L311–341](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/calscan.py#L311-L341) |
| `discprobe/geo.py` | 完成原点、整圈、拟合、修正与文件 | [geo.py · Ladder._n_end · L191–201](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L191-L201)<br>[geo.py · Ladder.fit · L374–411](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L374-L411)<br>[geo.py · Ladder._measure_ladder · L791–962](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L791-L962)<br>[geo.py · Ladder.dense_correction · L1058–1217](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1058-L1217)<br>[geo.py · Ladder.check_state · L1267–1303](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1267-L1303)<br>[geo.py · Ladder.coverage · L1411–1443](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1411-L1443)<br>[geo.py · write_outputs · L1529–1546](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo.py#L1529-L1546) |
| `discprobe/varpitch.py` | 残差判定、LOO 与平滑选择 | [varpitch.py · exceeds_noise · L25–78](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L25-L78)<br>[varpitch.py · refinement_mask · L81–107](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L81-L107)<br>[varpitch.py · _loo_refinement_mask · L110–125](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L110-L125)<br>[varpitch.py · Bend · L128–154](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L128-L154)<br>[varpitch.py · repeated_spline · L157–182](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/varpitch.py#L157-L182) |
| `discprobe/coverage.py` | 测量岛、显式跳带与输出覆盖 | [coverage.py · drawable_intervals · L68–78](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L68-L78)<br>[coverage.py · assess_range · L81–130](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L81-L130)<br>[coverage.py · range_warning · L133–153](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/coverage.py#L133-L153) |
| `discprobe/geo_checkpoint.py` | 可续测采集证据 | [geo_checkpoint.py · read_events · L82–90](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/geo_checkpoint.py#L82-L90) |
| `discprobe/read_completion.py` | DVD 约定注册、重放与回退平移 | [read_completion.py · resolve · L68–76](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/read_completion.py#L68-L76)<br>[read_completion.py · corrected_u · L86–91](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/read_completion.py#L86-L91)<br>[read_completion.py · _event_phases · L99–162](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/read_completion.py#L99-L162)<br>[read_completion.py · _reapply · L172–258](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/read_completion.py#L172-L258) |
| `discprobe/checkdisc.py` | 打包检查图案及检查 ISO | [checkdisc.py · build_design · L32–62](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L32-L62)<br>[checkdisc.py · run · L177–261](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/checkdisc.py#L177-L261) |
| `discprobe/pcal.py` | 图案、投影几何、信号反演与诊断池化 | [pcal.py · design_burn · L175–179](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L175-L179)<br>[pcal.py · concentric_hough · L275–347](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L275-L347)<br>[pcal.py · initial_h · L424–511](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L424-L511)<br>[pcal.py · refine_with_rings · L539–605](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L539-L605)<br>[pcal.py · prepare_polar · L608–645](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L608-L645)<br>[pcal.py · scan_L · L664–701](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L664-L701)<br>[pcal.py · votes · L712–761](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L712-L761)<br>[pcal.py · fit_votes · L768–779](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L768-L779)<br>[pcal.py · read_photo · L805–837](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L805-L837)<br>[pcal.py · verdict · L989–1010](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L989-L1010)<br>[pcal.py · joint · L1013–1087](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/pcal.py#L1013-L1087) |
| `discprobe/tilephoto.py` | 椭圆与相机平面辅助函数 | [tilephoto.py · fit_ellipse · L47–82](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/tilephoto.py#L47-L82)<br>[tilephoto.py · perspective_h · L173–185](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/tilephoto.py#L173-L185)<br>[tilephoto.py · centre_candidates · L188–215](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/tilephoto.py#L188-L215) |
| `discprobe/photo.py` | 批次共识、来源与有效偏移应用 | [photo.py · analyze · L514–666](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L514-L666)<br>[photo.py · photo_agreement · L414–470](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L414-L470)<br>[photo.py · photo_l · L127–295](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L127-L295)<br>[photo.py · photo_shift · L473–478](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L473-L478)<br>[photo.py · shifted_u · L481–496](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L481-L496)<br>[photo.py · image_photo_l · L499–511](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/photo.py#L499-L511) |
| `discprobe/imagedisc.py` | 绘图坐标、DVD 载荷与验证 | [imagedisc.py · _design_polar · L278–286](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L278-L286)<br>[imagedisc.py · _sample · L289–300](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L289-L300)<br>[imagedisc.py · _sector_q · L312–328](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L312-L328)<br>[imagedisc.py · SplineCorrection · L171–179](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L171-L179)<br>[imagedisc.py · write_iso · L447–520](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L447-L520)<br>[imagedisc.py · verify_iso · L523–555](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/imagedisc.py#L523-L555) |
| `discprobe/cd.py` | CD CIRC 与扇区布局约定 | [cd.py · raw_to_physical · L99–103](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L99-L103)<br>[cd.py · user_to_physical · L116–121](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L116-L121)<br>[cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L184-L194)<br>[cd.py · set_sector_layout · L150–155](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cd.py#L150-L155) |
| `discprobe/cdimage.py` | CD 半帧放置与独立逆映射校验 | [cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L29-L43)<br>[cdimage.py · _sector_q · L58–87](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L58-L87)<br>[cdimage.py · write_iso · L98–145](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L98-L145)<br>[cdimage.py · inverse_positions · L148–163](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L148-L163)<br>[cdimage.py · verify_iso · L166–245](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/cdimage.py#L166-L245) |
| `discprobe/discfiles.py` | 可选文件保留区与容量布局 | [discfiles.py · plan · L133–241](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/discfiles.py#L133-L241)<br>[discfiles.py · add_arguments · L329–335](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/discfiles.py#L329-L335) |
| `discprobe/image_output.py` | 生成镜像的验证伴随文件 | [image_output.py · mark_checked · L26–47](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/image_output.py#L26-L47)<br>[image_output.py · verify_generated · L50–56](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/image_output.py#L50-L56) |
| `discprobe/disexport.py` | 三次轨距转换与导出门槛 | [disexport.py · dis_angle_map · L32–46](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L32-L46)<br>[disexport.py · target_angle · L49–56](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L49-L56)<br>[disexport.py · fit_preset · L59–105](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L59-L105)<br>[disexport.py · preset_json · L108–117](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L108-L117)<br>[disexport.py · export · L120–237](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disexport.py#L120-L237) |
| `discprobe/numerics.py` | 仓库内优化器及其数值判据 | [numerics.py · least_squares · L165–239](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/numerics.py#L165-L239)<br>[numerics.py · _trust_step · L242–275](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/numerics.py#L242-L275)<br>[numerics.py · solution_certificate · L113–162](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/numerics.py#L113-L162) |
| `discprobe/disinstall.py` | DiscImageStudio 预设目标与合并 | [disinstall.py · default_path · L39–44](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disinstall.py#L39-L44)<br>[disinstall.py · install · L100–112](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/disinstall.py#L100-L112) |
| `discprobe/__main__.py` | CLI 分派与生效调用默认值 | [__main__.py · _geo_clv · L286–445](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L286-L445)<br>[__main__.py · cmd_timing · L686–741](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L686-L741)<br>[__main__.py · cmd_geo · L889–1094](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L889-L1094)<br>[__main__.py · cmd_image · L1301–1498](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1301-L1498)<br>[__main__.py · cmd_disexport · L1711–1840](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L1711-L1840)<br>[__main__.py · _build_parser · L2370–3048](https://github.com/Ashley-QwQ/disc-probe/blob/17a9a6bd5fd3791e0e4b37937495046ad5940c10/discprobe/__main__.py#L2370-L3048) |
