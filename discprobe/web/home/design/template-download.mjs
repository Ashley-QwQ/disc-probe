import { CELLS } from "./export-rules.mjs";
import { lampPose } from "./lamp-pose.mjs";

export const GRID_PNG_LIMIT = 256 * 2 ** 20;
export const templateWords = lang => lang === 'en' ? {
  download: 'Download template', pitch: 'Grid pitch', prepare: 'Preparing…',
  import: 'Import template artwork', importing: 'Reading template artwork…',
  noGeometry: 'Choose a batch with geometry first.', badPitch: 'Choose 5, 10 or 20 µm.',
  failed: 'Template download failed.', badArtwork: 'Use a full-size template PNG (6,000, 12,000 or 24,000 px square).',
  tooBig: 'Template PNGs can be up to 256 MiB. Try higher PNG compression at the same size.',
  files: 'Blank PNG and separate guide', large: size => `One open layer uses ${size} GiB before app overhead.`,
  changed: batch => `The batch record “${batch}” is no longer available. Select the correct record in the disc library and try again.`,
  capacity: (batch, requested, limit) => `“${batch}” requests ${requested} sectors. ${limit == null ? 'Its geometry refused that count.' : `Its geometry holds ${limit} sectors.`} In the disc library, replace this record with a measurement or preset for the correct batch, then retry.`,
} : {
  download: '下载模板', pitch: '格距', prepare: '正在准备…',
  import: '导入模板作品', importing: '正在读取模板作品…',
  noGeometry: '请先为这件作品选择有几何的盘批次', badPitch: '请选择 5、10 或 20 µm。',
  failed: '模板下载失败。', badArtwork: '请选择完整的模板 PNG（6000、12000 或 24000 像素见方）。',
  tooBig: '单张模板 PNG 最大 256 MiB。可保持尺寸，提高 PNG 压缩级别后再试。',
  files: '透明底稿 + 独立引导层', large: size => `打开一层约占 ${size} GiB，另计软件开销。`,
  changed: batch => `批次记录「${batch}」已不可用。请在盘库选正确的记录后再试。`,
  capacity: (batch, requested, limit) => `「${batch}」请求 ${requested} 扇区。${limit == null ? '这条几何记录无法使用这个扇区数。' : `这条几何记录的容量是 ${limit} 扇区。`}请在盘库把这条记录换为对应批次的测量记录或预设，再试一次。`,
};

export function templateRequest(work, grid, lang = 'en') {
  const t = templateWords(lang);
  const geo = work.item?.geo || work.item?.preset || work.geo;
  if (!geo) throw Object.assign(new Error(t.noGeometry), {display:t.noGeometry});
  const request = { geo, media: work.media,
    ...(work.item?.sectors ? { sectors: work.item.sectors } : {}),
    ...(work.item?.id?.startsWith('preset:') ? { preset_id: work.item.id.slice(7) } : {}) };
  if (grid === undefined) return request;
  if (!Object.hasOwn(CELLS, grid)) throw Object.assign(new Error(t.badPitch), {display:t.badPitch});
  const {camera, flash, rotate, delta_scale} = lampPose(work);
  const batch = work.item?.mid || work.item?.name;
  return { ...request, grid, pose: [...camera, ...flash].join(','), rotate,
    ...(batch ? { batch } : {}), ...(delta_scale === undefined ? {} : { delta_scale }) };
}

export function templateDetails(grid, lang) {
  const side = CELLS[grid], t = templateWords(lang);
  const pixels = side.toLocaleString(lang === 'en' ? 'en' : 'zh-CN');
  return `${pixels} × ${pixels} px · ${t.files}` +
    (grid === 5 ? ` · ${t.large((4 * side ** 2 / 2 ** 30).toFixed(2))}` : '');
}

const sourceOf = row => row?.geo || row?.preset;
const postTemplate = (fetcher, payload) => fetcher('/api/template', {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
});

// The current core returns a reason without counts. Its 256 px legacy template
// (discprobe/template.py: export_files) reports the capacity when sectors is omitted.
async function geometryCapacity(fetcher, {geo, media, preset_id}) {
  const response = await postTemplate(fetcher, {geo, media, preset_id, size:256});
  if (!response.ok) return null;
  const bytes = await response.arrayBuffer(), zip = new DataView(bytes), decoder = new TextDecoder();
  for (let pos = 0; pos + 30 <= zip.byteLength && zip.getUint32(pos, true) === 0x04034b50;) {
    const size = zip.getUint32(pos + 18, true), nameSize = zip.getUint16(pos + 26, true);
    const start = pos + 30 + nameSize + zip.getUint16(pos + 28, true);
    if (start + size > zip.byteLength || zip.getUint16(pos + 6, true) & 8) return null;
    const name = decoder.decode(new Uint8Array(bytes, pos + 30, nameSize));
    if (name === 'README.txt' && zip.getUint16(pos + 8, true) === 8 && zip.getUint32(pos + 22, true) <= 16384) {
      const stream = new Blob([new Uint8Array(bytes, start, size)]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
      const readme = await new Response(stream).text();
      return Number(readme.match(/^(?:DVD|CD|BD) · (\d+) sectors · /m)?.[1]) || null;
    }
    pos = start + size;
  }
  return null;
}

export async function requestTemplate(work, grid, lang, fetcher = fetch) {
  const t = templateWords(lang);
  const catalogue = await fetcher('/api/catalogue', {cache:'no-store'}).then(response =>
    response.ok ? response.json() : null).catch(() => null);
  const row = catalogue?.[work.media];
  const batch = work.item?.name || work.item?.mid || work.item?.id || work.geo;
  if (Array.isArray(row) && work.item?.id && !['new', 'unset'].includes(work.item.kind)) {
    const matches = row.filter(item => item.id === work.item.id);
    const fresh = matches.find(item => sourceOf(item) === sourceOf(work.item)) ??
      (matches.length === 1 ? matches[0] : null);
    if (!sourceOf(fresh)) throw Object.assign(new Error(t.changed(batch)), {display:t.changed(batch)});
    work = {...work, item:fresh};
  } else if (Array.isArray(row) && work.geo) {
    const fresh = row.find(item => sourceOf(item) === work.geo);
    if (fresh) work = {...work, item:fresh};
  }
  const payload = templateRequest(work, grid, lang);
  const response = await postTemplate(fetcher, payload);
  if (response.ok) return response;
  const error = await response.json().catch(() => ({}));
  if (error.code !== 'template_capacity' && !/sectors exceed this batch capacity/i.test(error.error ?? '')) {
    throw new Error(error.error || response.statusText || t.failed);
  }
  const requested = error.requested_sectors ?? payload.sectors;
  const limit = error.capacity_sectors ?? await geometryCapacity(fetcher, payload).catch(() => null);
  const display = value => value?.toLocaleString(lang === 'en' ? 'en' : 'zh-CN');
  throw Object.assign(new Error(t.capacity(work.item?.name || batch || payload.geo, display(requested) ?? '—', display(limit))), {original:error.error, code:'template_capacity'});
}

export async function downloadTemplate(work, button, notify, grid, lang) {
  const label = button.textContent;
  const t = templateWords(lang);
  try {
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    button.textContent = t.prepare;
    const response = await requestTemplate(work, grid, lang);
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement('a');
    const name = response.headers.get('Content-Disposition')?.match(/filename\*=UTF-8''([^;]+)/i)?.[1];
    link.href = url;
    link.download = name ? decodeURIComponent(name) : 'disc-template.zip';
    document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  } catch (error) {
    notify(Object.assign(error, {display:error.display || (error.code === "template_capacity" ? error.message : undefined)}));
  } finally {
    button.disabled = false; button.removeAttribute('aria-busy'); button.textContent = label;
  }
}

// Read PNG metadata without asking the browser to decode a 24,000 px texture.
export async function gridArtworkPitch(file, explicit = false) {
  const data = new DataView(await file.slice(0, 64 * 1024).arrayBuffer());
  if (data.byteLength < 33 || data.getUint32(0) !== 0x89504e47 ||
      data.getUint32(4) !== 0x0d0a1a0a || data.getUint32(12) !== 0x49484452) return null;
  const width = data.getUint32(16), height = data.getUint32(20);
  const grid = Number(Object.keys(CELLS).find(pitch => CELLS[pitch] === width));
  if (!grid || width !== height) return null;
  if (explicit || new RegExp(`^dp_template_${grid}um_`, 'i').test(file.name)) return grid;
  for (let offset = 33; offset + 12 <= data.byteLength;) {
    const length = data.getUint32(offset), type = data.getUint32(offset + 4);
    if (type === 0x49444154 || offset + 12 + length > data.byteLength) break; // IDAT
    if (type === 0x70485973 && length === 9 && data.getUint8(offset + 16) === 1) { // pHYs
      const ppm = 1e6 / grid;
      if (Math.abs(data.getUint32(offset + 8) - ppm) <= 1 &&
          Math.abs(data.getUint32(offset + 12) - ppm) <= 1) return grid;
    }
    offset += 12 + length;
  }
  return null;
}
