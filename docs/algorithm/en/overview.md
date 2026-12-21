# disc-probe — How the two-stage calibration works

1.0.1 source snapshot `7f722468` (2026-12-17) · [algorithm reference](algorithm.md) · [中文版](../zh/overview.md)

disc-probe draws pictures on recordable CDs and DVDs using ordinary data. Each byte you write becomes a tiny mark that is slightly lighter or darker. Choose the right bytes in the right places and a picture appears on the data side.

To do that, the program must answer one question for every byte: **where on the disc will it land?** The drive never tells you. This overview explains how disc-probe finds out in two stages, and why the two stages together are enough.

```mermaid
flowchart LR
  A["Recorded disc<br>in the drive"] --> B["Stage 1<br>timing calibration"]
  B -->|"u, v, Φ(r)"| C["Burn a check disc"]
  C --> D["Stage 2<br>photo registration"]
  D -->|"L"| E["Final map"]
  B -->|"u, v, Φ(r)"| E
  E --> F["Picture ISO<br>or DIS preset"]
```

---

## 1. The goal: one map from address to position

Data on a disc sits on one long spiral track. Every bit has an address $n$: its position along the track, counted in **channel bits**. If we know the spiral, we know where each address is.

disc-probe uses a constant-pitch spiral. Two numbers describe its shape:
- $u$ — how far from the centre the spiral starts;
- $v$ — how far the track moves outward per turn (the pitch $p$).

Both are measured in units of one channel-bit length $b$. The radius of address $n$ is

$$
r(n)=b\,S(n),\qquad S(n)=\sqrt{u^2+\frac{vn}{\pi}} \tag{1}
$$

and the accumulated angle along the track is

$$
\Theta(n)=\frac{2n}{S(n)+u}\quad[\text{rad}] . \tag{2}
$$

Equation (1) comes from a simple fact: when the track advances by one bit, it covers length $b$ along a circle of radius $r$, and the spiral grows by $p/2\pi$ per radian. Integrating gives (1); equation (2) is the same angle written in a numerically stable form.

One detail matters later. Angles depend only on $u$ and $v$. If you scale the start radius, the pitch and the bit length all by the same factor, every angle stays the same. So the true bit length $b$ cannot be measured from angles; disc-probe uses the nominal value. This does not affect alignment, only the drawing's size in millimetres: the size is off by the same fraction as the true bit length is off its nominal value. Without a per-batch tolerance for the bit length, that fraction has no stated bound.

---

## 2. Stage 1: measure angles with a stopwatch

**The idea.** In constant-angular-velocity mode the disc turns at a fixed rate. When the drive reads a sector, the command finishes when that sector passes the laser. So the **time** a read finishes, taken modulo one revolution, tells you the **angle** of that address.

disc-probe cannot see the laser. It sees the host-side timestamp when the drive reports the command finished. That is enough, as long as the extra delay is the same for every read.

**Measuring one angle.** The program reads a reference address $R$ and a target address $X$ alternately, many times. It estimates the spin period $T$ from the reference reads, removes slow drift, and converts each target completion time into a phase. For target $i$ the model is

$$
\phi_i \equiv \Theta(n_i)-\Theta(n_R)+c_t \pmod{2\pi} . \tag{3}
$$

$c_t$ is a free constant (the **timing intercept**). It absorbs anything shared by all targets, such as fixed command latency.

**The traps, and how they are handled.**

| Trap | What would go wrong | What disc-probe does |
|---|---|---|
| Cache | The drive answers from memory, not from the disc, so the time means nothing | Classifies reads as cached or physical; uses FUA, flush or eviction reads; drops reads that are too fast |
| Read-ahead | A nearby target was already pre-read | Detects replies that follow the host's pause instead of the spin, and stops |
| Wrong period | A peak at 2 or 3 turns looks like the period | Random waits, a frequency search that prefers the fundamental, separate inner/outer checks |
| Whole turns | A phase only says "where in the turn", not "how many turns" | A ladder: step outward in small safe jumps, predict each new angle first, accept only if the prediction is within a safe margin |
| Changing pitch | A real disc is not a perfect spiral | If residuals show structure, measure densely, fit a smooth correction $\Phi(r)$, and test it on radii it never saw |

By default the program reserves time for checks at new radii. If repeats or neighbouring points scatter more than expected, those checks help choose among curves of different smoothness. Checking the ladder first and probing only suspect bands is off by default. See [§4](algorithm.md#s4).

**What Stage 1 delivers.** The spiral $u, v$, an angle correction $\Phi(r)$ in degrees (if needed, and only if it passed its independent test), and an honest record of which radii were actually measured.

---

## 3. What Stage 1 cannot see

Here is the key point. Suppose every address is really $d$ channel bits further along than the model thinks. Shifting all addresses by $d$ turns out to be **exactly** the same as changing the start value $u$:

$$
u'=\sqrt{u^2-\frac{v\,d}{\pi}},\qquad \Theta(n-d;\,u)=\Theta(n;\,u')+\text{constant} . \tag{4}
$$

(You can check it: substitute $u'^2$ into equation (1), and the $d$ moves inside the square root.) Sign convention in the code: a positive $L$ (positive $d$) means the model is looked up at $n-d$, so $u'$ gets smaller.

So an address shift looks like "a slightly different spiral, slightly rotated". The timing fit happily absorbs it: $u$ moves a little and $c_t$ eats the rotation. **Timing data alone cannot tell the two apart.**

Such a shift is real. The fit uses the moment a read *completes*, not the position of the first byte. That moment depends on firmware, on where an error-correction block ends, and (for CD) on a fixed interleaving delay whose true origin is not measured. The burn path can matter too, which is why an accepted correction is later bound to the exact burner, path and mode. The program models what it can, but a constant leftover offset remains invisible to Stage 1.

The leftover matters for pictures. A constant shift $d$ along the track moves an outer feature and an inner feature by the same **length**, so the inner one turns by a larger **angle**. The picture looks twisted.

---

## 4. Stage 2: photograph a known pattern

**The idea.** Burn a **check disc** with a known pattern, using the Stage 1 map. Take a few photos of it. If the map's origin is off by a length $L$ along the track (millimetres), each feature at radius $r$ appears turned by about $L/r$. The photo also has its own arbitrary rotation $c_p$, because you can lay the disc down any way you like. So the angular displacement seen at radius $r$ is

$$
\tau(r)=c_p+\frac{L}{r} . \tag{5}
$$

**Why this separates cleanly.** $c_p$ is the same at every radius; $L/r$ is not. Fit $\tau$ against $1/r$ over a wide enough band of radii, and the slope is $L$. This is why a photo needs at least 15 mm of credible radial span. Camera tilt and off-centre placement leave other patterns (terms in $\cos\vartheta$, $\sin\vartheta$, $\cos2\vartheta$, $\sin2\vartheta$); the fit absorbs those separately.

**The steps, briefly.**
1. Find the disc: concentric-circle search, scale voting, outer ellipses → a camera mapping (homography).
2. Refine that mapping on the pattern's rings. Rings are circles, so they do not depend on rotation at all, and at this scale hardly on $L$ (an $L$ up to two ECC blocks moves the track radius by less than 1 µm).
3. Unroll the photo into a radius × angle image and remove lighting effects.
4. Search all candidate $L$ values with an FFT; refine with local votes; fit $L$ robustly.
5. Stress-test: drop each sector and each radial zone in turn; $L$ must barely move.
6. Combine photos: at least two good photos, with rotations at least 10° apart, must agree. Agreement means a unique largest group whose uncertainty intervals share a point, of size at least $\lceil 2N/3\rceil$.

The accepted $L$ is tied to the exact measurement run, drive, disc and burn path. It is not copied to another setup.

One $L$ may miss a bend that varies with radius. The reader can measure angles band by band, add the correction already on the target and subtract the $L/r$ the picture will apply separately. Select that curve explicitly. Blu-ray target $L$ is diagnostic only. See the [reference](algorithm.md#s5).

**Why the two stages fit together.** Stage 1 measures the spiral's *shape* very precisely but is blind to one number: a constant offset along the track (§3). Stage 2 measures exactly that number, because a photo sees where the marks really are. Each stage covers the other's blind spot.

---

## 5. Putting it together

Converting $L$ to an address shift gives $d=L/b$ (DVD) or $d = 588\,L/f_{\mathrm{CD}}$ with a fixed CD frame length (CD). Equation (4) turns $d$ into $u'$. For every byte, the writer then computes where it lands:

$$
\alpha=-\frac{2n}{S'+u'}+\frac{\pi}{180}\,\Phi(r),\qquad r=b\,S',\qquad S'=\sqrt{u'^2+\frac{vn}{\pi}} . \tag{6}
$$

$\alpha$ is the counter-clockwise angle seen from the data side; the minus sign is there because the track runs clockwise in that view. $\Phi$ is clipped to the radius range where it was validated. The program then looks up the picture at $(r\cos\alpha,\ r\sin\alpha)$, picks texture bytes for that pixel, and pre-scrambles them so that the drive's own scrambling produces the intended pattern.

The same map can instead be fitted into a DiscImageStudio preset (a cubic-pitch model). That conversion is refused if it misses the map by more than 5° anywhere it is checked.

Native images can use accepted DVD or CD photo offsets. Preset export can use automatic offsets for CD. For DVD it uses only an explicitly saved manual offset.

---

## 6. What the method does not promise

- **Uncertainties are conditional.** The fit's covariance and the phase SEM describe random scatter under the model. They do not cover model error, a wrong whole-turn count or behaviour between sampled radii.
- **Measured means measured.** Radii that were never sampled are interpolated under a smoothness assumption, and the output says so.
- **$L$ belongs to one setup.** The software records which drive, disc and burn path it came from; transfer to other setups is not established.
- **Checks are on bytes, not optics.** By default a sample of the written ISO's sectors is checked byte by byte (the whole-file SHA-256 only identifies the file). How the burned picture looks is not predicted.
- **No hardware tests were run for this documentation.** All checks are algebraic or source-level ([self-checks](appendix/self-checks.md)).

---

## 7. Where to read more

| If you want… | Read |
|---|---|
| Exact formulas, thresholds and code references | [algorithm reference](algorithm.md) |
| Every parameter and its default | [appendix A — parameters](appendix/parameters.md) |
| What each output file contains | [appendix B — output fields](appendix/output-fields.md) |
| Known mismatches and open questions | [appendix C — discrepancies](appendix/discrepancies.md) |
| How the formulas were checked | [appendix D — self-checks](appendix/self-checks.md) |
