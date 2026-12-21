import {loadModule} from "./kit/load-module.mjs";
import {explain, showNotice} from './kit/errors.mjs';
// Operate: inspect a saved burn. Opening this page never sends a drive command.
import { checkBurn, confirmBurn } from './burn-preflight.js';
import { afterBurn, troubleChecks, cdPhoto } from './guidance.mjs';
import { burnChecklist } from './checkburn.js';
import { colourShootGuide, mountColourShootStyles } from './design/colour-shoot-guide.mjs';
import { hasCapability } from './handshake.mjs';
import { layDesk } from './design/editor-desk.mjs';
import { drawFinishedDisc } from './design/finished-disc.mjs';
import { SCENE_IN } from './scene-time.mjs';

const [{worksFor}, {afterChecks, leave: leaveBurn, start: startBurn}] = await Promise.all([
  loadModule('./pastworks/works.mjs', import.meta.url, {quiet: true}),
  loadModule('./burn.js', import.meta.url, {quiet: true}),
]);

export function closedFromReport(report) {
  const disc = report?.disc_state?.disc;
  return disc?.disc_status === 'complete' && disc.last_session_state === 3 ? true
    : disc && (disc.disc_status === 'incomplete' || disc.last_session_state != null && disc.last_session_state !== 3) ? false : null;
}
export function reviewTask(record) {
  return {burnResult:record.report ?? {result:record.result,selected_speed_x:record.speed,
    actual_speed_x:record.actual_speed_x, verification:record.verification},
    closed:closedFromReport(record.report), observation:record.observation};
}
const choices = {
  correct:['看到了，位置对','Visible and aligned'], invisible:['看不见','No picture'],
  distorted:['歪了或扭了','Skewed or twisted'], gaps:['断开或缺块','Gaps or missing pieces'],
};
let api, client, data, page, life, thumbURL, checkPanel, colourSetup, saving=false;
let picture=null, noPicture=false, turn=0, sweeping=0;       // the disc on the desk: its picture, and where the light is
const root = document.documentElement;
const L = (zh,en) => api.lang() === 'en' ? en : zh;
const words = pair => pair[api.lang() === 'en' ? 'en' : 'zh'];
const el = (tag,cls,text) => {const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;};
const button = (zh,en,run) => {
  const b=el('button','',L(zh,en));b.type='button';
  b.onclick=async()=>{if(b.disabled)return;b.disabled=true;b.setAttribute('aria-busy','true');
    try{await run(b);}finally{b.disabled=false;b.removeAttribute('aria-busy');}};
  return b;
};
function message(text) { const p=page.querySelector('.ab-message');showNotice(p,text,api.lang());p.hidden=!text; }
async function attempt(run) {try {await run();}catch(e){message(explain(e,api.lang()));}}
function basePath() {return `/api/works/${encodeURIComponent(data.work_id)}/after-burn`;}

export async function fromBurn(homeApi,context) {
  const c=await worksFor(homeApi), list=await c.list();
  const path=String(context.iso.path).replaceAll('\\','/');
  const matches=list.flatMap(work=>(work.discs??[]).filter(r=>r.type==='burn' && (String(r.iso_path).replaceAll('\\','/')===path || String(r.iso_path).replaceAll('\\','/').endsWith('/'+path))).map(record=>({work,record})));
  const jobId=context.iso.burnResult?.job;
  const found=(jobId && matches.find(x=>x.record.job_id===jobId)) || matches.sort((a,b)=>Date.parse(b.record.time)-Date.parse(a.record.time))[0];
  if (!found) throw Object.assign(Error(homeApi.lang()==='en'?'Burn record missing. Keep the log and save the work before leaving.':'找不到刻录记录。请保留日志，保存作品再离开。'),{code:'burn_record_missing'});
  // Load before stepping aside so an I/O error leaves the existing result accessible.
  await c.afterBurn(found.work.id,found.record.burn_id);
  const setup=context.iso.grating_view?{grating:context.iso.grating_view}:context.iso.colourGuide??null;
  leaveBurn();await open(homeApi,found.work.id,found.record.burn_id,setup);
  if(data?.record.result==='completed')sweep();      // straight from the drive: the light passes over the new disc once
}
// The disc and the wood under it. The disc keeps its place whatever the note beside it shows.
function paintDisc() {
  const hero=page?.querySelector('.ab-hero'), canvas=hero?.querySelector('.ab-face');
  if(!life||!canvas)return;
  const box=canvas.getBoundingClientRect(), side=Math.min(box.width,box.height);
  if(!(side>0))return;
  const dpr=devicePixelRatio||1, s=side/137, w=box.width, h=box.height;      // 120 mm and its whole shadow
  if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);}
  drawFinishedDisc(canvas.getContext('2d'),{w,h,cx:w/2,cy:h/2,s,dpr},{image:picture,media:data.media,turn,dark:root.dataset.theme==='dark'});
  const desk=page.querySelector('.ab-desk'), cx=box.left+w/2, cy=box.top+h/2;
  layDesk(desk,{s,cx,cy});desk.style.setProperty('--lit',`${cx}px ${cy}px`);
}
// The work's name goes between the mark with its version and the tools, wherever the language puts them (as design.js).
function placeTitle() {
  const tools=document.querySelector('header.top .tools');if(!life||!tools)return;
  const end=Math.max(...['back','wordmark','wm-ver'].map(id=>document.getElementById(id)?.getBoundingClientRect().right??0));
  const width=root.clientWidth, style=page.style;
  style.setProperty('--ab-title-left',`${Math.ceil(end)+20}px`);
  style.setProperty('--ab-title-right',`${width-Math.floor(tools.getBoundingClientRect().left)+12}px`);
}
function sweep() {
  cancelAnimationFrame(sweeping);
  if(api.reduce||root.dataset.motion==='off'||matchMedia('(prefers-reduced-motion: reduce)').matches){turn=0;paintDisc();return;}
  const from=performance.now(), signal=life.signal;
  const step=now=>{
    if(signal.aborted)return;
    const t=Math.min(1,(now-from)/SCENE_IN), left=(1-t)**3;
    turn=-1.5*left;paintDisc();
    if(t<1)sweeping=requestAnimationFrame(step);
  };
  step(from);
}
export async function open(homeApi,id,burnId=null,setup=undefined) {
  api=homeApi;client=await worksFor(api);
  const nextData=await client.afterBurn(id,burnId);
  leave();data=nextData;
  if(setup===undefined && nextData.record.iso_path && hasCapability('grating-preview')){
    const isoPath=String(nextData.record.iso_path).replaceAll('\\','/');
    const iso=await api.backend.request(`/api/iso?path=${encodeURIComponent(isoPath)}`).catch(()=>null);
    if(iso?.grating_view)setup={grating:iso.grating_view};
  }
  // Older archived reports may only have the general colour guide.
  colourSetup=setup===undefined&&data.media==='dvd'?{}:setup;
  if(colourSetup)mountColourShootStyles();
  if(!page){
    for(const file of ['burn.css','afterburn.css','checkburn.css']) {const link=el('link');link.rel='stylesheet';link.href=new URL(file,import.meta.url);document.head.append(link);}
    page=el('main','burn-page after-burn');page.hidden=true;document.body.append(page);
  }
  root.dataset.mode='afterburn';page.hidden=false;life=new AbortController();
  const signal=life.signal;
  checkPanel=burnChecklist(api,id,data.record.burn_id,signal);
  api.$('back').hidden=false;
  api.$('back').addEventListener('click',e=>{e.preventDefault();e.stopImmediatePropagation();leave();api.toLobby?.();},{capture:true,signal});
  api.$('next').addEventListener('click',e=>{e.preventDefault();e.stopImmediatePropagation();if(!saving){leave();api.toLobby?.();}},{capture:true,signal});
  addEventListener('dp-lang',render,{signal});
  picture=null;noPicture=false;turn=0;render();
  const watch=new ResizeObserver(()=>{placeTitle();paintDisc();}), theme=new MutationObserver(paintDisc);
  for(const node of [page,...['back','wordmark','wm-ver'].map(id=>document.getElementById(id))])if(node)watch.observe(node);
  // the mark slides past Back on the way in, which changes no size
  Promise.allSettled((document.getElementById('wordmark')?.getAnimations()??[]).map(a=>a.finished)).then(()=>{if(!signal.aborted)placeTitle();});
  theme.observe(root,{attributes:true,attributeFilter:['data-theme']});
  signal.addEventListener('abort',()=>{watch.disconnect();theme.disconnect();cancelAnimationFrame(sweeping);},{once:true});
  // A missing legacy snapshot is stated explicitly, never replaced with today's design.
  try {
    if(data.record.preview_available===false)throw Error('no source design');
    const blob=await client.burnThumb(id,data.record.burn_id);
    if(signal.aborted)return;
    thumbURL=URL.createObjectURL(blob);const img=page.querySelector('.ab-disc');img.src=thumbURL;img.hidden=false;
    const face=new Image();face.src=thumbURL;await face.decode();
    if(signal.aborted)return;
    picture=face;paintDisc();
  } catch {if(!signal.aborted){noPicture=true;render();}}
}
export function leave() {
  life?.abort();life=null;if(page){page.hidden=true;page.replaceChildren();}
  if(thumbURL)URL.revokeObjectURL(thumbURL);thumbURL=null;
  if(root.dataset.mode==='afterburn')root.dataset.mode='';
}
function render() {
  if(!life)return;
  const r=data.record, choice=r.observation?.choice;
  const guideOpen=page.querySelector('.colour-shoot-guide')?.open;
  page.replaceChildren();
  const desk=el('div','ab-desk'), title=el('div','ab-title'), done=r.result==='completed';
  desk.setAttribute('aria-hidden','true');
  title.append(el('b','',done?L('刻好了','Burned'):L('刻录没有完成','Burn not finished')),el('span','',data.name));
  const layout=el('div','burn-layout'), hero=el('section','ab-hero'), img=el('img','ab-disc'), face=el('canvas','ab-face');
  face.setAttribute('aria-hidden','true');
  img.alt=L('本次刻录保存的设计预览','Design preview saved with this burn');img.hidden=!thumbURL;if(thumbURL)img.src=thumbURL;
  hero.append(face,img);
  if(noPicture)hero.append(el('p','ab-preview-note',L('没有刻录预览。可从作品库打开当前设计。','No burn preview. Open the current design in the library.')));
  const sheet=el('section','burn-panel ab-sheet');
  sheet.append(el('h1','',L('结果怎么样？','How did it look?')));
  if(colourSetup)sheet.insertAdjacentHTML('beforeend',colourShootGuide(colourSetup,api.lang(),guideOpen));
  const group=el('div','ab-choices');group.setAttribute('role','group');group.setAttribute('aria-label',L('记录实物结果','Record what you saw'));
  for(const [key,pair] of Object.entries(choices)) {
    const b=button(...pair,()=>observe(key));b.dataset.choice=key;b.setAttribute('aria-pressed',String(choice===key));b.disabled=saving;group.append(b);
  }
  sheet.append(group,el('p','ab-message',''));
  const branch=el('section','ab-branch');branch.setAttribute('aria-live','polite');
  if(choice==='correct')branch.append(el('h2','',L('已存进作品库','Saved in the library')),el('p','',L('同批盘可以复用这次测量。','Reuse this measurement for the same batch.')));
  if(choice==='invisible'){
    branch.append(el('h2','',L('先看光照，再看报告','Check the light, then the report')),el('p','',words(afterBurn[0])),
      button('看怎么打光','See how to light the disc',async b=>(await loadModule('./guide.js', import.meta.url)).openTrouble(b)));
  }
  if(choice==='distorted'){
    branch.append(el('h2','',L('先核对这条路径','Check this path first')),el('p','',words(troubleChecks[2].body)));
    const geo=r.geo_run;
    branch.append(button('回到这次测量看覆盖和检查','Review this measurement and its coverage',()=>attempt(measurement)));
    if(data.media==='dvd'&&geo&&hasCapability('photo-burn-recovery'))branch.append(
      el('p','',L('转动原检查盘重拍，不用重刻。新结果会替换旧结果，至少两张一致才采用。','Turn the same check disc and retake. No new burn needed. New results replace the old ones once at least two agree.')),
      button('重拍检查盘的照片','Retake the check disc photos',()=>attempt(async()=>{
        const current=data, cal=await loadModule('./calibrate.js', import.meta.url), back=()=>open(api,current.work_id,r.burn_id);
        leave();cal.photographSaved(api,{geo,returnTo:back,burnAgain:back});
      })));
    if(data.media==='dvd')branch.append(el('p','',L('DVD 用同批空白盘刻检查盘，拍照校正后重新生成作品。','For DVD, burn a check disc on a blank from this batch. Photograph it, then regenerate the work.')),
      button('生成检查盘并去刻录','Generate a check disc and review burning',()=>attempt(checkDisc)));
    else branch.append(el('p','',words(cdPhoto)),button('拍照检查位置偏移','Check alignment with photos',()=>attempt(async()=>{
      if(!geo)throw Error(L('这次刻录没有关联测量，先从作品库核对。','No measurement is linked to this burn. Check the work first.'));
      const current=data, cal=await loadModule('./calibrate.js', import.meta.url);
      leave();cal.photograph(api,{media:'cd',geo,burnCheck:r.report,returnTo:()=>open(api,current.work_id,r.burn_id)});
    })));
    branch.append(button('打开作品，修正后重新生成','Open the work to regenerate after correction',()=>attempt(edit)),
      el('p','',words(troubleChecks[2].reburn)));
    const last=el('details');last.append(el('summary','',L('前面都没问题，才重新测量','Remeasure only after those checks pass')),
      el('p','',L('保留测量盘。先核对光照、报告、批次和光驱。线条仍扭曲再重测。','Keep the measurement disc. Check lighting, report, batch and drive. Remeasure only if lines still twist.')),
      button('核对后进入标定','Open calibration after checking',()=>attempt(async()=>{const cal=await loadModule('./calibrate.js', import.meta.url);leave();cal.start(api,{returnTo:()=>open(api,data.work_id,r.burn_id)});})));branch.append(last);
  }
  if(choice==='gaps')branch.append(el('h2','',L('查看刻录报告','Review the burn report')),el('p','',words(troubleChecks[1].body)),el('p','',words(afterBurn[2])),
    button('打开作品，换速度重新准备刻录','Open the work to prepare another write speed',()=>attempt(edit)));
  if(choice)sheet.append(branch);
  const troubleshooter=choice==='correct'?null:checkPanel();if(troubleshooter)sheet.append(troubleshooter);
  const report=el('details','ab-report');report.open=['invisible','gaps'].includes(choice);
  report.append(el('summary','',L('刻录报告','Burn report')));
  const checks=el('dl','burn-checks');
  for(const [label,status,text] of afterChecks(reviewTask(r),api.lang()==='en')) {const dd=el('dd','',text);dd.dataset.s=status;checks.append(el('dt','',label),dd);}
  if(r.result!=='completed') {checks.children[1].dataset.s='warn';checks.children[1].textContent=L('写入或检查没有完成。请查看原始报告。','The write or its checks did not complete. Read the original report.');}
  report.append(checks);
  const raw=el('details');raw.append(el('summary','',L('原始报告和文件','Original report and files')),el('pre','burn-data',JSON.stringify(r,null,2)));report.append(raw);sheet.append(report);
  const links=el('div','burn-actions');
  if(r.preview_available)links.append(button('查看本次预览','View this burn’s preview',()=>attempt(preview)));
  links.append(button('打开作品','Open work',()=>attempt(edit)));sheet.append(links);
  layout.append(hero,sheet);page.append(desk,title,layout);paintDisc();
  const arrow=document.createElementNS('http://www.w3.org/2000/svg','svg'), use=document.createElementNS('http://www.w3.org/2000/svg','use');
  arrow.setAttribute('class','icon');use.setAttribute('href','#i-back');arrow.append(use);
  api.$('back').replaceChildren(arrow,L('返回大厅','Back to the lobby'));api.$('next-text').textContent=L('完成，回到大厅','Done: back to the lobby');api.$('next').disabled=saving;api.nextWhy?.('');
}
async function observe(choice) {
  if(saving)return;saving=true;render();
  try {
    data=await client.observeBurn(data.work_id,data.record.burn_id,choice);
    // W13 extension point: a future listener may celebrate a user-confirmed picture. No animation here.
    if(choice==='correct')dispatchEvent(new CustomEvent('dp-after-burn-confirmed',{detail:{workId:data.work_id,burnId:data.record.burn_id}}));
  }catch(e){saving=false;render();message(explain(e,api.lang()));return;}
  saving=false;render();
  if(choice==='correct')sweep();
}
async function edit() {
  const work=await client.get(data.work_id), text=await client.design(data.work_id);
  const design=await loadModule('./design.js', import.meta.url);
  leave();design.start(api,{fly:false,work:{...work,text}});
}
async function preview() {
  if(!thumbURL)throw Error(L('保存的预览还没有读到，请稍后再试。','The saved preview is not loaded yet. Try again shortly.'));
  const image=new Image();image.src=thumbURL;await image.decode();
  const canvas=el('canvas');canvas.width=canvas.height=512;canvas.getContext('2d').drawImage(image,0,0);
  const current=data, previewPage=await loadModule('./preview.js', import.meta.url);
  leave();previewPage.start(api,{media:current.media,reviewSaved:true,project:{name:current.name,render:()=>canvas},
    back:()=>open(api,current.work_id,current.record.burn_id),next:()=>open(api,current.work_id,current.record.burn_id)});
}
async function measurement() {
  const m=await api.backend.request(basePath()+`/measurement?burn=${encodeURIComponent(data.record.burn_id)}`);
  const box=el('section','ab-measurement');box.append(el('h2','',L('这次测量：覆盖和检查','This measurement: coverage and checks')),el('p','burn-data',m.path));
  const chart=await loadModule('./calchart.js', import.meta.url);box.insertAdjacentHTML('beforeend',chart.resultChart(m.measurement,{zh:api.lang()!=='en'}));
  const details=el('details');details.append(el('summary','',L('测量原始检查','Original measurement checks')),el('pre','burn-data',JSON.stringify(m,null,2)));box.append(details);
  page.querySelector('.ab-measurement')?.remove();page.querySelector('.ab-branch').append(box);box.scrollIntoView({block:'nearest'});
}
async function checkDisc() {
  const current=data, r=current.record, geo=r.geo_run;
  if(!geo)throw Error(L('这次刻录没有关联测量，请先核对作品。','No measurement is linked to this burn. Check the work first.'));
  message(L('正在生成检查盘；还不会刻录。','Generating a check disc; no write has started.'));
  const output=`iso/check-${Date.now()}.iso`;
  const made=await api.backend.job({action:'checkdisc',media:'dvd',args:{geo,output}});
  const iso=await api.backend.request(`/api/iso?path=${encodeURIComponent(output)}`);iso.target=true;iso.geo=geo;iso.cleanup=made?.iso_cleanup;
  const drive={id:r.drive,name:r.drive,speeds:[]};
  const request=(speed,erase)=>({action:'burn',drive:drive.id,media:'dvd',
    args:{iso:iso.path,...(speed?{speed}:{}),...(erase?{erase:true}:{})}});
  const ctx={media:'dvd',item:{name:current.name},iso,drive,preflight:true,
    back:()=>open(api,current.work_id,r.burn_id),done:()=>ctx.photograph(),
    async recheck(){
      const seen=await checkBurn(api.backend,request(null,drive.eraseRequired));
      ctx.burnDisc=seen.disc;ctx.burnGate=seen.gate;ctx.discIn=!!seen.disc?.present;
      drive.speeds=seen.speeds_x??[];drive.rewritable=!!seen.disc?.rewritable;
    },
    burn(onProgress,{speed,erase,confirmed}) {
      let jobId, reason, gate;
      (async()=>{try {
        const approved=await confirmBurn(api.backend,request(speed,erase),confirmed,api.lang());
        await api.backend.job(approved,e=>{
          if(e.type==='started')jobId=e.job;
          if(e.type==='error'){reason=e.message;gate=e.burn_gate||gate;}
          if(e.type==='progress')onProgress({progress:e.fraction,elapsed:e.elapsed_s,remaining:e.eta_s});
          if(e.type==='burn_result'){iso.burnResult=e;onProgress({burnResult:e});}   // goes with the photos (burn path)
        });onProgress({status:'success',progress:1});
      }catch(error){if(reason)error.message=reason;if(gate)error.burnGate=gate;
        onProgress({status:'failed',errorInfo:error,started:!!jobId});}})();
      return {cancel(){if(jobId)api.backend.cancel(jobId);}};
    },
    async photograph(){const cal=await loadModule('./calibrate.js', import.meta.url);leaveBurn();cal.photograph(api,{media:'dvd',geo,burnCheck:iso.burnResult??null,returnTo:()=>open(api,current.work_id,r.burn_id)});},
    async photographSaved(){const cal=await loadModule('./calibrate.js', import.meta.url);leaveBurn();const resume=()=>startBurn(api,ctx);
      cal.photographSaved(api,{geo,returnTo:resume,burnAgain:resume});},
  };
  leave();startBurn(api,ctx);
}
