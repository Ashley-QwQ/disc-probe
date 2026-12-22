import {loadModule} from "./kit/load-module.mjs";
// The start guide: one sheet with two views. The first shows the discs a first picture takes and which
// of them this computer already has results for; the other is what to check when no picture shows.
// Opened from the lobby and the settings menu; the second view also from the burn review and error messages.
// Nothing here starts a job, a burn or a measurement.

import { firstDisc, threeDiscs, disShortcut, troubleChecks, troubleNote } from "./guidance.mjs";
import { lookArt, stepArt } from "./guide-art.mjs";
import { calibrated, geometryId } from "./batches.mjs";
import { firstDiscLabel, firstDiscURL, learnLabel, learnURL } from "./learn-link.mjs";
import { explain, showError } from "./kit/errors.mjs";

const SEEN = "dp-guide-seen";
const STR = {
  zh: {
    close: "关闭引导", back: "返回引导", offer: "第一次刻图？", open: "看看怎么刻", settingsRow: "新手引导", settingsOpen: "打开引导",
    reading: "正在读取进度…", done: "已完成", now: "现在做这一步", trouble: "刻完后看不到图？", why: "什么时候才要再刻一张？",
    look: { label: "关灯后，把手电放在眼睛旁边，照向约一米外的光盘，让盘面稍微倾斜，避开反光，再慢慢转动光盘，直到看见图案。",
      distance: "离眼睛约一米", torch: "手电放在眼睛旁边", glare: "稍微倾斜，避开反光", turn: "慢慢转动光盘" },
    searchH: "查找解决办法", search: "粘贴报错信息，或者写下你遇到的问题。这里只查软件自带的帮助内容，可能找不到答案。", go: "搜索帮助",
  },
  en: {
    close: "Close guide", back: "Back to the guide", offer: "New to disc art?", open: "See how it works", settingsRow: "Start guide", settingsOpen: "Open the guide",
    reading: "Reading your progress…", done: "Done", now: "Up next", trouble: "Can’t see the picture after burning?", why: "When do I need another disc?",
    look: { label: "With the lights off, shine a torch from beside your eye onto the shiny side of a disc about a metre away, tilt the disc to avoid glare and slowly turn it until the picture appears.",
      distance: "About 1 m away", torch: "Light by your eye", glare: "Tilt to cut glare", turn: "Turn disc slowly" },
    searchH: "Find a solution", search: "Paste the error message or describe the problem. This searches only the help included with the app, so you may not find a match.", go: "Search help",
  },
};

const root = document.documentElement;
let api, sheet, opener = null, view = "steps", fromSteps = false, progress = null, token = 0;
const T = () => STR[api.lang() === "en" ? "en" : "zh"];
const L = (p) => p[api.lang() === "en" ? "en" : "zh"];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const $ = (sel) => sheet.querySelector(sel);
const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch {} },
};
export const seen = () => store.get(SEEN) === "1";

// ---------------------------------------------------------------- the progress
// A blank in the drive says which discs the person has; otherwise the batch used last.
function discMedia() {
  const state = api.lobbyState?.(), disc = state?.drives?.find((d) => d.id === state.selectedDrive)?.disc;
  if (disc?.blank) { const kind = /^(cd|dvd|bd)/i.exec(disc.kind ?? ""); if (kind) return kind[0].toLowerCase(); }
  return api.lastBatch?.()[0] ?? "dvd";
}
async function readState() {
  const mine = ++token, media = discMedia();
  let state = null;
  try { state = api.backend.mock ? null : await api.backend.request(`/api/state?media=${media}`); } catch { state = null; }
  if (mine !== token) return;
  // the batch this progress is about, if it is saved: its check disc can be made straight away
  const run = geometryId({ geo: state?.steps?.find((s) => s.id === "geo")?.result });
  const batch = run && api.catalogue(media).find((item) => calibrated(item) && geometryId(item) === run);
  progress = { media, batch, ...threeDiscs(state ?? {}, media, { photographed: !!(batch?.along_track?.known || batch?.photo_phi) }) };
  if (view === "steps") paintSteps();
}
function paintSteps() {
  // another kind of disc went in since the sheet was drawn: its steps come in another order
  if ($(".sg-plan").dataset.disc !== progress.media) { const held = sheet.contains(document.activeElement); renderSteps(); if (held) $("#sg-title").focus(); return; }
  const t = T(), { steps, stop, next } = progress;
  for (const s of steps) {
    const li = $(`[data-step=${s.id}]`), mark = li.querySelector(".sg-mark");
    li.dataset.status = s.done ? "done" : s.problem ? "problem" : s.now ? "now" : "";
    if (s.now) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
    mark.textContent = s.done ? t.done : s.now ? t.now : "";
    li.querySelector(".sg-body").textContent = L(s.problem ?? s.body);       // what went wrong replaces what to do first
  }
  const check = $("[data-act=check]");
  if (check) check.hidden = !(progress.batch && steps[0].done);
  $(".sg-stop").textContent = stop ? L(stop) : "";
  const go = $("[data-act=go]");
  go.disabled = false; go.textContent = L(next.label); go.dataset.kind = next.kind;
}

// ---------------------------------------------------------------- the sheet
function build() {
  if (!document.querySelector('link[href$="guide.css"]')) {
    const css = document.createElement("link"); css.rel = "stylesheet"; css.href = new URL("./guide.css", import.meta.url).href; document.head.append(css);
  }
  sheet = document.createElement("section");
  sheet.className = "startguide"; sheet.hidden = true; sheet.setAttribute("role", "dialog"); sheet.setAttribute("aria-modal", "true"); sheet.setAttribute("aria-labelledby", "sg-title");
  document.body.append(sheet);
  sheet.addEventListener("keydown", (e) => {
    e.stopPropagation();                                   // keys.js (Esc = back, Enter = next) is not for this sheet
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    if (e.key === "Tab") {
      const f = [...sheet.querySelectorAll("button:not([disabled]):not([hidden]), textarea, summary, a[href]")].filter((n) => n.getClientRects().length);
      if (!f.length) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && (document.activeElement === first || document.activeElement === sheet.querySelector("#sg-title"))) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });
  sheet.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    const a = b.dataset.act;
    if (a === "close") close();
    else if (a === "trouble") { fromSteps = true; show("trouble"); }
    else if (a === "steps") show("steps");
    else if (a === "dis") importPreset(b);
    else if (a === "go") go(b.dataset.kind, b);
    else if (a === "check") go("check");
  });
  sheet.addEventListener("submit", searchTrouble);
  addEventListener("dp-lang", () => { if (sheet && !sheet.hidden) render(); paintOffer(); });
}
const bar = (title, back = "") => `<header class="sg-bar">${back}<h2 id="sg-title" tabindex="-1">${esc(title)}</h2><button type="button" class="sg-btn" data-act="close">${esc(T().close)}</button></header>`;
function render() {
  sheet.dataset.view = view;
  if (view === "steps") renderSteps(); else renderTrouble();
}
function renderSteps() {
  const t = T(), english = api.lang() === "en", media = progress?.media ?? discMedia();
  const doc = (href, label) => `<a class="sg-link" href="${esc(href)}" target="_blank" rel="noopener">${esc(label)}</a>`;
  sheet.innerHTML = `${bar(L(firstDisc.title(media)))}
  <div class="sg-scroll"><div class="sg-plan" data-disc="${media}">
    <div class="sg-lead"><p class="sg-why">${esc(L(firstDisc.why(media)))}</p><p class="sg-need">${esc(L(firstDisc.need(media)))}</p><p>${esc(L(firstDisc.after))}</p></div>
    <ol class="sg-discs">${threeDiscs({}, media).steps.map((s, i) => `<li data-step="${s.id}">${stepArt[s.id](api.lang())}
      <div><h3>${s.optional ? "" : `<span class="sg-no" aria-hidden="true">${i + 1}</span>`}${esc(L(s.title))}<span class="sg-mark"></span></h3>
      <p class="sg-time">${esc(L(s.time))}</p><p class="sg-body">${esc(L(s.body))}</p>${s.optional ? `<button type="button" class="sg-link" data-act="check" hidden>${esc(L(s.go))}</button>` : ""}</div></li>`).join("")}</ol>
    <nav class="sg-more"><button type="button" class="sg-link" data-act="trouble">${esc(t.trouble)}</button>
      ${doc(firstDiscURL(english), firstDiscLabel(english))}${doc(learnURL(english), learnLabel(english))}
      <button type="button" class="sg-link" data-act="dis">${esc(L(disShortcut.button))}</button><span class="sg-miss" role="status"></span></nav>
  </div></div>
  <footer class="sg-foot"><p class="sg-stop" role="status"></p><button type="button" class="sg-btn sg-primary" data-act="go" disabled>${esc(t.reading)}</button></footer>`;
  paintImport();
  if (progress) paintSteps(); else readState();
}
function renderTrouble() {
  const t = T();
  sheet.innerHTML = `${bar(t.trouble, fromSteps ? `<button type="button" class="sg-btn" data-act="steps">${esc(t.back)}</button>` : "")}
  <div class="sg-scroll"><div class="sg-trouble" id="sg-trouble-sec">
    ${lookArt(t.look)}
    <div><ol class="sg-checks">${troubleChecks.map((c) => `<li><h3>${esc(L(c.title))}</h3><p>${esc(L(c.body))}</p>${c.reburn ? `<p><b>${esc(t.why)}</b>${esc(L(c.reburn))}</p>` : ""}</li>`).join("")}</ol>
      <p>${esc(L(troubleNote))}</p></div>
    <form id="sg-search" class="sg-search"><h3>${esc(t.searchH)}</h3>
      <label for="sg-query">${esc(t.search)}</label>
      <textarea id="sg-query" name="query" rows="2" required></textarea>
      <button type="submit" class="sg-btn">${esc(t.go)}</button>
      <div class="sg-search-results" role="status"></div>
    </form>
  </div></div>`;
}
function show(next) { view = next; render(); $("#sg-title").focus(); }
async function searchTrouble(event) {
  event.preventDefault();
  const form = event.target;
  const output = form.querySelector(".sg-search-results"), button = form.querySelector("button");
  const query = form.elements.query.value.trim();
  if (button.disabled || !query) return;
  button.disabled = true;
  output.textContent = L({ zh: "搜索中…", en: "Searching…" });
  try {
    const { message, results } = await api.backend.request("/api/troubleshoot", { query, lang: api.lang() });
    if (message) {
      output.textContent = message;
    } else {
      const confidence = L({ zh: "可信度", en: "Confidence" });
      const manual = L({ zh: "手册", en: "Manual" });
      const linked = results.find(result => result.id === form.dataset.trouble);
      output.innerHTML = `<ol class="sg-checks">${(linked ? [linked] : results).map((result) => `<li>
        <h4>${esc(result.cause)}</h4><p>${confidence} ${Math.round(result.confidence * 100)}%</p>
        <ul>${result.steps.map((step) => `<li>${esc(step)}</li>`).join("")}</ul>
        ${result.commands.map((command) => `<p><code>${esc(command)}</code></p>`).join("")}
        <p>${manual} <code>${esc(result.manual)}</code></p></li>`).join("")}</ol>`;
    }
  } catch (error) {
    const lang = api.lang();
    showError(output,explain(error,lang,{fallback:{
      text:L({zh:"排障搜索没有完成。",en:"The troubleshooting search did not finish."}),
      next:L({zh:"检查本机网页服务，或缩短日志后重试。",en:"Check the local web service or shorten the log and search again."}),
    }}),lang);
  } finally {
    button.disabled = false;
  }
}
async function paintImport() {
  const btn = $("[data-act=dis]");
  const ok = await loadModule("./presetio.js", import.meta.url).then((m) => m.ready()).catch(() => false);
  if (!sheet.hidden && btn?.isConnected) { btn.disabled = !ok; $(".sg-miss").textContent = ok ? "" : L(disShortcut.missing); }
}
async function importPreset(btn) {
  const m = await loadModule("./presetio.js", import.meta.url).catch(() => null);
  if (!m?.open(btn)) $(".sg-miss").textContent = L(disShortcut.missing);
}
async function go(kind, button) {
  if (kind === "refresh") { button.disabled = true; readState(); return; }
  const { batch, media } = progress;
  close();
  if (kind === "picture" || kind === "check" && !batch) { api.newWork?.(batch || undefined); return; }
  const cal = await loadModule("./calibrate.js", import.meta.url);
  if (kind === "check") cal.checkDiscForBatch(api, batch);
  else cal.start(api, { item: { kind: "new", row: media, name: "", mid: "", s: "new" } });
}
function enter(next, from) {
  if (!sheet) return false;
  if (sheet.hidden) { opener = from ?? document.activeElement; fromSteps = false; progress = null; }
  else fromSteps ||= view === "steps";
  sheet.hidden = false;
  show(next);
  return true;
}
export const open = (from) => enter("steps", from);
export const openTrouble = (from) => enter("trouble", from);
export function close() {
  if (!sheet || sheet.hidden) return;
  token++; sheet.hidden = true;
  store.set(SEEN, "1"); paintOffer();
  // the lobby's line is rebuilt when the guide closes, so the opener may be gone: go to its new button
  const back = opener?.isConnected ? opener : document.querySelector("#lobby-guide button") ?? document.getElementById("settings");
  back?.focus?.();
}
export const isOpen = () => !!sheet && !sheet.hidden;

// The lobby's line under the greeting, and the settings menu's row: both open the same sheet.
function paintOffer() {
  const line = document.getElementById("lobby-guide");
  if (line) {
    const t = T();
    line.innerHTML = `${seen() ? "" : `<span>${esc(t.offer)}</span> `}<button type="button">${esc(t.open)}</button>`;
    line.querySelector("button").onclick = (e) => open(e.currentTarget);
  }
  const row = document.getElementById("set-guide");
  if (row) {
    const t = T();
    row.querySelector("span").textContent = t.settingsRow;
    const b = row.querySelector("button"); b.textContent = t.settingsOpen; b.onclick = (e) => { e.stopPropagation(); const gear = document.getElementById("settings"); gear?.click(); open(gear); };
  }
}
export function init(homeApi) {
  api = homeApi;
  build();
  document.addEventListener("click", event => {
    const link = event.target.closest("a[data-trouble][data-query]");
    if (!link || !openTrouble(link)) return;
    event.preventDefault();
    const form = $("#sg-search");
    form.dataset.trouble = link.dataset.trouble;
    form.elements.query.value = link.dataset.query.slice(0, 4000);
    form.elements.query.addEventListener("input", () => { delete form.dataset.trouble; }, {once: true});
    form.scrollIntoView();
    form.elements.query.focus({preventScroll: true});
    form.requestSubmit();
  });
  paintOffer();
  return { open, close };
}
