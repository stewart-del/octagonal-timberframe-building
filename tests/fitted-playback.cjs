// TIMESTAMP START 2026-12-12T18:40:29-05:00 | REVISION R000001
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const root=path.resolve(__dirname,'..');
const q=JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,'src/fitted-schedule.json.gz'))));
const parts=q.physical_ids.map(id=>({id}));
const {fittedPlayback}=require('../src/ordered-explode');
for(const frame of [true,false]){
 const seq=fittedPlayback(q,parts,frame);
 const forward=frame?'frame-build':'assembly',reverse=frame?'frame-strip':'disassembly';
 assert.equal(seq.tracks.size,frame?1500:q.physical_ids.length);
 let n=0;
 for(const [key,{index,path:points}] of seq.tracks){
  assert(!seq.shown(key,0,forward)&&seq.shown(key,1,forward));
  assert(seq.shown(key,0,reverse)&&!seq.shown(key,1,reverse));
  assert.deepEqual(seq.offset(key,1,forward),[0,0,0]);
  assert.deepEqual(seq.offset(key,0,reverse),[0,0,0]);
// TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
  const u0=(index+.18)/seq.count;
  if(!frame&&q.progressive_application.includes(key)){
   assert.equal(seq.sheetAt(u0,forward).id,key);
   assert(Math.abs(seq.sheetAt(u0,forward).fraction-.18)<1e-9);
   assert(Math.abs(seq.sheetAt(1-u0,reverse).fraction-.18)<1e-9);
   assert.deepEqual(seq.offset(key,u0,forward),[0,0,0]);
  }else assert(Math.hypot(...seq.offset(key,u0,forward))>.00001,key);
// TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
  for(let i=0;i<=points.length*4;i++){
   const u=(index+i/points.length/4)/seq.count;
   assert.equal(seq.shown(key,u,forward),seq.shown(key,1-u,reverse),key);
   const a=seq.offset(key,u,forward),b=seq.offset(key,1-u,reverse);
   assert(Math.hypot(...a.map((x,j)=>x-b[j]))<1.e-8,key);
   n++;
  }
 }
 for(const mode of [forward,reverse]){
  let p=0;
  for(let i=0;i<seq.count;i++){const next=seq.next(p,1,mode);assert(next>p);assert(Math.abs(seq.next(next,-1,mode)-p)<1e-10);p=next;}
  assert.equal(p,1);
 }
 console.log({frame,steps:seq.count,pieces:seq.tracks.size,poses:n});
}
if(process.argv[2])runUI().catch(err=>{console.error(err);process.exitCode=1});
async function runUI(){
 const {chromium}=require(require.resolve('playwright',{paths:[path.dirname(process.execPath)+'/..',process.cwd()]}));
 if(process.argv[2].startsWith('http://127.0.0.1:'))for(let i=0;i<180;i++){
  if(fs.existsSync(path.join(root,'dist/assets'))&&fs.readdirSync(path.join(root,'dist/assets')).some(x=>x.startsWith('receiver-fit.')))break;
  await new Promise(resolve=>setTimeout(resolve,1000));
 }
 const browser=await chromium.launch({executablePath:process.env.CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,args:['--enable-unsafe-swiftshader','--no-first-run','--disable-dev-shm-usage']});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:970},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>{console.error(String(e),e.stack?.slice(0,490));errors.push(e.message)});
  page.on('console',m=>{if(m.type()==='error')console.error(m.text().slice(0,240))});
  page.on('response',r=>{if(r.status()>=400)console.log('HTTP',r.status(),r.url())});
  await page.goto(process.argv[2],{timeout:120000,waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>window.octagonViewer,null,{timeout:120000});
  const snapshot=async(label)=>{
   const info=await page.evaluate(()=>{
    const v=window.octagonViewer,all=[...v.parts,...v.schematicParts];
    const show=all.filter(p=>v.isShown(p));
    return {variant:v.context.id,mode:document.querySelector('#motionMode').value,status:document.querySelector('#disassemblyStatus').textContent,shown:show.length,hex:show.filter(p=>p.id.startsWith('FLOOR-BAMBOO-HEX-')).length,cork:show.filter(p=>p.id.startsWith('FLOOR-CORK-')).length,renderer:v.renderStats().mode};
   });
   console.log(label,info);
   if(process.argv[3]&&['floor','core','layers','whole','frame'].includes(label))await page.screenshot({path:path.join(process.argv[3],label+'.png')});
   return info;
  };
// TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
  await snapshot('start');
  await page.evaluate(()=>location.hash='floor');
  await page.waitForFunction(()=>!document.querySelector('#floorView').hidden);
  assert.equal((await snapshot('linked floor')).hex,561);
// TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
  if(!await page.locator('#presetFloor').isVisible())await page.locator('#toggleControls').click();
  if(!await page.locator('#presetFloor').isVisible())await page.locator('#viewTab').click();
// TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
  await page.locator('#presetFloor').click();await page.waitForTimeout(600);
  assert.equal((await snapshot('floor')).hex,561);
  await page.selectOption('#floorSection','cork');await page.waitForTimeout(450);
  const layers=await snapshot('layers');assert.equal(layers.cork,8);assert.equal(layers.hex,0);
  const set=async(mode,p)=>page.evaluate(async({mode,p})=>{await window.octagonViewer.setMotion(mode,p);},{mode,p});
// TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
  await page.evaluate(()=>location.hash='frame');
  await page.waitForFunction(()=>document.querySelector('#motionMode').value==='frame-strip'&&!document.querySelector('#assemblyPlay').disabled,null,{timeout:90000});
  await page.waitForTimeout(700);
// TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
  assert.equal((await snapshot('core')).shown,1500);
  await page.locator('#assemblyReverse').click();
  assert.equal((await snapshot('reverse')).shown,1500);
  await set('frame-build',0);assert.equal((await snapshot('empty')).shown,0);
  await page.selectOption('#assemblyChapter',{label:'Cupola roof rafters'});await page.waitForTimeout(600);
  await snapshot('frame');
  await page.selectOption('#assemblySpeed','32');
  await page.locator('#assemblyPlay').click();
  await page.waitForFunction(()=>document.querySelector('#explode').value==='100',null,{timeout:80000});
  assert.equal((await snapshot('built')).shown,1500);
  await page.locator('#assemblyReverse').click();await page.locator('#assemblyPlay').click();
  await page.waitForFunction(()=>document.querySelector('#explode').value==='100',null,{timeout:80000});
  assert.equal((await snapshot('stripped')).shown,0);
// TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
  await page.evaluate(()=>location.hash='building');
  await page.waitForFunction(()=>document.querySelector('#motionMode').value==='disassembly'&&!document.querySelector('#assemblyPlay').disabled);
  const all=await snapshot('whole');assert.equal(all.hex,561);
  const idx=q.installation_events.findIndex(g=>g.kind==='apply');
  await set('assembly',(idx+.45)/q.installation_events.length);
  await page.waitForTimeout(600);
  const partial=await snapshot('partly applied');
  await page.locator('#assemblyReverse').click();
  await page.waitForTimeout(500);
  assert.equal((await snapshot('peeling')).shown,partial.shown);
  await set('assembly',1);
  const loaded=await snapshot('complete');assert.equal(loaded.hex,561);
  await page.selectOption('#assemblySpeed','32');
  await page.locator('#assemblyReverse').click();
  await page.locator('#assemblyPlay').click();
  await page.waitForFunction(()=>document.querySelector('#explode').value==='100',null,{timeout:135000});
  assert.equal((await snapshot('stripped building')).shown,0);
  await page.locator('#assemblyReverse').click();
  await page.locator('#assemblyPlay').click();
  await page.waitForFunction(()=>document.querySelector('#explode').value==='100',null,{timeout:135000});
  assert.equal((await snapshot('built building')).shown,all.shown);
// TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
  await set('disassembly',1);assert.equal((await snapshot('finished')).shown,0);
  await page.locator('#assemblyStepsButton').click();await page.waitForTimeout(800);
  const note=await page.locator('#scheduleNote').innerText();
  console.log(note.substring(0,170));assert(note.replaceAll(',','').includes(String(q.physical_ids.length)));
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
}
// TIMESTAMP END 2026-12-12T18:40:29-05:00 | REVISION R000001
