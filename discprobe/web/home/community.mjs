import {explain, showError} from './kit/errors.mjs';
// Community hints never select a batch or a geometry. Only an explicit import writes.
export const resultText = (value, zh = true) => ({
  worked: zh ? '有人报告有效' : 'reported working',
  partly: zh ? '有人报告部分有效' : 'reported partly working',
  failed: zh ? '有人用这组失败了' : 'reported failed',
  unknown: zh ? '结果未确认' : 'outcome unconfirmed',
})[value] || (zh ? '结果未确认' : 'outcome unconfirmed');

export function safeGithub(value) {
  if (typeof value !== 'string' || value.length > 600 || /[\s\\]/.test(value)) return false;
  try { const u = new URL(value); return u.protocol === 'https:' && u.host === 'github.com' && !u.username && !u.password && !u.search; }
  catch { return false; }
}
export function notice(entry, zh = true, {author = true} = {}) {
  const s = entry.source, from = s.kind === 'dis_builtin' ? `DIS ${s.version}` : `DIS ${zh ? '社区' : 'community'}${author && s.author ? ' ' + s.author : ''}`;
  const span = entry.measured_span_mm?.join('–');
  return zh ? `来自 ${from}，不是 DP 测的；${span ? `${span} mm` : '没有实测范围'}；这批盘还没确认。`
    : `From ${from}; not measured by DP; ${span ? `${span} mm measured` : 'no measured range'}; this batch is unconfirmed.`;
}
// Drives and posts write a MID with a dye note after a middle dot ("MCC 004 · AZO"); compare the code only.
export const midCode = (value) => String(value || '').split(/[·•]/)[0].trim().replace(/\s+/g, ' ').toLowerCase();
const discs = entry => [entry.disc, ...(entry.also || []).map(source => source.disc).filter(Boolean)];
const available = (entry, media, includeFailed) => (!media || entry.media === media)
  && (includeFailed || entry.result !== 'failed');

// Keep the measured suffix rules in step with discprobe/community.py.
const ringFamilies = {
  'DR5F6O-PW104': 'L610S|17E',
  'CPDR47G-CSMWP03-1239': '393T(?:1317|1411|1501)|39M00005|V601|AS114',
  'CPDR47G-CSMWP03-6849': '49B00013|49CA(?:0108|0304|0308|0316)',
  'CPDR47G-CSMWP03-6813': '13AA0578',
  'ZE5788-DVR-J47F4': '88AA0806',
  'CMDR47G-CFMWM03-0237': 'M424|L110',
  'CMDR47G-CFMWM03-5001': '651BH603',
  'OPTODISC-516S 010': '010220|011004',
  'RFD80M-79243': '80W1',
};
const ringKey = value => {
  const key = (value || '').replace(/[\s\u001c-\u001f\u0085\-‐‑‒–—―−﹣－]+/g, '');
  return /^[A-Za-z0-9.]*[A-Za-z0-9][A-Za-z0-9.]*$/.test(key) ? key.toUpperCase() : '';
};
const ringPatterns = Object.entries(ringFamilies).map(([prefix, suffix]) =>
  [prefix, new RegExp(`^${ringKey(prefix)}(?:${suffix})?$`)]);
const ringStems = Object.keys(ringFamilies).map(ringKey);
const confusables = ['0O', '1IL', '2Z', '5S', '6G', '8B'];

export function ringCodePrefix(value) {
  const key = ringKey(value);
  if (key === 'ZE6778CDRA80A' || key === 'ZE6778CDRA80AAZO') return '';
  if (value === 'UL0505100 (next serial digit varies)') return 'UL0505100';
  if (key === 'DVDR111102S1') return '111102-S1';
  return ringPatterns.find(([, pattern]) => pattern.test(key))?.[0] || (key ? value.trim() : '');
}
const prefixKey = value => ringKey(ringCodePrefix(value));
export function sameRingCode(left, right) {
  const key = prefixKey(left);
  return Boolean(key) && key === prefixKey(right);
}
function ringAlternatives(raw, key) {
  const alternatives = new Set();
  for (const [i, char] of Array.from(raw).entries()) {
    const group = confusables.find(group => group.includes(char)) || '';
    for (const other of group) {
      if (other !== char) {
        const variant = raw.slice(0, i) + other + raw.slice(i + 1);
        alternatives.add(prefixKey(variant) || variant);
      }
    }
  }
  alternatives.delete(key);
  return alternatives;
}
function uncertainRing(raw, value, alternatives) {
  const key = prefixKey(value), other = ringKey(value) || key;
  return (Math.min(raw.length, other.length) >= 5 && (raw.startsWith(other) || other.startsWith(raw)))
    || ringStems.some(stem => raw.startsWith(stem) && other.startsWith(stem))
    || alternatives.has(key || other);
}
export function listRingCodes(entries, {media, mid, includeFailed = false} = {}) {
  const code = midCode(mid), choices = new Map();
  for (const entry of entries) {
    if (!available(entry, media, includeFailed)) continue;
    const seen = new Set();
    for (const disc of discs(entry)) {
      if (code && midCode(disc.mid) !== code) continue;
      const prefix = ringCodePrefix(disc.ring_code), key = ringKey(prefix);
      if (!key || seen.has(key)) continue;
      seen.add(key);
      if (!choices.has(key)) choices.set(key, {prefix, count: 0});
      choices.get(key).count++;
    }
  }
  return [...choices.keys()].sort().map(key => choices.get(key));
}
export function ringCodeResults(entries, {ringCode, media, mid, includeFailed = false} = {}) {
  const key = prefixKey(ringCode), code = midCode(mid);
  const raw = ringKey(ringCode) || key;
  const groups = {mid_and_ring: [], ring_only: [], uncertain_ring: [], mid_without_ring: [], different_ring: []};
  if (!raw) return groups;
  const alternatives = ringAlternatives(raw, key);
  const eligible = entries.filter(e => available(e, media, includeFailed));
  eligible.sort((a, b) => a.id < b.id ? -1 : Number(a.id > b.id));
  for (const entry of eligible) {
    const sources = discs(entry), sameMid = sources.filter(d => code && midCode(d.mid) === code);
    if (key && sameMid.some(d => key === prefixKey(d.ring_code))) groups.mid_and_ring.push(entry);
    else if (sameMid.some(d => uncertainRing(raw, d.ring_code, alternatives))) groups.uncertain_ring.push(entry);
    else if (sameMid.some(d => d.ring_code?.trim())) groups.different_ring.push(entry);
    else if (key && sources.some(d => key === prefixKey(d.ring_code))) groups.ring_only.push(entry);
    else if (sameMid.length) groups.mid_without_ring.push(entry);
  }
  return groups;
}
export function suggestRingCodes(entries, {ringCode, ...filters} = {}) {
  const key = prefixKey(ringCode);
  const alternatives = ringAlternatives(ringKey(ringCode) || key, key);
  return listRingCodes(entries, filters).filter(({prefix}) => alternatives.has(ringKey(prefix)));
}
export const ringCodeText = (zh = true) => ({
  mid_and_ring: zh ? 'MID 和圈码前段都相同' : 'Same MID and ring-code prefix',
  ring_only: zh ? '圈码前段相同' : 'Same ring-code prefix',
  uncertain_ring: zh ? '圈码只对上一部分，可能是同一种，也可能不是。先核对盘上的字，再短测确认。'
    : 'The ring codes only partly match. These may be the same kind of disc. Check the markings, then confirm with a short measurement.',
  mid_without_ring: zh ? 'MID 相同，对方没写圈码，几何可能完全不同。'
    : 'Same MID, no reported ring code. The spiral may be completely different.',
  different_ring: zh ? '圈码不同，几何可能完全不同，不要用这份参数。'
    : 'Different ring code. The spiral may be completely different. Do not use these settings.',
  check: zh ? '先用这批盘里已经刻有普通数据的一张做一次 geo 短测，核对螺旋后再用这份参数。'
    : 'Before using these settings, run a short geo measurement on an ordinary data disc already recorded from your batch and compare the spiral.',
  skip: zh ? '圈码看不清或没有，可以跳过。MID 相同的盘，几何可能完全不同。'
    : 'If the code is missing or hard to read, skip it. Discs with the same MID can have completely different spirals.',
  unreliable: zh ? '这个圈码无法可靠匹配。请核对盘上的字，或按 MID 查找。'
    : 'This ring code cannot be matched reliably. Check it or search by MID.',
  suggest: prefix => zh ? `是不是 ${prefix}？请对照盘上的字确认。` : `Could the code be ${prefix}? Check it on the disc.`,
});

export function matches(entries, {media, mid, sectors, includeFailed = false, ringCode} = {}) {
  if (ringCode?.trim()) {
    const groups = ringCodeResults(entries, {ringCode, media, mid, includeFailed});
    return [...groups.mid_and_ring, ...groups.ring_only, ...groups.uncertain_ring, ...groups.mid_without_ring];
  }
  const code = midCode(mid);
  return entries.filter(e => {
    if (!available(e, media, includeFailed)) return false;
    return discs(e).some(d => code && midCode(d.mid) === code || sectors != null && d.capacity_sectors === sectors);
  }).sort((a,b) => {
    const midRank = e => discs(e).some(d => code && midCode(d.mid) === code) ? 0 : 1;
    const sectorRank = e => discs(e).some(d => sectors != null && d.capacity_sectors === sectors) ? 0 : 1;
    return midRank(a) - midRank(b) || sectorRank(a) - sectorRank(b) || a.id.localeCompare(b.id);
  });
}
export async function receive({refresh = false, fetcher = fetch, signal} = {}) {
  const r = await fetcher(`/api/community${refresh ? '?refresh=1' : ''}`, {method:'GET',cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer',signal});
  if (!r.ok) throw Error((await r.json().catch(() => null))?.error || `HTTP ${r.status}`);
  const raw = await r.text();
  if (raw.length > 2 * 1024 * 1024) throw Error('community response too large');
  const value = JSON.parse(raw);
  if (value.feed?.format !== 'dp-community' || value.feed?.version !== 1 || !Array.isArray(value.feed.entries)
      || value.count !== value.feed.entries.length || !['network','cache','bundled'].includes(value.from)
      || value.feed.entries.some(e => !safeGithub(e.source?.url) || !e.disc || !Array.isArray(e.also)
        || e.also.some(s => !safeGithub(s.url)))) throw Error('invalid community response');
  return value;
}
// A MID names the dye maker's product; a sector count is shared by most discs of one standard
// (nearly every DVD-R has the same one). So a MID match, when there is one, is the only hint; a
// capacity-only match is offered as weaker evidence and says so.
export function hint(entries, identity, zh = true) {
  const code = String(identity?.mid || '').trim();
  const byMid = code ? matches(entries, {...identity, sectors: null, ringCode: null}) : [];
  const rows = byMid.length ? byMid : matches(entries, {...identity, mid: null, ringCode: null});
  if (!rows.length) return null;
  const counts = [...new Set(rows.map(e => resultText(e.result,zh)))].join(zh ? '、' : ', ');
  const source = notice(rows[0], zh, {author: rows.length === 1});
  const what = byMid.length ? (zh ? `同 MID 的社区记录 ${rows.length} 条` : `${rows.length} community records with this MID`)
    : (zh ? `容量相同的社区记录 ${rows.length} 条（不一定是同一种盘）` : `${rows.length} community records with this capacity (not necessarily the same disc)`);
  return {rows, byMid: byMid.length > 0, text: zh ? `${what} · ${counts}。${source}` : `${what} · ${counts}. ${source}`};
}
// What a hub ring code says about the records, in reading order. lines: the closest records, each with the rows to
// link; rest: how many others there are and why they are weaker, or (a different code) not to be used; check: the short
// measurement to run first; suggest: prefixes one lookalike character away; fallback: nothing found, the MID hint stays.
export function ringHint(entries, identity, ringCode, zh = true) {
  const t = ringCodeText(zh), filters = {media: identity?.media, mid: identity?.mid, ringCode};
  const groups = ringCodeResults(entries, filters), suggest = suggestRingCodes(entries, filters).map(choice => choice.prefix);
  const tell = tier => {
    const rows = groups[tier], counts = [...new Set(rows.map(e => resultText(e.result,zh)))].join(zh ? '、' : ', ');
    const many = zh ? `${rows.length} 条，${counts}` : `${rows.length} ${rows.length === 1 ? 'record' : 'records'}, ${counts}`;
    const said = zh ? /。$/.test(t[tier]) : /\.$/.test(t[tier]);     // a sentence of its own, or a label for the count
    return {tier, rows, text: said ? `${many}${zh ? '。' : '. '}${t[tier]}` : zh ? `${t[tier]}：${many}。` : `${t[tier]}: ${many}.`};
  };
  const near = ['mid_and_ring','ring_only','uncertain_ring'].filter(tier => groups[tier].length);
  const main = near.length ? near : groups.mid_without_ring.length ? ['mid_without_ring'] : [];
  const rest = ['mid_without_ring','different_ring'].filter(tier => groups[tier].length && !main.includes(tier))
    .map(tier => `${zh ? `另有 ${groups[tier].length} 条：` : `${groups[tier].length} more: `}${t[tier]}`);
  const lines = main.map(tell), found = lines.length + rest.length > 0;
  if (lines.length) lines[0].text += `${zh ? '' : ' '}${notice(lines[0].rows[0], zh, {author: lines[0].rows.length === 1})}`;
  const none = near.length ? '' : !ringCodePrefix(ringCode) ? t.unreliable
    : found ? (zh ? '没有圈码相同的记录。' : 'No records with this ring code.')
    : (zh ? '社区里还没有这个圈码的记录。' : 'The community has no records with this ring code yet.');
  return {none, lines, rest, check: lines.length ? t.check : '', suggest, fallback: !found};
}
export function mountList(parent, got, {zh = true, onImported, fetcher = fetch} = {}) {
  const el = (tag,cls,text) => {const n = document.createElement(tag); n.className = cls; if (text != null) n.textContent = text; return n;};
  const section = el('section','fx-col fx-community');
  section.append(el('h3','fx-sect',zh ? '社区提示' : 'Community hints'));
  const from = {network:'联网',cache:'上次的',bundled:'程序自带'};
  section.append(el('p','fx-byline',`${got.date} · ${got.count} · ${zh ? from[got.from] : got.from}`));
  const label = el('label','fx-note',zh ? '盘类型 ' : 'Disc type '), select = el('select','fx-btn');
  for (const media of ['cd','dvd','bd']) {const o = el('option','',media.toUpperCase()); o.value = media; select.append(o);}
  label.append(select); section.append(label);
  const failedLabel = el('label','fx-note'), failed = el('input',''); failed.type = 'checkbox';
  failedLabel.append(failed,document.createTextNode(zh ? ' 也看失败记录' : ' Include failed reports')); section.append(failedLabel);
  const list = el('div',''); section.append(list);
  function paint() {
    list.replaceChildren();
    for (const row of got.feed.entries.filter(e => e.media === select.value && (failed.checked || e.result !== 'failed'))) {
      const detail = el('details','fx-story'), summary = el('summary','',`${row.disc.brand || row.id} · ${resultText(row.result,zh)}`);
      detail.append(summary,el('p','fx-byline',`${row.id} · ${row.source.author || 'DIS'} · ${row.source.date} · ${row.confidence}`),
        el('p','',notice(row,zh)),el('p','',row.result_notes),
        el('p','fx-note',[row.disc.mid,row.disc.type,row.disc.ring_code,row.disc.capacity_sectors,row.drive,row.speed].filter(Boolean).join(' · ')),
        el('pre','fx-note',JSON.stringify(row.parameters,null,2)));
      for (const s of [row.source,...row.also]) {
        if (!safeGithub(s.url)) continue;
        const a = el('a','fx-btn',[s.kind === 'dis_builtin' ? `DIS ${s.version}` : (zh ? '原帖' : 'Original post'),s.author,s.disc?.brand,s.result ? resultText(s.result,zh) : ''].filter(Boolean).join(' · '));
        a.href=s.url; a.target='_blank'; a.rel='noopener noreferrer'; detail.append(a);
      }
      const button = el('button','fx-btn',zh ? '导入预设库（只当起点）' : 'Import as a starting point'); button.type='button';
      const status = el('p','fx-note'); status.setAttribute('role','status');
      button.addEventListener('click',async () => {
        button.disabled=true; status.textContent=zh ? '正在导入…' : 'Importing…';
        try {
          const r=await fetcher('/api/community',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:row.id})});
          const result=await r.json(); if (!r.ok || result.error) throw Error(result.error || `HTTP ${r.status}`);
          if (!result.written?.length && !result.duplicates?.length) throw Error(result.entries?.[0]?.issues?.join('; ') || 'Import refused');
          globalThis.dispatchEvent(new Event('dp-catalogue-changed')); await onImported?.(result);
          status.textContent=(zh ? '已进预设库。' : 'Saved in preset library. ') + notice(row,zh);
        } catch(e) {showError(status,explain(e,zh ? 'zh' : 'en'),zh ? 'zh' : 'en');}
        finally {button.disabled=false;}
      });
      detail.append(button,status); list.append(detail);
    }
    if (!list.children.length) list.append(el('p','fx-note',zh ? '没有这类记录。' : 'No records of this type.'));
  }
  select.addEventListener('change',paint); failed.addEventListener('change',paint); paint(); parent.append(section);
  return section;
}
