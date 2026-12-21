// Older images the core clears after making a new one, and making a cleared one again (API 1.17, iso-recipes).
import {hasCapability} from './handshake.mjs';

export const size = bytes => bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${Math.max(1, Math.round(bytes / 1e6))} MB`;
// One sentence, or null when nothing was cleared.
export function cleanupWords(cleanup, lang) {
  const n = cleanup?.count;
  if (!(n > 0)) return null;
  const freed = cleanup.bytes > 0 ? size(cleanup.bytes) : null;
  return lang === 'en'
    ? `Removed ${n} older image${n > 1 ? 's' : ''}${freed ? ` and freed ${freed}` : ''}. The burn records are still there, and ${n > 1 ? 'the images' : 'the image'} can be made again when needed.`
    : `删掉了 ${n} 份旧镜像${freed ? `，腾出 ${freed}` : ''}。刻盘记录还在，需要时能重新生成。`;
}
// What a finished image job cleared. A failure to read it never fails the image.
export async function jobCleanup(backend, job) {
  if (!job || !hasCapability('iso-recipes')) return null;
  try {
    const found = (await backend.request(`/api/jobs/${job}`)).result?.iso_cleanup;
    return found?.count > 0 ? found : null;
  } catch { return null; }
}
export const remakeWords = lang => lang === 'en' ? {
  cleared: 'This image was cleared and can be made again.', remake: 'Make it again', making: 'Making it again',
  match: 'Same as the image burned then. Ready to burn.', burn: 'Go to burn',
  mismatch: (then, now) => `The new image differs from the one burned then, so it cannot be burned${then && now && then !== now ? ` (made by version ${then}, now ${now})` : ''}. Open the work and make a new burn file.`,
} : {
  cleared: '这份镜像已清理，可以重新生成。', remake: '重新生成', making: '正在重新生成',
  match: '和当时刻的一样，可以刻了。', burn: '去刻录',
  mismatch: (then, now) => `做出来的和当时刻的不一样，不能刻${then && now && then !== now ? `（当时是 ${then} 版，现在是 ${now} 版）` : ''}。打开作品，重新做一份刻录文件。`,
};
// 'cleared' when the core can make this image again, else null (the file is there, or was never the core's to clear).
export async function clearedImage(backend, path) {
  try { await backend.request(`/api/iso?path=${encodeURIComponent(path)}`); return null; }
  catch (error) { return error.code === 'iso_cleaned' ? 'cleared' : null; }
}
// selection: {work, record} or {job}. Resolves to the core's comparison; a mismatch is an answer, not an error.
export async function remake(backend, selection, onProgress = () => {}) {
  const {job} = await backend.request('/api/iso-regenerate', selection);
  onProgress({job});
  return followRemake(backend, job, onProgress);
}
export async function followRemake(backend, job, onProgress = () => {}) {
  try {
    return await backend.follow(job, e => { if (e.type === 'progress') onProgress({job, fraction: e.fraction}); });
  } catch (error) {
    if (error.result?.status === 'mismatch') return error.result;
    throw error;
  }
}
