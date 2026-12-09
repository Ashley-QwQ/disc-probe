import {responseError} from '../api.js';
import {explain} from '../kit/errors.mjs';
import {LAMP_SETTLE_MS} from './editor-lamp.mjs';
import {bindDiscTilt, tiltAngle} from './lamp-controls.mjs';

const WORDS = {
  zh: {
    tilt: '盘片倾角', target: '目标', model: '模型预测，不是照片。', estimate: '已自动提亮。串扰和对比度来自模型。',
    solving: '正在求解光栅纹理…', quick: '快帧', fine: '精细帧', waiting: '正在计算这一角度…',
    frame: i => `第 ${i} 张`, contrast: n => `对比度 ${n}%`, low: '对比度偏低。',
    leak: (i, n) => `第 ${i} 张 ${n}%`, leakage: '串扰', ghost: (i, j) => `第 ${i} 张在 ${j} 号角度会透出来。`,
    retry: '重试', play: '来回播放', pause: '暂停', flat: '放平', drag: '拖动预览，改变盘片倾角。',
  },
  en: {
    tilt: 'Disc tilt', target: 'Target', model: 'Model prediction, not a photo.',
    estimate: 'Auto-brightened. Crosstalk and contrast are model estimates.',
    solving: 'Solving grating textures…', quick: 'Quick frame', fine: 'Fine frame', waiting: 'Rendering this angle…',
    frame: i => `Picture ${i}`, contrast: n => `Contrast ${n}%`, low: 'Low contrast.',
    leak: (i, n) => `picture ${i} ${n}%`, leakage: 'Crosstalk', ghost: (i, j) => `Picture ${i} may show through at angle ${j}.`,
    retry: 'Retry', play: 'Play back and forth', pause: 'Pause', flat: 'Lay flat', drag: 'Drag the preview to tilt the disc.',
  },
};

function post(payload, signal) {
  const token = new URLSearchParams(location.search).get('token');
  return fetch('/api/grating-preview', {
    method: 'POST', signal, body: JSON.stringify(payload),
    headers: {'Content-Type': 'application/json', ...(token ? {'X-Discprobe-Token': token} : {})},
  }).then(async response => {
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw responseError(response, result);
    return result;
  });
}

export class GratingPreview {
  constructor() {
    this.session = crypto.randomUUID().replaceAll('-', '');
    this.request = 0;
    this.el = document.createElement('div');
    this.el.className = 'grating-preview';
    this.el.dataset.capability = 'grating-preview';
    this.el.innerHTML = `<div class="grating-preview-body">
      <label class="grating-tilt"><span></span><output></output><input type="range" min="-15" max="15" step="0.05" value="0"></label>
      <div class="grating-frames">
        <figure><figcaption></figcaption><img alt="" hidden></figure>
        <figure><figcaption></figcaption><img alt="" hidden></figure>
      </div>
      <p class="note quiet grating-drag"></p><div class="holo-actions">
        <button type="button" class="sbtn" data-grating-play></button>
        <button type="button" class="sbtn" data-grating-flat></button></div>
      <p class="note grating-frame-status" role="status"></p><p class="note quiet grating-estimate"></p>
      <ol class="grating-metrics"></ol><button type="button" class="sbtn" data-grating-retry hidden></button>
    </div>`;
    this.slider = this.el.querySelector('input');
    this.status = this.el.querySelector('.grating-frame-status');
    this.metrics = this.el.querySelector('.grating-metrics');
    this.retry = this.el.querySelector('[data-grating-retry]');
    this.play = this.el.querySelector('[data-grating-play]');
    this.flat = this.el.querySelector('[data-grating-flat]');
    [this.target, this.model] = this.el.querySelectorAll('img');
    this.syncAngle = bindDiscTilt(this.slider, this.el.querySelector('output'), angle => {
      if (this.result) this.move(angle);
    });
    this.play.onclick = () => {
      if (this.playback) { this.stopPlayback(); return; }
      let direction = 1;
      this.play.textContent = this.w.pause;
      this.playback = setInterval(() => {
        if (this.slider.valueAsNumber >= 14.5) direction = -1;
        if (this.slider.valueAsNumber <= -14.5) direction = 1;
        this.setAngle(this.slider.valueAsNumber + direction * 1.5);
      }, 160);
    };
    this.flat.onclick = () => { this.stopPlayback(); this.setAngle(0); };
    let start;
    this.model.parentNode.addEventListener('pointerdown', event => {
      if (this.slider.disabled) return;
      this.stopPlayback();
      start = [event.pointerId, this.axis === 'y' ? event.clientX : -event.clientY, this.slider.valueAsNumber];
      event.currentTarget.setPointerCapture(event.pointerId);
    });
    this.model.parentNode.addEventListener('pointermove', event => {
      if (start?.[0] !== event.pointerId) return;
      this.setAngle(start[2] + ((this.axis === 'y' ? event.clientX : -event.clientY) - start[1]) / 5);
    });
    this.model.parentNode.addEventListener('lostpointercapture', () => { start = null; });
    this.retry.addEventListener('click', () => this.begin());
  }

  update(slot, {plan, group, revision, angle, axis, problem, lang, visible, overlay, onVisibility, document: getDocument}) {
    const switched = this.plan !== plan || this.group !== group;
    const changed = switched || this.revision !== revision || this.problem !== problem;
    const revealed = visible && !this.visible;
    Object.assign(this, {plan, group, revision, axis, problem, lang, visible, overlay, onVisibility, getDocument});
    if (this.el.parentNode !== slot) slot.append(this.el);
    if (switched) { this.slider.value = angle ?? 0; this.syncAngle(); }
    this.w = WORDS[lang] ?? WORDS.zh;
    this.el.querySelector('.grating-drag').textContent = this.w.drag;
    this.el.querySelector('label span').textContent = this.w.tilt;
    this.model.previousElementSibling.textContent = this.w.model;
    this.el.querySelector('.grating-estimate').textContent = this.w.estimate;
    this.retry.textContent = this.w.retry;
    this.play.textContent = this.playback ? this.w.pause : this.w.play;
    this.flat.textContent = this.w.flat;
    if (!visible) this.stopPlayback();
    if ((!visible && !overlay) || changed) {
      this.pause();
      this.status.textContent = problem ?? this.w.solving;
      if (visible || overlay) this.timer = setTimeout(() => this.begin(), LAMP_SETTLE_MS);
    } else if (this.result) {
      this.showMetrics();
      this.showTarget();
      if (this.shown) this.showStatus(this.shown);
      else if (revealed) this.move(this.slider.valueAsNumber);
    } else if (visible || overlay) {
      this.begin();
    }
  }

  stopPlayback() {
    clearInterval(this.playback);
    this.playback = null;
    this.play.textContent = this.w?.play ?? '';
  }

  setAngle(angle) {
    this.slider.value = Math.max(-15, Math.min(15, angle));
    this.slider.dispatchEvent(new Event('input'));
  }

  send(payload, signal) {
    return post({session: this.session, request: ++this.request, ...payload}, signal);
  }

  pause() {
    this.stopPlayback();
    clearTimeout(this.timer);
    this.prepare?.abort();
    this.frame?.ctl.abort();
    if (this.prepare || this.frame || this.result) this.send({operation: 'cancel'}).catch(() => {});
    this.prepare = this.frame = this.queued = this.result = this.shown = null;
    this.retry.hidden = true;
    this.slider.disabled = true;
    this.play.disabled = this.flat.disabled = true;
    this.onVisibility?.(null);
    this.el.querySelector('.grating-frames').hidden = true;
    delete this.el.dataset.quality;
    this.metrics.replaceChildren();
    for (const image of [this.target, this.model]) { image.hidden = true; image.removeAttribute('src'); }
  }

  async begin() {
    clearTimeout(this.timer);
    if (!(this.visible || this.overlay) || this.prepare || this.result) return;
    if (this.problem) { this.status.textContent = this.problem; return; }
    const ctl = this.prepare = new AbortController();
    this.status.textContent = this.w.solving;
    this.retry.hidden = true;
    try {
      const document = await this.getDocument();
      if (ctl.signal.aborted) return;
      const result = await this.send({operation: 'prepare', document: JSON.parse(document)}, ctl.signal);
      if (ctl.signal.aborted) return;
      this.result = result;
      this.slider.disabled = false;
      this.flat.disabled = false;
      this.play.disabled = matchMedia('(prefers-reduced-motion: reduce)').matches;
      this.el.querySelector('.grating-frames').hidden = false;
      this.showMetrics();
      this.onVisibility?.(result);
      if (this.visible) this.move(this.slider.valueAsNumber);
    } catch (error) {
      if (!ctl.signal.aborted) this.fail(error);
    } finally {
      if (this.prepare === ctl) this.prepare = null;
    }
  }

  showTarget() {
    const angle = this.slider.valueAsNumber;
    const nearest = this.result.metrics.reduce((a, b) => Math.abs(a.angle_deg-angle) <= Math.abs(b.angle_deg-angle) ? a : b);
    this.target.src = this.result.targets[nearest.frame-1];
    this.target.hidden = false;
    this.target.previousElementSibling.textContent = `${this.w.target} · ${this.w.frame(nearest.frame)}`;
  }

  showMetrics() {
    const w = this.w, percent = fraction => Math.round(fraction * 100);
    this.metrics.replaceChildren(...this.result.metrics.map(view => {
      const row = document.createElement('li');
      const label = document.createElement('strong');
      label.textContent = `${w.frame(view.frame)} · ${tiltAngle(view.angle_deg)}`;
      const values = document.createElement('p');
      values.textContent = `${w.contrast(percent(view.contrast))} · ${w.leakage} ${view.leakage.map(other => w.leak(other.frame, percent(other.fraction))).join(' · ')}`;
      row.append(label, values);
      const warnings = view.leakage.filter(other => other.warning).map(other => w.ghost(other.frame, view.frame));
      if (view.low_contrast) warnings.push(w.low);
      if (warnings.length) {
        const warning = document.createElement('p');
        warning.className = 'note warn grating-warning';
        warning.textContent = warnings.join(' ');
        row.append(warning);
      }
      return row;
    }));
  }

  move(angle) {
    this.showTarget();
    this.queue(angle, 'quick');
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.queue(angle, 'fine'), LAMP_SETTLE_MS);
  }

  queue(angle, quality) {
    // Keep one quick render in flight and replace the waiting pose. Interrupt a fine render immediately.
    if (this.frame?.quality === 'quick') { this.queued = {angle, quality}; return; }
    this.frame?.ctl.abort();
    void this.render(angle, quality);
  }

  async render(angle, quality) {
    const ctl = new AbortController();
    const active = this.frame = {ctl, quality};
    this.status.textContent = this.w.waiting;
    try {
      const frame = await this.send({operation: 'frame', angle, quality}, ctl.signal);
      if (ctl.signal.aborted) return;
      this.shown = frame;
      this.model.src = frame.png;
      this.model.hidden = false;
      this.el.dataset.quality = frame.quality;
      this.showStatus(frame);
    } catch (error) {
      if (!ctl.signal.aborted && error.code === 'grating_preview_expired') { this.pause(); this.begin(); }
      else if (!ctl.signal.aborted) this.fail(error);
    } finally {
      if (this.frame === active) {
        this.frame = null;
        const next = this.queued;
        this.queued = null;
        if (next) this.queue(next.angle, next.quality);
      }
    }
  }

  showStatus(frame) {
    this.status.textContent = `${this.w[frame.quality]} · ${tiltAngle(frame.angle_deg)}`;
  }

  fail(error) {
    this.pause();
    this.status.textContent = explain(error, this.lang);
    this.retry.hidden = false;
  }
}
