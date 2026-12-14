---
version: alpha
name: disc-probe
description: "Optical disc geometry measurement and disc-face imaging interface (night-first isometric workbench)"
colors:
  primary: "#0a1114"
  surface: "#0a1114"
  surface-container: "#121a1e"
  on-surface: "#eef0ee"
  on-surface-muted: "#a6b0b3"
  on-surface-subtle: "#7b868a"
  outline: "#202d33"
  accent: "#e0ab5c"
  lit-sheet: "#ece6d8"
  lit-ink: "#22231f"
  lit-ink-muted: "#55554c"
  lit-copper: "#8f5628"
  paper-ground: "#ebe7e0"
  paper-surface-container: "#e4dfd7"
  paper-ink: "#1d1b18"
  paper-ink-muted: "#5d5850"
  disc-dvd-accent: "#a79aff"
  disc-cd-accent: "#6cc6dc"
  disc-bd-accent: "#ecca86"
  error: "#e0ab5c"
typography:
  headline-display:
    fontFamily: "Archivo Title, Disc Title SC, Disc Title Latin Fallback, Disc Title SC Fallback, Microsoft YaHei UI, PingFang SC, system-ui, sans-serif"
    fontSize: 32px
    fontWeight: 800
    lineHeight: 1.15
    letterSpacing: 0.02em
    fontVariation: '"wdth" 120'
  headline-lg:
    fontFamily: "Archivo Title, Disc Title SC, Disc Title Latin Fallback, Disc Title SC Fallback, Microsoft YaHei UI, PingFang SC, system-ui, sans-serif"
    fontSize: 24px
    fontWeight: 800
    lineHeight: 1.2
    fontVariation: '"wdth" 118'
  headline-md:
    fontFamily: "Archivo Title, Disc Title SC, Disc Title Latin Fallback, Disc Title SC Fallback, Microsoft YaHei UI, PingFang SC, system-ui, sans-serif"
    fontSize: 20px
    fontWeight: 700
    lineHeight: 1.25
    fontVariation: '"wdth" 112'
  numeral-display:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: 36px
    fontWeight: 300
    lineHeight: 1.1
    fontFeature: '"tnum" 1'
  body-md:
    fontFamily: "Archivo, system-ui, Microsoft YaHei UI, PingFang SC, sans-serif"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.55
  body-sm:
    fontFamily: "Archivo, system-ui, Microsoft YaHei UI, PingFang SC, sans-serif"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.5
  label-md:
    fontFamily: "Archivo, system-ui, Microsoft YaHei UI, PingFang SC, sans-serif"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 1.3
    fontFeature: '"tnum" 1'
  data-mono:
    fontFamily: "ui-monospace, Cascadia Mono, Consolas, monospace"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: '"tnum" 1'
  terminal-mono:
    fontFamily: "Cascadia Mono, Consolas, ui-monospace, monospace"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 1.45
rounded:
  target: 2px
  mark: 2px
  control: 4px
  float: 8px
  full: 9999px
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  edge-min: 20px
  edge-max: 56px
  row: 52px
  touch-min: 44px
components:
  # Design targets, not the live footer Next: footer.css paints #next with
  # --ink fill / --paper text at the 52px row height and 4px control radius.
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.primary}"
    typography: "{typography.label-md}"
    rounded: "{rounded.target}"
    padding: 12px
    height: 44px
  button-primary-paper:
    backgroundColor: "{colors.lit-copper}"
    textColor: "{colors.paper-ground}"
    typography: "{typography.label-md}"
    rounded: "{rounded.target}"
    padding: 12px
    height: 44px
  button-secondary:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.label-md}"
    rounded: "{rounded.control}"
    padding: 12px
    height: 44px
  input-field:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.body-md}"
    rounded: "{rounded.control}"
    padding: 10px
    height: 44px
  input-field-paper:
    backgroundColor: "{colors.paper-surface-container}"
    textColor: "{colors.paper-ink}"
    typography: "{typography.body-md}"
    rounded: "{rounded.control}"
    padding: 10px
    height: 44px
  lit-sheet-form:
    backgroundColor: "{colors.lit-sheet}"
    textColor: "{colors.lit-ink}"
    typography: "{typography.body-md}"
    rounded: "{rounded.target}"
    padding: 24px
  lit-sheet-caption:
    backgroundColor: "{colors.lit-sheet}"
    textColor: "{colors.lit-ink-muted}"
    typography: "{typography.body-sm}"
  lit-sheet-action:
    backgroundColor: "{colors.lit-sheet}"
    textColor: "{colors.lit-copper}"
    typography: "{typography.label-md}"
  floating-panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.float}"
    padding: 16px
  caption-muted:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface-muted}"
    typography: "{typography.body-sm}"
  hint-subtle:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.body-sm}"
  paper-caption:
    backgroundColor: "{colors.paper-ground}"
    textColor: "{colors.paper-ink-muted}"
    typography: "{typography.body-sm}"
  slide-confirm-track:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.label-md}"
    rounded: "{rounded.control}"
    height: 56px
  progress-disc-dvd:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.disc-dvd-accent}"
    typography: "{typography.data-mono}"
  progress-disc-cd:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.disc-cd-accent}"
    typography: "{typography.data-mono}"
  progress-disc-bd:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.disc-bd-accent}"
    typography: "{typography.data-mono}"
  icon-svg:
    size: 24px
---

# Design System: disc-probe

## Overview

One desk, one lamp, and **only the disc has color** (一张桌子，一盏灯，桌上只有盘片带有彩色). `disc-probe` turns an ordinary optical drive into a metrology instrument and renders pictures directly onto the optical data surface of DVD, CD, and Blu-ray media. Its interface behaves like a clear architectural service manual: users immediately find what action moves the workflow forward, while style lives in material honesty, condensed-to-extended `Archivo` typography, fixed corner anchors, and a handful of signature hardware cues.

This document consolidates the visual rules of [STYLE.md](STYLE.md) (which remains the cross-project personal style card and is kept intact) together with the live tokens in `discprobe/web/home/index.html`, `discprobe/web/home/kit/style-tokens.css`, `discprobe/web/fonts/titles.css`, `discprobe/web/home/kit/kit.css`, and `discprobe/web/brand/README.md` into the machine-readable Google `design.md` specification.

### Five Invariant Rules (五条不变规则)

1. **Only the protagonist has color (只有主角有颜色).** Color belongs strictly to the optical disc protagonist (physical diffraction hues matching the TUI media palette: DVD purple-rose, CD cyan-green, BD bronze-gold). Everything else is surface ground, ink, rule, or action copper.
2. **One projection angle (一个投影角).** Scene artwork uses a unified 30° isometric floor plane (`matrix(0.866, 0.5, -0.866, 0.5, 0, 0)`), matching flat labels and floor graphics without mixing camera perspectives.
3. **One light source (一个光向).** A single lamp in the upper-right casts crisp lower-left shadows at a `40 : 22` horizontal-to-vertical ratio (`-40` left, `+22` down in CSS screen coordinates).
4. **Two-tone cel linework (线稿，两档明暗).** Hardware geometry is stroked with clean `1.4px–1.6px` round-cap outlines and flat two-tone shading (lit face vs. shadow face), with no painterly softness or decorative textures.
5. **Wide heavy uppercase display titles (Archivo 宽体粗大写).** Short headlines, wordmarks, object labels, and media codes use wide heavy styling (weight `700–800`, stretch `118%–125%`); oversized numerals use light weight `300` with tabular figures; monospace is reserved strictly for data.

### Night-First Dual Faces & Rendering Tiers

- **Night (`#0a1114`) is the primary face (夜是主面):** Deep cyan-tinted near-black (`195°` hue, low lightness) with warm off-white ink (`#eef0ee`) and lamp-lit paper forms (`#ece6d8` under the desk lamp). Screenshots and default application icons use the Night face; the README banner is a light/dark `<picture>` pair (`docs/showcase/banner_light.png` and `banner_dark.png`) that follows the reader's colour scheme.
- **Paper (`#ebe7e0`) is the daytime secondary face (纸是白天副面):** Warm architectural paper ground with near-black ink (`#1d1b18`). Users may follow OS preference or toggle via the header theme button or lobby floor lamp.
- **Three rendering tiers sharing one state machine (the first two are implemented; WebGL is planned):**
  1. **Tool UI (implemented):** Clean HTML/CSS fallback requiring zero raster artwork (bundled with minimal core distributions).
  2. **2.5D Baked Isometric Layers (implemented):** Pre-rendered Blender cel-shaded cutouts sorted in JSON (`lobby/lobby.json`, `newplan/newplan.json`) with live CSS transforms, glass shadows, labels, progress strips, and simulated disc previews layered in DOM/SVG/Canvas.
  3. **Realtime WebGL (planned, not in the current repository):** Optional real-time 3D scene obeying the identical camera angle, lamp vector, and material roles.

## Colors

All colors flow from CSS custom properties on `:root` (`Paper` light face) and `:root[data-theme="dark"]` (`Night` dark face). Never hardcode hex values in component scripts or secondary stylesheets. Every foreground/surface pair must satisfy WCAG AA contrast (`>= 4.5:1` for normal text).

### Core Palettes (夜间主面与白天纸面)

| Role | Night Primary (`dark`) | Paper Secondary (`light`) | Usage |
|---|---|---|---|
| Desk Ground (`--paper`) | `#0a1114` | `#ebe7e0` | Viewport background, base canvas |
| Recessed Surface (`--paper-2`) | `#121a1e` | `#e4dfd7` | Inputs, tracks, recessed wells |
| Primary Ink (`--ink`) | `#eef0ee` | `#1d1b18` | Headlines, body text, completed checkmarks |
| Secondary Ink (`--ink-2`) | `#a6b0b3` | `#5d5850` | Labels, metadata, captions |
| Subtle Ink (`--ink-3`) | `#7b868a` | `#8a847a` | Disabled hints, hairlines, tertiary labels |
| Hairline Rule (`--rule`) | `#202d33` | `#cfc9bf` | Structural dividers and hairline borders |
| Strong Rule (`--rule-strong`) | `#3a4a51` | `#a9a297` | Active dividers, scrollbars |
| Action Copper (`--copper`) | `#e0ab5c` | `#a8693c` | Sole UI accent for action, focus, alerts |
| Text Selection (`::selection`) | `#303e44` | `#d6cfc3` | Native text highlight |

### Lit Sheet Under the Night Lamp (夜色灯下纸张)

In Night mode, desk forms physically illuminated by the overhead lamp render bright so ink retains daytime clarity without creating muddy olive midtones:

- `--lit-paper`: `#ece6d8` (lit paper background)
- `--lit-ink`: `#22231f` (primary ink on lit paper)
- `--lit-ink-2`: `#55554c` (secondary labels on lit paper)
- `--lit-ink-3`: `#7b796d` (subtle hints on lit paper)
- `--lit-copper`: `#8f5628` (darkened action copper maintaining AA contrast on `#ece6d8`)

### Paper Lobby Contrast & Optical Drive Focus

In Paper (light) mode (`:root[data-theme="light"]` in `discprobe/web/home/lobby.css`), the lobby artwork renders lighter monitor glass (`screen_paper.webp` / `screen_on_paper.webp`) and a darker optical drive enclosure (`newplan_paper.webp`) so the optical drive reads as the desk's primary visual anchor:

- **Monitor Screen Label (`.lb-label[data-target="screen"]`):** Uses lighter monitor glass ink `color-mix(in srgb, var(--ink-2) 84%, var(--ink))` rather than bright off-white, preserving legibility against the lighter glass reflection.
- **Optical Drive Label (`.lb-label[data-target="newplan"]`):** Uses light paper-tinted ink `color-mix(in srgb, var(--paper) 60%, white)` over the darkened drive chassis.

### Semantic Status & Protagonist Media Gradients

- **No Traffic-Light Green/Red Status (`STYLE.md` & `index.html`):** Completed states use primary ink plus a checkmark (`--good: var(--ink)`); states requiring human intervention or reporting an error use copper accent (`--warn: var(--copper)`, bold weight + explanatory picture); unknown states use neutral grey (`#a6b0b3` night / `#6f6a62` paper) paired with explicit next-step guidance.
- **Named Rule — Action-Only Accent (强调色只给动作):** Copper/amber (`--copper`) appears only on interactive actions, focus/hover feedback, and attention/error markers; the solid primary footer `Next` is `--ink` fill with `--paper` text, not copper. Resting chrome stays neutral. In Paper mode, `#a8693c` is used for non-text borders, icons, and outlines (`3.59:1` non-text UI contrast on `#ebe7e0`); solid copper fills or copper text on light paper/lit sheets use `--lit-copper` (`#8f5628`). That pair measures `4.83:1` on `--paper` (`#ebe7e0`) and `4.78:1` on `--lit-sheet` (`#ece6d8`). Keeping every normal-text pair at or above the WCAG AA `4.5:1` threshold is a merge requirement, not an aspiration.
- **Named Rule — Rainbow-on-Disc Only (彩虹只在盘上):** Full diffraction gradients appear **only** on active disc read/burn progress bars (mapping hue to laser head radius, matching TUI `ui._rainbow`) and simulated disc previews—never on buttons, panels, headings, or containers:
  - **DVD (`--dvd`):** Paper `linear-gradient(90deg, #7262c6, #8d58b7, #a150a1, #b04985, #ba4765)`; Night `linear-gradient(90deg, #a79aff, #c58ff3, #dc86db, #ee81bc, #f87f9a)` (and vertical `180deg` for `--dvd-disc`).
  - **CD (`--cd`):** Paper `linear-gradient(90deg, #2f7f95, #2f9396, #3c9f88, #57a874)`; Night `linear-gradient(90deg, #6cc6dc, #6fd3cf, #82dbb7, #a3e29b)`.
  - **BD (`--bd`):** Paper `linear-gradient(90deg, #8a5a2e, #a8693c, #bf8448, #c99a52)`; Night `linear-gradient(90deg, #c98b4f, #d9a75c, #e4bb72, #ecca86)`.
- **Named Rule — Wordmark-Only Gradient (渐变字只给字标):** Gradient fill is forbidden everywhere in the UI except the `DISC-PROBE` hero wordmark. There the gradient fills the disc-shaped bowl inside the `D`, and that bowl rotates on hover; the stem and the remaining letters stay flat ink.

## Typography

All fonts are bundled locally inside `discprobe/web/fonts/`—external font CDNs are strictly forbidden so offline/portable packages render identically everywhere.

- **Latin & Numerals (`Archivo` Variable Font):** `Archivo-VF-latin.woff2` (`font-weight: 100 900`, `font-stretch: 62% 125%`).
- **Shared Font Tokens (`discprobe/web/home/kit/style-tokens.css`):** Centralizes `--font-body` (`"Archivo", system-ui, "Microsoft YaHei UI", "PingFang SC", sans-serif`), `--font-data` (`ui-monospace, "Cascadia Mono", Consolas, monospace`), and `--font-terminal` (`"Cascadia Mono", Consolas, ui-monospace, monospace`) for secondary pages (such as `learn/page.css` and `.term-screen` in `terminal.css` at `15px / 1.45`).
- **Lobby Rug Greeting (`LobbyHand` Subset):** `discprobe/web/home/lobby.css` pairs `SmileySans-Oblique.woff2` with a `2.8 KB` subset `SmileySans-Oblique-greeting.woff2` scoped by `unicode-range` (`U+0020`, English uppercase weekday letters `A, D-F, H-I, M-P, R-U, W, Y`, and Chinese glyphs `一三二五六周四快愉日` for `lobby-weekday.js` greetings `HAPPY <WEEKDAY>` / `周X愉快`), used solely on `.lb-rug-greeting`.
- **Calibrated Display Stack (`discprobe/web/fonts/titles.css`):** Generated by `tools/align_title_fonts.py`, aligning x-height and line metrics across platforms:
  `--font-title: "Archivo Title", "Disc Title SC", "Disc Title Latin Fallback", "Disc Title SC Fallback", "Microsoft YaHei UI", "PingFang SC", system-ui, sans-serif`
  - `Disc Title SC` bundles `SourceHanSansSC-Heavy-subset.woff2` (`weight: 900`, `size-adjust: 96.869245%`, `ascent-override: 90.637643%`, `descent-override: 21.678707%`, `line-gap-override: 0%`) strictly for short Chinese titles; unsupported custom project names fall back cleanly to system sans-serif.
  - Latin fallback (`Arial Black`) calibrates advance width across stretch stops `62%` through `125%`.
- **Hierarchy by Weight & Width, Never Color:**
  - **Extended Bold Titles (`weight 700–800`, `width 110%–125%`):** Wordmarks, page display headings, hardware surface labels, disc titles, media codes (`DVD-R`), uppercase short headings (`118%–125%` per `STYLE.md`).
  - **Oversized Numerals (`weight 300`, `tnum`):** Large radial/sector/time readouts.
  - **Body & Labels (`weight 400`, `16px`, `line-height: 1.55`):** Normal width (`100%`), scaling cleanly across desktop and narrow viewports; never below `16px` for core body copy (`--font: "Archivo", system-ui, "Microsoft YaHei UI", "PingFang SC", sans-serif`).
  - **Named Rule — Mono-Is-Data (等宽只给数据):** `--mono` (`ui-monospace, 'Cascadia Mono', Consolas, monospace`) is used solely for measured values, CLI commands, file paths, and log streams—never decoratively to appear "technical". Tabular numerals (`font-variant-numeric: tabular-nums`) apply to all status strips and device counters.

## Layout

### Fixed Four-Corner Frame (固定四角规则)

Every desktop view shares an unmoving perimeter frame (`--edge: clamp(20px, 3.2vw, 56px)`, `--row: 52px`, `--foot: calc(var(--edge) + var(--row))`):

- **Top Header Row (`52px` high, `--edge` inset):** Back navigation + collapsed wordmark (`DP <version>`) at top-left; global utilities (Library, Language, Theme, Settings) at top-right along one horizontal centerline. On the Library page, the wordmark sits mathematically centered in the viewport rather than between left/right button clusters.
- **Bottom Footer Row (`52px` high, `--edge` inset):** Drive readout + live task progress strip/log toggle at bottom-left; primary **`Next`** action permanently anchored at bottom-right along the same centerline. Bottom paper-gradient scrim keeps scrolling content legible behind it without adding an opaque divider bar.
- **Immovable Anchors:** Label text inside `Next` updates dynamically (`Next: Choose picture` -> `Start timing` -> `Burn`), while its corner coordinates and footprint never shift when status, errors, or background jobs appear or clear. Page transitions follow directionality (`Next` advances right/up-right/down-right; `Back` returns left).
- **Content Stage & Modes (`data-mode`):** Active workspace sits between `--edge + --row + 16px` (top) and `--foot + 16px` (bottom). The lobby is the resting `data-home="lobby"` state with `data-mode=""`; workspace screens set discrete `data-mode` values (`newplan`, `cal`, `design`, `preview`, `burn`), with calibration in the `cal` mode acting as an interruptible detour that returns smoothly to the caller's step. `presets`, `pastworks`, `afterburn`, and `faxnews` are secondary page modes.
- **Lobby vs. Split Form Pages:** Lobby scales the isometric desk proportionally with greeting + recent work tucked into the upper-left negative space and perspective-mapped labels glued to physical objects. Task pages place the hero hardware view left and a tall grounded sheet on the right aligned cleanly to `--edge`.
- **Single-Column Phone Layout:** Mobile photo-capture pages collapse strictly into a single thumb-reachable vertical stack.

## Elevation & Depth

`disc-probe` models depth through **a glass UI pane hovering just above an isometric desk**, governed strictly by the real scene lamp geometry in `index.html`:

- **Single Upper-Right Lamp Geometry:**
  - Normalized projection vector matches Blender scene camera calcs (`-40 : +22` screen ratio, parameterized by live pixel-to-mm scale `--mm`, baseline `2.4px`).
  - `--glass-desk`: `calc(-44 * var(--mm)) calc(24 * var(--mm)) calc(10 * var(--mm)) var(--glass-ink)` (glass pane height ~78 mm above the bare desk).
  - `--glass-drive`: `calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(2.4 * var(--mm)) var(--glass-ink)` (short crisp shadow when hovering right above the optical drive at 71.3 mm).
  - Scene items resting directly on the desk use short tight contact shadows (`--paper-desk`, `--envelope-desk-drop`), while words printed onto objects cast **no shadow**.
- **Shared Secondary Surface Shadows (`discprobe/web/home/kit/style-tokens.css`):**
  - `--shadow-sheet`: `-14px 18px 40px rgb(40 30 15 / .16)` in Paper mode and `-14px 18px 40px rgb(0 0 0 / .4)` in Dark mode (`:root[data-theme="dark"]`), grounding secondary paper sheets such as `.fx-paper` and `.fx-notice` in `faxnews.css`.
  - `--shadow-terminal`: `0 24px 60px rgba(0, 0, 0, .35), 0 0 0 1px rgba(255, 255, 255, .06) inset`, framing `.term-bezel` in `terminal.css` with a subtle inner bezel catchlight.
- **Corner Weight Rule (角落配重规则):** All four corner items carry explicit visual boundaries. Top/bottom secondary controls sit softly anchored; the bottom-right `Next` action may weigh at most one elevation tier heavier than neighboring corners. Bottom-left drive status uses a hairline border with zero drop shadow so it never competes with `Next`.
- **Surface Stacking Discipline:** Hierarchy uses two tonal layers (`--paper` vs `--paper-2`) plus hairlines (`--rule`). Floating overlays use **either** a border **or** a directional lamp shadow—never both at once—and **no frosted glass (`backdrop-filter: blur`)** or radial glow effects. Night shadows (`rgb(10 17 20 / .85)`) are paired with an inset top-right lamp catchlight (`--glass-edge: inset -1px 1px 0 rgb(255 255 255 / .1)`).

## Shapes

- **Signature Architectural Crispness (`STYLE.md` Target `2px` vs. Primary Shell `4px`/`8px`):**
  - `STYLE.md` defines **`2px` (`rounded.target`)** as the canonical cut-paper corner radius across controls and surfaces (`14%` reserved solely for square app launcher icons), giving crisp engineered sheet edges rather than pill-like softness.
  - **Shared Secondary Token (`--radius: 2px` in `discprobe/web/home/kit/style-tokens.css`):** Imported via `kit/kit.css` and `learn/page.css` and applied across secondary views (`terminal.css`, `faxnews.css`, `pastworks.css`, `photocal.css`, `presetio.css`, `shelf.css`, `guide.css`, `burn-stop.css`, `curve-edit.css`, `learn/page.css`).
  - **Primary Shell Tiers (`index.html` / `footer.css` / `design.css`):** Retains `4px` (`control`) for primary buttons, form fields, slide-confirm tracks, and label hover frames; `8px` (`float`) for floating panels (editor floating bar `.fbar`, options bar `.ed-options`, toast alerts, tooltips); and `2px` (`mark`) for embedded micro-elements (switch thumbs, slider handles, thumbnails).
  - Do not mix zero-radius hairline boxes (which resemble newsprint columns) or ad-hoc intermediate radii within the same elevation tier.
- **Physical & Circular Exceptions:**
  - **Faxnews Key Overlay (`6px` in `faxnews.css`):** `.fx-key` intentionally uses `border-radius: 6px` (and `.fx-key.start.down` uses `50%`) because the pressed-key highlight sits directly over the photographed fax keys and matches their physical molded corner rather than the UI `--radius` token.
  - **Circular Discs & Dots:** Pure `9999px` circles are reserved strictly for optical discs and status indicator dots. Media type + format selection forms two concentric semicircular arcs hung along the upper paper edge.
- **Iconography Geometry:** Single unified SVG set sized at `24px` (`16px`/`20px` inside dense inline controls) with consistent `1.4px–1.6px` stroke weight (`kit-icon` uses `1.5px`, `round` caps and joins, secondary details at `0.75px` and `0.4` opacity).

## Components

Every interactive control must render all seven explicit interaction states: **default**, **hover**, **focus-visible** (`2px` ink outline at `3px` offset, or `1.5px` in compact strips), **active/pressed**, **disabled** (`opacity: 0.45`, default cursor), **loading**, and **error** (bold copper + diagnostic picture).

- **Action Buttons & Editor Control Hierarchy:** Labels always follow **Verb + Object** (`Write ISO`, `Erase disc`, `Measure drive`). Exactly one solid high-priority primary `Next` CTA (`#next` in `footer.css`, `52px` `--row` height, solid `--ink` fill on `--paper` with `--footer-lift` shadow) dominates per screen. Other action buttons keep a `44px+` hit height. Inside the editor workspace (`.ws:not(.pv)` in `design.css`), selectable controls yield visual weight to `Next`: segmented controls (`.seg button[aria-pressed="true"]`) use an outline/bottom-rule treatment (`border-bottom: 1.5px solid var(--ink-2)` on `--paper-2` with `--ink` text, and `color-mix(in srgb, var(--ink) 12%, var(--paper))` on hover) instead of solid `--ink` fill, while toolbar tools (`.tb`), layer items (`.lay`), and rig cards (`.ed-rig-opt`) mark active selection via `--copper` or `--ink` borders on `--paper-2`. In `editor-controls.mjs`, the colour preview CTA precedes its conditional help text and keeps introductory accordions collapsed below so colour controls remain immediately in view.
- **Hold / Slide Destructive Burn Confirmation (`kit-slide` & Press-Hold):** Physical disc erase/write actions require deliberate human confirmation—either pressing and holding for one second as the signature rainbow arc fills around the disc button contour, or sliding the confirm knob along a `56px`-high track (`44px` knob, `--over` spring overshoot)—always summarizing the target disc, sector count, and write speed before execution.
- **Status Event Strip (`kit-status`):** Compact `12px+ × 44px` vertical tick bars (`4px` indicator bars) marking `ok` (`--ink`), `needs` (`--copper`), and `unknown` (`0.25` opacity). Hover/focus opens an `overflow-wrap: anywhere` tooltip anchored cleanly above the strip without shifting layout.
- **Optical Drive Selector (`kit-devices`):** Hairline-separated rows (`14px` vertical padding, `12px` icon gap) listing drive model, loaded media metadata, and bold `--copper` diagnostic messages when access is blocked or drive state is inconsistent.
- **Lit-Sheet Forms & Inputs:** Form fields sit flush on the paper/lit-sheet surface without stacked cards-inside-cards, maintaining `>= 44px` hit height and clear plain-language copy where every line answers *"what will the user do differently after reading this?"*—tucking advanced technical flags inside expandable **Details**.

## Do's and Don'ts

### Do

- Do isolate color exclusively to the optical disc protagonist and use copper (`--copper`) strictly for interactive actions, focus, and required interventions.
- Do style native browser affordances (`::selection`, scrollbars, carets, `:focus-visible`) to match both Night and Paper themes.
- Do keep bottom-right `Next` and top-left `Back` pixel-locked across steps and async task updates.
- Do interrogate the drive automatically for disc profile, writability, sector capacity, and MID before asking the user—suggest project names cleanly with `Tab` completion.
- Do collapse or omit technical telemetry unless inside an expandable Details drawer or mono data readout.

### Don't

- Don't place eyebrow/kicker micro-labels above headings, or stack equal-sized "icon + title + blurb" bento cards inside content sheets.
- Don't apply purple/pink DVD diffraction gradients to buttons, backgrounds, headings, or containers; reserve them strictly for DVD disc progress and previews.
- Don't use traffic-light green/red for status badges—report completion with ink + tick, and attention/failure with bold copper + visual evidence.
- Don't use Unicode symbols or emojis as UI icons; use unified single-weight SVGs (`kit-icon`).
- Don't rely on hidden gestures (double-click burn confirmations, undocumented wheel shortcuts) or interruptive modal dialogs for non-blocking notices.
- Don't replay intro choreography on repeat visits, and don't add frosted-glass blur (`backdrop-filter`) over baked layers.

## Brand & Wordmark

Brand vector assets live in [discprobe/web/brand/](discprobe/web/brand/README.md) (`24` committed static SVGs generated by `build_marks.py`; `tools/export_brand_icons.py` reads those committed SVGs and renders PNG/ICO deterministically with Edge and Pillow):

- **Family Marks:** Shared visual grammar across **Disc Probe** (DVD purple-rose), **Disc Lab** (CD cyan-green), and **Disc Neo** (BD gold-copper), constructed from one vertical ink stroke holding an upright colored disc.
- **Asset Variants (`{paper,ink}`, Night `ink` default):**
  - `icon`: Application icon with framed ground background (`32px` and above; `14%` corner radius).
  - `icon-small`: Simplified low-detail vector **mandatory below `32px`** (e.g. `16px` / `24px` favicons).
  - `mark`: Borderless compact monogram (`DP`) pinned beside the semantic core version outside the lobby.
  - `wordmark`: Expanded `DISC-PROBE` hero mark on wide headers and docs (the disc inside the `D` rotates gently on pointer hover and stays static elsewhere).

## Isometric Art & Lighting

- **Unified 30° Floor Projections (`STYLE.md`):**
  - Floor plane: `matrix(0.866, 0.5, -0.866, 0.5, 0, 0)`
  - Floor text plane: `matrix(0.866, -0.5, 0.866, 0.5, 0, 0)`
- **Honest Hardware Mirroring:** In a live session, scene animations never fabricate tray state—the rendered optical drive tray slides open **only** when the physical drive tray is ejected or manually opened by the user. The `?mock` / `?demo=N` backend is explicitly simulated and may open the same animated tray from mock state; simulated readings, timers, and jobs are limited to those query flags.
- **Layer Memory Budget:** Orthographic scenes (lobby, burn) and top-down views (newplan) bake lighting, AO, and desk shadows once per theme; each interactive prop crops tightly to its JSON bounding mask while only the desk plate spans full canvas.
- **Reusable 3D Model Library Standards (`STYLE.md`):**
  - Real millimeter units, origin at object bottom-center, consistent front orientation.
  - Faces assigned semantic material roles (`chassis`, `side`, `metal`, `paper`), never baked colors, so Night/Paper re-renders swap palettes centrally.
  - Clean hard-edged planar geometry (checked by script; photo-generated meshes serve only as proportions reference).
  - Articulated sub-parts (trays, lids) separated with documented stroke/travel distance, provenance license, and bilingual thumbnail catalog card.

## Motion & Interaction

- **Duration & Curves:**
  - Micro/state transitions: `150ms–260ms` using `--ease: cubic-bezier(.2, .8, .2, 1)`; symmetric enter/exit `--io: cubic-bezier(.65, 0, .35, 1)`.
  - Spring settle overshoot on lifted objects and slide-confirm knobs: `--over: cubic-bezier(.34, 1.45, .55, 1)` (`8px` hover lift on clickable desk objects).
  - Interruptible scene camera transitions: `300ms–650ms` (with explicit user-requested slow tactile timing on envelope insertion: `1000ms` slip-in + `600ms` exit).
  - Numeric/status text updates (`kit-flip`) roll vertically per glyph cell clipped cleanly (`clip-path: inset(0)`).
- **Lobby Parallax Exception:** Subtle damped pointer camera drift (`<= 7px` depth-scaled in `lobby.js` `DRIFT`) provides quiet desk tactility without signaling state; automatically disabled on touch devices.
- **Reduced Motion & First-Run Discipline:** Respects OS `prefers-reduced-motion: reduce` and local `dp-motion="off"` storage setting (`:root[data-motion="off"] { --t: 0ms; }`), plus `.idle` animation pausing when backgrounded. Opening choreography plays on first launch only.

## Migration & Alignment Notes

Several intentional transitions connect [STYLE.md](STYLE.md) to the live assets on `dev/1.0.0`:

1. **Unified `#0a1114` Night Ground:** `STYLE.md` (v1.0, 2026-11-14) replaced three legacy dark grounds (`#0e1317`, `#121211`, and `#161d1c` olive-teal) with Night B deep teal (`#0a1114`) + bright lamp-lit sheets (`#ece6d8`). CSS tokens in `index.html` already use `#0a1114`; legacy night baked PNG layers painted for `#161d1c` remain tracked for progressive Blender re-export.
2. **2px Target Corner Radius & Shared Token Layer (`style-tokens.css`):** `discprobe/web/home/kit/style-tokens.css` centralizes `--radius: 2px`, `--font-body`, `--font-data`, `--font-terminal`, `--shadow-sheet`, and `--shadow-terminal` across secondary pages (`kit.css`, `learn/page.css`, `terminal.css`, `faxnews.css`, `pastworks.css`, `photocal.css`, `presetio.css`, `shelf.css`, `guide.css`, `burn-stop.css`, `curve-edit.css`). Primary shell views (`footer.css`, `design.css`) retain `4px`/`8px` where component layouts depend on them, and `faxnews.css` `.fx-key` (`6px`) remains an intentional hardware-matched exception.
3. **Cross-Reference Governance:** Visual changes follow [STYLE.md](STYLE.md) for brand invariants, this `DESIGN.md` for machine-readable tokens and web layout rules, and [AGENTS.md](AGENTS.md) for pre-edit workflow checks.
