import {loadModule} from "./kit/load-module.mjs";
import {navigation, routeFrom} from './navigation.mjs';

// IndexedDB holds portable .discdesign text (including images); History state only holds small route IDs.
const db = () => new Promise((resolve, reject) => {
  const r = indexedDB.open('dp-navigation', 1);
  r.onupgradeneeded = () => r.result.createObjectStore('views');
  r.onsuccess = () => resolve(r.result); r.onerror = () => reject(r.error);
});
async function stored(id, value) {
  const database = await db();
  try {
    return await new Promise((resolve, reject) => {
      const tx = database.transaction('views', value === undefined ? 'readonly' : 'readwrite');
      const r = value === undefined ? tx.objectStore('views').get(id) : tx.objectStore('views').put(value, id);
      tx.oncomplete = () => resolve(r.result); tx.onerror = () => reject(tx.error);
    });
  } finally { database.close(); }
}
// A work's text is many MB (its pictures as base64), and one Blob of it all holds the page for about 30 ms, on every
// click. So it is encoded a megabyte at a time with the page free in between; at once when the page is going away.
export async function textBlob(text, step = 1 << 20) {
  const parts = [];
  for (let from = 0, to; from < text.length; from = to) {
    to = Math.min(text.length, from + step);
    if (to < text.length && (text.charCodeAt(to - 1) & 0xfc00) === 0xd800) to--;      // never cut a surrogate pair
    parts.push(new Blob([text.slice(from, to)]));
    if (to < text.length && !document.hidden) await new Promise(r => setTimeout(r));
  }
  return new Blob(parts, {type: 'application/json'});
}
export async function install(api, {setHome, calibration}) {
  const root = document.documentElement, $ = api.$;
  const requested = routeFrom(location.hash);
  // Desktop windows share a persistent profile for this workspace. Resume only a saved
  // snapshot; opening a normal browser tab still starts at its own requested route.
  const desktop = new URLSearchParams(location.search).get('desktop') === '1';
  const last = desktop && !requested && await stored('desktop:last').catch(() => null);
  // A new window has no Back entries from the previous window.
  const previous = history.state?.dpNav || (last && {id: last.id, view: last.view});
  const attached = root.dataset.mode === 'cal';
  const initial = attached && previous?.view !== 'cal' ? {id: crypto.randomUUID(), view: 'cal'}
    : previous || {id: crypto.randomUUID(), view: requested || root.dataset.mode || root.dataset.home || 'lobby'};
  const workEntry = calibration && await stored(`calibration:${calibration}`).catch(() => null);
  if (workEntry) {
    const {form} = await stored(workEntry).catch(() => null) || {};
    if (form) (await loadModule('./calibrate.js', import.meta.url)).restoreWorkReturn(({batch}) => api.newWork(batch, form));
  }
  const read = () => root.dataset.mode || root.dataset.home || 'lobby';
  let persist = Promise.resolve(), controller, internalAction = false, captures = 0;
  const written = new Map();                             // entry -> the newest capture stored for it
  async function capture(entry) {
    const view = entry.view, place = api.current(), turn = ++captures;
    const snap = {view, col: place.col, batch: place.item?.id};
    if (view === 'newplan') snap.form = (await loadModule('./newplan.js', import.meta.url)).navigationState();
    if (view === 'cal') snap.photo = (await loadModule('./calibrate.js', import.meta.url)).navigationState?.() || null;
    let project;
    if (['design', 'preview', 'burn'].includes(view)) {
      try {
        const actions = (await loadModule('./design.js', import.meta.url)).editorActions();
        snap.plan = actions.state();
        // The serializer reads the active plan. Finish before any restore changes it.
        snap.name = snap.plan.name;
        snap.work = snap.plan.work;
        snap.dirty = snap.plan.dirty;
        project = await actions.projectText();
      } catch {}
      if (view !== 'design') snap.preview = (await loadModule('./preview.js', import.meta.url)).navigationState();
    }
    const portable = {...snap}; delete portable.plan;
    if (portable.preview) {
      const state = snap.preview.state;
      // A running task owns DOM/AbortController objects; keep it live in memory, never clone/replay it.
      portable.preview = snap.preview.context?.imageWork?.() && !state?.checkIso ? undefined
        : {state: state?.phase === 'making' ? {phase: 'idle'} : state};
    }
    if (portable.form) portable.form = {...portable.form, file: portable.form.file};
    if (project) portable.text = await textBlob(project);
    persist = persist.catch(() => {}).then(async () => {
      if (written.get(entry.id) > turn) return;            // a later capture of this view got here first
      written.set(entry.id, turn);
      await stored(entry.id, portable);
      if (desktop && controller.current().id === entry.id) await stored('desktop:last', {id: entry.id, view});
    });
    persist.catch(e => console.error('navigation snapshot', e));
    return snap;
  }
  async function dismiss() {
    const mode = root.dataset.mode;
    if (mode === 'newplan') (await loadModule('./newplan.js', import.meta.url)).suspendNavigation();
    else if (mode === 'preview') (await loadModule('./preview.js', import.meta.url)).leave(false);
    else if (mode === 'cal') (await loadModule('./calibrate.js', import.meta.url)).suspendNavigation();
    else if (mode === 'burn') (await loadModule('./burn.js', import.meta.url)).leave();
    else if (mode) {
      // Existing owners perform their cleanup, save/return handling and animation.
      internalAction = true;
      try { $('back').click(); } finally { internalAction = false; }
      for (let n = 0; root.dataset.mode === mode && n < 120; n++) await new Promise(r => setTimeout(r, 25));
      if (root.dataset.mode === mode) throw Error('Page is still handling its Back action');
    }
  }
  async function restore(entry, live) {
    await persist.catch(() => {});
    const saved = live || await stored(entry.id).catch(() => null) || {};
    // The app's Back owner may already have restored its form/callback context.
    if (read() === entry.view) return;
    await dismiss();
    if (saved.col && ['dvd', 'cd', 'bd'].includes(saved.col)) {
      const list = api.catalogue(saved.col), item = list.find(i => i.id === saved.batch);
      api.goTo(saved.col, Math.max(0, list.indexOf(item)));
    }
    const view = entry.view;
    if (view === 'lobby' || view === 'library') { setHome(view); return; }
    if (view === 'newplan') { await (await loadModule('./newplan.js', import.meta.url)).start(api, {resume: saved.form}); return; }
    if (view === 'cal') {
      const calibrate = await loadModule('./calibrate.js', import.meta.url);
      if (saved.photo?.geo) {
        // back to that batch's photo page, with Back leading to the batch in the library as before
        // (the page itself stands at the drive, so the batch is looked up under the disc's own kind)
        const item = api.catalogue(saved.photo.media).find(i => i.id === saved.photo.batch) || null;
        calibrate.photograph(api, {item, media: saved.photo.media, geo: saved.photo.geo, capacitySectors: saved.photo.capacitySectors,
          burnCheck:saved.photo.burnCheck, discId:saved.photo.discId, saved:saved.photo.saved, returnTo: () => {
          if (item) api.goTo(...api.locate(item));
          setHome('library');
        }});
        return;
      }
      calibrate.start(api, {keep: true}); return;
    }
    if (view === 'presets') { (await loadModule('./presetio.js', import.meta.url)).open(); return; }
    if (view === 'pastworks') { await (await loadModule('./pastworks.js', import.meta.url)).start(api); return; }
    if (view === 'faxnews') { await (await loadModule('./faxnews.js', import.meta.url)).start(api); return; }
    if (['design', 'preview', 'burn'].includes(view)) {
      const design = await loadModule('./design.js', import.meta.url);
      if (saved.plan) design.start(api, {plan: saved.plan, fly: false});
      else {
        design.start(api, {newPlan: true, fly: false, name: saved.name, noDisc: !saved.batch});
        if (saved.text) await design.editorActions().openProject(new File([saved.text], `${saved.name || 'recovered'}.discdesign`), null, saved.work, saved.dirty);
      }
      if (view !== 'design' && !$('next').disabled) {
        internalAction = true;
        try { $('next').click(); } finally { internalAction = false; }
        for (let n = 0; root.dataset.mode !== 'preview' && n < 120; n++) await new Promise(r => setTimeout(r, 25));
        await (await loadModule('./preview.js', import.meta.url)).resumeNavigation(api, saved.preview);
        // Only opens the confirmation page. No press-and-hold or job is replayed.
        if (view === 'burn' && !$('next').disabled) {
          internalAction = true;
          try { $('next').click(); } finally { internalAction = false; }
        }
      }
    }
  }
  // Keep the requested view before navigation replaces an unrecognised/empty hash.
  history.replaceState({...history.state, dpNav: initial}, '');
  controller = navigation({read, capture, restore, status: value => {root.dataset.navigation = value;}, observe: fn => {
    new MutationObserver(fn).observe(root, {attributes: true, attributeFilter: ['data-mode', 'data-home']});
  }});
  // A fresh tab can attach to the same backend job. Link it to the form's existing snapshot.
  api.rememberCalibrationWork = job => {
    const {id, view, parent} = controller.current();
    const draft = parent?.view === 'newplan' ? parent.id : id === initial.id ? workEntry : null;
    if (view !== 'cal' || !draft) return;
    persist = persist.catch(() => {}).then(() => stored(`calibration:${job}`, draft));
    persist.catch(e => console.error('calibration work snapshot', e));
  };
  let timer;
  const saveSoon = () => { clearTimeout(timer); timer = setTimeout(() => controller.save(), 120); };
  for (const type of ['input', 'change', 'pointerup', 'keyup']) document.addEventListener(type, saveSoon, true);
  document.addEventListener('dp-image-work-saved', () => controller.save());
  document.addEventListener('click', event => {
    if (internalAction) return;
    if (controller.busy() && event.target.closest?.('#back, #next')) { event.preventDefault(); event.stopImmediatePropagation(); return; }
    if (event.target.closest?.('#back')) controller.requestBack();
    controller.save(); saveSoon();
  }, true);
  addEventListener('pagehide', () => controller.save());
  // A running calibration attached by startup takes precedence over a stale URL.
  if (root.dataset.mode === 'cal') controller.save();
  else await controller.start(initial);
  controller.save();
  root.dataset.navigation = 'ready';
  return controller;
}
