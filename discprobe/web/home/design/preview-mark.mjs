// A small "Preview" mark for effects not yet verified on a burned disc (grating group, small action, 3D text).
const WORDS = {
  zh: {tag: '预览', note: '还没实刻验证过，效果以实盘为准。'},
  en: {tag: 'Preview', note: 'Not yet verified on a burned disc; the real disc decides.'},
};

export const previewWords = lang => WORDS[lang] ?? WORDS.zh;

export function previewTag(lang) {
  const w = previewWords(lang);
  return `<small class="preview-tag" title="${w.note}">${w.tag}</small>`;
}

export function previewNote(lang) {
  const w = previewWords(lang);
  return `<p class="note quiet preview-note">${previewTag(lang)} ${w.note}</p>`;
}
