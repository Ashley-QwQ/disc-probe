# 附录 D：自检记录

1.0.1 源码快照 `7f722468` (2026-12-17)。返回[算法参考](../algorithm.md) · [English](../../en/appendix/self-checks.md)

S.1–S.5 保留原文档审计和 12 月 2 日重写时的复核。[S.6](#s6) 记录 12 月 6 日复跑结果，并说明哪些沿用旧结果。

**历史记录。** 下列数值和“通过”均属于原审计（S.6 为 `124fa03`）。2026-12-17 只更新了源码定位，没有重跑这些数值实验。旧 CD 容量示例采用 249 扇区预留，1.0.1 的 Linux 默认值见[§8.6](../algorithm.md#s8)。

数值检查使用合成数据、源码定义和打包图案。审计网格、扰动和容差见各条检查。

<a id="s1"></a>

## S.1 已执行的检查（原审计）

| 检查 | 结果 | 执行证据与边界 | 出处 |
|---|---|---|---|
| 螺旋半径及两种角公式 | 通过 | 取 b=133.3×10⁻⁶ mm/信道位、r₀=24 mm、p=0.74×10⁻³ mm/圈，在 1001 个地址（0 加从 1 到 8×10¹⁰ 信道位的等比网格）检查。角差最大 8.731e-11 rad，半径差最大 1.421e-14 mm。算法参考 §3.1 给出有理化证明。 | [calib.py · theta · L98–103](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L98-L103)<br>[imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) |
| u′ 换算与地址平移等价 | 通过 | L∈{−35,−5,−0.2,0,0.2,5,35} mm；包含自由转角常数 C_d 的等式最大角差为 1.164e-10 rad，最大半径差为 1.421e-14 mm。算法参考 §8.2 有完整推导。 | [photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759) |
| L/r 数值例子 | 通过 | 执行未改动的纯 _basis 函数：L=1 mm、r=40 mm 得 0.025 rad，即 1.4323944878270582°。这检查照片局部基函数，不把它解释成有限位移的精确物理定律。 | [pcal.py · _basis · L849–850](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L849-L850) |
| 模型解析雅可比 | 通过 | 在四个地址用中心差分比对，Θ_u 最大相对差 2.917e-11，Θ_v 为 2.834e-07。 | [calscan.py · _dtheta · L50–53](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calscan.py#L50-L53) |
| 写图／DIS 符号与样条截断 | 通过 | 已知一次样条在测试数组上给出严格相反的原生绘图角与 DIS 目标角；超出 [25,55] mm 时保持端点值。该测试样条是夹具，不是生产平滑选择。 | [imagedisc.py · SplineCorrection · L180–188](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L180-L188)<br>[disexport.py · target_angle · L52–59](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L52-L59) |
| 合成计时例子 | 通过 | 真实 T=0.021 s，返回 0.02099999737957099 s，绝对误差 2.620e-09 s，保留 50 点。359°、0°、1° 保存为均值 360.0°、离散 0.817°、SEM 0.471°；均值按整圈取模为 0°。 | [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L136)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L169-L186) |
| 多图共识边界顺序 | 通过 | 四张合格图分成两个互斥二人组时返回 photos_disagree（2<3）；三张中一张宽区间桥接两个不相交窄区间时返回 ambiguous_majority（2 已达人数要求）；两张不同且姿态不同的图，区间 [−1,1] 与 [1,3] 接受公共端点 L=1 mm。 | [photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) |
| 打包检查图案与读取模板 | 已执行；差异已记录 | 生成的完整 .npy 文件散列与 TARGET_SHA256 一致；4,429,736 个圆环核心点全部匹配；PN 区 11,798,768 点中 858,680 点不同。算法参考 §5.3 给出精确取样约定。这是已观察差异，不是代数自检失败，也不能证明 L 偏差。 | [checkdisc.py · <module> · L11–22](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L11-L22)<br>[checkdisc.py · build_design · L40–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L40-L70)<br>[pcal.py · design_burn · L176–180](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L176-L180) |
| 所有生产阈值与默认值可追溯 | 通过 | 核查 298 组参数及算法参考 §2–8的数值分支；函数引用具名常量时补充定义链出处。示例推导值单独标明，API 与 CLI 差异保留。缺少证据的物理性能保证仍标为【未在源码中确认】。 | 见附录 A、C；每行／分支附精确出处。 |
| 文件、函数名与行号 | 通过 | 检查最终固定链接的 SHA、文件存在与行段有效性；用 Python AST 核对具名函数；将证据原文及参数出处原文与固定提交的 git show 比较。下面的明确抽查样本超过要求的 10 个。 | 见算法参考 §10 与 S.3。 |

<a id="s2"></a>

## S.2 角度单位审计

本文链路中没有发现未交代的度 ↔ 弧度转换。度制阈值只出现在度制残差路径上；模型边界处的显式换算列于下表。这是源码与量纲核查，不代表未指定的第三方读取方的行为。

| 边界 | 核实的单位处理 | 出处 |
|---|---|---|
| 时间戳 → 周期 | 先减基准再由 ns 转 s；摘要才转 ms／µs | [analysis.py · estimate_period · L73–78](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L78)<br>[analysis.py · PeriodFit.summary · L67–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L67-L70) |
| 参考插值与圆周估计 | 秒残差除 T 转为 rad 相位；均值／离散乘 180/π 保存为度 | [analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L189-L211)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L169-L186) |
| 阶梯展开与求解 | 预测 rad 转度作整圈判定；相位和误差由度转 rad 后进入加权解 | [geo.py · Ladder._add · L445–449](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L445-L449)<br>[geo.py · Ladder.fit · L379–416](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L379-L416) |
| 临时 Bend 与最终样条 | Bend／样条残差保持度；Bend 进入预测时转 rad，图像添加 radians(Φ) | [geo.py · Ladder._predict · L224–226](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L224-L226)<br>[imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) |
| 照片极坐标、投票与 IRLS | 极角、转角和 tau 为 rad；度制窗口经 /360×N 转采样数；稳健角度下限用 radians(0.05) | [pcal.py · polar_sample · L587–603](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L587-L603)<br>[pcal.py · votes · L797–846](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L797-L846)<br>[pcal.py · fit_votes · L853–864](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L853-L864) |
| 照片输出与共识 | 拟合 c、角残差 RMS 和谐波幅值转度报告；拍摄姿态差在度域折返 | [pcal.py · _scan_range · L1313–1347](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1313-L1347)<br>[photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) |
| DIS 拟合与重放相位常数 | 目标为 rad；减 radians(Φ)；优化残差乘 180/π；重放用 radians() 读取 c_deg | [disexport.py · target_angle · L52–59](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L52-L59)<br>[disexport.py · fit_preset · L75–111](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L75-L111)<br>[read_completion.py · _reapply · L225–233](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/read_completion.py#L225-L233) |

<a id="s3"></a>

## S.3 明确列出的源码出处抽查

下表每个函数都核对了 AST 定义和所引行号范围（样本数超过要求的 10 个）。

| 函数 | 结果 |
|---|---|
| [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L136) | AST 定义与引用行段均已核实 |
| [analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L189-L211) | AST 定义与引用行段均已核实 |
| [analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L169-L186) | AST 定义与引用行段均已核实 |
| [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L534-L592) | AST 定义与引用行段均已核实 |
| [geo.py · Ladder._n_end · L196–206](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L196-L206) | AST 定义与引用行段均已核实 |
| [geo.py · Ladder.fit · L379–416](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L379-L416) | AST 定义与引用行段均已核实 |
| [geo.py · Ladder.dense_correction · L1170–1444](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1170-L1444) | AST 定义与引用行段均已核实 |
| [varpitch.py · _loo_refinement_mask · L110–125](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L110-L125) | AST 定义与引用行段均已核实 |
| [varpitch.py · repeated_spline · L157–182](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L157-L182) | AST 定义与引用行段均已核实 |
| [checkdisc.py · build_design · L40–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L40-L70) | AST 定义与引用行段均已核实 |
| [pcal.py · scan_L · L741–786](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L741-L786) | AST 定义与引用行段均已核实 |
| [pcal.py · votes · L797–846](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L797-L846) | AST 定义与引用行段均已核实 |
| [pcal.py · fit_votes · L853–864](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L853-L864) | AST 定义与引用行段均已核实 |
| [pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389) | AST 定义与引用行段均已核实 |
| [photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) | AST 定义与引用行段均已核实 |
| [photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759) | AST 定义与引用行段均已核实 |
| [imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) | AST 定义与引用行段均已核实 |
| [cdimage.py · verify_iso · L162–241](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L162-L241) | AST 定义与引用行段均已核实 |
| [disexport.py · fit_preset · L62–111](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L62-L111) | AST 定义与引用行段均已核实 |
| [numerics.py · least_squares · L165–239](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/numerics.py#L165-L239) | AST 定义与引用行段均已核实 |

<a id="s4"></a>

## S.4 复现核心代数检查

在已检出的仓库根目录、数值依赖齐全的环境中运行。脚本调用未修改的生产函数，不访问光驱；容差属于审计设定。

```python
"""Device-free numerical audit for the documentation; run from the pinned repository."""
import ast
import json
import math
from pathlib import Path
import sys

import numpy as np

REPO = Path.cwd()
sys.path.insert(0, str(REPO))
from discprobe.calib import theta, rate
from discprobe.calscan import _dtheta
from discprobe.photo import shifted_u
from discprobe.imagedisc import _design_polar, SplineCorrection
from discprobe.disexport import target_angle

report = {}
b, r0, pitch = 133.3e-6, 24.0, 0.74e-3
u, v = r0 / b, pitch / b
n = np.r_[0., np.geomspace(1., 8e10, 1000)]
S = np.sqrt(u*u + v*n/math.pi)
direct = 2*math.pi*(S-u)/v
rational = theta(n, u, v)
err = float(np.max(np.abs(direct-rational)))
assert err < 5e-10
report['theta_forms_max_abs_rad'] = err
r = b*S
area_radius = np.sqrt(r0*r0 + pitch*b*n/math.pi)
err = float(np.max(np.abs(r-area_radius)))
assert err < 5e-13
report['radius_forms_max_abs_mm'] = err

fit = dict(u=u, v=v, bit_nm_assumed=133.3, media='dvd')
shift_err, radius_err = [], []
for L in (-35., -5., -.2, 0., .2, 5., 35.):
    d = L/b
    up = shifted_u(fit, dict(written=True, L_mm=L))
    constant = 2*math.pi/v * (up-u)
    shift_err.append(float(np.max(np.abs(theta(n-d,u,v) - (theta(n,up,v)+constant)))))
    radius_err.append(float(np.max(np.abs(b*np.sqrt(u*u+v*(n-d)/math.pi) - b*np.sqrt(up*up+v*n/math.pi)))))
assert max(shift_err) < 5e-10
assert max(radius_err) < 5e-13
report['address_shift_max_abs_rad'] = max(shift_err)
report['address_shift_radius_max_abs_mm'] = max(radius_err)
report['address_shift_L_mm'] = [-35., -5., -.2, 0., .2, 5., 35.]

# Execute the exact pure basis function from pcal.py without importing its image
# dependency. This verifies its L/r column, not the optical reader end-to-end.
source = (REPO/'discprobe/pcal.py').read_text()
tree = ast.parse(source)
basis_node = next(x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name == '_basis')
ns = {'np': np}
exec(compile(ast.Module(body=[basis_node], type_ignores=[]), 'discprobe/pcal.py:_basis', 'exec'), ns)
L, radius = 1., 40.
local = float((ns['_basis'](np.array([0.]), np.array([radius])) @ np.array([0., L, 0., 0., 0., 0.]))[0])
assert math.isclose(local, .025, rel_tol=1e-15)
report['L_over_r_example'] = dict(L_mm=L, r_mm=radius, phase_rad=local, phase_deg=math.degrees(local))

# Analytic derivatives against finite differences at representative addresses.
points = np.array([1e6, 1e9, 4e10, 8e10])
du,dv = _dtheta(points,u,v)
du_fd = (theta(points,u+1.,v)-theta(points,u-1.,v))/2.
dv_fd = (theta(points,u,v+1e-4)-theta(points,u,v-1e-4))/(2e-4)
rel_u = float(np.max(np.abs((du_fd-du)/du)))
rel_v = float(np.max(np.abs((dv_fd-dv)/dv)))
assert rel_u < 1e-7 and rel_v < 1e-5
report['jacobian_finite_difference_max_relative'] = dict(u=rel_u, v=rel_v)

# Known correction verifies output sign, explicit degrees-to-radians conversion,
# and clipping of the saved spline outside its valid support interval.
corr = SplineCorrection({'t':[25.,25.,55.,55.], 'c':[1.,4.], 'k':1},25.,55.)
rc, picture_angle = _design_polar(u,v,b,points,corr)
track_angle = target_angle(points,u,v,133.3,corr)
sign_err = float(np.max(np.abs(picture_angle+track_angle)))
assert sign_err < 1e-12
assert np.allclose(corr(np.array([0.,25.,40.,55.,80.])),[1.,1.,2.5,4.,4.],rtol=0,atol=1e-12)
report['drawing_vs_track_sign_max_abs_rad'] = sign_err
report['spline_clipping_check'] = 'passed'

print(json.dumps(report,indent=2))
```

<a id="s5"></a>

## S.5 12 月 2 日重写时的复核

以下为 2026-12-02 源码快照的历史结果。该次审计之后加上的 DVD LOO 数值见 S.6。

**1. 重跑 S.4。** 输出与原审计记录完全一致：

| 键 | 值 |
|---|---|
| `theta_forms_max_abs_rad` | 8.731149137020111e-11 |
| `radius_forms_max_abs_mm` | 1.4210854715202004e-14 |
| `address_shift_max_abs_rad` | 1.1641532182693481e-10 |
| `address_shift_radius_max_abs_mm` | 1.4210854715202004e-14 |
| `L_over_r_example` | L = 1 mm、r = 40 mm → 0.025 rad = 1.4323944878270582° |
| `jacobian_finite_difference_max_relative` | u 2.9166649342596566e-11；v 2.83426771249237e-07 |
| `drawing_vs_track_sign_max_abs_rad` | 0.0 |
| `spline_clipping_check` | passed |

**2. 符号重推**（SymPy，不调用仓库代码；脚本见下）。每个恒等式严格成立：

| 恒等式 | 结果 |
|---|---|
| $r\,dr=(pb/2\pi)\,dn,\ r(0)=r_0 \Rightarrow r(n)=bS(n)$，其中 $u=r_0/b,\ v=p/b$ | 成立 |
| $\frac{2\pi}{v}(S-u)=\frac{2n}{S+u}$ | 成立 |
| $d\Theta/dn=1/S=b/r$ | 成立 |
| $\Theta_u=-2n/[S(S+u)]$，$\Theta_v=-n^2/[\pi S(S+u)^2]$ | 成立 |
| $S(n-d;u,v)=S(n;u',v)$，$u'^2=u^2-vd/\pi$ | 成立 |
| $\Theta(n-d;u,v)=\Theta(n;u',v)+\frac{2\pi}{v}(u'-u)$ | 成立 |
| 一阶：$d=L/b$ 时 $\Theta(n)-\Theta(n-d)\approx d/S=L/r$ | 成立 |
| `_lba_at_turns` 的反解 $n=\pi(S_x^2-u^2)/v$ 与范围映射 $n(r)=\pi[(r/b)^2-u'^2]/v$ | 成立 |
| DIS：$d\Theta_D/dr=2\pi/(p_0h)$，且 $dn_D/dr\cdot b = r\,d\Theta_D/dr$（沿轨长度） | 成立 |

**3. 数值与角度单位换算重算。**

| 量 | 值 | 用于 |
|---|---|---|
| `CD_FRAME_MM` = 588 × 277.66e-6 | 0.16326408 mm | §8.2 |
| `cd.BIT_NM` = 1200e6 / 4321800 | 277.66208524226016 nm → 0.163265306… mm/帧 | §8.2 |
| 两尺度之差 | 7.51 ppm | §8.2、D5 |
| CD / DVD 每扇区位数 | 98 × 588 = 57624；13 × 2976 = 38688 | §3.2、§8.4 |
| CD-DA 每音频字节位数 | 57624 / 2352 = 24.5 | §3.2 |
| 极坐标步长；121 点高通；高斯 σ | 0.1°；12.1°；(8 × 0.25 mm, 80 × 0.1°) = (2 mm, 8°) | §6.1 |
| 圆环平均；步长；方向数 | 30 × 0.5° = 15°；15 × 0.5° = 7.5°；720/15 = 48 | §5.6 |
| v1 最大误差 $2\delta$ | 一个样本 = 0.1° | §6.3 |
| $L/r$ 示例 | 1/40 rad = 1.4324° | §5.1 |
| 1.5°、0.05°、0.3° 换算为 rad | 0.026180、0.000873、0.005236 | §2.7、§6.4 |
| CD 半帧中心 | 51 + 5.5 × 17 = 144.5；51 + 21.5 × 17 = 416.5（出处 `cdimage._labels`） | §8.5 |
| 10 / 5 µm 时 DVD 分组长度 | 2 × 16 × 0.13333 = 4.27 µm < 5；1 × 16 × 0.13333 = 2.13 µm < 2.5 | §8.4 |
| 密集预算、稀疏区间和中点间距 | 384 − 64 = 320；1.1 × 0.35 = 0.385 mm；2 × 0.025 = 0.05 mm | §4.3–4.4 |
| CD 上限；定时器别名；搜索频带 | 359849 − 249 = 359600；15.625、7.8125、5.2083 ms；2.5–333.3 Hz | §8.6、§2.6、§2.5 |
| PN 区差异比例 | 858680 / 11798768 = 7.27770899 % | §5.3 |

**4. 源码抽查。** 在克隆中直接阅读：`pcal.GATE` 与 `verdict` 判定顺序（§7.2）、`photo.shifted_u`（§8.2）、`pcal.CD_FRAME_MM` 与极坐标常数（§6.1）、`cd.py` 常数与 `DELAY = 4·slot + 2·[slot<12] + [slot 为偶数]`（§8.5）、`cdimage._labels` 半帧中心（§8.5）、`__main__` 中 CD/BD 默认值（A.1–A.2）、`analysis.estimate_period` 谐波循环（§2.5）、`calscan._report` 中 `r0_mm_at_bit` / `inner_radius_mm` 的命名（R4）、`checkdisc.py` 与 `tests/test_checkdisc.py` 中的素材名（R2）、`numerics.solution_certificate` 的范围（R3）、`imagedisc.workers`（R7）。均与重写后的文字一致。

**5. 本次重写的出处检查。** 重写后的六个中文文件中，每个源码链接都在克隆中逐一解析。原文共引用 618 个不同的（文件，行号范围）；除有意更正的一处（R3）外，其余 617 个全部保留，没有新增凭空引用。所有被引文件都存在，所有范围都在文件行数之内。链接标题中具名的函数、类或常量共 1234 处，其 AST 定义都与所引范围重叠（含装饰器和模块常量）。

**6. 事实保留检查。** 原文共有 308 个不同数值；除旧版章节号（3.6、9.5、14.2 等）外，全部出现在重写稿中。代码片段也做了比对：差异只来自改写成 LaTeX 的片段（如 `k_i` → $k_i$）或调整空格（如 `lead_lba=0` → `lead_lba = 0`）。这些是机械性的代理检查；正文另外逐节人工对照过。被移动或合并的内容见 R9 与 R17。

**重推脚本**（需安装 SymPy；输出上文的恒等式与数值）：

```python
"""Independent re-derivation of the core formulas and unit conversions (no repository code)."""
import json
import math

import sympy as sp

out = {}
n, u, v, b, r0, p, d, L, r = sp.symbols("n u v b r0 p d L r", positive=True)
S = sp.sqrt(u**2 + v*n/sp.pi)

# 1. r(n) from thin-track integration: r dr = (p b / 2pi) dn, r(0)=r0
rr = sp.Function("rr")
sol = sp.dsolve(sp.Eq(rr(n)*rr(n).diff(n), p*b/(2*sp.pi)), rr(n), ics={rr(0): r0})
sol = [s for s in (sol if isinstance(sol, list) else [sol]) if s.rhs.subs({n: 1, p: 1, b: 1, r0: 1}).is_positive][0]
out["r_of_n_matches_bS"] = sp.simplify(sol.rhs - b*S.subs({u: r0/b, v: p/b})) == 0

# 2. two angle forms and the derivative
th1 = 2*sp.pi/v*(S - u)
th2 = 2*n/(S + u)
out["theta_forms_equal"] = sp.simplify(th1 - th2) == 0
out["dtheta_dn_is_1_over_S"] = sp.simplify(sp.diff(th1, n) - 1/S) == 0
out["dtheta_dn_is_b_over_r"] = sp.simplify(sp.diff(th1, n) - b/(b*S)) == 0

# 3. Jacobian
out["theta_u"] = sp.simplify(sp.diff(th2, u) - (-2*n/(S*(S+u)))) == 0
out["theta_v"] = sp.simplify(sp.diff(th2, v) - (-n**2/(sp.pi*S*(S+u)**2))) == 0

# 4. address shift via u'
up = sp.sqrt(u**2 - v*d/sp.pi)
S_shift = sp.sqrt(u**2 + v*(n-d)/sp.pi)
S_up = sp.sqrt(up**2 + v*n/sp.pi)
out["S_identity"] = sp.simplify(S_shift - S_up) == 0
Cd = 2*sp.pi/v*(up - u)
out["theta_shift_identity"] = sp.simplify(2*sp.pi/v*(S_shift - u) - (2*sp.pi/v*(S_up - up) + Cd)) == 0

# 5. first-order L/r: -Theta(n-d) + Theta(n) ~ d*dTheta/dn = (L/b)*(b/r) = L/r
first = sp.series(th1.subs(n, n) - th1.subs(n, n - d), d, 0, 2).removeO()
out["first_order_shift_is_L_over_r"] = sp.simplify(first.subs(d, L/b) - L/(b*S)) == 0

# 6. inverse map used by _lba_at_turns and the CLI extent
th = sp.symbols("theta", positive=True)
Sx = u + v*th/(2*sp.pi)
nx = sp.pi*(Sx**2 - u**2)/v
out["lba_at_turns_inverse"] = sp.simplify(th1.subs(n, nx) - th) == 0
rad = sp.symbols("R", positive=True)
n_of_r = sp.pi*((rad/b)**2 - u**2)/v
out["n_of_r_inverse"] = sp.simplify(b*S.subs(n, n_of_r) - rad) == 0

# 7. DIS integrals: dTheta_D/dr = 2pi/(p0 h) and track length
rho, p0 = sp.symbols("rho p0", positive=True)
h = sp.Function("h")
I = sp.Integral(2*sp.pi*rho/h(rho), (rho, sp.Symbol("ri"), r))
thD = sp.Integral(2*sp.pi/h(rho), (rho, sp.Symbol("ri"), r))/p0
out["dis_dtheta_dr"] = sp.simplify(sp.diff(thD, r) - 2*sp.pi/(p0*h(r))) == 0
out["dis_track_length"] = sp.simplify(sp.diff(I/(p0), r) - r*sp.diff(thD, r)) == 0

# 8. numbers and unit conversions
num = {}
num["CD_FRAME_MM"] = 588*277.66e-6
num["cd_BIT_NM"] = 1200e6/4321800
num["cd_frame_from_BIT_NM_mm"] = 588*num["cd_BIT_NM"]*1e-6
num["ppm_difference"] = (num["cd_frame_from_BIT_NM_mm"]/num["CD_FRAME_MM"] - 1)*1e6
num["bits_per_audio_byte"] = 57624/2352
num["CD_sector_bits"] = 98*588
num["DVD_sector_bits"] = 13*2976
num["L_over_r_rad"] = 1/40
num["L_over_r_deg"] = math.degrees(1/40)
num["polar_step_deg"] = 360/3600
num["hp_121_bins_deg"] = 121*360/3600
num["smooth_radial_mm"] = 8*0.25
num["smooth_angular_deg"] = 80*360/3600
num["ring_mean_deg"] = 30*360/720
num["ring_stride_deg"] = 15*360/720
num["ring_directions"] = 720/15
num["max_2delta_deg"] = 360/3600
num["thin_interval_mm"] = 1.1*0.35
num["thin_interval_dvd_loo_mm"] = 1.1*0.7
num["min_midpoint_gap_mm"] = 2*0.025
num["dense_fit_budget"] = 384 - 384//6
num["cd_cap"] = 359849 - 249
num["1.5deg_in_rad"] = 1.5*math.pi/180
num["0.05deg_in_rad"] = math.radians(0.05)
num["0.3deg_in_rad"] = math.radians(0.3)
num["half_frame_first"] = 51 + 5.5*17
num["half_frame_second"] = 51 + 21.5*17
num["dvd_group_10um_bytes_len_um"] = 2*16*0.13333
num["dvd_group_5um_bytes_len_um"] = 1*16*0.13333
num["timer_alias_ms"] = [15.625/k for k in (1, 2, 3)]
num["period_search_Hz"] = [1/0.4, 1/0.003]
num["pn_mismatch_pct"] = 858680/11798768*100
num["cells"] = 6000*6000
num["rpm_from_T_example"] = 60/0.021
out["numbers"] = num
print(json.dumps(out, indent=1, default=str))
```


<a id="s6"></a>

## S.6 2026-12-06 复跑（`124fa03`）

| 检查 | 12 月 2 日记录 | 12 月 6 日结果 |
|---|---|---|
| 中英两版 S.4 核心代数 | S.5.1 的八项结果 | 八项都一致，包括两个雅可比误差和样条截断检查。 |
| 默认读取器与余数符号合成扫动 | v1、+1；冻结版符号的误差上限为一个样本 | 默认 v2、−1。同一回归用例中，显式 +1 的扫动峰峰值仍超过 0.15°，修正符号的绝对误差低于 0.003°。 |
| 打包 DVD 目标和读取器模板 | SHA-256 `052d1835137d0b9173251d14ea44212b85acef2e8eb7c3970957114991565be7`；圆环差异 0 / 4,429,736，PN 区差异 858,680 / 11,798,768 | 哈希和计数均一致。按 §5.3 重建数组，并在 36,000,000 个格点中心采样模板。 |
| DVD 加 LOO 的密集探点 | 0.35 mm；每五对验一对；验证预算 64 个地址、拟合预算 320 个；稀疏阈值 0.385 mm | 0.7 mm；每个区间每三对验一对；验证预算 96 个地址、拟合预算 288 个；稀疏阈值 0.77 mm。CD、角度法 BD 和 DVD slope 的间距、频率、预算仍为原值。 |
| DVD 整 ECC 块重试和原点 | 无整块搜索 | 注入四种扫描结果，均恢复了对应的 −2、−1、+1、+2 块，并复用同一几何状态。133.3 nm/位时一块长 82.5137664 mm；一块和两块的容差依次为 3.825137664 和 4.650275328 mm。四种情况下代入等价的照片 $L$ 和读完成扇区数，平移后的原点差都为零。 |

计时合成用例和共识边界用例沿用 12 月 2 日的结果，对应的计时、圆周统计及 `photo_agreement` 实现未变。符号恒等式未调用仓库代码，沿用 S.5.2。几何复用和偏移等价检查使用合成输入。

**源码** [pcal.py · DEFAULT_READER · L32](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L32)<br>[pcal.py · SUBSAMPLE_SIGN · L43](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L43)<br>[geo.py · Ladder._dense_plan · L1029–1034](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1029-L1034)<br>[geo.py · Ladder.dense_correction · L1321–1430](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1321-L1430)<br>[pcal.py · read_photo · L1082–1115](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1082-L1115)<br>[photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759)<br>[read_completion.py · corrected_u · L86–91](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/read_completion.py#L86-L91)
