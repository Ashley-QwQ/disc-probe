import {errorHTML, errorToast, explain} from "./kit/errors.mjs";
import { observeActivity } from "./kit/shared.js";
import { ringButton } from "./kit/ringbutton.js";
import { drawFileGuides } from "./design/disc-files.mjs";
import { drawLampStage, lampStage } from "./design/lamp-stage.mjs";
import { layDesk } from "./design/editor-desk.mjs";
import { olderInUse, skippedRadiiWords } from "./guidance.mjs";
import { hasCapability } from "./handshake.mjs";
import { cleanupWords, jobCleanup, remake, remakeWords } from "./iso-recipes.mjs";
import { geometryId, importedPresetWords } from "./batches.mjs";
import {loadModule} from "./kit/load-module.mjs";
﻿// The preview page: look at the disc as it will be written, then make the burn file. A mode of the
// home page like design.js, and laid out like it: title at the top left, the disc in the middle with
// the view switch at its top right, the burn file in the right column.
//
// start(api, ctx), where ctx is
//   { media: "dvd"|"cd", item, alongTrackMeasured?,
//     project: { name?, cellMm?, render(ppm) -> canvas of the toned design, 120 mm square, centre in the middle,
//                compose?(ppm) -> a promise of that canvas, made off the page's thread },
//     exportIso(onProgress, { signal }) -> Promise<{ path, sectors, bytes }>,
//     back(), next?(iso) }
// Starting again with the same ctx keeps the file already made. Nothing here touches a drive.
// The first layout and words came from a Codex draft (2026-11-10); rewritten to the design page's style.

import { DEFAULT_POSE } from "./sim/model.mjs";
import { SimView } from "./sim/view.mjs";
import { LampPreview } from "./design/editor-lamp.mjs";
import { bwModeLabel } from "./design/editor-materials.mjs";
import { ColourPreview } from "./design/colour-preview.mjs";
import { colourPictureWords } from "./design/editor-rig.mjs";
import { colourShootGuide, mountColourShootStyles } from "./design/colour-shoot-guide.mjs";
const [{editorActions, projectGeo}, sfx] = await Promise.all([
  loadModule("./design.js", import.meta.url, {quiet: true}),
  loadModule("./sfx.js", import.meta.url, {quiet: true}),
]);

let simulation = null, makeRing = null, canvasActive = true;
let restoration = null;
let composeClock;
// The lamp view of a work from the design page: the design page's own renderer (design/lamp-*.mjs, the A3 v3 model of
// simulate_a3) on the work's document, so both pages show the same disc. sim/ (the older A5/B9 model with a photo
// stage) stays only for a project without a document (dev-preview.html).
let lampView = null, lampMode;
const lampOf = () => ctx?.project?.lamp ?? null;
// the pose the design page was looking from (its phone, height and turn), in this page's terms
function lookFromDesign() {
  const p = lampOf()?.pose?.();
  if (!p) return { ...DEFAULT_POSE };
  const r = ((p.rotate ?? 0) + 180) % 360 - 180;
  return { ...DEFAULT_POSE, rotate: Math.round(r), cx: p.camera[0], cy: p.camera[1], cz: p.camera[2], lx: p.flash[0], ly: p.flash[1], lz: p.flash[2], deltaScale: p.delta_scale ?? 1 };
}
// tilt as sim/model.mjs: camera and light turned about x into the disc's frame; the drawing is squashed by cos(tilt)
function lookPose() {
  const t = look.tilt * Math.PI / 180, ct = Math.cos(t), st = Math.sin(t), turn = (x, y, z) => [x, y * ct + z * st, -y * st + z * ct];
  const pose = { camera: turn(look.cx, look.cy, look.cz), flash: turn(look.lx, look.ly, look.lz), rotate: ((look.rotate % 360) + 360) % 360 };
  if (look.deltaScale && look.deltaScale !== 1) pose.delta_scale = look.deltaScale;
  return pose;
}
let api, $, ctx = null, W = null, life = null, state = null, src = null, view = "design";
let composing = null;                                   // the picture being composed (its token); src follows
let designPlan, checkApplied;
const root = document.documentElement;
const isOn = () => root.dataset.mode === "preview";
const V = { s: 1, cx: 0, cy: 0, w: 0, h: 0, dpr: 1, moved: false };   // moved: the user zoomed or panned
const PHOTO_DEFAULTS = { photoLook: 1, flash: 1, wear: 45, background: 0 };
const look = { ...DEFAULT_POSE, ...PHOTO_DEFAULTS };
let twist = 1;                       // degrees at the outer edge in the "off by a little" view

const STR = {
  zh: {
    nextBatch: "下一步：选批次", needBatch: "请先在盘库选好批次，再生成刻录文件。",
    title: "预览", next: "下一步：刻录", views: "预览方式",
    v: { design: "设计稿", off: "标定有偏差时", look: "灯下的样子" },
    say: { design: "暗下来的内外圈不刻图。", off: "越靠边，图案扭得越明显。",
      look: "模拟灯光 · 角度变，颜色也会变。" },
    checkH: "刻之前", checkDiscH: "先刻一张检查盘", checkDiscNote: "首次用这台光驱刻这批盘？拍照校正位置，再生成刻录文件。", checkDiscGo: "生成检查盘并去刻录", checkDiscMaking: "正在生成检查盘…", nextMake: "下一步：生成并去刻录", nextCal: "下一步：先标定这批盘", making2: (p) => `正在生成${p == null ? "…" : ` ${p}%`}`,
    checkDiscDone: "检查完成", checkDiscApplied: "已用照片校正这批盘的偏移。", checkDiscAgain: "重新生成检查盘",
    whyMaking: "生成中，可以回大厅",
    carryOn: "文件在后台生成。回到预览查看进度或去刻录。",
    checkingFile: "正在查找这件作品的刻录文件…",
    composing: "正在合成材质", elapsed: (s) => `已用 ${s} 秒`,
    unverified: "找不到刻录文件或自检记录，请重新生成。",
    eta: (s) => s >= 90 ? `约还要 ${Math.round(s / 60)} 分钟` : `约还要 ${Math.max(5, Math.round(s / 5) * 5)} 秒`,
    checkSummary: (n, warn) => warn ? `刻之前：${n} 项里 ${warn} 项要看` : `刻之前：${n} 项都好`,
    doneAway: "刻录文件生成好了：回到这件作品的预览就能去刻。", checkReady: "检查盘的刻录文件已生成。", checkBurn: "去刻检查盘", whyLevels: "灰阶要选 2 级才能刻", whyEmpty: "先放一张图",
    ck: { imported_corrected: "DIS 预设，含转换修正，未经实测", imported: "DIS 预设，未经实测", batch: "这批盘已标定", latest: "未选批次，用同类盘最近的测量", saved: "未选批次，沿用上次测量", none: "没有可用记录，先标定这批盘",
      incompatible: "这个 DIS 预设不能生成镜像。请标定或回设计页换批次。",
      range: "DIS 预设与可刻区重叠太少。请标定或回设计页换批次。",
      nominalRange: "图在 DIS 预设的名义范围内", nominalCut: "超出 DIS 预设范围的部分会裁掉",
      of: (n, w) => `（${[n, w].filter(Boolean).join("，")}）`,
      grating: (n) => `刻成光栅卡，从 ${n} 个角度看不同的图`,
      textures: (n, made) => `按所选纹理刻${n ? `（${made ? "用到" : "可用"} ${n} 种）` : ""}`,
      fxBw: "本次刻黑白，颜色、彩色图案和特效会刻成深色。",
      fxExp: "实验纹理，实盘颜色未验证。",
      fxCd: "CD 刻不了颜色和特效：这些地方刻成深色。",
      fxTry: "改按实验纹理刻（只限 DVD，不保证颜色）",
      phiTry: "用照片读出的角度修正（可选）",
      phiMore: (d) => `照片测出图案弯曲${Number.isFinite(d) ? `（约 ${d.toFixed(2)}° rms）` : ""}。照片修正已含自动修正，重刻效果未验证，默认不用。`,
      fxMore: "特效按手机离盘 330 mm 设计。调整“灯下”机位不会改变刻录效果。",
      cell: (u) => `格子 ${u} µm`,
      inRange: "图都在可刻区内", outRange: "超出可刻区的部分会裁掉", measured: (r) => `（只刻实测范围 ${r[0].toFixed(1)}–${r[1].toFixed(1)} mm）`, lv2: "深浅两色，抖动模拟灰度", lv2pure: "纯黑白，深浅两色", lv4: "灰阶是 4 级，只能预览",
      blank: (n) => `光驱里是空白盘${n ? `（${n}）` : ""}`, written: "盘已刻过，到刻录页换空白盘", other: (n) => `批次不同（${n}），到刻录页换盘`,
      kind: "盘种不符，到刻录页换盘", nodisc: "刻录时再放盘",
      time: (m) => `刻录约 ${m} 分钟`, size: (b) => `文件 ${b}` },
    file: "刻录文件", fileNote: "先生成文件，再确认刻录。",
    make: "生成刻录文件", again: "重新生成", calibrate: "先标定这批盘", cancel: "取消", making: "正在生成…", made: "刻录文件已生成", madeExp: "实验纹理的刻录文件已生成：颜色没有验证过。", geoUsed: "几何",
    cancelled: "已取消，可以重新生成。", failed: "没有生成出来。", sectors: "扇区", where: "保存位置",
    details: "详细信息",
    cd: "CD 还没用照片校正，线条可能扭曲。回标定页拍照，或导出预设到 DIS 精细标定。",
    offH: "差一点会怎样", offNote: "调整外圈偏差，看图案怎么扭曲。",
    offAt: "外圈偏多少", lookH: "灯下的样子", lookNote: "拖动太阳调光，拖动手机换视角。",
    photoLook: "照片感", flash: "闪光灯（关闭用室内灯）", wear: "灰尘和划痕", background: "背后是什么", hand: "手心", table: "暗桌面", roughNote: "按实拍照片加了反光、划痕和手机成像的瑕疵。",
    rotate: "转动盘片", exposure: "曝光", camera: "手机", height: "相机高度", lightHeight: "灯的高度", resetLook: "恢复默认位置",
    loading: "正在准备设计…", refining: "正在细化…", simError: "模拟没有完成，请返回设计页再试。", cdModel: "此模型适用于 DVD，暂不预测 CD 的外观。",
    tilt: "盘斜多少", light: "灯",
    dim: "压暗的内圈和外圈不刻图。", fit: "适应", noProject: "这件作品还没有图。回去放一张图再来。",
  },
  en: {
    nextBatch: "Next: choose a batch", needBatch: "Choose a batch from the disc library before making a burn file.",
    title: "Preview", next: "Next: burn", views: "Preview mode",
    v: { design: "Design", off: "If calibration is off", look: "Under a lamp" },
    say: { design: "The dimmed rings stay clear of artwork.",
      off: "The twist grows towards the edges.",
      look: "Simulated light · Colours shift with the angle." },
    checkH: "Before burning", checkDiscH: "Burn a check disc first", checkDiscNote: "New drive or batch? Photograph the check disc to correct alignment before making the burn file.", checkDiscGo: "Make the check disc and burn it", checkDiscMaking: "Making the check disc…", nextMake: "Next: make the file and burn", nextCal: "Next: calibrate this batch first", making2: (p) => `Making the file${p == null ? "…" : ` ${p}%`}`,
    checkDiscDone: "Check complete", checkDiscApplied: "Photo correction applied to this batch.", checkDiscAgain: "Make another check disc",
    whyMaking: "You can leave while the file is being made.",
    carryOn: "The file is being made in the background. Return to Preview for progress or to burn.",
    checkingFile: "Looking for this work's burn file…",
    composing: "Composing material labels", elapsed: (s) => `Elapsed: ${s} s`,
    unverified: "Burn file or verification record missing. Make the file again.",
    eta: (s) => s >= 90 ? `about ${Math.round(s / 60)} min left` : `about ${Math.max(5, Math.round(s / 5) * 5)} s left`,
    checkSummary: (n, warn) => warn ? `Before burning: ${warn} of ${n} need a look` : `Before burning: all ${n} fine`,
    doneAway: "The burn file is ready: open this work's preview to burn it.", checkReady: "The check disc's burn file is ready.", checkBurn: "Burn the check disc", whyLevels: "Choose 2 grey levels to burn", whyEmpty: "Add a picture first",
    ck: { imported_corrected: "DIS preset with converted correction · unmeasured", imported: "DIS preset · unmeasured", batch: "This batch is calibrated", latest: "No batch selected. Using the latest measurement for this type.", saved: "No batch selected. Reusing this work’s last measurement.", none: "No usable measurement. Calibrate this batch first.",
      incompatible: "This DIS preset can’t produce an image. Calibrate or switch batches in Design.",
      range: "Too little of this DIS preset fits the disc. Calibrate or switch batches in Design.",
      nominalRange: "The picture fits within the DIS preset's nominal range", nominalCut: "Artwork outside the DIS preset range will be cropped",
      of: (n, w) => ` (${[n, w].filter(Boolean).join(", ")})`,
      grating: (n) => `Burned as a grating card with ${n} viewing angles`,
      textures: (n, made) => `Burned with the selected textures${n ? ` (${n} ${made ? "used" : "available"})` : ""}`,
      fxBw: "Black-and-white burn. Colours, coloured patterns and effects will be dark.",
      fxExp: "Experimental textures · Colours unverified on disc.",
      fxCd: "A CD can't burn colours or effects: those areas burn dark.",
      fxTry: "Burn the experimental textures instead (DVD only, colours not guaranteed)",
      phiTry: "Use the angle correction from the photos (optional)",
      phiMore: (d) => `Photos show a bend${Number.isFinite(d) ? ` (about ${d.toFixed(2)}° rms)` : ""}. Photo correction includes the automatic adjustment. It’s untested on a repeat burn and off by default.`,
      fxMore: "Effects assume a phone 330 mm above the disc. Moving the camera in the preview won’t change the burn.",
      cell: (u) => `${u} µm grid`,
      inRange: "The picture is inside the burnable range", outRange: "Artwork outside the writable area will be cropped", measured: (r) => ` (measured area only, ${r[0].toFixed(1)}–${r[1].toFixed(1)} mm)`, lv2: "Two tones with dithering for greys", lv2pure: "Two tones, pure black and white", lv4: "4 grey levels: preview only",
      blank: (n) => `A blank disc is in the drive${n ? ` (${n})` : ""}`, written: "Recorded disc. Swap in a blank before burning.", other: (n) => `Different batch (${n}). Swap discs before burning.`,
      kind: "Wrong disc type. Swap discs before burning.", nodisc: "Insert the disc at the burn step.",
      time: (m) => `Burning takes about ${m} min`, size: (b) => `File ${b}` },
    file: "Burn file", fileNote: "Make the file, then confirm the burn.",
    make: "Make the burn file", again: "Make it again", calibrate: "Calibrate this batch first", cancel: "Cancel", making: "Making…", made: "Burn file ready", madeExp: "Experimental-texture burn file ready: the colours are unverified.", geoUsed: "Geometry",
    cancelled: "Cancelled. You can make it again.", failed: "The file wasn't made.", sectors: "sectors", where: "Saved at",
    details: "Details",
    cd: "Lines may twist on this CD. Return to calibration for photos, or export the preset for fine calibration in DIS.",
    offH: "What a small error does", offNote: "Adjust the outer edge to see how the picture twists.",
    offAt: "Off at the outer edge", lookH: "Under a lamp", lookNote: "Drag the sun to move the light or the phone to change your view.",
    photoLook: "Photo look", flash: "Flash (off: room lamp)", wear: "Dust and scratches", background: "Behind the disc", hand: "Hand", table: "Dark table", roughNote: "Reflections, scratches and phone-camera imperfections added from photo references.",
    rotate: "Turn the disc", exposure: "Exposure", camera: "Phone", height: "Camera height", lightHeight: "Light height", resetLook: "Reset the view",
    loading: "Preparing the design…", refining: "Refining…", simError: "Simulation failed. Return to Design and try again.", cdModel: "This model predicts DVD appearance. CD appearance is not available yet.",
    tilt: "Disc tilt", light: "Light",
    dim: "The dimmed inner and outer rings aren't drawn.", fit: "Fit", noProject: "This work has no picture yet. Go back and add one.",
  },
};
const T = () => STR[api.lang()] ?? STR.zh;
const IMAGE_STAGE_ZH = new Map([
  ["Preparing the image design", "正在准备图样"],
  ["Loading the artwork and labels", "正在加载图样和标签"],
  ["Resolving the measurement geometry", "正在确定测量几何"],
  ["Checking the output space and image layout", "正在检查镜像布局和剩余空间"],
  ["Preparing the sector writer", "正在准备写入扇区"],
  ["writing the image", "正在写镜像"],
  ["Checking what was written...", "正在检查写入的内容…"],
  ["Saving the preview", "正在保存预览"],
  ["Image ready", "刻录文件已就绪"],
]);
const SUN = '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/></svg>';
const RANGE = { dvd: [24, 58], cd: [23, 58] };

// ---------------------------------------------------------------- building
function build() {
  if (!document.querySelector('link[href$="design.css"]')) {
    const d = document.createElement("link"); d.rel = "stylesheet"; d.href = new URL("./design.css", import.meta.url).href; document.head.append(d);
  }
  if (!document.querySelector('link[href$="preview.css"]')) {
    const css = document.createElement("link");
    css.rel = "stylesheet"; css.href = new URL("./preview.css", import.meta.url).href;
    document.head.append(css);
  }
  const ws = document.createElement("div");
  ws.className = "ws pv";
  ws.innerHTML = `<div class="ed-desk" aria-hidden="true"></div><div class="ws-title"><b class="pname"></b><span class="sub"></span></div>` +
    `<aside class="col col-r"></aside>` +
    `<div class="cv"><canvas class="main"></canvas>` +
    `<div class="seg viewsw" role="group">${Object.keys(STR.zh.v).map((k) => `<button type="button" data-v="${k}"></button>`).join("")}</div>` +
    `<p class="cv-note"></p><div class="empty-c" hidden><p></p></div>` +
    `<button class="pv-sun" type="button" hidden>${SUN}</button>` +
    `<button class="pv-phone" type="button" hidden><svg viewBox="0 0 24 24"><rect x="6" y="2.5" width="12" height="19" rx="2"/><path d="M10 5h4M11 18.5h2"/></svg></button>` +
    `<button class="zoomr" type="button"></button></div>`;
  document.body.append(ws);
  const q = (s) => ws.querySelector(s);
  W = { ws, desk: q(".ed-desk"), right: q(".col-r"), cv: q(".cv"), canvas: q("canvas.main"), view: q(".viewsw"), note: q(".cv-note"),
    empty: q(".empty-c"), sun: q(".pv-sun"), phone: q(".pv-phone"), zoom: q(".zoomr"), pname: q(".pname"), sub: q(".ws-title .sub") };
}

// ---------------------------------------------------------------- the right column
function fmtBytes(n) { return n >= 1e9 ? `${(n / 1e9).toFixed(2)} GB` : `${(n / 1e6).toFixed(1)} MB`; }
async function loadCheckApplication(signal) {
  checkApplied = false;
  if (!designPlan || ctx.batchDeferred || !ctx.exportCheck || ctx.checks?.()?.geo !== "batch") return;
  const geo = projectGeo({ catalogue: { [ctx.media]: api.catalogue?.(ctx.media) ?? [] } }, designPlan);
  const run = geometryId({ geo: geo?.replace(/[/\\]starter\.json$/, "") });
  if (!run || !api.backend?.request) return;
  checkApplied = null;
  const listing = await api.backend.request(`/api/photos?${new URLSearchParams({run})}`).catch(() => null);
  if (signal.aborted) return;
  checkApplied = listing?.application?.written === true;
  buildRight();
}
function buildRight() {
  const t = T(), s = state;
  if(ctx.reviewSaved){
    W.right.replaceChildren();
    const p=document.createElement('p');p.textContent=api.lang()==='en'?'Design thumbnail · 512 pixels. Record the result in the burn report.':'设计缩略图 · 512 像素。回刻录报告记录实盘效果。';
    W.right.append(p);paintNext();return;
  }
  const busy = s.phase === "making", ready = s.phase === "ready";
  const c = ctx.checks?.(), row = (ok, text) => `<li data-s="${ok === true ? "good" : ok === false ? "warn" : "unknown"}">${esc(text)}</li>`;
  const imported = c?.geo?.startsWith("imported");
  const grating = designPlan?.groups?.find(group => group.mode === "grating");
  const effects = !grating && c?.effects !== "none" && c?.effects;
  const used = ready && s.iso.textures;
  const textureCount = effects === "experimental"
    ? new Set((used || designPlan?.materials?.map(material => material.spec))?.map(spec => spec.toUpperCase())).size : 0;
  const burnWords = grating ? t.ck.grating(designPlan.layers.filter(layer => layer.group === grating.id).length)
    : effects === "experimental" ? t.ck.textures(textureCount, !!used) : c?.levels === 2 ? (c.pure ? t.ck.lv2pure : t.ck.lv2) : t.ck.lv4;
  const minutes = ready ? Math.max(1, Math.round((s.iso.bytes / ((ctx.media === "cd" ? 176400 : 1385000) * 8) + 90) / 60)) : null;
  const fileInfo = [ready ? `${t.ck.time(minutes)} · ${t.ck.size(fmtBytes(s.iso.bytes))}` : "", c?.cellUm ? t.ck.cell(c.cellUm) : ""].filter(Boolean).join(" · ");
  const rows = !c ? [] : [c.geo === "batch", c.inRange, c.levels === 2, c.disc === "blank"];
  const checkSec = !c ? "" : `<section class="pv-list"><details class="pv-fold"${busy ? "" : " open"}><summary><h3>${busy ? t.checkSummary(rows.length, rows.filter((x) => !x).length) : t.checkH}</h3></summary><ul>` +
    (ctx.batchDeferred ? row(false, t.needBatch)
      : row(c.geo === "batch" ? true : c.geo === "none" ? false : null, t.ck[c.importProblem || c.geo] + (c.geoName && c.geo !== "batch" && c.geo !== "none" ? t.ck.of(c.geoName, c.geoWhen) : "") +
        (imported ? (api.lang() === "en" ? ". " : "。") + importedPresetWords(api.lang()) : ""))) +
    (c.geo === "none" ? "" : c.nominal ? row(c.inRange ? null : false, c.inRange ? t.ck.nominalRange : t.ck.nominalCut)
      : row(c.inRange, (c.inRange ? t.ck.inRange : t.ck.outRange) + (c.ring && !c.skipped?.length ? t.ck.measured(c.ring) : ""))) +
    (c.passedOver ? row(false, olderInUse(c.passedOver)[api.lang()]) : "") +
    (c.skipped?.length ? row(null, skippedRadiiWords(c.skipped)[api.lang()]) : "") +
    row(c.levels === 2, burnWords) +
    (effects ? row(false, !c.canExperiment ? t.ck.fxCd : effects === "experimental" ? t.ck.fxExp : t.ck.fxBw) : "") +
    row(c.disc === "blank" ? true : c.disc === "none" ? null : false, c.disc === "blank" ? t.ck.blank(c.discName) : c.disc === "other" ? t.ck.other(c.discName) : c.disc === "none" ? t.ck.nodisc : t.ck[c.disc]) +
    `</ul>` + (effects && c.canExperiment ? `<label class="chk pv-exp"><input type="checkbox" data-a="experimental" ${effects === "experimental" ? "checked" : ""} ${busy ? "disabled" : ""}>${t.ck.fxTry}</label>` +
      `<details class="pv-more"><summary>${t.details}</summary><p class="note">${t.ck.fxMore}</p></details>` : "") +
    (c.photoPhi && !grating ? `<label class="chk pv-phi"><input type="checkbox" data-a="photophi" ${ctx.photoPhi ? "checked" : ""} ${busy ? "disabled" : ""}>${t.ck.phiTry}</label>` +
      `<details class="pv-more"><summary>${t.details}</summary><p class="note">${t.ck.phiMore(c.photoPhi.bend_rms_deg)}</p></details>` : "") +
    `${fileInfo ? `<p class="note mono">${fileInfo}</p>` : ""}${busy ? "" : '<p class="pv-cores"></p>'}</details></section>`;
  const mac = api.platform?.() === "darwin";
  const checkDiscSec = !mac && !ctx.batchDeferred && ctx.exportCheck && c && c.geo !== "none" && !c.nominal && !busy && s.phase !== "restoring" && checkApplied !== null
    ? `<section class="pv-checkdisc"><h3>${checkApplied ? t.checkDiscDone : t.checkDiscH}</h3>` +
      `<p class="note">${checkApplied ? t.checkDiscApplied : t.checkDiscNote}</p>` +
      `<button class="sbtn wide" type="button" data-a="checkdisc">${checkApplied ? t.checkDiscAgain : t.checkDiscGo}</button></section>` : "";
  const pct = s.fraction ? Math.floor(s.fraction * 100) : null;
  const stage = s.composeStartedAt != null ? t.composing
    : (api.lang() === "en" ? s.imageStage : IMAGE_STAGE_ZH.get(s.imageStage)) || s.stage || t.making;
  const eta = busy && s.fraction > .03 && s.fraction < 1 && s.t0
    && (!s.imageStage || s.imageStage === "writing the image")
    ? (Date.now() - s.t0) / 1000 * (1 - s.fraction) / s.fraction : null;
  const rw = remakeWords(api.lang());
  const fileBody = s.phase === "idle" && !s.checkIso ? "" : (`<section class="${busy ? "pv-now" : ""}"><h3>${t.file}</h3>` +
    (ready ? `<p class="note">${s.iso.experimental && !grating ? t.madeExp : t.made}</p>` +
      `<div class="pv-file"><b>${esc(s.iso.path.split(/[\\/]/).pop())}</b><span class="mono">${fmtBytes(s.iso.bytes)} · ${s.iso.sectors.toLocaleString()} ${t.sectors}</span></div>` +
      `<details class="pv-more"><summary>${t.details}</summary><p class="note mono">${esc(s.iso.path)}</p>${s.iso.geo ? `<p class="note mono">${t.geoUsed}: ${esc(s.iso.geo)}</p>` : ""}</details>` +
      `<div class="row2"><button class="sbtn" type="button" data-a="make">${t.again}</button></div>` +
      (cleanupWords(s.iso.cleanup, api.lang()) ? `<p class="note pv-cleared">${esc(cleanupWords(s.iso.cleanup, api.lang()))}</p>` : "")
    : busy ? `<div class="pv-gen" aria-hidden="true"></div>` +
      // the bar the page had before the filling disc (64f6884): percent and time left when the core reports progress
      `<div class="pv-bar live" role="progressbar" aria-valuemin="0" aria-valuemax="100" ${pct == null ? "" : `aria-valuenow="${pct}"`} aria-label="${esc(stage)}"><i style="--f:${s.fraction ?? 0}" class="${s.fraction ? "" : "indet"}"></i></div>` +
      `<p class="note pv-prog"><b>${esc(stage)}</b>${pct == null ? "" : ` <span class="mono">${pct}%</span>`}${s.composeStartedAt == null ? "" : ` · <span class="pv-elapsed"></span>`}${eta == null ? "" : ` · <span>${t.eta(eta)}</span>`}</p>` +
      `<p class="note">${t.carryOn}</p><p class="pv-cores"></p>` +
      `<button class="sbtn wide" type="button" data-a="cancel">${t.cancel}</button>`
    : s.checkIso ? `<p class="note">${t.checkReady}</p><button class="sbtn wide" type="button" data-a="checkburn">${t.checkBurn}</button>`
    : (s.phase === "failed" ? `<div class="note pv-err" role="alert">${errorHTML(explain(s.error, api.lang(), {fallback: {
        text: s.code === "nogeo" ? s.error?.message ?? s.error : t.failed,
        next: api.lang() === "en" ? "Open Details, then return to Design to check this work." : "展开详情，再回设计页检查这件作品。",
      }}), api.lang())}</div>` : `<p class="note">${s.differs ? esc(rw.mismatch(s.differs.original_core_version, s.differs.core_version)) : s.cleaned ? rw.cleared : s.phase === "unverified" ? t.unverified : s.phase === "restoring" ? t.checkingFile : s.phase === "cancelled" ? t.cancelled : t.fileNote}</p>`) +
      // no geometry yet: the way on is calibrating, not making the file again
      (s.code === "nogeo" && ctx.calibrate ? `<button class="sbtn wide pv-make" type="button" data-a="calibrate">${t.calibrate}</button>`
        : s.cleaned?.job && hasCapability("iso-recipes") ? `<button class="sbtn wide" type="button" data-a="remake">${rw.remake}</button>` : "")) + "</section>");
  // while making, the file is the one thing that matters: it comes first, the checklist folds to a line
  const macNote = mac ? '<p class="note">' + (api.lang() === 'en'
    ? 'Optical drives are not supported on macOS yet. Save the image to burn on Windows or Linux.'
    : 'Mac 暂不支持接光驱。可以生成镜像，再到 Windows 或 Linux 刻录。') + '</p>' : '';
  const fileSec = macNote + (busy ? fileBody + checkSec : checkSec + checkDiscSec + fileBody) +
    (ctx.media === "cd" && !ctx.alongTrackMeasured ? `<section><p class="note pv-warn">${t.cd}</p></section>` : "");
  let viewSec = "";
  if (view === "off") viewSec = `<section><h3>${t.offH}</h3><p class="note">${t.offNote}</p>` +
    `<label class="pv-ctl"><span>${t.offAt}</span><input class="rng" type="range" min="0" max="2" step="0.05" value="${twist}" data-k="twist"><output class="mono">${twist.toFixed(2)}°</output></label></section>`;
  const bw = view === "look" && lampOf()?.mode?.() === "bw";
  if (view === "look") viewSec = `<section><h3>${t.lookH}</h3><p class="note">${t.lookNote}</p>` +
    (ctx.media === "cd" ? `<p class="note">${t.cdModel}</p>` :
      (lampOf() ? "" : `<div class="pv-photo-controls">` +
      ["photoLook", "flash"].map(k => `<label class="pv-check"><span>${t[k]}</span><input type="checkbox" data-photo="${k}" ${look[k] ? "checked" : ""} ${k !== "photoLook" && !look.photoLook ? "disabled" : ""}></label>`).join("") +
      `<label class="pv-backing"><span>${t.wear}</span><select data-photo="wear" ${!look.photoLook ? "disabled" : ""}>${[0, 45, 100].map(v => `<option value="${v}" ${look.wear === v ? "selected" : ""}>${v}%</option>`).join("")}</select></label>` +
      `<label class="pv-backing"><span>${t.background}</span><select data-photo="background" ${!look.photoLook ? "disabled" : ""}><option value="0" ${!look.background ? "selected" : ""}>${t.hand}</option><option value="1" ${look.background ? "selected" : ""}>${t.table}</option></select></label></div>` +
      `<p class="note pv-rough-note" ${!look.photoLook ? "hidden" : ""}>${t.roughNote}</p>`) +
      [["rotate", t.rotate, -180, 180, 1], ["tilt", t.tilt, -30, 30, 1], ["exposure", t.exposure, -3, 3, .1],
       ["cz", t.height, 150, 650, 10], ["lz", t.lightHeight, 150, 650, 10]].map(([key, label, min, max, step]) =>
        `<label class="pv-ctl"><span>${label}</span><input class="rng" type="range" min="${min}" max="${max}" step="${step}" value="${look[key]}" data-k="${key}"><output class="mono">${lookValue(key, look[key])}</output></label>`).join("") +
      `<button class="sbtn" type="button" data-a="reset-look">${t.resetLook}</button>`) + `</section>`;
  if (!W || !isOn() || state !== s) return;           // a job finishing in the background: shown when the page is back
  const guideOpen = W.right.querySelector('.colour-shoot-guide')?.open;
  const prediction = !busy && view === "look" && !bw && lampOf()?.colour
    ? `<p class="note">${colourPictureWords(api.lang()).prediction}</p>` : "";
  const guide = s.iso?.grating_view ? {grating: s.iso.grating_view} : ctx.colourGuide;
  if (guide) mountColourShootStyles();
  W.right.innerHTML = prediction + fileSec + (busy ? "" : colourShootGuide(guide,api.lang(),guideOpen ?? !!guide?.grating)) + viewSec;
  const cores = api.coresEntry?.(), coresAt = W.right.querySelector(".pv-cores");
  if (cores && coresAt) coresAt.append(cores); else coresAt?.remove();
  clearInterval(composeClock);
  const elapsed = W.right.querySelector(".pv-elapsed");
  if (elapsed) {
    const tick = () => { elapsed.textContent = t.elapsed(Math.floor((performance.now() - s.composeStartedAt) / 1000)); };
    tick();
    composeClock = setInterval(tick, 1000);
  }
  if (busy && s.thumb) { W.right.querySelector(".pv-gen").append(s.thumb); paintThumb(s); }
  paintNext();
}

// The one Next: with no file yet it makes it and goes on to burn; without a calibrated disc kind it goes to
// calibrate; it says why when it cannot go on (making, 4 grey levels, no picture).
function nextStep() {
  if (ctx.calibrating) return null;
  if(ctx.reviewSaved)return 'review';
  if (ctx.batchDeferred) return ctx.chooseBatch ? "batch" : null;
  const c = ctx.checks?.();
  if (state.phase === "ready") return api.platform?.() === "darwin" ? null : "burn";
  if (!hasPicture() || ["making", "restoring"].includes(state.phase) || c?.levels === 4) return null;
  if ((c?.geo === "none" || state.code === "nogeo") && ctx.calibrate) return "calibrate";
  return "make";
}
function paintNext() {                                // only from buildRight, which returns first when the page is not on
  const t = T(), step = nextStep(), s = state;
  $("next-text").textContent = ctx.calibrating ? (api.lang() === "en" ? "Preparing calibration…" : "正在准备标定…")
    : ctx.batchDeferred ? t.nextBatch : step === "burn" ? t.next : step === "calibrate" ? t.nextCal
    : s.phase === "making" ? t.making2(s.fraction == null ? null : Math.floor(s.fraction * 100)) : t.nextMake;
  if (api.platform?.() === "darwin" && !ctx.batchDeferred && !ctx.calibrating) {
    if (step === "make") $("next-text").textContent = t.make;
    if (s.phase === "ready") $("next-text").textContent = t.made;
  }
  if(ctx.reviewSaved)$("next-text").textContent=api.lang()==='en'?'Back to the burn report':'返回刻录报告';
  $("next").disabled = !step;
  makeRing ||= ringButton($("next"), {lang:api.lang()});
  if (s.phase === 'making') makeRing.progress(s.fraction ?? null);
  else if (s.phase === 'ready') makeRing.done();
  else makeRing.reset();
  api.nextWhy?.(ctx.batchDeferred ? t.needBatch : !hasPicture() ? t.whyEmpty : s.phase === "making" ? t.whyMaking : ctx.checks?.()?.levels === 4 ? t.whyLevels : "");
}
// While the burn file is made: the disc thumbnail fills cell by cell, counterclockwise from twelve
// o'clock, like the random-data disc on the calibration page, but each cell shows the design.
const RINGS = 20, SECTORS = 120, HUB_MM = 7.5, DATA_MM = 22;
function paintThumb(job) {
  const c = job.thumb, g = c.getContext("2d"), N = c.width, cx = N / 2, R = N / 2 - 3;
  const ri = R * (DATA_MM / 60), rh = R * (HUB_MM / 60), top = -Math.PI / 2, p = job.fraction ?? 0;
  g.clearRect(0, 0, N, N);
  g.lineWidth = 1.5; g.strokeStyle = css("--ink-3") || "#888";
  g.beginPath(); g.arc(cx, cx, R, 0, Math.PI * 2); g.stroke();
  g.beginPath(); g.arc(cx, cx, rh, 0, Math.PI * 2); g.stroke();
  // the data area as one quiet base, so the cells never show seams
  g.fillStyle = css("--paper-2") || "rgba(128,128,128,.2)";
  g.beginPath(); g.arc(cx, cx, R, 0, Math.PI * 2); g.arc(cx, cx, ri, 0, Math.PI * 2, true); g.fill();
  if (!src || p <= 0) return;
  // every cell written so far as one clip, then the design through it
  g.save();
  g.beginPath();
  for (let k = 0; k < RINGS; k++) {
    const a = ri + ((R - ri) * k) / RINGS, b = ri + ((R - ri) * (k + 1)) / RINGS;
    for (let s = 0; s < SECTORS && s / SECTORS < p; s++) {
      const t0 = top - (s / SECTORS) * Math.PI * 2, t1 = top - ((s + 1.15) / SECTORS) * Math.PI * 2;
      g.moveTo(cx + b * Math.cos(t0), cx + b * Math.sin(t0));
      g.arc(cx, cx, b, t0, t1, true); g.arc(cx, cx, a, t1, t0, false); g.closePath();
    }
  }
  g.clip();
  g.fillStyle = css("--face") || "#d6d1c8"; g.fillRect(cx - R, cx - R, 2 * R, 2 * R);
  g.imageSmoothingEnabled = true;
  g.drawImage(src, cx - R, cx - R, 2 * R, 2 * R);     // src spans the whole 120 mm disc
  g.restore();
}
const lookValue = (key, v) => key === "wear" ? `${v}%` : key === "exposure" ? `${v > 0 ? "+" : ""}${v.toFixed(1)} EV` : key === "cz" || key === "lz" ? `${v} mm` : `${v}°`;
const esc = (x) => String(x).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

async function make() {
  if (ctx.batchDeferred || !hasPicture() || ["making", "restoring"].includes(state.phase)) return;
  const thumb = document.createElement("canvas");
  thumb.width = thumb.height = Math.round(240 * Math.min(2, devicePixelRatio || 1));
  thumb.setAttribute("aria-hidden", "true");
  const job = state = ctx.state = { phase: "making", fraction: null, stage: "", ctl: new AbortController(), thumb, t0: Date.now() };
  const jobCtx = ctx; remember(jobCtx, job);
  buildRight();
  try {
    const iso = await jobCtx.exportIso((p) => {
      if (job.phase !== "making") return;
      const f = typeof p === "number" ? p : p?.fraction;
      job.fraction = Number.isFinite(f) ? Math.max(job.fraction ?? 0, Math.min(1, f)) : job.fraction;
      if (p?.composing) job.composeStartedAt ??= performance.now();
      else if (job.composeStartedAt != null) {
        job.composeStartedAt = null;
        job.t0 = Date.now();
      }
      if (p?.stage) job.stage = p.stage;
      job.imageStage = typeof p?.imageStage === "string" ? p.imageStage : null;
      if (p?.jobId) job.jobId = p.jobId;
      remember(jobCtx, job);                           // the work is saved while its file is made: its id now finds it too
      if (state === job) buildRight();
    }, { signal: job.ctl.signal });
    if (!iso?.path || !(iso.bytes > 0) || !(iso.sectors > 0)) throw new Error(T().failed);
    finish(jobCtx, job, { phase: "ready", iso });
    if (!isOn()) toast(T().doneAway);
  } catch (e) {
    const end = imageFailure(e);
    finish(jobCtx, job, end);
    if (end.phase === "failed") sfx.problem();
  }
}
// A file being made belongs to its work, not to the page: leaving the preview does not stop it, and opening the
// same work's preview again (design.js ctx.keys: the plan, then its saved work id) shows it, running or finished.
const jobs = new Map();
function remember(c, job) { for (const k of c.keys?.() ?? []) jobs.set(k, { job, ctx: c }); }
function finish(c, job, end) {
  job.phase = end.phase;                               // late progress from a finished job is ignored
  for (const [k, v] of jobs) if (v.job === job) jobs.set(k, { job: end, ctx: c });
  for (const k of c.keys?.() ?? []) jobs.set(k, { job: end, ctx: c });    // the work may have been saved meanwhile
  if (c.state === job) c.state = end;
  if (state === job) { state = end; if (ctx === c) ctx.state = end; buildRight(); }
}
function carried(c) {
  for (const k of c.keys?.() ?? []) { const v = jobs.get(k); if (v) return v.job; }
  return null;
}
async function imageStatus(query, signal) {
  const response = await fetch(`/api/image-job?${new URLSearchParams(query)}`, { signal });
  const data = await response.json();
  if (!response.ok) throw Error(data.error || response.statusText);
  return data;
}
function imageFailure(error) {
  const {name, message, original, display, code, detail} = error ?? {};
  return {phase:name === "AbortError" ? "cancelled" : "failed", error:{message,original,display,code,detail}, code};
}
async function restoreImage(work, signal) {
  let status;
  try { status = await imageStatus({ work }, signal); }
  catch (error) { status = { phase: "failed", error }; }
  if (signal.aborted) return;
  if (status.phase !== "making") {
    state = ctx.state = status;
    if (status.iso) ctx.setEffects?.(status.iso.experimental ? "experimental" : "bw");
    buildRight();
    draw();
    return;
  }
  const job = state = ctx.state = {
    phase: "making", stage: T().making, fraction: status.fraction,
    t0: status.started_at * 1000, ctl: new AbortController(),
  };
  job.ctl.signal.addEventListener("abort", () => {
    fetch(`/api/jobs/${status.job}/cancel`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
  }, { once: true });
  buildRight();
  void followImage(status.job, job, signal);
}
// The work's image was cleared by the core: make the same one again and compare it (iso-recipes.mjs). Anything but
// the same image is said and never offered to burn; a new burn file is the way on.
async function remakeImage() {
  const {cleaned} = state, work = ctx.imageWork?.();
  if (!cleaned?.job || state.phase === "making") return;
  const job = state = ctx.state = {phase:"making", fraction:null, stage:remakeWords(api.lang()).making, ctl:new AbortController(), t0:Date.now()};
  const jobCtx = ctx; remember(jobCtx, job);
  job.ctl.signal.addEventListener("abort", () => { if (job.jobId) api.backend.cancel(job.jobId).catch(() => {}); }, {once:true});
  buildRight();
  try {
    const result = await remake(api.backend, {job:cleaned.job}, ({job:id, fraction}) => {
      if (id && !job.jobId) { job.jobId = id; if (job.ctl.signal.aborted) api.backend.cancel(id).catch(() => {}); }
      if (Number.isFinite(fraction)) job.fraction = Math.max(job.fraction ?? 0, Math.min(1, fraction));
      if (state === job) buildRight();
    });
    if (job.phase !== "making" || job.ctl.signal.aborted) return;
    finish(jobCtx, job, result.status === "match" ? await imageStatus(work ? {work} : {job:cleaned.job}) : {phase:"unverified", differs:result});
  } catch (error) {
    if (job.ctl.signal.aborted) return;
    finish(jobCtx, job, {...imageFailure(error), phase:"failed"});
  }
}
async function followImage(id, job, signal) {
  while (!signal.aborted && state === job) {
    await new Promise(resolve => setTimeout(resolve, 750));
    if (signal.aborted || state !== job) return;
    let status;
    try { status = await imageStatus({ job: id }, signal); }
    catch { continue; }
    if (signal.aborted || state !== job) return;
    if (status.phase !== "making") {
      if (status.iso) status.iso.cleanup = await jobCleanup(api.backend, id);
      if (signal.aborted || state !== job) return;
      state = ctx.state = status;
      if (status.iso) ctx.setEffects?.(status.iso.experimental ? "experimental" : "bw");
      buildRight();
      draw();
      return;
    }
    job.fraction = status.fraction;
    buildRight();
  }
}
// The check disc: made like the burn file (same progress and cancel), then straight to the burn page; after the
// burn, the burn page offers the photos (design.js photograph), and they come back here.
async function makeCheck() {
  if (ctx.batchDeferred || state.phase === "making" || !ctx.exportCheck) return;
  const job = state = { phase: "making", fraction: null, stage: T().checkDiscMaking, ctl: new AbortController(), check: true, t0: Date.now() };
  const jobCtx = ctx; remember(jobCtx, job);
  buildRight();
  try {
    const iso = await jobCtx.exportCheck((p) => {
      if (job.phase !== "making") return;
      const f = typeof p === "number" ? p : p?.fraction;
      job.fraction = Number.isFinite(f) ? Math.max(job.fraction ?? 0, Math.min(1, f)) : job.fraction;
      if (state === job) buildRight();
    }, { signal: job.ctl.signal });
    // the picture's own file is still to be made, after the photos
    if (state === job && isOn()) { finish(jobCtx, job, { phase: "idle" }); leave(false); jobCtx.next?.(iso); }
    else { finish(jobCtx, job, { phase: "idle", checkIso: iso }); toast(T().checkReady); }     // made while away
  } catch (e) {
    const end = imageFailure(e);
    finish(jobCtx, job, end);
    if (end.phase === "failed") sfx.problem();
  }
}
function cancel() {
  if (state.phase !== "making") return;
  state.ctl.abort();
  state = ctx.state = { phase: "cancelled" };
  buildRight();
}

// ---------------------------------------------------------------- the canvas
// The disc keeps to the free part of the canvas, between the view switch and the words under it: A is that area's
// middle and the disc's diameter at its whole size. It follows the two controls' real heights, taken when the window,
// the language or a font changes. The words are measured at their longest (every view, with every status behind it),
// so a status that comes or goes never moves the disc.
const A = { cx: 0, cy: 0, side: 0 }, GAP = 10;
const statusWords = (t) => [t.simError, t.loading, t.refining].map(word => ` · ${word}`);
function arrange() {
  const t = T(), probe = W.note.cloneNode(false);
  probe.hidden = false; probe.style.visibility = "hidden"; probe.setAttribute("aria-hidden", "true");
  W.cv.append(probe);
  const longest = statusWords(t).reduce((a, b) => b.length > a.length ? b : a);
  let words = 0;
  for (const say of [...Object.values(t.say), `${bwModeLabel(api.lang())} · ${t.say.look}${longest}`]) {
    probe.textContent = say; words = Math.max(words, probe.offsetHeight);
  }
  const under = V.h - (probe.offsetTop + probe.offsetHeight);   // the words' own distance from the bottom edge
  probe.remove();
  const top = W.view.offsetTop + W.view.offsetHeight + GAP, bottom = Math.max(0, under) + words + GAP;
  const room = Math.max(60, V.h - top - bottom);
  A.side = Math.min(V.w * .92, room); A.cx = V.w / 2; A.cy = top + room / 2;
}
// how far the lamp and the phone go on screen for 1 mm: their furthest stays inside the same free area
const handleScale = () => (A.side / 2 - 12) / 150;
const fitScale = () => A.side / 120;
function fit() { V.s = fitScale(); V.cx = A.cx; V.cy = A.cy; V.moved = false; draw(); }
// W8: the disc lies on the desk; at the whole-disc size or smaller nothing is to be panned, so it stays centred and
// whole (a pan or a window change at 8% left it off-centre and cut by the frame). Panning is for a closer look.
function settle() { if (V.s <= fitScale() + 1e-9) { V.cx = A.cx; V.cy = A.cy; } }
function zoomAt(f, sx, sy) {
  const s = Math.min(Math.max(V.s * f, Math.min(V.w, V.h) * 0.2 / 120), 60), k = s / V.s;
  V.moved = true;
  V.cx = sx - (sx - V.cx) * k; V.cy = sy - (sy - V.cy) * k; V.s = s; settle(); draw();
}
function resize() {
  if (!W || !isOn()) return;
  const r = W.cv.getBoundingClientRect();
  V.w = r.width; V.h = r.height; V.dpr = devicePixelRatio || 1;
  W.canvas.width = Math.round(V.w * V.dpr); W.canvas.height = Math.round(V.h * V.dpr);
  place();
}
function place() {
  if (!W || !isOn() || !(V.w > 0 && V.h > 0)) return;
  arrange();
  if (!V.moved) fit(); else { settle(); draw(); }
}
const css = (n) => getComputedStyle(root).getPropertyValue(n).trim();
function draw() {
  if (!canvasActive || document.hidden || !isOn()) return;
  if (!W || !isOn()) return;
  const t = T(), g = W.canvas.getContext("2d"), [r0, r1] = RANGE[ctx.media] ?? RANGE.dvd;
  g.setTransform(V.dpr, 0, 0, V.dpr, 0, 0);
  g.clearRect(0, 0, V.w, V.h);
  const at = W.cv.getBoundingClientRect(), whole = view === "look";
  layDesk(W.desk, { s: whole ? fitScale() : V.s, cx: at.left + (whole ? A.cx : V.cx), cy: at.top + (whole ? A.cy : V.cy) });
  W.desk.style.setProperty("--lit", `${at.left + A.cx}px ${at.top + A.cy}px`);
  const empty = !hasPicture();
  W.empty.hidden = !empty;
  W.empty.querySelector("p").textContent = t.noProject;
  W.ws.classList.toggle("pv-looking", view === "look");
  W.sun.hidden = W.phone.hidden = view !== "look" || empty || ctx.media === "cd";
  W.zoom.hidden = empty || view === "look";
  W.note.hidden = empty;
  W.note.textContent = t.say[view];
  if (empty) return;
  const fileRings = ctx.project?.fileRegions?.() ?? [];
  const picture = ctx.project?.artworkRange?.();
  if (view === "look") {
    const onDesk = !!lampStage && ctx.media === "dvd" && !!lampOf();
    if (!onDesk) { g.fillStyle = "#000"; g.fillRect(0, 0, V.w, V.h); }
    if (ctx.media === "cd") { W.note.textContent = t.cdModel; return; }
    const { cx: ax, cy: ay, side } = A, squash = Math.cos(look.tilt * Math.PI / 180), lamp = lampOf();
    let status;
    if (lamp) {
      const mode = lamp.mode?.();
      if (lampMode !== mode) { lampView?.dispose(); lampView = null; lampMode = mode; }
      if (mode === "bw") W.note.textContent = `${bwModeLabel(api.lang())} · ${W.note.textContent}`;
      lampView ??= mode !== "bw" && lamp.colour ? new ColourPreview(draw) : new LampPreview({ onChange: draw });
      const pose = lookPose();
      const image = lampView.view({ rev: lamp.revision(), document: () => lamp.document(mode), pose, screen: side * V.dpr, exposure: look.exposure });
      if (image) g.drawImage(image, ax - side / 2, ay - side * squash / 2, side, side * squash);
      if (lampStage && ctx.media === "dvd" && image) {
        drawLampStage(g, {...V, cx: ax, cy: ay, s: side/120, squash}, pose,
          picture, ctx.project.dataRings?.() ?? [], root.dataset.theme === "dark", true);
      }
      status = { waiting: image ? "refining" : "loading", refining: "refining", error: "error" }[lampView.phase] ?? "ready";
    } else {
      try {
        if (!simulation) simulation = new SimView(ctx.project, draw);
        simulation.request(look);
      } catch { if (simulation) simulation.status = "error"; W.note.textContent = t.simError; return; }
      if (simulation.canvas.width && simulation.status !== "loading") g.drawImage(simulation.canvas,
        ax - side / 2, ay - side * squash / 2, side, side * squash);
      status = simulation.status;
    }
    W.note.textContent += status === "error" ? ` · ${t.simError}` : status === "loading" ? ` · ${t.loading}` : status === "refining" ? ` · ${t.refining}` : "";
    g.save();g.translate(ax,ay);g.scale(1,squash);
    drawFileGuides(g,{cx:0,cy:0,s:side/120,squash},fileRings,css,picture);g.restore();
    const scale = handleScale();
    for (const [el, x, y] of [[W.sun, look.lx, look.ly], [W.phone, look.cx, look.cy]]) {
      el.style.left = `${ax + x * scale}px`;
      el.style.top = `${ay - y * scale}px`;
    }
    return;
  }
  const R = V.s, cx = V.cx, cy = V.cy;
  // the disc's shadow on the desk: the same lamp, height and penumbra as the design page (editor-desk.mjs)
  g.save();
  g.shadowColor = root.dataset.theme === "dark" ? "rgb(10 17 20 / .6)" : "rgb(29 27 24 / .22)";
  g.shadowBlur = 5 * R * V.dpr; g.shadowOffsetX = -1.68 * R * V.dpr; g.shadowOffsetY = .93 * R * V.dpr;
  g.fillStyle = css("--face") || "#d6d1c8";
  g.beginPath(); g.arc(cx, cy, 60 * R, 0, Math.PI * 2); g.fill();
  g.restore();
  g.save();
  g.translate(cx, cy);
  g.beginPath(); g.arc(0, 0, 60 * R, 0, Math.PI * 2); g.clip();
  g.fillStyle = css("--face") || "#d6d1c8"; g.fillRect(-60 * R, -60 * R, 120 * R, 120 * R);
  if (src) g.imageSmoothingEnabled = R * 120 < src.width;
  if (!src) W.note.textContent += ` · ${t.loading}`;     // the bare disc until its picture is composed
  else if (view === "off") {
    // ring by ring, turned more the further from the middle of the measured span
    const mid = (r0 + r1) / 2, half = (r1 - r0) / 2;
    for (let mm = r0 - 1; mm < r1 + 1; mm += 0.5) {
      g.save();
      g.beginPath(); g.arc(0, 0, (mm + 0.52) * R, 0, Math.PI * 2); g.arc(0, 0, mm * R, 0, Math.PI * 2, true); g.clip();
      g.rotate(twist * Math.PI / 180 * ((mm - mid) / half) ** 2 * Math.sign(mm - mid || 1));
      g.drawImage(src, -60 * R, -60 * R, 120 * R, 120 * R);
      g.restore();
    }
  } else g.drawImage(src, -60 * R, -60 * R, 120 * R, 120 * R);
  g.globalAlpha = 1;
  // outside the drawable ring, dimmed; the hole in the middle
  g.fillStyle = css("--face-dim") || css("--dim");     // the disc where nothing is burned (design.css)
  g.beginPath(); g.arc(0, 0, 60 * R, 0, Math.PI * 2); g.arc(0, 0, r1 * R, 0, Math.PI * 2, true); g.fill("evenodd");
  g.beginPath(); g.arc(0, 0, r0 * R, 0, Math.PI * 2); g.fill();
  g.globalCompositeOperation = "destination-out";       // the hole shows the desk
  g.beginPath(); g.arc(0, 0, 7.5 * R, 0, Math.PI * 2); g.fill();
  g.restore();
  g.strokeStyle = css("--rule-strong"); g.lineWidth = 1;
  drawFileGuides(g,V,fileRings,css,picture);
  g.beginPath(); g.arc(cx, cy, 60 * R, 0, Math.PI * 2); g.stroke();
  W.zoom.textContent = `${Math.round(V.s * (ctx.project?.cellMm ?? 0.02) * 100)}%`;
}

// ---------------------------------------------------------------- words, start, leave
function words() {
  const t = T();
  if(ctx.reviewSaved)$("back").replaceChildren(api.lang()==='en'?'Back to the burn report':'返回刻录报告');
  W.pname.textContent = t.title;
  W.sub.textContent = ctx.project?.name ?? ctx.item?.name ?? "";
  W.view.setAttribute("aria-label", t.views);
  for (const b of W.view.children) { b.textContent = t.v[b.dataset.v]; b.setAttribute("aria-pressed", String(b.dataset.v === view)); b.disabled=!!ctx.reviewSaved && b.dataset.v==='look'; }
  W.sun.setAttribute("aria-label", t.light); W.sun.title = t.light;
  W.phone.setAttribute("aria-label", t.camera); W.phone.title = t.camera;
  W.zoom.title = `${t.fit} (0)`;
  buildRight(); draw();          // buildRight words Next (paintNext)
  place();                       // the switch and the words may be higher in this language
}
function bind(signal) {
  const unobserve = observeActivity(W.canvas, active => {
    canvasActive = active;
    if (!active) { simulation?.stop(); simulation = null; lampView?.pause(); }
    else draw();
  });
  signal.addEventListener('abort', unobserve, { once: true });
  const on = (el, ev, fn, o = {}) => el.addEventListener(ev, fn, { ...o, signal });
  on(W.view, "click", (e) => {
    const b = e.target.closest("[data-v]"); if (!b) return;
    if(ctx.reviewSaved && b.dataset.v==='look')return;
    view = b.dataset.v; if (view !== "look") { simulation?.stop(); simulation = null; lampView?.pause(); fit(); } words();
  });
  on(W.right, "click", (e) => {
    const a = e.target.closest("[data-a]")?.dataset.a;
    if (a === "reset-look") { Object.assign(look, lookFromDesign(), PHOTO_DEFAULTS); buildRight(); draw(); }
    if (a === "make") make();
    if (a === "remake") void remakeImage();
    if (a === "checkdisc") makeCheck();
    if (a === "calibrate") void detour();
    if (a === "cancel") cancel();
    if (a === "checkburn" && !ctx.batchDeferred) { const iso = state.checkIso; finish(ctx, state, { phase: "idle" }); leave(false); ctx.next?.(iso); }
  });
  on(W.right, "change", (e) => {
    if (e.target.dataset.a === "photophi") {
      if (state.phase === "making") return;
      ctx.setPhotoPhi?.(e.target.checked);
      if (state.phase !== "idle") state = ctx.state = { phase: "idle" };
      buildRight(); return;
    }
    if (e.target.dataset.a === "experimental") {
      if (state.phase === "making") return;
      ctx.setEffects?.(e.target.checked ? "experimental" : "bw");
      if (state.phase !== "idle") state = ctx.state = { phase: "idle" };
      buildRight(); draw(); return;
    }
    const k = e.target.dataset.photo;
    if (!k) return;
    look[k] = (k === "background" || k === "wear") ? Number(e.target.value) : Number(e.target.checked);
    if (k === "photoLook") {
      W.right.querySelectorAll('[data-photo="flash"], [data-photo="background"], [data-photo="wear"]').forEach(el => { el.disabled = !look.photoLook; });
      W.right.querySelector('.pv-rough-note').hidden = !look.photoLook;
    }
    draw();
  });
  on(W.right, "input", (e) => {
    const k = e.target.dataset.k, v = Number(e.target.value);
    if (k === "twist") twist = v;
    if (Object.hasOwn(look, k)) look[k] = v;
    const o = e.target.nextElementSibling; if (o) o.textContent = k === "twist" ? `${v.toFixed(2)}°` : lookValue(k, v);
    draw();
  });
  on(W.zoom, "click", fit);
  // pan and zoom like the design page; in the simulated view, drag the sun
  let drag = null;
  on(W.canvas, "pointerdown", (e) => { if (view === "look") return; W.canvas.setPointerCapture(e.pointerId); drag = { x: e.clientX, y: e.clientY, cx: V.cx, cy: V.cy }; });
  on(W.canvas, "pointermove", (e) => { if (!drag) return; V.moved = true; V.cx = drag.cx + e.clientX - drag.x; V.cy = drag.cy + e.clientY - drag.y; settle(); draw(); });
  on(W.canvas, "pointerup", () => { drag = null; });
  on(W.canvas, "wheel", (e) => {
    if (view === "look") return;
    e.preventDefault();
    const r = W.canvas.getBoundingClientRect(), p = [e.clientX - r.left, e.clientY - r.top];
    const mouse = e.deltaMode === 1 || (e.deltaX === 0 && Math.abs(e.deltaY) >= 50 && Number.isInteger(e.deltaY));
    if (e.ctrlKey) zoomAt(Math.exp(-e.deltaY * 0.01), ...p);
    else if (mouse) zoomAt(e.deltaY < 0 ? 1.18 : 1 / 1.18, ...p);
    else { V.cx -= e.deltaX; V.cy -= e.deltaY; V.moved = true; settle(); draw(); }
  }, { passive: false });
  for (const [el, x, y] of [[W.sun, "lx", "ly"], [W.phone, "cx", "cy"]]) {
    let active = false;
    const clamp = v => Math.max(-150, Math.min(150, v));
    on(el, "pointerdown", e => { el.setPointerCapture(e.pointerId); active = true; });
    on(el, "pointermove", e => {
      if (!active) return;
      const r = W.cv.getBoundingClientRect(), k = handleScale();
      look[x] = clamp((e.clientX - r.left - A.cx) / k);
      look[y] = clamp(-(e.clientY - r.top - A.cy) / k);
      draw();
    });
    for (const event of ["pointerup", "pointercancel", "lostpointercapture"]) on(el, event, () => { active = false; });
    on(el, "keydown", e => {
      const d = { ArrowLeft: [-5, 0], ArrowRight: [5, 0], ArrowUp: [0, 5], ArrowDown: [0, -5] }[e.key];
      if (!d) return; e.preventDefault(); look[x] = clamp(look[x] + d[0]); look[y] = clamp(look[y] + d[1]); draw();
    });
  }
  on(window, "keydown", (e) => {
    if (!isOn() || e.target.closest?.("input, select, textarea")) return;
    if (e.key === "0") fit();       // Esc is keys.js's: the Back button, which leaves
  });
  on(document, "dp-lang", () => { if (isOn()) words(); });
  on(window, "dp-lang", () => { if (isOn()) words(); });
  on($("back"), "click", (e) => { if (!isOn()) return; e.stopImmediatePropagation(); leave(); }, { capture: true });
  on($("next"), "click", (e) => {
    if (!isOn()) return;
    e.stopImmediatePropagation();
    const step = nextStep();
    if(step === 'review'){leave(false);ctx.next?.();return;}
    if (step === "batch") { const choose = ctx.chooseBatch; leave(false); choose(); return; }
    if (step === "calibrate") { void detour(); return; }
    if (step === "make" || step === "burn") void advanceToBurn(step);
  }, { capture: true });
  document.fonts?.ready.then(() => { if (!signal.aborted) place(); });
  const ro = new ResizeObserver(resize); ro.observe(W.cv); signal.addEventListener("abort", () => ro.disconnect());
  const mo = new MutationObserver(draw); mo.observe(root, { attributes: true, attributeFilter: ["data-theme"] }); signal.addEventListener("abort", () => mo.disconnect());
}
let toastEl = null, toastT = 0;
function toast(text) {
  if (!toastEl) { toastEl = document.createElement("div"); toastEl.className = "toast"; toastEl.setAttribute("role", "status"); document.body.append(toastEl); }
  toastEl.classList.add("on");
  clearTimeout(toastT);
  if (errorToast(toastEl, text, api.lang(), () => toastEl.classList.remove("on"))) toastT = setTimeout(() => toastEl.classList.remove("on"), 2600);
}

async function detour() {
  const active = ctx, signal = life.signal;
  if (active.calibrating) return;
  active.calibrating = true;
  paintNext();
  try { await active.calibrate(() => !signal.aborted); }
  catch (error) { toast(explain(error, api.lang())); }
  finally {
    active.calibrating = false;
    if (ctx === active && isOn()) paintNext();
  }
}

async function advanceToBurn(step) {
  const active = ctx, signal = life.signal;
  if (step === "make") await make();
  if (signal.aborted || state.phase !== "ready" || api.platform?.() === "darwin") return;
  const iso = state.iso;
  leave(false); active.next?.(iso);
}

export async function continueToBurn(homeApi, context) {
  context.calibrating = false;
  context.state = { phase: "idle" };
  start(homeApi, context);
  await restoration;
  if (!isOn() || ctx !== context) return;
  const step = nextStep();
  if (step === "make" || step === "burn") return advanceToBurn(step);
}

let releaseTimer;
const hasPicture = () => !!src || !!composing;
// The flat picture (the design and shift views, the file's progress disc). It took the page's thread for about 0.2 s
// on the way in, so the project composes it in a worker where it can; the lamp view does not wait for it. A picture
// that arrives for another work, or after the page is gone, is dropped.
function composePicture() {
  const project = ctx.project, render = () => { try { return project?.render(12) ?? null; } catch { return null; } };
  if (!project?.compose) { src = render(); return; }
  const mine = composing = {};
  project.compose(12).catch(render).then(canvas => {
    if (composing !== mine) return;
    src = canvas; composing = null;
    if (isOn()) if (src) draw(); else words();
  });
}
export function start(homeApi, context = {}) {
  api = homeApi; $ = api.$;
  if (life) leave(false);
  clearTimeout(releaseTimer);
  const same = context === ctx;
  ctx = context;
  designPlan = lampOf() ? editorActions().state() : null;
  if (!W) build();
  if (context.colourGuide) mountColourShootStyles();
  const cached = (same && ctx.state) || carried(ctx);
  const work = ctx.imageWork?.();
  const lookup = work && (cached?.phase !== "making" || cached.jobId) && !cached?.checkIso;
  state = ctx.state = lookup ? { phase: "restoring" } : cached ?? { phase: "idle" };
  if (!same) {
    view = ctx.media === "dvd" && !ctx.reviewSaved ? "look" : "design"; src = composing = null;
    lampView?.dispose(); lampView = null; Object.assign(look, lookFromDesign());
  }
  if (!src && !composing) composePicture();
  life = new AbortController();
  root.dataset.mode = "preview";
  root.classList.toggle('saved-burn-preview',!!ctx.reviewSaved);
  $("back").hidden = false;
  W.ws.classList.add("on");
  bind(life.signal);
  void loadCheckApplication(life.signal);
  words();
  restoration = lookup ? restoreImage(work, life.signal) : null;
  requestAnimationFrame(resize);
  return { leave };
}
export function leave(goBack = true) {
  root.classList.remove('saved-burn-preview');
  // a file being made carries on (it belongs to the work, see `jobs`); only the Cancel button stops it
  makeRing?.destroy(); makeRing = null;
  clearInterval(composeClock);
  life?.abort(); life = null;
  simulation?.stop(); simulation = null;
  lampView?.pause();
  W?.ws.classList.remove("on");
  clearTimeout(releaseTimer);
  releaseTimer = setTimeout(() => {
    if (life || !W) return;
    lampView?.dispose(); lampView = null; src = composing = null;
    W.canvas.width = W.canvas.height = 0;
    W.ws.remove(); W = null;
    clearTimeout(toastT); toastEl?.remove(); toastEl = null;
  }, api?.reduce ? 0 : 360);
  if (isOn()) root.dataset.mode = "";
  if (api) { $("next").disabled = false; $("back").hidden = true; }
  if (goBack) ctx?.back?.();
}
export function navigationState() { return {context: ctx, state: ctx?.state}; }
export async function resumeNavigation(homeApi, saved) {
  if (saved?.context) start(homeApi, saved.context);
  if (ctx && saved?.state && (!ctx.imageWork?.() || saved.state.checkIso)) {
    state = ctx.state = saved.state;
    words();
  }
  await restoration;
}
