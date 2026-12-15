import {HOLO_DEFAULT, HOLO_FONTS, frame, targetView, textFace, textSettings, usable} from './holo-text.mjs';
import {cancel as cancelJob, follow, request} from '../api.js';
import {withCores} from '../cores.mjs';
import {previewNote, previewTag} from './preview-mark.mjs';
import {sweep} from './sweep.mjs';

const words = {
  zh: {name:'立体字', add:'添加立体字', text:'文字', font:'字体', depth:'等效深度（mm）', parallax:'视差倍数',
    colour:'颜色', white:'限白', free:'不限颜色', solve:'求解预览', cancel:'取消求解', play:'来回播放', pause:'暂停',
    view:'视角', target:'目标', prediction:'模型预测，不是照片。两端视角会偏蓝或偏黄', fade:'各视角亮度', dark:'暗混铺背景',
    expand:'查看大图', close:'关闭大图', comparison:'立体字对照',
    area:'可用视角数 0–16。越暗，可用视角越少。', misplaced:'请把整幅立体字放在可用区域。',
    loading:'正在读取可用区域…', loadFailed:'读取可用区域失败。', waiting:'正在求解…', edited:'已修改，请重新求解。',
    noText:'请先输入文字。', level:'亮度上限', error:'相对亮度误差', missed:'未达到目标的视角', none:'无',
    files:'多视角镜像暂时不能带随盘文件。', making:'生成多视角镜像', defaultText:'立体\n文字'},
  en: {name:'3D text', add:'Add 3D text', text:'Text', font:'Font', depth:'Equivalent depth (mm)', parallax:'Parallax gain',
    colour:'Colour', white:'Limit to white', free:'Unrestricted colour', solve:'Solve preview', cancel:'Cancel solve',
    play:'Play back and forth', pause:'Pause', view:'View', target:'Target', prediction:'Model prediction, not a photo. End views drift blue or amber',
    expand:'View larger', close:'Close preview', comparison:'3D text comparison',
    fade:'Brightness by view', dark:'Dark mixed background', area:'Available views 0–16. Darker areas have fewer views.',
    misplaced:'Place the entire 3D text frame in a usable area.', loading:'Loading the usable area…',
    loadFailed:'Could not load the usable area.', waiting:'Solving…', edited:'Text changed. Solve the preview again.',
    noText:'Enter some text first.', level:'Brightness limit', error:'Relative luminance error', missed:'Views below target',
    none:'None', files:'Multiview images cannot carry files on the disc yet.', making:'Generate multiview image',
    defaultText:'Hello\nDisc'},
};

export async function runHoloJob(path, payload, {signal, onProgress = () => {}} = {}) {
  signal?.throwIfAborted();
  const {job} = await request(path, path === '/api/run' ? withCores(payload) : payload);
  const cancel = () => cancelJob(job).catch(() => {});
  signal?.addEventListener('abort', cancel, {once:true});
  if (signal?.aborted) cancel();
  try {
    onProgress({jobId:job, fraction:0});
    const progress = event => {
      if (event.type === 'progress') onProgress({...event, jobId:job});
    };
    let result;
    for (let retries = 0; ; ++retries) {
      try { result = await follow(job, progress); break; }
      catch (error) {
        signal?.throwIfAborted();
        if (!(error instanceof TypeError) || retries === 2) throw error;
        // Reconnect to the same job after a lost HTTP connection.
        await new Promise(resolve => setTimeout(resolve, 250));
      }
    }
    signal?.throwIfAborted();
    if (!result) throw new Error('No multiview result');
    return {job, ...result};
  } catch (error) {
    signal?.throwIfAborted();
    throw error.original ? new Error(error.original, {cause:error}) : error;
  } finally {
    signal?.removeEventListener('abort', cancel);
  }
}

export class HoloPanel {
  constructor(host) {
    this.host = host;
    this.results = new WeakMap();
    this.view = 8;
  }

  get t() { return words[this.host.lang()] ?? words.zh; }
  supported() { return this.host.plan().media === 'dvd' && this.host.supported(); }
  enabled() { return this.supported() && this.host.plan().pro; }

  async load() {
    if (this.model) return this.model;
    this.pending ??= request('/api/holo-text/coverage').then(model => {
      this.model = model;
      const map = document.createElement('canvas');
      map.width = map.height = model.side;
      const g = map.getContext('2d'), pixels = g.createImageData(model.side, model.side);
      model.counts.forEach((count, i) => { pixels.data[4 * i + 3] = Math.round(166 * (1 - count / 16)); });
      g.putImageData(pixels, 0, 0);
      this.map = map;
      return model;
    }).finally(() => { this.pending = null; });
    return this.pending;
  }

  canPlace(layer) { return !!this.model && usable(layer, this.model, this.host.rings()); }

  paint(g, v, inner, outer, force = false) {
    if (!this.map || (!force && (!this.element?.isConnected || !this.enabled()))) return;
    g.save();
    g.beginPath();
    g.arc(v.cx, v.cy, outer * v.s, 0, 2 * Math.PI);
    g.arc(v.cx, v.cy, inner * v.s, 0, 2 * Math.PI, true);
    g.clip('evenodd');
    g.drawImage(this.map, v.cx - 60.5 * v.s, v.cy - 60.5 * v.s, 121 * v.s, 121 * v.s);
    g.restore();
  }

  mountAdd(parent) {
    if (!parent) return;
    const t = this.t, plan = this.host.plan();
    parent.innerHTML = `<button class="sbtn" type="button" data-holo-add>${t.add} ${previewTag(this.host.lang())}</button>`;
    parent.firstElementChild.onclick = async () => {
      try {
        await this.load();
        if (this.host.plan() !== plan || !this.enabled()) return;
        const settings = {...HOLO_DEFAULT, text:t.defaultText};
        const picture = await textFace(settings);
        if (this.host.plan() === plan && this.enabled()) this.host.add(settings, picture);
      } catch (error) { this.host.error(error.message); }
    };
  }

  comparisonHTML() {
    const t = this.t;
    return `<div data-holo-preview>
      <div class="holo-comparison"><figure><figcaption>${t.target}</figcaption><canvas role="img" aria-label="${t.target}" hidden></canvas></figure>
      <figure><figcaption>${t.prediction}</figcaption><img hidden alt="${t.prediction}"></figure></div>
      <div class="holo-view-controls">
      <label><span>${t.view} <output data-holo-angle></output></span><input type="range" class="rng" min="0" max="15" step="1" data-holo-view disabled></label>
      <div class="holo-actions"><button class="sbtn" type="button" data-holo-play disabled>${t.play}</button></div></div></div>`;
  }

  mount(el) {
    if (!el) return;
    const t = this.t, plan = this.host.plan(), layer = this.host.layer(), config = layer.holo;
    el.innerHTML = `<div class="holo-actions"><button class="sbtn" type="button" data-holo-solve disabled>${t.solve}</button>
      <button class="sbtn" type="button" data-holo-cancel hidden>${t.cancel}</button>
      <button class="sbtn" type="button" data-holo-expand aria-haspopup="dialog" disabled>${t.expand}</button></div>
      ${previewNote(this.host.lang())}
      <progress max="1" value="0" hidden></progress><p class="note" role="status" data-holo-status></p>
      ${this.comparisonHTML()}
      <p class="note" data-holo-area>${this.model ? t.area : t.loading}</p>
      <div class="holo-inputs">
      <label>${t.text}<textarea rows="3" maxlength="120" data-holo="text"></textarea></label>
      <label>${t.font}<select class="sel" data-holo="font">${HOLO_FONTS.map(font => `<option>${font}</option>`).join('')}</select></label>
      <label>${t.depth}<input class="num" type="number" min="0" max="16" step="0.1" data-holo="depth"></label>
      <label>${t.parallax}<input class="num" type="number" min="0" max="1.5" step="0.05" data-holo="parallax"></label>
      <label>${t.colour}<select class="sel" data-holo="mode"><option value="white">${t.white}</option><option value="free">${t.free}</option></select></label>
      </div><label class="chk"><input data-holo-dark type="checkbox">${t.dark}</label>
      <details><summary>${t.fade}</summary><div class="holo-fades"></div></details>
      <dialog class="holo-dialog" aria-labelledby="holo-dialog-title">
      <header><h3 id="holo-dialog-title">${t.comparison}</h3><button class="sbtn" type="button" data-holo-close autofocus>${t.close}</button></header>
      ${this.comparisonHTML()}</dialog>`;
    this.element = el;
    const dialog = this.dialog = el.querySelector('dialog');
    const refresh = () => this.refresh();
    this.load().then(() => {
      if (this.element === el) { refresh(); this.host.draw(); }
    }, () => {
      if (this.element === el) el.querySelector('[data-holo-area]').textContent = t.loadFailed;
    });
    const expand = el.querySelector('[data-holo-expand]');
    expand.onclick = () => {
      this.positionDialog();
      dialog.showModal();
      refresh();
    };
    for (const picture of el.querySelectorAll(':scope > [data-holo-preview] :is(canvas, img)')) {
      picture.onclick = () => { expand.focus({preventScroll:true}); expand.click(); };
    }
    dialog.querySelector('[data-holo-close]').onclick = () => dialog.close();
    dialog.addEventListener('click', e => { if (e.target === dialog) dialog.close(); });
    dialog.addEventListener('close', () => { if (this.dialog === dialog) this.stop(); });
    const controls = [...el.querySelectorAll('[data-holo]')];
    for (const input of controls) {
      const key = input.dataset.holo;
      input.value = config[key];
      input.disabled = layer.locked;
      input.onchange = async () => {
        const next = textSettings({...layer.holo, [key]: input.type === 'number' ? input.valueAsNumber : input.value});
        if (input.type === 'number' && !input.checkValidity()) { input.value = layer.holo[key]; return; }
        if (this.model && !this.canPlace({...layer, holo:next}) && this.canPlace(layer)) {
          input.value = layer.holo[key];
          this.host.error(t.misplaced);
          return;
        }
        const picture = key === 'text' || key === 'font' ? await textFace(next, layer.w, layer.h) : null;
        if (this.host.plan() === plan && plan.layers.includes(layer)) this.host.change(layer, next, picture);
        refresh();
      };
    }
    const dark = el.querySelector('[data-holo-dark]');
    dark.checked = plan.holoDark === true;
    dark.onchange = () => this.host.dark(dark.checked);
    for (const preview of el.querySelectorAll('[data-holo-preview]')) {
      const slider = preview.querySelector('[data-holo-view]');
      slider.oninput = () => { this.view = slider.valueAsNumber; refresh(); };
      preview.querySelector('[data-holo-play]').onclick = () => this.play();
    }
    el.querySelector('[data-holo-solve]').onclick = () => this.solve(layer).catch(e => this.host.error(e.message));
    el.querySelector('[data-holo-cancel]').onclick = () => this.controller?.abort();
    refresh();
  }

  unmount() {
    if (!this.element) return;
    this.stop();
    if (this.dialog?.open) this.dialog.close();
    this.dialog = this.element = null;
    this.host.draw();
  }

  positionDialog() {
    if (!this.dialog) return;
    const {left, top, width, height} = this.host.bounds();
    for (const [key, value] of Object.entries({left, top, width, height})) {
      this.dialog.style.setProperty(`--holo-${key}`, `${value}px`);
    }
  }

  signature(layer) { return JSON.stringify([layer.holo, layer.x, layer.y, layer.width, layer.rot, layer.opacity]); }

  refresh() {
    const el = this.element, layer = this.host.layer(), model = this.model;
    if (!el?.isConnected || !layer?.holo || !model) return;
    const t = this.t;
    el.querySelector('[data-holo-area]').textContent = t.area;
    const settings = layer.holo;
    const fade = settings.fade ?? model.fades;
    const container = el.querySelector('.holo-fades');
    if (!container.children.length) {
      model.angles.forEach((angle, i) => {
        const label = document.createElement('label'), input = document.createElement('input');
        label.textContent = `${i + 1} · ${angle.toFixed(1)}°`;
        Object.assign(input, {type:'number', min:0, max:1, step:.05, value:fade[i], disabled:layer.locked});
        input.onchange = () => {
          const previous = layer.holo.fade ?? model.fades;
          if (!input.checkValidity() || !Number.isFinite(input.valueAsNumber)) { input.value = previous[i]; return; }
          const values = [...previous];
          values[i] = input.valueAsNumber;
          this.host.change(layer, {...layer.holo, fade:values});
          this.refresh();
        };
        label.append(input); container.append(label);
      });
    }
    const valid = this.canPlace(layer), result = this.results.get(layer);
    const saved = result?.key === this.signature(layer) ? result : null;
    el.querySelector('[data-holo-solve]').disabled = !valid || !settings.text.trim() || !!this.controller;
    el.querySelector('[data-holo-cancel]').hidden = !this.controller;
    const progress = el.querySelector('progress');
    progress.hidden = !this.controller;
    progress.value = this.progress ?? 0;
    let status = !valid ? t.misplaced : !settings.text.trim() ? t.noText : result && !saved ? t.edited : '';
    if (this.controller) status = t.waiting;
    else if (saved) {
      const r = saved.report, missing = r.views.flatMap((view, i) => view.below_target ? [i + 1] : []);
      const error = r.views[this.view].lum_abs_err_rel;
      status = `${t.level} ${r.brightness_limit.toPrecision(3)} · ${t.error} ${error == null ? '—' : `${(100 * error).toFixed(1)}%`} · ${t.missed} ${missing.join(', ') || t.none}`;
    }
    el.querySelector('[data-holo-status]').textContent = status;
    el.querySelector('[data-holo-expand]').disabled = !valid;
    const preview = el.querySelector('[data-holo-preview]'), canvas = preview.querySelector('canvas');
    if (valid) {
      const key = [layer.id, layer.width, layer.rot, settings.depth, settings.parallax, layer.version, this.view].join(':');
      if (canvas.dataset.key !== key) {
        targetView(layer, model, this.view, canvas);
        canvas.dataset.key = key;
      }
      canvas.style.filter = `brightness(${(fade[this.view] * layer.opacity) ** (1 / 2.2)})`;
    }
    this.updateComparison(preview, canvas, valid, saved);
    if (this.dialog.open) this.updateComparison(this.dialog.querySelector('[data-holo-preview]'), canvas, valid, saved);
  }

  updateComparison(preview, source, valid, saved) {
    const slider = preview.querySelector('[data-holo-view]');
    slider.value = this.view;
    slider.disabled = !valid;
    preview.querySelector('[data-holo-angle]').textContent = `${this.view + 1} / 16 · ${this.model.angles[this.view].toFixed(1)}°`;
    const play = preview.querySelector('[data-holo-play]');
    play.disabled = !valid || matchMedia('(prefers-reduced-motion: reduce)').matches;
    play.textContent = this.timer ? this.t.pause : this.t.play;
    const canvas = preview.querySelector('canvas');
    if (valid && canvas !== source) {
      if (canvas.dataset.key !== source.dataset.key) {
        canvas.width = source.width;
        canvas.height = source.height;
        canvas.getContext('2d').drawImage(source, 0, 0);
        canvas.dataset.key = source.dataset.key;
      }
      canvas.style.filter = source.style.filter;
    }
    canvas.hidden = !valid;
    const img = preview.querySelector('img');
    if (saved) {
      const src = `/api/holo-text/${saved.job}/prediction/${this.view}`;
      if (img.getAttribute('src') !== src) img.src = src;
    }
    img.hidden = !saved;
  }

  play() {
    if (this.timer) { this.stop(); return; }
    this.timer = sweep({low: 0, high: 15, at: () => this.view, show: view => {
      if (!this.element?.isConnected || !this.host.active() || !this.element.getClientRects().length ||
          matchMedia('(prefers-reduced-motion: reduce)').matches) { this.stop(); return; }
      this.view = view;
      this.refresh();
    }, done: () => this.stop()});
    this.refresh();
  }

  stop() {
    clearInterval(this.timer);
    this.timer = null;
    for (const button of this.element?.querySelectorAll('[data-holo-play]') ?? []) button.textContent = this.t.play;
  }

  async solve(layer, options = {}) {
    const model = await this.load();
    const key = this.signature(layer), prior = this.results.get(layer);
    if (prior?.key === key) return prior;
    if (!this.canPlace(layer)) throw new Error(this.t.misplaced);
    if (!layer.holo.text.trim()) throw new Error(this.t.noText);
    if (this.controller) throw new Error(this.t.waiting);
    const controller = new AbortController();
    this.controller = controller;
    const cancel = () => controller.abort();
    options.signal?.addEventListener('abort', cancel, {once:true});
    if (options.signal?.aborted) cancel();
    this.progress = 0;
    this.refresh();
    try {
      const canvas = document.createElement('canvas');
      const frames = model.angles.map((_, i) => targetView(layer, model, i, canvas).toDataURL('image/png').split(',')[1]);
      const data = await runHoloJob('/api/holo-text/solve', {frames, centre_mm:[layer.x, -layer.y],
        size_mm:frame(layer, model), rotation_cw_deg:layer.rot, mode:layer.holo.mode,
        fade_views:(layer.holo.fade ?? model.fades).map(value => value * layer.opacity)}, {
        signal:controller.signal, onProgress:progress => {
          this.progress = progress.fraction;
          options.onProgress?.(progress);
          this.refresh();
        },
      });
      const saved = {...data, key};
      this.results.set(layer, saved);
      return saved;
    } catch (e) {
      if (options.signal || e.name !== 'AbortError') throw e;
    } finally {
      this.controller = null;
      options.signal?.removeEventListener('abort', cancel);
      this.refresh();
    }
  }
}
