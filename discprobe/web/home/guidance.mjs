// Display advice follows guide.py after_timing, after_geo, after_geo_stop and AFTER_BURN.
// These are instructions, never a substitute for a core verdict or a measurement.
import { manualSavedWords, photoCountAdvice } from './photowords.mjs';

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

const formatBands = bands => bands.map(([a, b]) => `${a.toFixed(1)}–${b.toFixed(1)} mm`).join(' · ');
export function skippedRadiiWords(bands) {
  const radii = formatBands(bands);
  return pair(`跳过的半径：${radii}。这些区域的图案位置按两侧的测量值插算，可能有偏差。`,
    `Skipped radii: ${radii}. Picture positions in these areas are interpolated from the measurements on either side and may be off.`);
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
    `沿轨常数已写入：L = ${decision.frames} frames。来自照片，盘批次无关，换光驱要重拍；只适用于这次几何测量和刻录路径。`,
    `Along-track constant written: L = ${decision.frames} frames. From photos, independent of disc batch; rephotograph after changing drives. Only for this geometry run and burn path.`);
  if (decision.reason === 'invalid_preset') return pair(
    '预设文件读不出来。请重新保存预设。',
    'The preset file could not be read. Save the preset again.');
  const reasons = {
    different_run: pair('照片对应的是另一次测量。', 'The photos belong to a different geometry run.'),
    different_drive: pair('照片对应的是另一台光驱或另一台电脑。', 'The photos belong to a different drive or computer.'),
    unknown_drive: pair('不知道照片对应的具体光驱身份。', 'The specific drive identity is unknown.'),
    verdict_not_ok: pair('照片没有通过检查。', 'The photo verdict is not ok.'),
    missing_L: pair('照片没有给出可信的 L，数值未知。', 'The photo has no usable L; its value is unknown.'),
    no_photo: pair('没有照片结果，数值未知。', 'No photo result; its value is unknown.'),
    not_cd: null,
    invalid_photo: pair('照片记录无法读取或不完整。', 'The photo record is unreadable or incomplete.'),
  };
  // A DVD photo result: DIS presets carry the along-track constant only as CD frames, so the exported preset
  // has none; disc-probe's own burn files read it from the photos directly. Not a failure.
  if (decision.reason === 'not_cd') return pair(
    '导出给 DIS 的预设里没有这项：DIS 的预设只记 CD 的帧数。disc-probe 自己生成刻录文件时，会直接用上照片读出的沿轨偏差。',
    'The preset exported for DIS does not carry it: DIS presets only record CD frames. disc-probe applies the along-track offset from the photos when it makes its own burn files.');
  const reason = reasons[decision.reason] || pair('没有已确认写入的 L，数值未知。', 'No confirmed saved L; its value is unknown.');
  return pair('沿轨常数没写进去：' + reason.zh, 'Along-track constant not written: ' + reason.en);
}
// The radii were measured, but the angle correction this disc needs cannot be used as it is (guide.UNUSABLE_CORRECTION).
export const correctionFailed = m => ['correction_unvalidated', 'correction_incomplete'].includes(m?.completion_status);
export function correctionReason(m = {}) {
  const v = m.correction_validation ?? {};
  if (m.completion_status === 'correction_incomplete') return pair(
    '半径都测到了，但重复测到的点太少，算不出这张盘需要的角度修正。',
    'The radii were measured, but too few points were read twice to work out the angle correction this disc needs.');
  if (v.probe_limit === 'time' && !v.independent_checks) return pair(
    '半径都测到了，但时间用完了，角度修正还没检查过。',
    'The radii were measured, but the time ran out before the angle correction could be checked.');
  return pair('半径都测到了，但角度修正没通过检查。', 'The radii were measured, but the angle correction did not pass its checks.');
}
export const correctionNext = canResume => canResume
  ? pair('把这张测量盘放回同一台光驱，接着测，不用重刻。', 'Put this measurement disc back in the same drive and continue measuring. It need not be burned again.')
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
      ? pair(`第 ${m.failed_rung} 级读不稳。已测的点还在，先留着这张测量盘。`, `Reading became unstable at rung ${m.failed_rung}. The saved points are still there. Keep this measurement disc.`)
      : pair('有些测点没能读稳。已测的点还在，先留着这张测量盘。', 'Some points could not be read steadily. The saved points are still there. Keep this measurement disc.');
  }
  if (kind === 'slow') return pair('光驱能读到这张盘，但在时限内没读完。保留这张测量盘，检查光驱连接后再试。',
    'The drive could read the disc, but the run timed out. Keep this measurement disc, check the drive connection, and try again.');
  if (m.retry_kind === 'noisy' && !result.geo) return pair(
    '测转速时的读数有些乱。保留这张测量盘，试试其他读取速度或光驱。',
    'The rotation readings were noisy. Keep this measurement disc and try a different read speed or drive.');
  if (m.retry_kind === 'media') return pair(
    '光驱反复读不到盘上的数据。如果这张就是随机数据测量盘，先检查刻录和光驱连接；如果用的是图案盘，换成随机数据测量盘。',
    'The drive repeatedly failed to read the data. If this is the random-data measurement disc, check the burn and drive connection. If it is a picture disc, use a random-data measurement disc.');
  if (kind === 'coverage') {
    const bands = m.missing_mm.map(([lo, hi]) => `${lo.toFixed(2)}–${hi.toFixed(2)} mm`).join(' · ');
    return pair(`还缺这些半径的读数：${bands}。保留这张测量盘，可用同一台光驱继续测。`,
      `These radii still need readings: ${bands}. Keep this measurement disc in the same drive to continue.`);
  }
  if (kind === 'calibration_failed') return pair('标定没有完成。请查看详情，保留测量盘再试一次。',
    'Calibration did not finish. See Details and keep this measurement disc to try again.');
  if (!result.geo && m.rotation === 'CLV' && a) {
    const route = a.media === 'bd'
      ? pair(' 可在终端使用 BD 的 CLV 分区拟合。', ' The BD CLV zone fit is available in Terminal.')
      : a.media === 'cd'
        ? pair(' CD 的 CLV 实验路线需要独立的速度或轨距依据，测不出沿轨常数，也不是已标定的角度图。', ' The experimental CD CLV route needs an independent speed or pitch anchor; it cannot determine the along-track constant or a calibrated angle map.')
        : pair('', '');
    const body = a.exhausted
      ? a.all_clv
        ? pair(`这台光驱在所有试过的 ${a.media.toUpperCase()} 速度下似乎都保持恒定线速度。请换一台光驱。`, `This drive appears to keep a constant linear speed for ${a.media.toUpperCase()}s at every speed tried. Try another drive.`)
        : pair('列表中的速度都试过了，请换一台光驱。', 'Every speed on the list has been tried. Try another drive.')
      : pair(`这次保持恒定线速度。下一步尝试尚未试过的 ${a.next_speed} kB/s；CD 在较高速度下可能改用恒定角速度。`, `This run kept a constant linear speed. Next try the untried ${a.next_speed} kB/s; higher CD speeds may allow CAV.`);
    return pair(body.zh + route.zh, body.en + route.en);
  }
  if (m.completion_status && m.completion_status !== 'target_reached') return pair(
    `测量只完成了一部分。实测范围为 ${JSON.stringify(m.coverage?.measured_intervals_mm || m.span_mm || [])} mm；范围外属于外推，局部误差小不能证明整盘可用。`,
    `Partial measurement. Measured radii: ${JSON.stringify(m.coverage?.measured_intervals_mm || m.span_mm || [])} mm. Outside is extrapolation; small local error does not validate the whole disc.`);
  if (m.correction && ['good','usable'].includes(part.verdict)) return pair(
    '这张盘的轨距不太均匀，所以多测了一些点，算出一条平滑修正，刻图时自动用上。',
    'The track pitch on this disc is uneven, so more points were measured and a smooth correction was worked out; pictures use it automatically.');
  return ({
    good: pair('测量可用，可以保存。', 'The measurement is usable and ready to save.'),
    usable: pair('个别读数不太稳，整体可以用。', 'A few readings were unsteady; as a whole it is usable.'),
    too_noisy: pair('这次读数太乱，不能依赖。保留这张测量盘，重新检查转速再测；仍然如此时，试试其他读取速度或光驱。', 'The readings are too noisy to rely on. Keep this measurement disc, check rotation and measure again. If this persists, try another reading speed or drive.'),
    drive_changed: pair('光驱在测量前后的状态不一致，不能依赖这次结果。保留这张盘，重新检查转速并测量。', 'The drive behaved differently before and after measuring. Do not rely on this result. Keep the disc, check rotation and measure again.'),
    narrow_span: pair('只测准了盘面的一部分，范围以外还需要补测。保留这张盘，检查转速后重新测量。', 'Only part of the disc was measured. The rest still needs measuring. Keep this disc, check rotation and measure again.'),
    stopped_early: pair('测量中途停了，整盘测量尚未完成。请保留这张测量盘。', 'Measuring stopped early. The whole-disc measurement is incomplete. Keep this measurement disc.'),
    unknown: pair('还不知道结果是否可用。先保留数据，重新检查转速；若仍无法确定，请查看详情中的分析方法，不必急着重刻。', 'It is not known whether this result is usable. Keep the data and check rotation again. If it remains uncertain, see Details for analysis before burning another disc.'),
    rotation: pair('光驱没有保持稳定转速。先手动弹出并放回这张测量盘，再检查转速。仍不稳定时，请试试其他读取速度或光驱。', 'The drive did not hold a steady rotation. Manually eject and reload this measurement disc, then check rotation again. If it stays unstable, try another reading speed or drive.'),
    media: pair('这张盘有一部分读不出来。如果盘上还有图案或其他内容，请只测其中的测量区域，方法见详情。如果整张都是测量数据，盘可能已损坏，请换一张同批空白盘。', 'Part of this disc could not be read. If it also contains a picture or other content, measure only its measurement area; see Details. If the whole disc contains measurement data, it may be damaged. Use a fresh blank from the same batch.'),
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
  '照片还没有给出可保存的沿轨常数。计时测不出沿轨道的绝对位置，标定还未完成。可以继续拍不同角度的照片；也可以保留测量、导出 DIS 预设，在 DiscImageStudio 用另一张同批空盘做精细标定，再刻成品。',
  'The photos have not supplied an along-track constant that can be saved. Timing cannot determine the absolute along-track position, so calibration is incomplete. Take more photos from different angles, or keep the measurement, export a DIS preset and fine-calibrate in DiscImageStudio on another blank from this batch before burning the picture.');
// One statement of how many discs, used by the start guide, the calibration page, the new-work form and the
// preview. 3 is the goal, 4 when the error is large; it is never a promise, and a bad photo costs no disc.
export const discGoal = pair('目标是第 3 张盘出成品；误差大时第 4 张。这是目标，不是保证。', 'The goal is the finished picture on disc 3, or disc 4 if the error is large. A goal, not a promise.');
export const discRoute = [
  pair('第 1 张：测量盘。刻随机数据，用来测转速和盘面几何。', 'Disc 1: the measurement disc. Random data, to measure speed and geometry.'),
  pair('第 2 张：检查盘。刻标靶或第一张图，用手机拍照，看实际偏了多少。', 'Disc 2: the check disc. A target or your first picture, photographed to see how far off it is.'),
  pair('第 3 张：成品，用修正后的结果刻。', 'Disc 3: the finished picture, burned with the corrected result.'),
  pair('误差大时：第 3 张再检查一次，第 4 张才是成品。', 'If the error is large, disc 3 is a second check and disc 4 is the finished picture.')];
export const retakeNote = pair('照片拍坏了（太暗、没拍全、有反光）只要重拍，不用重刻。', 'A bad photo (too dark, not the whole disc, glare) is retaken, not re-burned.');
export const cdMeasurementBurnMinutes = 11;
export const geometryTimeNote = pair('盘的轨距不均匀时要多测一些点，会久一些。', 'A disc whose track pitch varies needs extra points, which takes longer.');
export function calibrationBudget(media, {showMeasurementBurn = true} = {}) {
  const cd = media === 'cd';
  if (media === 'bd') return {
    items: [pair('BD 仍在试验中：耗盘数量未知。', 'BD is experimental: the disc budget is unknown.'), pair('分区测量约 2 分钟；刻录时间未知。', 'Zone measurement: about 2 minutes; burn time unknown.')],
    note:pair('刻好测量盘后才能检查光驱；暂无可靠的总用时预算。', 'The drive can only be checked after burning the measurement disc; no reliable total time is available.'),
    details:pair('两个半径仍需其他依据，不能套用 DVD 的预算。', 'The two radii still need other evidence. The DVD budget does not apply.')};
  return {
    items:[
      discGoal,
      pair('生成测量文件：几十秒。', 'Make the measurement file: tens of seconds.'),
      ...(showMeasurementBurn ? [cd
        ? pair(`刻测量盘：约 ${cdMeasurementBurnMinutes} 分钟，依光驱而异。`, `Burn the measurement disc: about ${cdMeasurementBurnMinutes} minutes, depending on the drive.`)
        : pair('刻测量盘：约 14 分钟。', 'Burn the measurement disc: about 14 minutes.')] : []),
      pair(`检查转速：1–3 分钟；测量盘面：5–30 分钟。${geometryTimeNote.zh}`, `Check rotation: 1–3 minutes; measure the disc: 5–30 minutes. ${geometryTimeNote.en}`),
      cd ? pair('拍照检查和刻成品：时间尚不确定，见详情。', 'Photo check and the picture burn: time unknown; see Details.') : pair('刻成品：约 14 分钟，依速度和内容而异。', 'Burn the picture: about 14 minutes, depending on speed and content.')],
    note:pair('刻好测量盘后才能检查光驱；约一小时是目标，不是保证。', 'The drive can only be checked after the measurement burn; about an hour is a goal, not a promise.'),
    details:{zh:[...discRoute.map(x => x.zh), retakeNote.zh].join(' ') + ' 以上为 README 与现有流程的估时，不是新测试。失败可能多耗盘。保留测量盘，同批盘可复用。' + (cd ? ' CD 的刻录用时来自 GH70N、8 倍速，依光驱而异。页面会自动合读不同角度的照片，读取沿轨常数；读不准时会说明重拍原因。也可以导出 DIS 预设，在 DiscImageStudio 用另一张同批空盘精细标定。' : ''),
      en:[...discRoute.map(x => x.en), retakeNote.en].join(' ') + ' These estimates come from the README and existing workflow, not new benchmarks. Failures may cost more discs. Keep the measurement disc for this batch.' + (cd ? ' The CD burn estimate comes from 8× on a GH70N and varies with the drive. The page automatically reads photos from different angles together for the along-track constant, with retake advice when needed. Alternatively, export a DIS preset and fine-calibrate in DiscImageStudio with another blank.' : '')}};
}
export function budgetHTML(media, lang, options) {
  const b = calibrationBudget(media, options);
  return `<section class="cal-budget"><ul>${b.items.map(x=>`<li>${x[lang]}</li>`).join('')}</ul><p>${b.note[lang]}</p><details><summary>${lang === 'zh' ? '详情' : 'Details'}</summary><p>${b.details[lang]}</p></details></section>`;
}
export const afterBurn = [
  pair('关掉房间的灯，把手机手电等小光源放在眼睛旁边。盘拿到约一米外，轻轻倾斜，避开灯和自己的倒影，慢慢转动；盘面暗下来时能看到图。彩虹扇面是沟槽，不是图片。看的是数据面，与预览相同。', 'Turn off the room lights and hold a small light, such as a phone torch, beside your eyes. Hold the disc about a metre away, tilt it away from reflections of the light and yourself, and turn it slowly. The picture shows when the surface goes dark. The rainbow fan is the grooves, not your picture. Look at the data side, as in the preview.'),
  pair('图案位置正确就完成了，以后同批盘可以复用这次测量。看不见图：先别再刻，按顺序查三样：光照（最常见）、刻录报告（写入、关盘、回读）、几何。线条扭曲或断开：核对是否同批盘、同一台刻录机；若是，几何可能不准。只有光照和刻录报告都没问题、线条仍然扭曲时，才用另一张空白盘刻网格测试：直线能分清是几何不准还是图本身的问题。', 'If the picture is in the right place, you are done; reuse the measurement for later discs from this batch. No picture: do not burn again yet. Check three things in order: the light (the most likely cause), the burn report (written, closed, read back), then the geometry. Twisted or broken lines: check the batch and burner match the measurement; if they do, geometry may be off. Only if the light and the burn report are fine and the lines are still twisted, burn a grid on another blank: straight lines tell a wrong geometry from a wrong picture.'),
  pair('刻录失败或中断：DVD+R、DVD-R、CD-R 不能再用，换一张空白盘；再次失败时换一个刻录速度，慢不一定更好。', 'If the burn failed or stopped, a DVD+R, DVD-R or CD-R cannot be reused; take a fresh blank. If it fails again, try another burn speed; slower is not always better.'),
];
// Why `calibrate` stopped (calibrate.py Stopped reasons), in words, with what to do next. burnStarted: the
// page saw the burn report a result, so the disc may be partly written. Unknown reasons are shown as they are.
export function stopReason(reason = '', {burnStarted = false} = {}) {
  const r = String(reason);
  let m;
  if (/the drive's speed is not steady/.test(r)) return pair('光驱在内圈和外圈测到的每圈时间对不上，也不是整圈的倍数，说明这次测量时转速在变。可以再测一次；如果每次都这样，这台光驱这次没法用来测几何。', 'The time per turn near the centre and near the edge does not match, and is not a whole multiple either, so the drive was changing speed during this run. Measure again; if it happens every time, this drive cannot measure the geometry for now.');
  if (/the burn did not finish/.test(r)) return burnStarted
    ? pair('测量盘没有刻完：这张盘已经写了一部分，不能再用。换一张同批空白盘，再点“重新检测”。', 'The measurement disc did not finish burning. It is partly written and cannot be used again. Put in a fresh blank from this batch, then press Check again.')
    : pair('测量盘没有开始刻，盘没有动过。看一眼光驱和这张盘，再点“重新检测”。', 'The measurement burn did not start; the disc is untouched. Check the drive and the disc, then press Check again.');
  if (/no disc is ready/.test(r)) return pair('光驱里没有准备好的盘。放回测量盘，等灯不闪了，再点“重新检测”。', 'No disc is ready in the drive. Put the measurement disc back, wait for the light to settle, then press Check again.');
  if (/is blank, not a measurement disc/.test(r)) return pair('光驱里是空白盘，不是刻好的测量盘。放回测量盘再检测。', 'The drive holds a blank, not the measurement disc. Put the measurement disc back and check again.');
  if ((m = /the disc is a (\w+) disc, not (\w+)/.exec(r))) return pair(`光驱里是 ${m[1].toUpperCase()} 盘，这里要的是 ${m[2].toUpperCase()}。换对的盘再检测。`, `The drive holds a ${m[1].toUpperCase()} disc; this needs ${m[2].toUpperCase()}. Put the right disc in and check again.`);
  if ((m = /maker code is (.+), not (.+)/.exec(r))) return pair(`这张盘的厂商编号是 ${m[1]}，不是这批的 ${m[2]}。放回同批的测量盘。`, `This disc's maker code is ${m[1]}, not this batch's ${m[2]}. Put this batch's measurement disc back.`);
  if (/recordable capacity is unknown/.test(r)) return pair('不知道这批空白盘的总容量，没法写预设。在终端用 calibrate --sectors 给出空白盘的容量。', 'The blank disc capacity is unknown, so no preset could be written. In Terminal, give it with calibrate --sectors.');
  if ((m = /the (timing|geo) measurement was not usable/.exec(r))) return m[1] === 'timing'
    ? pair('转速检查没通过，没有接着测几何。保留这张测量盘，弹出放回后再测；还不行就换个读取速度或光驱。', 'The rotation check did not pass, so the geometry was not measured. Keep the measurement disc, eject and reload it, and measure again; if it persists, try another reading speed or drive.')
    : pair('几何测量不能用。保留这张测量盘，检查转速后再测。', 'The geometry measurement is not usable. Keep the measurement disc, check rotation and measure again.');
  if (/the preset was not written/.test(r)) return pair('测量完成，但预设没写出来。测量数据还在，可以点保存再试。', 'Measured, but the preset was not written. The measurement is kept; save again.');
  if (/cancelled/.test(r)) return pair('已取消。已经测出的数据保留着。', 'Cancelled. What was measured so far is kept.');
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
// ready, and what each of the three discs is for. How light makes the picture is in learn/, one link away.
export const firstDisc = {
  title: pair('第一次刻图，通常要用三张光盘', 'Your first picture usually takes three discs'),
  why: pair('同一种盘，每批都有肉眼看不出的差别。直接刻，图会扭得认不出来。先用一张盘测量，再用一张检查图案的位置。偏得多就得再查一次，第四张才刻你的图。', 'Every batch of discs is slightly different, so a picture burned straight away comes out too distorted to recognise. The first disc is for measuring, the second for checking, and the third gets your picture.'),
  need: media => media === 'bd'
    ? pair('用蓝光盘刻图需要蓝光刻录机、手机和同一盒的空白蓝光盘。这项功能还在试验中，需要几张盘还不确定。第一次建议用 DVD。', 'We recommend DVDs for your first picture. Blu-ray support is experimental, so we don’t know how many discs you’ll need. To try it, you’ll need a Blu-ray burner, a phone and blank Blu-ray discs from the same pack.')
    : media === 'cd' ? pair('准备一台能刻录 CD 的光驱、一部手机和同一盒里的四张空白 CD-R。留一张备用。刻过的盘不能擦除。', 'You’ll need a CD burner, a phone and four blank CD-R discs from the same pack. The fourth is a spare.')
    : pair('准备一台能刻录 DVD 的光驱、一部手机和同一盒里的四张空白 DVD-R 或 DVD+R。留一张备用。刻过的盘不能擦除。', 'You’ll need a DVD burner, a phone and four blank DVD-R or DVD+R discs from the same pack. The fourth is a spare.'),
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
// The three discs with what `journey` knows about each: done, now, or a problem in the calibration page's
// own words. `photographed` is whether the saved batch holds usable photos of a check disc. A disc the program
// cannot see (an unphotographed check disc, a burned picture) is never marked done.
export function threeDiscs(state = {}, media, {photographed = false} = {}) {
  const g = journey(state, {media}), row = Object.fromEntries(g.rows.map(r => [r.id, r]));
  const done = id => row[id]?.status === 'done';
  // a usable geometry is enough: it may be imported, or its disc image cleaned up since
  const measured = done('geo'), checked = measured && photographed;
  // No Blu-ray check disc on the page, so none is asked for.
  const now = g.offline ? null : !measured ? 'measure' : checked || done('picture') || media === 'bd' ? 'picture' : 'check';
  const problem = measured ? null : ['timing', 'geo'].map(id => row[id]).find(r => r?.status === 'problem');
  return {
    steps: firstDiscSteps.map(s => ({...s, now: s.id === now, done: s.id === 'measure' ? measured : s.id === 'check' && checked,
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
      : pair('偏了多少，要刻检查盘、拍照才知道。DVD 也可以先做图，但图歪了就没有依据判断原因。', 'How far off it is is not known until you burn a check disc and photograph it. A DVD can go ahead and make the picture, but if it comes out off you will have nothing to tell why.'),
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
  {id: 'light', title: pair('先换个角度照一照', 'Try adjusting the light and angle first'),
    body: pair('刻在光盘上的图平时看不见，要有光从合适的角度照着才会显出来。多数时候，看不到图是因为光线或角度不对。关灯，把光盘拿到离眼睛约一米的地方，发亮的那面朝着你。打开手机手电，放在眼睛旁边，照向光盘。把盘稍微倾斜，别让盘面映出手电和你的脸。然后慢慢转动光盘，直到图案显出来。', 'The picture only shows in a beam of light at the right angle, so this is usually the reason. Turn off the lights. Hold the disc about a metre away, shiny side facing you, and shine a torch at it from beside your eye. Tilt it until you can’t see the torch or your face in it, then turn it slowly until the picture appears.'),
    reburn: null},
  {id: 'burn', title: pair('再看刻录报告', 'Check the burn report'),
    body: pair('刻录报告有四项，分别是“写入”“关盘”“回读”和“图案”。写入是把数据刻到盘上，关盘是光驱完成刻录的最后一步。回读时，光驱会把刻好的数据再读一遍，读不出来的地方叫“坏块”。如果写入和关盘都成功，只有零星几个坏块，不要紧，先看看盘上的图对不对。', 'The burn report has four entries called Written, Closed, Read back and Picture. The first two tell you whether the drive wrote the data and finished the disc properly. During read back, the drive checks whether it can read what it wrote. Areas it can’t read are called bad blocks. If writing and closing succeeded, a few scattered bad blocks are usually fine. Check how the picture looks first.'),
    reburn: pair('如果写入或关盘失败，或者回读时发现很多坏块，就得重刻，因为盘上的数据有错，怎么照也看不到图。换一张空白盘，试试别的刻录速度。刻得慢不一定刻得好。', 'If writing or closing failed, or the drive found many bad blocks during read back, you’ll need to burn again because the data on the disc is wrong. Changing the lighting won’t help. Use a fresh disc and try a different burn speed. Slower isn’t always better.')},
  {id: 'geo', title: pair('看得见图，但线条扭曲或断开了？', 'Can you see the picture, but the lines look warped or broken?'),
    body: pair('先确认这张盘和测量盘是同一批的，刻录用的光驱和测量用的光驱也都没换过。如果都没换，说明之前量得还不够准。用手机给检查盘拍几张照片，传到电脑，让软件算出图案偏了多少。', 'Check that this disc came from the same batch as the measurement disc. Are you still using the same drive for burning and the same drive for measuring? If nothing has changed, the measurement wasn’t accurate enough. Take photos of the check disc and transfer them to your computer so the app can work out how far off the pattern is.'),
    reburn: pair('只有看图的方法没问题、刻录报告也正常，线条却还是扭曲时，才需要刻一张网格盘。盘上的网格由直线组成，能帮你找出原因。如果网格线也弯了，说明测量不够准。如果网格线是直的，问题就出在原图上。', 'Burn a grid disc only if you’ve checked the lighting and angle, the burn report looks good and the lines still look warped. The grid helps because every line should be straight. If the grid lines bend too, the measurement was off. If they’re straight, the problem is in the original picture.')},
];
export const troubleNote = pair('先别急着再刻一张。真需要再刻时，软件会告诉你为什么。', 'Hold off on burning another disc. If you need one, the app will tell you why.');

// What each calibration phase can say besides its own progress: what is not known yet, and what to do
// next. The progress itself is the page's (a job's real percent and time); a wait that has no measure of its
// own says so rather than counting up. `ctx.good` is whether the measurement reviewed is usable.
export function stepAdvice(phase, ctx = {}) {
  const t = {
    inspect: [pair('光驱里是哪种盘，还不知道。', 'Which disc is in the drive is not known yet.'), pair('检测之后，页面会告诉你：是先刻一张测量盘，还是这张已经是测量盘，可以直接测量。', 'After the check, the page says whether to burn a measurement disc first, or whether this one already is one and can be measured.')],
    prepare: [pair('这张盘刻不刻得成功，刻完才知道。', 'Whether this disc will burn properly is only known after it has burned.'), pair('空白盘：生成测量镜像，再刻。已刻好的测量盘：勾选后直接测转速。', 'A blank: make the measurement image, then burn it. An already burned measurement disc: tick the box and measure the speed.')],
    random: [pair('这是在生成文件，没有进度可量；几十秒。', 'This is a file being made, with no measure of progress; a few tens of seconds.'), pair('等它完成，不用操作。', 'Wait for it; nothing to do.')],
    // ctx.external: a CD on Windows, burned by a command outside the page (no confirmation bar there)
    burn: ctx.external
      ? [pair('刻得成不成功，刻完并回读后才知道。', 'Whether the burn succeeds is only known after it has finished and been read back.'), pair('在 PowerShell 里运行上面的命令刻这张盘；刻完托盘弹出又收回后，点“检测刻好的盘”。刻的时候不要动光驱。', 'Run the command above in PowerShell to burn this disc; when the tray has opened and closed again, press Check the burned disc. Leave the drive alone while it burns.')]
      : [pair('刻得成不成功，刻完并回读后才知道。', 'Whether the burn succeeds is only known after it has finished and been read back.'), pair('确认盘是这批的空白盘，再按住确认条。刻的时候不要动光驱。', 'Check it is a blank from this batch, then hold the confirmation. Leave the drive alone while it burns.')],
    burning: [pair('刻完整没有，刻完回读才知道。', 'Whether it burned completely shows in the read-back afterwards.'), pair('等它刻完，别动光驱。', 'Wait, and leave the drive alone.')],
    checking: [pair('这是不是这批的盘、刻满了没有，读完才知道。', 'Whether this is the right batch and fully burned is known once the read finishes.'), pair('等几秒。', 'Wait a few seconds.')],
    timing: [pair('光驱转得稳不稳，测完才知道。', 'Whether the drive spins steadily is known once this ends.'), pair('稳了才会接着测几何。不稳就换读取速度或光驱，不用急着再刻盘。', 'Geometry follows only if it is steady. If not, try another reading speed or drive; no need to burn another disc.')],
    geo: [pair('测完后会显示测到的范围和误差。', 'The measured range and error appear in the result.'), pair('等光驱读完。底部任务条显示剩余时间。', 'Leave the drive to finish reading. The task bar shows the time left.')],
    saving: [pair('预设写好了没有，写完才知道。', 'Whether the preset was written is known once it is.'), pair('等一下。', 'Wait a moment.')],
    review: ctx.good === false
      ? [pair('这次结果不能依赖。', 'This result cannot be relied on.'), ctx.resume
          ? pair('放回这张测量盘，接着测。不用再刻一张盘。', 'Put this measurement disc back and continue measuring. No other disc is needed.')
          : pair('按下面的提示重测。这不需要再刻一张盘。', 'Measure again as the notes below say. This does not need another disc.')]
      : ctx.cd
        ? [pair('CD 光靠读盘定不准位置，还要拍照。', 'Reading alone cannot place a CD picture exactly; it needs photos too.'), pair('刻一张标靶盘，再用手机拍照。' + photoCountAdvice.zh, 'Burn a target disc and photograph it with your phone. ' + photoCountAdvice.en)]
        // a DVD: the PCAL-C check disc (checkdisc.py) is the default step after saving (calibrate.js burnCheckDisc)
        : [pair('位置准不准，要刻检查盘拍照才知道。', 'How accurate the positions are, the check disc and its photos will show.'), pair('保存，再刻一张检查盘，用手机拍照修正偏差。' + photoCountAdvice.zh, 'Save, then burn a check disc and photograph it with your phone to correct the offset. ' + photoCountAdvice.en)],
    saved: ctx.photoTaken
      // the check disc was just burned and photographed: what is left is the finished picture
      // ctx.onward: the page's main button is "make the picture and burn it" (issue #54: "go back a step" led
      // to the library when the calibration was resumed from there)
      ? [pair('成品位置准不准，刻出来才知道。', 'How accurate the finished picture is, the burned disc will show.'), ctx.onward
        ? pair('点“继续做图，刻成品”：放进图片，生成成品的刻录文件，再刻第 3 张盘。生成时会自动用上照片读出的沿轨偏差。', 'Press Make the picture and burn it: add the picture, make its burn file and burn disc 3. The along-track offset read from the photos is applied when the file is made.')
        : pair('回到上一步，生成成品的刻录文件，再刻第 3 张盘。生成时会自动用上照片读出的沿轨偏差。', 'Go back a step, make the burn file for the finished picture and burn disc 3. The along-track offset read from the photos is applied when the file is made.')]
      : ctx.cd
        ? [pair('保存的是测量，不是成品：位置准不准，要刻出来才知道。', 'What is saved is a measurement, not a picture: how accurate it is, a burned disc will show.'), pair('去做图，刻成品。', 'Make the picture and burn it.')]
        : [pair('位置偏多少，要检查盘的照片才知道。', 'How far positions are off, the check disc photos will show.'), pair('刻检查盘并拍照。' + photoCountAdvice.zh + '之后去做图，刻成品。', 'Burn the check disc and photograph it. ' + photoCountAdvice.en + ' Then make the picture and burn it.')],
  }[phase];
  return t ? {unknown: t[0], next: t[1]} : null;
}
export function adviceHTML(phase, lang, ctx = {}) {
  const a = stepAdvice(phase, ctx);
  if (!a) return '';
  const l = lang === 'en' ? 'en' : 'zh', head = l === 'zh' ? ['还不知道：', '下一步：'] : ['Not known yet: ', 'Next: '];
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  return `<div class="cal-guide"><p><b>${head[0]}</b>${esc(a.unknown[l])}</p><p><b>${head[1]}</b>${esc(a.next[l])}</p></div>`;
}
