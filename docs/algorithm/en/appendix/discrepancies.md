# Appendix C — Discrepancies and unconfirmed claims

Source snapshot `1828c0e`. Back to the [algorithm reference](../algorithm.md) · [中文版](../../zh/appendix/discrepancies.md)

This appendix collects every known mismatch in one place. The body of the reference only points here.
- **R** — problems found in the original documentation during this review, and what was changed.
- **A / B / P / D** — mismatches between older text (docs, comments, messages) and the pinned code, by stage. A listed difference is not automatically a reproduced defect; the pinned code decides every behaviour statement.
- **U** — claims that the source does not establish.
- **N / T** — notation and terminology changes made in this rewrite.

<a id="r"></a>

## R. Findings of this review

| ID | Where (original) | Problem | Evidence | Change made |
|---|---|---|---|---|
| R1 | §1, both languages | Called the Stage 1 observable "physical read-completion timestamps", contradicting §3.1 | §3.1 and [spti.py · SptiDevice.execute · L136–167](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/spti.py#L136-L167) [sg.py · SgDevice.execute · L173–221](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/sg.py#L173-L221): host `perf_counter_ns`/ioctl brackets | **Corrected** to host-side SCSI command-completion timestamps (overview and algorithm §2.1) |
| R2 | §6.1 vs §13.3 | Named different missing research assets: `target_round2.npy` vs `target_B+round2.artifacts` | `checkdisc.py` comment L14 cites `layout_round2.json`; docstring L31 cites "target_B + round2.artifacts"; the test L32–35 looks for `target_round2.npy` [checkdisc.py · build_design · L11–60](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/checkdisc.py#L11-L60) [tests/test_checkdisc.py · test_packaged_target_hash · L21–35](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/tests/test_checkdisc.py#L21-L35) | **Corrected**: all three names given with where each is referenced (algorithm §5.1, P8) |
| R3 | §13.4 D10 | Cited `numerics.solution_certificate` as L116–L163, starting mid-function | Definition spans L113–L162 [numerics.py · solution_certificate · L113–162](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/numerics.py#L113-L162) | **Corrected** in D10 |
| R4 | §2 vs §4.1, §11.2 | $r_0$/$u$ called "radius at the address origin" in one place and "inner radius" in others | `calscan._report` saves `r0_mm_at_bit = u·b` and `dis_equivalent.inner_radius_mm = u·b` [calscan.py · _report · L311–340](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/calscan.py#L311-L340) | Unified as **origin radius $r_0$** (radius at $n=0$), noting the code's "inner radius" name |
| R5 | §2 symbol table | Entries that did not match the body: $R$ (body $\rho$), $K_i$ (body $k_i$), $s_H$ (unused; body $s_r$, $s_\tau$), $c_2,s_2$ (body $a_2,b_2$), template $P$ (body $\hat T$), $(X,Y)$ (body $x_{px},y_{px}$) | Body formulas in §3–7 of the original | **Corrected** table; see N |
| R6 | §6.1, §7.4, §8.2, §12, §14 | One symbol cited with different line ranges: `build_design` L11/L28/L30–60, `fit_votes` L764/L768–779, `verdict` L914/L919–940, `cmd_timing` L683/L684, `CalLayout` L110/L111 | The wider ranges start at decorators or constants right above the `def` (e.g. `_basis` at L764, `GATE` at L915, `@_locked_read` at L683) | Kept: both ranges contain the definition. Entry-point table (§10) uses the definition ranges |
| R7 | §10.4 vs §10.5 | `DISCPROBE_WORKERS` described as the "DVD/BD writer" in one row and the "DVD image-generation" count in another | `imagedisc.workers()` feeds `write_iso`, the common DVD/BD writer [imagedisc.py · workers · L345–354](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L345-L354) | Merged into one row: native DVD/BD writer |
| R8 | §10.1 vs §10.2 | `timing --speed` DVD "unset" vs `speed_kbs` DVD 5540 looked contradictory | Both correct: `timing` has no DVD default; `geo`/`Ladder` defaults to 5540 [geo.py · Ladder.__init__ · L152–155](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L152-L155) | Scope stated in both rows |
| R9 | §10 | Nine duplicate parameter rows; §10.4 labelled CLI options "source constant / callable" | — | Merged to 290 rows; real scope labels ([parameters](parameters.md)) |
| R10 | headings, diagram | Stage naming mixed: "Stage I", "Stage 1", "Stage two", "Stage II" | — | Unified: Stage 1A/1B/1C, Stage 2A/2B/2C, Synthesis |
| R11 | whole document | $L$ called offset / residual / distance / displacement / photo L; correction called angle / picture / radius-dependent / spline correction | — | Unified terms (T) |
| R12 | EN text | Missing spaces before numbers (e.g. "enforce1.25T", "at3600", "found858680", "at least2") | — | Fixed |
| R13 | ZH tables | English left in value/scope columns (§10), status descriptions (§12.3), item names (§13.3) | — | Translated; code identifiers and unit abbreviations stay as in code |
| R14 | §11, §13 | Broken heading levels (unnumbered `###` under 11.4, `####` under 11.3); §13 tables with different columns and no IDs for photos | — | Numbered B.x headings; photo items now P1–P10 |
| R15 | §6–8 | Formulas as plain text (`vartheta`, `tau`, `Delta`, `sigma_sign`) while §3–5 and §9 used LaTeX | — | All formulas in LaTeX |
| R16 | §1.1 EN | English text used the Chinese marker 【未在源码中确认】 | — | EN uses **[Unconfirmed in source]**; ZH keeps 【未在源码中确认】 |
| R17 | many | Same facts repeated 2–4 times (packaged-target mismatch, v1 sign, CD origin, 7.51 ppm, DVD photo L in DIS, CD verifier grid, 360.0°, ring "6°" comment, unconfirmed timing claims) | — | One full statement each; other places link here or to the algorithm section |
| R18 | end of document | Closing "Completion status" paragraph described the audit process, not the algorithm | — | Removed; the audit scope is stated at the top of [self-checks](self-checks.md) |

**Numerical verdict.** All core formulas were re-derived and all angle-unit conversions recomputed; no formula or value in the original was wrong. R1 is the only wrong statement about behaviour. Details: [self-checks §S.5](self-checks.md#s5).

<a id="a"></a>

## A. Timing

| ID | Existing text / name | Pinned behavior | Resolution | Source |
|---|---|---|---|---|
| A1 | The initial read-ahead argument is named `turn_us`. | `cache_test` passes the plain-read median before fitting a period; later phase/geo calls use the fitted period. | This is a documented scale distinction, not evidence of a reproduced failure. | [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L534-L592)<br>[timing.py · TimingProbe._check_read_ahead · L594–640](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L594-L640)<br>[geo.py · Ladder.measure · L326–353](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L326-L353) |
| A2 | The comment describes `MAX_LOADING_READS` in seconds. | The watcher increments once per not-ready read and compares with the count limit. | The unit is reads, not seconds. | [timing.py · MAX_LOADING_READS · L64–67](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L64-L67)<br>[timing.py · TimingProbe._watch · L210–231](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L210-L231) |
| A3 | The old manual presents three cache experiments together. | Flush runs only after detected plain caching without an accepted FUA path; CD-DA has a separate far-read branch. | Use the actual conditional branch sequence in algorithm §2.3. | [docs/MANUAL.md · timing cache experiments · L250–266](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/MANUAL.md#L250-L266)<br>[timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L534-L592)<br>[timing.py · TimingProbe._cache_test_audio · L642–691](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L642-L691) |
| A4 | The old manual leaves whole-turn unwrapping and the normalized spiral fit to later analysis. | `Ladder.run`, the ladder loop and weighted fit already implement them. | Treat the manual wording as stale. | [docs/MANUAL.md · downstream analysis · L250–266](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/MANUAL.md#L250-L266)<br>[geo.py · Ladder.run · L711–783](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L711-L783)<br>[geo.py · Ladder.fit · L368–405](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L368-L405) |

<a id="b"></a>

## B. Geometry

| ID | Existing text / context | Pinned executable behavior | Resolution in this document |
|---|---|---|---|
| B1 | `AUTO_CALIBRATION_EXPLAINED.md` says DVD may fall back to the least-uncertain unsafe candidate when no point meets 25°. [docs/AUTO_CALIBRATION_EXPLAINED.md · §4 · L255](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/AUTO_CALIBRATION_EXPLAINED.md#L255) | All media search a smaller safe bridge and stop if none exists. [geo.py · Ladder._measure_ladder · L847–853](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L847-L853) | Document safe bridging; remove the obsolete DVD exception. |
| B2 | The same document describes chi-square >25 or any residual >90° as an unconditional post-rung abort. [docs/AUTO_CALIBRATION_EXPLAINED.md · §5 · L313](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/AUTO_CALIBRATION_EXPLAINED.md#L313) | First-bend rollback, LOO chi-square exception and existing-bend state modify that decision; innovation >90° remains independently guarded. [geo.py · Ladder._measure_ladder · L894–934](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L894-L934) | State the complete branch conditions, not an unconditional shortcut. |
| B3 | The LOO report calls the switch opt-in and leaves the default decision for later. [docs/cards/geo-loo-refine-report.md · opening · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/cards/geo-loo-refine-report.md#L1-L5), [docs/cards/geo-loo-refine-report.md · conclusion · L84](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/cards/geo-loo-refine-report.md#L84) | Missing environment variable defaults to `loo`; all other values use slope. [geo.py · Ladder.__init__ · L122–125](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L122-L125) | Describe LOO as current default; retain the report as historical benchmark evidence only. |
| B4 | Old explanatory DVD completion formula omits an offset. [docs/AUTO_CALIBRATION_EXPLAINED.md · §3 · L207–214](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/AUTO_CALIBRATION_EXPLAINED.md#L207-L214) | `_n_end` adds `completion_sectors` before multiplying by DVD sector bits. [geo.py · Ladder._n_end · L185–195](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L185-L195) | Old equation is the zero-offset special case. |
| B5 | The old overview names 22 DVD / 36 CD as maximum target counts. [docs/AUTO_CALIBRATION_EXPLAINED.md · §5 · L351](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/AUTO_CALIBRATION_EXPLAINED.md#L351) | Bend handling raises a smaller budget to 64, and coverage repair can add further targets. [geo.py · Ladder._measure_ladder · L916–940](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L916-L940), [geo.py · Ladder._repair_rungs · L568–606](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L568-L606) | Call the values ordinary ladder budgets, not hard final target-count limits. |
| B6 | The old varying-pitch section describes the offline polynomial comparison tool and does not describe the current automatic spline pipeline. [docs/AUTO_CALIBRATION_EXPLAINED.md · §6 · L353–357](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/AUTO_CALIBRATION_EXPLAINED.md#L353-L357) | `geo` now performs Bend prediction, repeated probes, LOO refinement, repeat CV and independent checks automatically when conditions hold. [geo.py · Ladder._measure_ladder · L941–944](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L941-L944), [geo.py · Ladder.dense_correction · L1017–1157](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L1017-L1157) | Treat this as incomplete coverage rather than claiming the separate offline tool disappeared. |
| B7 | `geo.py` opening pseudocode writes a phase modulo 360 beside a radian-valued `Theta`. [geo.py · module docstring · L3–9](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L3-L9) | `Ladder._predict` is radian; wrapping/unwrapping uses degrees; `fit` converts back to radians. [geo.py · Ladder._predict · L213–215](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L213-L215), [geo.py · Ladder._add · L434–438](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L434-L438), [geo.py · Ladder.fit · L368–372](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L368-L372) | Use unit-annotated formulas and explicit conversions. |
| B8 | General `geometry.NOMINAL` CD pitch is 1.5 µm. [geometry.py · NOMINAL · L35–39](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geometry.py#L35-L39) | CD ladder and CLI use `cd.PITCH_UM=1.6` µm. [cd.py · module constants · L32–35](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cd.py#L32-L35), [geo.py · Ladder.__init__ · L145–148](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L145-L148), [__main__.py · _build_parser · L2949–2954](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L2949-L2954) | Context-dependent defaults, not a claim that one value can replace the other. |
| B9 | `Ladder.__init__` host delay defaults to 25 ms. [geo.py · Ladder.__init__ · L109–112](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L109-L112) | The CLI overrides CD/BD defaults to 35 ms. [__main__.py · _build_parser · L2953–2964](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L2953-L2964) | List API and effective CLI defaults separately. |
| B10 | Fresh ladder clipping and completion replay use different circular estimators. [geo.py · Ladder.measure · L345–353](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L345-L353) | `_event_phases` uses `robust_circular_mean`, requiring agreement within 0.02°. [read_completion.py · _event_phases · L145–155](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/read_completion.py#L145-L155) | Confirmed path difference; possible replay refusal under asymmetric outliers is an inference, not a reproduced defect in this audit. |

<a id="p"></a>

## P. Photographs

| ID | Item | Finding | Source |
|---|---|---|---|
| P1 | PCAL initializer description | Module step 1 says rim ellipse → first homography; actual initial_h starts with concentric_hough, then scale voting and outer-ellipse/projective candidates. find_ellipses is not this path. | [pcal.py · initial_h · L424–511](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L424-L511) |
| P2 | Ring angular mean | refine_with_rings comment says 6 degrees. The code uses 30 of 720 samples=15°, stride 15 means 7.5° centers,48 outputs. | [pcal.py · refine_with_rings · L539–605](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L539-L605) |
| P3 | Outer ellipse histogram comment | Comment says edge count per circumference, but implementation ranks gaussian_filter(histogram,1)*sqrt(radius), multiplying rather than dividing by a circumference factor. Document the implemented ranking. | [pcal.py · outer_ellipses · L350–400](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L350-L400) |
| P4 | Subsample error magnitude comment | Comment says up to two-tenths of a sample; integer-rounding algebra gives 2delta, up to 1 sample absolute (0.1° at 3600), and regression sweep expects >0.15° peak-to-peak. | [pcal.py · reader_version · L31–71](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L31-L71) |
| P5 | Module phi(r) wording | Top docstring mentions reading L and a phi(r) curve. read_photo produces a six-parameter fit and diagnostic per-zone residual_curve; photo application extracts only accepted L, not a free photo spline. | [pcal.py · read_photo · L864–898](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L864-L898) |
| P6 | Legacy multi-photo combine | pcal.combine documents two good photos/0.6 majority or joint pooling, but photo.analyze application uses unique ceil(2N/3) interval consensus with pose/hash gates; group remains diagnostic. | [photo.py · analyze · L588–633](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/photo.py#L588-L633) |
| P7 | Candidate report vs fixed snapshot | The historical report was based on 09cec79 and labels sign/focal/antialias changes as candidates; current code additionally supports formal v2 with sign only, while DEFAULT_READER remains v1. Report performance is not a current rerun or guaranteed accuracy. | [pcal.py · reader_version · L31–71](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L31-L71)<br>[docs/cards/pcal-fable-p2-report.md · L3–L16 · L3–16](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/cards/pcal-fable-p2-report.md#L3-L16)<br>[docs/cards/pcal-fable-p2-report.md · recommendations · L87–92](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/cards/pcal-fable-p2-report.md#L87-L92) |
| P8 | Original check-target assets missing | checkdisc comments cite docs/goals/calib-simple/layout_round2.json and target_B+round2.artifacts, absent in this commit; packaged PNG and reproducible full-target hash remain present. Full original generator provenance is 【未在源码中确认】; the regression test looks for `target_round2.npy` instead (see R2). | [tests/test_checkdisc.py · test_packaged_target_hash · L21–35](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/tests/test_checkdisc.py#L21-L35) |
| P9 | Packaged target versus automatic template | Executed full-grid comparison found 858680 PN-zone differences (7.27770899%) between packaged checkdisc features and default design_burn, but 0 ring-core differences. This is not proof of biased L; its physical effect is 【未在源码中确认】. | [checkdisc.py · build_design · L11–60](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/checkdisc.py#L11-L60)<br>[pcal.py · design_burn · L175–179](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L175-L179)<br>[photo.py · analyze · L502–567](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/photo.py#L502-L567) |
| P10 | Research end-to-end inference | Physical L accuracy over arbitrary drives/media/cameras, calibrated confidence probability, and effect of each candidate rule on unseen real photos are 【未在源码中确认】; code gates and limited historical report are the available evidence. | [photo.py · analyze · L588–633](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/photo.py#L588-L633) |

<a id="d"></a>

## D. Synthesis and output

| ID | Text/context or compared paths | Executable behavior and documentary resolution | Source |
|---|---|---|---|
| D1 | load_correction docstring describes polynomial-only input. | The loader prioritizes spline when that key exists; both formats clip radius. Document both executable branches. | [imagedisc.py · load_correction · L161–168](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L161-L168)<br>[imagedisc.py · SplineCorrection · L171–179](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L171-L179) |
| D2 | write_iso comment says DVD 128-sector chunks at 10/5 μm. | With CHUNK2048 and GROUP_BYTES16, group sizes 2/1 produce 256/128 sectors respectively. This is a scheduling-comment discrepancy, not changed intended bytes. | [imagedisc.py · write_iso · L479–482](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L479-L482)<br>[imagedisc.py · CHUNK · L247](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L247)<br>[calib.py · GROUP_BYTES · L45](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/calib.py#L45)<br>[imagedisc.py · group_bytes · L43–59](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L43-L59) |
| D3 | CLI and CD writer accept 20/10/5 μm designs. | cdimage.verify_iso retains 6000²/50pixels-per-mm lookup. State static writer/verifier mismatch; full fine-grid ISO verification was not performed in this audit. | [__main__.py · _build_parser · L2726–2732](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L2726-L2732)<br>[cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cdimage.py#L29-L43)<br>[cdimage.py · verify_iso · L208–216](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cdimage.py#L208-L216) |
| D4 | Native image and DIS export both appear to consume photo registration. | Native image accepts automatic DVDL; DIS CD adapter rejects it asnot_cd while allowing explicit manual DVDL. Document as interface divergence, not as equivalent paths. | [photo.py · photo_shift · L461–466](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/photo.py#L461-L466)<br>[photo.py · shifted_u · L469–484](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/photo.py#L469-L484)<br>[disexport.py · export · L129–173](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L129-L173) |
| D5 | CD physical scale constants in photo registration and geometry. | Photo uses 277.66 nm/bit; geometry/DIS use 1200e6/4321800 nm/bit. Preserve both, identify derived 7.51 ppm difference, and do not invent calibration rationale. | [pcal.py · CD_FRAME_MM · L68](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/pcal.py#L68)<br>[cd.py · BIT_NM · L32](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cd.py#L32) |
| D6 | Ordinary checkdisc versus image auto-correction and starter checkdisc. | Ordinary checkdisc passes no correction or photoL. Starter passes its embedded correction; image auto-loads declared correction. Document the actual caller arguments. | [checkdisc.py · run · L107–123](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/checkdisc.py#L107-L123)<br>[__main__.py · _warn_other_run · L1102–1116](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L1102-L1116) |
| D7 | imagedisc.workers docstring says each worker holds its own design copy. | Large designs exceed SHARED_DESIGN_BYTES64MiB and use a shared file/memory map in _write_chunks/_job_init; qualify the copy claim. | [imagedisc.py · workers · L345–354](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L345-L354)<br>[imagedisc.py · _job_init · L357–365](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L357-L365)<br>[imagedisc.py · _write_chunks · L402–438](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/imagedisc.py#L402-L438) |
| D8 | disexport module claims thin-track approximation changes angles by well under 0.001°. | 【未在源码中确认】 as a universal error bound: this routine provides neither parameter-domain proof nor exact-arc comparison. State the approximation and measured-map conversion checks, without promoting the comment to a validated guarantee. | [disexport.py · L1–14](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L1-L14)<br>[disexport.py · dis_angle_map · L32–46](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L32-L46) |
| D9 | CD output origin is named by an ECMA figure; timing model includes CIRC tail. | Actual firmware completion/physical sector origin remains【未在源码中确认】; read_end_bits calls it an assumption and output marks physical_origin_measured=false. PhotoL estimates an effective path registration, not a firmware-level proof. | [cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cd.py#L184-L194)<br>[cdimage.py · write_iso · L130–137](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cdimage.py#L130-L137) |
| D10 | Numerical least-squares interface resembles SciPy. | Executable backend is the repository SVD trust-region solver; its local diagnostic explicitly does not prove a unique global minimum. Document the true backend and finite sampled checks. | [disexport.py · L15–25](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L15-L25)<br>[numerics.py · least_squares · L165–239](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/numerics.py#L165-L239)<br>[numerics.py · solution_certificate · L113–162](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/numerics.py#L113-L162) (corrected from L116–L163, see R3) |
| D11 | CLI audio export message says no along-track constant is needed. | Core export explicitly allows nonzero photoL for the DIS audio burn/read path and applies it. Keep actual photo decision and source metadata authoritative; the printed claim is stale. | [__main__.py · cmd_disexport · L1773–1777](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L1773-L1777)<br>[disexport.py · export · L155–169](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L155-L169)<br>[disexport.py · export · L200–233](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L200-L233) |
| D12 | CLI non-audio CD warning says no along-track constant was given if CLI frames is 0. | That raw CLI value can coexist with an accepted automatic photo shift. The warning and after_disexport guidance do not inspect the resolved decision; do not infer absent L from the message. | [__main__.py · cmd_disexport · L1778–1780](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L1778-L1780)<br>[__main__.py · cmd_disexport · L1813](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/__main__.py#L1813)<br>[disexport.py · export · L129–137](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/disexport.py#L129-L137) |

<a id="u"></a>

## U. Unconfirmed claims

Claims that neither the source nor the executed checks establish. The source itself marks model bias and the CD origin limit. [varpitch.py · module contract · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/varpitch.py#L1-L5) [geo.py · Ladder.coverage · L1379–1383](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/geo.py#L1379-L1383) [cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/cd.py#L184-L194)

| Unconfirmed claim | What the source does establish | Source |
|---|---|---|
| **【未在源码中确认】** Filtering by duration can never bias phase. | The comment asserts this; the implementation does not prove absence of selection bias for phase-dependent retention. | [timing.py · TimingProbe._measure · L322–343](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L322-L343) |
| **【未在源码中确认】** Successful FUA / slow completion proves physical-media reading for every firmware. | The implementation screens using command status and timing comparisons; it does not establish universal firmware behavior. | [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/timing.py#L534-L592)<br>[mmc.py · read10 · L71–82](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/mmc.py#L71-L82) |
| **【未在源码中确认】** The period search uniquely recovers the fundamental and SEM has universal statistical coverage. | Candidate selection, clipping and SEM formulas are explicit, but the general uniqueness/coverage claims are not established. | [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/analysis.py#L73-L136)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/discprobe/analysis.py#L169-L186) |

Also **[Unconfirmed in source]** (geometry and photos):
- exact hardware error bounds at unsampled radii;
- probability coverage of the empirical `Bend` envelope and of the conditional covariance;
- a universally correct CD data firmware completion origin (see D9);
- physical pitch as the only cause of a smooth residual;
- the per-device noise/accuracy effect of changing each threshold;
- physical $L$ accuracy across drives, media and cameras, a calibrated confidence probability, and the effect of each candidate rule on unseen real photos (see P10);
- the full generation history of the packaged check target and the physical effect of its PN-zone differences on $L$ (see P8, P9);
- the disexport docstring's "well under 0.001°" thin-track bound (see D8).

Historical benchmark statements stay attributed to their reports and were not re-run on optical hardware. [docs/cards/geo-loo-refine-report.md · scope · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/1828c0ea5cf09e21f9c72bc25c3f5b82c902c19f/docs/cards/geo-loo-refine-report.md#L1-L5)

<a id="n"></a>

## N. Notation changes in this rewrite

Code names in backticks are unchanged. Only the mathematical letters changed, to stop one letter meaning several things.

| Old | New | Meaning | Where |
|---|---|---|---|
| $R$ (table) / $\rho$ (body) | $\rho$ | circular resultant length | §1, §2.7 |
| $K_i$ (table) / $k_i$ (body) | $k_i$ | whole-turn count | §1, §3.3 |
| $K$ (retained set) | $\mathcal K$ | period-fit retained indices | §2.5 |
| $S$ (span) | $\Delta t$ | first-to-last time span | §2.5 |
| $q$ (cache ratio) | $\kappa$ | cache ratio threshold 3 | §2.3 |
| $h$ (expected radius ratio) | $q_r$ | rotation check | §2.6 |
| $h$ (signed turns) | $\Delta K$ | `_lba_at_turns` | §3.3 |
| $q$ (CD helper sectors), $x$ (CD-DA offset) | $q_{\mathrm{CD}}$, $x_a$ | completion coordinate | §3.2 |
| $h$, $s$ (candidate row, anticipated SD) | $\mathbf g_c$, $s_c$ | information-gain update | §3.4 |
| $a_i$ (per-read SEM) | $\bar\sigma_i$ | bend detector | §4.1 |
| $U_i$, $V_i$ | $Z^{\min}_i$, $Z^{\mathrm{pair}}_i$ | individual and combined evidence | §4.1 |
| $s$ (local noise scale), $C$ (coherence) | $\lambda$, $C_{\mathrm{sp}}$ | bend detector general branch | §4.1 |
| $K$ (curvature) | $K_B$ | `Bend` envelope | §4.2 |
| $d_i$ (repeat half-difference) | $d^{\mathrm{rep}}_i$ | refinement noise | §4.3 |
| $S_A$, $S_B$ | $\hat\phi_A$, $\hat\phi_B$ | repeat-CV splines | §4.4 |
| $J$ (autocorrelation score) | $\mathcal J$ | PN code search | §5.2 |
| $q$ (aspect) | $q_{\mathrm{ax}}$ | concentric Hough | §5.4 |
| $\rho$ (edge radius in scale vote) | $\varrho$ | scale vote $\varrho/R$ | §5.5 |
| $T$ (ring update matrix) | $\mathbf T_{\mathrm{ring}}$ | ring refinement | §5.6 |
| $\hat T_{j,k}$ (template) | $\hat P_{j,k}$ | FFT scan | §6.2 |
| $c$ (scan rotation), $C_{q,s}$, $S(L)$ | $\gamma$, $\Gamma_{q,s}$, $\mathcal S(L)$ | FFT scan | §6.2 |
| $s_i$ (integer roll), $q$ (removed roll) | $m_i$, $m_i\Delta$ | local votes | §6.3 |
| $q$ (photo coefficient vector) | $\boldsymbol\beta$ | six-parameter fit | §6.4 |
| $S$ (selected majority) | $\mathcal M$ | consensus | §7.3 |
| $s$ (writer radius root), $h$ (pixel size) | $S'$, $\Delta_{px}$ | drawing coordinates | §8.3 |
| $q_j$, $\bar q_G$, $R$, $C$ | $o_j$, $\bar o_G$, row, col | DVD byte centre | §8.4 |
| $U$ (CD user offset) | $U_{\mathrm{off}}$ | CD layout | §8.5 |
| $q$ (DIS parameters), $\rho$ (integration variable) | $\mathbf p_D$, $\varrho$ | DIS conversion | §8.7 |

<a id="t"></a>

## T. Unified terminology (EN ↔ ZH)

| English | 中文 | Replaces |
|---|---|---|
| Stage 1 — timing calibration (1A timing measurement, 1B spiral reconstruction, 1C radius-dependent correction) | 阶段 1：计时标定（1A 计时测量、1B 螺旋重建、1C 半径修正） | Stage I / Stage 1 / 第一阶段 |
| Stage 2 — photo registration (2A check target and photo geometry, 2B inverting L, 2C acceptance and consensus) | 阶段 2：照片配准（2A 检查图案与照片几何、2B L 反演、2C 判定与共识） | Stage two / Stage II / 第二阶段 |
| Synthesis | 合成输出 | — |
| along-track offset $L$ | 沿轨偏移 $L$ | residual / distance / displacement / 沿轨残差 / 沿轨距离 |
| timing intercept $c_t$ | 计时截距 $c_t$ | timing-phase intercept / 相位常数 / 计时干扰常数 |
| photo rotation $c_p$ | 照片转角 $c_p$ | free rotation / 自由转角 |
| angle correction $\Phi(r)$ | 角度修正 $\Phi(r)$ | picture correction / spline correction / 图片修正 |
| origin radius $r_0$ | 起点半径 $r_0$ | inner radius / 内半径 / 地址原点半径 |
| rung | 阶梯点 | target / point / 级 |
| bend mode, `Bend` predictor | 弯曲模式、`Bend` 预测器 | — |
| check disc / check target | 检查盘 / 检查图案 | pattern / 图案 |
| reader v1 / v2 / candidate | 读取器 v1 / v2 / 候选版 | Candidate mode |
| read-completion origin | 读完成原点 | 完成位置 |
| **[Unconfirmed in source]** | **【未在源码中确认】** | — |
