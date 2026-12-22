// Saving a design into the works library (Ctrl+S on the design page). The design page hands over the
// .discdesign text and a way to draw the 512 px disc picture; this files it under the plan's work,
// making the work on the first save. A 409 means another window saved the same work since this page
// last loaded or saved it: the person chooses to overwrite it or to keep both.

import {copyWorkName, workNameError} from "./work-name.mjs";

const SAY = {
  zh: {
    title: "另一个窗口改过这件作品", body: (n) => `“${n}”在这一页上次保存之后，又在别处保存过。`,
    overwrite: "用这一页覆盖", copy: "另存为新作品", cancel: "先不保存",
    saved: (n) => `已存进作品库：${n}`, copied: (n) => `已另存为新作品：${n}`, copySuffix: "（另存）",
    failed: "没能存进作品库：", thumb: "作品已保存，缩略图没有传上去。",
  },
  en: {
    title: "Another window changed this work", body: (n) => `“${n}” was saved somewhere else after this page last saved it.`,
    overwrite: "Overwrite with this page", copy: "Save as a new work", cancel: "Don't save yet",
    saved: (n) => `Saved to the library: ${n}`, copied: (n) => `Saved as a new work: ${n}`, copySuffix: " (copy)",
    failed: "Could not save to the library: ", thumb: "Saved; the picture did not upload.",
  },
};
export const sayings = (lang) => SAY[lang === "en" ? "en" : "zh"];

// plan.work: { id, updated_at } once the plan lives in the library.
// Returns { work, note } after a save, or null when the person cancelled a conflict.
// Saves of one plan run one after another: a second Ctrl+S while the first is on its way would otherwise send
// the stamp the first is about to replace and meet its own save as a conflict (or make the work twice).
const inflight = new WeakMap();
export function saveToLibrary(options) {
  const { plan } = options, before = inflight.get(plan) ?? Promise.resolve();
  const run = before.catch(() => {}).then(() => saveOnce(options));
  inflight.set(plan, run);
  run.finally(() => { if (inflight.get(plan) === run) inflight.delete(plan); }).catch(() => {});
  return run;
}
async function saveOnce({ client, plan, text, thumb, name, lang = "zh", ask = askConflict }) {
  const s = sayings(lang);
  let note = s.saved(name), work;
  const fresh = async (n = name) => {
    const issue = workNameError(n, lang);
    if (issue) throw new Error(issue);
    return client.create({ name: n, media: plan.media });
  };
  let target = plan.work?.id ? plan.work : null, ifMatch = target?.updated_at ?? null;
  if (!target) { work = await fresh(); target = work; ifMatch = work.updated_at; }
  try {
    work = await client.saveDesign(target.id, text, ifMatch);
  } catch (e) {
    if (e.status === 404) {                       // moved to the bin elsewhere: keep this as a new work
      work = await fresh(); work = await client.saveDesign(work.id, text, work.updated_at);
    } else if (e.status === 409) {
      const choice = await ask({ name, lang });
      if (choice === "overwrite") {
        const now = await client.get(target.id);
        work = await client.saveDesign(target.id, text, now.updated_at);
      } else if (choice === "copy") {
        work = await fresh(copyWorkName(name, s.copySuffix, lang));
        work = await client.saveDesign(work.id, text, work.updated_at);
        note = s.copied(work.name);
      } else return null;
    } else throw e;
  }
  plan.work = { id: work.id, updated_at: work.updated_at };
  try {
    const blob = await thumb?.();
    if (blob) {
      const after = await client.putThumb(work.id, blob);
      // the contract does not say whether a picture moves updated_at; follow it if it does
      if (after?.updated_at) plan.work.updated_at = after.updated_at;
    }
  } catch { note += " " + s.thumb; }
  return { work: { ...work, updated_at: plan.work.updated_at }, note };
}

// After an ISO was made for the plan's work (the image job ran with `work`, so the core has recorded it and
// set iso_ready): note the geometry it was really made with, and follow the stamps the core moved, unless
// someone else saved the work meanwhile (then the next Ctrl+S rightly asks). Only called on success.
const OURS = new Set(["iso", "burn", "thumbnail", "thumb"]);
export function relativeGeo(geo) {
  if (typeof geo !== "string" || !geo) return null;
  const g = geo.replace(/\\/g, "/");
  return /:/.test(g) || g.startsWith("/") || g.split("/").includes("..") ? null : g;   // the core takes only data-root paths
}
export async function afterISO({ client, plan, before, geo }) {
  const id = plan.work?.id;
  if (!id) return null;
  let work = await client.get(id);
  const since = Date.parse(before ?? "");
  const others = (work.history ?? []).some((e) => Date.parse(e.time ?? e.at ?? "") > since && !OURS.has(e.type));
  const geoRun = relativeGeo(geo);
  if (geoRun && work.geo_run !== geoRun) work = { ...work, ...(await client.patch(id, { geo_run: geoRun }).catch(() => ({}))) };
  if (!others && plan.work.updated_at === before) plan.work.updated_at = work.updated_at;
  return work;
}

// The overwrite-or-copy question, as a modal dialog on the glass. Esc or the backdrop cancels.
let styled = false;
export function askConflict({ name, lang = "zh", doc = document } = {}) {
  const s = sayings(lang);
  if (!styled) {
    styled = true;
    const css = doc.createElement("style");
    css.textContent = `.pw-conflict{max-width:min(460px,calc(100vw - 32px));padding:22px 24px;border:0;border-radius:8px;
  background:var(--paper);color:var(--ink);box-shadow:var(--glass-edge),var(--glass-desk);font:var(--fs-body)/1.55 var(--font)}
.pw-conflict::backdrop{background:rgb(0 0 0 / .32)}
.pw-conflict h2{margin:0 0 6px;font-size:var(--fs-sub);font-weight:800;font-stretch:110%}.pw-conflict p{margin:0 0 18px;color:var(--ink-2)}
.pw-conflict div{display:flex;flex-wrap:wrap;gap:10px}
.pw-conflict button{min-height:44px;padding:0 16px;border:1px solid var(--rule-strong);border-radius:4px;background:none;color:var(--ink);font:600 var(--fs-body) var(--font);cursor:pointer}
.pw-conflict button:hover{border-color:var(--copper);color:var(--copper-text)}
.pw-conflict button:focus-visible{outline:2px solid var(--copper);outline-offset:2px}
.pw-conflict button.primary{background:var(--ink);color:var(--paper);border-color:var(--ink)}
.pw-conflict button.primary:hover{background:var(--copper);border-color:var(--copper);color:var(--paper)}`;
    doc.head.append(css);
  }
  const d = doc.createElement("dialog");
  d.setAttribute("closedby", "any");
  d.className = "pw-conflict"; d.setAttribute("aria-labelledby", "pw-conflict-title");
  const h = doc.createElement("h2"), p = doc.createElement("p"), row = doc.createElement("div");
  h.id = "pw-conflict-title"; h.textContent = s.title; p.textContent = s.body(name);
  const button = (label, value, primary = false) => {
    const b = doc.createElement("button"); b.type = "button"; b.textContent = label; b.value = value;
    if (primary) b.className = "primary";
    b.addEventListener("click", () => d.close(value)); return b;
  };
  // keeping both is the safe choice and comes first; overwriting loses the other window's save
  row.append(button(s.copy, "copy", true), button(s.overwrite, "overwrite"), button(s.cancel, ""));
  d.append(h, p, row); doc.body.append(d);
  return new Promise((resolve) => {
    d.addEventListener("close", () => { resolve(d.returnValue || null); d.remove(); }, { once: true });
    if (!("closedBy" in (doc.defaultView?.HTMLDialogElement?.prototype ?? {}))) {
      d.addEventListener("click", (e) => { if (e.target === d) d.close(""); });
    }
    d.showModal(); row.firstElementChild.focus();
  });
}
