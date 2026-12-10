import {explain} from '../kit/errors.mjs';
import {runHoloJob} from './holo-panel.mjs';
import {usable} from './holo-text.mjs';
import {tiltAngle} from './lamp-controls.mjs';
import {GratingPreview} from './grating-preview.mjs';
import {previewNote, previewTag} from './preview-mark.mjs';

const WORDS = {
  zh: {
    title: '光栅组', effects: '选择效果', edit: '编辑', preview: '预览', frames: '帧', main: '主图',
    frame: i => `第 ${i + 1} 帧`, steady: '稳', angleNeeded: '要找角度', none: '关闭效果',
    flip: ['翻面', '掀动 12 点，在两张图之间切换。'],
    pages: ['翻页动画', '慢慢掀动 12 点，依次看最多 3 张图。'],
    motion: ['小动作', '向左右转盘，让关键帧连起来。'],
    maxMotion: n => `模型提供 ${n} 个视角。`, pictures: '请先在组里放至少两张图片。',
    add: '添加帧', replace: '换图', remove: '删除帧',
    tilt: '12 点掀起几度时看到', legacyTilt: '3 点压低几度时看到',
    closeAngles: n => `两帧相差 ${n}° 以内时可能会串。把角度拉开。`,
    show: '显示可见区', shade: '暗区可能看不清。斜线是几帧争用的区域。',
    motionShade: '越暗的地方，可用视角越少。',
    min: n => `每个状态至少占 ${n} 个视角。少了会串出重影。各段范围不要重叠。`,
    range: '出现的视角', start: '开始', end: '结束', next: '接到下一帧',
    blend: '渐变', cut: '硬切', crop: '只改变框内区域', cropHelp: '在主图上拖框。框外一直用主图。',
    cropEdges: ['左边', '上边', '右边', '下边'], clear: '清除框选',
    fades: '各视角亮度', place: '请把整幅主图移到可显示全部视角的区域。',
    loading: '正在读取可用区域…', solve: '求解预览', solving: '正在求解…', cancel: '取消求解',
    model: '模型预测，不是照片。', drag: '拖动预览，左右转盘。', play: '来回播放', pause: '暂停', flat: '放平',
  },
  en: {
    title: 'Grating group', effects: 'Choose an effect', edit: 'Edit', preview: 'Preview', frames: 'Frames', main: 'Main picture',
    frame: i => `Frame ${i + 1}`, steady: 'Steady', angleNeeded: 'Find the angle', none: 'Turn off effect',
    flip: ['Flip', 'Tilt at 12 o’clock to switch between two pictures.'],
    pages: ['Page turn', 'Tilt slowly at 12 o’clock to see up to 3 pictures in order.'],
    motion: ['Small action', 'Turn the disc left and right to move between keyframes.'],
    maxMotion: n => `The model provides ${n} views.`, pictures: 'Put at least two pictures in the group first.',
    add: 'Add frame', replace: 'Replace picture', remove: 'Delete frame',
    tilt: 'Lift 12 o’clock by this angle to see it', legacyTilt: 'Lower 3 o’clock by this angle to see it',
    closeAngles: n => `Views within ${n}° of each other can overlap. Move the angles farther apart.`,
    show: 'Show visible area', shade: 'Shaded areas may be hard to see. Hatching marks cells shared across frames.',
    motionShade: 'Darker areas have fewer usable views.',
    min: n => `Give each state at least ${n} views to reduce ghosting. Keep the ranges apart.`,
    range: 'Visible views', start: 'Start', end: 'End', next: 'Transition to next frame',
    blend: 'Blend', cut: 'Hard cut', crop: 'Limit movement to a rectangle', cropHelp: 'Drag on the main picture. The main picture stays outside the rectangle.',
    cropEdges: ['Left', 'Top', 'Right', 'Bottom'], clear: 'Clear rectangle',
    fades: 'Brightness by view', place: 'Move the entire main picture into an area with all views.',
    loading: 'Loading usable areas…', solve: 'Solve preview', solving: 'Solving…', cancel: 'Cancel solve',
    model: 'Model prediction, not a photo.', drag: 'Drag the preview to turn the disc left and right.', play: 'Play back and forth', pause: 'Pause', flat: 'Lay flat',
  },
};
export const gratingWords = lang => WORDS[lang] ?? WORDS.zh;

export function defaultSpans(states, model) {
  const count = model.angles.length, gap = states * (model.min_state_views + 1) - 1 <= count ? 1 : 0;
  const holds = count - (states - 1) * gap;
  return Array.from({length:states}, (_, i) => [Math.floor(i * holds / states) + i * gap,
    Math.floor((i + 1) * holds / states) - 1 + i * gap, 'blend']);
}

export function motionSpans(layers, model) {
  const defaults = defaultSpans(layers.length, model);
  return layers.map((layer, i) => layer.motionSpan ?? defaults[i]);
}

export function validSpans(spans, model) {
  return spans.length >= 2 && spans.every(([first, last, transition], i) =>
    Number.isInteger(first) && Number.isInteger(last) && first > (spans[i - 1]?.[1] ?? -1) &&
    last < model.angles.length && last - first + 1 >= model.min_state_views && ['blend', 'cut'].includes(transition));
}

export function nearestView(angles, target) {
  return angles.reduce((best, angle, i) => Math.abs(angle - target) < Math.abs(angles[best] - target) ? i : best, 0);
}

export function validRect(rect) {
  return Array.isArray(rect) && rect.length === 4 && rect.every(v => Number.isFinite(v) && v >= 0 && v <= 1) &&
    rect[0] < rect[2] && rect[1] < rect[3];
}

export function motionPlace(layer, model, rings) {
  if (Math.min(layer.width, layer.width * layer.h / layer.w) < .1) return false;
  return usable({...layer, holo:{depth:0, parallax:0}}, model, rings, model.angles.length);
}

export class MotionSolver {
  constructor(holo) { this.holo = holo; this.saved = new WeakMap(); }

  signature(group, layers) {
    return JSON.stringify([group.rect, group.fades, layers.map(l => [l.id, l.x, l.y, l.width, l.rot, l.opacity, l.version, l.motionSpan])]);
  }

  async solve(group, layers, rings, lang, {signal, onProgress} = {}) {
    const model = await this.holo.load(), w = gratingWords(lang);
    const key = this.signature(group, layers), main = layers[0];
    const previous = this.saved.get(main);
    if (previous?.key === key) return previous;
    const spans = motionSpans(layers, model);
    if (!validSpans(spans, model)) throw Error(w.min(model.min_state_views));
    if (!motionPlace(main, model, rings)) throw Error(w.place);
    const size = [main.width, main.width * main.h / main.w];
    const canvas = document.createElement('canvas');
    [canvas.width, canvas.height] = size.map(mm => Math.round(mm / model.pixel_mm));
    const g = canvas.getContext('2d');
    const frames = layers.map(layer => {
      g.clearRect(0, 0, canvas.width, canvas.height);
      g.drawImage(layer.src, 0, 0, canvas.width, canvas.height);
      return canvas.toDataURL('image/png').split(',')[1];
    });
    const result = await runHoloJob('/api/holo-text/solve', {frames, centre_mm:[main.x, -main.y], size_mm:size,
      rotation_cw_deg:main.rot, mode:'free', fade_views:(group.fades ?? model.fades).map(n => n * main.opacity),
      motion:{spans, rect:group.rect ?? null}}, {signal, onProgress});
    const saved = {...result, key};
    this.saved.set(main, saved);
    return saved;
  }
}

export class GratingPanel {
  constructor(host, holo) {
    this.h = host;
    this.holo = holo;
    this.optical = new GratingPreview();
    this.motion = new MotionSolver(holo);
    this.view = 'edit';
    this.visibility = true;
  }

  pause() {
    this.optical.pause();
    this.stopMotion();
    this.controller?.abort();
  }

  mount(el, group) {
    if (!el || !group) { this.pause(); this.el = null; return; }
    if (this.groupId !== group.id || this.plan !== this.h.plan()) {
      this.pause();
      this.groupId = group.id;
      this.plan = this.h.plan();
      this.view = 'edit';
    }
    this.el = el;
    this.group = group;
    this.render();
    if (this.h.motionEnabled() && !this.holo.model) {
      this.holo.load().then(() => {
        if (this.el === el && el.isConnected) { this.render(); this.h.draw(); }
      }, error => { if (this.el === el) this.h.error(error.message); });
    }
  }

  render() {
    const el = this.el, group = this.group, layers = this.h.members(group);
    const lang = this.h.lang(), w = gratingWords(lang), model = this.holo.model, tag = previewTag(lang);
    const index = Math.max(0, layers.indexOf(this.h.selected())), layer = layers[index];
    const effect = this.h.effect(group), moving = effect === 'motion', active = group.mode !== 'none';
    this.renderedMode = group.mode;
    const limit = moving && model ? Math.floor(model.angles.length / model.min_state_views) : effect === 'flip' ? 2 : 3;
    const options = ['flip', 'pages', ...(this.h.motionEnabled() ? ['motion'] : [])].map(key =>
      `<button type="button" class="fx-opt" data-effect="${key}" aria-pressed="${effect === key}">
        <b>${w[key][0]} ${tag}</b><span class="grating-stability">${key === 'pages' ? w.angleNeeded : w.steady}</span>
        <span>${w[key][1]}${key === 'motion' && model ? ` ${w.maxMotion(model.angles.length)}` : ''}</span></button>`).join('');
    el.innerHTML = `<div class="seg grating-tabs" role="group" aria-label="${w.title}">
      <button type="button" data-grating-view="edit" aria-pressed="${this.view === 'edit'}">${w.edit}</button>
      <button type="button" data-grating-view="preview" aria-pressed="${this.view === 'preview'}" ${active && (moving || this.h.opticalEnabled()) ? '' : 'disabled'}>${w.preview}</button></div>
      <div class="grating-edit" ${this.view === 'edit' ? '' : 'hidden'}>
        <details class="grating-choices" ${active ? '' : 'open'}><summary>${active ? `${w[effect][0]} ${tag}` : w.effects}</summary>
        <div class="grating-effects">${options}</div>${previewNote(lang)}</details>
        ${active ? `<div class="seg grating-frame-tabs" role="group" aria-label="${w.frames}">${layers.map((candidate, i) =>
          `<button type="button" data-frame="${i}" aria-pressed="${candidate === layer}">${moving && !i ? w.main : w.frame(i)}</button>`).join('')}</div>
          <p class="grating-frame-name"></p>
          <div class="holo-actions"><button type="button" class="sbtn" data-replace ${layer?.locked ? 'disabled' : ''}>${w.replace}</button>
          ${layers.length < limit ? `<button type="button" class="sbtn" data-add>${w.add}</button>` : ''}
          ${layers.length > 2 && (!moving || index) ? `<button type="button" class="sbtn" data-remove ${layer?.locked ? 'disabled' : ''}>${w.remove}</button>` : ''}</div>
          <div class="grating-frame-editor"></div><p class="note warn" data-grating-problem role="status"></p>
          <label class="chk"><input type="checkbox" data-visibility ${this.visibility ? 'checked' : ''}>${w.show}</label>
          <p class="note quiet">${moving ? w.motionShade : w.shade}</p>
          <button type="button" class="sbtn" data-disable-effect>${w.none}</button>` : ''}
      </div><div class="grating-model-slot" ${this.view === 'preview' ? '' : 'hidden'}></div>
      <input type="file" accept="image/png,image/jpeg,image/webp,image/bmp,image/svg+xml" hidden>`;
    for (const button of el.querySelectorAll('[data-effect]')) button.onclick = () => this.h.changeEffect(group, button.dataset.effect);
    for (const button of el.querySelectorAll('[data-grating-view]')) button.onclick = () => {
      this.view = button.dataset.gratingView;
      this.stopMotion();
      this.render();
      el.querySelector(`[data-grating-view="${this.view}"]`).focus({preventScroll:true});
      this.h.draw();
    };
    if (!active) { this.optical.pause(); return; }
    el.querySelector('.grating-frame-name').textContent = layer.name;
    el.querySelector('[data-disable-effect]').onclick = () => this.h.changeEffect(group, 'none');
    for (const button of el.querySelectorAll('[data-frame]')) button.onclick = () => {
      this.h.select(group, layers[Number(button.dataset.frame)]);
      this.el.querySelector(`[data-frame="${button.dataset.frame}"]`)?.focus({preventScroll:true});
    };
    const file = el.querySelector('input[type=file]');
    for (const key of ['replace', 'add']) {
      const button = el.querySelector(`[data-${key}]`);
      if (button) button.onclick = () => { this.target = key === 'replace' ? layer : null; file.click(); };
    }
    file.onchange = () => { if (file.files[0]) this.h.importFrame(file.files[0], group, this.target); };
    const remove = el.querySelector('[data-remove]');
    if (remove) remove.onclick = () => this.h.remove(group, layer);
    el.querySelector('[data-visibility]').onchange = event => {
      this.visibility = event.target.checked;
      this.update();
      this.h.draw();
    };
    const editor = el.querySelector('.grating-frame-editor');
    if (moving && model) this.editMotion(editor, group, layers, index, model, w);
    else if (moving) editor.textContent = w.loading;
    else this.editTilt(editor, group, layer, w);
    if (moving) this.mountMotionPreview(el.querySelector('.grating-model-slot'), group, layers, model, w);
    this.update();
  }

  editTilt(el, group, layer, w) {
    el.innerHTML = `<label class="grating-tilt"><span>${group.axis === 'y' ? w.legacyTilt : w.tilt}</span><output></output>
      <input data-grating-angle type="range" min="-15" max="15" step="0.5" ${layer.locked ? 'disabled' : ''}></label>`;
    const input = el.querySelector('input'), output = el.querySelector('output');
    input.value = layer.angle ?? 0;
    output.value = tiltAngle(input.valueAsNumber);
    input.oninput = () => {
      output.value = tiltAngle(input.valueAsNumber);
      this.h.edit(`angle-${layer.id}`, () => { layer.angle = input.valueAsNumber; });
    };
  }

  editMotion(el, group, layers, index, model, w) {
    const layer = layers[index], main = layers[0], spans = motionSpans(layers, model);
    const [first, last, transition] = spans[index], angle = i => tiltAngle(Number(model.angles[i].toFixed(1)));
    el.innerHTML = `<p class="note">${w.min(model.min_state_views)}</p><fieldset class="grating-range"><legend>${w.range}</legend>
      ${[first, last].map((value, i) => `<label class="grating-tilt"><span>${i ? w.end : w.start}</span><output>${angle(value)}</output>
      <input type="range" data-span="${i}" min="0" max="${model.angles.length - 1}" step="1" value="${value}" ${layer.locked ? 'disabled' : ''}></label>`).join('')}
      <div class="grating-ticks" aria-hidden="true">${[0, Math.floor(model.angles.length / 2), model.angles.length - 1].map(i => `<span>${angle(i)}</span>`).join('')}</div></fieldset>
      ${index < layers.length - 1 ? `<label>${w.next} <select class="sel" data-transition ${layer.locked ? 'disabled' : ''}>
        <option value="blend">${w.blend}</option><option value="cut">${w.cut}</option></select></label>` : ''}
      <details class="grating-crop"><summary>${w.crop}</summary><p class="note">${w.cropHelp}</p><canvas></canvas>
        <div class="grating-ticks" data-crop-edges></div><button class="sbtn" type="button" data-clear>${w.clear}</button></details>
      <details><summary>${w.fades}</summary><div class="holo-fades">${model.angles.map((_, i) =>
        `<label>${angle(i)} <input data-fade="${i}" type="number" min="0" max="1" step="0.05" value="${(group.fades ?? model.fades)[i]}"></label>`).join('')}</div></details>`;
    const change = (key, value) => this.h.edit(`span-${layer.id}`, () => {
      const next = [...motionSpans(layers, model)[index]];
      next[key] = value;
      layer.motionSpan = next;
    });
    for (const input of el.querySelectorAll('[data-span]')) input.oninput = () => {
      input.previousElementSibling.value = angle(input.valueAsNumber);
      input.setAttribute('aria-valuetext', angle(input.valueAsNumber));
      change(Number(input.dataset.span), input.valueAsNumber);
    };
    const choice = el.querySelector('[data-transition]');
    if (choice) { choice.value = transition; choice.onchange = () => change(2, choice.value); }
    for (const input of el.querySelectorAll('[data-fade]')) input.onchange = () => {
      if (!input.checkValidity() || !Number.isFinite(input.valueAsNumber)) {
        input.value = (group.fades ?? model.fades)[input.dataset.fade];
        return;
      }
      this.h.edit('motion-fades', () => {
        const fades = [...(group.fades ?? model.fades)];
        fades[input.dataset.fade] = input.valueAsNumber;
        group.fades = fades;
      });
    };
    this.crop(el.querySelector('.grating-crop'), group, main, w);
  }

  crop(el, group, layer, w) {
    const canvas = el.querySelector('canvas'), width = 320;
    canvas.width = width; canvas.height = Math.max(1, Math.round(width * layer.h / layer.w));
    const g = canvas.getContext('2d'), height = canvas.height;
    const fields = el.querySelector('[data-crop-edges]');
    fields.innerHTML = w.cropEdges.map(label => `<label>${label}<input type="number" min="0" max="100" step="1"></label>`).join('');
    const inputs = Array.from(fields.querySelectorAll('input'));
    const sync = () => inputs.forEach((input, i) => { input.value = Math.round((group.rect ?? [0,0,1,1])[i] * 100); });
    const draw = (rect = group.rect) => {
      g.clearRect(0, 0, width, height);
      g.drawImage(layer.src, 0, 0, width, height);
      if (!rect) return;
      const [x0, y0, x1, y1] = rect;
      g.strokeStyle = 'white'; g.lineWidth = 2;
      g.strokeRect(x0 * width, y0 * height, (x1 - x0) * width, (y1 - y0) * height);
      g.strokeStyle = 'black'; g.setLineDash([4, 4]);
      g.strokeRect(x0 * width, y0 * height, (x1 - x0) * width, (y1 - y0) * height);
      g.setLineDash([]);
    };
    const set = rect => { this.h.edit('', () => { group.rect = rect; }); draw(); sync(); };
    for (const input of inputs) input.onchange = () => {
      const rect = inputs.map(input => input.valueAsNumber / 100);
      if (validRect(rect)) set(rect); else sync();
    };
    const point = event => {
      const r = canvas.getBoundingClientRect();
      return [(event.clientX - r.left) / r.width, (event.clientY - r.top) / r.height].map(v => Math.max(0, Math.min(1, v)));
    };
    let start = null;
    const rect = ([x, y]) => [Math.min(x, start[0]), Math.min(y, start[1]), Math.max(x, start[0]), Math.max(y, start[1])];
    canvas.onpointerdown = event => { start = point(event); canvas.setPointerCapture(event.pointerId); };
    canvas.onpointermove = event => { if (start) draw(rect(point(event))); };
    canvas.onpointerup = event => { if (start) { const box = rect(point(event)); if (validRect(box)) set(box); } };
    canvas.onlostpointercapture = () => { start = null; draw(); };
    el.querySelector('[data-clear]').onclick = () => set(null);
    sync(); draw();
  }

  update() {
    if (!this.el?.isConnected || this.group.mode === 'none' || this.h.group() !== this.group ||
        this.renderedMode !== this.group.mode) return;
    const group = this.group, layer = this.h.selected(), layers = this.h.members(group), model = this.holo.model;
    if (layers.length < 2) return;
    const w = gratingWords(this.h.lang()), moving = group.mode === 'motion';
    const problem = moving ? this.motionProblem(layers, model, w) : this.h.problem(group);
    const separation = this.optical.result?.thresholds?.tilt_separation_deg ?? 2;
    const angles = layers.map(l => l.angle);
    const close = angles.some((angle, i) => angles.slice(i + 1).some(other => Math.abs(angle - other) <= separation));
    this.el.querySelector('[data-grating-problem]').textContent = problem || (!moving && close ? w.closeAngles(separation) : '');
    if (moving) {
      this.optical.pause();
      const solve = this.el.querySelector('[data-motion-solve]');
      if (solve) solve.disabled = !!problem || !model || !!this.controller;
      const saved = this.motion.saved.get(layers[0]);
      this.motionResult = saved?.key === this.motion.signature(group, layers) ? saved : null;
      this.showMotion();
    } else if (this.h.opticalEnabled()) {
      const visible = this.view === 'preview';
      this.optical.update(this.el.querySelector('.grating-model-slot'), {plan:this.plan, group:group.id, axis:group.axis,
        revision:this.h.revision(), angle:layer?.angle, problem, lang:this.h.lang(), visible, overlay:this.visibility,
        onVisibility:result => this.setOverlay(result), document:() => this.h.document(group)});
      if (this.optical.result) this.setOverlay(this.optical.result);
    }
  }

  setOverlay(result) {
    const layer = this.h.selected(), layers = this.h.members(this.group);
    const url = result?.visibility?.images[layers.indexOf(layer)];
    if (this.overlayURL === url) return;
    this.overlayURL = url;
    this.overlayImage = null;
    if (url) {
      const image = new Image();
      image.onload = () => {
        if (url !== this.overlayURL) return;
        this.overlayImage = image;
        this.overlayBox = result.visibility.box_mm;
        this.h.draw();
      };
      image.src = url;
    }
    this.h.draw();
  }

  paint(g, v, inner, outer) {
    if (!this.el?.isConnected || !this.visibility || this.view !== 'edit') return;
    if (this.group.mode === 'motion') this.holo.paint(g, v, inner, outer, true);
    else if (this.group.mode === 'grating' && this.overlayImage) {
      const [x, y, w, h] = this.overlayBox;
      g.drawImage(this.overlayImage, v.cx + x * v.s, v.cy + y * v.s, w * v.s, h * v.s);
    }
  }

  motionProblem(layers, model, w) {
    if (!model) return w.loading;
    if (!validSpans(motionSpans(layers, model), model)) return w.min(model.min_state_views);
    if (!motionPlace(layers[0], model, this.h.rings())) return w.place;
    return '';
  }

  mountMotionPreview(el, group, layers, model, w) {
    if (!model || this.view !== 'preview') return;
    this.motionView ??= nearestView(model.angles, 0);
    el.innerHTML = `<div class="grating-motion-preview"><p class="note">${w.model}</p><div class="grating-motion-image"><img hidden alt="${w.model}"></div>
      <label class="grating-tilt"><span>${w.range}</span><output></output><input type="range" min="0" max="${model.angles.length - 1}" step="1"></label>
      <p class="note quiet">${w.drag}</p><div class="holo-actions"><button class="sbtn" type="button" data-motion-solve>${w.solve}</button>
      <button class="sbtn" type="button" data-motion-cancel hidden>${w.cancel}</button>
      <button class="sbtn" type="button" data-motion-play>${w.play}</button><button class="sbtn" type="button" data-motion-flat>${w.flat}</button></div>
      <p class="note" data-motion-status role="status"></p></div>`;
    const slider = el.querySelector('input'), surface = el.querySelector('.grating-motion-image');
    slider.oninput = () => { this.motionView = slider.valueAsNumber; this.showMotion(); };
    let start;
    surface.onpointerdown = event => {
      if (!this.motionResult) return;
      this.stopMotion();
      start = [event.clientX, this.motionView];
      surface.setPointerCapture(event.pointerId);
    };
    surface.onpointermove = event => {
      if (!start) return;
      const angle = model.angles[start[1]] + (event.clientX - start[0]) / 9;
      this.motionView = nearestView(model.angles, angle);
      this.showMotion();
    };
    surface.onlostpointercapture = () => { start = null; };
    el.querySelector('[data-motion-flat]').onclick = () => {
      this.stopMotion(); this.motionView = nearestView(model.angles, 0); this.showMotion();
    };
    const cancel = el.querySelector('[data-motion-cancel]');
    cancel.onclick = () => this.controller?.abort();
    el.querySelector('[data-motion-play]').onclick = () => {
      if (this.timer) { this.stopMotion(); return; }
      let direction = 1;
      this.timer = setInterval(() => {
        if (this.motionView === 0) direction = 1;
        if (this.motionView === model.angles.length - 1) direction = -1;
        this.motionView += direction;
        this.showMotion();
      }, 160);
      this.showMotion();
    };
    el.querySelector('[data-motion-solve]').onclick = async () => {
      if (this.controller) return;
      const controller = this.controller = new AbortController();
      const status = el.querySelector('[data-motion-status]');
      const button = el.querySelector('[data-motion-solve]');
      button.textContent = w.solving;
      button.disabled = true;
      cancel.hidden = false;
      try {
        await this.motion.solve(group, layers, this.h.rings(), this.h.lang(), {signal:controller.signal,
          onProgress:p => { status.textContent = `${w.solving} ${Math.round(100 * (p.fraction ?? 0))}%`; }});
        status.textContent = '';
      } catch (error) { status.textContent = controller.signal.aborted ? '' : explain(error, this.h.lang()); }
      finally { this.controller = null; button.textContent = w.solve; cancel.hidden = true; this.update(); }
    };
  }

  showMotion() {
    const el = this.el?.querySelector('.grating-motion-preview');
    if (!el) return;
    const w = gratingWords(this.h.lang()), image = el.querySelector('img'), i = this.motionView;
    const slider = el.querySelector('input'), label = tiltAngle(Number(this.holo.model.angles[i].toFixed(1)));
    slider.value = i;
    slider.setAttribute('aria-valuetext', label);
    el.querySelector('output').value = label;
    image.hidden = !this.motionResult;
    slider.disabled = el.querySelector('[data-motion-flat]').disabled = !this.motionResult;
    const play = el.querySelector('[data-motion-play]');
    play.textContent = this.timer ? w.pause : w.play;
    play.disabled = !this.motionResult || matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (this.motionResult) image.src = `/api/holo-text/${this.motionResult.job}/prediction/${i}`;
    else { this.stopMotion(false); image.removeAttribute('src'); }
  }

  stopMotion(refresh = true) {
    clearInterval(this.timer);
    this.timer = null;
    if (refresh) this.showMotion();
  }
}
