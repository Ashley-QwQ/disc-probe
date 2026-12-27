// Display advice follows guide.py after_timing, after_geo, after_geo_stop and AFTER_BURN.
// These are instructions, never a substitute for a core verdict or a measurement.
import { manualSavedWords } from './photowords.mjs';

const pair = (zh, en) => ({zh, en});
export const skipRadiiLabel = pair('跳过这几段重测', 'Measure again, skipping these radii');
export const skipRadiiRetry = canResume => pair(
  `${canResume ? '续测可能还会停在这些半径。' : ''}请把原测量盘放回同一台光驱，跳过这几段再测。`,
  `${canResume ? 'Resuming may stop at the same radii. ' : ''}Put the original measurement disc back in the same drive and measure again, skipping these radii.`);

export function skipRadiiBands({missing_mm = [], span_mm: span, skipped_mm} = {}) {
  if (skipped_mm?.length || !Array.isArray(missing_mm)) return [];
  // Half a millimetre on each side leaves room for the nominal radius model.
  // Keep endpoints on tenths of a millimetre, rounded outwards.
  const bands = missing_mm.filter(band => Array.isArray(band) && band.length === 2)
    .filter(([a, b]) => Number.isFinite(a) && Number.isFinite(b) && a > .5 && b < 59.5 && a < b && b - a <= 4
      && (!span || a > span[0] + .002 && b < span[1] - .002))
    .map(([a, b]) => [Math.floor(a * 10 - 5) / 10, Math.ceil(b * 10 + 5) / 10])
    .sort((left, right) => left[0] - right[0]);
  const merged = [];
  for (const [a, b] of bands) {
    const last = merged.at(-1);
    if (last && a <= last[1]) last[1] = Math.max(last[1], b);
    else merged.push([a, b]);
  }
  return merged.some(([a, b]) => b - a > 5.1 + 1e-9) ? [] : merged;
}

// A measurement disc whose check after burning found a few spots that do not read back, and nothing wrong with the
// rest: it can still be measured, going around those spots (Mistyk, 2026-12-25). null when burning again is right.
// Spots at the very start or end of the recording need no band: measuring stays inside them, and the core refuses
// a band that reaches past the recorded area.
export const MAX_SKIPPED_SPOTS = 5;
export function measureAround(v, sectors) {
  if (v?.status !== 'completed' || v.differing || v.untested || !(v.unreadable > 0 && v.unreadable <= MAX_SKIPPED_SPOTS)
      || !(v.ok > 0) || v.failures?.length !== v.unreadable || !v.failures.every(f => Number.isFinite(f.radius_mm))) return null;
  const inside = f => sectors > 0 && Number.isFinite(f.lba) ? f.lba > sectors * .02 && f.lba < sectors * .97
    : f.radius_mm > 24.7 && f.radius_mm < 56.6;
  return {bands: skipRadiiBands({missing_mm: v.failures.filter(inside).map(f => [f.radius_mm - .05, f.radius_mm + .05])})};
}

const formatBands = bands => bands.map(([a, b]) => `${a.toFixed(1)}–${b.toFixed(1)} mm`).join(' · ');
export function skippedRadiiWords(bands) {
  const radii = formatBands(bands);
  return pair(`跳过的半径：${radii}。图案位置按两侧读数估算，可能有偏差。`,
    `Skipped radii: ${radii}. Positions estimated from either side may be off.`);
}
export function plannedSkipWords(bands) {
  const radii = formatBands(bands);
  return pair(`重测时将跳过 ${radii}。原测量盘只读。`, `Remeasuring will skip ${radii}. The original measurement disc is read only.`);
}
// Shared by the computer strip and the token-scoped phone page. New reader
// codes need only one entry here; unknown codes retain the server's explanation.
export const photoReasons = {
  ok: pair('照片可以用。', 'The photo is usable.'),
  no_rim: pair('把整张盘拍进画面，四周留一点边。', 'Keep the whole disc in frame with a little space around it.'),
  too_few_votes: pair('转动盘，移动灯光，让条纹更清楚。', 'Turn the disc and move the light to make the pattern clearer.'),
  few_inliers: pair('转动盘，再拍一张清楚的条纹。', 'Turn the disc and take another clear photo of the pattern.'),
  rings_not_found: pair('把整张盘拍进画面，移动灯光让圆环清楚。', 'Keep the whole disc in frame and move the light to show the rings.'),
  weak_peak: pair('条纹太弱。移动灯光，轻点盘面使相机对焦。', 'The pattern is faint. Move the light and tap the disc to focus.'),
  two_peaks: pair('有两个可能的位置。转动盘，换个角度重拍。', 'Two positions look possible. Turn the disc and retake from another angle.'),
  poor_angle_coverage: pair('转动盘，让更多方向的条纹出现在画面里。', 'Turn the disc to show the pattern in more directions.'),
  poor_radius_coverage: pair('把整张盘拍进画面，让内圈和外圈都清楚。', 'Keep the whole disc in frame so both inner and outer rings are clear.'),
  large_residual: pair('条纹位置对不上。把盘放平，拍全盘。', 'The pattern does not fit. Lay the disc flat and photograph the whole disc.'),
  unstable_L: pair('这张照片的位置读数不稳定。转动盘重拍。', 'The position reading varies within this photo. Turn the disc and retake.'),
  shape_not_1_over_r: pair('内外圈的读数对不上。拍全盘，移动灯光后重拍。换了几个角度都这样，可能是盘上的图本身 S 形弯了，照片修不了，按手册的网格盘方法标定。', 'Inner and outer readings disagree. Keep the whole disc in frame and move the light. If several angles all say this, the picture on the disc may itself bend in an S shape, which photos cannot correct; use the grid disc method in the manual.'),
  unreadable_image: pair('照片打不开。重新拍照，或从相册导出 JPEG 后再发。', 'The image could not be opened. Retake or export a JPEG from Photos and send it.'),
  duplicate_photo: pair('这张照片重复了。转动盘，拍一张不同角度的。', 'This photo is a duplicate. Turn the disc and take a different view.'),
};
export function photoReasonWords(photo = {}) {
  return Object.prototype.hasOwnProperty.call(photoReasons, photo.status) ? photoReasons[photo.status] : pair(photo.reason || '', photo.reason || '');
}
export function photoStateWords(photo = {}) {
  if (!photo.verdict) return pair('读取中', 'Reading');
  if (photo.verdict === 'ok') return pair('可以用', 'Usable');
  const reason = photoReasonWords(photo);
  return pair('重拍：' + reason.zh, 'Retake: ' + reason.en);
}
export function photoOverallWords(photos = [], verdict) {
  // An old ok read cannot cover newly arrived, as-yet unread photos.
  if (verdict === 'ok' && photos.length && photos.every(p => p.verdict))
    return pair('够了，回到电脑上看结果。', "That's enough. Look at the computer.");
  if (!photos.length) return pair('还没收到照片。拍第一张吧。', 'No photos yet. Take the first one.');
  if (photos.some(p => !p.verdict)) return pair(`已收到 ${photos.length} 张，正在读……`, `Received ${photos.length}. Reading…`);
  const ok = photos.filter(p => p.verdict === 'ok').length, more = Math.max(1, 2 - ok);
  return pair(`已收到 ${photos.length} 张，能用 ${ok} 张。再拍 ${more} 张不同角度的。`,
    `Received ${photos.length}, ${ok} usable. Take ${more} more from different angles.`);
}
// These words describe the saved file's decision, never the provisional photo read.
export function photoSaveWords(decision = {}) {
  const manual = manualSavedWords(decision);
  if (manual) return manual;
  if (decision.written === true && Number.isFinite(decision.frames)) return pair(
    `已保存照片偏移量（${decision.frames} frames）。与批次无关，换光驱要重拍。仅用于本次测量和刻录方式。`,
    `Photo offset saved (${decision.frames} frames). It applies to this measurement and burn method regardless of batch. Retake photos if you change drives.`);
  if (decision.written === true && Number.isFinite(decision.L_mm)) return pair(
    `预设已按照片校正位置（${decision.L_mm} mm）。换光驱要重拍。`,
    `The photos' position correction is in the preset (${decision.L_mm} mm). Retake photos if you change drives.`);
  if (decision.reason === 'invalid_preset') return pair(
    '预设文件读不出来。请重新保存预设。',
    'The preset file could not be read. Save the preset again.');
  const reasons = {
    different_run: pair('照片对应的是另一次测量。', 'The photos belong to a different geometry run.'),
    different_drive: pair('照片对应的是另一台光驱或另一台电脑。', 'The photos belong to a different drive or computer.'),
    unknown_drive: pair('无法确认测量用的光驱。', 'Could not identify the drive used for measurement.'),
    verdict_not_ok: pair('照片没有通过检查。', 'The photos failed the check.'),
    missing_L: pair('照片读数不可靠。', 'Unreliable photo reading.'),
    no_photo: pair('还没有照片结果。', 'No photo results yet.'),
    not_cd: null,
    invalid_photo: pair('照片记录无法读取或不完整。', 'The photo record is unreadable or incomplete.'),
  };
  // A DVD preset saved by an older core, which left the photos' correction out of it; disc-probe's own burn
  // files read it from the photos directly. Not a failure.
  if (decision.reason === 'not_cd') return pair(
    '这份预设里没有照片校正。DP 生成 DVD 刻录文件时直接用照片校正位置。',
    'This preset leaves out the photo correction. DP uses the photos directly to align DVD pictures.');
  const reason = reasons[decision.reason] || pair('未确认写入。', 'Save unconfirmed.');
  return pair('未保存照片偏移量：' + reason.zh, 'Photo offset not saved: ' + reason.en);
}
// The radii were measured, but the angle correction this disc needs cannot be used as it is (guide.UNUSABLE_CORRECTION).
export const correctionFailed = m => ['correction_unvalidated', 'correction_incomplete'].includes(m?.completion_status);
export function correctionReason(m = {}) {
  const v = m.correction_validation ?? {};
  if (m.completion_status === 'correction_incomplete') return pair(
    '重复测到的点太少，算不出角度修正。',
    'Too few repeat readings to correct the angle.');
  if (v.probe_limit === 'time' && !v.independent_checks) return pair(
    '时间用完了，没能检查角度修正。',
    'Time ran out before the angle check.');
  return pair('角度修正没通过检查。', 'The angle correction failed its checks.');
}
export const correctionNext = canResume => canResume
  ? pair('用原盘、原光驱接着测，不用重刻。', 'Resume with the same disc and drive. No new burn needed.')
  : pair('留着这张测量盘，再测一次。', 'Keep this measurement disc and measure it again.');
// When a result folder was measured, from its name (geo-E-20261215-100000): "12-15 10:00".
export const measuredAt = path => /-\d{4}(\d\d)(\d\d)-(\d\d)(\d\d)\d\d/.exec(String(path ?? ''))?.slice(1)
  .reduce((s, x, i) => s + ['', '-', ' ', ':'][i] + x, '') ?? null;
// An older measurement in use although a newer one failed on its angle correction.
// inLibrary: the page that says it is the disc library itself.
export function olderInUse({geo, newer, can_resume}, {inLibrary = false} = {}) {
  const old = measuredAt(geo), last = measuredAt(newer);
  return pair(`最近一次测量${last ? `（${last}）` : ''}的角度修正没通过，现在用的是之前那次${old ? `（${old}）` : ''}，刻出来可能会弯。${inLibrary ? '' : can_resume ? '先去盘库接着测。' : '先去盘库重测。'}`,
    `The angle correction of the latest measurement${last ? ` (${last})` : ''} did not pass. The one before it${old ? ` (${old})` : ''} is in use, and the picture may come out bent.${inLibrary ? '' : can_resume ? ' Continue measuring from the disc library first.' : ' Measure again from the disc library first.'}`);
}
// The figures behind the verdict, for a help request: without them nobody can tell noise from a run that broke off
// (Mistyk, 2026-12-26). Plain names from summary.json, the same in both languages.
export function measurementNumbers(part) {
  const m = part?.measurement;
  if (!m) return null;
  const v = m.correction_validation || {}, n = x => Number.isFinite(x) ? +x.toFixed(3) : null;
  const figures = {verdict: part.verdict, status: m.completion_status, points: m.points?.length, span_mm: m.span_mm?.join('-'), missing_mm: m.missing_mm?.length ? JSON.stringify(m.missing_mm) : null,
    sigma_deg: n(m.sigma_deg), repeat_cv_deg: n(v.repeat_cv_rms_deg ?? v.ladder_cv_rms_deg), check_rms_deg: n(v.independent_rms_deg),
    checks: v.independent_checks, limit: v.probe_limit, rotation: m.rotation, jitter_deg: m.jitter_deg?.length ? m.jitter_deg.map(n).join('/') : null};
  return Object.entries(figures).filter(([, x]) => x != null && x !== '').map(([k, x]) => `${k}=${x}`).join(', ');
}
// Body copy never contains terminal syntax. Actions are resolved from the same verdict.
export function recoveryKind(result = {}) {
  const part = result.geo || result.timing || result;
  const m = part.measurement || {}, reason = m.stopped || '';
  if (result.geo && correctionFailed(m)) return 'correction';
  const retry = {media:'media', slow:'slow', rung:'stopped_early', rotation:'rotation', unknown:'unknown',
    noisy:part.verdict === 'usable' ? 'usable' : 'too_noisy'}[m.retry_kind];
  if (retry) return retry;
  if (result.geo && m.missing_mm?.length) return 'coverage';
  if (result.calibratedOk === false && ['good', 'usable'].includes(part.verdict)) return 'calibration_failed';
  if (/medium|recorded area|fails on|cannot read/.test(reason)) return 'media';
  if (/not turning at a constant speed/.test(reason)) return 'rotation';
  if (!result.geo && m.rotation && !['unknown','CAV'].includes(m.rotation)) return 'rotation';
  return ['good','usable','too_noisy','drive_changed','narrow_span','stopped_early'].includes(part.verdict) ? part.verdict : 'unknown';
}
export function measurementRecovery(result = {}) {
  const part = result.geo || result.timing || result, m = part.measurement || {}, a = m.speed_advice;
  const kind = recoveryKind(result);
  if (kind === 'correction') {
    const why = correctionReason(m), next = correctionNext(m.can_resume);
    return pair(`${why.zh}${next.zh}`, `${why.en} ${next.en}`);
  }
  if (m.retry_kind === 'rung') {
    return m.failed_rung
      ? pair(`第 ${m.failed_rung} 处读不稳。测点已保存，留好测量盘。`, `Unsteady reading at point ${m.failed_rung}. Readings saved. Keep the disc.`)
      : pair('部分读数不稳。测点已保存，留好测量盘。', 'Some readings varied. Readings saved. Keep the disc.');
  }
  if (kind === 'slow') return pair('读盘超时。检查光驱连接，用原盘重试。',
    'Read timed out. Check the drive connection and retry with this disc.');
  if (m.retry_kind === 'noisy' && !result.geo) return pair(
    '转速读数不稳。用原盘换读速或光驱再试。', 'Unsteady readings. Try another speed or drive with this disc.');
  if (m.retry_kind === 'media') return pair(
    '反复读盘失败。先检查刻录和光驱连接。用的是图案盘就换成随机数据测量盘。',
    'Repeated read errors. Check the burn and drive connection. Replace a picture disc with a random-data measurement disc.');
  if (kind === 'coverage') {
    const bands = m.missing_mm.map(([lo, hi]) => `${lo.toFixed(2)}–${hi.toFixed(2)} mm`).join(' · ');
    return pair(`缺少读数：${bands}。用原盘、原光驱补测。`,
      `Missing readings at ${bands}. Use the same disc and drive.`);
  }
  if (kind === 'calibration_failed') return pair('查看详情，用原盘重试。',
    'See Details and retry with the same disc.');
  if (!result.geo && m.rotation === 'CLV' && a) {
    const route = a.media === 'bd'
      ? pair(' 可在终端使用 BD 的 CLV 分区拟合。', ' The BD CLV zone fit is available in Terminal.')
      : a.media === 'cd'
        ? pair(' CD 恒定线速度实验需另测速度或轨距，不能确定图案位置。', ' The experimental CD CLV method needs a separate speed or pitch measurement and cannot position a picture.')
        : pair('', '');
    const body = a.exhausted
      ? a.all_clv
        ? pair(`这台光驱在所有试过的 ${a.media.toUpperCase()} 速度下似乎都保持恒定线速度。请换一台光驱。`, `This drive appears to keep a constant linear speed for ${a.media.toUpperCase()}s at every speed tried. Try another drive.`)
        : pair('列表中的速度都试过了，请换一台光驱。', 'Every speed on the list has been tried. Try another drive.')
      : pair(`转速不稳。用原盘试试 ${a.next_speed} kB/s。`, `Rotation varied. Retry this disc at ${a.next_speed} kB/s.`);
    return pair(body.zh + route.zh, body.en + route.en);
  }
  if (m.completion_status && m.completion_status !== 'target_reached') return pair(
    `仅测到 ${JSON.stringify(m.coverage?.measured_intervals_mm || m.span_mm || [])} mm；范围外靠估算，不能据此刻整盘。`,
    `Partial measurement. Measured radii: ${JSON.stringify(m.coverage?.measured_intervals_mm || m.span_mm || [])} mm. Estimates beyond this range cannot validate the whole disc.`);
  if (m.correction && ['good','usable'].includes(part.verdict)) return pair(
    '轨距不均，刻图时自动修正。',
    'Uneven track pitch is corrected automatically.');
  return ({
    good: pair('测量可用，可以保存。', 'The measurement is usable and ready to save.'),
    usable: pair('个别读数不稳，仍可用。', 'A few readings varied but the result is usable.'),
    too_noisy: pair('这次读数太乱，不能依赖。保留这张测量盘，重新检查转速再测；仍然如此时，试试其他读取速度或光驱。', 'The readings are too noisy to rely on. Keep this measurement disc, check rotation and measure again. If this persists, try another reading speed or drive.'),
    drive_changed: pair('光驱在测量前后的状态不一致，不能依赖这次结果。保留这张盘，重新检查转速并测量。', 'The drive behaved differently before and after measuring. Do not rely on this result. Keep the disc, check rotation and measure again.'),
    narrow_span: pair('只测准了盘面的一部分，范围以外还需要补测。保留这张盘，检查转速后重新测量。', 'Only part of the disc was measured. The rest still needs measuring. Keep this disc, check rotation and measure again.'),
    stopped_early: pair('测量中途停了，整盘测量尚未完成。请保留这张测量盘。', 'Measuring stopped early. The whole-disc measurement is incomplete. Keep this measurement disc.'),
    unknown: pair('还不知道结果是否可用。先保留数据，重新检查转速；若仍无法确定，请查看详情中的分析方法，不必急着重刻。', 'It is not known whether this result is usable. Keep the data and check rotation again. If it remains uncertain, see Details for analysis before burning another disc.'),
    rotation: pair('弹出并放回原盘，再测转速。仍不稳就换读速或光驱。', 'Eject and reload this disc. Check rotation again. If still unsteady, try another speed or drive.'),
    media: pair('有图案或其他内容时，只测数据区（见详情）。若整盘都是测量数据，盘可能已坏，换同批空白盘。', 'On a mixed disc, measure only the test area (see Details). A full measurement disc may be damaged. Try a fresh blank from this batch.'),
  })[kind];
}
export function recoveryAction(result = {}, {skipSupported = false} = {}) {
  const kind = recoveryKind(result);
  const m = (result.timing || result).measurement || {};
  if (skipSupported && result.geo?.path && ['coverage', 'stopped_early'].includes(kind)
      && !['drive_changed', 'too_noisy'].includes(result.geo.verdict)) {
    const bands = skipRadiiBands(result.geo.measurement ?? {});
    if (bands.length) return {id:'skip', label:skipRadiiLabel, bands};
  }
  if (kind === 'correction' && result.geo.path && result.geo.measurement.can_resume)
    return {id:'coverage', label:pair('接着测', 'Continue measuring')};
  if (result.geo?.path && result.geo.measurement?.retry_kind === 'rung' && result.geo.measurement.can_resume)
    return {id:'coverage', label:pair('从中断处继续测几何', 'Continue geometry from the interruption')};
  if (kind === 'coverage' && result.geo?.path && result.geo.measurement.can_resume)
    return {id:'coverage', label:pair('补测空档', 'Measure missing radii')};
  if (!result.geo && m.rotation === 'CLV' && m.speed_advice?.exhausted)
    return {id:'drive', label:pair('选择其他光驱', 'Choose another drive')};
  if (['good','usable'].includes(kind) && result.geo) return {id:'save', label:pair('保存测量', 'Save measurement')};
  if (kind === 'media') return {id:'blank', label:pair('换空白盘并检测', 'Check a new blank')};
  return {id:'measure', label:pair('检查转速并重测', 'Check rotation and remeasure')};
}
// The executor is shared by the UI and drive-free tests. Geometry starts only after a usable CAV check.
export async function remeasure(run, previous = {}, speed = null) {
  const m = (previous.timing || previous).measurement || {}, a = m.speed_advice;
  if (speed == null && m.rotation === 'CLV' && a?.exhausted) return previous;
  const chosen = speed ?? (m.rotation === 'CLV' ? a?.next_speed : null);
  const timing = await run('timing', chosen ? {speed:Number(chosen)} : {});
  if (!['good','usable'].includes(timing?.verdict) || timing.measurement?.rotation !== 'CAV') return {timing};
  const geo = await run('geo', {speed:'keep'});
  return {timing, geo};
}
export function recoveryCommands(result, {drive, media, sectors}) {
  const part = result.geo || result.timing || {}, kind = recoveryKind(result);
  const base = `python -m discprobe`, flags = `--drive ${JSON.stringify(drive)} --media ${media}`;
  const m = part.measurement || {}, a = m.speed_advice;
  if (!result.geo && m.rotation === 'CLV' && a) {
    const commands = a.next_speed ? [`${base} timing ${flags} --speed ${a.next_speed}`] : [];
    if (media === 'bd') commands.push(`${base} geo ${flags} --speed keep --bd-zones 25`);
    return commands.join('\n');
  }
  const commands = [`${base} timing ${flags}`, `${base} geo ${flags} --speed keep`, `${base} timing ${flags} --speed SPEED`, `${base} geo ${flags} --speed keep`];
  if (result.geo?.path && m.can_resume) commands.unshift(`${base} geo ${flags} --resume ${JSON.stringify(part.path)}`);
  if (kind === 'media' || kind === 'stopped_early') commands.push(`${base} geo ${flags} --ranges START-END`);
  if (kind === 'narrow_span') {
    commands.push(`${base} disexport --media ${media} --geo ${JSON.stringify(part.path)} --sectors ${sectors} --r-min START --r-max END --output presets/fitted.json`);
  }
  if (kind === 'unknown' && result.geo?.path) commands.push(`python tools/geo_polyfit.py ${JSON.stringify(part.path)}`);
  if (part.measurement?.correction && part.path) commands.push(`${base} image --media ${media} --geo ${JSON.stringify(part.path)} --correction ${JSON.stringify(part.path + '/' + part.measurement.correction)} --picture my_picture.png --output iso/picture.iso`);
  return commands.join('\n');
}
export const cdPhoto = pair(
  'CD 位置还没校准。换角度补拍，或导出 DIS 预设，用另一张同批空白盘在 DiscImageStudio 精细标定后再刻图。',
  'CD alignment is incomplete. Take more photos from different angles, or export a DIS preset and fine-calibrate in DiscImageStudio on another blank from this batch before burning the picture.');
export const cdMeasurementBurnMinutes = 11;
export const geometryTimeNote = pair('轨距不均时，测量会久一些。', 'Uneven track pitch takes longer to measure.');
export function calibrationBudget(media) {
  if (media === 'bd') return pair('BD 仍在试验中，耗盘和总用时未知。', 'BD is experimental. Disc count and total time are unknown.');
  if (media === 'dvd') return pair('备 4 张同批空白盘。顺利的话只用 2 张，约 1 小时。', 'Have 4 blanks from one batch ready. If all goes well you use 2, in about an hour.');
  return pair('同批空白盘约 3 张，偏差大时用第 4 张。', 'Plan for 3 blanks from one batch, or 4 if alignment is far off.');
}
export function budgetHTML(media, lang) {
  return `<section class="cal-budget">${calibrationBudget(media)[lang]}</section>`;
}
export const afterBurn = [
  pair('关灯，把手机手电筒放在眼旁。数据面朝你，离眼约一米。慢慢倾斜、转动盘，避开倒影，在盘面暗下来时找图。', 'Turn off the lights and hold a phone torch beside your eyes. Face the data side towards you about a metre away. Tilt and turn the disc slowly to avoid reflections. Look for the picture as the surface darkens.'),
  pair('位置对了，同批盘可复用测量。看不见图先别再刻，依次查光照、刻录报告和标定。线条扭曲或断开时，核对批次和刻录机。光照和报告都正常、线仍扭曲，才用另一张空白盘刻网格，判断是标定还是原图的问题。', 'If aligned, reuse the measurement for this batch. No picture? Hold off on burning. Check lighting, the burn report and calibration in order. For twisted or broken lines, check the batch and burner. Only if lighting and the report are fine and lines still twist, burn a grid on a fresh blank to check whether the artwork or calibration is at fault.'),
  pair('写入失败或中断后，DVD+R、DVD-R、CD-R 不能再用。换空白盘，再失败就换刻速。', 'If writing fails or stops, DVD+R, DVD-R and CD-R discs cannot be reused. Use a fresh blank. If it fails again, change speed.'),
];
// Why `calibrate` stopped (calibrate.py Stopped reasons), in words, with what to do next. burnStarted: the
// page saw the burn report a result, so the disc may be partly written. Unknown reasons are shown as they are.
export function stopReason(reason = '', {burnStarted = false} = {}) {
  const r = String(reason);
  let m;
  if (/the drive's speed is not steady/.test(r)) return pair('内外圈转速不一致。用原盘重测，仍不稳就换光驱。', 'Rotation varied between the inner and outer rings. Retry with the same disc. If it keeps happening, change drives.');
  if (/the burn did not finish/.test(r)) return burnStarted
    ? pair('测量盘没刻完，不能再用。换同批空白盘，点“重新检测”。', 'Incomplete burn. This disc cannot be reused. Insert a blank from the same batch and choose Check again.')
    : pair('尚未写入。检查光驱和盘，再点“重新检测”。', 'Disc untouched. Check the drive and disc, then choose Check again.');
  if (/no disc is ready/.test(r)) return pair('没有准备好的盘。放回测量盘，等灯不闪了再检测。', 'Disc not ready. Put the measurement disc back and check again once the light stops flashing.');
  if (/is blank, not a measurement disc/.test(r)) return pair('这是空白盘。放回测量盘再检测。', 'This disc is blank. Put the measurement disc back and check again.');
  if ((m = /the disc is a (\w+) disc, not (\w+)/.exec(r))) return pair(`光驱里是 ${m[1].toUpperCase()} 盘，这里要的是 ${m[2].toUpperCase()}。换对的盘再检测。`, `The drive holds a ${m[1].toUpperCase()} disc; this needs ${m[2].toUpperCase()}. Put the right disc in and check again.`);
  if ((m = /maker code is (.+), not (.+)/.exec(r))) return pair(`这张盘的厂商编号是 ${m[1]}，不是这批的 ${m[2]}。放回同批的测量盘。`, `This disc's maker code is ${m[1]}, not this batch's ${m[2]}. Put this batch's measurement disc back.`);
  if (/recordable capacity is unknown/.test(r)) return pair('不知道这批空白盘的总容量，没法写预设。在终端用 calibrate --sectors 给出空白盘的容量。', 'The blank disc capacity is unknown, so no preset could be written. In Terminal, give it with calibrate --sectors.');
  if ((m = /the (timing|geo) measurement was not usable/.exec(r))) return m[1] === 'timing'
    ? pair('转速检查没通过。弹出再放回原盘重测，仍不行就换读速或光驱。', 'Rotation check failed. Reload this disc and retry. If it fails again, change read speed or drive.')
    : pair('盘面测量不能用。用原盘检查转速后重测。', 'Unusable result. Check rotation and remeasure this disc.');
  if (/the preset was not written/.test(r)) return pair('预设未保存，测量还在。请再保存一次。', 'Preset not saved. Measurements kept. Try saving again.');
  if (/cancelled/.test(r)) return pair('已取消，已测数据保留。', 'Cancelled. Readings kept.');
  return pair(r, r);
}

// The words for a job that failed, from its log lines. A command that stops prints "Stopped: <why>", then
// where its diagnostics went, then "Next: <advice>" (zh: 已停止： / 下一步：). The last line alone is only the
// advice, so the reason comes first; without a Stopped line the last line is all there is.
export function jobFailureText(lines = []) {
  const stop = /^(?:Stopped|已停止)[:：]/, next = /^(?:Next|下一步)[:：]/;
  const at = lines.findLastIndex((line) => stop.test(line));
  if (at < 0) return lines.at(-1) ?? '';
  return [lines[at], lines.slice(at + 1).find((line) => next.test(line))].filter(Boolean).join(' ');
}

// ---------------------------------------------------------------- the start guide (guide.js)
// What a newcomer has to know before the first disc: why not burn the picture straight away, what to have
// ready, and what each disc is for. How light makes the picture is in learn/, one link away.
// A measured DVD goes straight to the picture; its check disc is for a picture that comes out bent. A CD has an
// offset that timing cannot see, so its check disc always comes first.
export const firstDisc = {
  title: media => media === 'dvd' ? pair('第一次刻图，最少用两张光盘', 'Your first picture takes as few as two discs')
    : pair('第一次刻图，通常要用三张光盘', 'Your first picture usually takes three discs'),
  why: media => media === 'dvd'
    ? pair('同一种盘，每批都有肉眼看不出的差别。直接刻，图会扭得认不出来。所以先刻一张盘，让光驱自己测量，不用拍照。下一张就刻你的图。', 'Every batch of discs is slightly different, so a picture burned straight away comes out unrecognisable. The drive measures the first disc by itself, no photos needed. The next one gets your picture.')
    : pair('同一种盘，每批都有肉眼看不出的差别。直接刻，图会扭得认不出来。先用一张盘测量，再用一张检查图案的位置。偏得多就得再查一次，第四张才刻你的图。', 'Every batch of discs is slightly different, so a picture burned straight away comes out too distorted to recognise. The first disc is for measuring, the second for checking, and the third gets your picture.'),
  need: media => media === 'bd'
    ? pair('用蓝光盘刻图需要蓝光刻录机、手机和同一盒的空白蓝光盘。这项功能还在试验中，需要几张盘还不确定。第一次建议用 DVD。', 'We recommend DVDs for your first picture. Blu-ray support is experimental, so we don’t know how many discs you’ll need. To try it, you’ll need a Blu-ray burner, a phone and blank Blu-ray discs from the same pack.')
    : media === 'cd' ? pair('准备一台能刻录 CD 的光驱、一部手机和同一盒里的四张空白 CD-R。留一张备用。刻过的盘不能擦除。', 'You’ll need a CD burner, a phone and four blank CD-R discs from the same pack. The fourth is a spare.')
    : pair('准备一台能刻录 DVD 的光驱和同一盒里的四张空白 DVD-R 或 DVD+R。顺利的话只用两张。图歪了，才用到另外两张和手机。刻过的盘不能擦除。', 'You’ll need a DVD burner and four blank DVD-R or DVD+R discs from the same pack. Two are enough if all goes well. The rest, and a phone, are for fixing a bent picture.'),
  after: pair('以后用同一批光盘，就能直接刻图，不用再量。', 'After that, discs from the same batch go straight to your picture.')};
const firstDiscSteps = [
  {id: 'measure', title: pair('测量盘', 'Measurement disc'), time: pair('约 20 到 45 分钟', 'About 20 to 45 minutes'),
    body: pair('放入一张空白盘，点击确认。光驱会刻入测量用的数据，再自动测量，你不用守着。', 'Insert a blank disc and confirm the burn. The drive then measures it by itself, so you can step away.'),
    go: pair('刻录测量盘', 'Burn measurement disc')},
  {id: 'check', title: pair('检查盘', 'Check disc'), time: pair('刻录约 15 分钟，拍照的时间另算', 'About 15 minutes, plus photos'),
    body: pair('软件会刻一个测试图案。取出盘，用手机拍两三张照片，传到电脑。软件会算出偏了多少，刻图时自动纠正。没拍好就重拍，不用重刻。', 'The app burns a test pattern. Take two or three photos of it with your phone, and the app works out how far off it is. If a photo fails, retake it; the disc is still good.'),
    go: pair('刻录检查盘', 'Burn check disc')},
  {id: 'picture', title: pair('你的图', 'Your picture'), time: pair('刻录约 15 分钟', 'About 15 minutes'),
    body: pair('选一张图刻在光盘发亮的那面。平时只能看到彩虹色的反光。关灯，把手电放在眼睛旁照着光盘。慢慢转动光盘，角度对了就能看见图。', 'Burn any picture onto the shiny side. To see it, turn off the lights, shine a torch from beside your eye and turn the disc slowly.'),
    go: pair('选图并刻录', 'Choose a picture to burn')}];
const bentCheck = {...firstDiscSteps[1], optional: true, title: pair('图歪了？再刻检查盘', 'Picture bent? Check disc'),
  body: pair('软件会刻一个测试图案。用手机拍两三张照片，传到电脑，软件会算出偏了多少。重新刻图时自动纠正。没拍好就重拍，不用重刻。', 'Burn a test pattern and take two or three phone photos of it. Your next burn is then corrected. If a photo fails, retake it; the disc is still good.')};
const discSteps = media => media === 'dvd' ? [firstDiscSteps[0], firstDiscSteps[2], bentCheck] : firstDiscSteps;
// The three discs with what `journey` knows about each: done, now, or a problem in the calibration page's
// own words. `photographed` is whether the saved batch holds usable photos of a check disc. A disc the program
// cannot see (an unphotographed check disc, a burned picture) is never marked done.
export function threeDiscs(state = {}, media = 'dvd', {photographed = false} = {}) {
  const g = journey(state, {media}), row = Object.fromEntries(g.rows.map(r => [r.id, r]));
  const done = id => row[id]?.status === 'done';
  // a usable geometry is enough: it may be imported, or its disc image cleaned up since
  const measured = done('geo'), checked = measured && photographed;
  // Only a CD has to be checked before its picture.
  const now = g.offline ? null : !measured ? 'measure' : checked || done('picture') || media !== 'cd' ? 'picture' : 'check';
  const problem = measured ? null : ['timing', 'geo'].map(id => row[id]).find(r => r?.status === 'problem');
  return {
    steps: discSteps(media).map(s => ({...s, now: s.id === now, done: s.id === 'measure' ? measured : s.id === 'check' && checked,
      problem: s.id === 'measure' && problem ? problem.unknown : null})),
    // what stands in the way before any disc
    stop: g.offline ? pair('软件后台没有响应，暂时读不到进度。请稍后再试。', 'The background service isn’t responding, so the app can’t load your progress. Try again in a moment.') : done('ready') ? null : row.ready.unknown,
    next: g.offline || !done('ready') ? {kind: 'refresh', label: g.offline ? pair('重新读取进度', 'Reload progress') : pair('重新查找光驱', 'Scan for drives again')}
      : {kind: now, label: problem ? pair('重新测量这张盘', 'Measure this disc again') : firstDiscSteps.find(s => s.id === now).go}};
}
export const disShortcut = {
  button: pair('导入 DIS 预设', 'Import a DIS preset'),
  missing: pair('这个版本的核心没有提供预设导入。', 'This core does not offer preset import.')};

// Where the person is, from what is on disk. Programs can only check files and drive answers: a burn that
// ended, a disc in the drive and a picture seen under a lamp are the person's, so those rows say "unknown"
// instead of "done". `state` is /api/state.
export function journey(state = {}, {media} = {}) {
  media = media || state.media || 'dvd';
  const cd = media === 'cd', bd = media === 'bd';
  const steps = Object.fromEntries((state.steps || []).map(s => [s.id, s]));
  const offline = !(state.steps || []).length;
  const rows = [];
  const add = (id, status, zh, en, known, unknown, next, extra = {}) => rows.push({id, status, title: pair(zh, en), known, unknown, next, ...extra});
  if (offline) {
    const gone = pair('读不到电脑上的进度：本机服务没有回应。', 'Cannot read progress: the local service did not answer.');
    const gonest = pair('这一步是否完成还不知道。启动 webui 后再看。', 'Whether this step is done is not known. Start webui and look again.');
    for (const [id, zh, en] of [['ready', '软件和光驱', 'Software and drive'], ['disc1', '第 1 张：测量盘', 'Disc 1: measurement disc'], ['timing', '测转速', 'Check the speed'],
      ['geo', '测盘面几何', 'Measure the geometry'], ['check', '第 2 张：检查盘', 'Disc 2: check disc'], ['picture', '做出第一张成品的文件', 'Make the file for the first picture'], ['burn', '刻成品，看盘', 'Burn it and look']])
      add(id, 'unknown', zh, en, gone, gonest, {kind: 'refresh', label: pair('重新读取进度', 'Read the progress again')});
    return {rows, current: rows[0]?.id || null, offline,
      milestone: {reached: false, words: pair('读不到进度，不知道能不能刻第一张成品。', 'Progress cannot be read, so it is not known whether you can burn the first picture.')}};
  }
  const ready = !!(steps.packages?.done && steps.drive?.done);
  add('ready', ready ? 'done' : 'problem', '软件和光驱', 'Software and drive',
    ready ? pair('需要的 Python 包齐了，光驱可见。', 'The Python packages are there and a drive is visible.') : pair('缺软件，或看不到光驱。', 'Missing packages, or no drive visible.'),
    ready ? null : steps.packages?.done ? pair('没有找到光驱：接好、放进盘，再读一次。', 'No drive found: connect it, put a disc in, and read again.')
      : pair('缺 Python 包：' + (steps.packages?.detail || ''), 'Missing Python packages: ' + (steps.packages?.detail || '')),
    {kind: 'refresh', label: pair('重新检查光驱', 'Check the drive again')}, {data: steps.drive?.detail});
  const d1 = steps.random_disc || {}, fileMade = /burn it/.test(d1.detail || '');
  add('disc1', d1.done ? 'done' : fileMade ? 'unknown' : 'todo', '第 1 张：测量盘', 'Disc 1: measurement disc',
    d1.done ? pair('测量盘已经测过。', 'The measurement disc has been measured.') : fileMade ? pair('测量文件已经生成。', 'The measurement file is made.') : pair('还没有测量盘。', 'There is no measurement disc yet.'),
    fileMade && !d1.done ? pair('盘有没有刻好、是不是在光驱里，程序还不知道，要放进去测了才知道。', 'Whether the disc was burned and is in the drive is not known until it is measured.') : null,
    {kind: 'newwork', label: pair('去标定这批盘', 'Calibrate this batch')});
  const trouble = (step, part) => {
    const kind = recoveryKind({[part]: {verdict: step.verdict}});
    return !step.done && step.verdict && ['too_noisy', 'drive_changed', 'narrow_span', 'stopped_early', 'unknown'].includes(kind) ? measurementRecovery({[part]: {verdict: step.verdict}}) : null;
  };
  for (const [id, zhName, enName] of [['timing', '测转速', 'Check the speed'], ['geo', '测盘面几何', 'Measure the geometry']]) {
    const step = steps[id] || {}, words = trouble(step, id);
    add(id, step.done ? 'done' : words ? 'problem' : 'todo', zhName, enName,
      step.done ? (id === 'timing' ? pair('转速稳定，结果可用。', 'The speed is steady and the result is usable.') : pair('盘面几何测好了。', 'The geometry is measured.'))
        : words ? pair('做过一次，结果不能用。', 'It ran once, but the result cannot be used.') : pair('还没测。', 'Not measured yet.'),
      words, {kind: 'newwork', label: pair('去标定这批盘', 'Calibrate this batch')}, {data: step.done ? step.detail : null});
  }
  add('check', 'unknown', '第 2 张：检查盘', 'Disc 2: check disc',
    pair('这一步程序读不到进度。', 'The program cannot read progress for this step.'),
    cd ? pair('CD 还缺一个沿轨常数，要靠检查盘的照片读出来；没有它，径向线可能扭。', 'A CD still needs an along-track constant, read from photos of the check disc. Without it, radial lines may twist.')
      : pair('偏了多少，要刻检查盘、拍照才知道。DVD 可以先刻图，图歪了再查。', 'How far off it is is not known until you burn a check disc and photograph it. A DVD can go straight to the picture; check it if the picture comes out bent.'),
    {kind: 'newwork', label: pair('去标定，拍照检查', 'Calibrate and photograph')}, {optional: !cd && !bd, human: true});
  const pic = steps.picture_iso || {};
  add('picture', pic.done ? 'done' : 'todo', '做出第一张成品的文件', 'Make the file for the first picture',
    pic.done ? pair('成品的刻录文件已生成。', 'The burn file for the picture is made.') : pair('还没有成品的刻录文件。', 'There is no burn file for the picture yet.'),
    pic.done ? pair('文件做好了不等于盘刻好了。', 'A finished file is not a burned disc.') : null,
    {kind: 'newwork', label: pair('开始新作品', 'Start a new work')}, {data: pic.done ? pic.detail : null});
  add('burn', 'unknown', '刻成品，看盘', 'Burn it and look',
    pair('刻录和看盘都在电脑之外，程序只知道刻录页给出的报告。', 'Burning and looking happen outside the program; it only knows what the burn page reports.'),
    pair('图在不在盘上，只有你在暗处看了才知道。没出图先查光照、刻录报告和几何。', 'Whether the picture is on the disc is only known when you look in the dark. If it does not show, check the light, the burn report and the geometry.'),
    {kind: 'trouble', label: pair('看没出图先查什么', 'See what to check if nothing shows')}, {human: true});
  // The row to do now: the first not done and not merely optional. A row the program cannot confirm stays
  // "unknown" until it is; it is never skipped as if it were done.
  const now = rows.find(r => r.status !== 'done' && !r.optional);
  if (now) now.now = true;
  const reached = !!pic.done && ['ready', 'disc1', 'timing', 'geo'].every(id => rows.find(r => r.id === id)?.status === 'done');
  return {rows, current: now?.id || null, offline: false,
    milestone: {reached, words: reached
      ? (cd ? pair('可以刻第一张成品了，但 CD 的沿轨常数还没确认，径向线可能扭。', 'You can burn the first picture, but the CD along-track constant is not confirmed and radial lines may twist.')
        : pair('可以刻第一张成品了。刻完之后，图在不在盘上要你自己看。', 'You can burn the first picture. Whether it shows on the disc is for you to see after burning.'))
      : pair('还不能刻第一张成品：上面还有没做完的步骤。', 'Not ready to burn the first picture: steps above are not finished.')}};
}
// What to check when no picture shows, in the order that costs least. Another disc is only suggested with
// its reason stated (`reburn`); nothing here starts a burn.
export const troubleChecks = [
  {id: 'light', title: pair('先换个角度照一照', 'Try another angle first'),
    body: pair('关灯，手机手电放在眼睛旁边。亮面朝你，离眼约一米。倾斜到看不见手电的倒影，再慢慢转动，直到图案显出来。', 'Turn off the lights and hold a phone torch beside your eye. Shiny side facing you, about a metre away. Tilt until the torch’s reflection is gone, then turn the disc slowly until the picture appears.'),
    reburn: null},
  {id: 'burn', title: pair('再看刻录报告', 'Check the burn report'),
    body: pair('“写入”和“关盘”都成功，只有零星几个坏块，就不用管。', 'If Written and Closed both succeeded and only a few bad blocks are scattered about, the burn is fine.'),
    reburn: pair('写入或关盘失败，或者坏块很多，就要重刻，因为盘上的数据有错。换一张空白盘，再换个刻录速度。', 'Burn again if writing or closing failed, or there are many bad blocks, because the data on the disc is wrong. Use a fresh blank and a different speed.')},
  {id: 'geo', title: pair('看得见图，但线条扭曲或断开？', 'Picture visible, but lines warped or broken?'),
    body: pair('先核对是不是同一批盘、同一台光驱。都没换过，就刻一张检查盘，拍照让软件校正位置。', 'Check that the batch and the drive are the same as when you measured. If they are, burn a check disc and photograph it so the app can correct the position.'),
    reburn: pair('拍照校正后还是扭曲，再刻一张网格盘找原因：网格也弯，是测量不准；网格是直的，是原图的问题。', 'Still warped after that? Burn a grid disc to find out why. If the grid bends too, the measurement is off. If it is straight, the problem is in the picture.')},
];
export const troubleNote = pair('先别急着再刻一张，按顺序查这三项。', 'Hold off on burning another disc. Check these three in order.');

// Only add instructions that the phase itself does not give.
export function stepAdvice(phase, ctx = {}) {
  if (phase === 'review' && ctx.good === false && !ctx.replace)
    return pair('先别用这次结果刻图。保留原盘，不用重刻。', 'Don’t use this result for a picture yet. Keep the disc. No new burn needed.');
  if (phase === 'saved' && ctx.photoTaken && !ctx.onward)
    return pair('回到上一步，重新生成刻录文件以应用照片修正。', 'Go back and make a new burn file to apply the photo correction.');
  return null;
}
export function adviceHTML(phase, lang, ctx = {}) {
  const next = stepAdvice(phase, ctx);
  if (!next) return '';
  return `<div class="cal-guide"><p><b>${lang === 'en' ? 'Next: ' : '下一步：'}</b>${lang === 'en' ? next.en : next.zh}</p></div>`;
}
