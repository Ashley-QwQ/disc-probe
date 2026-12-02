// discprobe/works.py Store._name counts Unicode code points and rejects C0 controls.
export const MAX_WORK_NAME = 256;
const spaces = /^[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/gu;
export const trimWorkName = name => name.replace(spaces, '');

export function workNameError(name, lang) {
  const en = lang === 'en';
  if (typeof name !== 'string' || !trimWorkName(name)) return en ? 'Enter a work name.' : '请填写作品名。';
  if (/[\x00-\x1f]/u.test(name)) return en ? 'Remove control characters from the work name.' : '请去掉作品名中的控制字符。';
  if (Array.from(name).length > MAX_WORK_NAME) return en ? `Use at most ${MAX_WORK_NAME} characters for the work name.` : `作品名最多 ${MAX_WORK_NAME} 字。`;
  return '';
}

export function copyWorkName(name, suffix, lang) {
  const invalid = workNameError(name, lang);
  if (invalid) throw new Error(invalid);
  const room = MAX_WORK_NAME - Array.from(suffix).length;
  return trimWorkName(Array.from(name).slice(0, room).join('')) + suffix;
}
