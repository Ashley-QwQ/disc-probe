import {discProfileKind} from './batches.mjs';
import {explain} from './kit/errors.mjs';

const pickLanguage = (lang, zh, en) => lang === 'en' ? en : zh;

// a refusal the core could not explain by itself carries what failed (`detail`): show it, or nobody can act on it
export function gateText(gate, lang, disc) {
  const message = gate?.[lang === 'en' ? 'en' : 'zh'];
  const kind = disc?.kind;
  return [kind ? message?.replace(kind, discProfileKind(kind)) : message,
    gate?.detail && pickLanguage(lang, `原因：${gate.detail}`, `Reason: ${gate.detail}`)].filter(Boolean).join('\n');
}
export const measurementGateText = (gate, lang, disc) => gate?.code === 'other_batch'
  ? pickLanguage(lang, `这张盘是 ${gate.actual_mid}，测量镜像是按 ${gate.expected_mid} 这批盘准备的。换回同批空白盘，或确认后用这张盘测另一批。`,
    `This disc is ${gate.actual_mid}. The measurement image was prepared for ${gate.expected_mid}. Insert a blank from that batch, or confirm to measure the new batch.`)
  : gateText(gate, lang, disc);
export const recheckText = lang => pickLanguage(lang, '重新检查光驱里的盘', 'Check the disc in the drive again');
export const checkingText = lang => pickLanguage(lang, '正在检查光驱里的盘…', 'Checking the disc in the drive…');
export const otherBatchConsent = lang => pickLanguage(lang, '我知道图案可能对不上，仍要用这批盘刻录。',
  'I understand the picture may be misaligned. Burn on this batch anyway.');
export const keepDiscForReview = gate => ['close_failed', 'read_back_failed'].includes(gate?.code);

// The sampled read-back after a burn, when it did not check out: what happened and what to do, in plain words.
// Speeds, block counts and LBAs belong under Details; "" when the sample checked out or was skipped.
// `measurable`: a measurement disc that can be measured around those spots (guidance.measureAround).
export function readBackText(v, lang, {measurable = false} = {}) {
  if (!v || v.status === 'skipped' || (v.status === 'completed' && !v.differing && !v.unreadable && !v.untested)) return '';
  const total = v.sampled_blocks ?? (v.ok + v.differing + v.unreadable + v.untested);
  const radii = (v.failures || []).map(f => f.radius_mm).filter(Number.isFinite);
  if (v.not_ready)
    return pickLanguage(lang,
      '盘已经刻完，但检查时盘不在光驱里。盘留在托盘上，把托盘推到底，等灯不闪了，再读一次这张盘。',
      'The disc is written, but it was not in the drive for the check. Push the tray all the way in with the disc on it, ' +
      'wait for the light to stop flashing, then read this disc again.');
  if (v.unreadable && v.unreadable === total)
    return pickLanguage(lang,
      `刻完抽查了 ${total} 处，一处都读不出来。先看托盘有没有关好，等灯不闪了，再读一次这张盘。` +
      '还是全读不出，就换一张盘、换个刻录速度重刻。',
      `After burning, none of the ${total} spots checked could be read. Make sure the tray is closed, wait for the light ` +
      'to stop flashing, then read this disc again. If still nothing reads, burn another disc at a different speed.');
  const near = Math.min(...radii), far = Math.max(...radii), mm = r => r.toFixed(1);
  const where = !radii.length ? '' : mm(near) === mm(far) ? `${mm(near)} mm` : `${mm(near)}–${mm(far)} mm`;
  if (v.differing)
    return pickLanguage(lang,
      `刻完抽查了 ${total} 处，有 ${v.differing} 处读回来和写进去的不一样${where ? `（离圆心约 ${where}）` : ''}。` +
      '先再读一次这张盘；还是不一样，就换一张盘重刻，能换个刻录速度更好。',
      `After burning, ${total} spots were read back and ${v.differing} did not match what was written` +
      `${where ? `, around ${where} from the centre` : ''}. Read this disc again first. If they still differ, ` +
      'burn another disc, at a different speed if you can.');
  if (v.unreadable && measurable)
    return pickLanguage(lang,
      `刻完抽查了 ${total} 处，有 ${v.unreadable} 处读不出来${where ? `（离圆心约 ${where}）` : ''}。其余都对，数据已经写上去了。` +
      '可以先用这张盘测，测量会绕开读不出的地方；也可以再读一次试试。测不成，再换一张盘、换个刻录速度重刻。',
      `After burning, ${total} spots were read back and ${v.unreadable} could not be read` +
      `${where ? `, around ${where} from the centre` : ''}. Everything that was read matched, so the data is on the disc. ` +
      'You can measure with this disc: measuring goes around the spots that do not read. Or read it again first. ' +
      'Burn another disc, at a different speed, only if measuring fails.');
  if (v.unreadable)
    return pickLanguage(lang,
      `刻完抽查了 ${total} 处，有 ${v.unreadable} 处读不出来${where ? `（离圆心约 ${where}）` : ''}。读出来的都对，数据已经写上去了，` +
      '只是这一段难读。先再读一次这张盘：这次读得出就继续；还读不出，就换一张盘、换个刻录速度重刻。',
      `After burning, ${total} spots were read back and ${v.unreadable} could not be read` +
      `${where ? `, around ${where} from the centre` : ''}. Everything that was read matched, so the data is on the disc; ` +
      'that part is just hard to read. Read this disc again first: if those spots read now, carry on. ' +
      'If they still fail, burn another disc at a different speed.');
  return pickLanguage(lang,
    `刻完的抽查没有做完：${total} 处里有 ${v.untested || total} 处没读到。先重新读一次这张盘，再决定要不要重刻。`,
    `The check after burning did not finish: ${v.untested || total} of ${total} spots were not read. ` +
    'Re-read this disc before deciding whether to burn another.');
}

// The drive opened its tray after the write (laptop drives cannot pull it back in): what to do, while the core waits.
export function trayWords(state, lang) {
  if (state === 'loading') return {title: pickLanguage(lang, '正在读入这张盘', 'Loading the disc'),
    text: pickLanguage(lang, '读入后自动抽查。', 'A spot check follows automatically.')};
  return state === 'empty'
    ? {title: pickLanguage(lang, '光驱没认到盘', 'The drive finds no disc'),
      text: pickLanguage(lang, '把盘放正，关上托盘，会自动接着检查。', 'Seat the disc and close the tray. The check goes on by itself.')}
    : {title: pickLanguage(lang, '把托盘推回去', 'Push the tray back in'),
      text: pickLanguage(lang, '已经刻完了。盘留在托盘上，推到底，会自动接着检查。',
        'The write is done. Leave the disc on the tray and push it all the way in. The check goes on by itself.')};
}

export function discText(disc, lang) {
  if (!disc) return '';
  if (disc.tray === 'open') return pickLanguage(lang, '托盘开着', 'Tray open');
  if (disc.tray === 'empty') return pickLanguage(lang, '光驱里没有盘', 'No disc in the drive');
  if (!disc.present) return pickLanguage(lang, '盘状态未知', 'Disc state unknown');
  const state = disc.blank === true ? pickLanguage(lang, '空白盘', 'Blank disc')
    : disc.closed === true ? pickLanguage(lang, '已封盘', 'Finalized')
    : disc.blank === false && disc.closed === false ? pickLanguage(lang, '已有内容，尚未封盘', 'Recorded, still open')
    : disc.blank === false ? pickLanguage(lang, '已有内容', 'Recorded') : pickLanguage(lang, '状态未知', 'State unknown');
  return [discProfileKind(disc.kind), disc.mid, disc.rewritable && pickLanguage(lang, '可擦写', 'Rewritable'), state].filter(Boolean).join(' · ');
}

export async function checkBurn(backend, request) {
  for (const delay of [200, 450, 900]) {
    try { return await backend.request('/api/burn-check', request); }
    catch (error) {
      if (error.code !== 'drive_busy') throw error;
      await new Promise(resolve => setTimeout(resolve, delay));
    }
  }
  return backend.request('/api/burn-check', request);
}

export async function confirmBurn(backend, request, confirmed, lang) {
  const {gate, disc} = await checkBurn(backend, request);
  if (gate && (gate.code !== 'other_batch' ||
      gate.actual_mid !== confirmed?.actual_mid || gate.expected_mid !== confirmed?.expected_mid))
    throw Object.assign(new Error(gateText(gate, lang, disc)), {burnGate: gate, disc});
  if (confirmed && !gate) throw Object.assign(new Error(), {code:'disc_changed'});
  const payload = gate ? {...request, args:{...request.args, confirmed_mid:gate.actual_mid}} : request;
  const {token} = await backend.request('/api/burn-token', payload);
  return {...payload, burn_token:token};
}

export function explainBurnFailure(error, lang, {started = false, readBack = false} = {}) {
  if (error?.status === 404 && !started) return explain(error,lang,{fallback:{
    text:pickLanguage(lang, '找不到光驱、镜像或刻录检查服务。', 'The drive, image, or burn check is unavailable.'),
    next:pickLanguage(lang, '检查光驱连接，确认刻录文件仍在，再重新检查。', 'Check the drive connection and make sure the burn file is still there, then check again.'),
  }});
  const next = readBack
    ? pickLanguage(lang, '先重新读取这张盘，再决定是否重刻。', 'Re-read this disc before deciding whether to burn another.')
    : started
      ? pickLanguage(lang, '检查光驱连接和这张盘的状态，再决定是否换盘重刻。', 'Check the drive connection and the state of this disc before deciding whether to burn another.')
      : pickLanguage(lang, '检查光驱连接和光盘，再重新确认。', 'Check the drive connection and the disc, then confirm again.');
  const text = started
    ? pickLanguage(lang, '这次刻录没有完成。', 'This burn did not finish.')
    : pickLanguage(lang, '刻录前检查没有完成。', 'The burn check could not be completed.');
  return explain(error, lang, {fallback:{text,next}});
}
