# Appendix D — Self-check record

1.0.1 source snapshot `7f722468` (2026-12-17). Back to the [algorithm reference](../algorithm.md) · [中文版](../../zh/appendix/self-checks.md)

S.1–S.5 preserve the original documentation audit and the December 2 rewrite checks. [S.6](#s6) records the December 6 refresh and identifies the results carried forward.

**Historical results.** All numbers and pass labels below belong to the original audits (S.6 at `124fa03`). On 2026-12-17 the source references were updated without rerunning these numerical experiments. The old CD capacity example reserves 249 sectors. See [§8.6](../algorithm.md#s8) for the 1.0.1 Linux default.

The numerical checks use synthetic data, source definitions and the packaged target. Audit grids, perturbations and tolerances are listed with the checks.

<a id="s1"></a>

## S.1 Executed checks (original audit)

| Check | Result | Executed evidence / scope | Source |
|---|---|---|---|
| Spiral radius and both angle forms | Pass | Using b=133.3×10⁻⁶ mm/bit, r₀=24 mm, p=0.74×10⁻³ mm/turn and 1001 addresses (0 plus a geometric grid from 1 to 8×10¹⁰ bits), max angle difference was 8.731e-11 rad; max radius difference was 1.421e-14 mm. Algebraic rationalization: algorithm §3.1. | [calib.py · theta · L98–103](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L98-L103)<br>[imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) |
| Shifted u′ versus address translation | Pass | For L∈{−35,−5,−0.2,0,0.2,5,35} mm, the equality including the free-rotation constant C_d had max error 1.164e-10 rad and radius error 1.421e-14 mm. Algorithm §8.2 gives the exact derivation. | [photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759) |
| L/r numerical example | Pass | Executing the unchanged pure _basis function gave L=1 mm at r=40 mm → 0.025 rad → 1.4323944878270582°. This tests the local photo basis, not an exact finite-shift physical law. | [pcal.py · _basis · L849–850](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L849-L850) |
| Analytic model Jacobian | Pass | Central finite differences at four addresses gave maximum relative differences 2.917e-11 for Θ_u and 2.834e-07 for Θ_v. | [calscan.py · _dtheta · L50–53](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calscan.py#L50-L53) |
| Writer/DIS sign and clipped spline | Pass | A known degree-one spline gave exactly opposite native drawing and DIS target angles in the checked arrays; evaluations outside [25,55] mm stayed at the endpoint values. The test spline is a fixture, not the production smoothing choice. | [imagedisc.py · SplineCorrection · L180–188](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L180-L188)<br>[disexport.py · target_angle · L52–59](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L52-L59) |
| Timing synthetic case | Pass | True T=0.021 s; returned T=0.02099999737957099 s, absolute error 2.620e-09 s, 50 retained samples. Angles 359°,0°,1° serialize mean=360.0°, scatter=0.817°, SEM=0.471°; the mean is 0° modulo a turn. | [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L136)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L169-L186) |
| Consensus boundary order | Pass | Four accepted shots split into two disjoint pairs returned photos_disagree (2<3). Three shots with a broad bridging interval and two incompatible narrow intervals returned ambiguous_majority (2 meets quorum). Two distinct, rotated shots with intervals [−1,1] and [1,3] accepted their shared endpoint L=1 mm. | [photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) |
| Packaged target and reader template | Executed; difference recorded | The full generated .npy hash matched TARGET_SHA256. All 4,429,736 ring-core cells matched the default reader; 858,680/11,798,768 PN-zone cells differed. Algorithm §5.3 gives the exact sampling convention. This is an observed discrepancy, not a failed algebra check or proof of L bias. | [checkdisc.py · <module> · L11–22](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L11-L22)<br>[checkdisc.py · build_design · L40–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L40-L70)<br>[pcal.py · design_burn · L176–180](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L176-L180) |
| Every production threshold/default cited | Pass | The 298 grouped parameter rows and the numeric branches in algorithm §2–8 were checked against code, with definition-chain citations where a function reads a named constant. Derived examples are labeled; API and CLI differences are retained. Physical performance promises without evidence remain marked 【未在源码中确认】. | See appendices A and C; exact citations are attached to each row/branch. |
| File, function and line references | Pass | All final pinned links were checked for the exact SHA, existing file and valid line interval. Code-shaped function captions were checked against Python AST definitions. Exact evidence excerpts and parameter source excerpts were compared to git show of the pinned tree. The explicit function sample below exceeds the requested ten. | See algorithm §10 and S.3. |

<a id="s2"></a>

## S.2 Angle-unit audit

No unaccounted degree ↔ radian crossing was found in the documented pipeline. Degree thresholds stay on degree-valued residual paths; explicit conversions at model boundaries are listed below. This is a source/unit audit, not a claim about unspecified third-party consumers.

| Boundary | Verified unit treatment | Source |
|---|---|---|
| Timestamp → period | ns → s after subtracting base; s → ms/µs only in summary | [analysis.py · estimate_period · L73–78](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L78)<br>[analysis.py · PeriodFit.summary · L67–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L67-L70) |
| Reference interpolation and circular estimator | Residual seconds divided by T → phase rad; mean/scatter ×180/π → saved deg | [analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L189-L211)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L169-L186) |
| Ladder unwrapping and solve | Predicted rad → deg for whole-turn decision; phase/sigma deg → rad before the weighted solve | [geo.py · Ladder._add · L445–449](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L445-L449)<br>[geo.py · Ladder.fit · L379–416](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L379-L416) |
| Temporary Bend and final spline | Bend/spline residuals remain deg; Bend enters prediction through radians(); image adds radians(Φ) | [geo.py · Ladder._predict · L224–226](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L224-L226)<br>[imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) |
| Photo polar grid, votes and IRLS | Polar angles, rotations and vote tau are rad; windows in deg are converted by /360×N; robust angular floor uses radians(0.05) | [pcal.py · polar_sample · L587–603](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L587-L603)<br>[pcal.py · votes · L797–846](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L797-L846)<br>[pcal.py · fit_votes · L853–864](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L853-L864) |
| Photo reporting and consensus | Fitted c, angular residual RMS and harmonic amplitude → deg for reports; pose distance is wrapped in deg | [pcal.py · _scan_range · L1313–1347](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1313-L1347)<br>[photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) |
| DIS fitting and saved completion intercept | Target rad; subtract radians(Φ); residual ×180/π for optimization; replay reads c_deg with radians() | [disexport.py · target_angle · L52–59](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L52-L59)<br>[disexport.py · fit_preset · L75–111](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L75-L111)<br>[read_completion.py · _reapply · L225–233](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/read_completion.py#L225-L233) |

<a id="s3"></a>

## S.3 Explicit source-reference sample

Each function below was checked for its AST definition and cited line range (the sample exceeds the ten requested).

| Function | Result |
|---|---|
| [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L136) | AST definition and cited range verified |
| [analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L189-L211) | AST definition and cited range verified |
| [analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L169-L186) | AST definition and cited range verified |
| [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L534-L592) | AST definition and cited range verified |
| [geo.py · Ladder._n_end · L196–206](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L196-L206) | AST definition and cited range verified |
| [geo.py · Ladder.fit · L379–416](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L379-L416) | AST definition and cited range verified |
| [geo.py · Ladder.dense_correction · L1170–1444](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1170-L1444) | AST definition and cited range verified |
| [varpitch.py · _loo_refinement_mask · L110–125](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L110-L125) | AST definition and cited range verified |
| [varpitch.py · repeated_spline · L157–182](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L157-L182) | AST definition and cited range verified |
| [checkdisc.py · build_design · L40–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L40-L70) | AST definition and cited range verified |
| [pcal.py · scan_L · L741–786](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L741-L786) | AST definition and cited range verified |
| [pcal.py · votes · L797–846](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L797-L846) | AST definition and cited range verified |
| [pcal.py · fit_votes · L853–864](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L853-L864) | AST definition and cited range verified |
| [pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389) | AST definition and cited range verified |
| [photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) | AST definition and cited range verified |
| [photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759) | AST definition and cited range verified |
| [imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) | AST definition and cited range verified |
| [cdimage.py · verify_iso · L162–241](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L162-L241) | AST definition and cited range verified |
| [disexport.py · fit_preset · L62–111](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L62-L111) | AST definition and cited range verified |
| [numerics.py · least_squares · L165–239](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/numerics.py#L165-L239) | AST definition and cited range verified |

<a id="s4"></a>

## S.4 Reproduce the core algebra checks

Run from the checked-out repository with its numerical dependencies. It calls the unchanged production functions and does not access a drive. Tolerances belong to the audit.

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

## S.5 December 2 rewrite checks

Historical results from the December 2, 2026 source snapshot. The DVD LOO values added after that audit are recorded in S.6.

**1. S.4 re-run.** Output identical to the recorded audit:

| Key | Value |
|---|---|
| `theta_forms_max_abs_rad` | 8.731149137020111e-11 |
| `radius_forms_max_abs_mm` | 1.4210854715202004e-14 |
| `address_shift_max_abs_rad` | 1.1641532182693481e-10 |
| `address_shift_radius_max_abs_mm` | 1.4210854715202004e-14 |
| `L_over_r_example` | L = 1 mm, r = 40 mm → 0.025 rad = 1.4323944878270582° |
| `jacobian_finite_difference_max_relative` | u 2.9166649342596566e-11; v 2.83426771249237e-07 |
| `drawing_vs_track_sign_max_abs_rad` | 0.0 |
| `spline_clipping_check` | passed |

**2. Symbolic re-derivation** (SymPy, no repository code; script below). Every identity holds exactly:

| Identity | Result |
|---|---|
| $r\,dr=(pb/2\pi)\,dn,\ r(0)=r_0 \Rightarrow r(n)=bS(n)$ with $u=r_0/b,\ v=p/b$ | true |
| $\frac{2\pi}{v}(S-u)=\frac{2n}{S+u}$ | true |
| $d\Theta/dn=1/S=b/r$ | true |
| $\Theta_u=-2n/[S(S+u)]$, $\Theta_v=-n^2/[\pi S(S+u)^2]$ | true |
| $S(n-d;u,v)=S(n;u',v)$ with $u'^2=u^2-vd/\pi$ | true |
| $\Theta(n-d;u,v)=\Theta(n;u',v)+\frac{2\pi}{v}(u'-u)$ | true |
| first order: $\Theta(n)-\Theta(n-d)\approx d/S=L/r$ for $d=L/b$ | true |
| `_lba_at_turns` inverse $n=\pi(S_x^2-u^2)/v$ and extent map $n(r)=\pi[(r/b)^2-u'^2]/v$ | true |
| DIS: $d\Theta_D/dr=2\pi/(p_0h)$ and $dn_D/dr\cdot b = r\,d\Theta_D/dr$ (track length) | true |

**3. Numbers and angle-unit conversions recomputed.**

| Quantity | Value | Used in |
|---|---|---|
| `CD_FRAME_MM` = 588 × 277.66e-6 | 0.16326408 mm | §8.2 |
| `cd.BIT_NM` = 1200e6 / 4321800 | 277.66208524226016 nm → 0.163265306… mm/frame | §8.2 |
| Scale difference | 7.51 ppm | §8.2, D5 |
| CD / DVD bits per sector | 98 × 588 = 57624; 13 × 2976 = 38688 | §3.2, §8.4 |
| CD-DA bits per audio byte | 57624 / 2352 = 24.5 | §3.2 |
| Polar step; 121-bin high-pass; Gaussian σ | 0.1°; 12.1°; (8 × 0.25 mm, 80 × 0.1°) = (2 mm, 8°) | §6.1 |
| Ring mean; stride; directions | 30 × 0.5° = 15°; 15 × 0.5° = 7.5°; 720/15 = 48 | §5.6 |
| Max v1 error $2\delta$ | one sample = 0.1° | §6.3 |
| $L/r$ example | 1/40 rad = 1.4324° | §5.1 |
| 1.5°, 0.05°, 0.3° in rad | 0.026180, 0.000873, 0.005236 | §2.7, §6.4 |
| CD half-frame centres | 51 + 5.5 × 17 = 144.5; 51 + 21.5 × 17 = 416.5 (source: `cdimage._labels`) | §8.5 |
| DVD group length at 10 / 5 µm | 2 × 16 × 0.13333 = 4.27 µm < 5; 1 × 16 × 0.13333 = 2.13 µm < 2.5 | §8.4 |
| Dense budget, thin interval and midpoint gap | 384 − 64 = 320; 1.1 × 0.35 = 0.385 mm; 2 × 0.025 = 0.05 mm | §4.3–4.4 |
| CD cap; timer aliases; search band | 359849 − 249 = 359600; 15.625, 7.8125, 5.2083 ms; 2.5–333.3 Hz | §8.6, §2.6, §2.5 |
| PN-zone mismatch | 858680 / 11798768 = 7.27770899 % | §5.3 |

**4. Source spot checks.** Read directly in the clone: `pcal.GATE` and `verdict` order (§7.2), `photo.shifted_u` (§8.2), `pcal.CD_FRAME_MM` and polar constants (§6.1), `cd.py` constants and `DELAY = 4·slot + 2·[slot<12] + [slot even]` (§8.5), `cdimage._labels` half-frame centres (§8.5), `__main__` CD/BD defaults (A.1–A.2), `analysis.estimate_period` harmonic loop (§2.5), `calscan._report` naming of `r0_mm_at_bit` / `inner_radius_mm` (R4), `checkdisc.py` and `tests/test_checkdisc.py` asset names (R2), `numerics.solution_certificate` range (R3), `imagedisc.workers` (R7). All matched the rewritten text.

**5. Citation check of this rewrite.** Every source link in the six rewritten English files was resolved against the clone. The original cited 618 distinct (file, line range) pairs; all 617 that were not deliberately corrected (R3) are still cited, and none was invented. All cited files exist and every range lies inside its file. For all 1234 link captions that name a function, class or constant, the AST definition of that name overlaps the cited range (decorators and module constants included).

**6. Fact-preservation check.** The original contains 309 distinct numbers; every one also appears in the rewrite, except section numbers of the old layout (3.6, 9.5, 14.2, …). Code spans were compared too: the differences are spans rewritten as LaTeX (for example `k_i` → $k_i$) or re-spaced (for example `lead_lba=0` → `lead_lba = 0`). These checks are mechanical proxies; the prose was also compared section by section by hand. Items moved or merged are listed in R9 and R17.

**Re-derivation script** (run with SymPy installed; prints the identities and numbers above):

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

## S.6 Checks on 2026-12-06 (`124fa03`)

| Check | December 2 record | December 6 result |
|---|---|---|
| S.4 core algebra, both language copies | Eight results in S.5.1 | All eight matched, including the two Jacobian errors and the spline clipping check. |
| Default reader and synthetic fractional-roll sweeps | v1, +1; one-sample error limit from the frozen sign | Default v2, −1. The explicit +1 sweep still exceeds 0.15° peak-to-peak, and the corrected sign stays below 0.003° absolute error in the same regression cases. |
| Packaged DVD target and reader template | SHA-256 `052d1835137d0b9173251d14ea44212b85acef2e8eb7c3970957114991565be7`; 0 / 4,429,736 ring differences and 858,680 / 11,798,768 PN differences | Identical hash and counts. Rebuilt the array and sampled the template at all 36,000,000 cell centres as in §5.3. |
| Dense DVD with LOO | 0.35 mm; every fifth pair; 64 check addresses, 320 fitting addresses; thin-gap threshold 0.385 mm | 0.7 mm; every third pair per span; 96 check addresses, 288 fitting addresses; thin-gap threshold 0.77 mm. CD, angular BD and DVD slope retain the old spacing, cadence and budgets. |
| DVD ECC retry and origin | No whole-block search | Four injected scan results recovered −2, −1, +1 and +2 blocks and reused the same geometry state. At 133.3 nm/bit, one block is 82.5137664 mm; tolerances are 3.825137664 mm for one block and 4.650275328 mm for two. Substituting equivalent $L$ and completion sectors gave zero difference in the shifted origin in all four cases. |

Timing synthesis and the consensus boundary cases retain the December 2 results. The relevant timing, circular statistics and `photo_agreement` code is unchanged. The symbolic identities use no repository code and retain the results in S.5.2. Checks of geometry reuse and offset equivalence use synthetic inputs.

**Sources** [pcal.py · DEFAULT_READER · L32](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L32)<br>[pcal.py · SUBSAMPLE_SIGN · L43](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L43)<br>[geo.py · Ladder._dense_plan · L1029–1034](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1029-L1034)<br>[geo.py · Ladder.dense_correction · L1321–1430](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1321-L1430)<br>[pcal.py · read_photo · L1082–1115](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1082-L1115)<br>[photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759)<br>[read_completion.py · corrected_u · L86–91](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/read_completion.py#L86-L91)
