# disc-probe — Algorithm reference

1.0.1 source snapshot: [Ashley-QwQ/disc-probe @ `7f722468044ccbe462acd64a2011c535396a7e6e`](https://github.com/Ashley-QwQ/disc-probe/commit/7f722468044ccbe462acd64a2011c535396a7e6e) (2026-12-17).

Companion documents: [overview](overview.md) (why the method works) · [parameters](appendix/parameters.md) · [output fields](appendix/output-fields.md) · [discrepancies](appendix/discrepancies.md) · [self-checks](appendix/self-checks.md) · [中文版](../zh/algorithm.md)

**Contents**

0. [How to read this reference](#s0)
1. [Symbols, units and sign rules](#s1)
2. [Stage 1A — Timing measurement](#s2)
3. [Stage 1B — Spiral reconstruction](#s3)
4. [Stage 1C — Radius-dependent correction Φ(r)](#s4)
5. [Stage 2A — Check target and photo geometry](#s5)
6. [Stage 2B — Inverting the along-track offset L](#s6)
7. [Stage 2C — Acceptance and multi-photo consensus](#s7)
8. [Synthesis — final map and generated outputs](#s8)
9. [Failure modes and what to do](#s9)
10. [Source entry points](#s10)

---

<a id="s0"></a>

## 0. How to read this reference

**Pipeline at a glance.**

| Stage | Input | Output | Chapter |
|---|---|---|---|
| 1A Timing measurement | Recorded disc in a drive | Wrapped phase (deg) and SEM per target address | §2 |
| 1B Spiral reconstruction | Phases + addresses | $u, v, c_t$, covariance, coverage | §3 |
| 1C Radius-dependent correction | Residual structure in 1B | Spline $\Phi(r)$ in degrees, validation status | §4 |
| 2A Check target and photo geometry | Burned check disc, photos | Homography $H$ per photo | §5 |
| 2B Inverting L | Polar image, known template | $L$, rotation $c_p$, nuisance terms | §6 |
| 2C Acceptance and consensus | Per-photo results + provenance | One accepted $L$, or a refusal | §7 |
| Synthesis | $u, v, \Phi, L$ | ISO payload, DIS preset | §8 |

The table shows control flow, not a guaranteed success path. A failed or inconclusive gate stays an explicit status; it never becomes a measured zero. Ordinary measured-run DVD check discs and starter check discs take their corrections from different places (§5.3, §8.1). The timing intercept $c_t$, the free photo rotation $c_p$, the read-completion convention and the along-track offset $L$ are four separate quantities. [geo.py · Ladder.run · L780–854](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L780-L854) [photo.py · analyze · L777–1084](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L777-L1084) [__main__.py · cmd_image · L1333–1534](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1333-L1534) [disexport.py · export · L126–243](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L126-L243) [photo.py · photo_l · L147–315](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L147-L315) [photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759) [photo.py · image_photo_l · L762–774](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L762-L774) [checkdisc.py · command · L394–410](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L394-L410) [checkdisc.py · run · L319–391](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L319-L391) [checkdisc.py · run_cd · L117–180](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L117-L180)

**Every chapter opens with Input / Output / Purpose.** Then come formulas, thresholds and a **Sources** line. Full parameter rows live in [parameters](appendix/parameters.md); field contracts in [output fields](appendix/output-fields.md).

**Scope.** The main path covers angular measurement, photo calibration and output on DVD and CD. §5.3 also covers the Blu-ray target and photo readings. A constant linear velocity (CLV) fit on Blu-ray or CD relates period to radius. It does not measure the angular map.

**Evidence rules.**
- Each implementation claim is tied to a pinned file, a named symbol and a line range.
- A displayed derivation follows from the cited code; it does not claim those algebra lines appear verbatim in Python.
- "Effect of changing" in the parameter appendix is a mathematical or control-flow consequence, not a measured performance promise.
- Missing evidence is marked **[Unconfirmed in source]**.
- Historical benchmark results are reported as history, not as new measurements.
- [Self-checks](appendix/self-checks.md) separates executable numerical checks, source checks and (absent) hardware validation.

**Terms used throughout.**

| Term | Meaning | Not to be confused with |
|---|---|---|
| Stage 1 (timing calibration) | §2–4: drive timing → spiral $u,v$ → correction $\Phi$ | — |
| Stage 2 (photo registration) | §5–7: photos of a burned check disc → $L$ | — |
| Along-track offset $L$ | Accepted photo displacement in mm along the track | Photo rotation $c_p$; timing intercept $c_t$ |
| Timing intercept $c_t$ | Free reference/target phase constant of the ladder fit (`Ladder.c`) | Spline coefficients `c` |
| Angle correction $\Phi(r)$ | Saved spline, degrees, counter-clockwise in picture coordinates | Photo residual curve |
| Rung | One accepted ladder target | Candidate address |
| Bend mode | State after the constant-pitch fit shows structure; uses the provisional `Bend` predictor | Final $\Phi$ |
| Check disc / check target | Burned DVD carrying a known pattern for Stage 2 | Artwork image |
| Reader v1 / v2 / candidate | Formal photo readers and the opt-in rule set | — |
| Origin radius $r_0$ | Radius at channel-bit address $n=0$ (start of LBA 0); the code also calls $u\,b$ "inner radius" | Physical disc edge |

---

<a id="s1"></a>

## 1. Symbols, units and sign rules

**Input / Output / Purpose.** Defines every symbol once, with its unit. Counts (channel bits, sectors, turns) are dimensionless numbers in code; the labels keep address scales apart. $u$ and $v$ are normalized ratios, not lengths; converting them to mm needs the assumed bit length. [calib.py · theta · L98–103](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L98-L103) [calib.py · rate · L106–108](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L106-L108) [calib.py · CalLayout.u0 · L133–135](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L133-L135) [calib.py · CalLayout.v0 · L137–139](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L137-L139)

| Symbol / code name | Meaning | Unit / convention | Source |
|---|---|---|---|
| $\ell$ / `lba` | Logical block address (start sector index) | sectors, not bytes | [geo.py · Ladder._n_end · L196–206](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L196-L206) |
| $n, n_R, n_X$ | Channel-bit position; reference and target completion positions | channel bits | `_n_end`, §3.2 |
| $B_s$ | Channel bits per sector for the medium | bits/sector | [calib.py · sector_bits · L93–95](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L93-L95) [cd.py · <module> · L26–35](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L26-L35) |
| $b$ / `bit_mm` | Assumed channel-bit length, `bit_nm * 1e-6` | mm/bit | [imagedisc.py · write_iso · L629–655](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L629-L655) |
| $r_0, p$ | Origin radius (at $n=0$) and constant track pitch | mm; mm/turn | [calib.py · CalLayout · L111–148](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L111-L148) |
| $u=r_0/b,\ v=p/b$ | Normalized origin radius and pitch | dimensionless | `CalLayout.u0/v0` |
| $S(n)=\sqrt{u^2+vn/\pi}$ | Radius in bit-length units | dimensionless | [calib.py · theta · L98–103](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L98-L103) |
| $r(n)=bS(n)$ | Physical radius of address $n$ | mm | [imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) |
| $\Theta(n)$ | Accumulated track angle, never wrapped | rad, increases along the track | `_design_polar`, `calib.theta` |
| $t_i, t_0, T$ | Time since `base_ns`, fitted intercept, spindle period | s | [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L136) |
| $f, k_i$ | Trial frequency; integer revolution index | Hz; turns | `estimate_period` |
| $\rho, \mu, \sigma_\alpha$ | Circular resultant length, mean phase, circular SD | –; rad; rad | [analysis.py · circular_stats · L139–148](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L139-L148)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L169-L186) |
| $\phi_i, y_i, k_i$ | Measured wrapped phase, unwrapped phase, chosen whole-turn count | deg when saved, rad in the solver; turns | `geo.py:Ladder.measure/_add/fit`, §3.3 |
| $c_t$ / `Ladder.c` | Timing intercept | rad; saved as `c_deg` | `Ladder.fit/result`, §3.4 |
| $\sigma_i, J, C$ | Phase uncertainty, Jacobian, parameter covariance | rad; per-parameter units | `Ladder.fit`, §3.4 |
| $\Phi(r)$ / `phi_deg` | Angle correction added to the data-side drawing angle | deg; converted to rad at use | [imagedisc.py · Correction · L146–154](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L146-L154)<br>[imagedisc.py · SplineCorrection · L180–188](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L180-L188) [imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) |
| $H$; $(x,y)$; $(x_{px},y_{px})$ | Homography; disc-plane coords; image coords | –; mm; px | `pcal.py:polar_sample/initial_h/refine_with_rings`, §5 |
| $\vartheta$ | Polar angle in photo or drawing (not $\Theta$) | rad; plane $y$ up, image rows down | `pcal.polar_sample`, `imagedisc._sample` |
| $G_q(r,\vartheta)$, $\hat P$ | Preprocessed RGB channel $q$; target template (its Fourier transform) | normalized; template values | `pcal.prepare_polar/_template_f/scan_L` |
| $k, N_\vartheta$ | Fourier order; angular sample count | counts | `pcal.scan_L` |
| $L, d, u'$ | Along-track offset; matching bit shift; shifted origin ratio | mm; bits; – | [photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759) |
| $c_p, t_x, t_y, a_2, b_2$ | Photo rotation; translation terms; 2nd-harmonic terms (saved as `c2`,`s2` in degrees) | rad; mm; mm; rad; rad | `pcal.fit_votes`, §6.4 |
| $e_i, s_r, s_\tau, w_i$ | Residual; ring and photo robust scales; IRLS weight | mm (ring) or rad (photo); same; – | `pcal.refine_with_rings/fit_votes` |
| $r_i, r_o, x, h(x), p_0$ | DIS inner/outer radius, normalized radius, cubic pitch shape, pitch scale | mm; mm; –; –; mm/turn | [disexport.py · dis_angle_map · L33–49](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L33-L49) |

Local symbols are defined where they first appear and are scoped to their subsection. Where the original used one letter for several things, this reference renames them; the full list is in [discrepancies §N](appendix/discrepancies.md#n).

**Unit conversion.**
- $\operatorname{rad}(a)=a\pi/180$, $\operatorname{deg}(a)=180a/\pi$.
- Timestamps: ns differences × $10^{-9}$ → s. Summaries: s × $10^3$ → ms (period), × $10^6$ → µs (jitter).
- Circular phases stay in rad through interpolation and statistics, then are saved in degrees. The ladder converts saved degrees (phase and error) back to rad before solving.
- Photo pixel and mm coordinates are never interchanged.

[analysis.py · PeriodFit.summary · L67–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L67-L70) [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L136) [analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L189-L211)

**Sign rules.**

| Quantity | Formula | Where |
|---|---|---|
| Data-side drawing angle | $-\Theta + \operatorname{rad}(\Phi)$ | native writer |
| Track angle fitted for DIS | $\Theta - \operatorname{rad}(\Phi)$ | DIS exporter |
| Positive $L$ | address shift $n \to n-d$ (§8.2), not an extra global rotation | `shifted_u` |

The first two are opposite conventions for the same corrected map. [imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) [disexport.py · target_angle · L52–59](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L52-L59) [photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759)

---

<a id="s2"></a>

## 2. Stage 1A — Timing measurement

**Input:** a recorded disc in a drive. **Output:** for each target address, a wrapped phase in degrees with its SEM and retained-read count. **Purpose:** turn host-side completion times into the angle of an address relative to a reference address.

### 2.1 What is observed

- The observable is the **host timestamp at SCSI-command completion**, not an optical sensor seeing a groove.
- Windows: `SptiDevice.execute` brackets `DeviceIoControl` with `perf_counter_ns`. Linux: `SgDevice.execute` brackets the `SG_IO` ioctl. `ScsiResult` carries both stamps.
- Command duration = `(t_end_ns − t_start_ns)/1000` µs. Period fits use completion-time differences × $10^{-9}$ s.
- The probe wrapper requests a **5 s** command timeout. The OS/drive's real abort time is not asserted to equal it.

For one fixed reference address the model is

$$
t_i = t_0 + k_i T + e_i,\qquad t_i=(t_{i,\mathrm{end,ns}}-t_{\mathrm{base,ns}})\,10^{-9}.
$$

$i$ indexes usable reference completions; $t_i, t_0, T, e_i$ are seconds; $k_i$ is an integer revolution count, unrelated to address $n$. Seeks or cache eviction create gaps in $k_i$. That all remaining address-dependent latency is captured by a phase intercept or later corrections is **[Unconfirmed in source]** as a hardware property: the code screens and fits; it does not measure firmware latency.

Two entry paths exist. Do not reproduce `geo` with `timing`'s statistics or constants.

| Path | Steps | Gates |
|---|---|---|
| `timing` (diagnostic) | `setup → load_layout → cache_test → settle_spindle → period_test → phase_test`; CLI skips the phase test unless rotation is CAV or `--force` is given | §2.6 "diagnostic" column |
| `geo` (reconstruction) | builds `TimingProbe` but uses `Ladder.check_rotation`, `Ladder.settle`, `Ladder.measure` | §2.6 "geo" column; stricter |

**Sources:** [spti.py · SptiDevice.execute · L155–208](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/spti.py#L155-L208) [sg.py · SgDevice.execute · L174–231](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/sg.py#L174-L231) [scsi.py · ScsiResult.duration_us · L71–73](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/scsi.py#L71-L73) [scsi.py · execute_probe · L86–97](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/scsi.py#L86-L97) [analysis.py · estimate_period · L73–110](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L110) [analysis.py · estimate_period · L112–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L112-L136) [analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L189-L211) [timing.py · TimingProbe.phase_test · L837–892](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L837-L892) [timing.py · TimingProbe.run · L894–912](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L894-L912) [__main__.py · cmd_timing · L693–750](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L693-L750) [geo.py · Ladder.run · L780–854](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L780-L854) [geo.py · Ladder.settle · L319–335](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L319-L335) [geo.py · Ladder.measure · L337–364](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L337-L364)

### 2.2 Readability, read commands and reserved addresses

After setup, `geo` checks the disc type. If the drive reports a CD under DVD settings, it stops before the ladder and asks for a new run with `--media cd`. [geo.py · Ladder.run · L780–786](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L780-L786)

**Setup.**
- `TimingProbe.setup` checks readiness, media profile, capacity, track table and recorded extent.
- A confirmed recorded end can shorten the usable range. An open disc without a confirmed recorded length stops.
- For an unrecorded/short-capacity BD it may consult `GET PERFORMANCE`. This fallback is not a promise that every blank disc is measurable.
- Usable `last_lba` must be ≥ **1000**. "Capacity" means readable recorded length, not geometric total or blank writable capacity.

**Read command.**

| Case | Command | Bytes allocated per sector |
|---|---|---|
| Data, `auto` | `READ(12)`; falls back to `READ(10)` only on sense key `5` (illegal request), never on a medium error | 2048 |
| Audio (CD-DA via `geo`'s `cd_audio` option) | `READ CD` | 2352 |

FUA is CDB byte 1 bit `0x08` in `READ(10)`/`READ(12)`; `read_cd` has no FUA argument. A speed request sends `SET CD SPEED`; its recorded result proves the request was sent, not that the spindle mode changed.

**Reserved addresses.**
- Targets are aligned to the media block and kept in allowed ranges.
- `safe_ranges` excludes identity/label/reserved spans with guard `max(3000, sectors_per_read + block_sectors + extra_guard)` sectors.
- `_read` rejects a timed address that intersects an exclusion; it never silently changes the LBA.
- `load_identity_layout` reserves identity blocks even if copies are old or unreadable; `load_layout` can exclude the DVD label's outer band.
- These exclusions must reach reconstruction: the address of a sample is part of the observation.

**Error counters.**

| Phase | Rule |
|---|---|
| Warm-up | Tries fractions **0, 0.25, 0.5, 0.75, 1, 0.05** of `last_lba`; stops after **3** medium errors, or 3 combined medium + recognized host I/O failures |
| Recognized host errors | Windows **121 / 1117 / 1460**; POSIX `EIO` / `ETIMEDOUT` |
| During reads | A success resets both counters; medium errors increment one, not-ready the other |
| Stop limits | **8** medium errors; **100** loading reads (counts, not seconds) |
| Disc removal | handled immediately |

**Sources:** [timing.py · TimingProbe.setup · L347–492](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L347-L492) [timing.py · TimingProbe.setup · L401–436](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L401-L436) [timing.py · TimingProbe.setup · L438–467](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L438-L467) [timing.py · TimingProbe._read · L180–201](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L180-L201) [mmc.py · read10 · L76–77](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/mmc.py#L76-L77) [__main__.py · _build_parser · L2727–2761](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L2727-L2761) [timing.py · TimingProbe.safe_ranges · L249–257](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L249-L257) [timing.py · TimingProbe.load_identity_layout · L269–289](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L269-L289) [timing.py · TimingProbe.load_layout · L494–532](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L494-L532) [timing.py · TimingProbe.setup · L471–492](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L471-L492) [timing.py · TimingProbe._watch · L210–231](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L210-L231) [timing.py · <module> · L61–80](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L61-L80)

### 2.3 Cache classification and strategy order

At a safe middle address, `cache_test(reads=40)` first times plain repeated reads. Let $P$ and $F$ be the median plain and FUA durations (µs); $C_0 = 3000$ µs; ratio $\kappa = 3$.

- `FUA_reads_media` (not for `READ CD`): $F \ge C_0$ **and** every FUA read succeeded.
- Plain reads are "cached" if $P < C_0$, or if FUA passes and $F \ge \kappa P$.
- This is an implemented classifier, not firmware-level proof of cache bypass.

Strategy selection, in this order:

| Condition | Strategy | Before / for each timed read |
|---|---|---|
| Plain not cached | `plain` | random pause, ordinary read |
| Plain cached, FUA passes | `fua` | random pause, FUA read |
| Plain cached, FUA fails, flush probe passes | `flush` | random pause, zero-length `READ(12)+FUA`, ordinary read |
| None of the above | `evict` | random pause, eviction reads, ordinary read |

- The flush experiment runs only when plain is cached and FUA is not accepted. It passes if the median post-flush duration ≥ `cache_hit_us` and all those reads succeed.
- Eviction walks a **32768-sector** cyclic region starting at disc fraction **0.6**, in chunks of **32** sectors (data) or **27** (`READ CD`), until ≥ `evict_sectors` (default **1024**). Whole chunks mean the real count can exceed the budget.

**CD-DA.** `_cache_test_audio` tries **1, 2, then 4** distant reads before the timed read.
- First distant LBA ≈ one third of the disc away; further reads spaced **5000** sectors.
- An accepted far-read strategy is used even if plain rereads look uncached, to avoid adjacent read-ahead.
- Slow branch established when after-far median $D \ge 3000$ µs, $D \ge 3P$, and every after-far read succeeded.
- If cached and slow reads are distinguishable, the usable threshold becomes $\max(3000, \sqrt{PD})$ µs.
- If far reads do not resolve the cache, eviction is tried; `evict` may be kept with a warning.
- The generic non-audio `READ CD` branch also tests eviction when plain durations alone do not show caching.

**Per-read filter (`_usable`).** Failed reads are always dropped. For `flush`, `evict`, `far`, successful reads shorter than `cache_hit_us` are dropped too; for `plain`/`fua`, success alone passes. So a strategy label does not prove every sample was physical. The source comment that dropping samples "never biases the phase" is not proven by the code; freedom from selection bias under phase-dependent delays is **[Unconfirmed in source]**.

**Sources:** [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L534-L592) [timing.py · <module> · L31–44](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L31-L44) [timing.py · TimingProbe._flush · L237–242](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L237-L242) [timing.py · TimingProbe._measure · L322–335](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L322-L335) [timing.py · TimingProbe._evict · L301–309](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L301-L309) [timing.py · TimingProbe.__init__ · L130–167](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L130-L167) [timing.py · TimingProbe._cache_test_audio · L642–691](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L642-L691) [timing.py · TimingProbe._far_lba · L291–295](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L291-L295)

### 2.4 Random delay and read-ahead detection

**Random pause.** `_pause` draws uniformly in `[0, host_delay_s]` from a private `random.Random(seed)`, default seed **1**.
- Initial bound: **25 ms** (DVD), **35 ms** (CD/BD CLI defaults).
- After a period settles, `cover_one_turn(T)` raises it to $\max(\text{bound}, 1.25T)$ s. This reduces fixed-multiple aliasing; it does not prove the fundamental is unique.
- Order: `far` does distant reads, then the pause; `evict` pauses, then evicts.

**Read-ahead test.** `read_ahead_hits` checks reference/target pairs. With candidate turn duration $U$ (µs):

$$
D_{\mathrm{fast}}=\min\!\left(\tfrac U2,\ \max\!\left(3000,\tfrac U3\right)\right),\quad
\Delta_j=\frac{t_{X,j,\mathrm{end,ns}}-t_{R,j,\mathrm{end,ns}}}{1000},\quad
S_\Delta=\max_j\left|\operatorname{wrap}_{[-U/2,U/2)}(\Delta_j-\Delta_0)\right|.
$$

A hit needs all of:
- ≥ **4** attempted pairs;
- ≥ **75 %** of all pairs with successful reference/target status and target duration $< D_{\mathrm{fast}}$;
- $S_\Delta > U/6$ computed **on the fast pairs only**.

$\Delta_0$ is the first retained fast pair's offset, not a fitted centre. All quantities are µs except the fractions. The test separates fast replies that follow the host pause from fast uncached replies at a stable spindle phase.

**Initial diagnostic.**
- Gaps tested: CD **2, 8, 16, 24, 32, 64**; DVD **16, 32, 64, 96, 128, 256** sectors, with host pauses $0, U/4, U/2, 3U/4$. The target includes the rounded read-span adjustment.
- If an affected target becomes stable under FUA, **4** successful confirmation pairs with spread $< U/8$ switch the strategy to `fua`.
- **At this initial check, the argument `turn_us` is really the plain-read median $P$**, because `cache_test` runs before the period is settled.
- Later `phase_test` / `Ladder.measure` use the fitted period ($T \cdot 10^6$) and stop on detected read-ahead.

**Sources:** [timing.py · TimingProbe._pause · L311–320](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L311-L320) [timing.py · TimingProbe.cover_one_turn · L693–695](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L693-L695) [timing.py · TimingProbe.__init__ · L130–167](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L130-L167) [__main__.py · _build_parser · L3114–3132](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L3114-L3132) [timing.py · TimingProbe._measure · L322–335](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L322-L335) [timing.py · read_ahead_hits · L111–120](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L111-L120) [timing.py · <module> · L31–44](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L31-L44) [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L534-L592) [timing.py · TimingProbe._check_read_ahead · L594–640](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L594-L640) [timing.py · TimingProbe.phase_test · L837–892](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L837-L892) [geo.py · Ladder.measure · L337–364](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L337-L364)

### 2.5 Period estimation

Completion times relative to `base_ns` are scored by the normalized complex amplitude (amplitude, **not** squared):

$$
\mathcal C(f)=\frac1N\left|\sum_{i=1}^{N}\exp(\mathrm i\,2\pi f t_i)\right|.
$$

$f$ in Hz, $t_i$ in s, $2\pi f t_i$ in rad, $\mathcal C$ dimensionless. Fewer than **5** timestamps, or a non-positive first-to-last span, returns `None`.

**Search.**
1. $\Delta t = t_{\text{last}}-t_{\text{first}}$, $\delta f = 1/(8\Delta t)$. Without a prior, search $[1/0.4,\ 1/0.003]$ Hz. If that needs > **200000** intervals, set $\delta f$ = width / 200000. `_best_in` uses `max(2, int(width/δf)+1)` evenly spaced samples, both endpoints included.
2. Refine the best frequency **3** times: scan $[f-\delta f, f+\delta f]$ at requested spacing $\delta f/20$, then divide $\delta f$ by **10**.
3. Without a prior, also refine $f_{\text{best}}/k$, $k = 2\ldots12$, stopping once the centre falls below the lower bound. With a prior $T_{\text{prior}}$, search three windows centred on $k/T_{\text{prior}}$, $k=1,2,3$, half-width `prior_window` (default **0.05**; `geo` passes **0.02**). These are frequency windows, not ±5 % / ±2 % in period.
4. Among candidates with $\mathcal C \ge$ **0.9** × the best candidate, take the **lowest frequency** (longest period). This favours the fundamental but can still keep a whole-turn alias.

**Integer-time regression.** Start from that period and $t_0 = 0$; run **3** rounds. On the retained set $\mathcal K$, set $k_i = \operatorname{round}((t_i-t_0)/T)$ and, if the denominator is positive,

$$
T\leftarrow\frac{\sum_{i\in\mathcal K}(k_i-\bar k)(t_i-\bar t)}{\sum_{i\in\mathcal K}(k_i-\bar k)^2},\qquad t_0\leftarrow\bar t-T\bar k .
$$

Then for **every original sample**

$$
e_i=t_i-t_0-\operatorname{round}\!\left(\frac{t_i-t_0}{T}\right)T,\quad
m_e=\operatorname{median}_{\mathcal K}e_i,\quad
s_e=1.4826\,\operatorname{median}_{\mathcal K}|e_i-m_e| .
$$

- Next $\mathcal K$ = all indices with $|e_i-m_e| \le \max(5s_e,\ 20\cdot10^{-6}\,\mathrm s)$; rejected points can re-enter.
- If fewer than **4** remain, all indices are restored and the loop exits; no extra refit follows.
- Final scatter is the population SD (`statistics.pstdev`, divisor $N$).

**Summary values.**
- `PeriodFit.coherence` is $\mathcal C$ at the selected frequency **before** regression; it is not recomputed at the final period.
- `rpm = 60/T`, `jitter_us = 10^6 σ_t`, `jitter_deg = 360 σ_t / T`.
- Rounding when saved: `period_ms` 5 decimals; `rpm`, `jitter_us` 2; `coherence` 4; `jitter_deg` 3. In-memory arrays stay full precision.

**Sources:** [analysis.py · coherence · L21–26](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L21-L26) [analysis.py · estimate_period · L73–110](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L110) [analysis.py · _best_in · L29–37](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L29-L37) [analysis.py · _refine · L40–44](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L40-L44) [geo.py · Ladder._ref_period · L273–275](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L273-L275) [analysis.py · <module> · L17–18](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L17-L18) [analysis.py · estimate_period · L112–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L112-L136) [analysis.py · PeriodFit.summary · L67–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L67-L70)

### 2.6 Rotation and settling gates

The diagnostic and reconstruction paths use different gates:

| Check | `timing` (diagnostic) | `geo` (reconstruction) |
|---|---|---|
| Rotation zones | fractions **0.05, 0.5, 0.95**, **60** reads each | inner and outer allowed addresses, only if prior radius ratio ≥ **1.1** |
| Reads per zone | 60 | **2 rounds × 24**; only the 2nd round is fitted |
| Zone usable if | coherence $> 0.5$ | ≥ **8** usable samples and coherence $\ge 0.8$ |
| CAV | $\max T/\min T < 1.03$ | within **5 %**; an integer alias folding within tolerance is saved as `alias_turns` |
| CLV | outer/inner period ratio within **12 %** of nominal outer/inner radius ratio; else "mixed" | rejected only if $\vert q_r-\operatorname{round}(q_r)\vert /q_r \ge 0.03$ **and** $\vert q_T-q_r\vert /q_r < 0.03$ |
| Missing/unclear zone | rotation `unknown` | inconclusive precheck returns without declaring validity |
| Settling | `settle_spindle`: ≤ **15** rounds × **16** reads at mid address; ≥ **8** usable; two successive fits with coherence $> 0.9$ and relative change $< 0.002$ | `Ladder.settle`: **10** rounds × **16** reference reads; ≥ **8** usable; two consecutive coherences $> 0.95$; change $< 0.002$ |
| Settling exhausted | records `steady=false`, warns, no exception | raises an error |

$q_r$ = expected radius ratio, $q_T$ = measured period ratio (both dimensionless). The near-integer exclusion tests the **expected** ratio.

**Diagnostic extras.**
- Whole-turn multiples: a zone matching $k\ge2$ times the shortest clear period within **0.003** relative error is refitted around the shortest period; accepted only if the refit meets the same tolerance and coherence $> 0.5$. The original completion period and multiple are saved separately.
- With FUA selected, **8** unpaused reads are recorded. Under a CAV result, their median duration / median zone period must be within **0.1 turn** of an integer, or `_check_period` rejects it.

**`Ladder.measure` block gates.** ≥ **8** usable reference and ≥ **8** usable target timestamps; coherence $\ge 0.93$; local-period relative change $\le 0.002$; clipped target SD $\le 30°$. A good block updates `self.T` (tracks slow drift); a failed block is retried once after re-settling.

**Windows timer alias.** Both paths reject `plain`/`evict` periods within **0.15 ms** of $15.625/k$ ms, $k \in \{1,2,3\}$.

**Sources:** [timing.py · <module> · L31–44](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L31-L44) [timing.py · TimingProbe.period_test · L719–749](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L719-L749) [timing.py · TimingProbe._classify · L816–835](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L816-L835) [timing.py · TimingProbe._resolve_multiples · L751–773](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L751-L773) [timing.py · TimingProbe.settle_spindle · L697–717](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L697-L717) [timing.py · TimingProbe._check_period · L775–795](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L775-L795) [geo.py · Ladder.check_rotation · L280–317](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L280-L317) [geo.py · looks_clv · L108–111](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L108-L111) [geo.py · <module> · L63–101](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L63-L101) [geo.py · Ladder.settle · L319–335](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L319-L335) [geo.py · Ladder.measure · L337–364](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L337-L364) [geo.py · Ladder._measure_retry · L366–375](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L366-L375) [timing.py · TimingProbe.reject_fake_period · L797–804](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L797-L804)

### 2.7 Phase of a target and circular statistics

**Read order.** `R, X, R, X, …`; no automatic trailing reference after the last target. Only usable reference completions enter the local period fit.

**Drift-corrected phase.** Let $\hat e_R(t_X)$ be the linear interpolation (seconds) of retained reference residuals at the target time; outside the first/last retained reference it is clamped to the endpoint residual (so the last target may use a clamped value). Between bracketing references $(t_a,e_a)$, $(t_b,e_b)$: $\hat e_R = e_a + (e_b-e_a)(t_X-t_a)/(t_b-t_a)$.

$$
\alpha_X=\left[2\pi\left(\left(\frac{t_X-t_0}{T}\bmod1\right)-\frac{\hat e_R(t_X)}{T}\right)\right]\bmod2\pi\quad\in[0,2\pi).
$$

This removes a linearly interpolated reference residual only; arbitrary speed variation and address-dependent latency are not removed.

**Circular statistics** (angles $\alpha_j$ in rad): $z=N^{-1}\sum e^{\mathrm i\alpha_j}$, $\rho=|z|$, $\mu=\operatorname{atan2}(\operatorname{Im}z,\operatorname{Re}z)\bmod 2\pi$, $\sigma_\alpha=\sqrt{-2\ln\rho}$ ($\infty$ if $\rho=0$). $\operatorname{wrap}_\pi(a)=(a+\pi)\bmod2\pi-\pi\in[-\pi,\pi)$. Empty input gives no estimate.

**`geo` robust centre and clipping:**

$$
m_\alpha=\mu+\operatorname{median}_j\operatorname{wrap}_\pi(\alpha_j-\mu),\quad
\delta_j=\operatorname{wrap}_\pi(\alpha_j-m_\alpha),\quad
s_\alpha=1.4826\operatorname{median}_j|\delta_j|,\quad
|\delta_j|\le\max(4s_\alpha,\ 1.5\pi/180).
$$

($1.5\pi/180$ = 1.5° in rad.) Then, on the $M$ retained angles:
- recompute circular mean and scatter, convert with $180/\pi$; `sem_deg` = $(180/\pi)\,\sigma_\alpha/\sqrt M$;
- `mean_deg`, `std_deg`, `sem_deg` are rounded to **0.001°** before `Ladder.measure` uses them;
- fit input `sigma_deg = max(sem_deg, 0.2°)` — a weight/noise floor, not an accuracy guarantee.

`timing.phase_test` instead clips around the initial circular mean at $\max(5\,\mathrm{MAD}, 1°)$.

**Limits.** The mean phase is modulo one turn; §3 assigns the integer turn and fits $c_t$ (rad). `sem_deg` does not cover shared reference error, model mismatch, state changes or a wrong whole turn; those are checked elsewhere. Universal statistical coverage of the SEM is **[Unconfirmed in source]**.

**Serialization edge.** In memory the mean lies in $[0,2\pi)$, but rounding degrees can give `mean_deg = 360.0` (e.g. inputs 359°, 0°, 1°). Treat saved phases modulo 360°.

**Sources:** [timing.py · TimingProbe.phase_test · L837–892](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L837-L892) [geo.py · Ladder.measure · L337–364](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L337-L364) [analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L189-L211) [analysis.py · circular_stats · L139–148](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L139-L148) [analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L169-L186) [analysis.py · robust_circular_mean · L155–166](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L155-L166) [analysis.py · estimate_period · L112–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L112-L136)

---

<a id="s3"></a>

## 3. Stage 1B — Spiral reconstruction

**Input:** wrapped phases $\phi_i$ (deg) with uncertainties at target addresses, relative to a reference. **Output:** normalized spiral $u, v$, timing intercept $c_t$, conditional covariance, coverage and a completion status. **Purpose:** unwrap whole turns safely and fit a constant-pitch spiral.

### 3.1 Model and identifiability

Fitted parameters: $u$ (normalized origin radius), $v$ (normalized pitch), $c_t$ (rad). With $b = 10^{-6}b_{\mathrm{nm}}$ mm/bit, $p = 10^{-3}p_{\mathrm{µm}}$ mm/turn, $u=r_0/b$, $v=p/b$:

$$
S(n)=\sqrt{u^2+\frac{vn}{\pi}},\qquad r(n)=bS(n),\qquad
\Theta(n;u,v)=\frac{2\pi}{v}\bigl[S(n)-u\bigr]=\frac{2n}{S(n)+u},\qquad
\frac{d\Theta}{dn}=\frac1{S(n)} .
$$

$\Theta$ in rad; $d\Theta/dn$ in rad/bit. The code uses the second angle form (no cancellation). $c_t$ fits the relative timing only; it is never added to an image's track map.

**Derivation.** Constant pitch: $dr/d\Theta = p/2\pi$. Thin-track approximation: $ds \simeq r\,d\Theta$ and $ds = b\,dn$. Then $r\,dr = (pb/2\pi)\,dn$, so $r^2-r_0^2 = pbn/\pi$, which normalizes to $S(n)$. Rationalizing $S-u=(vn/\pi)/(S+u)$ shows the two angle forms are identical. The exact Archimedean arc element $ds=\sqrt{r^2+(p/2\pi)^2}\,d\Theta$ is **not** what `calib.theta` evaluates. This is a derivation of the code, not an extra algorithm.

**Scale is not identifiable.** Replacing $(r_0,p,b)$ by $(\lambda r_0,\lambda p,\lambda b)$ leaves every angle unchanged. Reported $r_0=ub$ and $p=vb$ therefore use an assumed bit length; a small covariance does not measure it. The report carries `bit_nm_assumed` and this note.

**Sources:** [calib.py · theta · L98–103](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L98-L103) [calib.py · rate · L106–108](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L106-L108) [calib.py · CalLayout.u0 · L133–135](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L133-L135) [calib.py · CalLayout.v0 · L137–139](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L137-L139) [geo.py · Ladder._fit_radius · L228–229](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L228-L229) [geo.py · Ladder.fit · L379–408](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L379-L408) [geometry.py · Spiral.radius · L24–25](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geometry.py#L24-L25) [geometry.py · Spiral.angle · L27–29](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geometry.py#L27-L29) [AUTO_CALIBRATION_EXPLAINED.md · §3 thin-track derivation · L184–203](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/docs/AUTO_CALIBRATION_EXPLAINED.md#L184-L203) [calscan.py · _report · L333–368](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calscan.py#L333-L368)

### 3.2 Completion coordinate

The fit coordinate is the modelled **read completion**, not the first user bit of the requested sector. $\ell$ = zero-based LBA; $q_{\mathrm{CD}}$ = sectors in the CD data helper (the ladder uses 1); $\delta_s$ = DVD completion offset (sectors); $x_a$ = CD-DA read offset (audio bytes).

| Path | $n_{\mathrm{end}}(\ell)$ (channel bits) | Origin and source |
|---|---|---|
| DVD | $[16(\lfloor\ell/16\rfloor+1)+\delta_s]\cdot38688$ | ECC-block end plus optional sector offset [geo.py · Ladder._n_end · L196–206](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L196-L206) [calib.py · SECTOR_BITS · L44](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L44) |
| CD data | $[(\ell+q_{\mathrm{CD}})\cdot98+108]\cdot588$ | CIRC tail is an arc-length shift, not a fixed angle; real firmware origin explicitly unmeasured [cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L184-L194) |
| CD-DA | $(\ell+1)\cdot57624-x_a\cdot(57624/2352)$ | end of the recorded audio-stream sector; $57624/2352=24.5$ bits/audio byte [geo.py · Ladder._n_end · L196–203](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L196-L203) [cd.py · <module> · L26–35](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L26-L35) |
| BD (angular) | $32(\lfloor\ell/32\rfloor+1)\cdot(962136/32)$ | end of a 32-sector recording unit [geo.py · BD_SECTOR_PER_UNIT · L50](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L50)<br>[geo.py · BD_SECTOR_BITS · L51](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L51) [geo.py · Ladder._n_end · L203–206](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L203-L206) |

**BD and CLV boundaries.** An ordinary BD run starts on the separate CLV path. If that probe finds constant angular velocity, `_geo_clv` sets the internal `args.bd_angular` flag and hands over to the angular ladder, changing a default 1-sector request to 32 sectors. There is no public `--bd-angular` option. `--cd-clv` also selects the period-based path and is not this ladder.

**Sources:** [geo.py · Ladder._n_end · L196–206](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L196-L206) [cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L184-L194) [__main__.py · _geo_clv · L377–384](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L377-L384) [__main__.py · cmd_geo · L964–974](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L964-L974)

### 3.3 Initialization and whole-turn unwrapping

**Reference and ranges.**
- After setup, cache strategy, readable-range discovery, rotation check and settling, the reference defaults to the centre of the readable span (centre of the nearest readable interval if that falls in a gap).
- Explicit references and all candidates are clamped and block-aligned to a readable interval.
- Default initial ranges (fraction of last LBA): DVD/CD data **1–98 %**, CD audio **1.25–99 %**, angular BD **3–85 %**; metadata reservations and DVD random-content discovery can shrink them.

**First targets.** $1.5$ and $4$ turns from the reference (DVD/angular BD) or $0.5$ and $1.5$ (CD). `_lba_at_turns` computes $\Theta_x=\Theta(n_R)+2\pi\,\Delta K$, $S_x = u+v\Theta_x/2\pi$, $n_x=\pi(S_x^2-u^2)/v$, then inverts the medium's completion convention ($\Delta K$ = signed turns). If clamping duplicates an existing point the direction reverses; if neither side has room, measurement stops.

**Unwrapping.** The first phase initializes $c_t$ from observed−predicted wrapped to $[-180,180)$° and converted to rad. Then, with $\phi_i$ the measured wrapped phase and $\hat y_i$ the current prediction (both deg):

$$
k_i=\operatorname{round}\!\left(\frac{\hat y_i-\phi_i}{360}\right),\qquad y_i^{\circ}=\phi_i+360\,k_i .
$$

`Ladder.fit` converts $y_i^\circ$ and $\sigma_i^\circ$ to rad. The nearest branch is correct if total prediction + observation error is strictly below half a turn; the 25° gate is an engineering criterion, not a bound on that error.

**Sources:** [geo.py · Ladder.run · L780–854](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L780-L854) [geo.py · Ladder._allowed · L258–269](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L258-L269) [geo.py · Ladder._random_parts · L751–771](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L751-L771) [geo.py · Ladder.__init__ · L164–171](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L164-L171) [geo.py · Ladder._lba_at_turns · L208–222](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L208-L222) [geo.py · Ladder._measure_ladder · L856–885](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L856-L885) [geo.py · Ladder._measure_ladder · L874–878](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L874-L878) [geo.py · Ladder._add · L445–449](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L445-L449) [geo.py · Ladder.fit · L379–383](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L379-L383) [geo.py · SAFE_DEG · L55](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L55)

### 3.4 Weighted Gauss–Newton fit

Model for target $i$: $m_i(u,v,c_t)=\Theta(n_i)-\Theta(n_R)+c_t$ (rad). Prior scales $s_u=\alpha_u u_0$, $s_v=\alpha_v v_0$ around nominal $u_0, v_0$. Objective:

$$
Q=\sum_{i=1}^{N}\left(\frac{y_i-m_i}{\sigma_i}\right)^2+\left(\frac{u-u_0}{s_u}\right)^2+\left(\frac{v-v_0}{s_v}\right)^2 .
$$

- All $y_i, m_i, \sigma_i, c_t$ in rad; no prior row for $c_t$.
- $(\alpha_u,\alpha_v)$ = **(0.01, 0.03)** DVD/angular BD; **(0.08, 0.15)** CD.
- Raw phase SEM is floored at **0.2°** before becoming a weight.

**Jacobian.**

$$
\Theta_u=-\frac{2n}{S(S+u)},\qquad \Theta_v=-\frac{n^2}{\pi S(S+u)^2}.
$$

- Row $J_i=[\Theta_u(n_i)-\Theta_u(n_R),\ \Theta_v(n_i)-\Theta_v(n_R),\ 1]/\sigma_i$; prior rows $(1/s_u,0,0)$, $(0,1/s_v,0)$ with residuals $(u_0-u)/s_u$, $(v_0-v)/s_v$.
- Column norms $a_j$; `numpy.linalg.lstsq` solves $(J\,\mathrm{diag}(a)^{-1})z \simeq r$; update $\Delta\beta_j = z_j/a_j$ for $\beta=(u,v,c_t)$.
- Stop after **15** iterations or when every $|\Delta\beta_j a_j| < 10^{-9}$.

**Fit quality and covariance.**
- Reported $\chi^2=\sum_i[(y_i-m_i)/\sigma_i]^2$ excludes priors; $\nu=\max(1,N-3)$.
- $C\simeq(J^{\mathsf T}J)^{-1}\max(1,\chi^2/\nu)$, with prior rows included.
- Exact reproduction: $J$ and its scaling come from the last iteration **before** its update; residuals are recomputed after it. The covariance is not refreshed at the final parameters.
- $C$ is local and conditional. It does not bound shared timing errors, model bias, a wrong integer branch or behaviour between samples.

**Prediction and planning.**
- New point: $\mathbf g=[\Theta_u(n)-\Theta_u(n_R),\ \Theta_v(n)-\Theta_v(n_R),\ 1]$, $\sigma^\circ_{\mathrm{pred}}=180\sqrt{\max(\mathbf gC\mathbf g^{\mathsf T},0)}/\pi$. Angle across the readable range uses a derivative difference with zero $c_t$ component.
- Expected effect of a candidate with derivative row $\mathbf g_c$ and anticipated SD $s_c$ (median accepted `sigma_deg`, in rad):

$$
C_{\mathrm{new}}=C-\frac{(C\mathbf g_c)(C\mathbf g_c)^{\mathsf T}}{s_c^2+\mathbf g_c^{\mathsf T}C\mathbf g_c},\qquad
V_{\mathrm{span,new}}=\mathbf g_{\mathrm{span}}C_{\mathrm{new}}\mathbf g_{\mathrm{span}}^{\mathsf T}\ \ [\mathrm{rad}^2].
$$

This is a predicted information gain, not a drive read. In bend mode the prediction uncertainty comes from the `Bend` envelope (§4.2) instead of $C$.

**Sources:** [geo.py · Ladder.__init__ · L155–177](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L155-L177) [geo.py · Ladder.measure · L358–364](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L358-L364) [geo.py · Ladder.fit · L379–405](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L379-L405) [calscan.py · _dtheta · L50–53](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calscan.py#L50-L53) [geo.py · Ladder.fit · L384–397](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L384-L397) [geo.py · Ladder.fit · L384–416](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L384-L416) [geo.py · Ladder.coverage · L1680–1694](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1680-L1694) [geo.py · Ladder._sigma_pred_deg · L231–239](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L231-L239) [geo.py · Ladder._span_variance_after · L241–256](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L241-L256)

### 3.5 Candidate selection, bridges and stop conditions

**Candidates.** 40 evenly spaced LBAs over the readable span, plus offsets of $\pm2^k$ turns for $k=0\ldots17$, then range/block constraints. Ordinary spacing ≥ **4000** sectors (DVD/angular BD) or **64** (CD). In bend mode, extra candidates sit at radial offsets **{−1, −0.5, −0.25, 0.25, 0.5, 1} mm** from accepted points.

**Selection (deterministic).**

| Situation | Choice |
|---|---|
| Bend mode | a safe point beyond a measured edge if any; else fill the largest radial gap |
| No bend, all candidates safe | if `len(targets) % 3 == 0` before adding: fill the largest LBA gap (targets 4, 7, 10, …); otherwise minimize predicted span variance |
| Only some safe | the safe candidate farthest from the reference (channel-bit distance) |
| None with $\sigma_{\mathrm{pred}} < 25°$ | relax spacing to one block and seek a safe bridge; none → stop |

There is no current DVD exception that picks an unsafe point.

**Innovation gate.** $I_i=|\operatorname{wrap}_{180}(\phi_i-\hat y_i)|$ (deg). With ≥ 7 accepted targets:

$$
I_{\mathrm{lim}}=\min\Bigl\{90°,\ \max\bigl[25°,\ 3\sqrt{(\sigma^\circ_{\mathrm{pred}})^2+(\sigma^\circ_i)^2}\bigr]\Bigr\};
$$

before that, $I_{\mathrm{lim}} = 90°$. A larger innovation is not fitted: a prediction check is recorded and a bridge is placed halfway (in LBA) toward the closest accepted rung, halving until safe. No progress or a repeated refused candidate → stop with `unwrap_ambiguous`.

**Bend entry and aborts.**
- After a refit, a first detected bend — or the LOO high-$\chi^2$ exception (§4.1) — rolls back the suspicious new rung, restores parameters and refits without it. The `Bend` predictor is built from the remaining rungs; the rejected point is then approached via closer bridges. A suspect rung never teaches the spline its own turn count.
- Bend mode raises a smaller target budget to **64**.
- Constant-pitch fit stops if $\chi^2/\nu >$ `chi2_abort` (default **25**) or the largest residual > **90°**. Any new unwrapped innovation > **90°** stops regardless of bend mode. These checks cannot prove every integer branch.

**End states.** A finished loop can still be `candidates_exhausted`, `coverage_incomplete`, `partial_readable`, `correction_incomplete` or `correction_unvalidated`. Reaching the target budget is not a coverage proof. If a fresh run ends ambiguous and no `--ref-lba` or resume source was given, the CLI retries from reference fractions **0.435, 0.30, 0.60**; these are new runs, not alternative labels for the same trace. [geo.py · Ladder.run · L833–843](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L833-L843) [__main__.py · cmd_geo · L1052–1062](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1052-L1062)

**Sources:** [geo.py · Ladder.__init__ · L165–171](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L165-L171) [geo.py · Ladder._candidates · L420–443](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L420-L443) [geo.py · Ladder._measure_ladder · L891–925](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L891-L925) [geo.py · Ladder._measure_ladder · L926–960](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L926-L960) [geo.py · Ladder._measure_ladder · L961–1005](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L961-L1005) [geo.py · Ladder._measure_ladder · L1007–1027](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1007-L1027) [geo.py · TURN_RETRY_FRACTIONS · L62](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L62) [__main__.py · cmd_geo · L1052–1062](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1052-L1062)

---

<a id="s4"></a>

## 4. Stage 1C — Radius-dependent correction Φ(r)

**Input:** constant-pitch residuals from §3 that show structure. **Output:** a B-spline $\Phi(r)$ in degrees (`correction.json`), its validation statistics and a status. **Purpose:** capture what one constant pitch cannot, and prove it on radii the spline never saw.

### 4.1 Trigger

Automatic correction is on unless disabled. `Ladder.fit` enters or refreshes bend mode only if `auto_correct` is true, a bend already exists or $\chi^2/\nu > 4$, and ≥ **4** radii remain distinct after rounding to 0.1 mm. First-time ordinary detection also needs `varpitch.exceeds_noise`.

**Detector inputs (all deg unless noted).** Residual $e_i$; `sigma_deg` $s_i$; retained reads $N_i$ (`used`, fallback 24); `std_deg` $q_i$ (fallback $s_i\sqrt{N_i}$). Per-read SEM $\bar\sigma_i=q_i/\sqrt{N_i}$; noise $\eta_i=\max(s_i,\bar\sigma_i,\operatorname{median}\bar\sigma)$. Sort by fitted radius $r_i$ (mm); $\Delta r_i=r_{i+1}-r_i$; $z_i=e_i/\eta_i$.
- Eligible neighbours: $0.02 \le \Delta r_i \le 8$ mm. Same sign: $e_ie_{i+1}>0$.
- Amplitude $A_i=(|e_i|+|e_{i+1}|)/2$; individual evidence $Z^{\min}_i=\min(|z_i|,|z_{i+1}|)$; combined evidence $Z^{\mathrm{pair}}_i=|z_i+z_{i+1}|/\sqrt2$.

**Decision steps.**
1. Reject unless: ≥ **7** targets; $\chi^2/\nu > 4$; radial span ≥ **5 mm**; every $|e_i| < 90°$; $\operatorname{mean}(e_i^2) > \max(0.35^2,\ 4\operatorname{mean}(s_i^2))$ deg².
2. If $\operatorname{median} q < 0.55°$ (quiet blocks): detect iff an eligible same-sign pair has $A_i \ge 0.55°$, $Z^{\min}_i \ge 0.9$, $Z^{\mathrm{pair}}_i \ge 3.5$. Returns here.
3. Else, steep feature: an eligible opposite-sign pair with both $|e| \ge 4°$, plus ≥ 3 points with $|e_i| \ge \max(1°, 2\eta_i)$.
4. Else, general branch:
   - local ratios $h_i=|e_{i+1}-e_i|/\sqrt{\eta_i^2+\eta_{i+1}^2}$ on eligible gaps ≤ 3 mm; with ≥ 4 of them $\lambda=\sqrt{\max(1,\operatorname{median}h/0.67449)}$, else $\lambda=1$;
   - $\tilde z_i=\operatorname{clip}(z_i,-3,3)$; weights $w_i=e^{-\Delta r_i/(3\,\mathrm{mm})}$ on eligible gaps, 0 otherwise;
   - $C_{\mathrm{sp}}=\max\!\left[0,\ \dfrac{\sum_iw_i\tilde z_i\tilde z_{i+1}}{\max\bigl(1,\sum_iw_i(\tilde z_i^2+\tilde z_{i+1}^2)/2\bigr)}\right]$;
   - detect iff an eligible same-sign pair has $A_i+0.5°\cdot C_{\mathrm{sp}} \ge 1.2°$, $Z^{\min}_i \ge 1.3\lambda$, $Z^{\mathrm{pair}}_i \ge 3\lambda$.

**LOO-only first-bend route.** Requires auto-correction and LOO enabled, no bend yet, $\chi^2/\nu >$ `chi2_abort`, worst residual $< 20°$, new unwrapped innovation ≤ 90°, ≥ 4 radii distinct at 0.1 mm. The new point is rolled back before building the predictor. This is not unconditional acceptance of a high-$\chi^2$ fit.

**Sources:** [geo.py · Ladder.__init__ · L115–135](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L115-L135) [geo.py · Ladder.fit · L409–416](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L409-L416) [varpitch.py · exceeds_noise · L25–50](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L25-L50) [varpitch.py · exceeds_noise · L25–33](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L25-L33) [varpitch.py · exceeds_noise · L54–55](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L54-L55) [varpitch.py · exceeds_noise · L57–62](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L57-L62) [varpitch.py · exceeds_noise · L64–78](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L64-L78) [geo.py · Ladder._measure_ladder · L965–991](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L965-L991)

### 4.2 Provisional `Bend` predictor

`Bend` predicts safe ladder reach; it is **not** the delivered correction.
- Sort $(r_i,e_i,s_i)$; drop points within 0.02 mm of the previous one.
- Smoothing spline $B(r)$ (deg), weights $1/s_i$, degree $\min(3,M-1)$, smoothing bound $M$ ($M$ = retained points).
- Outside the data: tangent at the nearest end, $B(r)=B(r_e)+B'(r_e)(r-r_e)$.

Reach envelope, with $d_r$ = distance to the nearest retained radius, $o_r$ = distance outside the retained interval (mm), $\eta_B=\operatorname{median}s_i$ (deg), $K_B=\max(60,\ 2\max_i|B''(r_i)|)$ deg/mm² (derivative term only for degree ≥ 2):

$$
\sigma_B(r)=\eta_B+K_B\,(o_r^2+0.15\,d_r^2)+(2\ \mathrm{mm}^{-1})\,\eta_B\,o_r .
$$

The explicit mm⁻¹ makes the code's `2 * noise * outside` dimensionally clear. This is a smoothness assumption, not a confidence interval with shown coverage. `Ladder._predict` adds $\pi B(r)/180$ to the base phase (rad) and uses $\sigma_B$ directly in degrees.

**Sources:** [varpitch.py · Bend.__init__ · L130–144](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L130-L144) [varpitch.py · Bend.__call__ · L146–149](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L146-L149) [varpitch.py · Bend.__init__ · L130–144](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L130-L144) [varpitch.py · Bend.uncertainty · L151–154](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L151-L154) [varpitch.py · <module> · L1–5](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L1-L5) [geo.py · Ladder._predict · L224–226](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L224-L226) [geo.py · Ladder._sigma_pred_deg · L231–239](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L231-L239)

### 4.3 Dense repeated probes and LOO refinement

**Budget.**
- If a bend remains after the ladder and automatic correction is on, the default is to probe the full range as follows.
- Each readable span gets $\max(2,\lceil(r_{\max}-r_{\min})/g\rceil+1)$ planned radii. These map to readable, block-aligned LBAs and duplicates collapse. The initial spacing $g$ is **0.7 mm** on DVD with LOO refinement and **0.35 mm** on CD, angular BD, and the slope path. This same $g$ sets the thresholds for end intervals and sparse gaps throughout the run. [geo.py · Ladder._dense_plan · L1029–1034](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1029-L1034) [geo.py · Ladder._range_index · L1036–1042](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1036-L1042)<br>[varpitch.py · PROBE_GAP_MM · L15](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L15) [varpitch.py · DVD_LOO_PROBE_GAP_MM · L20](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L20)
- Each new address: two complete phase blocks, `first` and `again`.
- **384** attempted distinct LBAs (failures count). A DVD with LOO reserves a quarter for independent checks → ≤ **288** for repeated fitting; other paths reserve one sixth → ≤ **320**.
- Deadline **4500 s**, ≤ **5** refinement passes; the deadline is checked before starting a read and never interrupts an in-flight command.

**Saving time for checks.** On a fresh DVD or CD run, after at least four timed phase blocks, divide the time left by the median duration of the last five available blocks and round down. Each new fit point costs two blocks. For a span with $n$ pairs and $k$ proposed additions, reserve another $\lceil(n+k-1)/d\rceil$ blocks for checks at stride $d$ (§4.4). If the first pass will not fit, the planner tries to leave two more blocks spare and redistributes the unread radii evenly, keeping both ends of each span (at least the far end if sampling has started). Later it budgets one refinement at a time. If even the minimum will not fit, it moves to validation. [geo.py · Ladder._dense_queue · L1127–1168](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1127-L1168) [geo.py · Ladder.dense_correction · L1244–1265](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1244-L1265)

**Unwrap and sign.** Each repeat is unwrapped with the current bend prediction; if $|y_i^\circ-\hat y_i| > 90°$ the stage stops without writing a correction. Stored value:

$$
\phi_i^{\circ}=m_i^{\circ}-y_i^{\circ}\quad(\text{base minus observed}).
$$

The provisional bend fitted $y-m$; the final **picture** correction is base − observed. Contract: counter-clockwise degrees in picture coordinates; corrected track angle = base − $\pi\phi/180$. Only pairs with both repeats successful enter the spline.

**Refinement noise.** For radius $r_i$ with repeats $A_i, B_i$ (deg) and phase uncertainties $s_{Ai}, s_{Bi}$ (each target's `sigma_deg`: the standard error of the block's mean phase, floored at 0.2°; not the within-block SD `std_deg`):

$$
\bar\phi_i=\frac{A_i+B_i}2,\quad d^{\mathrm{rep}}_i=\frac{|A_i-B_i|}2,\quad
\eta_i=\max\!\left[\frac{\sqrt{s_{Ai}^2+s_{Bi}^2}}2,\ d^{\mathrm{rep}}_i,\ \frac{\operatorname{median}d^{\mathrm{rep}}}{0.67449}\right].
$$

Default `DISCPROBE_GEO_REFINE=loo`; only the exact string `loo` selects LOO.

**LOO rule.** For each interior point with two neighbours on each side in the same readable interval, $J_i=\{i-2,i-1,i+1,i+2\}$, $x_j=r_j-r_i$ (mm). Cubic Lagrange prediction of the omitted point:

$$
w_j=\prod_{k\in J_i,\,k\ne j}\frac{-x_k}{x_j-x_k},\quad
\hat\phi_i=\sum_{j\in J_i}w_j\bar\phi_j,\quad
\sigma_{e,i}=\sqrt{\eta_i^2+\sum_{j\in J_i}w_j^2\eta_j^2}.
$$

- If $|\bar\phi_i-\hat\phi_i| > \max(0.5°, 3\sigma_{e,i})$, flag both adjacent intervals.
- No LOO at the first two or last two points of a readable island. Unequal spacings are used explicitly.
- **Edge midpoints (DVD with LOO).** Each refinement pass proposes the midpoints of a readable span’s first and last fitted intervals if they are wider than $0.6g$ (0.42 mm). A nominal 0.7 mm interval takes one bisection to fall below that threshold. Repeat CV scores only sampled radii. In the simulation cited in the source, the spline swung 68° between the first two probes. [geo.py · Ladder._dense_edge_midpoints · L1112–1125](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1112-L1125)
- For a span $[a,z)$, membership uses $[a-(a\bmod\mathrm{block}),z)$ and takes the first match. A span starting at LBA 22519 can therefore include the DVD probe at 22512. [geo.py · Ladder._range_index · L1036–1042](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1036-L1042)
- For a midpoint flagged by LOO or the slope test, both endpoints must belong to the same span and the interval must exceed $2\times0.025=0.05$ mm.

**Legacy slope mode** (any other environment value):
- flag adjacent changes > $\max(1°,\ 3\sqrt{\eta_i^2+\eta_{i+1}^2})$;
- for three neighbours with gaps $a, b$ (mm), $w=b/(a+b)$, compare the middle value with $w\bar\phi_{i-1}+(1-w)\bar\phi_{i+1}$; corner threshold $\max[(8°/\mathrm{mm})\,wa,\ 3\sqrt{\eta_i^2+w^2\eta_{i-1}^2+(1-w)^2\eta_{i+1}^2}]$; a corner flags slice `refine[max(0,i-1):i+3]`;
- midpoint insertion still enforces same-range and minimum-gap rules.

**Checking the ladder first (off by default).** `DISCPROBE_GEO_FREE=on` lets DVD/CD runs try the negative ladder residuals first. The default is `off`. With `shadow` the full pass still runs and its checks estimate the possible savings. Blu-ray uses the full pass.

1. Each readable span needs at least 10 rungs with at most 1 mm unmeasured at each end. Fit a polynomial of degree 2–5. If the sum of adjacent leave-one-out error products exceeds a quarter of the sum of squared errors, switch to a cubic spline penalizing changes in curvature. Fit spans separately and join across gaps using endpoint values and slopes.
2. Fall back to the full pass when evidence is insufficient. Examples include a residual jump over 3°, a gap over 2 mm, leave-one-out RMS over 0.5°, or proposed bands covering over 60% of the summed span widths.
3. Allocate about 19 checks in proportion to span width, starting with midpoints of the first and last gaps. Leave-one-out errors, departures from a chord, wide gaps and measured check errors locate suspect bands. Extend each by 1.5 mm on either side, clip to the span and merge overlaps. With no suspect bands, keep the ladder curve and these checks.
4. Otherwise take up to five passes of paired readings inside those bands and refit with the rungs. Save the selection readings separately. Final checks use positions 35% along the gaps. Exclude both sets of addresses from the extra fit points. Every span and band needs a check. A failed read, a limit, missing checks or RMS above the §4.4 threshold leaves the correction unvalidated. [geo.py · Ladder.__init__ · L128–132](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L128-L132) [geo.py · Ladder.dense_correction · L1215–1223](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1215-L1223) [geo_free.py · prepare · L137–149](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L137-L149) [geo_free.py · joined · L119–134](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L119-L134) [geo_free.py · Span · L43–102](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L43-L102) [geo_free.py · full_grid · L233–237](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L233-L237) [geo_free.py · check_plan · L165–199](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L165-L199) [geo_free.py · attempt · L451–522](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L451-L522) [geo_free.py · publish · L361–393](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L361-L393) [geo_free.py · shadow · L271–289](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L271-L289)

If a completed local correction fails its final checks, continuation switches to the full grid. With this option enabled, the fallback also checks for sharp changes. For example, in a span with at least ten rungs, losing over 1° of an isolated jump exceeding 3° in under 1 mm sets `unresolved_mm` and fails validation. [geo_free.py · restore · L338–346](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L338-L346) [geo_free.py · check_sharp · L240–268](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L240-L268)

**Sources:** [geo.py · Ladder.dense_correction · L1170–1275](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1170-L1275) [geo.py · Ladder._dense_read · L1090–1095](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1090-L1095) [geo.py · MAX_DENSE_POINTS · L89](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L89) [geo.py · MAX_DENSE_SECONDS · L90](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L90) [geo.py · Ladder.dense_correction · L1276–1286](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1276-L1286) [geo.py · Ladder.dense_correction · L1431–1435](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1431-L1435) [varpitch.py · refinement_mask · L81–96](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L81-L96) [geo.py · Ladder.__init__ · L128–135](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L128-L135) [varpitch.py · _loo_refinement_mask · L110–125](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L110-L125) [geo.py · Ladder._dense_refinement_mask · L1097–1110](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1097-L1110) [geo.py · Ladder.dense_correction · L1297–1308](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1297-L1308) [varpitch.py · refinement_mask · L97–107](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L97-L107) [geo.py · Ladder.dense_correction · L1297–1303](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1297-L1303)

### 4.4 Final spline and independent check

**Smoothing selection.** Needs ≥ **8** complete repeat pairs. With $M$ radii and $s_i=\max(s_{Ai},s_{Bi})$, try $f\in\{0, 0.03, 0.1, 0.25, 0.5, 1, 2, 4, 8, 16\}$: fit $\hat\phi_A$ to $A_i$ and $\hat\phi_B$ to $B_i$ (weights $1/s_i$, bound $fM$) and score

$$
E_f=\frac1{2M}\sum_i\Bigl\{[\hat\phi_A(r_i)-B_i]^2+[\hat\phi_B(r_i)-A_i]^2\Bigr\}.
$$

- Pick the smallest `(score, factor)`; ties go to the smaller factor.
- Final $\Phi(r)$: fit $(A_i+B_i)/2$ with weights $\sqrt2/s_i$ and bound $fM$. Export SciPy knots `t`, coefficients `c`, degree `k`. Knots and inputs in mm; outputs and residuals in degrees.
- Repeat CV tests repeatability at sampled radii, not interpolation at new radii.

**Independent check.** Each span starts at its first adjacent pair of fitted radii, then uses every $k$-th pair ($k=3$ for DVD with LOO, $k=5$ otherwise). It maps their midpoints to allowed LBAs, removes duplicates and excludes all previously attempted LBAs. The checks stay outside the spline fit. [geo.py · Ladder.dense_correction · L1327–1434](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1327-L1434)

$$
e_j^{\circ}=\operatorname{wrap}_{180}\bigl\{\phi^{\circ}_{\mathrm{measured},j}-[m_j^{\circ}-\Phi(r_j)]\bigr\}
$$

($\phi_{\mathrm{measured}}$ is the measured wrapped phase.) The correction is `correction_unvalidated` if no check succeeds, the time or address budget leaves a planned address unread, including one whose reads the deadline cut short (`checks_not_read`), a span with planned checks has no success (`unchecked_spans_mm`), or independent RMS exceeds $\max(0.5°,\ 2\operatorname{median}\sigma^\circ_j)$. A failed attempt counts toward the address budget and goes in `probes.failed`. The correction and its validation statistics are still written. Gaps over $1.1g$ (0.77 mm for DVD with LOO, 0.385 mm otherwise) are reported in `thin_intervals_mm`.

**When probes scatter more than expected.** With $s_i$ as above, let $a_i=s_i/\sqrt2$. Estimate repeat noise as the median absolute half-difference divided by 0.67449. For interior points sorted by radius, use the four-neighbour cubic prediction of §4.3. Divide the median of $|\bar\phi_i-\hat\phi_i|/\sqrt{1+\sum w_j^2}$ by 0.67449. If either estimate exceeds $\operatorname{median}(a_i)(1+2\times1.17/\sqrt M)$, compare smoother alternatives.

- Use the larger of $a_i$ and the RMS half-difference over this point and up to two neighbours on each side. Refit a spline with those standard errors and interleaved five-fold validation by radius, always retaining the endpoints and adding 32 and 64 to the factor grid. For the polynomial, also floor the standard errors at the neighbour noise. Choose the degree $d=2,\ldots,5$ minimizing the weighted sum of squared residuals plus $(d+1)\ln M$.
- Keep the original curve with fewer than six successful checks. Otherwise, among curves within 0.1 times the median check $\sigma$ of the lowest check RMS, prefer the polynomial, then the refitted spline, then the original. Recompute errors after a switch. Checks participate in curve selection but stay out of coefficient fitting.
- A time-shortened plan must also finish the first pass, have at least six successful checks and retain at least two pairs per span with gaps no wider than $2g+0.002$ mm. At each interior point the correction must be within 0.5° of linear interpolation between its neighbours. [varpitch.py · probe_noise · L209–232](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L209-L232) [varpitch.py · radius_cv_spline · L235–250](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L235-L250) [varpitch.py · smooth_polynomial · L253–267](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L253-L267) [varpitch.py · robust_choice · L270–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L270-L302) [geo.py · Ladder.dense_correction · L1361–1430](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1361-L1430)

**At use.** `SplineCorrection` clamps the radius to `radius_valid_mm` before evaluating; no `Bend` tangent extrapolation. The clamped value outside the interval is defined behaviour, not evidence of correctness there.

**Sources:** [geo.py · Ladder.dense_correction · L1309–1325](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1309-L1325) [varpitch.py · repeated_spline · L157–182](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L157-L182) [geo.py · Ladder.dense_correction · L1321–1435](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1321-L1435) [geo.py · write_outputs · L1858–1869](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1858-L1869) [imagedisc.py · SplineCorrection · L180–188](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L180-L188)

### 4.5 Before/after state check

- With `state_check` on, sentinels sit at fractions **0.03, 0.25, 0.97** of the readable LBA span (subject to alignment/spacing). They are read before and after the ladder with **3×** the normal pair count and are not fitted.
- Change $\Delta_i=\operatorname{wrap}_{180}(\phi_{i,\mathrm{after}}-\phi_{i,\mathrm{before}})$; $s_{\Delta i}=\sqrt{s_{\mathrm{before}}^2+s_{\mathrm{after}}^2}$ using the unfloored SEM when available.
- $w_i=1/\max(s_{\Delta i},0.001°)^2$; $\bar\Delta=\sum w_i\Delta_i/\sum w_i$; $s_{\bar\Delta}=1/\sqrt{\sum w_i}$.

| Verdict | Condition (checked in this order) |
|---|---|
| `unmeasured` | fewer than 2 successful before/after comparisons |
| `changed` | any individual change or the weighted mean > $\max(0.25°, 3.5s)$ |
| `steady` | all $\vert \Delta_i\vert  \le 0.25°$ and all $s_{\Delta i} \le 0.25°$ |
| `inconclusive` | otherwise |

It detects some time-varying, address-dependent shifts, not a fixed bias shared by the whole run.

**Sources:** [geo.py · Ladder.sentinels_first · L1460–1493](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1460-L1493) [geo.py · Ladder.check_state · L1495–1523](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1495-L1523) [geo.py · Ladder.check_state · L1524–1540](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1524-L1540)

### 4.6 Coverage, skipped bands and resume

**Coverage record.** Measured islands, failed addresses, requested intervals, unsampled gaps. A failure splits an island even if both edges succeeded. The output states `model_bias='not bounded between samples; smoothness assumed'` and `covariance='conditional on constant pitch; excludes model bias'`.
- Default picture envelope reaches **56.01 mm** including half a cell; DVD also requests the check-disc edge at **57 mm** when accessible; clipped to the recorded end.
- Optional coverage repair: ≤ **12** rung attempts or **120 s**; failures never become measurements.

**`--skip-mm A-B`.** Repeatable, for a new DVD/CD angular run with automatic ranges.
- Cannot combine with explicit reference, resume, reapply, CLV, ranges or ring-layout input.
- Overlapping bands merge; each must lie strictly inside the recorded radius and be ≤ **5.1 mm** wide.
- Boundaries come from nominal completion radii, rounded outward to whole blocks; the band stays explicit in the output.
- Two islands become drawable across a skip only if their edges are within **0.05 mm** of the skip edges (general radius tolerance **0.002 mm**). This is an allowed interpolation assumption, not a measurement inside the band.

**Disc identity slots.** A recorded slot and its guards use the same 0.05 mm test at both edges. After removing the guards, at most `64 + block` sectors may remain in the gap and it must not overlap a user skip. Empty slots can be read directly. [geo.py · Ladder._identity_gaps · L1696–1723](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1696-L1723) [coverage.py · bracketed_intervals · L58–61](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L58-L61) [coverage.py · drawable_intervals · L74–84](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L74-L84)

**Warnings and resume.**
- `range_warning` refuses unknown coverage or reports extrapolated ranges. Without a correction file, conditional angle uncertainty > **0.6°** over the requested range warns. A low covariance is not a physical error bound.
- **Blu-ray preset.** Its constant pitch covers the entire spiral. The plain export’s coverage check for an angular BD fit uses conditional angle sigma over **24–58 mm** (`BD_PRESET_MM`), including when the fit is discovered without `--media bd`. Missing covariance or sigma > **0.6°** raises a warning. If coverage or a measured span is stored, the warning blocks plain export unless `--force` is used. Holes alone pass this check. CLV uses its period-fit gates. `--install` runs the same 24–58 mm check through `install_blocker` and refuses the install when it fails; run quality is checked as before. [coverage.py · range_warning · L139–159](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L139-L159) [coverage.py · _bd_range_warning · L162–174](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L162-L174) [__main__.py · cmd_disexport · L1781–1802](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1781-L1802)<br>[__main__.py · _export_gate · L1737–1757](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1737-L1757)<br>[__main__.py · _disexport_bd · L1603–1617](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1603-L1617)<br>[guide.py · install_blocker · L352–397](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/guide.py#L352-L397)
- `geo --resume` continues angular DVD/CD runs with matching media, finite saved parameters, a positive period and no `changed` verdict. Ordinary continuation accepts a checkpoint with targets, a retryable interruption or an eligible result with coverage to extend. Skipped bands require saved `free_resume` state.
- Resume verifies drive/disc identity, capacity, track type, period agreement and old sentinel phases before keeping points.

An ordinary stopped summary needs one of three matching messages for a medium error, failure to settle or unstable rotation/read failures. Ctrl+C saves partial results where available, but the final summary may not support continuation. With `free_resume`, both interruptions and failed validation enter the recovery checks. [geo.py · retryable_read_stop · L1751–1754](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1751-L1754) [geo.py · resume_supported · L1757–1779](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1757-L1779) [__main__.py · cmd_geo · L1033–1046](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1033-L1046)

**Continuing an unvalidated correction.** A varying-pitch `correction_unvalidated` result with a correction filename and measured addresses can recover at least eight valid pairs and the old checks from `probes.json`. If `targets.csv` is missing, use the first readings of the pairs. Reread the first, middle and last anchors by address, subtract a common rotation after reload, keep the original geometry and fill missing probes and checks. Old checks stay out of the fit. A previously failing group must pass the RMS test on its own. `free_resume` can also retain selection checks and the first half of a pair. [geo.py · resume_source · L1782–1850](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1782-L1850) [geo.py · Ladder._resume_correction · L713–744](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L713-L744) [geo.py · Ladder.check_state · L1495–1514](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1495-L1514) [geo.py · Ladder.dense_correction · L1228–1243](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1228-L1243) [geo.py · Ladder.dense_correction · L1401–1408](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1401-L1408) [geo_free.py · restore · L307–348](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L307-L348)

**Sources:** [geo.py · Ladder.coverage · L1658–1694](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1658-L1694) [coverage.py · default_range · L14–25](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L14-L25) [coverage.py · wanted_range · L28–38](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L28-L38) [geo.py · Ladder._fill_coverage · L549–572](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L549-L572) [geo.py · Ladder._repair_rungs · L574–620](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L574-L620) [__main__.py · cmd_geo · L906–909](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L906-L909) [geo.py · Ladder.run · L806–821](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L806-L821) [coverage.py · uncovered_gaps · L64–71](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L64-L71) [coverage.py · drawable_intervals · L74–84](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L74-L84) [coverage.py · RADIUS_TOL_MM · L4](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L4) [coverage.py · SKIP_EDGE_TOL_MM · L5](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L5) [coverage.py · range_warning · L139–159](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L139-L159) [geo.py · resume_supported · L1757–1779](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1757-L1779) [geo.py · Ladder._resume_ladder · L622–695](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L622-L695)

---

<a id="s5"></a>

## 5. Stage 2A — Check target and photo geometry

**Input:** photos of a burned check disc, and the target definition. **Output:** a homography $H$ (disc mm → image px) per photo, registered on the rings. **Purpose:** know where every disc-plane point is in the photo before looking for $L$.

### 5.1 What is measured

The reader estimates one along-track offset $L$ (mm) while allowing a free in-plane rotation $c_p$ (rad). The module's local model:

$$
\tau(r)=c_p+\frac{L}{r}+\phi_{\mathrm{residual}}(r).
$$

$r$ is in mm, $\tau$ and $\phi_{\mathrm{residual}}$ in radians. The six-parameter fit in §6.4 gives $L$. Its `residual_curve` is diagnostic. A separate measurement by radius (§6.6) can be combined with the timing correction $\Phi$ in a new file.

**Why $L/r$.** With $d=L/b$ bits (for CD the photo path uses $b=$ `CD_FRAME_MM`/588, §8.2), shifting addresses changes $\Theta(n)$ to $\Theta(n-d)$ — exactly, up to a free rotation, via $u'$. Since $d\Theta/dn = b/r$, the data-side angle $-\Theta$ moves by about $+L/r$ for a small shift. So $L/r$ is the reader's local model, not an exact identity for every finite $L$.

**Two target families — do not conflate.**

| Target | Built by | Used by |
|---|---|---|
| Procedural PN target | `pcal.design_pn`; `design_burn` changes ring radii and names it `pn_burn` | `photo.analyze`: `design_burn()` by default, `design_pn(rings=...)` for explicit rings |
| Packaged PCAL-C round-two target | `checkdisc.build_design`: packaged Boolean feature map + deterministic texture labels + radial masks | `checkdisc.run` uses this for the DVD check ISO; no call to `design_burn` |

The default reader uses `design_burn` although the DVD writer uses the packaged asset. §5.3's executed comparison shows identical ring cores and a localized PN-zone mismatch: related, not bit-identical. The research references are absent from this commit: `checkdisc.py` cites `docs/goals/calib-simple/layout_round2.json` (comment) and "target_B + round2.artifacts" (docstring); the regression test looks for `target_round2.npy` and skips when it is missing, checking the packaged hash separately. The full asset-generation history and the physical effect of the remaining feature differences on $L$ are **[Unconfirmed in source]**.

**Sources:** [pcal.py · fit_votes · L853–864](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L853-L864) [pcal.py · _scan_range · L1313–1347](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1313-L1347) [photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759) [pcal.py · votes · L797–846](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L797-L846) [pcal.py · design_pn · L108–127](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L108-L127) [pcal.py · design_burn · L176–180](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L176-L180) [checkdisc.py · <module> · L11–22](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L11-L22) [checkdisc.py · build_design · L40–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L40-L70) [photo.py · analyze · L777–928](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L777-L928) [test_checkdisc.py · test_packaged_target_hash · L22–28](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_checkdisc.py#L22-L28) [test_checkdisc.py · test_research_target_and_texture_order · L31–36](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_checkdisc.py#L31-L36) [photo.py · _target · L455–457](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L455-L457)

### 5.2 Procedural PN target

| Item | Value |
|---|---|
| `design_burn` rings $R_j$ (default burned) | 27.0, 30.5, 34.5, 39.0, 44.0, 50.5, 56.5 mm |
| `design_pn` rings (generic research default) | 26.0, 29.5, 33.5, 38.0, 43.0, 49.5, 57.5 mm |
| Ring half-width $h$, guard $g$ | 0.5 mm, 0.5 mm |
| PN zone between $R_j$ and $R_{j+1}$ | $[R_j+h+g,\ R_{j+1}-h-g)$ |
| Chip length $\ell_{\mathrm{chip}}$ | 1.4 mm |
| Code seed / tries per zone | `np.random.default_rng(11)` / 300 |

Chips per zone (bounds $lo, hi$ in mm; $N_j$ an even integer):

$$
N_j=2\operatorname{round}\!\left(\frac{\pi(lo+hi)}{2\,\ell_{\mathrm{chip}}}\right).
$$

Each zone tries 300 binary vectors with exactly $N_j/2$ ones and keeps the one with the smallest worst off-zero normalized circular autocorrelation:

$$
a_m=\operatorname{IFFT}\bigl(|\operatorname{FFT}(z-\bar z)|^2\bigr)_m,\qquad \mathcal J=\max_{m\ne0}|a_m|/a_0 .
$$

- Feature value = code entry `floor((ϑ mod 2π)·N_j/(2π))` ($\vartheta$ in rad).
- Guards are set to 0, then ring cores to 1 (the later assignment wins).
- `radial_free=True` lets preprocessing remove signals common to all radii.
- Codes are deterministic for a fixed numerical implementation.

**Sources:** [pcal.py · design_pn · L108–127](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L108-L127) [pcal.py · _best_code · L91–102](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L91-L102) [pcal.py · design_burn · L176–180](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L176-L180)

### 5.3 Packaged DVD check target and check ISO

**Construction (`build_design`).**
- Loads a 6000×6000 one-bit feature image. Cell centres cover the 120 mm square at 0.02 mm: $x_i=(i+\tfrac12)\,0.02-60$ (rows likewise).
- Per cell, a uint64 mixing sequence starts at `i + 6000j + 20261111` with the exact multipliers and shifts in the source.
- Labels, in order (order matters at overlapping edges):
  1. non-feature → `1 + (hash mod 8)`; feature → `0`;
  2. bright rim $57.1 \le r \le 57.7$ mm overwrites;
  3. label 9 outside $24.6 \le r \le 58$ mm and inside the random bands $[24.6, 26.0)$ and $[57.85, 58.198)$ mm.
- Labels index the ten `TEXTURES`; label 9 is `RND`.
- Reproduction must keep uint64 overflow, cell-centre coordinates, inequalities, texture order and the source bitmap bytes. Full saved NumPy array SHA-256: `052d1835137d0b9173251d14ea44212b85acef2e8eb7c3970957114991565be7`.

**Comparison with the reader template at `124fa03`** (details in [self-checks](appendix/self-checks.md)). At all 36,000,000 cell centres, `design_burn().value(r, atan2(−y_row, x))` vs `check_target_features.png` (y sign = data-side y-up):

| Region | Cells | Mismatches |
|---|---|---|
| Ring cores (abs(r−R) ≤ h) | 4,429,736 | **0** |
| PN zones (lo ≤ r < hi) | 11,798,768 | **858,680 (7.27770899 %)** |

All mismatches lie in PN zones. The generic `design_pn()` rings do not match these cores. Separately, `build_design()` saved with `np.save(BytesIO(), array)` reproduced the SHA-256 above. These are numerical checks, not photo/burn experiments; the mismatch alone does not show a biased $L$ or an algorithm failure. Reproduce in row blocks with $x=(i+0.5)\cdot0.02-60$, $y_{\mathrm{row}}=(j+0.5)\cdot0.02-60$, $r=\operatorname{hypot}(x,y_{\mathrm{row}})$.

**Check ISO (`checkdisc.run`).**
- Needs positive finite $u$, $v$, assumed bit length; DVD media; a geometry source that is not an imported DIS preset.
- An ordinary DVD geo run must cover **26.2–57.0 mm**. A starter record uses its own checks.
- Sector count = explicit or `setup.last_lba + 1`, must be > 32, and equal the identified blank capacity for a starter.
- `lead_lba = 0`; 300 sampled sectors are verified after generation.
- If the DVD geo fit declares `correction_file`, load it from beside the summary and pass it to both the writer and verifier. Refuse an invalid filename, a missing file, or `correction_unvalidated`. Record the absolute path as `correction` in the image spec. The starter branch uses its embedded correction and adds an orientation arrow.
- `checkdisc` does not fetch another $L$ from the photos. A starter preset’s $u$ may already include the source’s `prior_L_mm`. [starter.py · _candidate · L86–103](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/starter.py#L86-L103)
- Textures are chosen for RITEKF1 DVD-R and unverified on other batches.


#### CD photo target (`checkdisc --media cd`)

- Uses a saved **data CD** geo fit with finite positive $u$, $v$ and bit length and coverage of **26.2–57.2 mm**. Audio fits, starter records and imported DIS presets are refused.
- Evaluates the reader’s PN template from `design_burn()` at **20 µm** cell centres, masks to that annulus and adds an orientation arrow with its own texture. It uses the explicit `--correction` or the geo run’s declared validated correction when available. Photo $L$ is absent and `along_track_frames` is zero.
- An explicit `--sectors` must fit CD capacity. Otherwise use the smaller of the recorded count and the platform limit (359549 on Linux, 359600 elsewhere). The image must extend past the **57.6 mm** guard. Write **Mode 2 Form 1**, sample 300 sectors for verification and emit a cdrdao TOC. [burn_gate.py · cd_image_sectors · L9–18](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/burn_gate.py#L9-L18) [checkdisc.py · cd_target_sectors · L103–114](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L103-L114) [checkdisc.py · _pn_target · L73–90](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L73-L90)
- The Windows IMAPI CD burn command requires CD media. It passes the expected ATIP batch when available; a read that identifies another batch blocks the burn, and an unavailable ATIP read produces a warning.

#### Blu-ray target (`checkdisc --media bd`, experimental)

- Use the angular BD fit, or derive $u,v$ from CLV `r0_mm` and `pitch_um` with a 74.5 nm bit length. The latter constructs a test pattern without establishing placement angles for a finished picture. Imported DIS presets are refused. For 26.2–57.2 mm the angular path checks conditional angle uncertainty. CLV skips this check.
- Use the CD target’s PN template with `AA` and `44` textures. Round the requested count or default `last_lba + 1` down to a multiple of 32 sectors. The end radius must exceed 57.6 mm. Sample at the physical positions after LDC interleaving, eight columns per group on a 20 µm grid. A profile name containing `BD-RE` requires `--bd-re-spare` or `--bd-no-spare` to set the physical sector where scrambling starts. As on DVD, writing and verifying 300 sampled sectors use the run’s declared correction. Explicit `--correction` is refused.
- `photo --media bd` uses scan bounds of −80 and +80 mm and skips the DVD block retry. On consensus it also reports $L$ in recording units of 962136 bits each, using the fitted bit length or 74.5 nm by default. This $L$ stays in the photo record. [checkdisc.py · bd_geometry · L183–192](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L183-L192) [checkdisc.py · bd_start_psn · L195–209](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L195-L209) [checkdisc.py · run_bd · L212–277](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L212-L277) [checkdisc.py · _run_correction · L280–300](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L280-L300) [coverage.py · range_warning · L139–144](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L139-L144) [imagedisc.py · _bd_sample · L371–379](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L371-L379) [imagedisc.py · bd_group_columns · L339–345](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L339-L345) [photo.py · analyze · L815–852](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L815-L852) [photo.py · analyze · L995–1000](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L995-L1000)

Use the CLI for Blu-ray photos. The web photo endpoint accepts CD and DVD only. [photo.py · PhotoStore.argv · L1670–1675](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L1670-L1675)

**Sources** [checkdisc.py · build_cd_design · L73–95](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L73-L95)<br>[checkdisc.py · cd_target_sectors · L103–114](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L103-L114)<br>[checkdisc.py · run_cd · L117–179](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L117-L179)<br>[__main__.py · _warn_other_run · L1118–1144](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1118-L1144)<br>[burner.py · imapi_cd_command · L118–129](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/burner.py#L118-L129)<br>[burn_imapi.ps1 · <script> · L547–589](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tools/burn_imapi.ps1#L547-L589)

**Sources:** [checkdisc.py · <module> · L11–22](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L11-L22) [checkdisc.py · build_design · L40–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L40-L70) [test_checkdisc.py · test_packaged_target_hash · L22–28](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_checkdisc.py#L22-L28) [test_checkdisc.py · test_research_target_and_texture_order · L31–36](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_checkdisc.py#L31-L36) [pcal.py · design_pn · L108–127](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L108-L127) [pcal.py · design_burn · L176–180](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L176-L180) [checkdisc.py · run · L319–391](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L319-L391)

### 5.4 Input and concentric-circle search

**Input.** `photo.analyze` hashes each original file (SHA-256), rejects repeated hashes in the batch, decodes RGB after EXIF orientation. A 35-mm-equivalent focal length becomes pixels:

$$
f_{\mathrm{px}}=\frac{f_{35}}{36\ \mathrm{mm}}\max(W,H)\qquad(W,H,f_{\mathrm{px}}\ \text{in px}).
$$

Without one, `read_photo` uses $26/36\times$ the longer side. **Only the candidate focal initializer consumes this; formal v1/v2 keep that rule off.** The geo spiral fit is never fed back into registration.

**Reading only changed photos.** By default, `.photo-readings` in the run folder stores individual readings keyed by file hash, reader version, source and library fingerprint, design and rings, focal length, medium, DVD bit length, search range and whether $\phi$ was requested. Reuse matching readings and recompute consensus for the current batch. Set `DISCPROBE_PHOTO_CACHE=0` to disable reuse. New photos can run in separate processes. Available memory limits concurrency and the main process retries unfinished work. [photo.py · _reading_key · L336–357](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L336-L357) [photo.py · analyze · L828–853](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L828-L853) [photo.py · _read_together · L475–537](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L475-L537) [photo.py · photo_workers · L442–452](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L442-L452)

**Pre-processing.** `read_photo` resizes to width **1200 px** and computes $\log(\mathrm{GaussianBlur}(I, 0.7\,\mathrm{px})+2)$; `initial_h` halves that image again.

**Concentric Hough** (`concentric_hough(max_edges=4000)`, not the older `find_ellipses`):
- Sobel gradients after a 1.2 px blur; keep magnitudes above the 88th percentile; need ≥ 200 edges; subsample with seed 2 when necessary.
- For aspect $q_{\mathrm{ax}}$ and direction $\alpha$ (rad): $A=\mathrm{diag}(1,1/q_{\mathrm{ax}})R(-\alpha)$, $p'=Ap$, $g'\propto A^{-\mathsf T}g$ ($p, p'$ reduced-image pixels; $g'$ renormalized).
- Edge normals vote along lines in the rectified plane; the largest background-normalized accumulator peak gives the common centre.
- Aspects 1, 0.95, 0.9, 0.84, 0.77, 0.7, 0.62, 0.54; non-circular ones sample $\alpha$ every $\pi/8$. Two refinements with $(\Delta q_{\mathrm{ax}},\Delta\alpha)=(0.03, 0.12\ \mathrm{rad})$ and $(0.012, 0.05\ \mathrm{rad})$.
- Edges with |radial-normal cosine| > 0.97 supply radii for the next step.
- This affine circle family only seeds the projective fit; it is not the final camera model.

The circle search counts only cells reached by the voting lines. Ring fitting processes all usable sectors of each ring together. The coarse scan skips rows with zero template spectrum. [pcal.py · _line_votes · L276–320](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L276-L320) [pcal.py · refine_with_rings · L628–657](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L628-L657) [pcal.py · scan_L · L769–779](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L769-L779)

**Sources:** [photo.py · analyze · L777–928](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L777-L928) [pcal.py · _read_range · L1217–1259](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1217-L1259) [pcal.py · initial_h · L468–555](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L468-L555) [pcal.py · <module> · L32–59](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L32-L59) [pcal.py · reader_version · L62–67](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L62-L67) [pcal.py · concentric_hough · L323–391](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L323-L391) [photo.py · _decode_rgb · L551–556](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L551-L556)

### 5.5 Scale voting, outer ellipses and homography

$H$ maps disc-plane mm to image px: $[x_{px},y_{px},1]^{\mathsf T}\sim H[x_{mm},y_{mm},1]^{\mathsf T}$. Design plane: $x$ right, $y$ up; image $y$ down.

**Scale voting.**
- Initial affine candidate $A^{-1}\mathrm{diag}(s,-s)$ ($s$ in px/mm), translation = estimated centre.
- Polar-sample 360 directions in 12 sectors; NaN-aware radial high-pass of 21 samples.
- Radial edges must exceed local running RMS plus its floor, and several sectors must agree on the radius.
- Coherent radii vote for scale $\varrho/R$ against physical radii 7.5 mm, 60 mm and each ring-core edge $R_j\pm h$.
- Log-scale grid step 0.004; ≤ 18 local peaks with > 1.5 % separation. Remaining literal thresholds: [parameters §A.3](appendix/parameters.md#a3).

**Outer ellipses.** `outer_ellipses` fits individual outer arcs (no forced common projected centre):
- Sobel magnitude > 90th percentile, normal alignment > 0.8, radial histogram bands, 600 six-point RANSAC hypotheses per band (seed 3);
- inlier distance < 1.5 reduced px, axis ratio ≥ 0.4, ≥ 30 supporting points, ≤ 4 ellipses returned;
- distance $|\sqrt{(x'/a)^2+(y'/b)^2}-1|\,(a+b)/2$, with $a, b$ semi-axes in px.

**Projective rectification.** `tilephoto.fit_ellipse` centres and scales points, builds quadratic and linear design matrices, solves the reduced conic eigensystem, keeps the elliptic solution ($4ac-b^2>0$) and converts to centre, semi-axes, angle. With conic $Q$ and the image $h_c$ of the physical disc centre:

$$
\boldsymbol\ell=Qh_c,\qquad P=\begin{bmatrix}1&0&0\\0&1&0\\\ell_1/\ell_3&\ell_2/\ell_3&1\end{bmatrix}.
$$

$P$ sends the estimated vanishing line to infinity; the conic becomes $P^{-\mathsf T}QP^{-1}$. The solver rejects the projection if either $\ell_3$ or $(P h_c)_3$ has magnitude below $10^{-12}$. The rectified ellipse fixes an affine map of a 60 mm reference circle, and $H=P^{-1}H_{\mathrm{affine}}$. Other outer-ring radii use a factor $60/R$. Both hub-based perspective candidates and affine scale candidates are tried. Candidate mode also solves two focal-length circle-pose hypotheses and keeps projected centres inside the ellipse.

**Sources:** [pcal.py · initial_h · L468–555](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L468-L555) [pcal.py · polar_sample · L587–603](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L587-L603) [pcal.py · outer_ellipses · L394–444](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L394-L444) [tilephoto.py · _ellipse_dist · L133–138](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/tilephoto.py#L133-L138) [tilephoto.py · fit_ellipse · L47–82](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/tilephoto.py#L47-L82) [tilephoto.py · ellipse_conic · L152–163](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/tilephoto.py#L152-L163) [tilephoto.py · perspective_h · L179–195](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/tilephoto.py#L179-L195) [tilephoto.py · centre_candidates · L198–225](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/tilephoto.py#L198-L225) [pcal.py · _focal_centres · L453–465](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L453-L465)

### 5.6 Ring refinement (independent of L)

Ring radii do not depend on rotation or along-track shift, so each candidate $H$ is refined on rings first.

**Sampling.**
- For each candidate compute $\sigma=\operatorname{round}(\max(0.5,0.08\cdot\text{px\_per\_mm}),1)$ px at original scale. For originals **over 20 million pixels**, halve both dimensions while the next reduction leaves at least 20 px/mm, up to a factor of eight. At reduction $k$, blur the sampled region with $\sigma/k$. $H$ stays in original coordinates. [pcal.py · _shrink · L1181–1193](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1181-L1193) [pcal.py · _LogCache · L1196–1214](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1196-L1214) [pcal.py · _LogImage · L1144–1178](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1144-L1178) [pcal.py · _read_range · L1243–1250](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1243-L1250)
- Radii $23.5, 23.55, \ldots < 60$ mm (step 0.05); 720 angles.
- Four search windows: ±2.6, ±1.0, ±0.5, ±0.3 mm.
- A 30-sample angular mean spans **15°**. A stride of 15 gives 48 directions **7.5°** apart. [pcal.py · _ring_means · L567–584](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L567-L584)

**Ring detection.**
- Matched kernel for radius $R$, half-width $h$, guard $g$ (mm): $+1$ for $|o| \le h$, $-h/\max(g, 0.001\,\mathrm{mm})$ outside the core, over core + guard; zero mean, unit norm.
- After removing a slow radial trend, RGB convolution magnitudes locate the ring.
- A candidate needs ≥ 90 % finite samples and a peak ≥ median + 4·noise, noise $=1.4826\operatorname{median}|m-\operatorname{median}(m)|+10^{-5}$.
- Sub-sample peak: $\eta=\tfrac12\,(m_{-1}-m_{+1})/(m_{-1}-2m_0+m_{+1})$ (0 if the denominator is 0); radius = sample_origin + $(i+\eta)\cdot0.05$ mm. ≥ 30 observations required.

**Seven-parameter update.** For measured radius $r_i$, design radius $R_i$ (mm) and angle $\vartheta_i$, fit $y_i=R_i-r_i$ on

$$
A_i=\Bigl[r_i,\ r_i\cos2\vartheta_i,\ r_i\sin2\vartheta_i,\ \cos\vartheta_i,\ \sin\vartheta_i,\ (r_i/40\,\mathrm{mm})^2\cos\vartheta_i,\ (r_i/40\,\mathrm{mm})^2\sin\vartheta_i\Bigr].
$$

- Six IRLS passes on $\mathrm{diag}(w)A$, $\mathrm{diag}(w)y$; $s_r=\max(1.4826\operatorname{median}|e|,\ 0.02\,\mathrm{mm})$; $w_i=\sqrt{\min(1,\ 1.5s_r/\max(|e_i|,10^{-9}\,\mathrm{mm}))}$.
- Coefficients $(s,a,b)$ dimensionless, $(t_x,t_y,q_x,q_y)$ mm; $p_x=q_x/1600\,\mathrm{mm}^2$, $p_y=q_y/1600\,\mathrm{mm}^2$ (mm⁻¹):

$$
\mathbf T_{\mathrm{ring}}=\begin{bmatrix}1+s+a&b&t_x\\ b&1+s-a&t_y\\ -p_x&-p_y&1\end{bmatrix},\qquad
H\leftarrow H\,\mathbf T_{\mathrm{ring}}^{-1},\quad H\leftarrow H/H_{33}.
$$

- Inliers: $|e_i| < \max(3s_r, 0.15\,\mathrm{mm})$. `ring_frac` = inliers / (design rings × 48), counting directions with no observation. Ring RMS uses inliers only.

**Choosing the geometry.**
- Rank candidates by `ring_frac * max(0, 0.17 − ring_rms_mm)`; stop early at RMS < 0.09 mm and fraction > 0.3.
- ≤ 3 best geometries go to the pattern scan, which keeps the largest scan peak z and may stop early above 15.
- `ring_locked` (diagnostic): RMS < 0.145 mm and fraction > 0.2. It is not the same as final `status='ok'`.

**Sources:** [pcal.py · _read_range · L1217–1259](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1217-L1259) [pcal.py · refine_with_rings · L616–682](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L616-L682) [pcal.py · _scan_range · L1262–1296](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1262-L1296)

---

<a id="s6"></a>

## 6. Stage 2B — Inverting the along-track offset L

**Input:** registered photo ($H$), target template. **Output:** $L$ (mm), rotation $c_p$, nuisance terms, residuals, formal $\sigma_L$. **Purpose:** find the one $L$ for which the pattern's $1/r$ angular shift matches the photo.

### 6.1 Polar sampling and illumination rejection

**Grid.** Radii 25.5–58.0 mm (inclusive) every 0.25 mm; 3600 angles (0.1° = $2\pi/3600$ rad each). `polar_sample` maps $x=r\cos\vartheta$, $y=r\sin\vartheta$ through $H$ with bilinear RGB interpolation. Invalid if remapped red < −100 (out-of-image sentinel −1000) or any log channel > log 250 — tests on blurred $\log(\text{image}+2)$, not on raw 8-bit pixels.

**Filtering.**
- NaN-aware angular high-pass: subtract a 121-bin running mean (12.1°); a sample survives only if > 20 % of its window is finite.
- Lighting edges: after intersecting channel validity, a 31-bin grayscale mean is differenced at ±30 bins; slopes are median-combined over radii; angles above median + 4·(1.4826·MAD + 10⁻⁴) are rejected and dilated by 31 bins.
- `radial_free` targets also subtract each angle's median over radii (removes components shared by all zones).
- Together these separate the deliberately different PN zone codes from radial lighting or diffraction.

**Local normalization.** $G_q$ = preprocessed channel $q\in\{R,G,B\}$, $M$ = usable mask, Gaussian smoothing $\mathcal G_{8,80}$ with σ = (8 radial, 80 angular bins) = (2 mm, 8°):

$$
R_{\mathrm{loc}}=\sqrt{\frac{\mathcal G_{8,80}\!\left(\sum_qG_q^2\right)}{\max(\mathcal G_{8,80}(M),0.05)}},\qquad
G_q\leftarrow M\operatorname{clip}\!\left(\frac{G_q}{R_{\mathrm{loc}}+0.25\operatorname{median}_M(R_{\mathrm{loc}})+10^{-5}},-3,3\right).
$$

Floor = 1 when no pixel is valid. $G_q$ is a dimensionless normalized log intensity. The template gets the same 121-bin high-pass; formal readers use point samples, candidate mode averages eight angular midpoints per bin first.

**Sources:** [pcal.py · <module> · L69–72](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L69-L72) [pcal.py · polar_sample · L587–603](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L587-L603) [pcal.py · prepare_polar · L685–722](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L685-L722) [pcal.py · _nan_hp · L606–613](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L606-L613) [pcal.py · _template_f · L727–738](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L727-L738)

### 6.2 FFT coarse search for L and rotation

- The default scan starts at $-45$ mm with an upper bound of $45$ mm. The step is $\min(0.6\,\mathrm{mm},\ 0.5\cdot$`min_feature_mm`$)$, equal to 0.6 mm for the default PN target. The lattice seeds the continuous fit. DVD can extend it under the conditions in [§6.5](#s6-5).
- `scan_L` averages adjacent radial pairs (0.5 mm bins), drops an unmatched last row, keeps Fourier orders $k=0\ldots300$, and uses 16 overlapping raised-cosine angular windows $W_s$. A sector counts only if its weighted usable fraction > 0.1.

With $r_j$ in mm and DFTs over $\vartheta$ (rad):

$$
X_{q,s,k}(L)=\sum_j\widehat{(G_qW_s)}_{j,k}\ \overline{\hat P_{j,k}}\ \exp\!\left(\mathrm ik\frac{L}{r_j}\right).
$$

A real inverse FFT of length 1800 gives correlation $\Gamma_{q,s}(\gamma)$ on rotations $\gamma=2\pi m/1800$ (rad). RGB magnitude $M_s(\gamma)=\sqrt{\sum_q\Gamma_{q,s}(\gamma)^2}$; subtract each sector's median, sum sectors, maximize over $\gamma$:

$$
\mathcal S(L)=\frac{\max_\gamma\sum_s\bigl[M_s(\gamma)-\operatorname{median}_{\gamma'}M_s(\gamma')\bigr]}{\sqrt{\sum_{j,k}|\hat P_{j,k}|^2}+10^{-6}} .
$$

- The RGB magnitude stops a local polarity reversal from cancelling another sector and allows chromatic contrast. It is not a calibrated probability.
- Best rotation → `c_scan_rad`; best $L$ → `L_scan_mm`.
- Peak score $z=(\mathcal S-\operatorname{median}\mathcal S)/(1.4826\operatorname{median}|\mathcal S-\operatorname{median}\mathcal S|+10^{-9})$.
- Runner-up ratio = largest score at $|L-L_{\mathrm{best}}| > 6$ mm ÷ $\max(\mathcal S_{\mathrm{best}},10^{-9})$ — the winner's neighbourhood is excluded; it is not the ratio of adjacent grid points.

**Sources:** [pcal.py · read_photo · L1082–1093](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1082-L1093) [pcal.py · scan_L · L741–786](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L741-L786) [pcal.py · _scan_range · L1262–1296](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1262-L1296) [pcal.py · _z_peak · L789–792](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L789-L792)

### 6.3 Local votes and the fractional-roll sign

Each round predicts $p_i=c_p+L/r_i$ (rad). With $\Delta=2\pi/N_\vartheta$ rad/sample, each radius is rolled by an integer:

$$
m_i=\operatorname{round}\!\left(\frac{p_i\bmod2\pi}{\Delta}\right),\qquad
\delta_i=\operatorname{wrap}_{[-\pi,\pi)}(p_i-m_i\Delta).
$$

$G$ is rolled by $-m_i$ to remove the predicted shift. Each image sector × radial target zone then computes a full-angle template correlation (RGB magnitude, rectangular sector window). The sector window is placed in the detwisted frame using the zone's mean radius $ar r_z$, so back in photo coordinates the window centre on row $r$ is off by about $L(1/r-1/ar r_z)$ rad; the approximation coarsens as $L$ grows.
- A cell is rejected if < 50 % of its pixels are usable. Formal v1/v2 call a pixel usable if its rolled red value is non-zero; candidate mode uses the real mask when supplied.
- Zone membership includes both radial bounds; $\bar r_z$ = mean of included sampled radii.
- Local maximum within half-windows of 4°, 2°, 1° (three rounds); off-peak noise excludes lags within ±8°. Degree windows become samples via deg/360·$N_\vartheta$.

With peak lag $\ell$ and parabolic offset $\eta$ (samples) and $\sigma_{\mathrm{sign}}\in\{+1,-1\}$, the vote is exactly

$$
\tau_{s,z}=c_p+\frac{L}{\bar r_z}+(\ell+\eta)\Delta+\sigma_{\mathrm{sign}}\operatorname{mean}_{i\in z}(\delta_i)\quad[\mathrm{rad}].
$$

- $\eta$ uses the ring-peak parabola; edge maxima get $\eta=0$ and a flag.
- SNR = (peak − median off-peak) / (1.4826·MAD(off-peak) + 10⁻⁹). Keep SNR ≥ 3.5 without edge flag.
- Try 12 sectors; if < 12 acceptable votes, retry with 6; if < 8 remain → `too_few_votes`.

**Fractional-roll sign.** After removing $m_i\Delta$, recover the peak with $m_i\Delta+\ell\Delta=p_i+\ell\Delta-\delta_i$. The default reader v2 and candidate mode use $\sigma_{\mathrm{sign}}=-1$. Set `DISCPROBE_PCAL_READER=v1` to reproduce the frozen $+1$ behavior, which counts the remainder twice. The v1 error $2\delta_i$ can reach one sample (0.1° at 3600 samples). The synthetic v1 sweep checks for > 0.15° peak-to-peak.

**Sources:** [pcal.py · votes · L797–846](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L797-L846) [pcal.py · _scan_range · L1297–1319](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1297-L1319) [pcal.py · <module> · L32–43](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L32-L43) [test_pcal_subsample.py · sweep · L38–40](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_pcal_subsample.py#L38-L40) [test_pcal_subsample.py · test_the_candidate_recovers_the_angle_wherever_the_prediction_falls · L43–46](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_pcal_subsample.py#L43-L46) [test_pcal_subsample.py · test_the_frozen_reader_follows_its_prediction · L49–53](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_pcal_subsample.py#L49-L53) [test_pcal_subsample.py · test_the_default_reader_subtracts_the_sub_sample_part · L56–61](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_pcal_subsample.py#L56-L61)

### 6.4 Six-parameter robust fit

For a vote at sector angle $\vartheta_i$ (rad), radius $r_i$ (mm), displacement $\tau_i$ (rad):

$$
\tau_i=c_p+\frac{L}{r_i}+\frac{t_y\cos\vartheta_i-t_x\sin\vartheta_i}{r_i}+a_2\cos2\vartheta_i+b_2\sin2\vartheta_i+e_i .
$$

Coefficient vector $\boldsymbol\beta=[c_p, L, t_y, -t_x, a_2, b_2]$; $c_p, a_2, b_2, e_i$ in rad; $L, t_x, t_y$ in mm. The last four are nuisance terms that separate pose-like structure from the $1/r$ term; the code does not treat them as calibrated mechanical or camera errors.

**IRLS.** Start with $w=1$ (or caller's $w_0$); ten iterations:

$$
\hat{\boldsymbol\beta}=\arg\min\sum_i[w_i(\tau_i-A_i\boldsymbol\beta)]^2,\quad
s_\tau=\max\bigl(1.4826\operatorname{median}|e_i|,\ \operatorname{rad}(0.05°)\bigr),\quad
w_i=\sqrt{\min\!\left(1,\frac{1.5s_\tau}{\max(|e_i|,10^{-9}\,\mathrm{rad})}\right)} .
$$

If $w_0$ exists it multiplies the updated weight every iteration. Recorded covariance ($^+$ = pseudoinverse):

$$
\operatorname{Cov}(\boldsymbol\beta)=\bigl(A^{\mathsf T}\mathrm{diag}(w^2)A\bigr)^{+}\ \frac{\sum_i(w_ie_i)^2}{\max(N-6,1)} .
$$

- `sigma_L_formal_mm = sqrt(Cov[1,1])` is conditional on the chosen cells, $H$, template and model; it is not total physical uncertainty.
- Exact reproduction: $\boldsymbol\beta$ and $e$ come from the final solve; the covariance uses the weights updated after it.

**Outer loop and outputs.**
- Three outer rounds replace $c_p, L$ with the fitted values before re-voting.
- Final inliers: $|e| < \max(3s_\tau, \operatorname{rad}(0.3°))$.
- Saved: rotation `degrees(c_p) mod 360`; $a_2, b_2$ in degrees as `c2`, `s2`; RMS `degrees(sqrt(mean(e_inlier²)))`. Votes and scan rotation stay in rad.
- `residual_curve` = [radius_mm, degrees(median inlier residual)] pairs. This field is diagnostic only. The band angles in §6.6 are computed separately.

**Sources:** [pcal.py · fit_votes · L853–864](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L853-L864) [pcal.py · _scan_range · L1313–1347](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1313-L1347) [pcal.py · _scan_range · L1297–1319](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1297-L1319)

<a id="s6-5"></a>

### 6.5 DVD retry near whole ECC blocks

- Requires the default $[-45,45]$ mm search and a positive finite assumed DVD bit length from a non-starter timing fit. Only a first verdict of `too_few_votes` or `weak_peak` triggers the retry. The normal CD and starter searches keep the original range.
- One ECC block has length $B=16\cdot38688\cdot b$ mm, about **82.5 mm** at $b=133.3$ nm/bit. Shift the original lattice by the nearest integer grid steps for $-2B$, $-B$, $0$, $B$, $2B$, then scan their union. Peak significance and the runner-up are evaluated on the combined hypotheses.
- `_read_range` passes the same geometry state to `_scan_range` on retry. It carries the ranked homographies, blurred image data, and the polar grids and template already computed. A finalist skipped by the first scan’s early stop can still have its polar grid computed on retry.
- The wider result replaces the first only if its verdict is `ok`, its coarse peak lies strictly outside the default range, and its fitted $L$ lies within $3\,\mathrm{mm}+0.01|kB|$ of $kB$ for $k\in\{-2,-1,1,2\}$. Save that signed $k$ as `completion_blocks`; otherwise return the original result. A DVD call with an explicit nondefault range can annotate a successful first result by the same proximity test, without retrying.
- When a photo carrying the block annotation participates in the accepted majority, `photo_l` checks the consensus $L$ against the same tolerance. It can return `completion_blocks` and a suggested `--completion-sectors` value equal to the run’s assumed sectors (zero if absent) plus $16k$, provided the result passes the integer sector guard. The log advises applying the existing $L$ to this run and using the new setting for future measurements.

**Sources** [pcal.py · read_photo · L1082–1115](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1082-L1115)<br>[pcal.py · _dvd_block_mm · L1064–1067](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1064-L1067)<br>[pcal.py · dvd_completion_blocks · L1070–1079](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1070-L1079)<br>[pcal.py · _read_range · L1217–1259](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1217-L1259)<br>[pcal.py · _scan_range · L1262–1296](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1262-L1296)<br>[photo.py · analyze · L810–821](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L810-L821)<br>[photo.py · analyze · L1063–1076](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L1063-L1076)<br>[photo.py · photo_l · L299–312](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L299-L312)

### 6.6 Reading angles by radius

`photo --phi-correction OUT.json` measures a separate curve after the coarse scan and before ordinary $L$ voting. A rejected $L$ can still yield an angle correction. The CLI skips this by default. The web page requests `phi.json` for ordinary DVD/CD measurements. Starter presets do not support it.

1. In each pattern zone keep rows above a quarter of the median positive template energy. Group three rows per band (nominally 0.75 mm), merging a short tail into the preceding band of that zone. Weight the band radius by template energy. Start at $c_0+L_0/r$ and search 12 sectors with successive windows of ±4°, ±2° and ±1°. Require at least half the pixels usable, an interior peak and SNR ≥ 3.5. Each pass needs eight votes. Updating a band centre takes at least three.
2. Fit a separate angle per band and share the four pose terms of §6.4 across bands, using ten robust least-squares iterations. Floor each standard error at the robust scatter divided by the square root of its vote count. With at least six bands spanning at least 15 mm, fit $c+L/r$ by dividing residuals by $\max(\sigma,0.02°)$. Mark `bent` only if angular RMS **exceeds 0.15°** and the mean squared residual normalized by the original standard errors **exceeds 4**.
3. Combine `ok` and `bent` curves with identical radius lists. One is enough. Fit one common angle per band plus a rotation per photo, again scaling residuals by standard errors floored at 0.02°. A constraint row with coefficient 1000 sets the sum of populated band angles to zero. Store $\phi_{\rm photo}$ in degrees. The pose requirement of §7.3 applies separately to $L$. [photo.py · add_parser · L105–110](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L105-L110) [photo.py · analyze · L808–810](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L808-L810) [photo.py · PhotoStore.argv · L1662–1674](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L1662-L1674) [photo.py · PhotoStore.argv · L1694–1697](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L1694-L1697) [pcal.py · _scan_range · L1291–1297](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1291-L1297) [pcal.py · _phi_bins · L878–892](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L878-L892) [pcal.py · phi_votes · L904–941](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L904-L941) [pcal.py · fit_phi · L944–962](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L944-L962) [pcal.py · phi_curve · L965–1017](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L965-L1017) [pcal.py · combine_phi · L1020–1057](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1020-L1057)

---

<a id="s7"></a>

## 7. Stage 2C — Acceptance and multi-photo consensus

**Input:** per-photo fits and their provenance. **Output:** one accepted $L$ (with policy, interval and provenance) or a reasoned refusal. **Purpose:** apply $L$ only when several independent views agree and the evidence is bound to the exact run and burn.

### 7.1 Leave-one tests and coverage

- Leave out each sector, and each radial-zone mean, in turn; refit on the previous fit's inliers; only if ≥ 8 cells remain.
- For $m>2$ sector-omission estimates $L_{(-j)}$:

$$
\sigma_{L,\mathrm{jack}}=\sqrt{\frac{m-1}{m}\sum_{j=1}^m\bigl(L_{(-j)}-\bar L\bigr)^2}\quad[\mathrm{mm}].
$$

- For > 2 zone-omission estimates: `zone_spread_mm` = max $L_{(-z)}$ − min $L_{(-z)}$ (mm).
- Too few estimates → `null`, which fails the matching gate. These are sensitivity diagnostics, not repeated hardware measurements.

**Credible coverage.**
- Only inlier votes with SNR ≥ 5 count; a sector counts only with ≥ 2 distinct zone means.
- `max_gap_deg` = largest circular gap between those sector angles (rad → deg); 360° if none qualify.
- `r_span_mm` = max − min radius over credible votes.
- `n_zones` and `sectors` count all final inliers, so they can describe a different subset than the gates.

**Sources:** [pcal.py · _scan_range · L1313–1347](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1313-L1347) [pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389) [pcal.py · covered_gap_deg · L1354–1360](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1354-L1360)

### 7.2 Single-photo verdict

`verdict` returns the **first** failing check below; equality matters. `no_rim` and `too_few_votes` can return earlier in the pipeline.

| Status | Rejects when | Meaning |
|---|---|---|
| `rings_not_found` | design name starts with `pn`, rings not locked, peak_z < 12 | an unlocked PN registration needs a stronger peak |
| `weak_peak` | peak_z < 7 | coarse $L$ response not distinct enough |
| `two_peaks` | runner_up_ratio > 0.85 | a far-away $L$ remains competitive |
| `few_inliers` | inliers < 12 or < 0.6·votes | too little consistent local evidence |
| `poor_angle_coverage` | max_gap_deg > 200° | credible cells span too few orientations |
| `poor_radius_coverage` | r_span_mm < 15 mm | too little radial leverage on $1/r$ |
| `large_residual` | RMS null or > 0.8° | cells still disagree with the model |
| `unstable_L` | jackknife null or > 0.2 mm | sector omission moves $L$ too much |
| `shape_not_1_over_r` | zone spread null or > 0.8 mm | zone omission moves $L$ too much |
| `ok` | none of the above | passes; application checks remain |

`geometry_locked` and `reject_stage` say where it failed; they do not replace `status`. A well-registered photo can still fail on visibility or consistency.

**Sources:** [pcal.py · _read_range · L1217–1259](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1217-L1259) [pcal.py · _scan_range · L1297–1319](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1297-L1319) [pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389) [photo.py · photo_diagnostics · L52–69](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L52-L69)

### 7.3 Applied consensus: `majority-poses-v1`

`photo --stop-after N` defaults to 0, reading the whole batch. With a positive limit, stop after $N$ new failures only while the batch has no `ok` reading, including cache hits. Cached failures, `duplicate_photo` and `unreadable_image` do not count. Parallel jobs count in input order. Remaining unread photos get `not_read` and stay out of consensus and joint fitting. The web page sets 2 on the first pass when supported and removes the limit when continuing. [photo.py · analyze · L868–908](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L868-L908) [photo.py · analyze · L929–953](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L929-L953) [photo.py · analyze · L972–994](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L972-L994) [calibrate.js · <script> · L2364](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/web/home/calibrate.js#L2364) [calibrate.js · <script> · L2416](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/web/home/calibrate.js#L2416)

The applied policy is `photo.photo_agreement`, **not** the `pcal.combine`/`joint` diagnostic (§7.4). Let $N$ = number of individual `status='ok'` photos, $s_i$ their `zone_spread_mm`. Each gives a closed interval

$$
I_i=\bigl[L_i-s_i/2,\ L_i+s_i/2\bigr]\quad[\mathrm{mm}].
$$

**Rules, in order.**
1. Inputs: finite $L$, non-negative finite $s_i$, finite `c_deg`, valid lowercase 64-hex input hashes.
2. A sweep over endpoints finds the largest sets sharing one point. Starts are inserted before ends are removed, so touching endpoints (and zero-width intervals) count. A chain in which only neighbouring intervals overlap does not count (closed intervals that all intersect pairwise always share a point, so only such chains are excluded).
3. If the largest membership < $\max(2,\lceil 2N/3\rceil)$ → `photos_disagree`.
4. Only then: two different equally large memberships → `ambiguous_majority`, even if one broad interval bridges them. No tie-break by closeness to zero, input order, pose or hash.
5. Inside the majority: ≥ 2 distinct hashes, and ≥ 1 pair with circular fitted-rotation separation ≥ 10° (compares `c_deg`, not EXIF orientation, tilt or timestamps).
6. Unselected `ok` photos are kept as outliers.

**Accepted value.** For selected set $\mathcal M$: $lo=\max_{\mathcal M}(L_i-s_i/2)$, $hi=\min_{\mathcal M}(L_i+s_i/2)$,

$$
L_{\mathrm{accepted}}=\min\Bigl(hi,\ \max\bigl(lo,\ \operatorname{median}_{i\in\mathcal M}L_i\bigr)\Bigr)\quad[\mathrm{mm}].
$$

- Intervals are sensitivity widths, not confidence intervals; `confidence` is deliberately `null`.
- A single good photo is provisional and never applied automatically.
- A frozen `two-poses-v1` record is revalidated by the older all-photo policy: every accepted shot must agree, all hashes distinct, intersection-clipped **mean** (not the majority median).

**Sources:** [photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) [photo.py · READER_SHA256_BY_VERSION · L25–28](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L25-L28) [photo.py · analyze · L984–1084](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L984-L1084) [photo.py · _all_photo_agreement · L642–674](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L642-L674)

### 7.4 Diagnostic pooling (never grants application)

- `pcal.combine` examines individually good photos and may call `pcal.joint`. Legacy point tolerance 2·`CD_FRAME_MM`; agreement needs $\max(2,\lceil0.6\,N_{ok}\rceil)$; accepted points are averaged.
- `joint` may pool `ok`, `few_inliers` and `too_few_votes` cells with peak_z ≥ 7, `(runner_up_ratio or 1) ≤ 0.85`, and scan $L$ within 1.5 mm of the median. The literal `or 1` turns a ratio of exactly 0 into 1 (excluded here); `verdict` does not do this and accepts 0.
- It fits one shared $L$ with per-photo rotation and, with ≥ 10 cells, four per-photo nuisance terms; then robust residual/coverage checks and a leave-one-photo check. Exactly two pooled photos give provisional, not validated, stability.
- Results are saved in `group`. `photo.analyze` takes `offset_mm`, verdict and outliers from `photo_agreement`.

**Sources:** [pcal.py · joint · L1392–1466](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1392-L1466) [pcal.py · combine · L1469–1485](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1469-L1485) [photo.py · analyze · L984–1084](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L984-L1084)

### 7.5 Reader versions and the application contract

| Rule | Formal v1 | Formal v2 | Candidate |
|---|---|---|---|
| Selected by | `DISCPROBE_PCAL_READER=v1` | default (since 1.0.0) | `DISCPROBE_PCAL_CANDIDATE=1` on either base |
| Fractional-roll sign | +1 | −1 | −1 |
| Clip rim mean-square to ≥ 0 before sqrt | no | no | yes |
| Real valid-pixel mask for vote coverage | no | no | yes, when supplied |
| Focal-length projected-centre candidates | no | no | yes, with finite positive focal input |
| Angular-bin template | point sample | point sample | mean of 8 midpoints |
| Version label | `v1` | `v2` | `v1-candidate` / `v2-candidate` |
| Automatic application | registered hash required | registered hash required | refused (no registered candidate) |

- Switches are read at import. Any deviation from the base formal switches marks the reader candidate.
- Frozen v1 SHA-256 `d6375faed8fe489e01854dc09afcbaf057d7042968c5157f5ae56dc8ed4a9f6f`; v2 `7a097162b8d7cfa94bb05ea4c4deba9529abf1fc5f4679260f62f48fb33a6db5`. These identify frozen rule versions, not the current `pcal.py` file hash. Candidate records keep the base fingerprint, but their label makes `has_known_reader` refuse them.

**Application contract** (`photo_l`, automatic photo results). All must hold. A manually given $L$ (slider or CLI) takes a separate path with its own provenance check and does not need the consensus and reader conditions below:
- matching CD/DVD media and a supported non-CLV angle map;
- accepted consensus and consistent $L$ units;
- exact run path and summary hash;
- exact drive identity (machine, device, model);
- non-empty burner / path / mode; matching physical disc IDs;
- a recognized reader for the whole batch;
- recomputed agreement equals the saved offset (`math.isclose` with `abs_tol=1e-9` mm, keeping the default relative tolerance $10^{-9}$).

Earlier accepted output is checked through its canonical provenance hash. A starter uses a separate receipt-binding path: requires `pn_burn`, re-runs single-photo verdicts and the same majority rule, and checks its burn evidence. These gates stop a plausible $L$ from migrating silently to another read/burn setup.

**Sources:** [pcal.py · <module> · L32–59](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L32-L59) [pcal.py · reader_version · L62–67](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L62-L67) [pcal.py · _local_rms · L447–450](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L447-L450) [pcal.py · _template_f · L727–738](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L727-L738) [photo.py · has_known_reader · L137–144](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L137-L144) [photo.py · READER_SHA256_BY_VERSION · L25–28](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L25-L28) [photo.py · analyze · L984–1084](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L984-L1084) [photo.py · photo_l · L147–315](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L147-L315) [photo.py · drive_identity · L120–134](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L120-L134) [starter.py · photo_decision · L292–352](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/starter.py#L292-L352)

---

<a id="s8"></a>

## 8. Synthesis — final map and generated outputs

**Input:** $u, v$, `bit_nm_assumed`, validated $\Phi$, accepted $L$. **Output:** an ISO whose bytes draw the picture, a verification sidecar, or a DiscImageStudio preset. **Purpose:** map every drawing sample to the byte that lands there.

### 8.1 Which evidence reaches the writer

**Native `image`.** Resolves a geometry fit → checks the medium → rejects a CD audio-track fit → checks correction validation and coverage → loads the correction → obtains an accepted photo decision → writes the ISO.
- Timing provides $u$, $v$ and `bit_nm_assumed`. Photo $L$ shifts the origin. An optional photo correction file changes the drawing angle.
- Without a non-zero legacy manual CD frame override, a failed or absent photo decision leaves $u$ unchanged. The starter workflow requires a matching accepted starter photo.
- An automatic photo result is bound to the exact summary bytes, resolved run path, drive identity, disc identity, burn path and a recognized reader. `photo_l` rechecks consensus rather than trusting `verdict`.
- A manual `photo-manual.json` is preferred on the default path and is bound to geometry and drive; accepting it is an explicit override, not proof it passed the automatic tests.
- Reopening an existing output revalidates its saved decision and provenance digest. This is software provenance; transferring $L$ across drives or burn paths is not established.

| Path | Automatic CD $L$ | Automatic DVD $L$ | Explicit manual DVD $L$ |
|---|---|---|---|
| Native `image` → `image_photo_l` → `shifted_u` | applied | applied | applied |
| `disexport` → `photo_shift(..., dvd_manual=True)` | applied as channel frames | refused as `not_cd`; applied via `shifted_u` since 1.0.2 | applied via `shifted_u` |
| `checkdisc` (DVD, data CD, BD) | none added | none added | none added |
| `rings --geo` | applied | applied | applied |

For ordinary measurements, use `--no-photo-l` on `image` or `rings --geo` to record `written=false, reason=opted_out`. Otherwise an existing sidecar’s `written=true` decision takes priority and is rechecked. In `photo.json`, `verdict=ok` means consensus. Check `photo_l.written` on the output for actual application. BD neither applies automatic $L$ nor accepts manual $L$. [__main__.py · cmd_rings · L780–798](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L780-L798) [photo.py · image_photo_l · L762–774](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L762-L774) [photo.py · photo_l · L164–182](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L164-L182) [photo.py · save_manual_l · L610–623](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L610-L623)

**Legacy `--along-track-frames`.**
- Native image: a non-zero CD value shifts $u$ directly and records `written=false, reason=manual_along_track_frames`; the default 0 lets the photo path run. `--no-photo-l` is the explicit opt-out.
- DIS: an explicit `photo_path`, or frames in `{None, 0}`, takes the eligible photo decision's frames; otherwise a finite non-zero manual value wins, recorded as `origin=manual`.
- So 0 is neither an opt-out nor a measured zero.

**Check targets.** DVD geo check discs and the data CD target lay out the pattern using timing geometry and any applicable angle correction (§5.3). This keeps the systematic bend out of the photo’s $c_p+L/r$ fit. Starter check discs use their embedded correction.

**Photo correction file.** After a successful §6.6 combination with at least six finite bands spanning at least 15 mm, write at each band centre

$$
\Phi_{\rm out}(r)=\Phi_{\rm base}(r)+\phi_{\rm photo}(r)-\frac{180}{\pi}\frac{L_{\rm applied}}{r}.
$$
`--phi-base` supplies the correction used to burn the target. The default is the run’s declared correction, or zero if none was declared. Subtract only the $L$ accepted by `photo_l` at that time, including a manual value. Otherwise keep the whole angle and set `applied_L_mm=null`. Interpolate linearly between bands and clamp outside. Select the file with `image --correction OUT.json`. It already includes the base. The web page checks the path, `read_id` and current $L$ (within $10^{-9}$ mm, or neither applied). When specifying the file on the CLI, keep the same $L$ setting. [photo.py · analyze · L1030–1047](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L1030-L1047) [photo.py · write_phi_correction · L1091–1141](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L1091-L1141) [photo.py · photo_phi · L1148–1173](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L1148-L1173) [photo.py · usable_photo_phi · L1176–1193](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L1176-L1193) [__main__.py · _warn_other_run · L1118–1144](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1118-L1144)

When recomputing geometry from a measurement, the DVD multiview writer also shifts the origin using `image_photo_l` and checks geometry values stored with the target. [layout.py · _geometry · L445–471](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/synth/layout.py#L445-L471)

**Sources:** [__main__.py · cmd_image · L1357–1363](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1357-L1363) [__main__.py · cmd_image · L1405–1427](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1405-L1427) [__main__.py · _refuse_audio_fit · L505–511](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L505-L511) [__main__.py · _require_validated_correction · L1111–1115](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1111-L1115) [photo.py · photo_l · L147–315](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L147-L315) [photo.py · _manual_decision · L573–607](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L573-L607) [photo.py · image_photo_l · L762–774](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L762-L774) [photo.py · photo_shift · L736–741](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L736-L741) [__main__.py · cmd_image · L1409–1417](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1409-L1417) [__main__.py · _image_geometry · L1286–1303](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1286-L1303) [disexport.py · export · L130–179](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L130-L179) [checkdisc.py · run · L354–375](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L354-L375) [__main__.py · _image_geometry · L1286–1303](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1286-L1303) [disexport.py · export · L137–145](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L137-L145) [photo.py · image_photo_l · L762–765](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L762-L765) [__main__.py · _warn_other_run · L1118–1144](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1118-L1144)

### 8.2 From L to the shifted spiral

$b$ = `bit_nm_assumed` × 10⁻⁶ mm/bit. DVD uses the fitted assumed bit length. CD's photo route uses a fixed frame length $f_{\mathrm{CD}} = 588\times277.66\times10^{-6} = 0.16326408$ mm/frame, then 588 bits/frame. No rounding to frames or sectors.

$$
d_{\mathrm{DVD}}=\frac{L}{b},\qquad f=\frac{L}{f_{\mathrm{CD}}},\qquad d_{\mathrm{CD}}=588f,\qquad
u'=\sqrt{u^2-\frac{vd}{\pi}} .
$$

- $f$ = CD channel frames; $u'$ = the writer's shifted origin. $u^2-vd/\pi$ must be finite and > 0, else the photo is refused (never clipped).
- Positive $L$ lowers $u'$ (for $v>0$): addresses are evaluated earlier along the old spiral.
- CD scale note: `cd.BIT_NM` = 1200e6/4321800 = 277.66208524226016 nm/bit → 0.163265306122449 mm/frame. The two fixed scales differ by ≈ **7.51 ppm** (a comparison of constants, not a measured error).

**Exact equivalence.** With $S(n;u,v)=\sqrt{u^2+vn/\pi}$ and $u'^2=u^2-vd/\pi$:

$$
S(n;u',v)=S(n-d;u,v),\qquad r(n;u',v)=r(n-d;u,v),
$$

$$
\Theta(n-d;u,v)=\frac{2\pi}{v}\bigl[S(n;u',v)-u\bigr]=\Theta(n;u',v)+C_d,\qquad C_d=\frac{2\pi}{v}(u'-u).
$$

So the change is exactly an address shift within the constant-pitch model, **up to a free rotation** $C_d$ (rad, independent of $n$). Claiming equal absolute angles without $C_d$ is wrong. The writer does not insert the photo's arbitrary $c_p$; the DIS fit removes the mean angle difference. $\Phi$ is evaluated at the shifted radius, so the radial argument also follows the substitution.

**DVD completion equivalence.** For a change of $\Delta s$ sectors, `corrected_u` applies $u_{\mathrm{new}}^2=u_{\mathrm{old}}^2-v\,\Delta s\times38688/\pi$. This gives the same origin as `shifted_u` when $L=b\,\Delta s\times38688$, up to the free rotation above. The photo applies the continuous $L$ to the measured run and can include a residual beyond the whole-block component. Completion reapplication instead changes the timing convention and can rebuild addresses and refit using saved targets/events, with provenance recording whether covariance was refitted. An $L$ measured against the old convention already includes that component.

**Sources:** [photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759) [photo.py · photo_l · L291–311](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L291-L311) [pcal.py · CD_FRAME_MM · L69](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L69) [cd.py · FRAME_BITS · L28](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L28) [photo.py · shifted_u · L750–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L750-L759) [cd.py · BIT_NM · L32](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L32) [calib.py · theta · L98–103](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L98-L103) [imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) [disexport.py · fit_preset · L75–87](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L75-L87) [read_completion.py · corrected_u · L86–91](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/read_completion.py#L86-L91) [read_completion.py · _reapply · L172–258](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/read_completion.py#L172-L258) [disexport.py · export · L146–184](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L146-L184)

### 8.3 Drawing coordinates and correction sign

For each physical sampling address $n$ ($\alpha$ = counter-clockwise image angle, rad; $\Theta$ grows the other way in the data-side view; $\Phi$ in degrees; $x, y, r$ in mm):

$$
S'=\sqrt{u'^2+\frac{vn}{\pi}},\quad r=bS',\quad
\alpha=-\frac{2n}{S'+u'}+\frac{\pi}{180}\Phi(r),\quad x=r\cos\alpha,\quad y=r\sin\alpha,
$$

$$
\mathrm{col}=\left\lfloor\frac{x+60}{\Delta_{px}}\right\rfloor,\qquad
\mathrm{row}=\left\lfloor\frac{60-y}{\Delta_{px}}\right\rfloor,\qquad
\Delta_{px}=\frac{120}{N_{\mathrm{side}}}\ \mathrm{mm/pixel}.
$$

- $N_{\mathrm{side}}$ = design side in pixels; the 120 mm canvas is centred on the disc; rows grow downward; off-canvas samples get background label 0.
- Boolean designs: `False → light`, `True → dark`. Integer-label designs need a texture per used label. These are sampling rules, not an optical model of written marks.
- Both correction formats clip $r$ to `[lo, hi] = radius_valid_mm` **before** evaluation: polynomial `polyval(poly_in_x, (clip(r) − 40)/15)`, spline `BSpline(t, c, k)(clip(r))`. The correction is flat beyond each end; extrapolating would not reproduce the writer. Spline degree comes from stored `k`, even though the class docstring says cubic.
- DIS target uses $\Theta-\operatorname{rad}(\Phi)$, the exact negative of the native angle; flipping this sign reverses the correction.

**Sources:** [imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302) [cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L29-L43) [imagedisc.py · _sample · L392–408](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L392-L408) [imagedisc.py · _textures · L411–417](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L411-L417) [imagedisc.py · Correction · L146–154](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L146-L154) [imagedisc.py · load_correction · L170–177](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L170-L177) [imagedisc.py · SplineCorrection · L180–188](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L180-L188) [disexport.py · target_angle · L52–59](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L52-L59)

### 8.4 DVD payload

**Byte centre in a sector** (38688 bits/sector). For user byte $j\in[0,2047]$, add the 12-byte data-frame prefix: $a=j+12$, row $=\lfloor a/172\rfloor$, col $=a\bmod172$:

$$
o_j=2976\cdot\mathrm{row}+8+
\begin{cases}32+16\cdot\mathrm{col}, & \mathrm{col}<91\\ 1488+32+16(\mathrm{col}-91), & \mathrm{col}\ge91\end{cases},
\qquad n=38688\cdot\mathrm{LBA}+\bar o_G .
$$

All terms in channel bits; the two cases account for the row's sync positions; $+8$ picks the byte centre. $\bar o_G$ = mean byte-centre address of the contiguous user-byte group $G$; the whole group gets the label at that mean.

**Group size.**
- Default 20 µm grid: early return with the legacy 16-byte group (the half-cell rule is not applied).
- Only for `cell ≤ 0.010 + 1e-12` mm does `group_bytes` halve a power-of-two group until its nominal track length is below half a cell, or one byte: 2 bytes at 10 µm, 1 byte at 5 µm.
- The selector uses a fixed nominal DVD byte length `16 × 0.00013333` mm, not the run's `bit_nm_assumed`; final coordinates use the actual `bit_nm`.

**Texture and scrambling.**
- A fixed hex texture is phased by `(12 + j) mod 172`, then by the texture's byte length.
- `RND` (hash salt 1) and `MIX:` (salt 2, pool entry modulo pool length) are deterministic address-hash textures.
- Desired recorded byte $Q$ → ISO payload $P=Q\ \mathrm{XOR}\ M(\mathrm{LBA})$ with mask index `((LBA + DATA_START_PSN) >> 4) & 0xF`; `DATA_START_PSN = 0x30000` is the physical sector number of LBA 0 on single-layer DVD±R. This pre-compensates the drive's scrambler; the ISO does not hold the post-scramble texture bytes.
- Filesystem/identity sectors and attached files are written through their own layout path.

**Sources:** [calib.py · _byte_bit_offsets · L48–58](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L48-L58) [calib.py · SECTOR_BITS · L44](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L44) [calib.py · group_bits · L76–90](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L76-L90) [imagedisc.py · group_bytes · L44–60](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L44-L60) [imagedisc.py · _sample · L392–408](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L392-L408) [imagedisc.py · _sector_q · L420–456](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L420-L456) [imagedisc.py · texture_bytes · L275–291](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L275-L291) [imagedisc.py · _hash_positions · L263–279](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L263-L279) [imagedisc.py · _scramble_masks · L473–486](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L473-L486) [dvd.py · DATA_START_PSN · L18](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/dvd.py#L18) [imagedisc.py · _job_chunk · L522–541](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L522-L541) [imagedisc.py · write_iso · L646–675](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L646-L675)

### 8.5 CD payload

**Layout.** Different mapping, not a DVD rescale: raw sector 2352 bytes, payload 2048, 98 frames/sector, 588 bits/frame = 57624 bits/sector. User byte $j$ sits at raw address $a=2352\cdot\mathrm{LBA}+U_{\mathrm{off}}+j$, with $U_{\mathrm{off}}=16$ (Mode 1) or 24 (Mode 2 Form 1). The library starts in Mode 1; the CLI's CD image default is Mode 2 Form 1 and calls `set_sector_layout` before writing.

**CIRC placement.**
- Byte-pair swap $a_s=a\ \mathrm{XOR}\ 1$; input frame $F_{\mathrm{in}}=\lfloor a_s/24\rfloor$; input symbol $a_s\bmod24$.
- Twelve words permuted `[0,4,8,1,5,9,2,6,10,3,7,11]`; their bytes expand into `INPUT_SLOT` and go to physical data slots $s\in\{0\ldots11, 16\ldots27\}$.
- Delay (frames) of slot $s$: $D(s)=4s+2\cdot\mathbb 1[s<12]+\mathbb 1[s\ \text{even}]$; inverse tables give $F=F_{\mathrm{in}}+D(s)$.
- These finite lookup rules define the implementation. The recorded origin is an assumed ECMA-130 figure C.4 convention with `physical_origin_measured=false`.

**Sampling.** One label per physical group of twelve data symbols, at the half-frame centre ($F$ integer frame; constants in bits):

$$
n_{\mathrm{half}}=588F+\begin{cases}144.5,& s<12\\ 416.5,& s\ge16\end{cases}
$$

- A fixed texture is phased by `(32F + s) mod texture_length`; `RND`/`MIX:` use the generated random-byte input.
- `_sector_q` gathers symbols back into user-byte order; `write_iso` writes `Q XOR cd.MASK` for the selected layout.

**Restrictions.**
- The filesystem's CIRC footprint must be background label 0: sectors 16–20 without disc identity, or the checked initial 0–31 with identity.
- For picture/design-file input the CLI clears radii < 26 mm on CD; a supplied label array still meets the writer's exact overlap test.
- Native data-ISO generation refuses audio-track geometry. DIS export allows it, keeping `track="audio"` and `read_offset_bytes`; it does not infer a zero along-track constant.
- The CLI's later audio message still says no along-track constant is needed, and its non-audio warning tests the raw CLI frame option, not the accepted automatic decision. Trust the saved `source.photo_shift`/provenance instead.

**Sources:** [cd.py · SECTOR_BYTES · L26](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L26) [cd.py · user_to_physical · L116–121](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L116-L121) [cd.py · set_sector_layout · L150–155](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L150-L155) [__main__.py · _build_parser · L3145–3149](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L3145-L3149) [__main__.py · _main · L3207–3221](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L3207-L3221) [cd.py · DATA_SLOTS · L85](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L85) [cd.py · DATA_SLOTS · L94](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L94) [cd.py · DATA_SLOTS · L96](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L96) [cd.py · raw_to_physical · L99–103](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L99-L103) [cdimage.py · write_iso · L126–133](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L126-L133) [cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L29-L43) [cdimage.py · texture_bytes · L46–55](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L46-L55) [cdimage.py · _sector_q · L58–83](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L58-L83) [cdimage.py · write_iso · L115–141](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L115-L141) [cdimage.py · write_iso · L94–105](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L94-L105) [__main__.py · cmd_image · L1386–1396](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1386-L1396) [__main__.py · _refuse_audio_fit · L505–511](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L505-L511) [disexport.py · export · L161–163](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L161-L163) [disexport.py · export · L206–239](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L206-L239) [__main__.py · cmd_disexport · L1849–1856](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1849-L1856)

### 8.6 Extent, gates and verification

**Extent.**
- The CLI maps $r_{\max}+0.6$ mm to an address with $n(r)=\pi[(r/b)^2-u'^2]/v$.
- DVD floors to sectors then to a multiple of 16; CD floors to whole sectors.
- DVD is capped at **2295104** sectors. CD reserves 300 sectors on Linux or 249 elsewhere out of 359849 for closing, leaving **359549** or **359600** respectively. [burn_gate.py · cd_image_sectors · L9–18](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/burn_gate.py#L9-L18) [__main__.py · cmd_image · L1417–1426](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1417-L1426)
- The non-background drawing span is intersected with the written/picture range and checked against the fit's usable measured intervals; failure means shrink the drawing or extend the measurement.

**Gates.**
- DVD append output holds only `[first_lba, total_sectors)` with no own filesystem; non-zero `first_lba` needs `32 ≤ first_lba < total_sectors`.
- Optional random inner data is DVD only. Public disc identity needs a complete ISO and background reserved positions.
- `correction_unvalidated` blocks unless `--allow-unvalidated-correction`. A missing auto-declared correction file is a hard error; a correction from another run only warns (`_warn_other_run`).
- The output-volume check budgets **2048 bytes per written sector** (only `total − first` for an append image), plus 64 MiB. DVD `image` also budgets the shared-design file if a parallel job uses one. All three target writers budget their ISO and the same margin. [job_io.py · iso_size · L32–34](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/job_io.py#L32-L34)<br>[job_io.py · SPACE_MARGIN · L12](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/job_io.py#L12)<br>[job_io.py · check_space · L54–60](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/job_io.py#L54-L60)<br>[imagedisc.py · shared_design_size · L516–519](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L516-L519)<br>[__main__.py · cmd_image · L1445–1461](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1445-L1461)<br>[checkdisc.py · run · L350–355](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L350-L355)<br>[checkdisc.py · run_cd · L147–151](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L147-L151)

**Verification.**
- DVD: checks file size, samples 300 sectors (RNG seed 3), undoes the mask and compares each sampled user byte with recomputed texture bytes; skips reserved identity/non-picture sectors; an attached-file layout also verifies the file tree and hashes.
- CD: enumerates the inverse CIRC map independently and rebuilds the bit-stream scrambler; samples 300 sectors plus selected boundary sectors; `full=True` checks the full payload. Its design lookup is hard-coded to the 6000×6000 / 20 µm grid although the writer accepts finer designs (see discrepancy D3).
- These are byte-generation checks, not measurements of optical appearance, written parity, firmware timing or burned-disc registration.
- The wrapper writes `<image>.verification.json` with the status, size and modification time. A pass records a full-file SHA-256 after the sampled sector check and rechecks size and modification time before saving. A failure records up to five problems. `cmd_image` reports completion only after verification.

If a newer real run has `correction_incomplete` or `correction_unvalidated`, `--geo latest` stops and asks for a specific run or another measurement. [guide.py · unusable_newer · L276–286](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/guide.py#L276-L286) [guide.py · resolve_geo · L491–504](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/guide.py#L491-L504)

**Sources:** [imagedisc.py · sectors_to_radius · L250–253](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L250-L253) [cdimage.py · sectors_to_radius · L24–26](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L24-L26) [__main__.py · _image_geometry · L1303–1312](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1303-L1312) [__main__.py · cmd_image · L1417–1431](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1417-L1431) [cd.py · CAPACITY · L31](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L31) [__main__.py · cmd_image · L1468–1490](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1468-L1490) [__main__.py · cmd_image · L1427–1451](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1427-L1451) [imagedisc.py · write_iso · L614–628](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L614-L628) [__main__.py · _require_validated_correction · L1111–1115](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1111-L1115) [__main__.py · _warn_other_run · L1118–1144](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1118-L1144) [imagedisc.py · verify_iso · L678–711](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L678-L711) [cdimage.py · inverse_positions · L144–159](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L144-L159) [cdimage.py · verify_iso · L162–241](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L162-L241) [image_output.py · mark_checked · L26–47](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/image_output.py#L26-L47) [image_output.py · verify_generated · L50–56](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/image_output.py#L50-L56) [__main__.py · cmd_image · L1491–1534](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1491-L1534)

<a id="s8-7"></a>

### 8.7 DiscImageStudio conversion (cubic pitch, not lossless)

The exporter fits a different model: $\mathbf p_D=(r_i, r_o, a_1, a_2, a_3)$ — radii in mm, shape coefficients dimensionless (JSON `pitchLinear`, `pitchQuadratic`, `pitchCubic`; code `c1, c2, c3`). With total capacity $N_s$ sectors and $B$ bits/sector:

$$
x(r)=\frac{r-r_i}{r_o-r_i},\quad h(r)=1+a_1x+a_2x^2+a_3x^3,\quad p(r)=p_0h(r),
$$

$$
A=N_sBb,\quad I(r)=\int_{r_i}^{r}\frac{2\pi\varrho}{h(\varrho)}d\varrho,\quad p_0=\frac{I(r_o)}{A},\quad
n_D(r)=\frac{I(r)}{p_0b},\quad \Theta_D(r)=\frac1{p_0}\int_{r_i}^{r}\frac{2\pi}{h(\varrho)}d\varrho .
$$

$A$ = total track length (mm); $I$ in mm²; $p_0$ mm/turn; $n_D$ bits; $\Theta_D$ rad.
- Cumulative trapezoids on **40001** uniform radii; any sampled $h \le 0$ invalidates the proposal (positivity only checked on the grid).
- Address → angle by linear interpolation from $n_D$.
- The docstring's "well under 0.001 degree" thin-track accuracy is **[Unconfirmed in source]** as a general bound.

**Fit.**
- Target $\Theta_{\mathrm{target}}(n)=\Theta(n;u',v)-\operatorname{rad}(\Phi(r(n)))$ at **600** uniform addresses between those of `r_lo` and `r_hi`.
- Start: $r_{i0}=bu'$, $r_{o0}=b\sqrt{u'^2+vN_sB/\pi}$, zero shape. Variables $z$ with $\mathbf p_D=\mathbf p_{D0}+z\odot(10^{-3}\,\mathrm{mm},10^{-3}\,\mathrm{mm},10^{-4},10^{-4},10^{-4})$.

$$
\Delta_i=\operatorname{interp}(n_i;n_D,\Theta_D)-\Theta_{\mathrm{target}}(n_i),\qquad
e_i=\frac{180}{\pi}\Bigl(\Delta_i-\frac1{600}\sum_j\Delta_j\Bigr),\qquad \min_z\sum_ie_i(z)^2 .
$$

- Residuals in degrees; subtracting the mean removes free rotation. An invalid pitch returns residuals of 1000.
- Jacobian: central difference with unit step per scaled coordinate, $(e(z+e_j)-e(z-e_j))/2$ — not the solver's default step.
- `x_scale=1`, `xtol=ftol=gtol=1e-14`, `max_nfev=400`. The solution is judged by geometric residuals; no `success` flag is required.

The exporter requires finite radii with $0<r_i<r_o$. It floors the first fit address at zero and requires a larger end address. [disexport.py · dis_angle_map · L33–42](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L33-L42) [disexport.py · fit_preset · L62–69](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L62-L69)
- Backend: the repository's `numerics.least_squares` (unbounded, linear-loss SVD trust region). It reports stopping status and a local diagnostic; it is not SciPy and does not prove a unique global minimum.

**Export guard.**
- A separate **20001**-point address grid from 0 to $N_sB$: subtract the mean difference inside the fitting annulus; report full-capacity and outside-annulus maxima; refuse an empty inside set.
- Blocked if the 600-point maximum or the full-capacity maximum is **> 5°** (equality passes). This guards conversion failure; it is not measurement accuracy or an analytic bound. A flat correction beyond its interval and a cubic pitch can diverge outside the annulus.
- The CLI also gates source quality/coverage first. DVD default annulus **25.8–54.4 mm**; CD uses its measured span. `--sectors` is required and is the preset's total mapping capacity. CD fixes speed at **1200 mm/s** and needs $|$`bit_nm_assumed` − `cd.BIT_NM`$| \le 10^{-6}$ nm. A small conversion residual cannot repair a poor timing fit. `--force` allows inspecting some blocked plain exports but never bypasses the 5° guard.

**Output.** JSON with `preset`, `fit` diagnostics and `source` provenance. DVD preset: `totalSectors`, `channelBitLengthNm`; CD: `sectors`, `linearVelocityMmPerSecond`. The optional installer merges only the preset into `%LOCALAPPDATA%/DiscImageStudio/disc-presets.json` by default; photo provenance is also embedded in the preset description so it survives installation. `--install` alone writes no standalone export; otherwise the default is `dis_preset.json`. Blu-ray/CLV goes to `bdexport`, outside this conversion.

Installation also checks that the pitch polynomial is finite and positive at both endpoints of $[0,1]$ and at every interior stationary point. Merging can remove invalid old pitch terms and rewrite a preset even when exported fields match. [disinstall.py · _pitch_positive · L368–400](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disinstall.py#L368-L400) [disinstall.py · _install_validated · L137–166](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disinstall.py#L137-L166)

**Sources:** [disexport.py · dis_angle_map · L33–49](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L33-L49) [disexport.py · preset_json · L114–123](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L114-L123) [disexport.py · GRID · L28](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L28) [disexport.py · dis_angle_map · L38–49](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L38-L49) [disexport.py · <module> · L1–14](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L1-L14) [disexport.py · target_angle · L52–59](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L52-L59) [disexport.py · fit_preset · L62–89](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L62-L89) [disexport.py · fit_preset · L75–95](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L75-L95) [numerics.py · least_squares · L165–239](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/numerics.py#L165-L239) [disexport.py · fit_preset · L97–111](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L97-L111) [disexport.py · MAX_EXPORT_DIFF_DEG · L29](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L29) [disexport.py · export · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L184-L194) [__main__.py · cmd_disexport · L1776–1831](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1776-L1831) [__main__.py · _export_gate · L1737–1757](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1737-L1757) [coverage.py · DVD_PRESET_MM · L6](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L6) [disexport.py · export · L164–168](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L164-L168) [disexport.py · CD_VELOCITY_MM_S · L30](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L30) [disexport.py · export · L214–243](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L214-L243) [__main__.py · cmd_disexport · L1788–1833](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1788-L1833) [disinstall.py · default_path · L39–44](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disinstall.py#L39-L44) [disinstall.py · install · L100–113](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disinstall.py#L100-L113)

---

<a id="s9"></a>

## 9. Failure modes and what to do

**Input:** a failing status or symptom. **Output:** its code-level cause and the response. **Purpose:** none of these responses turns a failed observation into a measured success. "Cause" means the code-level condition, not a unique physical diagnosis; reshoot/inspect advice never changes a gate.

### 9.1 Timing and acquisition

| Observed symptom | Source-level cause | User response / interpretation | Source |
|---|---|---|---|
| Repeated medium/not-ready errors, or host I/O timeout | Successful reads reset the error counters; repeated sense failures, removal, host errors or deadline exhaustion abort acquisition. | Use readable ordinary data from the same batch; retain events and sense information. A longer deadline cannot repair unreadable sectors. | [timing.py · TimingProbe._read · L180–201](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L180-L201)<br>[timing.py · TimingProbe._watch · L210–231](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L210-L231)<br>[timing.py · UNREADABLE_DISC · L67–69](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L67-L69) |
| Very fast repeated reads, FUA ineffective | Duration comparisons indicate caching; FUA, flush, eviction and audio far-read branches differ. A label alone does not certify every completion as physical. | Inspect `summary.cache`, actual statuses and the selected strategy before interpreting phase. Use another drive if available strategies remain inconclusive. | [timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L534-L592)<br>[timing.py · TimingProbe._cache_test_audio · L642–691](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L642-L691) |
| Adjacent target repeatedly trips read-ahead guard | Fast target replies follow host timing rather than a stable spindle phase. | Use the same recorded disc in another drive, as the source diagnostic requests; do not treat those replies as angle samples. | [timing.py · read_ahead_hits · L111–120](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L111-L120)<br>[timing.py · READ_AHEAD_STOP · L37–38](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L37-L38) |
| High coherence but a multiple of the spindle period | Repeated completions can occur after an integer number of revolutions; the Rayleigh selection is a heuristic, not an identifiability proof. | Inspect alias fields and inner/outer checks. Keep randomized delays and independently verify ambiguous periods. | [analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L136)<br>[timing.py · TimingProbe._resolve_multiples · L751–773](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L751-L773)<br>[timing.py · TimingProbe.cover_one_turn · L693–695](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L693-L695) |
| Timer-like period rejected on Windows | The plain/evict timing path can match the explicitly guarded host-timer aliases. | Use the rejection reason and cache evidence to select another working read path or drive; a rejected period is not a valid geometry input. | [timing.py · TimingProbe.reject_fake_period · L797–804](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L797-L804) |
| Settle fails, local period changes, or target scatter is excessive | The reconstruction path has stricter coherence, drift and scatter gates than the diagnostic command. | Inspect `events.csv`, retained counts and periods; try a tested speed/drive, then remeasure. `timing --force` does not establish the geo assumptions. | [geo.py · Ladder.settle · L319–335](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L319-L335)<br>[geo.py · Ladder.measure · L337–364](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L337-L364)<br>[timing.py · TimingProbe.phase_test · L837–892](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L837-L892) |
| Consumer rejects a saved phase of 360.0° | Rounding can serialize a circular mean just below one full turn as 360.0°. | Normalize serialized phases modulo one full turn before angle comparison; retain the recorded precision. | [analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L169-L186) |

### 9.2 Geometry and correction

| Observed symptom | Source-level cause | User response / interpretation | Source |
|---|---|---|---|
| Initial rung has no room or cannot be measured | Clamping duplicates reference/first rung, or both phase-block attempts fail. | Use a valid wider readable range or a reference inside a wider island; inspect timing/preflight evidence. | [geo.py · Ladder._measure_ladder · L861–873](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L861-L873)<br>[geo.py · Ladder._measure_retry · L366–375](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L366-L375) |
| No safe rung / ambiguous whole-turn prediction | No candidate or smaller bridge satisfies prediction safety, or repeated halving cannot progress. | Retain the trace; lower noise by changing a tested read speed/device or move the reference. Do not force an arbitrary integer label. | [geo.py · Ladder._measure_ladder · L918–939](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L918-L939) |
| `unwrap_ambiguous` after a rung | Constant-pitch fit residual/chi-square guard or 90° innovation exceeded; wrong integer counts may be absorbed by fitted parameters. | Allow the fresh-run reference retry; if using explicit reference, rerun deliberately with new evidence. | [geo.py · Ladder._measure_ladder · L999–1005](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L999-L1005)<br>[__main__.py · cmd_geo · L1052–1062](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1052-L1062) |
| `correction_incomplete` | Fewer than eight complete repeated radii after failures/budgets. | Keep partial evidence; investigate failed ranges and acquire a better measurement. A missing correction is not a zero correction. | [geo.py · Ladder.dense_correction · L1309–1315](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1309-L1315) |
| `correction_unvalidated` with a spline | Check coverage and RMS, shortened sampling, local bends and earlier checks (§4.4). | Inspect errors and counts. Resume on the same disc and drive when eligible (§4.6). | [geo.py · Ladder.dense_correction · L1390–1441](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1390-L1441)<br>[geo_free.py · check_sharp · L240–268](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L240-L268) |
| `coverage_incomplete` / extrapolation warning | Requested radii lie outside measured islands after bounded repair. | Reduce the requested drawing/preset range or measure the missing region. | [geo.py · Ladder._fill_coverage · L549–572](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L549-L572)<br>[coverage.py · range_warning · L139–158](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L139-L158) |
| `partial_readable` | Failed candidates or dense attempts remain after otherwise reaching the target. | Inspect `coverage.failed`, `probes.failed` and measured islands; do not fill holes by relabeling the completion status. | [geo.py · Ladder._measure_ladder · L1021–1022](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1021-L1022)<br>[geo.py · Ladder.coverage · L1658–1694](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1658-L1694) |
| Skip rejected or interpolation still blocked | Band not interior, merged width too large, incompatible CLI options, or endpoints not sampled sufficiently close. | Supply a valid interior interval in a fresh angular run; measure both boundaries. | [__main__.py · cmd_geo · L906–909](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L906-L909)<br>[geo.py · Ladder.run · L806–821](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L806-L821)<br>[coverage.py · drawable_intervals · L74–84](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L74-L84) |
| State `changed` | Individual or mean before/after phase shift exceeds the source thresholds. | Remeasure under a stable state; a low fit residual does not repair time-dependent mapping drift. | [geo.py · Ladder.check_state · L1530–1540](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1530-L1540) |
| State `inconclusive` / `unmeasured` | Noise too large for the stability tolerance, or too few comparable sentinels. | Treat stability as unestablished and inspect per-point evidence; neither status means steady. | [geo.py · Ladder.check_state · L1530–1537](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1530-L1537) |
| Resume refused | Identity/capacity/speed/ranges/anchor phases changed, skipped-band run, unsuitable corrected run, or incomplete event prefix. | Use original disc/drive/speed with intact artifacts, or start a fresh measurement. | [geo.py · Ladder._resume_ladder · L622–676](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L622-L676)<br>[geo.py · resume_supported · L1757–1779](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1757-L1779)<br>[geo_checkpoint.py · read_events · L82–90](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_checkpoint.py#L82-L90) |
| Small base residual but disagreement with another drive/photo | Relative timing cannot separately identify scale, completion-origin shift, or an address-dependent fixed latency that mimics geometry. | Independent measurements are required; the local covariance does not test these assumptions. | [calscan.py · _report · L333–338](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calscan.py#L333-L338)<br>[cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L184-L194)<br>[AUTO_CALIBRATION_EXPLAINED.md · §7 identifiability · L410–452](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/docs/AUTO_CALIBRATION_EXPLAINED.md#L410-L452) |

### 9.3 Photos and consensus

| Symptom / status | Code-level cause | User action | Source |
|---|---|---|---|
| no_rim | Initial Hough/scale hypotheses fail; this name does not prove the outer physical rim is absent | Place the entire disc in frame and reshoot; inspect geometry overlay | [pcal.py · initial_h · L468–555](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L468-L555) |
| unreadable_image | Input cannot be decoded or image resource guard rejects it | Export a valid JPEG/PNG and retry | [photo.py · analyze · L777–928](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L777-L928) |
| duplicate_photo | Original bytes repeat within analyze, or selected majority has fewer than two distinct hashes | Take a genuinely different rotated view; renaming a file does not change bytes | [photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) |
| rings_not_found | Unlocked PN rings plus peak_z<12 | Check target/ring definition; reshoot with visible rings | [pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389) |
| weak_peak / two_peaks | Weak scan distribution peak or a strong far-away alternative L | Change lighting and pose; inspect target match and coarse candidates | [pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389) |
| too_few_votes / few_inliers | Too few nonedge high-SNR cells or insufficient consistent subset | Expose more pattern across rings; inspect geometry lock before assuming only weak contrast | [pcal.py · _scan_range · L1297–1319](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1297-L1319) |
| poor_angle_coverage | Credible sectors leave >200° maximum gap | Turn the disc and reshoot so other angular regions become visible | [pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389) |
| poor_radius_coverage | Credible radial span<15 mm | Include readable inner and outer zones | [pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389) |
| large_residual | Inlier angular RMS exceeds .8° or undefined | Inspect registration and target identity; do not manually relabel ok | [pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389) |
| unstable_L / shape_not_1_over_r | Sector or radius deletion changes L too much, or required diagnostics missing | Reshoot with broader support; a low formal sigma is insufficient | [pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389) |
| one_photo_provisional / no_accepted_photos | Fewer than two individually accepted inputs | Add independently rotated good photos | [photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) |
| photos_disagree / ambiguous_majority | No sufficient common-point set or multiple equally largest memberships | Retain all evidence; reshoot marked outliers or add clearer varied views | [photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) |
| same_pose | No selected pair has ≥10° fitted rotation separation | Rotate the physical disc and reshoot | [photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) |
| unknown_spread_or_pose / unknown_photo_input | Missing finite sensitivity/pose or valid original hash | Reanalyze original inputs instead of inventing metadata | [photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733) |
| candidate result not automatically applicable | Version is candidate; has_known_reader recognizes only registered v1/v2 | Keep candidate diagnostics separate; obtain formal-reader evidence for automatic application | [photo.py · has_known_reader · L137–144](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L137-L144) |
| v1 sub-sample prediction dependence | The frozen reader’s positive sign counts the remainder twice. | Use default v2 for the corrected sign or select v1 to reproduce an earlier reading. | [test_pcal_subsample.py · sweep · L38–40](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_pcal_subsample.py#L38-L40)<br>[test_pcal_subsample.py · test_the_candidate_recovers_the_angle_wherever_the_prediction_falls · L43–46](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_pcal_subsample.py#L43-L46)<br>[test_pcal_subsample.py · test_the_frozen_reader_follows_its_prediction · L49–53](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_pcal_subsample.py#L49-L53)<br>[test_pcal_subsample.py · test_the_default_reader_subtracts_the_sub_sample_part · L56–61](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/tests/test_pcal_subsample.py#L56-L61) |
| Bend outside a single $L$ | `residual_curve` is diagnostic. | Read angles separately with `--phi-correction` and inspect the span and `applied_L_mm`. | [pcal.py · phi_curve · L965–1017](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L965-L1017)<br>[photo.py · write_phi_correction · L1091–1141](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L1091-L1141) |
| physical accuracy or confidence unknown | Formal covariance and deletion sensitivity do not establish calibrated probability | Report diagnostics with versions/provenance; confidence stays null | [photo.py · analyze · L984–1084](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L984-L1084) |
| target artifact mismatch | Bundled bitmap contains PN-zone deviations from procedural PN; original research generator absent | Reproduce packaged asset exactly and use matching default ring geometry; preserve target hash | [checkdisc.py · <module> · L11–22](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L11-L22)<br>[checkdisc.py · build_design · L40–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L40-L70) |

### 9.4 Synthesis and output

| Symptom | Code-level cause / limit | User action | Source |
|---|---|---|---|
| Photo result exists but image does not apply it | Run/hash/drive/reader/burn/disc checks or consensus fail; decision carries reason. | Inspect photo_l.reason and original evidence; recreate evidence for the exact current run/path. Do not copy only L into another run. | [photo.py · photo_l · L214–264](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L214-L264) |
| Automatic DVD photo L appears in native image but not DIS preset | photo_shift discards accepted non-CD automatic decision as not_cd. Fixed in 1.0.2, where the DIS preset carries this L. | Update to 1.0.2 and export again. On older versions, use the native image route for this automatic result, or explicitly record a justified manual DVD value; inspect source.photo_shift when emitted. | [photo.py · photo_shift · L736–741](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L736-L741)<br>[disexport.py · export · L137–179](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L137-L179) |
| invalid_saved_photo_L / different_run | Frozen digest/policy/L mismatch, malformed sidecar or current geometry binding changed. | Retain old evidence with its old output; generate a new output name for a newly analyzed geometry and inspect its new decision. | [photo.py · image_photo_l · L762–774](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L762-L774)<br>[photo.py · photo_l · L185–213](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L185-L213) |
| Photo L moves origin outside supported spiral | u²−vd/pi nonfinite or≤0; wrong units/sign or sufficiently large offset can cause it. | Check mm versus CD frames versus bits, the medium and evidence. The implementation refuses rather than clipping. | [photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759) |
| CD audio fit refused by image | Data writer and DIS audio geometry use different address origins. | Choose a data-disc geometry for native ISO; export the audio fit through disexport. | [__main__.py · _refuse_audio_fit · L505–511](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L505-L511) |
| CD bytes/design disagree for 10/5 μm grid | Writer uses actual array cell size; inverse verifier assumes 6000² and 50 pixels/mm. Static mismatch confirmed; no full ISO generated in this audit. | Use the 20 μm grid for the verifier’s documented path, or correct and independently verify finer-grid support before trusting it. | [cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L29-L43)<br>[cdimage.py · verify_iso · L204–212](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L204-L212) |
| CD wrong texture placement despite a valid geometry | Raw-sector layout must match the burner; U16 vs 24 changes CIRC address and scramble mask. A physical root cause is not determined by code alone. | Match --cd-sector to the actual data-burning mode; retain user_offset in the image record. | [cd.py · set_sector_layout · L150–155](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L150-L155)<br>[__main__.py · _build_parser · L3145–3149](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L3145-L3149) |
| ISO9660/identity overlaps drawing | Required metadata CIRC/ECC footprint is non-background; identity also needs full ISO. | Leave an inner/background margin; use the writer check rather than only an approximate radius. | [cdimage.py · write_iso · L98–105](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L98-L105)<br>[imagedisc.py · write_iso · L614–628](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L614-L628) |
| Correction missing / unvalidated / from another run | Auto-declared correction missing aborts; unvalidated status blocks by default; other-run match gives warning. | Restore the matching correction or rerun validation; inspect exact source run. Override only explicitly and keep validation failure in evidence. | [__main__.py · _warn_other_run · L1118–1144](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1118-L1144)<br>[__main__.py · _require_validated_correction · L1111–1115](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1111-L1115) |
| Drawing outside usable measured span | Effective drawing annulus fails range_warning after geometry shift/extent clipping. | Reduce artwork radius or re-read the same disc over the needed interval; do not infer coverage from file existence. | [__main__.py · cmd_image · L1477–1490](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1477-L1490) |
| Preset misses map / full-capacity error exceeds 5° | Sampled conversion mismatch exceeds 5°; flat correction extrapolation and cubic pitch may diverge outside fit interval. | Check total capacity and fit annulus; measure wider coverage or use native image mapping; retain reported error metrics. | [disexport.py · export · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L184-L194) |
| CD DIS bit-length incompatibility | Assumed bit length differs from fixed DIS scale by more than 1e-6 nm. | Use a geometry measured with the fixed CD scale or a compatible output route; do not only relabel bit_nm. | [disexport.py · export · L164–168](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L164-L168) |
| CD output already exists | CD writer refuses existing image, sidecar, preview or tile outputs. | Choose a new output basename and preserve previous accepted evidence. | [cdimage.py · _new_paths · L86–91](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L86-L91) |
| DIS installation same file / conflicting ID | Export path equals target catalog, or existing same-ID values differ without replace. | Separate export path from catalog; select another ID or explicitly replace intended preset. | [disinstall.py · refuse_same_file · L65–76](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disinstall.py#L65-L76)<br>[disinstall.py · _install_validated · L137–166](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disinstall.py#L137-L166) |
| Small preset error but poor source measurement | Conversion residual compares two models, not timing observations; CLI quality gate can still refuse the source. | Inspect source fit quality, independent correction validation and coverage; do not interpret conversion residual as accuracy. | [__main__.py · _export_gate · L1737–1757](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1737-L1757)<br>[disexport.py · fit_preset · L62–111](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L62-L111) |

---

<a id="s10"></a>

## 10. Source entry points

| File | Role | Named entry points at the pinned commit |
|---|---|---|
| `discprobe/timing.py` | Device commands, raw events and acquisition branches | [timing.py · TimingProbe.setup · L347–492](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L347-L492)<br>[timing.py · TimingProbe.cache_test · L534–592](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L534-L592)<br>[timing.py · TimingProbe._check_read_ahead · L594–640](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L594-L640)<br>[timing.py · TimingProbe.settle_spindle · L697–717](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L697-L717)<br>[timing.py · TimingProbe.phase_test · L837–892](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/timing.py#L837-L892) |
| `discprobe/analysis.py` | Period lattice, reference interpolation and circular statistics | [analysis.py · coherence · L21–26](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L21-L26)<br>[analysis.py · estimate_period · L73–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L73-L136)<br>[analysis.py · phase_offsets · L189–211](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L189-L211)<br>[analysis.py · robust_circular_mean · L155–166](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L155-L166)<br>[analysis.py · robust_median_mean · L169–186](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/analysis.py#L169-L186) |
| `discprobe/calib.py` | Normalized spiral and DVD address groups | [calib.py · CalLayout · L112–195](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L112-L195)<br>[calib.py · theta · L98–103](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L98-L103)<br>[calib.py · rate · L106–108](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L106-L108)<br>[calib.py · group_bits · L76–90](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calib.py#L76-L90) |
| `discprobe/calscan.py` | Analytic Jacobian and physical-unit reporting | [calscan.py · _dtheta · L50–53](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calscan.py#L50-L53)<br>[calscan.py · _report · L333–369](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/calscan.py#L333-L369) |
| `discprobe/geo.py` | Completion origin, integer turns, fitting, correction and files | [geo.py · Ladder._n_end · L196–206](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L196-L206)<br>[geo.py · Ladder.fit · L379–416](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L379-L416)<br>[geo.py · Ladder._measure_ladder · L856–1027](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L856-L1027)<br>[geo.py · Ladder.dense_correction · L1170–1444](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1170-L1444)<br>[geo.py · Ladder.check_state · L1495–1540](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1495-L1540)<br>[geo.py · Ladder.coverage · L1658–1694](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1658-L1694)<br>[geo.py · write_outputs · L1853–1871](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo.py#L1853-L1871) |
| `discprobe/geo_free.py` | Ladder checks and local measurements | [geo_free.py · prepare · L137–149](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L137-L149)<br>[geo_free.py · attempt · L396–526](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_free.py#L396-L526) |
| `discprobe/varpitch.py` | Residual detection, LOO and smoothing selection | [varpitch.py · exceeds_noise · L25–78](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L25-L78)<br>[varpitch.py · refinement_mask · L81–107](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L81-L107)<br>[varpitch.py · _loo_refinement_mask · L110–125](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L110-L125)<br>[varpitch.py · Bend · L128–154](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L128-L154)<br>[varpitch.py · repeated_spline · L157–182](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/varpitch.py#L157-L182) |
| `discprobe/coverage.py` | Measured islands, explicit skips and output coverage | [coverage.py · drawable_intervals · L74–84](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L74-L84)<br>[coverage.py · assess_range · L87–136](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L87-L136)<br>[coverage.py · range_warning · L139–159](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/coverage.py#L139-L159) |
| `discprobe/geo_checkpoint.py` | Resumable acquisition evidence | [geo_checkpoint.py · read_events · L82–90](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/geo_checkpoint.py#L82-L90) |
| `discprobe/read_completion.py` | DVD convention registry, replay and fallback translation | [read_completion.py · resolve · L68–76](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/read_completion.py#L68-L76)<br>[read_completion.py · corrected_u · L86–91](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/read_completion.py#L86-L91)<br>[read_completion.py · _event_phases · L99–162](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/read_completion.py#L99-L162)<br>[read_completion.py · _reapply · L172–258](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/read_completion.py#L172-L258) |
| `discprobe/checkdisc.py` | Packaged target construction and check ISO | [checkdisc.py · build_design · L40–70](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L40-L70)<br>[checkdisc.py · run · L319–391](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/checkdisc.py#L319-L391) |
| `discprobe/pcal.py` | Target, projective geometry, signal inversion and diagnostic pooling | [pcal.py · design_burn · L176–180](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L176-L180)<br>[pcal.py · concentric_hough · L323–391](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L323-L391)<br>[pcal.py · initial_h · L468–555](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L468-L555)<br>[pcal.py · refine_with_rings · L616–682](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L616-L682)<br>[pcal.py · prepare_polar · L685–722](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L685-L722)<br>[pcal.py · scan_L · L741–786](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L741-L786)<br>[pcal.py · votes · L797–846](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L797-L846)<br>[pcal.py · fit_votes · L853–864](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L853-L864)<br>[pcal.py · read_photo · L1082–1115](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1082-L1115)<br>[pcal.py · verdict · L1368–1389](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1368-L1389)<br>[pcal.py · joint · L1392–1466](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/pcal.py#L1392-L1466) |
| `discprobe/tilephoto.py` | Ellipse and camera-plane helpers | [tilephoto.py · fit_ellipse · L47–82](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/tilephoto.py#L47-L82)<br>[tilephoto.py · perspective_h · L179–195](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/tilephoto.py#L179-L195)<br>[tilephoto.py · centre_candidates · L198–225](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/tilephoto.py#L198-L225) |
| `discprobe/photo.py` | Batch consensus, provenance and accepted offset application | [photo.py · analyze · L777–1084](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L777-L1084)<br>[photo.py · photo_agreement · L677–733](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L677-L733)<br>[photo.py · photo_l · L147–315](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L147-L315)<br>[photo.py · photo_shift · L736–741](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L736-L741)<br>[photo.py · shifted_u · L744–759](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L744-L759)<br>[photo.py · image_photo_l · L762–774](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/photo.py#L762-L774) |
| `discprobe/imagedisc.py` | Drawing coordinates, DVD payload and validation | [imagedisc.py · _design_polar · L294–302](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L294-L302)<br>[imagedisc.py · _sample · L392–408](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L392-L408)<br>[imagedisc.py · _sector_q · L420–456](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L420-L456)<br>[imagedisc.py · SplineCorrection · L180–188](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L180-L188)<br>[imagedisc.py · write_iso · L595–675](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L595-L675)<br>[imagedisc.py · verify_iso · L678–711](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/imagedisc.py#L678-L711) |
| `discprobe/cd.py` | CD CIRC and sector-layout conventions | [cd.py · raw_to_physical · L99–103](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L99-L103)<br>[cd.py · user_to_physical · L116–121](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L116-L121)<br>[cd.py · read_end_bits · L184–194](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L184-L194)<br>[cd.py · set_sector_layout · L150–155](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cd.py#L150-L155) |
| `discprobe/cdimage.py` | CD half-frame placement and independent inverse check | [cdimage.py · _labels · L29–43](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L29-L43)<br>[cdimage.py · _sector_q · L58–83](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L58-L83)<br>[cdimage.py · write_iso · L94–141](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L94-L141)<br>[cdimage.py · inverse_positions · L144–159](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L144-L159)<br>[cdimage.py · verify_iso · L162–241](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/cdimage.py#L162-L241) |
| `discprobe/discfiles.py` | Optional file reservation and capacity layout | [discfiles.py · plan · L133–241](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/discfiles.py#L133-L241)<br>[discfiles.py · add_arguments · L329–335](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/discfiles.py#L329-L335) |
| `discprobe/image_output.py` | Generated-image verification sidecar | [image_output.py · mark_checked · L26–47](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/image_output.py#L26-L47)<br>[image_output.py · verify_generated · L50–56](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/image_output.py#L50-L56) |
| `discprobe/disexport.py` | Cubic-pitch model conversion and export gate | [disexport.py · dis_angle_map · L33–49](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L33-L49)<br>[disexport.py · target_angle · L52–59](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L52-L59)<br>[disexport.py · fit_preset · L62–111](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L62-L111)<br>[disexport.py · preset_json · L114–123](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L114-L123)<br>[disexport.py · export · L126–243](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disexport.py#L126-L243) |
| `discprobe/numerics.py` | Local optimizer and its numerical certificates | [numerics.py · least_squares · L165–239](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/numerics.py#L165-L239)<br>[numerics.py · _trust_step · L242–275](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/numerics.py#L242-L275)<br>[numerics.py · solution_certificate · L113–162](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/numerics.py#L113-L162) |
| `discprobe/disinstall.py` | DiscImageStudio preset destination and merge | [disinstall.py · default_path · L39–44](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disinstall.py#L39-L44)<br>[disinstall.py · install · L100–113](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/disinstall.py#L100-L113) |
| `discprobe/__main__.py` | CLI dispatch and effective caller defaults | [__main__.py · _geo_clv · L286–453](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L286-L453)<br>[__main__.py · cmd_timing · L694–750](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L694-L750)<br>[__main__.py · cmd_geo · L898–1108](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L898-L1108)<br>[__main__.py · cmd_image · L1333–1534](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1333-L1534)<br>[__main__.py · cmd_disexport · L1760–1888](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L1760-L1888)<br>[__main__.py · _build_parser · L2496–3171](https://github.com/Ashley-QwQ/disc-probe/blob/7f722468044ccbe462acd64a2011c535396a7e6e/discprobe/__main__.py#L2496-L3171) |
