// The existing burn slider, with a three-second reading lock before destructive cancellation.
import { slideConfirm } from './kit/slideconfirm.js';
let active = null;
export const stopWords = (lang, rewritable=false) => lang === 'en' ? {
  stop:'Stop burn', risk:rewritable?'Stopping invalidates this recording; erase the disc before burning again.':'Stopping makes this disc unusable: it cannot be burned again or measured.',
  keep:'Continue burning', slide:'Slide to stop burning', ready:'Unlocked. Slide to stop burning.',
} : {
  stop:'停止刻录', risk:rewritable?'停止后这次刻录作废，要擦掉才能重新刻。':'停止后这张盘作废：不能再刻，也不能拿来测。',
  keep:'继续刻录', slide:'滑动停止刻录', ready:'倒计时结束，可以滑动停止刻录。',
};
// Both the calibration and the burn page open this panel. Each closes only its own: a background job that ends
// must not fold away the panel somebody is waiting on in the other page.
export function closeBurnStop(button) { if(!button||active?.button===button)active?.close(); }
export function expandBurnStop(button, {lang='zh', rewritable=false, valid=()=>true, done=()=>{}}={}) {
  // The stop button stays as the panel's anchor: pressing it again folds the panel away.
  if(active?.button===button){closeBurnStop();button.focus();return;}
  closeBurnStop();
  const t=stopWords(lang,rewritable), doc=button.ownerDocument;
  const panel=doc.createElement('div'); panel.className='burn-stop';
  panel.innerHTML='<p class="burn-stop-risk" role="status" aria-live="assertive"></p><div class="burn-stop-slider"></div><p class="kit-sr" role="status" aria-live="polite"></p><button type="button" class="btn burn-stop-keep"></button>';
  button.after(panel); button.setAttribute('aria-expanded','true');
  const risk=panel.querySelector('.burn-stop-risk'), host=panel.querySelector('.burn-stop-slider');
  risk.textContent=t.risk;
  const keep=panel.querySelector('button'); keep.textContent=t.keep;
  let closed=false, timer;
  const close=()=>{
    if(closed)return; closed=true; clearInterval(timer); slider.destroy(); panel.remove();
    button.setAttribute('aria-expanded','false'); doc.removeEventListener('keydown',key,true); doc.removeEventListener('pointerdown',outside,true);
    if(active?.close===close)active=null;
  };
  const key=e=>{if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();close();button.focus();}};
  const outside=e=>{if(!host.contains(e.target)&&!keep.contains(e.target)&&e.target!==button)close();};
  const slider=slideConfirm(host,{lang,holdPress:true,disabled:true,label:t.slide,done:()=>{
    if(!valid()){close();return;} close();done();
  }});
  // The lock counts down on the knob itself, in large digits; the arrow comes back when it unlocks.
  const knob=host.querySelector('.kit-slide-knob'), arrow=[...knob.childNodes], until=performance.now()+3000;
  const count=doc.createElement('span'); count.className='burn-stop-count'; count.setAttribute('aria-hidden','true');
  host.classList.add('burn-stop-locked'); knob.replaceChildren(count);
  const tick=()=>{
    if(!valid()){close();return;}
    const left=Math.max(0,Math.ceil((until-performance.now())/1000));
    if(left){if(count.textContent!==String(left))count.textContent=String(left);return;}
    clearInterval(timer);host.classList.remove('burn-stop-locked');knob.replaceChildren(...arrow);
    slider.setDisabled(false);panel.querySelector('.kit-sr[role="status"]').textContent=t.ready;
  };
  keep.onclick=()=>{close();button.focus();};
  doc.addEventListener('keydown',key,true); doc.addEventListener('pointerdown',outside,true);
  active={close,button};tick();timer=setInterval(tick,100);keep.focus();
}
export function paintStopButton(button, burning, lang, erasing=false) {
  // erasing: a plain text button, one click (the contents are being cleared anyway; it just needs erasing again)
  const text=burning?stopWords(lang).stop:erasing?(lang==='en'?'Stop erasing':'停止擦除'):(lang==='en'?'Stop':'停止');
  button.classList.remove('btn-icon');
  button.setAttribute('aria-label',text);
  if (button.textContent !== text) button.textContent=text;
}
export function shortDiscWords(disc, lang='zh') {
  // an open disc (a burn that stopped partway) is judged by its track's recorded end, as in measurement_disc.py
  const n=disc?.closed===true?disc.sectors:disc?.closed===false?disc.recorded_sectors:null, capacity=disc?.capacity_sectors;
  if(disc?.blank!==false||!Number.isInteger(n)||n<=0||n>(Number.isInteger(capacity)&&capacity>0?capacity*.01:4096))return null;
  const mb=Math.round(n*2048/1048576);
  if(disc.rewritable)return lang==='en'?`This disc has only the beginning recorded (${n} sectors, about ${mb} MB). Burning probably stopped partway; it cannot be used for measurement. Erase this rewritable disc and burn again.`
    :`这张盘只刻了开头一点（${n} 扇区，约 ${mb} MB），多半是刻录中途停了，不能用来测。擦除这张可擦写盘后重新刻。`;
  return lang==='en'?`This disc has only the beginning recorded (${n} sectors, about ${mb} MB). Burning probably stopped partway; it cannot be used for measurement. Replace it with a blank disc and burn again.`
    :`这张盘只刻了开头一点（${n} 扇区，约 ${mb} MB），多半是刻录中途停了，不能用来测。换一张空白盘重新刻。`;
}
export function interruptedBurn(flow, lang='zh', {includeReason=true}={}) {
  const burn=flow.burnCheck, cancelled=flow.cancelledByUser?.phase==='burn';
  if(!cancelled&&!['cancelled','failed','stopped'].includes(burn?.result)&&!flow.burnInterrupted)return null;
  const p=flow.cancelledByUser?.fraction ?? flow.burnP;
  const percent=Number.isFinite(p)?`${Math.round(Math.max(0,Math.min(1,p))*100)}%`:(lang==='en'?'unknown progress':'进度未知');
  const reason=burn?.reason||flow.error||burn?.result;
  const stopped=lang==='en'
    ? (includeReason ? `The burn did not finish: ${reason||'cause unknown'}.` : 'The burn did not finish.')
    : (includeReason ? `刻录没有完成：${reason||'原因未知'}。` : '刻录没有完成。');
  if(flow.detected?.rewritable || flow.rewritable){
    if(cancelled)return lang==='en'?`You stopped the burn at about ${percent}. This recording cannot be measured; erase this rewritable disc before burning again.`
      :`你在刻录时点了停止。刻到约 ${percent} 停下，这次刻录不能拿来测。擦除这张可擦写盘后重新刻。`;
    return lang==='en'?`${stopped} Erase this rewritable disc before burning again.`
      :`${stopped}擦除这张可擦写盘后重新刻。`;
  }
  if(cancelled)return lang==='en'?`You stopped the burn. It stopped at about ${percent}. This disc is unusable: it cannot be burned again or measured. Start again with a blank disc from the same batch.`
    :`你在刻录时点了停止。刻到约 ${percent} 停下，这张盘已经作废，不能再刻也测不了。换一张同批的空白盘，重新开始。`;
  return lang==='en'?`${stopped} Replace it with a blank disc from the same batch and burn again.`
    :`${stopped}换一张同批的空白盘重新刻。`;
}
