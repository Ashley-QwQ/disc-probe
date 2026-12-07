import {HOLO_DEFAULT, HOLO_FONTS, frame, targetView, textFace, textSettings, usable} from './holo-text.mjs';
import {cancel as cancelJob, follow, request} from '../api.js';

const words = {
  zh: {name:'立体字', add:'添加立体字', text:'文字', font:'字体', depth:'等效深度（mm）', parallax:'视差倍数',
    colour:'颜色', white:'限白', free:'不限颜色', solve:'求解预览', cancel:'取消求解', play:'来回播放', pause:'暂停',
    view:'视角', target:'目标', prediction:'模型预测，不是照片', fade:'各视角亮度', dark:'暗混铺背景',
    area:'可用视角数 0–16。越暗，可用视角越少。', misplaced:'请把整幅立体字放在可用区域。',
    loading:'正在读取可用区域…', loadFailed:'读取可用区域失败。', waiting:'正在求解…', edited:'已修改，请重新求解。',
    noText:'请先输入文字。', level:'亮度上限', error:'相对亮度误差', missed:'未达到目标的视角', none:'无',
    mixed:'生成立体字镜像前，请隐藏普通图层和效果。', making:'生成立体字镜像', defaultText:'立体\n文字'},
  en: {name:'3D text', add:'Add 3D text', text:'Text', font:'Font', depth:'Equivalent depth (mm)', parallax:'Parallax gain',
    colour:'Colour', white:'Limit to white', free:'Unrestricted colour', solve:'Solve preview', cancel:'Cancel solve',
    play:'Play back and forth', pause:'Pause', view:'View', target:'Target', prediction:'Model prediction, not a photo',
    fade:'Brightness by view', dark:'Dark mixed background', area:'Available views 0–16. Darker areas have fewer views.',
    misplaced:'Place the entire 3D text frame in a usable area.', loading:'Loading the usable area…',
    loadFailed:'Could not load the usable area.', waiting:'Solving…', edited:'Text changed. Solve the preview again.',
    noText:'Enter some text first.', level:'Brightness limit', error:'Relative luminance error', missed:'Views below target',
    none:'None', mixed:'Hide ordinary layers and effects before generating a 3D text image.', making:'Generate 3D text image',
    defaultText:'Hello\nDisc'},
};

export async function runHoloJob(path, payload, {signal, onProgress = () => {}} = {}) {
  signal?.throwIfAborted();
  const {job} = await request(path, payload);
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
    this.projects = new WeakMap();
    this.results = new WeakMap();
    this.view = 8;
  }

  get t() { return words[this.host.lang()] ?? words.zh; }
  get project() {
    const plan = this.host.plan();
    if (!this.projects.has(plan)) this.projects.set(plan, {open:false});
    return this.projects.get(plan);
  }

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

  paint(g, v, inner, outer) {
    if (!this.map || !this.project.open) return;
    g.save();
    g.beginPath();
    g.arc(v.cx, v.cy, outer * v.s, 0, 2 * Math.PI);
    g.arc(v.cx, v.cy, inner * v.s, 0, 2 * Math.PI, true);
    g.clip('evenodd');
    g.drawImage(this.map, v.cx - 60.5 * v.s, v.cy - 60.5 * v.s, 121 * v.s, 121 * v.s);
    g.restore();
  }

  mount(parent) {
    this.stop();
    const t = this.t, plan = this.host.plan(), prefs = this.project;
    if (plan.media !== 'dvd' || !this.host.enabled()) return;
    const layer = this.host.layer(), config = layer?.holo;
    const el = document.createElement('details');
    el.className = 'ed-material-advanced holo-panel';
    el.open = prefs.open;
    el.innerHTML = `<summary>PRO-Experimental · ${t.name}</summary>
      <section><button class="sbtn" type="button" data-holo-add>${t.add}</button>
      <p class="note" data-holo-area>${t.area}</p>
      ${config ? `<div class="holo-inputs">
      <label>${t.text}<textarea rows="3" maxlength="120" data-holo="text"></textarea></label>
      <label>${t.font}<select class="sel" data-holo="font">${HOLO_FONTS.map(font => `<option>${font}</option>`).join('')}</select></label>
      <label>${t.depth}<input class="num" type="number" min="0" max="16" step="0.1" data-holo="depth"></label>
      <label>${t.parallax}<input class="num" type="number" min="0" max="1.5" step="0.05" data-holo="parallax"></label>
      <label>${t.colour}<select class="sel" data-holo="mode"><option value="white">${t.white}</option><option value="free">${t.free}</option></select></label>
      </div><label class="chk"><input data-holo-dark type="checkbox">${t.dark}</label>
      <details><summary>${t.fade}</summary><div class="holo-fades"></div></details>
      <div class="holo-actions"><button class="sbtn" type="button" data-holo-solve>${t.solve}</button>
      <button class="sbtn" type="button" data-holo-cancel hidden>${t.cancel}</button></div>
      <progress max="1" value="0" hidden></progress><p class="note" role="status" data-holo-status></p>
      <label>${t.view} <output data-holo-angle></output><input type="range" class="rng" min="0" max="15" step="1" data-holo-view></label>
      <button class="sbtn" type="button" data-holo-play>${t.play}</button>
      <div class="holo-comparison"><figure><canvas role="img" aria-label="${t.target}"></canvas><figcaption>${t.target}</figcaption></figure>
      <figure><img hidden alt="${t.prediction}"><figcaption>${t.prediction}</figcaption></figure></div>` : ''}</section>`;
    parent.append(el);
    this.element = el;
    const refresh = () => this.refresh();
    const load = () => this.load().then(refresh, () => {
      if (el.isConnected) el.querySelector('[data-holo-area]').textContent = t.loadFailed;
    });
    el.addEventListener('toggle', () => {
      if (!el.isConnected) return;
      prefs.open = el.open;
      if (el.open) load(); else this.stop();
      this.host.draw();
    });
    if (el.open || config) load();
    el.querySelector('[data-holo-add]').onclick = async () => {
      try {
        await this.load();
        if (this.host.plan() !== plan) return;
        const settings = {...HOLO_DEFAULT, text:t.defaultText};
        const picture = await textFace(settings);
        if (this.host.plan() === plan) this.host.add(settings, picture);
      } catch (error) { this.host.error(error.message); }
    };
    if (!config) return;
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
        const picture = key === 'text' || key === 'font' ? await textFace(next) : null;
        if (this.host.plan() === plan && plan.layers.includes(layer)) this.host.change(layer, next, picture);
        refresh();
      };
    }
    const dark = el.querySelector('[data-holo-dark]');
    dark.checked = plan.holoDark === true;
    dark.onchange = () => this.host.dark(dark.checked);
    const slider = el.querySelector('[data-holo-view]');
    slider.value = this.view;
    slider.oninput = () => { this.view = slider.valueAsNumber; refresh(); };
    el.querySelector('[data-holo-play]').onclick = () => this.play();
    el.querySelector('[data-holo-solve]').onclick = () => this.solve(layer).catch(e => this.host.error(e.message));
    el.querySelector('[data-holo-cancel]').onclick = () => this.controller?.abort();
    refresh();
  }

  signature(layer) { return JSON.stringify([layer.holo, layer.x, layer.y, layer.width, layer.rot, layer.opacity]); }

  refresh() {
    const el = this.element, layer = this.host.layer(), model = this.model;
    if (!el?.isConnected || !el.open || !model) return;
    const t = this.t;
    el.querySelector('[data-holo-area]').textContent = t.area;
    if (!layer?.holo || !el.querySelector('[data-holo-view]')) return;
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
    el.querySelector('[data-holo-view]').value = this.view;
    el.querySelector('[data-holo-angle]').textContent = `${this.view + 1} / 16 · ${model.angles[this.view].toFixed(1)}°`;
    el.querySelector('[data-holo-solve]').disabled = !valid || !settings.text.trim() || !!this.controller;
    el.querySelector('[data-holo-cancel]').hidden = !this.controller;
    const progress = el.querySelector('progress');
    progress.hidden = !this.controller;
    progress.value = this.progress ?? 0;
    el.querySelector('[data-holo-play]').disabled = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let status = !valid ? t.misplaced : !settings.text.trim() ? t.noText : result && !saved ? t.edited : '';
    if (this.controller) status = t.waiting;
    else if (saved) {
      const r = saved.report, missing = r.views.flatMap((view, i) => view.below_target ? [i + 1] : []);
      const error = r.views[this.view].lum_abs_err_rel;
      status = `${t.level} ${r.brightness_limit.toPrecision(3)} · ${t.error} ${error == null ? '—' : `${(100 * error).toFixed(1)}%`} · ${t.missed} ${missing.join(', ') || t.none}`;
    }
    el.querySelector('[data-holo-status]').textContent = status;
    const comparison = el.querySelector('.holo-comparison'), canvas = comparison.querySelector('canvas');
    if (valid) {
      const key = [layer.id, layer.width, layer.rot, settings.depth, settings.parallax, layer.version, this.view].join(':');
      if (canvas.dataset.key !== key) {
        targetView(layer, model, this.view, canvas);
        canvas.dataset.key = key;
      }
      canvas.style.filter = `brightness(${(fade[this.view] * layer.opacity) ** (1 / 2.2)})`;
    }
    canvas.hidden = !valid;
    const img = comparison.querySelector('img');
    if (saved) img.src = `/api/holo-text/${saved.job}/prediction/${this.view}`;
    img.hidden = !saved;
  }

  play() {
    if (this.timer) { this.stop(); return; }
    let direction = 1;
    this.element.querySelector('[data-holo-play]').textContent = this.t.pause;
    this.timer = setInterval(() => {
      if (!this.element?.isConnected || !this.host.active()) { this.stop(); return; }
      if (this.view === 15) direction = -1;
      if (this.view === 0) direction = 1;
      this.view += direction;
      this.refresh();
    }, 160);
  }

  stop() {
    clearInterval(this.timer);
    this.timer = null;
    const button = this.element?.querySelector('[data-holo-play]');
    if (button) button.textContent = this.t.play;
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
