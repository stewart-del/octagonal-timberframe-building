// TIMESTAMP START 2026-11-10T13:53:58+00:00 | REVISION R000003
'use strict';
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs');
const origin=process.env.PREVIEW_URL||'http://127.0.0.1:8766/';
(async()=>{
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 const result={errors:[]};
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}}),requests=[];
  page.on('pageerror',e=>{result.errors.push(e.message);console.error(e.message);});page.on('request',r=>requests.push(r.url()));
  await page.goto(origin);await page.waitForFunction(()=>window.octagonViewer,null,{timeout:120000});
// TIMESTAMP START 2026-11-10T16:40:40+00:00 | REVISION R000009
  await page.click('#toggleControls');
// TIMESTAMP END 2026-11-10T16:40:40+00:00 | REVISION R000009

  await page.waitForTimeout(200);
  result.startup=await page.evaluate(()=>octagonViewer.renderStats());
  assert(!requests.some(x=>/layer-fasteners|layer-roofing|assembly-steps/.test(x)));
  result.navigation=await page.evaluate(async()=>{
   const scene=document.getElementById('scene'),times=[],before=octagonViewer.renderStats();
   for(let i=0;i<60;i++){const t=performance.now();scene.dispatchEvent(new WheelEvent('wheel',{deltaY:i%2?12:-12,cancelable:true}));await new Promise(requestAnimationFrame);times.push(performance.now()-t);}
   return {times,before,after:octagonViewer.renderStats()};
  });
  fs.writeFileSync('/workspace/scratch/assembly-navigation-progress.json',JSON.stringify(result.navigation));
  console.log('Camera navigation measured');
// TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
  const moving=result.navigation.after.batch,rest=result.navigation.before.batch;
  assert(moving.navigationFrames>rest.navigationFrames,'Camera-only draws were exercised');
  assert.equal(moving.navigationVertices,rest.vertices,'Retain exact faces during navigation');
  assert.equal(moving.visibleEdges,rest.visibleEdges,'Retain feature lines during navigation');
  assert.equal(moving.rebuilds,rest.rebuilds,'Movement never repacks geometry');
// TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
  assert.equal(result.navigation.after.batch.stateUpdates,result.navigation.before.batch.stateUpdates,'Camera frames reuse piece state');
  assert.equal(result.navigation.after.instances.instanceBuilds,result.navigation.before.instances.instanceBuilds,'Camera frames reuse hardware transforms');
  const box=await page.locator('#scene').boundingBox();
  await page.mouse.move(box.x+box.width/2,box.y+box.height/2);await page.mouse.down();await page.mouse.move(box.x+box.width/2+90,box.y+box.height/2+35,{steps:12});await page.mouse.up();
  await page.click('#presetSkeleton');
  result.porch=await page.evaluate(()=>octagonViewer.schematicParts.filter(p=>/^MUD-(RAFTER|ROOF-TIE|HEADER-FRONT)/.test(p.id)).map(p=>({id:p.id,shown:octagonViewer.isShown(p),deferred:p.deferredLayer})));
  assert(result.porch.length>=15);assert(result.porch.every(p=>p.shown&&!p.deferred),'Porch roof frame appears without downloading roofing');
  await page.screenshot({path:'/workspace/scratch/octagonal-skeleton.png'});
  await page.click('#presetComplete');await page.evaluate(()=>octagonViewer.setMotion('assembly',0));
  assert.equal(await page.locator('#explode').isDisabled(),false);
  const initial=await page.evaluate(()=>[...octagonViewer.parts,...octagonViewer.schematicParts].filter(octagonViewer.isShown).length);
  assert(initial<10,'Assembly starts with its fixed anchors');
  await page.click('#disassemblyNext');await page.waitForTimeout(500);
  assert(await page.evaluate(()=>Number(document.getElementById('explode').value)>0));
  await page.click('#assemblyPlay');await page.waitForTimeout(800);await page.click('#assemblyPlay');
  const paused=await page.locator('#explode').inputValue();await page.waitForTimeout(450);assert.equal(await page.locator('#explode').inputValue(),paused);
  await page.evaluate(()=>octagonViewer.setMotion('assembly',1));
  result.complete=await page.evaluate(()=>{
   const all=[...octagonViewer.parts,...octagonViewer.schematicParts],physical=all.filter(p=>OctagonDisplayPresets.included(p,'complete')&&!p.windowReference);
   return {visible:all.filter(octagonViewer.isShown).length,unseated:physical.filter(p=>octagonViewer.offset(p).some(x=>x!==0)).map(p=>p.id),missing:physical.filter(p=>!octagonViewer.motion.shown(p.id,1,'assembly')).map(p=>p.id)};
  });
  assert(result.complete.visible>2000);assert.deepEqual(result.complete.unseated,[]);assert.deepEqual(result.complete.missing,[]);
  await page.evaluate(()=>octagonViewer.setMotion('disassembly',.5));
  const before=await page.evaluate(()=>octagonViewer.optionalLayers.members.roofing.slice(0,12).map(p=>({id:p.id,offset:octagonViewer.offset(p)})));
  await page.check('#layerRoofPieces');await page.waitForFunction(()=>octagonViewer.optionalLayers.ready.roofing,null,{timeout:120000});
  const after=await page.evaluate(()=>octagonViewer.optionalLayers.members.roofing.slice(0,12).map(p=>({id:p.id,offset:octagonViewer.offset(p)})));
  assert.deepEqual(after,before,'Deferred pieces join the current sequence without jumping');
  await page.uncheck('#layerRoofPieces');await page.evaluate(()=>octagonViewer.setMotion('sphere',0));
  assert(!requests.some(x=>/foundation-detail/.test(x)),'Camera and visual motion do not load machining detail');
  const mobile=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});mobile.on('pageerror',e=>result.errors.push(e.message));
  await mobile.goto(origin);await mobile.waitForFunction(()=>window.octagonViewer,null,{timeout:120000});
// TIMESTAMP START 2026-11-10T16:40:40+00:00 | REVISION R000009
  await mobile.click('#toggleControls');
// TIMESTAMP END 2026-11-10T16:40:40+00:00 | REVISION R000009
await mobile.click('#presetSkeleton');
  assert(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await mobile.locator('#scene').scrollIntoViewIfNeeded();
  const mobileBox=await mobile.locator('#scene').boundingBox(),cx=mobileBox.x+mobileBox.width/2,cy=Math.max(60,Math.min(780,mobileBox.y+mobileBox.height/2));
  const touch=await mobile.context().newCDPSession(mobile);
  await touch.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:cx-25,y:cy},{x:cx+25,y:cy}]});
  for(let i=1;i<=6;i++)await touch.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:cx-25-i*4,y:cy},{x:cx+25+i*4,y:cy}]});
  await touch.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  await mobile.selectOption('#motionMode','assembly');await mobile.waitForFunction(()=>!document.getElementById('explode').disabled,null,{timeout:60000});await mobile.click('#disassemblyNext');
  await mobile.waitForTimeout(450);assert(await mobile.evaluate(()=>Number(document.getElementById('explode').value)>0));
  assert.deepEqual(result.errors,[]);fs.writeFileSync('/workspace/scratch/assembly-navigation-results.json',JSON.stringify(result,null,2));
  const times=result.navigation.times.slice().sort((a,b)=>a-b);console.log(JSON.stringify({medianFrameMs:times[30],p95FrameMs:times[57],porchMembers:result.porch.length,complete:result.complete,errors:result.errors}));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
// TIMESTAMP END 2026-11-10T13:53:58+00:00 | REVISION R000003
