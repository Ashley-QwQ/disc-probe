// Execute the existing result renderer against a tiny DOM and recorded job events.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const {explain} = require('../discprobe/web/home/kit/errors.mjs');
const {photoCountAdvice} = require('../discprobe/web/home/photowords.mjs');
const home = path.join(__dirname, '../discprobe/web/home');
const source = fs.readFileSync(path.join(home, 'burn.js'), 'utf8')
  .replace(/^import .*;$/mg, '').replace(/^const sfx = await loadModule\(.*$/gm, '')
  .replace(/export /g, '').replace(/import\.meta\.url/g, '"file:///test"');
const node = () => ({textContent:'', dataset:{}, style:{setProperty(){}}, classList:{toggle(){}}, setAttribute(){}, getAttribute(){}, replaceChildren(){}, append(text){this.textContent+=text;}, after(){}, children:[{},{}], lastChild:{},querySelector:q});
const nodes = new Map();
const q = key => { if(!nodes.has(key))nodes.set(key,node());return nodes.get(key); };
q(':scope > details').querySelector = key => q('details ' + key);
const heard = [];
const sfx = {step:i=>heard.push('step'+i), done:()=>heard.push('done'), problem:()=>heard.push('problem'), failure:()=>heard.push('failure')};
let confirmOptions;
const sandbox = vm.createContext({document:{documentElement:node(),createElement:node}, console, q, node, assert, afterBurn:[], sfx, heard,matchMedia:()=>({matches:false}),
  explain,photoCountAdvice,showNotice:(el,value)=>{el.textContent=typeof value==='string'?value:[value.text,value.next].join(' ');},
  nextConfirm:(button,options)=>{confirmOptions=options;},getConfirmation:()=>confirmOptions});
const batches=fs.readFileSync(path.join(home,'batches.mjs'),'utf8').replace(/export /g,'');
const preflight=batches+fs.readFileSync(path.join(home,'burn-preflight.js'),'utf8').replace(/^import .*;$/mg,'').replace(/export /g,'');
vm.runInContext(preflight,sandbox);
vm.runInContext(fs.readFileSync(path.join(home,'burn-stop.js'),'utf8').replace(/^import .*;$/mg,'').replace(/export /g,''),sandbox);
vm.runInContext(source, sandbox);
// a refusal the core could not explain carries what failed; the page shows it under the advice
vm.runInContext(String.raw`
  assert.equal(gateText({en:'Could not read the disc state.', zh:'读不到光盘状态。', detail:'running scripts is disabled'}, 'en'),
    'Could not read the disc state.\nReason: running scripts is disabled');
  assert.equal(gateText({en:'Could not read the disc state.', zh:'读不到光盘状态。', detail:'x'}, 'zh'), '读不到光盘状态。\n原因：x');
  assert.equal(gateText({en:'No disc in the drive.', zh:'光驱里没有盘。'}, 'en'), 'No disc in the drive.');
  assert.equal(gateText(null, 'en'), '');
`, sandbox);
vm.runInContext(String.raw`
  api={lang:()=> 'en'};
  ctx={media:'dvd', iso:{path:'p.iso',bytes:32768,sectors:16},drive:{id:'fake',speeds:[4,8,16]}};
  W={q, page:node(), select:node(),progress:node(),miniRing:node(),mini:node(), medium:{querySelector:q},
    agree:node(), consent:{closest:q}, batchConsent:{closest:q,nextElementSibling:node()}};
  fillSpeeds(); assert.equal(speed,8);
  speed=4; fillSpeeds(); assert.equal(speed,4); // explicit choice survives repaint
  speed=undefined;ctx.media='cd';fillSpeeds();assert.equal(speed,4);
  speed=undefined;ctx.media='dvd';ctx.drive.speeds=[4,6,10,16];fillSpeeds();assert.equal(speed,6);
  // issue #54: a DVD check disc says 8× is the suggestion, next to the drive's own (inexact) 8× entry
  const listed=W.select.replaceChildren;W.select.replaceChildren=function(...o){this.opts=o.map(x=>x.textContent);};
  speed=undefined;ctx.drive.speeds=[4,8.01481481481481,16];ctx.iso={...ctx.iso,target:true};fillSpeeds();
  assert.deepEqual(W.select.opts,['4×','8× · 8× suggested for a check disc','16×']);assert.equal(speed,8.01481481481481);
  ctx.iso={...ctx.iso,target:false};fillSpeeds();assert.deepEqual(W.select.opts,['4×','8×','16×']);
  ctx.media='cd';ctx.iso={...ctx.iso,target:true};fillSpeeds();assert.ok(!W.select.opts.some(o=>o.includes('suggested')));
  ctx.media='dvd';ctx.iso={...ctx.iso,target:false};ctx.drive.speeds=[4,8,16];W.select.replaceChildren=listed;speed=undefined;
  task={status:'success',burnResult:{selected_speed_x:8,actual_speed_x:8.01,verification:{status:'completed',ok:94,differing:1,unreadable:1,untested:0,failures:[{lba:772000,radius_mm:39.2}]}}};
  paint();
  // what happened and what to do, in plain words; the numbers wait under Details
  assert.equal(q('.burn-result h2').textContent,'Burn check failed');
  assert.match(q('.burn-result p').textContent,/96 spots were read back and 1 did not match what was written, around 39.2 mm from the centre/);
  assert.doesNotMatch(q('.burn-result p').textContent,/LBA|blocks|reports/);
  assert.equal(task.status,'failed');
  assert.equal(q('[data-a="photo"]').hidden,true);
  assert.equal(q('.burn-numbers').hidden,false);
  assert.equal(q('.burn-numbers summary').textContent,'Details');
  assert.match(q('.burn-numbers p').textContent,/94 blocks ok \/ 1 differing \/ 1 unreadable/);
  assert.match(q('.burn-numbers p').textContent,/LBA 772000/);
  assert.match(q('.burn-numbers p').textContent,/39.20 mm/);
  assert.match(q('.burn-numbers p').textContent,/reports: 8×/);
  // incription, 2026-11-28: two spots unreadable near 50 mm, nothing wrong
  task={status:'success',burnResult:{selected_speed_x:6,actual_speed_x:6,verification:{status:'completed',sampled_blocks:96,ok:94,differing:0,unreadable:2,untested:0,
    failures:[{lba:1611888,radius_mm:50.34},{lba:1635584,radius_mm:50.62}]}}};
  paint();
  assert.match(q('.burn-result p').textContent,/96 spots were read back and 2 could not be read, around 50.3–50.6 mm from the centre\. Everything that was read matched/);
  assert.match(q('.burn-result p').textContent,/Read this disc again first: if those spots read now, carry on/);
  task.burnResult={selected_speed_x:6,actual_speed_x:6,verification:{status:'completed',sampled_blocks:96,ok:96,differing:0,unreadable:0,untested:0,failures:[]}};task.status='success';
  paint();
  assert.equal(q('.burn-numbers').hidden,true);
  task={status:'success',burnResult:{selected_speed_x:8,actual_speed_x:8.01,verification:{status:'completed',ok:94,differing:1,unreadable:1,untested:0,failures:[{lba:772000,radius_mm:39.2}]}}};
  paint();
  // IMAPI's speeds on a real GH70N (2026-11-11) read as people say them
  assert.deepEqual([4.00740740740741,8.01481481481481,16.0296296296296].map(X),['4×','8×','16×']);
  api.lang=()=> 'zh'; paint();
  assert.match(q('.burn-result p').textContent,/刻完抽查了 96 处，有 1 处读回来和写进去的不一样（离圆心约 39.2 mm）/);
  task.status='success';task.burnResult.verification={status:'skipped'}; paint();
  assert.match(q('.burn-result p').textContent,/已跳过回读/);
  // after a write: written, closed, read back and picture are four separate answers
  const rows=(job,en)=>afterChecks(job,en).map(([label,s])=>label+':'+s).join(' ');
  const clean={status:'success',closed:true,burnResult:{selected_speed_x:8,actual_speed_x:8,verification:{status:'completed',ok:96,differing:0,unreadable:0,untested:0,failures:[]}}};
  assert.equal(rows(clean,true),'Written:good Closed:good Read back:good Picture:unknown');
  assert.equal(rows({...clean,closed:false},true),'Written:good Closed:warn Read back:good Picture:unknown');
  assert.equal(rows({...clean,closed:null},false),'写入:good 关盘:unknown 回读:good 图案:unknown');
  const bad={...clean,burnResult:{...clean.burnResult,verification:{status:'completed',ok:70,differing:0,unreadable:26,untested:0,failures:[]}}};
  assert.equal(rows(bad,true),'Written:good Closed:good Read back:warn Picture:unknown');
  assert.equal(rows({...clean,burnResult:{verification:{status:'skipped'}}},true),'Written:good Closed:good Read back:unknown Picture:unknown');
  // never a green picture: the program cannot see it
  assert.ok(!afterChecks(clean,true).some(([l,s])=>l==='Picture'&&s==='good'));
  // a clean sample is not repeated in the paragraph
  task=clean; paint(); assert.equal(q('.burn-result p').textContent,'');
  // what is heard at the end: clean read-back done, a bad sample a problem, nothing written a problem, a lost disc a failure
  heard.length=0;
  chime({status:'success',burnResult:clean.burnResult}); chime({status:'success',burnResult:bad.burnResult});
  chime({status:'success',burnResult:{verification:{status:'skipped'}}}); chime({status:'failed',started:false}); chime({status:'failed',started:true}); chime({status:'cancelled'});
  assert.deepEqual([...heard],['done','problem','done','problem','failure']);
  // The ready step replaces Next with a slider, retaining the checkbox gate.
  api.$=id=>q(id);api.nextWhy=()=>{};visible=true;W.next=node();W.consent.checked=false;
  ctx.discIn=true;ctx.media='dvd';speed=8;task=null;
  paint();assert.equal(getConfirmation().active,true);assert.equal(getConfirmation().disabled,true);
  getConfirmation().done();assert.equal(task,null,'unchecked consent cannot start a write');
  W.consent.checked=true;paint();assert.equal(getConfirmation().disabled,false);
  ctx.preflight=true;ctx.burnDisc={present:true,kind:'DVD-ROM',closed:true};
  ctx.burnGate={code:'finalized',zh:'DVD-ROM 已封盘。请换一张空白盘。'};
  paint();assert.equal(W.next.hidden,true);assert.equal(getConfirmation().active,false);
  assert.match(q('p').textContent,/DVD-ROM 已封盘。请换一张这批的空白盘/);
  ctx.burnDisc={present:true,blank:true,kind:'DVD-R',mid:'NEW'};
  ctx.burnGate={code:'other_batch',zh:'这张盘是 NEW，作品按 OLD 标定。',actual_mid:'NEW',expected_mid:'OLD'};
  paint();assert.match(q('p').textContent,/NEW.*OLD/);
  assert.equal(getConfirmation().disabled,true,'normal burn consent cannot approve a mismatch');
  W.batchConsent.checked=true;paint();assert.equal(getConfirmation().disabled,false);
  task={status:'burning',progress:.25};paint();assert.equal(getConfirmation().active,false);
  task={status:'success',progress:1};paint();assert.equal(getConfirmation().active,false);
  assert.equal(W.next.disabled,false,'normal Next remains available after success');
  // a check disc goes to its photos from every page that can burn one; the disc library used to say so and go back
  { const went=[],kept=ctx;
    leave=()=>went.push('leave');
    ctx={...kept,iso:{...kept.iso,target:true},photograph:()=>went.push('photos'),done:()=>went.push('library')};
    api.lang=()=>'zh';paint();assert.equal(q('next-text').textContent,'下一步：拍照');
    goOn();assert.deepEqual([...went],['photos']);
    went.length=0;ctx={...ctx,photograph:null};paint();
    assert.notEqual(q('next-text').textContent,'下一步：拍照','never offers photos it cannot open');
    goOn();assert.deepEqual([...went],['leave','library']);
    ctx=kept;api.lang=()=>'en'; }
`, sandbox);

// Exercise realBurn's event forwarding using an in-memory EventSource; no HTTP or server.
const design = fs.readFileSync(path.join(home, 'design.js'), 'utf8');
const realBurn = design.slice(design.indexOf('function burnRequest('), design.indexOf('\nfunction leave()', design.indexOf('function realBurn(')));
const listeners = {};
const updates = [];
const requests = [];
const context = vm.createContext({api:{lang:()=>'en',backend:{request:async (url, payload)=>{
  requests.push([url, payload]);
  return url.includes('burn-token')?{token:'fake'}:url.includes('burn-check')?{}:{job:'job1'};
}}},
  fetch:async url=>({ok:true,json:async()=>url.includes('token')?{token:'fake'}:url.includes('burn-speeds')?{blank:true,speeds_x:[8]}:{job:'job1'}}),
  EventSource:class {addEventListener(name,callback){listeners[name]=callback;}close(){}}, updates});
vm.runInContext(preflight + realBurn + '\nrealBurn({media:"dvd",work:{id:"grating-work"}},{path:"grating.iso",grating:true},{id:"fake"},p=>updates.push(p),{speed:8});',context);
async function trayWatchChecks() {
  const calls = [], cancelled = [];
  const page = vm.createContext({document:{hidden:false,documentElement:node()}, AbortController, setTimeout, clearTimeout,
    checkCalls:calls, testApi:{lang:()=> 'en', placeDisc(){}, setTray(){}, backend:{
      job(_request, onEvent){return new Promise(resolve=>calls.push({onEvent, resolve}));},
      async cancel(id){cancelled.push(id);},
    }}});
  vm.runInContext(source + `
    api=testApi;
    visible=true;
    W={consent:{},batchConsent:{}};
    scene={fly:{hide(){}}};
    ctx={drive:{id:'X:'},media:'dvd',burnGate:{code:'no_disc'},async recheck(){}};
    paint=fillSpeeds=words=()=>{};
  `, page);
  const run = code => vm.runInContext(code, page);
  run('document.hidden=true');
  await run('recheckBurn(true)');
  assert.equal(calls.length, 0, 'a check that finishes while hidden starts no watch');
  run('document.hidden=false; swapFlow()');
  assert.equal(calls.length, 1);
  const recheck = run('ctx.recheck=async()=>checkCalls.push("checked"); recheckBurn()');
  calls[0].onEvent({type:'started', job:'late-swap'});
  calls[0].onEvent({type:'started', job:'late-swap'});
  assert.deepEqual(cancelled, ['late-swap']);
  assert.equal(calls.length, 1, 'recheck waits for the watch to release the drive');
  run('document.hidden=true');
  calls[0].resolve();
  await recheck;
  assert.deepEqual(calls.slice(1), ['checked']);
}
// reading the same disc again after its check failed (burner.reread)
const rereadChecks=vm.runInContext(String.raw`(async()=>{
  // a burn the core cannot read again (write did not go through) offers no second read
  api.lang=()=> 'en';Object.assign(ctx,{media:'dvd',iso:{path:'p.iso',bytes:32768,sectors:16},drive:{id:'fake',speeds:[4,8,16]},otherOnly:false});
  task={status:'failed',burnResult:{result:'failed',verification:{status:'completed',sampled_blocks:96,ok:94,differing:0,unreadable:2,untested:0,failures:[]}}};paint();
  assert.equal(q('[data-a="reread"]').hidden,true);
  task={status:'failed',burnResult:{result:'failed',selected_speed_x:6,actual_speed_x:6,rereadable:true,verification:{status:'completed',sampled_blocks:96,ok:94,differing:0,unreadable:2,untested:0,failures:[{lba:1611888,radius_mm:50.34}]}}};paint();
  assert.equal(q('[data-a="reread"]').hidden,false);
  assert.equal(q('[data-a="reread"]').textContent,'Read this disc again');
  // the second read runs the core's reread on this drive and image; a clean one makes the burn count
  const asked=[];
  api.backend={job:async(payload,on)=>{asked.push(payload);on({type:'started',job:'j1'});
    on({type:'burn_result',result:'completed',verified:true,verification:{status:'completed',sampled_blocks:96,ok:96,differing:0,unreadable:0,untested:0,failures:[]}});},cancel(){}};
  await action('reread');
  assert.deepEqual(asked,[{action:'reread',drive:'fake',media:'dvd',args:{iso:'p.iso'}}]);
  assert.equal(task.status,'success');
  assert.equal(ctx.iso.burnResult.result,'completed');
  assert.equal(q('[data-a="reread"]').hidden,true);
  assert.equal(q('.burn-numbers').hidden,true);
  // read again and still unreadable: failed, with this read's places, and it can be read once more
  task={status:'failed',burnResult:{result:'failed',rereadable:true,verification:{status:'completed',sampled_blocks:96,ok:94,differing:0,unreadable:2,untested:0,failures:[{lba:1,radius_mm:50.3}]}}};
  api.backend={job:async(payload,on)=>{on({type:'burn_result',result:'failed',rereadable:true,verification:{status:'completed',sampled_blocks:96,ok:95,differing:0,unreadable:1,untested:0,failures:[{lba:2,radius_mm:51.1}]}});
    throw Object.assign(new Error('exit 1'),{status:422});},cancel(){}};
  await action('reread');
  assert.equal(task.status,'failed');
  assert.match(q('.burn-result p').textContent,/96 spots were read back and 1 could not be read, around 51.1 mm/);
  assert.equal(q('[data-a="reread"]').hidden,false);
})()`, sandbox);
setImmediate(()=>{
  assert.equal(requests.find(([url])=>url === '/api/run')[1].work, 'grating-work');
  const send=(name,data)=>listeners[name]({data:JSON.stringify({job:'job1',...data})});
  send('burn_speed',{selected_speed_x:8,actual_speed_x:8.01});
  send('verify_progress',{fraction:.5});
  send('burn_result',{result:'completed',verification:{status:'completed',ok:95,unreadable:1}});
  send('done',{exit:0});
  assert.equal(updates[0].speedReport.actual_speed_x,8.01);
  assert.equal(updates[1].verifying,true);
  assert.equal(updates.at(-1).status,'failed');
  assert.equal(updates.at(-1).burnResult.verification.unreadable,1);
  Promise.all([rereadChecks, trayWatchChecks()]).then(()=>console.log('Burn page recorded-event and tray watch checks passed'),e=>{console.error(e);process.exit(1);});
});
