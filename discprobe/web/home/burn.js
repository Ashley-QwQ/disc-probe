import {loadModule} from "./kit/load-module.mjs";
import {errorToast, showError, showNotice} from './kit/errors.mjs';
import { nextConfirm } from "./kit/nextconfirm.js";
import { expandBurnStop, closeBurnStop, stopWords, interruptedBurn } from './burn-stop.js';
import { checkingText, discText, explainBurnFailure, gateText, keepDiscForReview, otherBatchConsent, readBackText, trayWords } from './burn-preflight.js';
import { hasCapability } from './handshake.mjs';
import { cleanupWords } from './iso-recipes.mjs';
import { photoCountAdvice, savedBurnWords } from './photowords.mjs';
import { discProfileKind } from './batches.mjs';
/**
 * BURN · Operate. Arrive with a finished ISO; review, consent, slide, then read back.
 * States: missing input, ready, writing, success, cancelled, failure. Long names wrap;
 * unknown estimates stay unknown. No drive I/O lives in this module.
 * @typedef {Object} BurnContext
 * @property {'dvd'|'cd'|'bd'} media
 * @property {{name?:string, title?:string}} item
 * @property {{path:string,sectors:number,bytes:number}} iso
 * @property {{id:string,name:string,speeds:number[]}} drive
 * @property {(onProgress:(p:{progress:number,elapsed?:number,remaining?:number,status?:'burning'|'success'|'failed'|'cancelled'})=>void, options:{speed:number,erase:boolean,confirmed?:object})=>{cancel:()=>void}} burn
 * @property {()=>void} back
 * @property {()=>void} [readBack]
 * @property {()=>void} [photograph]
 * @property {()=>string} [otherNote] Instructions for an external burner.
 * @property {()=>string} [otherNext] Confirmation label after an external burn.
 * Callback progress is 0–1. Report success only after finalizing. cancel() must eventually
 * report cancelled or failed; the UI keeps the task active until that acknowledgement.
 * Host calls leave() before navigating. Tasks survive leave(); start() restores them.
 */
import { afterBurn } from "./guidance.mjs";
import { cutaway, flyer } from "./drive-scene.js";
import { drivePickHTML } from "./drive-pick.mjs";
const sfx = await loadModule("./sfx.js", import.meta.url, {quiet: true});
// A check disc just burned here goes to its photos, whichever page it was burned from: Next says so and does so.
const photosNext=()=>task?.status==='success'&&!ctx.otherOnly&&!!ctx.iso?.target&&!!ctx.photograph;
function goOn(){
  if(ctx.readBack&&!ctx.otherOnly)return ctx.readBack();
  if(photosNext())return ctx.photograph();   // it leaves this page itself
  leave();(ctx.done||ctx.back)?.();
}
function burnFailed(r) {
  const v=r?.verification;
  return !!r && (r.result && r.result!=='completed' || r.disc_state?.status==='failed' ||
    v && v.status!=='skipped' && (v.status!=='completed' || v.differing || v.unreadable || v.untested));
}
const root = document.documentElement;
const STR = {
  zh: {
    title:'刻录光盘', intro:'核对文件和光盘。刻录不能撤销。', disc:'光盘', file:'刻录文件', speed:'刻录速度', speedUnknown:'放进空白盘后读出', checkEight:'建议', fast:'图案盘高速刻可能中途停下，建议用 8×。', recheckClosed:'再读一次光驱里的盘', estimate:'预计用时', unknown:'暂时无法估算', drive:'光驱', sectors:'扇区',
    consent:'我确认是空白盘。滑动后关托盘并写入。', warning:'刻录时别移动光驱。', hold:'滑动确认刻录', holding:'继续按住…', ready:'等待确认', writing:'正在刻录光盘', running:'请让光驱保持连接，等到写入完成。', elapsed:'已用时', remaining:'剩余时间', cancel:'取消刻录', cancelWarn:'取消会让光盘只写入一部分，这张盘将无法再用。', confirmCancel:'确认取消刻录', keep:'继续刻录', stopping:'正在停止写入…', done:'写入完成', doneNote:'写入完成。最多抽查 96 块，图案请在灯下看。', read:'下一步：读回光盘', photo:'拍摄光盘', failed:'这次没有刻好', notStarted:'还没有开始刻，盘没有动过', failedNote:'请检查光驱连接，换空白盘再确认刻录。', cancelled:'刻录已取消', cancelledNote:'已写入部分内容，请换空白盘重试。', retry:'准备另一张空白盘', other:'用别的软件刻录', copy:'复制文件路径', copied:'已复制文件路径', copyFail:'无法自动复制，请选中路径后复制。', back:'返回预览', mini:'查看刻录进度', missing:'先准备刻录文件和光驱', missingNote:'返回预览生成刻录文件，再选择可用的光驱和速度。', details:'查看文件详情', waiting:'等待光驱报告进度', percent:'完成', swapping:'换一张空白盘', finish:'完成，回到桌面', recheck:'重新检查光驱里的盘', whyConsent:'先勾选上面的确认', whySwap:'先换一张这批的空白盘', whyMissing:'先准备刻录文件和光驱', whyBurning:'正在刻，可以关掉网页', whyAgain:'先换盘或重新检查，再刻', copyCommand:'复制刻录命令', copiedCommand:'已复制刻录命令', otherCommandTitle:'刻录命令', otherOnly:'用刻录命令刻这张 CD', swapStopped:'等了一阵，没看到换盘。放好这批的空白盘、推上托盘，再点“重新检查光驱里的盘”。',
  },
  en: {
    title:'Burn the disc', intro:'Check the file and disc. Burning can’t be undone.', disc:'Disc', file:'Burn file', speedUnknown:'Read once a blank is in', checkEight:'suggested', fast:'Picture discs can stop part way at high speed. 8× is safer.', recheckClosed:'Read the disc in the drive again', speed:'Write speed', estimate:'Estimated time', unknown:'Not enough information yet', drive:'Drive', sectors:'sectors',
    consent:'The disc is blank. Sliding closes the tray and starts writing.', warning:'Keep the drive still while burning.', hold:'Slide to burn', holding:'Keep holding…', ready:'Waiting for confirmation', writing:'Burning the disc', running:'Keep the drive connected until writing is complete.', elapsed:'Elapsed', remaining:'Remaining', cancel:'Cancel burning', cancelWarn:'Cancelling leaves the disc partly written and unusable.', confirmCancel:'Confirm cancellation', keep:'Continue burning', stopping:'Stopping the write…', done:'Written', doneNote:'Write complete. Up to 96 blocks are sampled. Check the picture under a light.', read:'Next: read back the disc', photo:'Photograph the disc', failed:'The write did not finish', notStarted:'Nothing was written; the disc is untouched', failedNote:'Check the drive connection, insert a fresh blank and confirm again.', cancelled:'Burning cancelled', cancelledNote:'Disc partly written. Retry with a fresh blank.', retry:'Prepare another blank disc', other:'Burn with another program', copy:'Copy file path', copied:'File path copied', copyFail:'Automatic copy is unavailable. Select and copy the path.', back:'Back to preview', mini:'View burn progress', missing:'Prepare a burn file and drive first', missingNote:'Go back to preview to make the burn file, then choose an available drive and speed.', details:'View file details', waiting:'Waiting for progress from the drive', percent:'complete', swapping:'Change the disc', finish:'Done: back to the desk', recheck:'Check the disc in the drive again', whyConsent:'Tick the confirmation above first', whySwap:'Put in a blank from this batch first', whyMissing:'Prepare the burn file and drive first', whyBurning:'Burning; the page can be closed', whyAgain:'Change the disc or check again first', copyCommand:'Copy the burn command', copiedCommand:'Burn command copied', otherCommandTitle:'Burn command', otherOnly:'Burn this CD with a command', swapStopped:'No disc change was seen for a while. Put a blank from this batch in, close the tray, then press Check the disc in the drive again.',
  }
};
let scene = null, api, ctx, W, task = null, visible = false, speed, toastTimer, recheckTimer, swapping = null;
const waitingForBlank = gate => ['finalized','recorded','recorded_open','wrong_media','tray_open','no_disc','disc_loading'].includes(gate?.code);
const T = () => {
  const t=STR[api?.lang() === 'en' ? 'en' : 'zh'];
  if(!ctx?.drive?.rewritable)return t;
  const en=api.lang()==='en';
  return {...t,retry:en?'Erase and burn again':'擦除后重新刻',
    cancelledNote:en?'This recording cannot be used. Erase this rewritable disc before burning again.':'这次刻录不能使用，擦除这张可擦写盘后重新刻。',
    failedNote:en?'Check the drive, then erase this rewritable disc before burning again.':'请检查光驱连接，擦除这张可擦写盘后重新刻。',
    ...(ctx.drive.eraseRequired?{
      hold:en?'Slide to erase and burn again':'滑动确认擦除后重刻',
      warning:en?'The disc contents will be cleared. Erasing completes before burning starts.':'盘上的内容会被清掉。擦除完成后才开始刻录。',
      consent:en?'I understand this rewritable disc will be erased and recorded again.':'我知道盘上的内容会被清掉，然后重新刻录。',
    }:{})};
};
const X = v => `${+(+v).toFixed(1)}×`;   // a write speed as people say it (IMAPI reports 8x as 8.0148…)
const el = (tag, cls, text) => { const e = document.createElement(tag); if(cls)e.className=cls; if(text)e.textContent=text; return e; };
const time = s => Number.isFinite(s) ? `${Math.floor(Math.max(0,s)/60)}:${String(Math.floor(Math.max(0,s)%60)).padStart(2,'0')}` : T().unknown;
const ring = cls => { const n=el('span', `burn-ring live ${cls||''}`); n.innerHTML='<span></span>'; n.style.setProperty('--progress','0%'); return n; };
// The hint points where the unticked box is now, at any width: below the page's visible part, above it, or in view.
function consentHint(t, lang) {
  const box = (W.consent.checked ? W.batchConsent : W.consent).closest('label');
  if (!box?.getBoundingClientRect) return t.whyConsent;   // no layout (a test's bare DOM)
  const r = box.getBoundingClientRect(), view = W.page.getBoundingClientRect();
  if (r.bottom > view.bottom)
    return lang==='en'?'Scroll down to tick the confirmation':'向下滚动勾选确认';
  if (r.top < view.top) return t.whyConsent;
  return lang==='en'?'Tick the confirmation, then slide':'勾选确认后再滑动';
}
function build() {
  const css=el('link'); css.rel='stylesheet'; css.href=new URL('./burn.css',import.meta.url); document.head.append(css);
  const page=el('main','burn-page'); page.id='burn-page'; page.hidden=true;
  page.innerHTML=`<h1></h1><div class="burn-layout"><section class="burn-scene" aria-label=""><div class="burn-art"></div><div class="warn-sign" aria-hidden="true" style="left:50%;top:55%"><div class="flat"><span>!</span></div></div><div class="burn-disc live"><div class="burn-face"></div></div><p class="burn-scene-caption" aria-live="polite"></p></section><section class="burn-panel"><p class="burn-intro"></p><dl class="burn-facts"></dl><div class="burn-speed"><label for="burn-speed"></label><select id="burn-speed"></select><p hidden></p></div><p class="burn-warning"></p><label class="burn-consent"><input type="checkbox"><span></span></label><div class="burn-result" role="status"><h2></h2><p></p><details class="burn-numbers" hidden><summary></summary><p></p></details></div><div class="burn-timing"><span></span><span></span></div><div class="burn-actions"><button type="button" data-a="cancel"></button><button type="button" data-a="reread"></button><button type="button" data-a="retry"></button><button type="button" data-a="recheck"></button><button type="button" data-a="photo"></button></div><details class="burn-other"><summary></summary><p class="burn-path" tabindex="0"></p><button type="button" data-a="copy"></button></details></section></div>`;
  document.body.append(page);
  page.querySelector('.burn-panel').prepend(page.querySelector('h1'));   // the title heads the right column, as in calibration
  const q=s=>page.querySelector(s), mini=el('button','burn-mini live'); mini.type='button'; mini.hidden=true; const miniRing=ring(); mini.append(miniRing,el('span'));
  const progress=ring(); q('.burn-disc').append(progress);
  const toast=el('div','burn-toast'); toast.setAttribute('role','status'); document.body.append(mini,toast);
  const medium=el('div','burn-medium');
  medium.innerHTML='<p role="status"></p><label class="burn-batch-consent"><input type="checkbox"><span></span></label><button type="button" class="sbtn"></button><details hidden><summary></summary><p></p></details>';
  q('.burn-facts').after(medium);
  W={page,q,mini,miniRing,progress,toast,consent:q('.burn-panel > .burn-consent input'),
    batchConsent:medium.querySelector('input'),medium,select:q('select'),art:q('.burn-art'),next:null};
  W.select.onchange=()=>{speed=Number(W.select.value);words();}; W.consent.onchange=()=>{paint();};
  W.batchConsent.onchange=()=>paint();
  medium.querySelector('button').onclick=()=>{ctx.drive.eraseRequired=true;recheckBurn();};
  page.addEventListener('click',e=>{const a=e.target.closest('[data-a]')?.dataset.a;if(a)action(a);});
  mini.onclick=()=>start(api,ctx);
  addEventListener('dp-lang',words);
  new MutationObserver(()=>{ if(W) W.page.dataset.theme=root.dataset.theme; }).observe(root,{attributes:true,attributeFilter:['data-theme']});
}
function valid() {return !!(ctx?.iso?.path && Number.isFinite(ctx.iso.bytes) && ctx.iso.bytes>0 && Number.isFinite(ctx.iso.sectors) && ctx.iso.sectors>0 && ctx.drive?.id && Number.isFinite(speed));}
function facts() {
  const t=T(), list=W.q('.burn-facts'); list.replaceChildren();
  const add=(label,value,cls)=>{list.append(el('dt','',label),el('dd',cls,value));};
  add(t.disc,ctx.item?.name||ctx.item?.title||`${(ctx.media||'').toUpperCase()}-R`);
  add(t.file,ctx.iso?.path?.split(/[\\/]/).pop()||'—');
  // DESIGN.md: the disc, the sector count and the speed are on show before the confirmation (not in the details)
  const cleared=cleanupWords(ctx.iso?.cleanup,api.lang());if(cleared)add(api.lang()==='en'?'Older images':'旧镜像',cleared);
  if(Number.isFinite(ctx.iso?.sectors))add(api.lang()==='en'?'Sectors':'扇区数',ctx.iso.sectors.toLocaleString(api.lang()),'burn-data');
  add(t.drive,ctx.drive?.name||'—');
  // several drives: pick here, until writing starts
  const pick=!api.backend?.mock&&ctx.drive?.id&&(!task||task.status==='failed'||task.status==='cancelled')&&
    drivePickHTML(api.drives?.(),ctx.drive.id,{label:t.drive,disabled:!!ctx.checkPending});
  if(pick){const dd=list.lastElementChild;dd.innerHTML=pick;dd.firstElementChild.onchange=e=>changeDrive(e.target.value);}
  add(t.estimate,valid()?time(ctx.iso.bytes / ((ctx.media==='cd'?176400:ctx.media==='bd'?4500000:1385000)*speed)+90):t.unknown,'burn-data');
  if(Number.isFinite(ctx.iso?.bytes)&&Number.isFinite(ctx.iso?.sectors)) {const dd=el('dd','burn-file-details'),d=el('details'),s=el('summary','',t.details);d.append(s,el('p','burn-data',`${(ctx.iso.bytes/1048576).toLocaleString(api.lang(),{maximumFractionDigits:1})} MiB · ${ctx.iso.path}`));dd.append(d);list.append(dd);}
}
function words() {
  if(!W||!ctx)return; const t=T(),q=W.q;
  q('h1').textContent=t.title;q('.burn-intro').textContent=t.intro;q('.burn-scene').setAttribute('aria-label',t.drive);q('.burn-speed label').textContent=t.speed;const fast=q('.burn-speed p');if(fast){fast.hidden=!(ctx.media==='dvd'&&speed>9);fast.textContent=t.fast;}q('.burn-warning').textContent=t.warning;q('.burn-consent span').textContent=t.consent;
  q('.burn-other summary').textContent=t.other;q('.burn-path').textContent=ctx.otherCommand||ctx.iso?.path||'—';q('[data-a="copy"]').disabled=!(ctx.otherCommand||ctx.iso?.path);
  for(const a of ['cancel','retry','recheck','photo','copy'])q(`[data-a="${a}"]`).textContent=t[a];
  W.mini.setAttribute('aria-label',t.mini);
  if(ctx.otherCommand){q('.burn-other summary').textContent=t.otherCommandTitle;q('[data-a="copy"]').textContent=t.copyCommand;}
  if(visible&&W.back)W.back.replaceChildren(ctx?.backText?.()??t.back,...W.back.querySelectorAll('.key-cap'));
  if(W.help)W.help.textContent=api.lang()==='en'?'Hold Space or Enter for one second. Release to cancel.':'按住空格或回车一秒；松开即可取消。';
  facts();paint();
}
// [label, good|warn|unknown, words] for each thing known after a write. Only what the drive reported or what
// was read back counts as checked; the picture itself is only ever checked by looking at the disc.
export function afterChecks(job, en=api?.lang()==='en'){
  const r=job?.burnResult||job?.speedReport||{}, v=r.verification, actual=r.actual_speed_x, sel=r.selected_speed_x;
  const L=(zh,e)=>en?e:zh, rows=[];
  rows.push([L('写入','Written'),r.result && r.result!=='completed'?'warn':'good',sel?L(`光驱报告写完了（请求 ${X(sel)}，光驱报告 ${actual==null?'没报':X(actual)}）。`,`The drive reports the write finished (asked ${X(sel)}, drive reports ${actual==null?'nothing':X(actual)}).`):L('光驱报告写完了。','The drive reports the write finished.')]);
  const c=job?.closed;
  rows.push([L('关盘','Closed'),c===true?'good':c===false?'warn':'unknown',
    c===true?L('已关盘，别的光驱和电脑也能读。','Finalized: other drives and computers can read it.')
    :c===false?L('未关盘，别的光驱可能读不出。请用刻录软件关盘（finalize）。','Other drives may not read this disc. Finalize it in your burning software.')
    :c==='checking'?L('正在读光驱里的盘（只读）…','Reading the disc in the drive (read-only)…')
    :L('未确认是否关盘。请在盘库点光驱重读。','Finalization unknown. Select the drive in the disc library to check again.')]);
  if(!v)rows.push([L('回读','Read back'),'unknown',L('这次没有回读结果。','No read-back result for this burn.')]);
  else if(v.status==='skipped')rows.push([L('回读','Read back'),'unknown',L('跳过了（--no-verify）。','Skipped (--no-verify).')]);
  else if(v.status==='completed'&&!v.differing&&!v.unreadable&&!v.untested)rows.push([L('回读','Read back'),'good',L(`抽样检查通过，${v.ok} 块都相符（最多抽 96 块）。`,`Spot check passed. All ${v.ok} sampled blocks match (up to 96).`)]);
  else rows.push([L('回读','Read back'),'warn',L(`抽样里 ${v.unreadable} 块读不出、${v.differing} 块不对${v.untested?`、${v.untested} 块没查到`:''}。图案仍可能看得见；先看一眼，再决定要不要换速度重刻。`,`In the sample, ${v.unreadable} blocks unreadable, ${v.differing} differing${v.untested?`, ${v.untested} not checked`:''}. The picture may still show; look first, then decide whether to burn again at another speed.`)]);
  rows.push([L('图案','Picture'),'unknown',job?.observation?.choice === 'correct'
    ? L('你已确认图案可见、位置正确。','You confirmed the picture is visible and aligned.')
    : L('请拿到灯下确认图案。','Check the picture under a light.')]);
  return rows;
}
function paint() {
  if(task?.status==='success' && burnFailed(task.burnResult)) {
    task.status='failed';
    task.error=task.burnResult.reason || (api.lang()==='en'?'This burn did not check out. Re-read this disc and inspect the saved logs before another burn.':'这次刻录没有通过检查。请重新读取这张盘，查看保存的日志，再决定是否重刻。');
  }
  if(!W)return;const t=T(),q=W.q, status=task?.status||'ready', active=status==='burning';
  const lang=api.lang(), gate=ctx.burnGate, mismatch=gate?.code==='other_batch';
  const reviewDisc=status==='failed'&&keepDiscForReview(task?.errorInfo?.burnGate);
  const failure=status === "failed" ? explainBurnFailure(task.errorInfo || task.error || task.burnResult?.reason,lang,{started:!task.notStarted,readBack:!!task.burnResult?.verification}) : null;
  const blocked=ctx.preflight && (ctx.checking || ctx.checkError || !ctx.burnDisc || gate && !mismatch);
  const hasInput=valid()&&!blocked, ready=status==='ready';
  W.medium.hidden=!ctx.preflight||!ready;
  const trayMessage=['tray_open','no_disc'].includes(gate?.code);
  const gateMessage=gateText(gate,lang,ctx.burnDisc);
  const nextDisc=gate?.code==='finalized'
    ? gateMessage.replace('请换一张空白盘。','请换一张这批的空白盘。').replace('Insert a blank disc.','Insert a blank from this batch.')
    : gateMessage;
  const stateLine=ctx.checking ? checkingText(lang) : trayMessage ? '' : discText(ctx.burnDisc,lang);
  const line=W.medium.querySelector('p');
  if (ctx.checkError || gate?.detail) {
    const notice = explainBurnFailure(ctx.checkError || {burnGate:gate}, lang);
    showError(line, notice, lang);
    if (stateLine) line.prepend(stateLine+'\n');
  } else line.textContent=[stateLine,nextDisc].filter(Boolean).join('\n');
  const profile=W.medium.querySelector(':scope > details'), rawKind=ctx.burnDisc?.kind;
  profile.hidden=ctx.checking||!rawKind||rawKind===discProfileKind(rawKind);
  profile.querySelector('summary').textContent=lang==='en'?'Details':'详情';
  profile.querySelector('p').textContent=rawKind||'';
  W.batchConsent.closest('label').hidden=!mismatch||!!blocked;
  W.batchConsent.nextElementSibling.textContent=otherBatchConsent(lang);
  const erase=W.medium.querySelector('button');
  erase.hidden=gate?.code!=='recorded_rw'||ctx.checking;
  erase.textContent=lang==='en'?'Prepare to erase and burn':'准备擦除后重刻';
  W.page.dataset.state=status;W.page.classList.toggle('burn-reduce',!!api.reduce);q('.burn-speed').hidden=!ready||!!ctx.otherOnly||!!blocked;
  W.consent.closest('label').hidden=!ready||!hasInput;q('.burn-warning').hidden=!ready||!hasInput;
  q('.warn-sign').classList.toggle('on', ['failed','cancelled'].includes(status));
  W.select.disabled=active; {const pick=q('.drive-pick');if(pick)pick.disabled=active||!!ctx.checkPending;} q('[data-a="cancel"]').hidden=!active||q('[data-a="cancel"]').getAttribute('aria-expanded')==='true';q('[data-a="cancel"]').disabled=!!task?.stopping;q('[data-a="retry"]').hidden=!['failed','cancelled'].includes(status)||!!task?.notStarted;q('[data-a="recheck"]').hidden=!((status==='failed'&&task?.notStarted)||(!hasInput&&!task&&!swapping&&ctx.recheck&&ctx.drive?.id));q('[data-a="photo"]').hidden=status!=='success'||!ctx.photograph;
  if (ctx.photographSaved && hasCapability('photo-burn-recovery') && !task) {
    q('[data-a="photo"]').hidden = false;
    q('[data-a="photo"]').textContent = savedBurnWords.entry[lang];
  } else q('[data-a="photo"]').textContent = t.photo;
  q('[data-a="cancel"]').textContent=task?.erasing?(api.lang()==='en'?'Stop erasing':'停止擦除'):stopWords(api.lang()).stop;
  if(ctx.preflight&&ready)q('[data-a="recheck"]').hidden=!!ctx.checking;
  if(reviewDisc&&ctx.recheck){q('[data-a="retry"]').hidden=true;q('[data-a="recheck"]').hidden=false;}
  // written, but the sample after it did not read back: the same disc can be read again (burner.reread)
  const checkStopped=status==='cancelled'&&task?.cancelPhase==='read-back';   // the write itself went through
  q('[data-a="reread"]').hidden=!((status==='failed'||checkStopped)&&task?.burnResult?.rereadable===true&&ctx.drive?.id&&ctx.iso?.path);
  q('[data-a="reread"]').textContent=lang==='en'?'Read this disc again':'再读一次这张盘';
  q('.burn-timing').hidden=!active;const times=q('.burn-timing').children;times[0].textContent=`${t.elapsed} ${time(task?.elapsed)}`;times[1].textContent=`${t.remaining} ${time(task?.remaining)}`;
  const key=ctx.otherOnly?'otherOnly':!hasInput?((swapping||ctx.needSwap)?'swapping':'missing'):status==='success'?'done':status==='ready'?'ready':status==='burning'?'writing':status;
  if(ctx.otherOnly)q('.burn-other').open=true;
  q('.burn-result').hidden=ready&&!!ctx.preflight;
  q('.burn-result h2').textContent=status==='failed'?(task?.notStarted?t.notStarted:t.failed):t[key];
  showNotice(q('.burn-result p'), failure || (!hasInput?(ctx.otherNote?.()||ctx.driveProblem||t.missingNote):active?(task.stopping?t.stopping:t.running):t[`${key}Note`]||''), lang);
  if(active&&task?.erasing){q('.burn-result h2').textContent=api.lang()==='en'?'Erasing the disc':'正在擦除光盘';q('.burn-result p').textContent=api.lang()==='en'?'The disc contents are being cleared. Keep the drive connected. Stopping waits for the drive to finish; inspect and erase again before burning.':'正在清掉盘上的内容，请保持光驱连接。停止后需等待光驱收尾，重新检测并擦除后才能刻录。';}
  if(active&&task?.verifying)q('.burn-result p').textContent=task.rereading?(api.lang()==='en'?'Rechecking the same spots. This may take a moment…':'正在复查同一批位置，请稍候…')
    :api.lang()==='en'?'Write complete. Checking samples on the disc…':'写入完成，正在抽查盘上数据…';
  const trayWait=active&&task?.tray?trayWords(task.tray,lang):null;
  if(trayWait){q('.burn-result h2').textContent=trayWait.title;q('.burn-result p').textContent=trayWait.text;}
  if(active&&(task?.verifying||task?.tray)){
    q('[data-a="cancel"]').textContent=api.lang()==='en'?'Stop read-back':'停止回读';
  }
  if(status==='cancelled'&&task?.userStopped&&task.cancelPhase==='erase')q('.burn-result p').textContent=api.lang()==='en'?'Erasing stopped. Disc state is uncertain; inspect and erase again before burning.':'擦除已停止，盘的状态未知。重新检测并擦除后才能刻录。';
  else if(status==='cancelled'&&task?.userStopped&&!task.verifying&&!task.tray)
    q('.burn-result p').textContent=interruptedBurn({rewritable:ctx.drive?.rewritable,cancelledByUser:{phase:'burn',fraction:task.progress}},api.lang());
  if(checkStopped){
    q('.burn-result h2').textContent=lang==='en'?'Check stopped':'检查已停止';
    q('.burn-result p').textContent=readBackText(task.burnResult?.verification,lang);
  }
  const report=task?.burnResult||task?.speedReport;
  const numbers=q('.burn-numbers');numbers.hidden=true;
  if(report){
    const en=api.lang()==='en', actual=report.actual_speed_x;
    const speedNote=en?`Requested: ${X(report.selected_speed_x)}; drive/utility reports: ${actual==null?'not reported':X(actual)}. `:`请求速度：${X(report.selected_speed_x)}；光驱/工具报告：${actual==null?'未报告':X(actual)}。`;
    const v=report.verification;
    if((status==='success'||status==='failed')&&v){
      if(v.status==='skipped'){
        const message = speedNote+(en?'Read-back skipped.':'已跳过回读验证。');
        if (failure) q('.burn-result p').append(' '+message);
        else q('.burn-result p').textContent=message;
      }
      else {
        // what happened and what to do comes first, in plain words; speeds, block counts and places under Details
        const plain=readBackText(v,api.lang());
        if(plain)q('.burn-result h2').textContent=v.not_ready?(en?'Check not finished':'还没检查完'):en?'Burn check failed':'刻录检查未通过';
        if (plain) showNotice(q('.burn-result p'), failure ? {...failure, text:plain} : plain, lang);
        else if (!failure) q('.burn-result p').textContent='';
        numbers.hidden=!plain;
        q('.burn-numbers summary').textContent=en?'Details':'详情';
        q('.burn-numbers p').textContent=speedNote+(en?`Sample: ${v.ok} blocks ok / ${v.differing} differing / ${v.unreadable} unreadable; ${v.untested} untested. `:`抽样：${v.ok} 块一致 / ${v.differing} 块不同 / ${v.unreadable} 块无法读取；${v.untested} 块未检查。`)+
          (en?'Only a sample was checked, not the whole disc. ':'只抽查了一部分，不是整盘验证。')+
          (v.failures||[]).map(f=>`LBA ${f.lba} (~${f.radius_mm.toFixed(2)} mm, ${en?'nominal':'标称'})`).join('; ');
      }
    }else if(active&&!trayWait)q('.burn-result p').textContent+=' '+speedNote;
  }
  // four separate answers once the write is done: written, closed, read back, looks right (never one "done")
  let checks=q('.burn-checks');if(!checks){checks=el('dl','burn-checks');q('.burn-result').after(checks);}
  checks.hidden=status!=='success';
  if(status==='success'){
    // whether the disc was closed: read once, at most 20 s; a read that does not answer ends as "not read" with a
    // button to read again, never a row that stays "reading" (W11)
    if(task.closed===undefined&&ctx.checkDisc){const mine=task;mine.closed='checking';
      Promise.race([ctx.checkDisc(),new Promise(r=>setTimeout(()=>r('late'),20000))])
        .then(d=>{if(mine.closed==='checking')mine.closed=d==='late'?null:d?.present?d.closed??null:null;},()=>{if(mine.closed==='checking')mine.closed=null;})
        .finally(()=>{if(W)paint();});}
    const rows=afterChecks(task);if(ctx.iso?.target)rows.pop();   // a check disc carries no picture to confirm
    checks.replaceChildren(...rows.flatMap(([label,s,text])=>{const dd=el('dd','',text);dd.dataset.s=s;return [el('dt','',label),dd];}));
    if(task.closed===null&&ctx.checkDisc){const b=el('button','sbtn',T().recheckClosed);b.type='button';b.dataset.a='recheckClosed';checks.append(el('dt','',''),b);}
  }
  let advice=q('.burn-advice');if(!advice){advice=el('div','burn-advice');checks.after(advice);}
  // how to look and what each symptom means after a write; what to do next after a failed one
  const failedAfterStart=['failed','cancelled'].includes(status)&&!task?.notStarted;
  advice.hidden=reviewDisc||status!=='success'&&!failedAfterStart;
  const checkNext=ctx.media==='cd'
    ? {zh:'接下来给这张标靶盘拍照。' + photoCountAdvice.zh,en:'Next, photograph this target disc. ' + photoCountAdvice.en}
    : {zh:'接下来给这张检查盘拍照。' + photoCountAdvice.zh,en:'Next, photograph this check disc. ' + photoCountAdvice.en};
  advice.replaceChildren(...(status==='success'?(ctx.iso?.target&&ctx.done?[checkNext]:afterBurn.slice(0,2)):afterBurn.slice(2)).map(words=>el('p','',words[api.lang()==='en'?'en':'zh'])));
  q('.burn-intro').hidden=status==='success'||!!ctx.otherOnly||!!blocked;
  // burned with a command: what to do and the command come first, under the title; nothing to hold here
  if(ctx.otherOnly)q('h1').after(q('.burn-result'),q('.burn-other'),checks,advice);
  else if(status==='success')q('h1').after(q('.burn-result'),checks,advice);
  // the write has just finished: its answer (the title, then written / closed / read back) is read first, wherever
  // the page had been scrolled to for the confirmation; later answers (the closed disc) only fill their rows
  if(status==='success'&&task&&!task.resultShown){task.resultShown=true;W.page.scrollTop=0;}
  else W.consent.closest('label').after(q('.burn-result'),checks,advice);
  const p=Math.round((task?.progress||0)*100);W.progress.style.setProperty('--progress',`${p}%`);W.miniRing.style.setProperty('--progress',`${p}%`);
  const caption=active?`${p}% · ${t.percent}`:status==='success'?t.done:t[key];q('.burn-scene-caption').textContent=caption;W.mini.lastChild.textContent=active?`${p}%`:t[key];
  q('.burn-disc').setAttribute('role','progressbar');q('.burn-disc').setAttribute('aria-label',t.writing);q('.burn-disc').setAttribute('aria-valuemin','0');q('.burn-disc').setAttribute('aria-valuemax','100');q('.burn-disc').setAttribute('aria-valuenow',String(p));
  W.mini.hidden=visible||task?.status!=='burning'; if(!visible||!W.next)return;   // only a burn still running is worth a way back; a finished one sat over the next page's header
  W.next.disabled=!ctx.otherOnly && status!=='success' && (status!=='ready'||!hasInput||!W.consent.checked||mismatch&&!W.batchConsent.checked);
  api.nextWhy?.(status==='burning'?t.whyBurning:status==='failed'||status==='cancelled'?t.whyAgain
    :!hasInput?(swapping||ctx.needSwap||waitingForBlank(gate)?t.whySwap:t.whyMissing):consentHint(t,lang));
  const text=api.$('next-text');if(text)text.textContent=ctx.otherOnly?(ctx.otherNext?.()??(ctx.done?t.finish:t.back)):status==='success'&&!ctx.iso?.target?(api.lang()==='en'?'Next: how did it look?':'下一步：结果怎么样？'):status==='success'?(ctx.readBack?t.read:photosNext()?(api.lang()==='en'?'Next: take the photos':'下一步：拍照'):ctx.done?t.finish:t.back):status==='burning'?t.writing:t.hold;
  nextConfirm(W.next, {active:status==='ready' && !ctx.otherOnly && !blocked, disabled:W.next.disabled,
    lang:api.lang(), label:t.hold, done:beginBurn});
  if(ready&&blocked)W.next.hidden=true;
}
const trayAway=state=>['open','empty','loading'].includes(state)?state:null;
// the drive scene: the home page's drive flipped, a disc that drops in, the cutaway while it burns
function sceneOf(){return scene??={cut:cutaway(api,{mirrored:false,textLeft:()=>W.q('.burn-panel').getBoundingClientRect().left}),fly:flyer(api,{mirrored:false})};}
function waitForDisc(){api.setTray(true,false,undefined,true);setTimeout(()=>{if(visible&&!task)sceneOf().fly.hover(ctx.item?.name||'');},900);}
function fillSpeeds(){
  const speeds=[...new Set((ctx.drive?.speeds||[]).filter(x=>Number.isFinite(x)&&x>0))].sort((a,b)=>a-b);
  // the drive reports its write speeds only for a blank disc: until one is in, say so instead of an empty list
  if(!speeds.length){speed=undefined;W.select.replaceChildren(el('option','',T().speedUnknown));W.select.disabled=true;return;}
  W.select.disabled=false;
  if(!speeds.includes(speed))speed=ctx.media==='cd'?speeds[0]:speeds.reduce((best,s)=>Math.abs(s-8)<Math.abs(best-8)?s:best,speeds[0]);
  // a DVD: 8× is said next to the speed it is (issue #54: 16× did not finish on a PIONEER DVR-S21 with
  // RITEKF1, 8× did; a GH70N wrote textures unreadably at 4×; PR #57: another drive stopped at 16× and 24×, not at low speed). The choice stays the person's.
  const suggest=ctx.media==='dvd';
  W.select.replaceChildren(...speeds.map(s=>{const o=el('option','',suggest&&Math.round(s)===8?`${X(s)} · ${T().checkEight}`:X(s));o.value=s;return o;}));W.select.value=speed;
}
// The disc in the drive is not a blank of this batch. As on the calibration page: it rises out of the tray
// and goes; the page waits, read-only, while the person opens the drive, changes the disc and closes it
// (the picture follows what the drive reports); a blank comes down into the tray; then the page looks again.
async function swapFlow(){
  if(document.hidden||swapping||!ctx.swap)return;
  const current=ctx, run=swapping={controller:new AbortController()}, sc=sceneOf(), w=ctx.swapWords||{}, name=ctx.item?.name||'';
  let phase='in';
  const live=()=>swapping===run&&visible;
  const say=(text)=>{if(!live())return;ctx.driveProblem=text;paint();};
  const goOut=()=>{if(phase!=='in')return;phase='out';sc.fly.away();setTimeout(()=>{if(live()&&phase==='out'){phase='hover';sc.fly.hover(name);}},1400);};
  api.setTray(true,true,undefined,true);
  setTimeout(()=>{if(live()&&phase==='in')sc.fly.lift(name);},900);
  paint();
  try{
    await (run.done=current.swap(state=>{
      if(!live())return;
      if(state==='open'){api.setTray(true,false,undefined,true);goOut();say(w.open);}
      else if(state==='empty'){goOut();say(w.put);}
      else if(state==='changed'||state==='loading'||(state==='ready'&&phase!=='in')){
        if(phase==='in')goOut();
        if(phase!=='down'){const was=phase;phase='down';say(w.checking);
          // the blank comes down over the tray (if it isn't hovering there yet) and drops in; the tray closes
          (async()=>{if(was!=='hover'){await new Promise(r=>setTimeout(r,was==='in'?1400:0));if(!live())return;await sc.fly.hover(name);}
            if(!live())return;await sc.fly.drop();api.placeDisc(true);api.setTray(false,true,undefined,true);})();}
      }
    },run.controller.signal));
  }catch(e){
    if(swapping!==run)return;
    // the wait ended without a new disc (timed out, or the drive could not be watched): say so, and offer to look again
    swapping=null;ctx.driveProblem=T().swapStopped;paint();return;
  }
  if(!live())return;
  say(w.checking);
  try{await current.recheck();if(current.preflight)current.needSwap=swapGate(current.burnGate);}catch(e){current.driveProblem=explainBurnFailure(e,api.lang());}
  if(swapping!==run)return;
  swapping=null;
  if(visible){fillSpeeds();words();}
  if(ctx.needSwap){if(visible)swapFlow();}
  else{ctx.discIn=true;api.placeDisc(true);api.setTray(false,true,undefined,true);}
}
function stopSwap(current){
  const run=swapping;
  if(!run?.controller)return current.swapRelease;
  swapping=null;
  run.controller.abort();
  const released=run.done?.catch(()=>{}).finally(()=>{
    if(current.swapRelease===released)delete current.swapRelease;
  });
  current.swapRelease=released;
  return released;
}
// Clean read-back, something to review, nothing written, or a disc lost.
function chime(p){
  const v=(p.burnResult||task?.burnResult)?.verification;
  if(p.status==='success')(v&&v.status!=='skipped'&&(v.status!=='completed'||v.differing||v.unreadable))?sfx.problem():sfx.done();
  else if(p.status==='failed')(p.started===false?sfx.problem:sfx.failure)();
}
const closeStop=()=>closeBurnStop(W.q('[data-a="cancel"]'));
async function beginBurn() {
  if(!visible||W.next.disabled||!valid()||!W.consent.checked||task?.status==='burning')return;
  const confirmed=ctx.burnGate?.code==='other_batch'&&W.batchConsent.checked?ctx.burnGate:null;
  task={status:'burning',progress:0,elapsed:0,remaining:undefined,handle:null,stopping:false}; const current=task;
  sfx.step(0);
  closeStop();paint();
  const sc=sceneOf(); if(!ctx.discIn)await sc.fly.drop(); if(task!==current)return;
  api.placeDisc(true);api.setTray(false,true);
  try {
    current.handle=ctx.burn(p=>{
      if(task!==current||current.status!=='burning')return;
      if(p.erasing!==undefined){
        if(current.erasing&&!p.erasing)current.progress=0;
        current.erasing=p.erasing;
      }
      if(p.burnResult)current.burnResult=p.burnResult;
      if(p.speedReport)current.speedReport=p.speedReport;
      if(p.tray!==undefined){current.tray=trayAway(p.tray);closeStop();}
      if(p.verifying&&!current.verifying){current.verifying=true;closeStop();sfx.step(1);}
      if(Number.isFinite(p.progress))current.progress=Math.max(current.progress,Math.min(1,p.progress));
      current.elapsed=p.elapsed;current.remaining=p.remaining;
      sc.cut.update(current.progress,current.remaining);
      if(['success','failed','cancelled'].includes(p.status)){
        current.status=p.status;chime(p);
        current.error=p.error;current.errorInfo=p.errorInfo;current.notStarted=p.started===false;
        if(p.status==='success')current.progress=1;
        closeStop();setTimeout(()=>sc.cut.show(false),1200);
      }
      paint();
    },{speed,erase:!!ctx.drive.eraseRequired,confirmed});
    setTimeout(()=>{if(task===current&&current.status==='burning'&&visible){sc.cut.update(current.progress,current.remaining);sc.cut.show(true);}},900);
  } catch (error) {current.status='failed';current.errorInfo=error;current.notStarted=true;paint();}
}
// written, but this burn's record is not among the works: the disc is fine and nothing is to be burned again;
// only what is seen on it cannot be kept yet (the burn check's wording would send the person back before the write)
function recordMissing(error, lang) {
  return lang==='en'
    ? {text:'Written. This burn\'s record was not found, so what you see on the disc cannot be saved yet.',
      next:'Save the work, then press Next again to look for the record. The disc does not need burning again.', detail:error.message}
    : {text:'已经写入，但找不到这次的刻录记录，看到的结果暂时存不下来。',
      next:'先存好作品，再按“下一步”重新查找记录。这张盘不用重刻。', detail:error.message};
}
function toast(message) {
  W.toast.classList.add('on');
  clearTimeout(toastTimer);
  if (errorToast(W.toast,message,api.lang(),()=>W.toast.classList.remove('on')))
    toastTimer=setTimeout(()=>W.toast.classList.remove('on'),2600);
}
// The burn goes to another drive: nothing known about the old one's disc carries over, and the new one is checked.
async function changeDrive(id) {
  const current=ctx, d=api.drives().find(x=>x.id===id);
  if(!d||current.checkPending||task?.status==='burning'||id===current.drive.id)return;
  api.pickDrive(id);
  await stopSwap(current);
  if(!visible||ctx!==current)return;
  Object.assign(current.drive,{id,name:d.name,speeds:[],rewritable:false,eraseRequired:false});
  Object.assign(current,{driveProblem:'',needSwap:false,burnDisc:null,burnGate:null,discIn:false});
  task=null;speed=undefined;W.consent.checked=false;W.batchConsent.checked=false;closeStop();
  try{await current.setDrive?.();}catch(error){toast(explainBurnFailure(error,api.lang()));}
  if(!visible||ctx!==current)return;
  if(current.preflight)await recheckBurn();else words();
  W.q('.drive-pick')?.focus();
}
async function recheckBurn(quiet = false) {
  const current=ctx;
  if(current.checkPending)return;
  clearTimeout(recheckTimer);
  current.checkPending=true;
  if(!quiet){
    // a check asked for by hand: stop watching the tray first, so the two do not queue on the drive's lease
    // Wait for the stopped watch to let go of the drive before asking it again (walk 3: a 409 drive_busy).
    const watch=stopSwap(current);
    current.checking=true;current.checkError='';
    W.consent.checked=false;W.batchConsent.checked=false;paint();
    if(watch)await Promise.race([watch,new Promise(r=>setTimeout(r,5000))]);
  }
  try { if(visible&&ctx===current)await current.recheck(); }
  catch(error) { if(!quiet)current.checkError=error; }
  finally { current.checkPending=false;current.checking=false; }
  if(!visible||ctx!==current)return;
  api.placeDisc(!!current.discIn);
  api.setTray(current.burnDisc?.tray==='open',!!current.discIn,undefined,true);
  fillSpeeds();words();
  if(current.checkError)return;
  // On these answers the file can still be used once the disc is changed. Watch the tray with the core's
  // read-only `swap` job (TEST UNIT READY only, under the drive's read lease) and run the full check once
  // when it reports a new disc, instead of asking for the disc's identity over and over.
  if(swapGate(current.burnGate)){
    ensureSwap(current);
    if(current.swap){current.needSwap=true;swapFlow();}
  } else if(current.burnGate?.code==='disc_loading') laterRecheck(4000);
}
// The disc is still spinning up: look once more in a few seconds, not while the tab is hidden.
function laterRecheck(ms){
  clearTimeout(recheckTimer);
  recheckTimer=setTimeout(()=>{if(!visible)return;if(document.hidden)laterRecheck(ms);else recheckBurn(true);},ms);
}
const swapGate = gate => ['finalized','recorded','recorded_open','wrong_media','tray_open','no_disc'].includes(gate?.code);
// A burn context without its own tray watch (calibration, burn review) gets the same one the editor uses.
function ensureSwap(c){
  if(c.swap||api.backend.mock||!c.drive?.id)return;
  const lang=api.lang(), en=lang==='en';
  c.swapWords??={open:en?'The tray is open. Put in a blank disc and push it in.':'托盘开着。放一张空白盘，再推回去。',
    checking:en?'Checking this disc (read-only)…':'正在检查这张盘（只读）…',
    put:en?'Put in a blank disc from this batch and push the tray in. It is checked as soon as the tray closes.':'放一张这批的空白盘，把托盘推回去。推回后会自动检查。'};
  c.swap=async(onTray,signal)=>{
    const backend=api.backend;
    let id, cancelled=false;
    const cancel=()=>{
      if(!id||cancelled)return;
      cancelled=true;
      backend.cancel(id).catch(()=>{});
    };
    signal.addEventListener('abort',cancel,{once:true});
    try{
      await backend.job({action:'swap',drive:c.drive.id,media:c.media,args:{minutes:15}},e=>{
        if(e.type==='started'){id=e.job;if(signal.aborted)cancel();}
        if(e.type==='tray'&&!signal.aborted)onTray(e.state);
      });
    }finally{signal.removeEventListener('abort',cancel);}
  };
}
async function action(a) {
  if(a==='recheckClosed'&&task){task.closed=undefined;paint();return;}
  if(a==='cancel'&&task?.status==='burning'&&!task.stopping){
    const current=task;
    const stop=async()=>{
      if(task!==current||current.status!=='burning'||current.stopping)return;
      current.cancelPhase=current.erasing?'erase':current.verifying||current.tray?'read-back':'burn';current.stopping=true;paint();
      try{await current.handle.cancel();current.userStopped=true;}
      catch(error){current.stopping=false;toast(explainBurnFailure(error,api.lang(),{started:true}));}paint();
    };
    if(current.verifying||current.tray||current.erasing)await stop();
    else expandBurnStop(W.q('[data-a="cancel"]'),{lang:api.lang(),rewritable:!!ctx.drive?.rewritable,valid:()=>task===current&&current.status==='burning'&&!current.verifying&&!current.tray&&!current.stopping,done:stop});
  }
  if(ctx.preflight&&(a==='recheck'||a==='retry')){
    task=null;ctx.drive.eraseRequired=false;closeStop();await recheckBurn();return;
  }
  if(a==='retry'&&ctx.drive?.rewritable){task=null;ctx.drive.eraseRequired=true;ctx.driveProblem='';ctx.needSwap=false;W.consent.checked=false;closeStop();words();return;}
  if(a==='retry'){task=null;W.consent.checked=false;closeStop();words();if(ctx.swap){ctx.discIn=false;ctx.needSwap=true;ctx.drive.speeds=[];fillSpeeds();swapFlow();}else waitForDisc();}
  if(a==='recheck'){task=null;W.consent.checked=false;ctx.driveProblem='';words();
    if(ctx.recheck){try{swapping={};ctx.driveProblem=ctx.swapWords?.checking||'';paint();await ctx.recheck();}catch(e){ctx.driveProblem=explainBurnFailure(e,api.lang());}finally{swapping=null;}
      if(!visible)return;fillSpeeds();words();if(ctx.needSwap)swapFlow();}else waitForDisc();}
  if(a==='reread'&&['failed','cancelled'].includes(task?.status)&&task.burnResult?.rereadable){
    const current={...task,status:'burning',verifying:true,rereading:true,tray:null,stopping:false,userStopped:false,cancelPhase:null,progress:0,error:null,errorInfo:null};
    task=current;closeStop();paint();
    let result,reason;
    current.handle={cancel(){return current.jobId?api.backend.cancel(current.jobId):undefined;}};
    try{
      await api.backend.job({action:'reread',drive:ctx.drive.id,media:ctx.media||'dvd',args:{iso:ctx.iso.path}},e=>{
        if(e.type==='started')current.jobId=e.job;
        if(e.type==='tray'&&task===current){current.tray=trayAway(e.state);paint();}
        if(e.type==='burn_result')result=e;
        if(e.type==='error')reason=e.message;
      });
    }catch(error){current.errorInfo=reason?Object.assign(error,{message:reason}):error;}
    if(task!==current)return;
    if(result){current.burnResult=result;if(ctx.iso)ctx.iso.burnResult=result;}
    current.verifying=false;current.status=result?.result==='completed'?'success':'failed';
    if(current.status==='success'){current.progress=1;current.errorInfo=null;}
    paint();return;
  }
  if(a==='photo') {
    if (!task && ctx.photographSaved && hasCapability('photo-burn-recovery')) ctx.photographSaved();
    else ctx.photograph?.();
  }
  if(a==='copy'){try{await navigator.clipboard.writeText(ctx.otherCommand||ctx.iso.path);toast(ctx.otherCommand?T().copiedCommand:T().copied);}catch{toast(T().copyFail);}}
}
/** @param {Object} homeApi @param {BurnContext} context */
export function start(homeApi,context) {
  if(visible)leave();api=homeApi;
  if(ctx!==context && task?.status==='burning')throw new Error('A burn is already active; restore its context first.');
  const changed=ctx!==context;
  if(changed){ctx=context;task=null;speed=undefined;} if(!W)build();
  if(changed)W.consent.checked=false;
  if(changed)W.batchConsent.checked=false;
  fillSpeeds();
  visible=true;root.dataset.mode='burn';W.page.hidden=false;if(changed)W.page.scrollTop=0;W.page.dataset.theme=root.dataset.theme;api.focusDrive?.();
  W.next=api.$('next');W.nextLabel=api.$('next-text')?.textContent;W.nextHidden=W.next.hidden;
  W.back=api.$('back');W.backHidden=W.back.hidden;W.back.hidden=false;W.backLabel=W.back.innerHTML;W.back.replaceChildren(ctx.backText?.()??T().back,...W.back.querySelectorAll('.key-cap'));
  W.events=new AbortController();const signal=W.events.signal, on=(node,event,fn)=>node.addEventListener(event,fn,{signal,capture:true});
  on(W.next,'click',async e=>{e.preventDefault();e.stopImmediatePropagation();if(task?.status==='success'&&!ctx.iso?.target){
    W.next.disabled=true;
    try { const review=await loadModule('./afterburn.js', import.meta.url); await review.fromBurn(api,ctx); }
    catch(e){toast(e?.code==='burn_record_missing'?recordMissing(e,api.lang()):explainBurnFailure(e,api.lang()));paint();}
    return;
  }if(task?.status==='success'||ctx.otherOnly){goOn();}});
  on(W.back,'click',e=>{e.preventDefault();e.stopImmediatePropagation();leave();ctx.back?.();});
  on(window,'resize',paint);
  // The footer's hint depends on the layout breakpoint; repaint when it is crossed even if no resize event reaches us.
  matchMedia('(max-width: 850px)').addEventListener('change',paint,{signal});
  // A hidden tab lets go of the drive (the tray watch holds its read lease); shown again, look once and watch again.
  on(document,'visibilitychange',()=>{
    if(!ctx.preflight||task)return;
    if(document.hidden)stopSwap(ctx);
    else if(ctx.needSwap&&!swapping)recheckBurn();
  });
  on(W.page,'scroll',()=>{if(W.next.disabled&&!W.consent.closest('label').hidden)api.nextWhy?.(consentHint(T(),api.lang()));});
  words();
  // Arrival is visual only: the tray in the picture opens, the real drive is not touched before confirmation.
  if(!task){if(ctx.preflight)recheckBurn();else if(ctx.needSwap)swapFlow();else if(ctx.swap){ctx.discIn=true;api.placeDisc(true);api.setTray(false,true,undefined,true);}else waitForDisc();} else if(task.status==='burning')setTimeout(()=>{if(visible)sceneOf().cut.show(true);},750);
}
export function leave() {
  if(!W||!visible)return;
  clearTimeout(recheckTimer);
  closeStop();
  const from=W.q('.burn-disc').getBoundingClientRect();
  nextConfirm(W.next);visible=false;W.events.abort();stopSwap(ctx);scene?.fly.hide();scene?.cut.show(false);W.page.hidden=true;W.next.disabled=false;W.next.hidden=W.nextHidden;W.back.innerHTML=W.backLabel;W.back.hidden=W.backHidden;if(api.$('next-text'))api.$('next-text').textContent=W.nextLabel;root.dataset.mode='';paint();
  if(task&&!api.reduce){const to=W.miniRing.getBoundingClientRect();W.mini.animate([{transform:`translate(${from.left-to.left}px,${from.top-to.top}px) scale(${from.width/to.width})`,opacity:.5},{transform:'none',opacity:1}],{duration:420,easing:'cubic-bezier(.2,.8,.2,1)'});}
}
