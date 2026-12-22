// "Break up the check disc's rings": the core's checkdisc --dsv-safe, for a drive whose check-disc burns keep
// stopping at the same place. Off until ticked. The four places that make a DVD check disc share the choice, and
// it is kept only while the page is open, so nobody carries it into a later disc without seeing it.
import {hasCapability} from './handshake.mjs';

let on = false;
export const ringsOffered = media => media === 'dvd' && hasCapability('checkdisc-dsv-safe');
/** Extra args for a checkdisc job: nothing at all unless ticked, so the usual disc stays as it was. */
export const ringsArgs = media => on && ringsOffered(media) ? {dsv_safe:true} : {};
export const setRings = value => { on = !!value; };

export function ringsWords(lang) {
  return lang === 'zh'
    ? {label:'打散检查盘的圆环（试验）', note:'刻检查盘总停在同一处时再勾选，不一定管用。'}
    : {label:'Break up the check disc’s rings (experimental)', note:'Only if check-disc burns keep stopping at the same place. It may not help.'};
}
export function ringsHTML(lang, media = 'dvd') {
  if (!ringsOffered(media)) return '';
  const w = ringsWords(lang);
  return `<label class="chk check-safe"><input type="checkbox" data-check-safe ${on ? 'checked' : ''}><span>${w.label}<small>${w.note}</small></span></label>`;
}
/** For a place that stays on the page (the library): fill it once per language, then only follow the choice. */
export function paintRings(host, show, lang) {
  host.hidden = !show || !ringsOffered('dvd');
  if (host.hidden) return;
  if (host.dataset.lang !== lang) { host.innerHTML = ringsHTML(lang); host.dataset.lang = lang; }
  host.querySelector('input').checked = on;
}
globalThis.document?.addEventListener?.('change', e => { if (e.target?.matches?.('[data-check-safe]')) setRings(e.target.checked); });
