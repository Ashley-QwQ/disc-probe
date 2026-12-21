import {hasCapability} from './handshake.mjs';

const route = '/api/import-data';
const labels = {
  zh: {
    title: '从旧版本导入作品、预设和测量记录',
    dismiss: '不用了', candidate: '附近的旧文件夹', manual: '手填旧文件夹路径',
    preview: '预览导入', confirm: '导入', close: '关闭', version: '版本未知',
    loading: '正在核对文件…', copying: '正在复制并核对文件…',
    plan: (n, size, free) => `将写入 ${n} 个文件（${size}），可用空间 ${free}。`,
    done: (n, size) => `已复制或合并 ${n} 个文件（${size}），并逐个核对。`,
    details: '文件明细', space: '可用空间不足。', import_busy: '请先关闭占用文件夹的其他服务，或等任务完成后重试。',
    import_changed: '预览后文件有变动，请重新预览。',
    import_path: '请选择包含旧数据的另一文件夹。', import_link: '无法导入指向其他位置的链接。',
    import_verify: '有文件未能复制或通过核对。请检查错误详情后重新预览。',
    failed: '导入操作未完成。', copy: '复制', skip: '相同，已跳过', merge: '合并条目', rename: '保留两份',
    keep: '保留当前条目', linked: '跳过链接或特殊文件',
  },
  en: {
    title: 'Import works, presets and measurement records from an older version',
    dismiss: 'No thanks', candidate: 'Nearby old folders', manual: 'Enter the old folder path',
    preview: 'Preview import', confirm: 'Import', close: 'Close', version: 'Unknown version',
    loading: 'Checking files…', copying: 'Copying and verifying files…',
    plan: (n, size, free) => `Will write ${n} files (${size}). ${free} available.`,
    done: (n, size) => `Copied or merged and verified ${n} files (${size}).`,
    details: 'File details', space: 'There is not enough free space.',
    import_busy: 'Close the other service using the folder or wait for the running task, then try again.',
    import_changed: 'Files changed after the preview. Preview the import again.',
    import_path: 'Choose a separate folder containing old data.', import_link: 'Linked paths cannot be imported.',
    import_verify: 'A file could not be copied or verified. Check the error details and preview again.',
    failed: 'The import operation did not finish.', copy: 'Copy', skip: 'Identical, skipped', merge: 'Merge entries',
    rename: 'Keep both', keep: 'Keep current entry', linked: 'Skip link or special file',
  },
};

export async function init(api, lobby) {
  if (api.backend.mock || !hasCapability('data-import')) return;
  const request = payload => api.backend.request(route, payload);
  const data = await request();
  if (!data.empty || !data.candidates.length) return;
  const words = () => labels[api.lang() === 'en' ? 'en' : 'zh'];
  const locale = () => api.lang() === 'en' ? 'en' : 'zh-CN';
  const size = bytes => {
    const units = ['B', 'KiB', 'MiB', 'GiB', 'TiB'];
    const index = bytes > 0 ? Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024))) : 0;
    return `${new Intl.NumberFormat(locale(), {maximumFractionDigits: 1}).format(bytes / 1024 ** index)} ${units[index]}`;
  };
  const style = document.createElement('style');
  style.textContent = `
    #import-data-prompt { z-index: 2; width: max-content; max-width: calc(100% - 2 * var(--edge));
      display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 0 12px;
      box-sizing: border-box; pointer-events: auto; }
    #import-data-prompt button { color: inherit; }
    #import-data-prompt button:hover { background: transparent; }
    #import-data-dialog :is(select, input) { display: block; box-sizing: border-box; width: 100%;
      margin: 4px 0 12px; padding: 8px; min-height: 44px; font: inherit; color: var(--ink);
      background: var(--paper); border: 1px solid var(--rule-strong); border-radius: 4px; }
    #import-data-dialog [role="status"] { overflow-wrap: anywhere; }
  `;
  document.head.append(style);
  const prompt = document.createElement('div');
  prompt.id = 'import-data-prompt';
  prompt.className = 'lb-toast on';
  prompt.dataset.capability = 'data-import';
  prompt.innerHTML = '<button type="button" class="kit-text-button" data-open></button><button type="button" class="kit-text-button" data-dismiss></button><span role="status"></span>';
  lobby.append(prompt);
  const dialog = document.createElement('dialog');
  dialog.id = 'import-data-dialog';
  dialog.className = 'dp-removal';
  dialog.setAttribute('aria-labelledby', 'import-data-title');
  dialog.innerHTML = `
    <h2 id="import-data-title"></h2>
    <label><span data-candidate></span><select></select></label>
    <label><span data-manual></span><input type="text" autocomplete="off" spellcheck="false"></label>
    <p role="status"></p>
    <details hidden><summary></summary><ul></ul></details>
    <form method="dialog">
      <button value="preview"></button><button value="import" disabled></button><button value="close"></button>
    </form>`;
  document.body.append(dialog);
  const find = selector => dialog.querySelector(selector);
  const open = prompt.querySelector('[data-open]');
  const dismiss = prompt.querySelector('[data-dismiss]');
  const select = find('select'), input = find('input'), status = find('[role="status"]');
  const details = find('details'), list = find('ul');
  const preview = find('[value="preview"]'), confirm = find('[value="import"]'), close = find('[value="close"]');
  let report = null, busy = false, done = false, error = null, operation = '';
  const source = () => input.value.trim() || select.value;

  function paint() {
    const w = words();
    open.textContent = find('h2').textContent = w.title;
    dismiss.textContent = w.dismiss;
    find('[data-candidate]').textContent = w.candidate;
    find('[data-manual]').textContent = w.manual;
    preview.textContent = w.preview;
    confirm.textContent = w.confirm;
    close.textContent = w.close;
    find('summary').textContent = w.details;
    select.disabled = input.disabled = busy || done;
    preview.disabled = busy || done || !source();
    confirm.disabled = busy || done || !report?.enough_space || !report.required_bytes && !report.files.some(row => row.action !== 'skip');
    close.disabled = busy;
    if (busy) status.textContent = operation === 'import' ? w.copying : w.loading;
    else if (error) status.textContent = `${w[error.code] || w.failed} ${error.message}`;
    else if (done) status.textContent = w.done(report.written_files, size(report.written_bytes));
    else if (report) {
      status.textContent = w.plan(report.files.filter(row => row.action !== 'skip').length,
        size(report.required_bytes), size(report.free_bytes)) + (report.enough_space ? '' : ' ' + w.space);
    } else status.textContent = '';
    const rows = report ? [
      ...report.files.map(row => `${w[row.action]} · ${row.source}${row.target === row.source ? '' : ' → ' + row.target} · ${size(row.bytes)}`),
      ...report.catalogue_conflicts.map(row => `${w.keep} · ${row.path} · ${row.key}`),
      ...report.skipped_paths.map(path => `${w.linked} · ${path}`),
    ] : [];
    list.replaceChildren(...rows.map(text => {
      const item = document.createElement('li');
      item.textContent = text;
      return item;
    }));
    details.hidden = !rows.length;
    if (report?.files.some(row => row.action === 'rename') || report?.catalogue_conflicts.length) details.open = true;
  }

  function language() {
    const selected = select.value;
    select.replaceChildren(...data.candidates.map(row => new Option(
      `${row.path} · ${row.version || words().version} · ${new Date(row.modified * 1000).toLocaleDateString(locale())} · ${size(row.bytes)}`, row.path)));
    if (selected) select.value = selected;
    paint();
  }
  function invalidate() { report = error = null; paint(); }
  function finishPrompt() { prompt.remove(); }
  language();
  addEventListener('dp-lang', language);
  select.addEventListener('change', () => { input.value = ''; invalidate(); });
  input.addEventListener('input', invalidate);
  open.addEventListener('click', () => dialog.showModal());
  dismiss.addEventListener('click', async () => {
    dismiss.disabled = true;
    try {
      await request({operation: 'dismiss'});
      finishPrompt();
      dialog.remove();
      style.remove();
      removeEventListener('dp-lang', language);
    } catch (err) {
      prompt.querySelector('[role="status"]').textContent = words()[err.code] || words().failed;
      dismiss.disabled = false;
    }
  });
  dialog.addEventListener('keydown', event => event.stopPropagation());
  dialog.addEventListener('cancel', event => { if (busy) event.preventDefault(); });
  find('form').addEventListener('submit', async event => {
    const action = event.submitter.value;
    if (action === 'close') return;
    event.preventDefault();
    if (busy || done || !source() || action === 'import' && confirm.disabled) return;
    const revision = report?.revision;
    report = error = null;
    operation = action;
    busy = true;
    paint();
    try {
      report = await request({operation, source: source(), ...(operation === 'import' ? {revision} : {})});
      done = operation === 'import';
      if (done) {
        finishPrompt();
        await api.syncState();
      }
    } catch (err) { error = err; }
    finally {
      busy = false;
      paint();
      (done ? close : report && !confirm.disabled ? confirm : preview).focus();
    }
  });
}
