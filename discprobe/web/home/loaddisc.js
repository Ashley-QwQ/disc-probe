// The disc goes into the drive (about one second), seen straight down with the camera on the disc: it lies on the
// desk in front of the open tray, rises (it grows a little, its shadow slides away and softens), the desk and
// everything on it slide down until the tray is under it, it settles, the tray carries it into the drive under the
// see-through shell. The lamp's warm pool stays on the drive; the shadows fall lower left, as everywhere.
// The last frame is the calibration stage (caltop/), on the same pixel grid, so the stage takes over without a seam.
//
//   import * as load from "./loaddisc.js";
//   await load.play(anchor)        anchor: the element whose box is the stage picture (caltop grid), e.g. .cs-art
//   load.desk(on, anchor)          the desk under the stage: grain, pool, the three objects (stays after play)
//   await load.slide(dir, anchor)  the last frame (one baked picture + pool + grain) slides out: "left" | "right" | "up" | "down"
//   await load.slide(dir, anchor, true)   ... or slides in from that side
// Sprites and placement: caltop/anim/anim.json (caltop/compose_anim.py). Motion off (the page's setting): straight to the last frame.

const BASE = new URL("./caltop/anim/", import.meta.url);
const STAGE = new URL("./caltop/", import.meta.url);
const T = { lift: [0, 300], travel: [140, 650], settle: [520, 760], close: [760, 1080], end: 1080 };
const DRIVE = ["trayshadow", "shadowbody", "under", "tray", "dshadow", "disc", "overbody", "overclamp", "lid"];
let meta = null, root = null, world = null, grain = null, lamp = null, els = {}, running = null, playing = false;
let playId = 0, lastMs = T.end;
let artMode = "desk", artObserver, slideAnimation;

const ease = { out: (x) => 1 - (1 - x) ** 3, in: (x) => x * x, inOut: (x) => (x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2) };
const span = (ms, [a, b]) => Math.max(0, Math.min(1, (ms - a) / (b - a)));
const theme = () => (document.documentElement.dataset.theme === "dark" ? "dark" : "paper");
// the page's own motion setting (index.html: Settings, else the system's, ?motion forces it on)
const reduced = () => document.documentElement.dataset.motion === "off" ||
  (!document.documentElement.dataset.motion && matchMedia("(prefers-reduced-motion: reduce)").matches);

async function ready() {
  if (!meta) meta = await fetch(new URL("anim.json", BASE)).then((r) => r.json());
}

function sprite(name, cls = "", file = name, base = BASE) {
  const b = meta.sprites[name]?.box || [0, 0, ...meta.image_size];
  const img = document.createElement("img");
  img.alt = ""; img.draggable = false; img.className = cls;
  img.dataset.file = file; img.dataset.base = base.href;
  Object.assign(img.style, { left: `${b[0]}px`, top: `${b[1]}px`, width: `${b[2] - b[0]}px`, height: `${b[3] - b[1]}px` });
  return img;
}
function group(cls, kids) {
  const g = document.createElement("div");
  g.className = "ld-g " + cls;
  g.append(...kids);
  return g;
}

function build() {
  const st = document.createElement("style");
  st.textContent = `
  .ld { position: fixed; inset: 0; z-index: -1; overflow: hidden; pointer-events: none; contain: strict; background: ${meta.desk_far.paper}; }
  :root[data-theme="dark"] .ld { background: ${meta.desk_far.dark}; }
  .ld[hidden] { display: none; }
  .ld-grain { position: absolute; left: -10%; right: -10%; background-repeat: repeat; background-size: 384px; will-change: transform; }
  /* before the disc goes in, the lamp of the stage is far up the desk: its near light falls on the waiting disc, and
     the open tray fades away under the page's header and step ruler. Both go (--ld-wait) as the camera follows the disc. */
  .ld-lamp, .ld-haze { position: absolute; opacity: var(--ld-wait, 0); }
  .ld-lamp { left: 0; top: 0; width: 0; height: 0; }
  .ld-lamp::before { content: ""; position: absolute; left: -46vw; top: -46vw; width: 92vw; height: 92vw;
    background: radial-gradient(closest-side, rgb(255 244 222 / .62), rgb(255 244 222 / .3) 42%, transparent); }
  :root[data-theme="dark"] .ld-lamp::before { background: radial-gradient(closest-side, rgb(120 156 168 / .24), rgb(120 156 168 / .1) 45%, transparent); }
  .ld-haze { inset: 0 0 auto; height: calc(var(--edge) + var(--row) + min(84px, 9vw));
    background: linear-gradient(${meta.desk_far.paper} 52%, transparent); }
  :root[data-theme="dark"] .ld-haze { background: linear-gradient(${meta.desk_far.dark} 52%, transparent); }
  .ld-world { position: absolute; left: 0; top: 0; transform-origin: 0 0; will-change: transform; }
  .ld-world img, .ld-g { position: absolute; user-select: none; }
  .ld-g { left: 0; top: 0; will-change: transform, opacity; }
  .ld-world [hidden] { display: none; }`;
  st.id = "loaddisc-style";
  if (!document.getElementById(st.id)) document.head.append(st);
  root = document.createElement("div");
  root.className = "ld"; root.hidden = true; root.setAttribute("aria-hidden", "true");
  grain = document.createElement("div"); grain.className = "ld-grain";
  lamp = document.createElement("div"); lamp.className = "ld-lamp";
  const haze = document.createElement("div"); haze.className = "ld-haze";
  world = document.createElement("div"); world.className = "ld-world";
  const props = meta.props.map((p) => p.name);
  els.pool = sprite("pool");
  els.propShadows = props.map((p) => sprite(`prop_${p}_shadow`));
  els.props = props.map((p) => sprite(`prop_${p}`));
  els.trayshadow = group("", [sprite("trayshadow")]);
  els.shadowbody = sprite("shadowbody");
  els.under = sprite("under");
  els.tray = group("", [els.trayOpen = sprite("tray"), els.trayIn = sprite("trayin")]);
  els.dshadow = group("", [els.near = sprite("discshadow_near"), els.far = sprite("discshadow_far")]);
  els.disc = group("", [els.discStart = sprite("discstart"), els.discLit = sprite("disc")]);
  els.overbody = sprite("overbody");
  els.overclamp = sprite("overclamp");
  els.overclamp.style.opacity = meta.stage_opacity.occluders;
  els.lid = sprite("lid", "", "lid", STAGE);
  els.lid.style.opacity = meta.stage_opacity.lid;
  els.final = sprite("final"); els.final.hidden = true;
  world.append(els.pool, ...els.propShadows, ...els.props, els.final, ...DRIVE.map((k) => els[k]));
  root.append(grain, lamp, world, haze);
  document.body.prepend(root);
  artObserver = new MutationObserver(paintTheme);
  artObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
}
addEventListener("resize", () => { if (!root || root.hidden || !lastAnchor) return; if (artMode === "drive") frame(lastAnchor, lastMs); else place(lastAnchor, lastCam); });
function paintTheme() {
  if (!root) return;
  const v = theme();
  const desk = [els.pool, ...els.propShadows, ...els.props];
  const drive = DRIVE.flatMap(k => els[k] instanceof HTMLImageElement ? [els[k]] : [...els[k].querySelectorAll("img")]);
  const active = artMode === "drive" ? [...desk, ...drive] : artMode === "slide" ? [els.pool, els.final] : desk;
  for (const img of [...desk, ...drive, els.final]) {
    if (!active.includes(img)) { img.removeAttribute("src"); continue; }
    const src = new URL(`${img.dataset.file}_${v}.webp`, img.dataset.base).href;
    if (img.src !== src) img.src = src;
  }
  grain.style.backgroundImage = `url("${new URL(`desk_${v}.webp`, BASE).href}")`;
  return active;
}

// the world on screen: the stage's grid onto the anchor's box, moved by cam (grid px) so the camera follows the disc
// the grain moves a little slower than the things on the desk (GRAIN of their speed)
const GRAIN = 0.85;
let lastAnchor = null, lastCam = [0, 0];
function place(anchor, cam = [0, 0], zoom = 1) {       // zoom: about the clamped disc's place
  lastAnchor = anchor; lastCam = cam;
  // relative to the root: when the page pans in, the root and the stage move together
  const r = anchor.getBoundingClientRect(), o = root.getBoundingClientRect(), k = r.width / meta.image_size[0], s = k * zoom, C = meta.disc.clamped_px;
  world.style.transform = `translate(${r.left - o.left + C[0] * (k - s)}px, ${r.top - o.top + C[1] * (k - s)}px) scale(${s}) translate(${-cam[0]}px, ${-cam[1]}px)`;
  const travel = Math.abs(meta.disc.start_px[1] - meta.disc.clamped_px[1]) * s;
  grain.style.top = "-64px"; grain.style.bottom = `${-travel - 64}px`;
  grain.style.transform = `translate(${-cam[0] * GRAIN * s}px, ${-cam[1] * GRAIN * s}px)`;
  return s;
}
// before the disc goes in: the pen, the disc and the set square side by side in the stage's box
function waitingZoom(anchor) {
  const box = anchor.parentElement.getBoundingClientRect(), k = anchor.getBoundingClientRect().width / meta.image_size[0];
  const wide = meta.sprites.prop_square.box[2] - meta.sprites.prop_pen.box[0];
  return Math.min(1.5, box.width / (wide * k), .72 * box.height / (2 * meta.disc.radius_px * k)) || 1;
}

const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
const add = (a, b) => [a[0] + b[0], a[1] + b[1]];
const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
function lightAt(p) {             // the pool's strength at p (grid px)
  const [cx, cy] = meta.pool.centre_px, s = meta.pool.sigma_px;
  return Math.exp(-((p[0] - cx) ** 2 + (p[1] - cy) ** 2) / (2 * s * s));
}
const lit = (p, a, b) => Math.max(0, Math.min(1, (lightAt(p) - lightAt(a)) / (lightAt(b) - lightAt(a))));

// one frame of the story at ms
function frame(anchor, ms) {
  lastMs = ms;
  const d = meta.disc, apex = meta.apex_mm, pxmm = meta.px_per_mm, per = meta.shadow.per_mm_height;
  const C = d.clamped_px, travel = meta.tray.travel_px;
  const t = ease.inOut(span(ms, T.close));
  const recess = add(d.recess_open_px, [travel[0] * t, travel[1] * t]);
  let pos = mix(d.start_px, d.recess_open_px, ease.inOut(span(ms, T.travel)));
  if (ms >= T.close[0]) pos = mix(recess, add(recess, sub(C, d.recess_closed_px)), t);
  const h = apex * (ms < T.settle[0] ? ease.out(span(ms, T.lift)) : 1 - ease.in(span(ms, T.settle)));
  // the waiting disc lies halfway up the stage's box (where the drive will be), with its neighbours in the box's width
  const [, top, , bottom] = meta.sprites.under.box, wait = 1 - ease.inOut(span(ms, [T.travel[0], T.close[1]]));
  const { prop_pen: pen, prop_square: square } = meta.sprites, zoom = wait ? 1 + (waitingZoom(anchor) - 1) * wait : 1;
  const cam = add(sub(pos, C), [((pen.box[0] + square.box[2]) / 2 - C[0]) * wait, (C[1] - (top + bottom) / 2) / zoom * wait]);
  const s = place(anchor, cam, zoom), at = world.getBoundingClientRect(), o = root.getBoundingClientRect();
  root.style.setProperty("--ld-wait", wait.toFixed(3));
  lamp.style.transform = `translate(${at.left - o.left + pos[0] * s}px, ${at.top - o.top + pos[1] * s}px)`;
  // the disc: where it is, a touch larger when high, lit by the pool as it comes into it; translucent once inside
  const off = sub(pos, C), k = 1 + 0.1 * h / apex;
  els.disc.style.transform = `translate(${off[0]}px, ${off[1]}px) translate(${C[0]}px, ${C[1]}px) scale(${k}) translate(${-C[0]}px, ${-C[1]}px)`;
  els.discLit.style.opacity = lit(pos, d.start_px, C).toFixed(3);
  els.disc.style.opacity = (1 - (1 - meta.stage_opacity.disc) * t).toFixed(3);
  const sh = [per[0] * h * pxmm, -per[1] * h * pxmm];      // desk mm (+y = rear) to screen px
  els.dshadow.style.transform = `translate(${off[0] + sh[0]}px, ${off[1] + sh[1]}px)`;
  els.far.style.opacity = (h / apex).toFixed(3); els.near.style.opacity = (1 - h / apex).toFixed(3);
  // the tray: open until the disc is in, then home; lit as it goes in; its shadow gives way to the drive's
  const tt = `translate(${travel[0] * t}px, ${travel[1] * t}px)`;
  els.tray.style.transform = tt; els.trayshadow.style.transform = tt;
  els.trayIn.style.opacity = lit(recess, d.recess_open_px, d.recess_closed_px).toFixed(3);
  els.trayshadow.style.opacity = (1 - t).toFixed(3);
}

function showDrive(on) { for (const k of DRIVE) els[k].hidden = !on; }

// play: resolves when the last frame is on screen (and the stage may take over)
export async function play(anchor, { reverse = false, signal, onStart } = {}) {
  const start = reverse ? (playing && lastAnchor === anchor ? lastMs : T.end) : 0;
  const id = ++playId;
  if (running) running.stop();
  playing = true;
  try { await ready(); } catch (e) { playing = false; throw e; }
  if (id !== playId) return;
  if (!root) build();
  artMode = "drive";
  const sprites = paintTheme();
  // Keep the existing pose or stage visible until all sprites for the motion are ready.
  if (!reduced() && !document.hidden && !signal?.aborted) {
    let abort;
    let timeout;
    const stopWaiting = new Promise(resolve => {
      abort = () => resolve(false);
      signal?.addEventListener("abort", abort, { once: true });
      timeout = setTimeout(abort, 1200);
    });
    const decoded = await Promise.race([Promise.all(sprites.map(img => img.decode())).then(() => true, () => false), stopWaiting]);
    clearTimeout(timeout);
    signal?.removeEventListener("abort", abort);
    if (id !== playId || !root) return;
    if (!decoded) {
      playing = false;
      showDrive(false); place(anchor); artMode = "desk"; paintTheme();
      return;
    }
  }
  onStart?.();
  root.hidden = false; els.final.hidden = true; root.style.transform = "";
  showDrive(true);
  frame(anchor, start);                        // reversing starts at the displayed forward frame
  return new Promise((resolve) => {
    let t0 = null, raf = 0, timer = 0, done = false;
    const finish = () => {
      if (done) return; done = true; cancelAnimationFrame(raf); clearTimeout(timer); running = null;
      signal?.removeEventListener("abort", finish);
      frame(anchor, reverse ? 0 : T.end);
      if (!reverse) { showDrive(false); place(anchor); artMode = "desk"; paintTheme(); }
      playing = false; resolve();
    };
    running = { stop: finish };
    signal?.addEventListener("abort", finish, { once: true });
    if (signal?.aborted || reduced() || document.hidden) { finish(); return; }
    const duration = reverse ? start : T.end;
    const step = (now) => {
      if (t0 === null) t0 = now;
      const ms = now - t0;
      if (reduced() || ms >= duration) { finish(); return; }
      frame(anchor, reverse ? start - ms : ms);
      raf = requestAnimationFrame(step);
    };
    frame(anchor, start);
    raf = requestAnimationFrame(step);
    timer = setTimeout(finish, duration + 600);   // a hidden tab stops animation frames: end anyway
  });
}

// one still of the story at ms (0 .. about 1080), for checks and pictures
export async function pose(anchor, ms) {
  const id = playId;
  await ready();
  if (id !== playId || playing) return;        // the story is being told: leave it
  if (!root) build();
  if (running) running.stop();
  artMode = "drive"; paintTheme();
  root.hidden = false; els.final.hidden = true; showDrive(true); frame(anchor, ms);
}

// the desk under the stage (grain, pool, objects) without the moving drive
export async function desk(on, anchor) {
  if (!on) {
    ++playId; running?.stop(); slideAnimation?.cancel(); playing = false;
    artObserver?.disconnect(); artObserver = slideAnimation = null;
    root?.remove(); root = world = grain = lamp = lastAnchor = null; els = {};
    return;
  }
  const id = playId;
  await ready();
  if (id !== playId || playing) return;
  if (!root) build();
  artMode = "desk"; paintTheme(); root.style.setProperty("--ld-wait", 0);
  root.hidden = false; root.style.transform = ""; els.final.hidden = true; showDrive(false); place(anchor);
}

// the last frame as one picture slides out to (or in from) a side
export async function slide(dir, anchor, entering = false) {
  const id = playId;
  await ready();
  if (id !== playId) return;
  if (!root) build();
  if (running) running.stop();
  const final = els.final, v = theme();
  final.src = new URL(`final_${v}.webp`, BASE).href;
  const decoded = await final.decode().then(() => true, () => false);
  if (id !== playId || !root) return;
  if (!decoded || theme() !== v) { final.removeAttribute("src"); return; }
  artMode = "slide"; paintTheme(); root.style.setProperty("--ld-wait", 0);
  root.hidden = false; showDrive(false); els.final.hidden = false;
  for (const e of [...els.props, ...els.propShadows]) e.hidden = true;
  place(anchor);
  const [dx, dy] = { left: [-1, 0], right: [1, 0], up: [0, -1], down: [0, 1] }[dir] || [-1, 0];
  const far = `translate(${dx * innerWidth}px, ${dy * innerHeight}px)`;
  const frames = entering ? [{ transform: far }, { transform: "none" }] : [{ transform: "none" }, { transform: far }];
  const a = slideAnimation = root.animate(frames, { duration: reduced() ? 1 : 420, easing: "cubic-bezier(.65,0,.35,1)", fill: "forwards" });
  await a.finished.catch(() => {});
  a.cancel();
  if (id !== playId || a !== slideAnimation) return;
  slideAnimation = null;
  els.final.hidden = true;
  for (const e of [...els.props, ...els.propShadows]) e.hidden = false;
  if (!entering) root.hidden = true;
  artMode = "desk"; paintTheme();
}
