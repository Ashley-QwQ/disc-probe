// The grating card page: a mode of the home page like newplan.js. Two or three pictures, each with the tilt it shows
// at, and the tilt axis; the core's `gratingcard` makes the burn file (ISO, data-side preview, viewing guide) and Next
// takes it to the burn page. The page only translates: the solver, its checks and the viewing guide's words are the
// core's (gratingcard.py). The desk and the paper are the new-work page's art (newplan/), the disc drawn over its disc.
//
// The job runs in the back end: closing the page does not stop it. The last card (pictures, job, file) is kept in
// localStorage, so coming back to this page shows the job still running, or the file it made.
import { geoChoice } from "./design/export-rules.mjs";

const root = document.documentElement;
const GB = 1e9;
const ISO_BYTES = 4.03 * GB;            // gratingcard writes the whole DVD image: 4,020,994,048 bytes (measured 2026-12-01)
const DEFAULT_ANGLES = [0, 6, -2.5];    // SHOWCASE-BLINK 4-20, tilted about x: the card that was burned and photographed
const DEFAULT_PLACE = { cx: 39, cy: 0, width: 24 };   // gratingcard_cli.py defaults, mm on the data side
const STORE = "dp-grating";
const THUMB = 192;

const STR = {
  zh: {
    title: "光栅卡",
    pictures: "图和角度", add: "加一张图", addFirst: "选两到三张图",
    picturesHelp: "两到三张图，每张在自己的倾角显出来。透明 PNG 的透明处是几张图共用的背景。默认角度来自实刻、实拍过的 4-20 角色卡。",
    angle: "倾角", see: "这个角度看到什么", remove: "移除", reading: "正在读图…",
    axis: "怎么转盘", axisX: "抬起 12 点", axisY: "压低 3 点", axisHelp: "看的时候手机和灯不动，只绕盘心转盘。正的角度抬起 12 点或压低 3 点。",
    place: "位置和大小", cx: "中心 x", cy: "中心 y", width: "宽",
    placeHelp: "从数据面看，x 朝 3 点、y 朝 12 点，单位 mm。默认画框宽 24 mm，中心在 (39, 0)。",
    make: "生成镜像",
    geo: (n) => `几何：${n}`,
    noGeo: "这批盘还没有参数。回新作品页选一批标定过的 DVD，或者先标定这批。",
    space: (f) => `镜像约 4.0 GB，写到工作区的 iso/，那里还剩 ${f} GB。生成要两三分钟。`,
    noSpace: (f) => `工作区的 iso/ 只剩 ${f} GB，放不下约 4.0 GB 的镜像。先腾出空间再生成。`,
    keepsGoing: "关掉网页也会继续生成；回到这一页就能看到。",
    making: (p) => `正在生成${p == null ? "…" : ` ${p}%`}`, cancel: "取消", cancelled: "已取消。",
    made: "镜像已生成", again: "重新生成", howToLook: "怎么看",
    previewNote: "盘面换成了刻进盘的纹理分布（假色）。各个角度的样子要刻出来，对着灯看。",
    nextMake: "下一步：生成镜像", nextBurn: "下一步：刻录",
    whyPictures: "先放两到三张图", whyAngles: "每张图的角度要不同，在 −15° 到 +15° 之间",
    whyGeo: "这批盘还没有参数", whySpace: "磁盘空间不够", whyReading: "图还在读",
    failed: "没有生成镜像。", oldCore: "这个核心还不能做光栅卡，请更新 disc-probe。",
    badPicture: (n) => `读不出 ${n}：请用 PNG、JPEG、WebP 或 BMP。`, tooMany: "最多三张图。",
    learn: "光栅卡说明", backToCard: "返回光栅卡",
  },
  en: {
    title: "Grating card",
    pictures: "Pictures and angles", add: "Add a picture", addFirst: "Choose two or three pictures",
    picturesHelp: "Two or three pictures, each showing at its own tilt. Transparent parts of a PNG are the background the pictures share. The default angles are from the 4-20 character card, burned and photographed.",
    angle: "Tilt", see: "What shows at this angle", remove: "Remove", reading: "Reading the picture…",
    axis: "How to turn the disc", axisX: "Raise 12 o’clock", axisY: "Lower 3 o’clock", axisHelp: "Keep the phone and the light still and turn only the disc, through its centre. A positive angle raises 12 o’clock or lowers 3 o’clock.",
    place: "Position and size", cx: "Centre x", cy: "Centre y", width: "Width",
    placeHelp: "Seen from the data side, x points to 3 o’clock and y to 12 o’clock, in mm. By default the box is 24 mm wide, centred at (39, 0).",
    make: "Make the burn file",
    geo: (n) => `Geometry: ${n}`,
    noGeo: "This batch has no parameters yet. Go back and choose a calibrated DVD batch, or calibrate this one first.",
    space: (f) => `The file is about 4.0 GB, written to iso/ in the workspace, which has ${f} GB free. It takes two or three minutes.`,
    noSpace: (f) => `iso/ in the workspace has only ${f} GB free: not enough for the 4.0 GB file. Free some space first.`,
    keepsGoing: "Making the file continues if you close the page; come back here to see it.",
    making: (p) => `Making the file${p == null ? "…" : ` ${p}%`}`, cancel: "Cancel", cancelled: "Cancelled.",
    made: "Burn file ready", again: "Make it again", howToLook: "How to look at it",
    previewNote: "The disc now shows the textures written to it, in false colour. What each angle looks like shows only on the burned disc, under the light.",
    nextMake: "Next: make the burn file", nextBurn: "Next: burn",
    whyPictures: "Add two or three pictures first", whyAngles: "Give each picture a different angle between −15° and +15°",
    whyGeo: "This batch has no parameters yet", whySpace: "Not enough disc space", whyReading: "Still reading a picture",
    failed: "The burn file was not made.", oldCore: "This core can’t make grating cards yet. Update disc-probe.",
    badPicture: (n) => `Couldn’t read ${n}: use PNG, JPEG, WebP or BMP.`, tooMany: "Three pictures at most.",
    learn: "About grating cards", backToCard: "Back to the grating card",
  },
};
const T = () => STR[api?.lang?.()] ?? STR.zh;

let api, $, W = null, S = null, cssReady = Promise.resolve(), wired = false;
const isOn = () => root.dataset.mode === "grating" && !!W && !W.hidden;
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const token = new URLSearchParams(location.search).get("token");
const auth = () => (token ? { "X-Discprobe-Token": token } : {});
const stem = (name) => String(name ?? "").replace(/\.[^.]*$/, "").replace(/[\x00-\x1f]/g, "").replace(/^-+/, "").trim().slice(0, 80);
const isoStem = (name) => String(name ?? "").replace(/[^\p{L}\p{N}_-]+/gu, "-").replace(/^-+|-+$/g, "").slice(0, 40).replace(/-+$/, "") || "grating";
const gb = (bytes) => (bytes / GB).toFixed(1);

// ---------------------------------------------------------------- state
function fresh({ name = "", item = null, form = null } = {}) {
  return { name, itemId: item?.id ?? null, item, form, pictures: [], axis: "x", place: { ...DEFAULT_PLACE },
    focus: 0, phase: "idle", job: null, fraction: null, iso: null, guide: "", error: "", space: null, reading: 0 };
}
// what survives a reload (navigation snapshot and localStorage): no DOM, no images, no blobs
function portable(s = S) {
  if (!s) return null;
  const { item, reading, fraction, space, previewURL, ...rest } = s;
  return { ...rest, pictures: s.pictures.map(({ image, ...p }) => p), phase: s.phase === "making" ? "making" : s.phase };
}
function save() {
  try { if (S) localStorage.setItem(STORE, JSON.stringify(portable())); } catch { /* private window or full: the page still works */ }
}
function stored() {
  try { return JSON.parse(localStorage.getItem(STORE) || "null"); } catch { return null; }
}
export const navigationState = () => portable();

// ---------------------------------------------------------------- the page
function build() {
  if (!document.getElementById("grating-styles")) {
    const css = document.createElement("link");
    css.id = "grating-styles"; css.rel = "stylesheet"; css.href = new URL("./grating.css", import.meta.url).href;
    cssReady = new Promise((ok) => { css.onload = ok; css.onerror = ok; });
    document.head.append(css);
  }
  W = document.createElement("section");
  W.className = "gc"; W.hidden = true;
  W.innerHTML = `
    <div class="gc-desk" aria-hidden="true"><div class="gc-scene"></div></div>
    <h1 class="gc-title"></h1>
    <div class="gc-disc" aria-hidden="true"><canvas></canvas></div>
    <form class="gc-sheet" autocomplete="off" novalidate><div class="gc-scroll">
      <section class="gc-field" aria-labelledby="gc-pictures-label">
        <h2 class="gc-label" id="gc-pictures-label"></h2>
        <ol class="gc-list"></ol>
        <div class="gc-adder"><button type="button" class="gc-add"></button>
          <input class="gc-file" type="file" accept="image/png,image/jpeg,image/webp,image/bmp" multiple hidden></div>
        <small class="gc-help gc-pictures-help"></small>
        <small class="gc-help gc-pictures-error" role="alert"></small>
      </section>
      <section class="gc-field" aria-labelledby="gc-axis-label">
        <h2 class="gc-label" id="gc-axis-label"></h2>
        <span class="gc-keys" role="radiogroup" aria-labelledby="gc-axis-label">
          <button type="button" class="gc-key" role="radio" data-axis="x"></button><button type="button" class="gc-key" role="radio" data-axis="y"></button></span>
        <small class="gc-help gc-axis-help"></small>
      </section>
      <details class="gc-place"><summary></summary>
        <div class="gc-nums">
          <label><span class="gc-cx"></span><span class="gc-input"><input type="number" step="0.5" data-place="cx"><i>mm</i></span></label>
          <label><span class="gc-cy"></span><span class="gc-input"><input type="number" step="0.5" data-place="cy"><i>mm</i></span></label>
          <label><span class="gc-w"></span><span class="gc-input"><input type="number" step="0.5" min="1" data-place="width"><i>mm</i></span></label>
        </div>
        <small class="gc-help gc-place-help"></small>
      </details>
      <section class="gc-field gc-make" aria-labelledby="gc-make-label">
        <h2 class="gc-label" id="gc-make-label"></h2>
        <p class="gc-help gc-geo"></p>
        <p class="gc-help gc-space"></p>
        <div class="gc-progress" hidden>
          <div class="gc-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100"><i></i></div>
          <p class="gc-help"><b class="gc-progress-text"></b> <button type="button" class="gc-cancel"></button></p>
          <p class="gc-help gc-keeps"></p>
        </div>
        <p class="gc-error" role="alert" hidden></p>
        <div class="gc-result" hidden>
          <p class="gc-made"><b></b> <span class="mono gc-path"></span></p>
          <p class="gc-help gc-preview-note"></p>
          <h3 class="gc-sub"></h3>
          <div class="gc-guide"></div>
          <button type="button" class="gc-again"></button>
        </div>
      </section>
      <a class="gc-learn" target="_blank" rel="noopener"></a>
    </div></form>`;
  document.body.append(W);
  const q = (s) => W.querySelector(s);
  Object.assign(W, { q, list: q(".gc-list"), file: q(".gc-file"), canvas: q(".gc-disc canvas") });
  q(".gc-add").addEventListener("click", () => W.file.click());
  W.file.addEventListener("change", () => { addFiles([...W.file.files]); W.file.value = ""; });
  // pictures dropped anywhere on the page
  W.addEventListener("dragover", (e) => { if (e.dataTransfer?.types?.includes("Files")) e.preventDefault(); });
  W.addEventListener("drop", (e) => { if (!e.dataTransfer?.files?.length) return; e.preventDefault(); addFiles([...e.dataTransfer.files]); });
  W.list.addEventListener("input", (e) => {
    const row = e.target.closest("li"), p = row && S.pictures[+row.dataset.i];
    if (!p) return;
    if (e.target.matches(".gc-angle")) { p.angle = e.target.value === "" ? NaN : Number(e.target.value); p.edited = true; }
    if (e.target.matches(".gc-see")) p.title = e.target.value;
    changed({ quiet: true });
  });
  W.list.addEventListener("click", (e) => {
    const button = e.target.closest(".gc-remove");
    if (!button) return;
    S.pictures.splice(+button.closest("li").dataset.i, 1);
    S.focus = Math.min(S.focus, Math.max(0, S.pictures.length - 1));
    changed(); paintList();
  });
  // the disc shows the picture of the row in hand
  for (const type of ["focusin", "pointerover"]) W.list.addEventListener(type, (e) => {
    const row = e.target.closest("li");
    if (row && S.focus !== +row.dataset.i) { S.focus = +row.dataset.i; drawDisc(); }
  });
  const keys = q(".gc-keys");
  keys.addEventListener("click", (e) => { const k = e.target.closest(".gc-key"); if (k) { S.axis = k.dataset.axis; changed(); } });
  keys.addEventListener("keydown", (e) => {
    if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
    e.preventDefault(); S.axis = S.axis === "x" ? "y" : "x"; changed(); keys.querySelector(".gc-key.on")?.focus();
  });
  q(".gc-nums").addEventListener("input", (e) => {
    const name = e.target.dataset.place;
    if (name) { S.place[name] = e.target.value === "" ? NaN : Number(e.target.value); changed({ quiet: true }); }
  });
  q(".gc-cancel").addEventListener("click", cancel);
  q(".gc-again").addEventListener("click", () => { S.phase = "idle"; S.iso = null; S.guide = ""; changed(); make(); });
  W.sheet = q(".gc-sheet");
  W.sheet.addEventListener("submit", (e) => e.preventDefault());
  addEventListener("resize", () => { if (isOn()) { sceneScale(); drawDisc(); } });
}
function wire() {
  if (wired) return;
  wired = true;
  // the page's own Back and Next while it is up (capture, like newplan.js)
  $("back").addEventListener("click", (e) => { if (!isOn()) return; e.stopImmediatePropagation(); back(); }, { capture: true });
  $("next").addEventListener("click", (e) => { if (!isOn()) return; e.stopImmediatePropagation(); next(); }, { capture: true });
  addEventListener("dp-lang", () => { if (isOn()) paint(); });
  addEventListener("dp-theme", () => { if (isOn()) drawDisc(); });
}

// ---------------------------------------------------------------- what can happen next
const angleOK = (a) => Number.isFinite(a) && Math.abs(a) <= 15;
function geo() {
  const item = S.item ?? (S.itemId ? api.catalogue("dvd").find((x) => x.id === S.itemId) : null);
  return geoChoice({ item, media: "dvd", geo: S.geo ?? null }, api.catalogue("dvd"), null);
}
function blocker() {
  const t = T(), n = S.pictures.length, angles = S.pictures.map((p) => p.angle);
  if (S.reading) return t.whyReading;
  if (n < 2) return t.whyPictures;
  if (!angles.every(angleOK) || new Set(angles).size !== n) return t.whyAngles;
  if (!geo().path) return t.whyGeo;
  if (S.space && S.space.free_bytes < ISO_BYTES) return t.whySpace;
  return "";
}
function paintNext() {
  const t = T(), why = S.phase === "ready" ? "" : S.phase === "making" ? null : blocker();
  $("next").disabled = S.phase === "making" || !!why;
  $("next-text").textContent = S.phase === "ready" ? t.nextBurn
    : S.phase === "making" ? t.making(S.fraction == null ? null : Math.floor(S.fraction * 100)) : t.nextMake;
  api.nextWhy?.(why || "");
}
// quiet: typing in a field; the fields stay as they are (no repaint under the caret) unless a made file goes away
function changed({ quiet = false } = {}) {
  const made = S.phase === "ready";
  if (made) { S.phase = "idle"; S.iso = null; S.guide = ""; }   // a change makes a new file
  // angles the person has not typed follow the order (4-20's)
  S.pictures.forEach((p, i) => { if (!p.edited) p.angle = DEFAULT_ANGLES[i]; });
  save();
  if (quiet && !made) { paintNext(); drawDisc(); } else paint();
}

// ---------------------------------------------------------------- painting
function paint() {
  const t = T(), q = W.q, busy = S.phase === "making";
  q(".gc-title").textContent = t.title;
  q(".gc-title").style.setProperty("--title-em", [...t.title].reduce((n, c) => n + (/[⺀-鿿]/.test(c) ? 1.05 : .62), 0).toFixed(2));
  q("#gc-pictures-label").textContent = t.pictures;
  q(".gc-add").textContent = S.pictures.length ? t.add : t.addFirst;
  q(".gc-add").disabled = busy || S.pictures.length >= 3;
  q(".gc-pictures-help").textContent = t.picturesHelp;
  q("#gc-axis-label").textContent = t.axis;
  for (const k of q(".gc-keys").children) {
    const on = k.dataset.axis === S.axis;
    k.textContent = k.dataset.axis === "x" ? t.axisX : t.axisY;
    k.classList.toggle("on", on); k.setAttribute("aria-checked", String(on)); k.tabIndex = on ? 0 : -1; k.disabled = busy;
  }
  q(".gc-axis-help").textContent = t.axisHelp;
  q(".gc-place summary").textContent = t.place;
  q(".gc-cx").textContent = t.cx; q(".gc-cy").textContent = t.cy; q(".gc-w").textContent = t.width;
  for (const input of q(".gc-nums").querySelectorAll("input")) {
    const v = S.place[input.dataset.place];
    if (document.activeElement !== input) input.value = Number.isFinite(v) ? String(v) : "";
    input.disabled = busy;
  }
  q(".gc-place-help").textContent = t.placeHelp;
  q("#gc-make-label").textContent = t.make;
  const g = geo();
  q(".gc-geo").textContent = g.path ? t.geo(g.name || g.path) : t.noGeo;
  q(".gc-geo").classList.toggle("warn", !g.path);
  const space = S.space;
  q(".gc-space").textContent = !space ? "" : space.free_bytes < ISO_BYTES ? t.noSpace(gb(space.free_bytes)) : t.space(gb(space.free_bytes));
  q(".gc-space").classList.toggle("warn", !!space && space.free_bytes < ISO_BYTES);
  q(".gc-space").hidden = S.phase === "ready";
  // making: the bar, its words and cancel
  q(".gc-progress").hidden = !busy;
  paintProgress();
  q(".gc-cancel").textContent = t.cancel;
  q(".gc-keeps").textContent = t.keepsGoing;
  q(".gc-error").hidden = !S.error; q(".gc-error").textContent = S.error;
  // made: the file and the core's viewing guide
  const ready = S.phase === "ready" && S.iso;
  q(".gc-result").hidden = !ready;
  if (ready) {
    q(".gc-made b").textContent = t.made;
    q(".gc-path").textContent = `${S.iso.path} · ${gb(S.iso.bytes)} GB`;
    q(".gc-preview-note").textContent = t.previewNote;
    q(".gc-sub").textContent = t.howToLook;
    q(".gc-guide").innerHTML = guideHTML(S.guide);
    q(".gc-again").textContent = t.again;
  }
  const learn = q(".gc-learn");
  learn.textContent = t.learn;
  learn.href = new URL(api.lang() === "en" ? "./learn/grating-card.html" : "./learn/grating-card.zh.html", import.meta.url).href;
  paintList(); paintNext(); drawDisc();
}
function paintProgress() {
  const q = W.q, pct = S.fraction == null ? null : Math.floor(S.fraction * 100), bar = q(".gc-bar");
  bar.querySelector("i").style.setProperty("--f", S.fraction ?? 0);
  bar.querySelector("i").classList.toggle("indet", S.fraction == null);
  if (pct == null) bar.removeAttribute("aria-valuenow"); else bar.setAttribute("aria-valuenow", String(pct));
  q(".gc-progress-text").textContent = T().making(pct);
  if (S.phase === "making") $("next-text").textContent = T().making(pct);
}
function paintList() {
  const t = T(), busy = S.phase === "making";
  const open = document.activeElement && W.list.contains(document.activeElement) ? document.activeElement : null;
  const keep = open && { i: open.closest("li")?.dataset.i, cls: open.className };
  W.list.innerHTML = S.pictures.map((p, i) => `
    <li data-i="${i}">
      <img class="gc-thumb" alt="" src="${esc(p.thumb)}">
      <span class="gc-name" title="${esc(p.file)}">${esc(p.file)}</span>
      <label class="gc-angle-field"><span class="gc-mini">${esc(t.angle)}</span>
        <span class="gc-input"><input class="gc-angle" type="number" min="-15" max="15" step="0.5" value="${Number.isFinite(p.angle) ? p.angle : ""}" ${busy ? "disabled" : ""}><i>°</i></span></label>
      <label class="gc-see-field"><span class="gc-mini">${esc(t.see)}</span>
        <span class="gc-input"><input class="gc-see" maxlength="80" value="${esc(p.title)}" placeholder="${esc(stem(p.file))}" ${busy ? "disabled" : ""}></span></label>
      <button type="button" class="gc-remove" ${busy ? "disabled" : ""} aria-label="${esc(t.remove)} ${esc(p.file)}" title="${esc(t.remove)}"><svg class="icon"><use href="#i-x"/></svg></button>
    </li>`).join("") + (S.reading ? `<li class="gc-reading">${esc(t.reading)}</li>` : "");
  for (const p of S.pictures) if (!p.image) loadThumb(p);
  if (keep) {
    const again = W.list.querySelector(`li[data-i="${keep.i}"] .${keep.cls.split(" ")[0]}`);
    if (again) { again.focus({ preventScroll: true }); if (again.setSelectionRange && again.type !== "number") again.setSelectionRange(again.value.length, again.value.length); }
  }
}
// the core's viewing guide (Markdown it writes in gratingcard.write_view): headings, lines, a list, code spans
function guideHTML(text) {
  // positions in code spans to 0.1 mm: the core prints its floats as they are (221.7396153420365)
  const inline = (s) => esc(s).replace(/`([^`]+)`/g, (_, code) =>
    `<span class="mono">${code.replace(/-?\d+\.\d{2,}/g, (n) => (+n).toFixed(1))}</span>`);
  const out = [];
  let list = false;
  for (const raw of String(text || "").split(/\r?\n/)) {
    const line = raw.trim();
    if (/^- /.test(line)) { if (!list) { out.push("<ul>"); list = true; } out.push(`<li>${inline(line.slice(2))}</li>`); continue; }
    if (list) { out.push("</ul>"); list = false; }
    if (!line || /^#\s/.test(line)) continue;                   // the page has its own heading
    out.push(`<p>${inline(line)}</p>`);
  }
  if (list) out.push("</ul>");
  return out.join("");
}

// ---------------------------------------------------------------- the disc
// The top view's disc (newplan/newplan.json top.disc: centre 512, 720 and radius 207.3 px of 2560 x 1440), the
// picture covering the window as .gc-scene does. Drawn as seen from the data side: x to 3 o'clock, y to 12.
function discBox() {
  const vw = innerWidth, vh = innerHeight, sw = Math.max(vw, vh * 16 / 9), sh = sw * 9 / 16;
  return { x: (vw - sw) / 2 + sw * 512 / 2560, y: (vh - sh) / 2 + sh * 720 / 1440, r: sw * 207.3 / 2560 };
}
// the desk's mm in window px, for the header's shadows on the desk (as newplan.js sceneScale)
function sceneScale() {
  root.style.setProperty("--mm", `${(Math.max(innerWidth, innerHeight * 16 / 9) / 2560 * 3.455).toFixed(3)}px`);
}
function cssVar(name) { return getComputedStyle(W).getPropertyValue(name).trim(); }
function drawDisc() {
  if (!W || W.hidden) return;
  const { x, y, r } = discBox(), dpr = devicePixelRatio || 1, c = W.canvas, box = W.q(".gc-disc");
  Object.assign(box.style, { left: `${x - r}px`, top: `${y - r}px`, width: `${2 * r}px`, height: `${2 * r}px` });
  c.width = Math.round(2 * r * dpr); c.height = Math.round(2 * r * dpr);
  const g = c.getContext("2d"), k = c.width / 120, mid = c.width / 2;   // px per mm
  g.clearRect(0, 0, c.width, c.height);
  g.save();
  g.beginPath(); g.arc(mid, mid, 60 * k, 0, 2 * Math.PI); g.arc(mid, mid, 7.5 * k, 0, 2 * Math.PI, true); g.clip("evenodd");
  g.fillStyle = cssVar("--gc-data"); g.fillRect(0, 0, c.width, c.height);
  if (S.phase === "ready" && S.previewImage) {
    // the core's preview: 120 mm square, centre in the middle (gratingcard writes it with the ISO)
    g.globalAlpha = .92; g.drawImage(S.previewImage, 0, 0, c.width, c.height); g.globalAlpha = 1;
  } else {
    // the picture range (the bundled table's ring) and the 12 o'clock arrow, faint; the box with the picture in hand
    g.strokeStyle = cssVar("--gc-line"); g.lineWidth = Math.max(1, .25 * k);
    for (const rr of [25.75, 54]) { g.beginPath(); g.arc(mid, mid, rr * k, 0, 2 * Math.PI); g.stroke(); }
    g.fillStyle = cssVar("--gc-line");
    g.beginPath(); g.moveTo(mid, mid - 52.8 * k); g.lineTo(mid - 2.6 * k, mid - 48.5 * k); g.lineTo(mid + 2.6 * k, mid - 48.5 * k); g.closePath(); g.fill();
    g.fillRect(mid - .9 * k, mid - 48.6 * k, 1.8 * k, 5.1 * k);
    const { cx, cy, width } = S.place, w = Number.isFinite(width) && width > 0 ? width : DEFAULT_PLACE.width;
    // the box is as tall as the tallest picture at that width (gratingcard.source_pixels)
    const ratios = S.pictures.map((p) => p.h / p.w).filter(Number.isFinite);
    const h = ratios.length ? w * Math.max(...ratios) : w;
    const bx = mid + ((Number.isFinite(cx) ? cx : DEFAULT_PLACE.cx) - w / 2) * k, by = mid - ((Number.isFinite(cy) ? cy : DEFAULT_PLACE.cy) + h / 2) * k;
    const p = S.pictures[S.focus];
    if (p?.image) {
      const s = Math.min(w / p.w, h / p.h) * k, pw = p.w * s, ph = p.h * s;
      g.drawImage(p.image, bx + (w * k - pw) / 2, by + (h * k - ph) / 2, pw, ph);
    }
    g.setLineDash([1.2 * k, .8 * k]); g.lineWidth = Math.max(1, .3 * k); g.strokeStyle = cssVar("--gc-box");
    g.strokeRect(bx, by, w * k, h * k);
  }
  g.restore();
}

// ---------------------------------------------------------------- pictures
async function thumbOf(file) {
  const bitmap = await createImageBitmap(file);
  const s = Math.min(1, THUMB / Math.max(bitmap.width, bitmap.height));
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(bitmap.width * s)); c.height = Math.max(1, Math.round(bitmap.height * s));
  c.getContext("2d").drawImage(bitmap, 0, 0, c.width, c.height);
  const size = { w: bitmap.width, h: bitmap.height };
  bitmap.close?.();
  return { thumb: c.toDataURL("image/png"), ...size };
}
function loadThumb(p) {
  if (p.loading || !p.thumb) return;
  p.loading = true;
  const image = new Image();
  image.onload = () => { p.image = image; p.loading = false; drawDisc(); };
  image.src = p.thumb;
}
async function addFiles(files) {
  const t = T(), err = W.q(".gc-pictures-error");
  err.textContent = "";
  if (S.phase === "making") return;
  const room = 3 - S.pictures.length - S.reading;
  if (files.length > room) err.textContent = t.tooMany;
  for (const file of files.slice(0, Math.max(0, room))) {
    S.reading++; paintList(); paintNext();
    try {
      if (!/^image\/(png|jpeg|webp|bmp)$/.test(file.type)) throw Error("type");
      const look = await thumbOf(file);
      const response = await fetch("/api/grating-picture", { method: "POST", headers: { ...auth(), "Content-Type": file.type }, body: file });
      const saved = await response.json().catch(() => ({}));
      if (!response.ok || !saved.id) throw Error(saved.error || "upload");
      S.pictures.push({ id: saved.id, file: file.name, title: "", angle: NaN, edited: false, ...look });
      S.focus = S.pictures.length - 1;
    } catch {
      err.textContent = t.badPicture(file.name);
    } finally { S.reading--; }
  }
  changed();
}

// ---------------------------------------------------------------- making the file
async function refreshSpace() {
  try { S.space = await api.backend.request("/api/grating-space"); } catch { S.space = null; }
  if (isOn()) paint();
}
function request() {
  const place = S.place, g = geo();
  const stamp = new Date().toISOString().replace(/\D/g, "").slice(0, 14);
  const args = {
    pictures: S.pictures.map((p) => p.id), angles: S.pictures.map((p) => p.angle),
    titles: S.pictures.map((p) => stem(p.title) || stem(p.file) || "picture"),
    axis: S.axis, geo: g.path, output: `iso/${isoStem(S.name)}-grating-${stamp}-${crypto.randomUUID().slice(0, 8)}.iso`,
    lang: api.lang() === "en" ? "en" : "zh",
  };
  // the core's defaults stay the core's: only a changed box is sent
  if (place.cx !== DEFAULT_PLACE.cx || place.cy !== DEFAULT_PLACE.cy) args.centre = [place.cx, place.cy];
  if (place.width !== DEFAULT_PLACE.width) args.width = place.width;
  return { action: "gratingcard", media: "dvd", args };
}
async function make() {
  if (S.phase === "making" || blocker()) return;
  const payload = request();
  Object.assign(S, { phase: "making", fraction: null, error: "", job: null, output: payload.args.output, geo: payload.args.geo });
  save(); paint(); showMaking();
  await follow(() => api.backend.job(payload, onEvent));
}
function onEvent(e) {
  if (e.type === "started") { S.job = e.job; save(); }
  if (e.type === "progress" && typeof e.fraction === "number") { S.fraction = e.fraction; if (isOn()) paintProgress(); }
}
// run (or rejoin) the job, then read its file back; a failure says the core's own last words
async function follow(run) {
  const mine = S;
  try {
    const result = await run();
    if (S !== mine) return;
    await finished(result?.path ?? S.output);
  } catch (error) {
    if (S !== mine) return;
    S.phase = "idle";
    // refused before it ran: the server's reason; it ran and failed: the core's last words
    S.error = error?.message === "action is not allowed" ? T().oldCore
      : [T().failed, S.job ? await lastWords(S.job) : error?.message].filter(Boolean).join(" ");
    if (S.cancelling) { S.error = T().cancelled; S.cancelling = false; }
    S.job = null; save(); if (isOn()) paint();
  }
}
// the third step is below the fold on most windows: bring it up when it changes
function showMaking() {
  W.q(".gc-make").scrollIntoView({ block: "nearest", behavior: root.dataset.motion === "off" ? "auto" : "smooth" });
}
async function finished(path) {
  const card = await api.backend.request(`/api/grating-card?iso=${encodeURIComponent(path)}`);
  S.iso = { path: card.path, bytes: card.bytes, sectors: card.sectors, geo: S.geo };
  S.guide = card.viewing_guide;
  S.phase = "ready"; S.job = null; S.fraction = null;
  if (card.preview) await loadPreview(card.path);
  save(); if (isOn()) { paint(); showMaking(); }
}
async function loadPreview(path) {
  try {
    const response = await fetch(`/api/grating-preview?iso=${encodeURIComponent(path)}`, { headers: auth() });
    if (!response.ok) return;
    const image = new Image();
    const url = URL.createObjectURL(await response.blob());
    await new Promise((ok) => { image.onload = ok; image.onerror = ok; image.src = url; });
    if (S.previewURL) URL.revokeObjectURL(S.previewURL);
    S.previewURL = url; S.previewImage = image;
  } catch { /* the file is there; only the picture of it is missing */ }
}
async function lastWords(id) {
  if (!id) return "";
  try {
    const events = (await api.backend.request(`/api/jobs/${id}`)).events ?? [];
    const last = (type, key) => [...events].reverse().find((e) => e.type === type && String(e[key] ?? "").trim())?.[key] ?? "";
    return last("error", "message") || last("log", "text");
  } catch { return ""; }
}
function cancel() {
  if (S.phase !== "making" || !S.job) return;
  S.cancelling = true;
  api.backend.cancel(S.job).catch(() => { S.cancelling = false; });
}
// a card from before (this tab's history or the last one kept): rejoin its running job, or show its file
async function rejoin() {
  if (S.phase === "making" && S.job) {
    let snapshot = null;
    try { snapshot = await api.backend.request(`/api/jobs/${S.job}?after=0`); } catch { /* the job is gone (server restarted) */ }
    if (!snapshot) { S.phase = "idle"; S.job = null; save(); return; }
    if (snapshot.exit === null) { follow(() => api.backend.follow(S.job, onEvent)); return; }
    if (snapshot.exit === 0) { await finished(snapshot.result?.path ?? S.output).catch(() => { S.phase = "idle"; }); return; }
    S.phase = "idle"; S.error = [T().failed, await lastWords(S.job)].filter(Boolean).join(" "); S.job = null; save();
    return;
  }
  if (S.phase === "making") S.phase = "idle";                 // it never started
  if (S.phase === "ready" && S.iso) {
    try { await finished(S.iso.path); } catch { S.phase = "idle"; S.iso = null; save(); }
  }
}

// ---------------------------------------------------------------- coming and going
export async function start(homeApi, { name = "", item = null, form = null, resume = null } = {}) {
  api = homeApi; $ = api.$;
  if (!W) build();
  wire();
  await cssReady;
  const kept = resume ?? (!item && !name ? stored() : null);
  S = kept ? { ...fresh(), ...kept, item: null, reading: 0 } : fresh({ name, item, form });
  if (item) S.itemId = item.id ?? null;
  for (const p of S.pictures) p.image = null;
  root.dataset.mode = "grating";
  sceneScale();
  $("back").hidden = false;
  W.hidden = false;
  paint();
  refreshSpace();
  if (kept) await rejoin();
  save();
  if (isOn()) paint();
}
export function leave() {
  if (W) W.hidden = true;
  api?.nextWhy?.("");
}
async function back() {
  if (S.phase === "making") { /* the job goes on in the back end; this page shows it again when reopened */ }
  const form = S.form;
  leave();
  await (await import("./newplan.js")).start(api, { resume: form });
}
async function next() {
  if (S.phase === "ready" && S.iso) {
    const keep = portable();
    const g = geo(), item = S.item ?? api.catalogue("dvd").find((x) => x.id === S.itemId) ?? null;
    const plan = { media: "dvd", item, geo: S.iso.geo ?? g.path, name: S.name, work: null, batchDeferred: false,
      backText: () => T().backToCard };
    leave();
    (await import("./design.js")).burnFile(api, plan, { ...S.iso, geo: plan.geo }, () => start(api, { resume: keep }));
    return;
  }
  make();
}
