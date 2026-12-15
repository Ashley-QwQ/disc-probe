// Words for photo calibration, shared by the phone page and the computer page.
// Retake advice uses the core's reject stage and status. Older records only have status.
// Every state is something that already happened on the computer (received, queued, read), never a live camera check.
const pair = (zh, en) => ({zh, en});
export const photoCountAdvice = pair('至少拍 2 张，建议拍 3 张。', 'Take at least 2 photos. We recommend 3.');

export const savedBurnWords = {
  entry: pair('检查盘已经刻好？去拍照', 'Check disc burned already? Photograph it'), again_entry: pair('检查盘已经刻好？去拍照 / 重拍', 'Check disc burned already? Photograph it / retake'),
  title: pair('选这张检查盘的刻录记录', 'Choose this check disc’s burn'),
  loading: pair('正在查找刻录记录…', 'Looking for saved burns…'),
  choose: pair('选你手上这张盘对应的那次刻录。盘号写在盘上。', 'Choose the burn that matches the disc in your hand. The number is written on the disc.'),
  select: pair('选一次刻录', 'Select a burn'),
  confirm: pair('确认这次刻录', 'Confirm this burn'),
  number: pair('检查盘号', 'Check disc number'),
  numberHint: pair('填写盘上写的号。', 'Enter the number written on the disc.'),
  numberSaved: pair('这是刻录时记下的编号。照片要拍这张检查盘。', 'The number saved when the disc was burned. Photograph this check disc.'),
  missing: pair('未记录盘号', 'Disc number not recorded'),
  empty: pair('这次测量没有已完成的检查盘刻录。', 'No completed check-disc burn was found for this measurement.'),
  legacy: pair('这张检查盘是 1.0.0 之前用命令行刻的，无法确认刻录方式。请重刻检查盘。',
    'This check disc was burned by the command line before 1.0.0. Its recording method cannot be confirmed. Burn a new check disc.'),
  unknown: pair('刻录器没有记录刻录方式。请用支持记录的刻录器重刻检查盘。',
    'The recorder did not report its recording method. Burn a new check disc with a supported recorder.'),
  again: pair('去刻检查盘', 'Burn the check disc'),
  change: pair('换一条刻录记录', 'Choose another burn'),
  retry: pair('重新查找', 'Look again'),
  // a check disc burned with another program has no saved burn: the person says how it was burned
  manual: pair('用别的程序刻的？手动填写', 'Burned it with another program? Enter it by hand'),
  manualTitle: pair('这张检查盘是怎么刻的', 'How this check disc was burned'),
  manualNote: pair('这几项会和照片一起保存，记下这张盘是怎么刻的。按实际情况填。',
    'These are saved with the photos as how this disc was burned. Fill them in as it really happened.'),
  manualDrive: pair('刻录用的光驱', 'Drive it was burned in'),
  manualProgram: pair('刻录程序', 'Burn program'),
  manualProgramHint: pair('例如 ImgBurn，或 Windows 自带的刻录', 'For example ImgBurn, or Windows’ own burner'),
  manualBack: pair('回到刻录记录', 'Back to the saved burns'),
  manualLabel: pair('手动填写', 'entered by hand'),
};

// What to do next, short, then why. Keys are the reader's statuses.
export const photoReasons = {
  ok: {act: pair('可以用', 'Usable'), why: pair('这张照片读出来了。', 'This photo was read.')},
  not_read: {act: pair('还没读', 'Not read yet'),
    why: pair('前面几张都没读出来，先停下了，这张还没读。可以重拍，也可以在电脑上接着读。', 'The photos before it could not be read, so reading stopped here. Retake, or read on from the computer.')},
  no_rim: {act: pair('拍全盘', 'Show the whole disc'),
    why: pair('没找到整张盘的边。把整张盘拍进画面，四周留一点边。', 'The disc edge was not found. Get the whole disc in frame, with a little margin.')},
  too_few_votes: {act: pair('换个角度', 'Change the angle'),
    why: pair('能读的彩色条纹太少。换个倾斜角度再拍（盘朝自己多转或少转一点），别让闪光灯的白斑压在条纹上。', 'Too little readable colour pattern. Retake at another tilt (a little more or less towards you), with the flash’s white spot off the pattern.')},
  weak_peak: {act: pair('换个角度', 'Change the angle'),
    why: pair('条纹太淡，读不准。换个倾斜角度让彩色条纹更亮，别让闪光灯的白斑压在条纹上。', 'The pattern is too faint to read. Change the tilt until the colour bands are brighter, with the flash’s white spot off them.')},
  few_inliers: {act: pair('转一下盘', 'Turn the disc'),
    why: pair('条纹里对得上的部分太少。转一下盘，换个角度再拍。', 'Too few parts of the pattern agree. Turn the disc and shoot from another angle.')},
  rings_not_found: {act: pair('拍全盘', 'Show the whole disc'),
    why: pair('找不到标靶的圆环。拍全盘、对好焦，确认拍的是这次刻的标靶盘。', 'The target rings were not found. Show the whole disc in focus, and check it is the target disc burned for this run.')},
  two_peaks: {act: pair('转一下盘', 'Turn the disc'),
    why: pair('有两种对法都说得通。转一下盘，再拍一张不同角度的。', 'Two alignments both look possible. Turn the disc and take another from a different angle.')},
  poor_angle_coverage: {act: pair('转一下盘', 'Turn the disc'),
    why: pair('彩色条纹只盖住盘的一小块。转一下盘或换个角度，让条纹绕得更全。', 'The colour pattern covers only a small part of the disc. Turn the disc or change the angle so it reaches further round.')},
  poor_radius_coverage: {act: pair('补内外圈', 'Cover inner and outer rings'),
    why: pair('条纹没从内圈铺到外圈。调一下倾斜角度，让内圈和外圈都出现彩色条纹。', 'The pattern does not reach from the inner to the outer rings. Change the tilt so both show colour.')},
  large_residual: {act: pair('拍全盘', 'Show the whole disc'),
    why: pair('条纹位置和预期对不上。拍全盘、别被手或物体挡住，确认拍的是这次刻的标靶盘。', 'The pattern does not fit the expected positions. Show the whole, unobstructed disc, and check it is this run’s target disc.')},
  unstable_L: {act: pair('转一下盘', 'Turn the disc'),
    why: pair('同一张照片里不同部分读数不一致。转一下盘重拍。', 'Different parts of this photo disagree. Turn the disc and retake.')},
  shape_not_1_over_r: {act: pair('转一下盘', 'Turn the disc'),
    why: pair('内外圈给出的结果对不上。确认是这次刻的标靶盘，转一下盘重拍。换了几个角度都这样，就不是拍的问题：这台光驱刻出的图可能本身是 S 形弯的，照片修不了，按手册的网格盘方法标定。', 'Inner and outer rings disagree. Check it is this run’s target disc, turn it and retake. If several angles all say this, the photos are not the problem: this drive may burn pictures with an S-shaped bend, which photos cannot correct. Calibrate with the grid disc method in the manual.')},
  unreadable_image: {act: pair('重新发送', 'Send again'),
    why: pair('这张图片打不开。重新拍，或在相册里导出 JPEG 再发。', 'The image could not be opened. Retake, or export a JPEG from your photos and send that.')},
  duplicate_photo: {act: pair('换个角度', 'Change the angle'),
    why: pair('这张和另一张是同一张照片。转一下盘，拍一张新的。', 'This is the same picture as another one. Turn the disc and take a new one.')},
};
const unknownReason = photo => ({act: pair('重拍', 'Retake'),
  why: pair(photo.reason || '读不准这张照片。转一下盘再拍一张。', photo.reason || 'This photo could not be read reliably. Turn the disc and take another.')});
const ringsRetake = {act: pair('正对一点', 'Face the disc more directly'),
  why: pair('这张没认出圆环。正对一点、离远一点重拍。', 'The rings could not be found. Face the disc more directly and move back a little, then retake.')};
const angleRetake = {act: pair('转一下盘', 'Turn the disc'),
  why: pair('彩色条纹只有半边看得清。把盘转四分之一圈，或换个光源方向再拍。', 'The colour pattern is only clear on one side. Turn the disc a quarter turn or move the light, then retake.')};
const radiusRetake = {act: pair('补内外圈', 'Cover inner and outer rings'),
  why: pair('内圈或外圈太暗。调一下倾斜角度，让内圈和外圈都出现彩色条纹。', 'The inner or outer rings are too dark. Change the tilt until both show the colour pattern.')};
// The core read the pattern band by band (photo --phi-correction) and found it bent inside a ring band, like < or >:
// one along-track constant cannot describe it, so the shape checks refuse it however the disc is photographed.
export const bentRetake = {act: pair('不是拍法问题', 'Not a shooting problem'),
  why: pair('条纹读到了，但图案在环带里弯了（像 < 或 >），一个沿轨常数描述不了。这不是拍法问题，重拍没用。',
    'The pattern was read, but it bends inside the ring bands (like < or >), so one along-track constant cannot describe it. This is not a shooting problem; retaking will not help.')};
// Refusals a bend explains: the pattern was found, but its shape did not fit. Not for a disc that was not found or
// a pattern too faint or too small to see, where another photo can still help.
const BENT_EXPLAINS = ['geometry', 'consistency'];
const NOT_SEEN = ['no_rim', 'rings_not_found', 'unreadable_image', 'duplicate_photo'];
export const isBent = photo => photo?.phi?.status === 'bent';
const bendDeg = photo => Number.isFinite(photo?.phi?.bend_rms_deg) ? photo.phi.bend_rms_deg : null;
// A photo that passed but whose pattern still bends a little: kept, with a light note.
export function residualBendWords(photo = {}) {
  const d = bendDeg(photo), size = d === null ? pair('', '') : pair(`（约 ${d.toFixed(2)}°）`, ` (about ${d.toFixed(2)}°)`);
  return pair(`有残余弯曲${size.zh}：一个沿轨常数没把它全部修掉。`, `Some bend is left${size.en}: one along-track constant did not take all of it out.`);
}
// The photos' angle correction (photo --phi-correction), as the read's result card mentions it.
export const photoPhiWords = pair('照片还逐环读出了图案的弯曲，存成了角度修正。做刻录文件时可以勾选“用照片读出的角度修正”；默认不用。',
  'The photos also read the pattern’s bend ring band by ring band and saved it as an angle correction. When making the burn file you can tick “Use the angle correction from the photos”; it is off by default.');
export function reasonOf(photo = {}) {
  const status = photo.status;
  const reason = Object.hasOwn(photoReasons, status) ? photoReasons[status] : null;
  if (status !== 'ok' && isBent(photo) && !NOT_SEEN.includes(status)
      && (photo.reject_stage ? BENT_EXPLAINS.includes(photo.reject_stage) : ['shape_not_1_over_r', 'large_residual', 'unstable_L'].includes(status))) {
    return bentRetake;
  }
  if (status === 'ok' && photo.completion_blocks) {
    return {act: reason.act, why: completionWords(photo.completion_blocks)};
  }
  if (status === 'ok' && isBent(photo)) {
    const note = residualBendWords(photo);
    return {act: reason.act, why: pair(`${reason.why.zh}${note.zh}`, `${reason.why.en} ${note.en}`)};
  }
  if (['ok', 'no_rim', 'not_read', 'unreadable_image', 'duplicate_photo'].includes(status)) return reason;
  switch (photo.reject_stage) {
    case 'geometry': return ringsRetake;
    case 'visibility': return status === 'poor_radius_coverage' ? radiusRetake : angleRetake;
    case 'votes': return reason || photoReasons.too_few_votes;
    case 'consistency': return reason || photoReasons.unstable_L;
    default: return reason || unknownReason(photo);
  }
}
// One line: the action, then why. Same shape as guidance.mjs photoReasonWords, so callers can switch.
export function photoReasonWords(photo = {}) {
  const r = reasonOf(photo);
  return photo.status === 'ok' || photo.verdict === 'ok' ? r.why : pair(`${r.act.zh}：${r.why.zh}`, `${r.act.en}: ${r.why.en}`);
}

// A read of several photos stops when the first few all fail (run photo, stop_after); the rest were not looked at.
export const isUnread = photo => photo?.status === 'not_read';
// null unless the read stopped: how many failed, how many are left, and the commonest reason's own advice.
export function stoppedEarly(result) {
  const per = result?.per_photo || [], left = per.filter(isUnread);
  if (!left.length || per.some(p => p.verdict === 'ok')) return null;
  const failed = per.filter(p => !isUnread(p) && p.status !== 'duplicate_photo'), counts = new Map();
  for (const p of failed) counts.set(p.status, (counts.get(p.status) || 0) + 1);
  const told = Object.entries(result.stopped_early?.statuses || {}), most = (told.length ? told : [...counts]).reduce((a, b) => b[1] > a[1] ? b : a, ['', 0])[0];
  const reason = reasonOf(failed.find(p => p.status === most) || failed[0] || {});
  return {failed: failed.length, left: left.length, reason, retake: reason !== bentRetake};
}
export const stopWords = {
  head: n => pair(n > 1 ? `${n} 张都没读出来，先停下了` : '没读出来，先停下了', n > 1 ? `${n} photos could not be read, so reading stopped` : 'It could not be read, so reading stopped'),
  waiting: pair('等新照片', 'Waiting for a new photo'),
  first: pair('新照片先读。', 'A new photo is read first.'),
  retake: pair('重拍', 'Retake'),
  rest: n => pair(`继续读剩下的 ${n} 张`, n > 1 ? `Read the other ${n} photos` : 'Read the other photo'),
};

export const seconds = s => {
  if (!Number.isFinite(s) || s < 0) return pair('', '');
  const n = Math.round(s);
  return n < 60 ? pair(`${n} 秒`, `${n} s`) : pair(`${Math.floor(n / 60)} 分 ${n % 60} 秒`, `${Math.floor(n / 60)} min ${n % 60} s`);
};

// One photo's stage. `listing` is the /api/photos answer; its times are the computer's own clock.
// Stages: waiting (received, no read yet), queued (a read of other photos is running), reading, ok, outlier
// (read fine but outside the majority; the core named it), retake, failed.
export function photoStage(photo = {}, listing = {}) {
  const a = listing.analysis, inRead = !!a && (a.photos || []).includes(photo.id);
  const now = Number.isFinite(listing.now) ? listing.now : Date.now() / 1000;
  const covered = (listing.read_photos || []).includes(photo.id);
  const took = covered && Number.isFinite(listing.read_at) && Number.isFinite(photo.time) ? listing.read_at - photo.time : null;
  if (photo.verdict && !isUnread(photo)) {
    const r = reasonOf(photo), ok = photo.verdict === 'ok';
    const after = took !== null && took >= 0 ? seconds(took) : null;
    const own = a?.state === 'done' && inRead && Number.isFinite(a.seconds) ? seconds(a.seconds) : null;
    const outlier = ok && outliersOf(listing).some(o => o.id === photo.id);
    if (outlier) return {stage: 'outlier', act: pair('和多数不一致', 'Outside the majority'),
      why: pair('这张自己读得出来，但读数和多数照片对不上，没参与取值。建议转一下盘重拍这张。', 'This photo reads fine on its own, but its value does not match the majority, so it was left out. Turn the disc and retake it.'),
      seconds: took, when: after ? pair(`收到后 ${after.zh} 读完`, `read ${after.en} after it arrived`) : pair('', '')};
    return {stage: ok ? 'ok' : 'retake', act: r.act, why: r.why, seconds: took,
      when: after ? pair(`收到后 ${after.zh} 读完${own ? `（读取本身 ${own.zh}）` : ''}`, `read ${after.en} after it arrived${own ? ` (the read itself took ${own.en})` : ''}`) : pair('', '')};
  }
  if (a?.state === 'reading' && inRead) {
    const s = seconds(a.seconds);
    return {stage: 'reading', act: pair('读取中', 'Reading'), why: pair(`电脑正在读，已 ${s.zh}。`, `The computer is reading it: ${s.en} so far.`), seconds: a.seconds, when: pair('', '')};
  }
  if (a?.state === 'reading') return {stage: 'queued', act: pair('排队', 'Queued'),
    why: pair('电脑在读前面的照片，读完就接着读这张。', 'The computer is reading earlier photos; this one is next.'), when: pair('', '')};
  if (a?.state === 'failed' && inRead) return {stage: 'failed', act: pair('没读完', 'Not read'),
    why: pair('这一轮读取没有完成。电脑会在下一张到达时再读；也可以在电脑上重试。', 'This read did not finish. The computer reads again when the next photo arrives, or retry on the computer.'), when: pair('', '')};
  if (isUnread(photo)) return {stage: 'unread', act: photoReasons.not_read.act, why: photoReasons.not_read.why, when: pair('', '')};
  const waited = Number.isFinite(photo.time) ? seconds(now - photo.time) : pair('', '');
  return {stage: 'waiting', act: pair('已收到', 'Received'),
    why: pair(`电脑已存好，等待读取${waited.zh ? `（已 ${waited.zh}）` : ''}。`, `Saved on the computer, waiting to be read${waited.en ? ` (${waited.en})` : ''}.`), when: pair('', '')};
}

// Whether the computer's photo step is open on this run. Only that page starts a read.
export function deskWords(listing = {}) {
  if (listing.desk_elsewhere) return {state: 'elsewhere', words: pair(
    '电脑已经换到另一次标定。在电脑上重新扫码；这个页面发的照片只算到原来那一次，不会挂到新的上。',
    'The computer has moved to another calibration. Scan its new code; photos sent here stay with the earlier run and never join the new one.')};
  const waiting = (listing.photos || []).some(p => !p.verdict) && listing.analysis?.state !== 'reading';
  if (waiting && (listing.desk_age === null || listing.desk_age === undefined || listing.desk_age > 12)) return {state: 'closed', words: pair(
    '照片已存在电脑上，但电脑上的“拍照”这一步没打开，所以还没开始读。在电脑上回到标定的拍照步骤，会自动读取。',
    'Your photos are saved on the computer, but its photo step is not open, so nothing is being read. Open the calibration’s photo step on the computer and it reads them by itself.')};
  return {state: 'open', words: pair('', '')};
}

// The ok photos the core put outside a unique majority. A tie between two camps names nobody, so none here.
export function outliersOf(listing = {}) {
  const a = listing.adoption || {};
  if (a.state === 'split') return [];
  const list = Array.isArray(a.outliers) ? a.outliers : Array.isArray(listing.outliers) ? listing.outliers : [];
  return list.filter(o => o && o.id);
}
// "These few disagree with the majority; retake them", naming at most three by their file names.
export function outlierWords(outliers = []) {
  if (!outliers.length) return null;
  const names = outliers.slice(0, 3).map(o => o.name || o.id).join('、'), more = outliers.length > 3 ? ` 等 ${outliers.length} 张` : '';
  const namesEn = outliers.slice(0, 3).map(o => o.name || o.id).join(', '), moreEn = outliers.length > 3 ? ` and ${outliers.length - 3} more` : '';
  return pair(`这几张和多数不一致，没参与取值，建议转盘重拍：${names}${more}。`, `These disagree with the majority and were left out; turn the disc and retake them: ${namesEn}${moreEn}.`);
}

// L in plain numbers: always signed, never "0" for a value that does not exist.
const mm = v => Number.isFinite(v) ? `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(3)} mm` : '';

export const sliderWords = {
  open: pair('手动对齐', 'Align manually'),
  advanced: pair('自动读不出时：手动对齐（进阶）', 'If the automatic read fails: align by hand (advanced)'),
  why: pair('大多数时候用不到。只有照片都读不出来时才用：在选中的照片上叠一层圆环，拖下面两个滑块，让圆环和盘上的彩色条纹重合，就能手动得到沿轨常数。照片要先读完才能叠图。', 'Most people never need this. Use it only when no photo can be read: an overlay of rings is drawn on the selected photo, and you drag the two sliders until the rings sit on the disc’s colour bands. That gives the along-track constant by hand. The photo has to finish reading first.'),
  close: pair('关闭手动对齐', 'Close manual alignment'),
  save: pair('保存人工沿轨常数', 'Save manual L'),
  loading: pair('正在取这张照片的盘缘和圆环位置…', 'Getting the disc edge and ring positions…'),
  unavailable: pair('这张照片还不能叠图。等读取完成，或换一张拍全盘的照片再试。', 'The overlay is unavailable for this photo. Wait for the read, or try another photo that shows the whole disc.'),
  scoreError: pair('暂时读不到对齐分数。', 'Alignment score is temporarily unavailable.'),
  saving: pair('正在保存人工沿轨常数…', 'Saving manual L…'),
  saveError: pair('人工值没能保存。请再试一次。', 'Could not save the manual value. Try again.'),
  hint: pair('先转叠图，再调 L，让内外圈条纹贴合。方向键微调，按住 Shift 粗调。', 'Rotate the overlay, then adjust L to match the inner and outer bands. Arrows fine-tune. Hold Shift for larger steps.'),
  offset: pair('沿轨常数 L', 'Along-track constant L'),
  angle: pair('整体转角', 'Rotation'),
  checking: pair('正在检查对齐…', 'Checking alignment…'),
  weak: pair('可能没对准。可以再调，也可以保存。', 'The overlay may be misaligned. You can adjust it again or save it.'),
  score: (agreeing, cells) => pair(`边界吻合区块 ${agreeing} / ${cells}`, `Matching blocks ${agreeing} / ${cells}`),
};

export function manualSourceWords(origin) {
  if (origin === 'manual-slider') return pair('手动校准', 'Calibrated by hand');   // guided reading or the old sliders
  if (origin === 'manual-cli') return pair('命令行填入', 'Entered on the command line');
  return null;
}

export function manualSavedWords(decision) {
  const source = manualSourceWords(decision.origin);
  const value = mm(decision.L_mm);
  return source && decision.written ? pair(`已将 ${value} 写入预设（${source.zh}）。`,
    `Saved ${value} to the preset (${source.en}).`) : null;
}

// Why the core did not accept a group of photos (photo.photo_agreement), as what to do next.
export const agreementReasons = {
  same_pose: pair('几张照片的角度太接近（盘面转角相差不到 10°），不能互相印证。把盘转四分之一圈再拍一张。',
    'The photos are too close in angle (less than 10° of disc rotation apart), so they cannot check each other. Turn the disc a quarter turn and take another.'),
  duplicate_photo: pair('有两张其实是同一张原图。转一下盘，拍一张新的。', 'Two of them are the same original picture. Turn the disc and take a new one.'),
  unknown_spread_or_pose: pair('读数缺少一致性范围或盘面转角，不能判断。再拍一张不同角度的。', 'A reading lacks its spread or disc angle, so agreement cannot be checked. Take another from a different angle.'),
  unknown_photo_input: pair('有照片的原图记录不完整。重新发送原图再读一次。', 'A photo’s original is not recorded. Send the original again and reread.'),
  ambiguous_majority: pair('读数分成了两派，各占一样多，没有多数。请再拍几张不同角度的。', 'The readings split into two equal camps with no majority. Take a few more from different angles.'),
  group_not_ok: pair('两张一致，但读取器的整组检查没有通过。再拍一张不同角度的。', 'The photos agree, but the reader’s group check did not pass. Take another from a different angle.'),
};

// Whether the along-track constant (L) is adopted from this read. States follow the core's majority rule:
// a unique largest set of ok photos that share a common value, at least two-thirds of all ok photos, with two
// distinct originals at least 10 degrees apart; L is their median. One alone is provisional. Two equal camps
// that do not overlap are a split: nobody is named an outlier.
export function adoptionWords(adoption = {}, photos = []) {
  const spread = Number.isFinite(adoption.spread_mm) ? ` ${adoption.spread_mm.toFixed(3)} mm` : '';
  const agree = Number.isFinite(adoption.agreeing_count) ? adoption.agreeing_count : Number.isFinite(adoption.n_agree) && adoption.n_agree > 0 ? adoption.n_agree : null;
  const okCount = Number.isFinite(adoption.ok_count) ? adoption.ok_count : Number.isFinite(adoption.n_ok) ? adoption.n_ok : null;
  const need = Number.isFinite(adoption.required_count) ? adoption.required_count : null;
  const out = outlierWords(adoption.state === 'split' ? [] : adoption.outliers || []);
  const plus = (base, extra) => extra ? pair(base.zh + extra.zh, base.en + ' ' + extra.en) : base;
  switch (adoption.state) {
    case 'adopted': return {state: 'adopted', title: pair('已采用', 'Adopted'),
      body: plus(agree && okCount ? pair(`${okCount} 张可用照片里 ${agree} 张读数一致，是多数（至少要 ${need ?? '三分之二'}${need ? ' 张' : ''}），采用它们的中位数。`,
          `${agree} of ${okCount} usable photos agree, a majority (at least ${need ?? 'two-thirds'} needed); their median is adopted.`)
        : pair(`${agree ? agree + ' 张' : '几张'}不同角度的照片读数一致，采用它们的中位数。`, `${agree || 'Several'} photos from different angles agree; their median is adopted.`), out)};
    case 'provisional': {
      const v = mm(adoption.provisional_mm);
      return {state: 'provisional', title: pair('暂定', 'Provisional'),
        body: pair(`临时 L${v ? ' ' + v : ''}，尚未采用。只有一张照片读出来；转一下盘，再拍一张不同角度的，两张一致才采用。用同一张盘，不用重刻。`,
          `Provisional L${v ? ' ' + v : ''}, not adopted. Only one photo was read; turn the disc and take another from a different angle. Two that agree are adopted. Same disc, no new burn.`)};
    }
    case 'disagree': {
      const two = okCount === 2;
      const base = two ? pair(`两张读出的值对不上${spread ? `（相差${spread}）` : ''}，不采用。转一下盘再拍一张，看哪张和它一致；用同一张盘，不用重刻。`,
          `The two photos give different values${spread ? ` (${spread.trim()} apart)` : ''}, so neither is adopted. Turn the disc and take another to see which it agrees with. Same disc, no new burn.`)
        : agree && okCount ? pair(`最多 ${agree} 张读数一致，没到 ${okCount} 张可用照片的三分之二（${need ?? Math.ceil(okCount * 2 / 3)} 张），不采用。转一下盘再拍几张；用同一张盘，不用重刻。`,
          `At most ${agree} photos agree, short of two-thirds of the ${okCount} usable ones (${need ?? Math.ceil(okCount * 2 / 3)}), so nothing is adopted. Turn the disc and take a few more. Same disc, no new burn.`)
        : pair(`照片读出的值对不上${spread ? `（相差${spread}）` : ''}，不采用。转一下盘再拍几张；用同一张盘，不用重刻。`, `The photos disagree${spread ? ` (${spread.trim()} apart)` : ''}, so nothing is adopted. Turn the disc and take a few more. Same disc, no new burn.`);
      return {state: 'disagree', title: two ? pair('两张不一致', 'Two photos disagree') : pair('读数不一致', 'Readings disagree'), body: plus(base, out)};
    }
    case 'split': return {state: 'split', title: pair('分成两派', 'Split into two camps'),
      body: pair(`两组读数分成了两派${agree ? `（各 ${agree} 张）` : ''}，一样多又互不重叠，没法判断哪组对，这次不采用。请再拍几张不同角度的；用同一张盘，不用重刻。`,
        `The readings split into two camps${agree ? ` of ${agree} each` : ''} that do not overlap, so neither can be preferred and nothing is adopted. Take a few more from different angles. Same disc, no new burn.`)};
    case 'refused': {
      const why = agreementReasons[adoption.reason] || pair('这组照片没有通过采用检查。再拍一张不同角度的。', 'This group did not pass the adoption check. Take another from a different angle.');
      return {state: 'refused', title: pair('不采用', 'Not adopted'), body: plus(why, out)};
    }
    default: {
      const any = photos.length, read = photos.filter(p => p.verdict).length;
      return {state: 'none', title: pair(any ? (read ? '还没有可用的' : '等待读取') : '还没有照片', any ? (read ? 'Nothing usable yet' : 'Waiting to read') : 'No photos yet'),
        body: any ? (read ? pair('按每张下面写的做，再拍一张。需要至少两张不同角度、读数一致的照片。', 'Follow the advice under each photo and take another. At least two photos from different angles that agree are needed.')
          : pair('电脑收到照片后才读，读完才知道能不能用。', 'The computer reads each photo after it arrives; only then is it known whether it can be used.'))
          : pair('拍第一张。至少要两张不同角度、读数一致的照片。', 'Take the first photo. At least two from different angles that agree are needed.')};
    }
  }
}

// Whether a picture made from this run will use the adopted L (the core's photo_l gate), and if not, why.
// Shown after adoption; it never claims a correction the core would refuse.
export const applicationReasons = {
  no_photo: pair('还没有照片结果。', 'No photo result yet.'),
  verdict_not_ok: pair('照片还没有被采用。', 'The photos are not adopted yet.'),
  unknown_disc: pair('没填标靶盘号，不会用到出图上。在上面填这张标靶盘的编号，再读一次。', 'No target disc number, so it is not used for pictures. Enter this target disc’s number above and read again.'),
  different_disc: pair('这些照片属于不同的标靶盘，不能合在一起。', 'These photos belong to different target discs and cannot be combined.'),
  unknown_burn_path: pair('不知道这张标靶盘是用哪台刻录器、什么程序和模式刻的，所以不能说已修正。用这一页刻标靶盘，刻录信息会自动记下。', 'It is not known which burner, program and mode burned this target disc, so no correction can be claimed. Burn the target from this page and the details are recorded.'),
  unknown_drive: pair('测量记录里没有光驱身份，不能确认是同一台光驱。', 'The measurement does not record the drive, so it cannot be matched.'),
  different_drive: pair('照片对应的是另一台光驱或另一台电脑。', 'The photos belong to another drive or computer.'),
  different_run: pair('照片对应的是另一次测量，或测量已经改过。', 'The photos belong to another measurement, or the measurement changed.'),
  different_media: pair('照片和测量的盘种不一致。', 'The photos and the measurement are for different disc kinds.'),
  unsupported_media: pair('照片 L 只用于 CD 和 DVD。', 'Photo L applies to CD and DVD only.'),
  unsupported_model: pair('这种测量模型（CLV）没有可修正的角度映射。', 'This measurement model (CLV) has no angle map to correct.'),
  unknown_reader: pair('读取器版本对不上，不采用。', 'The reader version does not match, so it is not used.'),
  unknown_channel_bit_length: pair('测量里缺少通道位长度，DVD 换算不了。', 'The measurement lacks the channel bit length needed for DVD.'),
  missing_L: pair('结果里没有 L。', 'The result has no L.'),
  inconsistent_L: pair('记录里的 L 前后不一致，不采用。', 'The recorded L is inconsistent, so it is not used.'),
  invalid_photo: pair('照片记录读不出或不完整。', 'The photo record is unreadable or incomplete.'),
  invalid_manual_L: pair('人工沿轨常数超出了这次测量可以用的范围。', 'The manual along-track constant is outside the range this measurement can use.'),
  opted_out: pair('这次出图选择了不用照片修正。', 'This picture opted out of the photo correction.'),
  invalid_saved_photo_L: pair('ISO 旁保存的 L 记录校验不通过，没有沿用。', 'The L saved beside the ISO failed its check and was not reused.'),
  missing_image_record: pair('没有找到这张 ISO 的出图记录。', 'This ISO’s image record was not found.'),
  ...agreementReasons,
  one_photo_provisional: pair('只有一张照片，临时值不会用。', 'Only one photo; a provisional value is never used.'),
  photos_disagree: pair('照片之间不一致，不会用。', 'The photos disagree, so it is not used.'),
  no_accepted_photos: pair('还没有能用的照片。', 'No usable photos yet.'),
};
// The value in the run's own units: CD frames, or DVD sectors; never CD frames for a DVD.
function completionWords(blocks) {
  const n = Math.abs(blocks), sectors = n * 16;
  return pair(`这张盘的照片显示，光驱报告读完成的时间比本次测量假设的${blocks > 0 ? '晚' : '早'}约 ${n} 个 ECC 块（${sectors} 扇区）。`,
    `The photos indicate that this drive reports read completion about ${n} ECC block${n === 1 ? '' : 's'} (${sectors} sectors) ${blocks > 0 ? 'later' : 'earlier'} than assumed for this measurement.`);
}

function lUnits(app, media, lang) {
  const parts = [mm(app.L_mm)];
  if (media === 'cd' && Number.isFinite(app.frames)) parts.push(`${app.frames.toFixed(2)} frames`);
  else if (Number.isFinite(app.sectors)) parts.push(`${app.sectors.toFixed(3)} ${lang === 'zh' ? '扇区' : 'sectors'}`);
  return parts.filter(Boolean).join(' · ');
}
export function applicationWords(app = {}, media = 'cd') {
  if (app.written) {
    const dvd = media !== 'cd';
    const zh = lUnits(app, media, 'zh'), en = lUnits(app, media, 'en');
    const disc = app.disc_id ? `（${dvd ? '检查盘' : '标靶盘'} ${app.disc_id}）` : '', discEn = app.disc_id ? ` (${dvd ? 'check' : 'target'} disc ${app.disc_id})` : '';
    const source = manualSourceWords(app.origin);
    if (source) return {applied: true, words: pair(`出图会用 L ${zh}（${source.zh}）。`, `Pictures will use L ${en} (${source.en}).`)};
    if (dvd && app.completion_blocks && Number.isInteger(app.suggested_completion_sectors)) {
      const timing = completionWords(app.completion_blocks), option = `--completion-sectors ${app.suggested_completion_sectors}`;
      return {applied: true, words: pair(
        `${timing.zh}照片已把这段偏移计入 L ${zh}，这张盘可以直接出图。以后用这台光驱测量时，加 ${option}，也可以把这个值登记到 presets/drives.json 的 dvd_read_completion 里。`,
        `${timing.en} The measured L ${en} includes this offset. You can generate the picture now. For future measurements use ${option} or record it under dvd_read_completion in presets/drives.json.`)};
    }
    return {applied: true, words: pair(`出图会用 L ${zh}${disc}。`, `Pictures will use L ${en}${discEn}.`)};
  }
  const why = applicationReasons[app.reason] || pair('出图不会用这次的照片 L。', 'Pictures will not use this photo L.');
  // DVD calls its photographed disc the check disc
  const named = media !== 'cd' ? pair(why.zh.replaceAll('标靶盘', '检查盘'), why.en.replaceAll('target disc', 'check disc')) : why;
  return {applied: false, words: named};
}
// A picture ISO's own record (image job result.photo_l). `reopened`: the ISO was opened again, not just made.
export function photoLWords(photoL = {}, media = 'cd', {reopened = false} = {}) {
  if (photoL?.written) {
    const zh = lUnits(photoL, media, 'zh'), en = lUnits(photoL, media, 'en');
    const version = photoL.reader_version ? ` · reader ${photoL.reader_version}` : '';
    const source = manualSourceWords(photoL.origin);
    if (source) return pair(`这张 ISO 使用 L ${zh}（${source.zh}）。`, `This ISO uses L ${en} (${source.en}).`);
    return reopened ? pair(`沿用此 ISO 已保存的 L ${zh}${version}。`, `Reusing the L saved with this ISO: ${en}${version}.`)
      : pair(`这张 ISO 用了照片 L ${zh}${version}。`, `This ISO uses photo L ${en}${version}.`);
  }
  const why = applicationReasons[photoL?.reason] || pair('这张 ISO 没有用照片修正。', 'This ISO has no photo correction.');
  return pair(`这张 ISO 没有用照片 L：${why.zh}`, `This ISO has no photo L: ${why.en}`);
}

const wholeDisc = pair('整张盘都在画面里，四周留一点边。', 'Keep the whole disc in frame, with a little margin.');
const sameDisc = pair('重拍用同一张标靶盘，不用重新刻。', 'Retakes use the same target disc; nothing is burned again.');

// The shooting method that works in an ordinary room (from users' own shots).
export const shootingTips = [
  pair('打开闪光灯：在相机里把闪光灯设成“开”，不要用“自动”。房间的灯可以开着。', 'Turn the flash on: set it to On in the camera, not Auto. Room lights can stay on.'),
  pair('房间有吸顶灯：背对它站，让灯在你身后。', 'With a ceiling lamp: stand with your back to it, so it is behind you.'),
  pair('盘数据面朝上，朝自己转 20–30°，让彩色条纹出来。', 'Data side up, tilt the disc 20–30° towards you until the colour bands show.'),
  pair('盘上出现吸顶灯的白色圆形反光，就微调角度避开它。', 'If the lamp makes a round white glare on the disc, tilt a little to move it off.'),
  wholeDisc,
  pair('每拍一张都转一下盘，换个角度。' + photoCountAdvice.zh, 'Turn the disc between shots. ' + photoCountAdvice.en),
  sameDisc,
];

export const cdShootingTips = [
  pair('打开闪光灯：在相机里把闪光灯设成“开”，不要用“自动”。房间的灯可以开着。', 'Turn the flash on: set it to On in the camera, not Auto. Room lights can stay on.'),
  pair('房间有吸顶灯：背对它站，让灯在你身后。', 'With a ceiling lamp: stand with your back to it, so it is behind you.'),
  pair('标靶盘数据面朝上，朝自己转 20–30°，让彩色条纹出来；盘上有灯的白色圆形反光就微调避开。', 'Target disc data side up, tilted 20–30° towards you until the colour bands show; nudge it so no round white glare sits on the disc.'),
  wholeDisc,
  pair('每张之间把盘转 60–120°。' + photoCountAdvice.zh, 'Rotate the disc 60–120° between shots. ' + photoCountAdvice.en),
  sameDisc,
];
