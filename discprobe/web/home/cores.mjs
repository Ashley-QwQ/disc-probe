// "How many cores": one setting for the jobs that keep the processor busy (reading photos, making a burn file).
// It lives in Settings; the photo page and the preview carry a small line that opens it there. Kept in this
// browser only, and sent with a job only once a number was chosen: without one the core uses its own default.
import {jobCores} from './handshake.mjs';

const KEY = 'dp-cores';
// Jobs that write no disc and have work to share out. The core ignores cores where a disc is written.
const JOBS = new Set(['photo', 'image', 'checkdisc', 'gratingcard', 'random', 'holo-text-export']);
// Measured: 12 photos on a 12-thread computer took 127 s four at a time and 119 s six at a time.
const PHOTO_GAIN_ENDS = 6;

/** {max, photo, image} from the core, or null: an older core, or a computer with a single core. */
export function coresRange() {
  const range = jobCores();
  return Number.isInteger(range?.max) && range.max > 1 ? range : null;
}
/** The number chosen here, or null for automatic. */
export function coresChoice() {
  const range = coresRange();
  if (!range) return null;
  let n; try { n = Number(localStorage.getItem(KEY)); } catch { return null; }
  return Number.isInteger(n) && n > 0 ? Math.min(n, range.max) : null;
}
export function setCores(n) {
  try { n ? localStorage.setItem(KEY, String(n)) : localStorage.removeItem(KEY); } catch { /* storage unavailable: automatic */ }
  globalThis.dispatchEvent?.(new Event('dp-cores'));
}
export function withCores(payload) {
  const n = JOBS.has(payload?.action) ? coresChoice() : null;
  return n ? {...payload, cores:n} : payload;
}

export function coresWords(lang, n = coresChoice(), range = coresRange()) {
  const zh = lang === 'zh';
  return {
    title: zh ? '用几个核心' : 'Cores to use',
    value: n ? (zh ? `${n} 个` : `${n}`) : zh ? '自动（推荐）' : 'Automatic (recommended)',
    // the setting, not a claim about a job that may already be running with another number
    entry: zh ? `用几个核心：${n ? `${n} 个` : '自动'}` : `Cores: ${n ?? 'automatic'}`,
    auto: zh ? '自动' : 'Auto',
    reset: zh ? '改回自动' : 'Back to automatic',
    note: [
      !n && range ? (zh ? `自动时读照片用 ${range.photo} 个，生成刻录文件用 ${range.image} 个。` : `Automatic uses ${range.photo} for reading photos and ${range.image} for making burn files.`) : '',
      n > PHOTO_GAIN_ENDS ? (zh ? `读照片用到 ${PHOTO_GAIN_ENDS} 个以上，基本不再变快。` : `Reading photos hardly gets faster above ${PHOTO_GAIN_ENDS}.`) : '',
      zh ? '调高会快一些，但电脑可能变卡。内存不够时，会自动少读几张照片。' : 'More is somewhat faster, but the computer may feel slow. When memory is short, fewer photos are read at once.',
    ].filter(Boolean).join(zh ? '' : ' '),
    next: zh ? '改了从下一次开始用，正在跑的不变。' : 'A change applies from the next job; one already running stays as it is.',
  };
}

/** Paint the row in Settings (index.html #set-cores); wires it up the first time. */
export function paintCores(row, lang) {
  const range = coresRange();
  row.hidden = !range;
  if (!range) return;
  const n = coresChoice(), w = coresWords(lang, n, range), part = name => row.querySelector(`[data-cores="${name}"]`);
  const slider = part('slider'), reset = part('reset');
  if (!row.dataset.ready) {
    row.dataset.ready = 'true';
    slider.addEventListener('input', () => setCores(slider.valueAsNumber));
    reset.addEventListener('click', () => { setCores(null); slider.focus(); });
  }
  part('title').textContent = w.title;
  part('value').textContent = w.value;
  // the first stop is automatic, so the slider has one more stop than the computer has cores
  slider.max = range.max; slider.value = n ?? 0;
  slider.setAttribute('aria-valuetext', w.value);
  slider.style.setProperty('--range-pct', `${(n ?? 0) / range.max * 100}%`);
  part('low').textContent = w.auto; part('high').textContent = range.max;
  reset.textContent = w.reset; reset.style.visibility = n ? '' : 'hidden';
  part('note').textContent = w.note; part('next').textContent = w.next;
}

/** The small line on the photo page and the preview: what is set now; a click opens the setting. Null when hidden. */
export function coresEntry(lang, open) {
  if (!coresRange()) return null;
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'cores-entry'; b.dataset.lang = lang;
  b.textContent = coresWords(lang).entry;
  b.addEventListener('click', event => { event.stopPropagation(); open(b); });
  return b;
}
globalThis.addEventListener?.('dp-cores', () => {
  for (const b of globalThis.document?.querySelectorAll('.cores-entry') ?? []) b.textContent = coresWords(b.dataset.lang).entry;
});
