import assert from 'node:assert/strict';
import {test} from 'node:test';
import {deflateRawSync} from 'node:zlib';
import {Editor} from '../discprobe/web/home/design/editor-ui.mjs';
import {grid} from '../discprobe/web/home/design/editor-ops.mjs';
import {MAX_SELECTIONS, MAX_FILLS, recoverWorkFills} from '../discprobe/web/home/design/work-limits.mjs';
import {requestTemplate} from '../discprobe/web/home/design/template-download.mjs';
import {copyWorkName, workNameError} from '../discprobe/web/home/pastworks/work-name.mjs';
import {saveToLibrary} from '../discprobe/web/home/pastworks/save.mjs';
import {photosForRead, addRimClick} from '../discprobe/web/home/photo-limits.mjs';

const mask = id => ({id, name:`Selection ${id}`, bits:'AA==', named:false});
const layer = {id:'picture', name:'Picture'};
const fill = id => ({id, layer:layer.id, material:'dark'});
const rectangle = {tool:'rectangle',a:[-60,-60],b:[60,60]};

function editorFixture() {
  const work = {layers:[layer], selections:[], assignments:[], selected:layer.id, activeMask:null,
    maskGrid:grid(1), materials:[{id:'dark'}]};
  const editor = Object.create(Editor.prototype), past = [], notices = [], invalid = [];
  Object.assign(editor, {
    h:{state:()=>work, lang:()=>'en', checkpoint:()=>past.push(structuredClone(work)),
      changed(){}, error:message=>notices.push(message)},
    options:{fillKind:'material',target:'layer'}, material:'dark',
    rigOpen:()=>true, panels(){}, fillFieldError:key=>invalid.push(key),
  });
  return {work, editor, past, notices, invalid};
}

test('B04 recycles replaced masks, keeps referenced and named masks and retains undo', () => {
  const {work, editor, past, notices} = editorFixture();
  work.selections.push({...mask('saved'),named:true},mask('used'),mask('old'));
  work.assignments.push({selection:'used',material:'dark'});
  work.activeMask='old';
  for (let i=0;i<MAX_SELECTIONS+1;i++) editor.select(rectangle);
  assert.equal(work.selections.length,3);
  assert.deepEqual(past[0].selections.map(m=>m.id),['saved','used','old']);
  assert.equal(past[0].activeMask,'old');
  work.selections=Array.from({length:MAX_SELECTIONS},(_,i)=>({...mask(i),named:true}));
  work.activeMask=1;
  editor.select(rectangle);
  assert.equal(work.activeMask,1);
  assert.match(notices.at(-1),/0 selection slots left.*Delete/);
});

test('B05 caps repeated fills and removing one restores a slot', () => {
  const {work, editor, past, notices} = editorFixture();
  work.assignments=Array.from({length:MAX_FILLS-1},(_,i)=>fill(i));
  editor.fill();
  editor.fill();
  assert.equal(work.assignments.length,MAX_FILLS);
  assert.equal(past.length,1);
  assert.match(notices.at(-1),/0 fill slots left.*delete a fill/);
  editor.click({target:{closest:()=>({dataset:{edAction:'delete-fill',index:'0'}})},
    preventDefault(){},stopPropagation(){}});
  editor.fill();
  assert.equal(work.assignments.length,MAX_FILLS);
});

for (const [id, kind, key, bad, good] of [
  ['B06','effect','y1',151,150], ['B06','effect','y2',-1,0],
  ['B07','pattern','pitch_mm',51,50], ['B08','pattern','angle_deg',361,360],
]) {
  test(`${id} Apply rejects ${key} at ${bad} and accepts ${good}`, () => {
    const {work, editor, invalid, past} = editorFixture();
    Object.assign(editor.options,{fillKind:kind, effect:'flow',y1:0,y2:150,pattern:'dots',
      coordinates:'cartesian',pitch_mm:5,size_mm:.75,angle_deg:-360,[key]:bad});
    editor.fill();
    assert.deepEqual(invalid,[key]);
    assert.equal(past.length,0);
    editor.options[key]=good;
    editor.fill();
    assert.equal(work.assignments[0][kind][key],good);
  });
}

test('B10 validates new and copy names using Unicode code points and C0 rules', async () => {
  const long = '界'.repeat(255)+'😀';
  assert.equal(workNameError(long,'zh'),'');
  assert.match(workNameError(long+'x','en'),/256 characters/);
  assert.match(workNameError('\u0085','en'),/Enter/);
  assert.match(workNameError('valid\u0000name','en'),/control/);
  const copy = copyWorkName(long,' (copy)','en');
  assert.equal(Array.from(copy).length,256);
  assert.match(copy,/ \(copy\)$/);
  let creates=0;
  await assert.rejects(saveToLibrary({client:{create(){creates++;}},plan:{},name:'x'.repeat(257),lang:'en'}),/256 characters/);
  assert.equal(creates,0);
});

const layerIds = new Map([['old',layer.id]]);
test('B12 rejects bad mask grids and masks and keeps valid selections', () => {
  for (const patch of [{width:2401},{height:0},{cell_mm:0},{width:1.5}]) {
    const result=recoverWorkFills({maskGrid:{...grid(1),...patch},selections:[mask('one')]},[layer],layerIds);
    assert.deepEqual(result.importIssues.map(i=>i.kind),['grid','mask']);
    assert.deepEqual(result.selections,[]);
    assert.deepEqual(result.maskGrid,grid());
  }
  const result=recoverWorkFills({maskGrid:grid(1),selections:[
    {...mask('two'),bits:'Ag=='}, {...mask('three'),bits:'AAA='},
    {...mask('four'),bits:'AA'}, {...mask('keep'),named:true},
  ]},[layer],layerIds);
  assert.deepEqual(result.importIssues.map(i=>i.index),[0,1,2]);
  assert.deepEqual(result.selections.map(m=>m.id),['keep']);
});

test('B13 reports missing, double and empty fill targets and remaps valid layers', () => {
  const result=recoverWorkFills({maskGrid:grid(1),selections:[mask('valid')],assignments:[
    {layer:'missing'}, {selection:'missing'}, {layer:'old',selection:'valid'}, {}, null,
    {layer:'old',material:'dark'}, {selection:'valid',material:'dark'},
  ]},[layer],layerIds);
  assert.deepEqual(result.importIssues.map(i=>i.index),[0,1,2,3,4]);
  assert.deepEqual(result.assignments,[{layer:layer.id,material:'dark'},{selection:'valid',material:'dark'}]);
  assert.equal(result.selections.length,1);
});

test('B14 defaults to the newest 100 photos and uses the explicitly picked subset', () => {
  const photos=Array.from({length:103},(_,i)=>({id:i}));
  assert.deepEqual(photosForRead(photos),photos.slice(3));
  assert.deepEqual(photosForRead(photos,new Set([photos[0],photos[102]])),[photos[0],photos[102]]);
  assert.deepEqual(photosForRead(photos,new Set()),[]);
});

test('B16 refreshes the same batch before requesting its template', async () => {
  const item={id:'picked',geo:'old.json',sectors:2295105};
  const calls=[];
  await requestTemplate({item,media:'dvd'},undefined,'en',async(path, options)=>{
    calls.push([path,options?.body && JSON.parse(options.body)]);
    if(path==='/api/catalogue')return Response.json({dvd:[{id:'other',geo:'other.json'},
      {id:'picked',geo:'updated.json',sectors:2295104}]});
    return new Response('zip');
  });
  assert.deepEqual(calls,[['/api/catalogue',undefined],['/api/template',{geo:'updated.json',media:'dvd',sectors:2295104}]]);
});

test('B16 uses the geometry capacity and names the record that still fails', async () => {
  const name=Buffer.from('README.txt'), readme=Buffer.from('DVD · 2295104 sectors · 160 × 160 mm');
  const packed=deflateRawSync(readme), header=Buffer.alloc(30);
  header.writeUInt32LE(0x04034b50); header.writeUInt16LE(8,8);
  header.writeUInt32LE(packed.length,18); header.writeUInt32LE(readme.length,22);
  header.writeUInt16LE(name.length,26);
  const item={id:'picked',name:'Test batch',geo:'geo.json',sectors:2295105};
  const requests=[];
  await assert.rejects(requestTemplate({item,media:'dvd'},undefined,'en',async(path,options)=>{
    if(path==='/api/catalogue')return Response.json({dvd:[item]});
    const payload=JSON.parse(options.body);requests.push(payload);
    if(payload.size===256)return new Response(Buffer.concat([header,name,packed]));
    return Response.json({error:'Template export: sectors exceed this batch capacity'},{status:400});
  }), /Test batch.*2,295,105 sectors.*2,295,104 sectors.*disc library/);
  assert.deepEqual(requests,[{geo:'geo.json',media:'dvd',sectors:2295105},{geo:'geo.json',media:'dvd',size:256}]);
});

test('B17 the 65th rim click is ignored and undo leaves space for a replacement', () => {
  const clicks=[];
  for(let i=0;i<64;i++)assert.equal(addRimClick(clicks,[i,0]),true);
  assert.equal(addRimClick(clicks,[64,0]),false);
  assert.deepEqual(clicks.pop(),[63,0]);
  assert.equal(addRimClick(clicks,[63,1]),true);
  assert.equal(clicks.length,64);
});
