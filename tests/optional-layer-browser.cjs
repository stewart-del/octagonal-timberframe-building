// TIMESTAMP START 2026-11-10T13:28:50+00:00 | REVISION R000001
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

  result.startup=await page.evaluate(()=>({ms:performance.now(),stats:octagonViewer.renderStats(),pieces:octagonViewer.parts.length+octagonViewer.schematicParts.length}));
  assert(!requests.some(x=>/layer-fasteners|layer-roofing|assembly-steps/.test(x)),'Optional meshes and ordered schedule stay out of startup');
  assert.equal(await page.locator('#layerFasteners').isChecked(),false);assert.equal(await page.locator('#layerRoofPieces').isChecked(),false);
  assert.equal(await page.evaluate(()=>octagonViewer.optionalLayers.members.fasteners.filter(octagonViewer.isShown).length),0);
  await page.screenshot({path:'/workspace/scratch/octagonal-default.png'});
  await page.selectOption('#motionMode','ordered-diagram');await page.waitForFunction(()=>!document.getElementById('explode').disabled,null,{timeout:60000});
  await page.evaluate(()=>octagonViewer.setMotion('ordered-diagram',.25));
// TIMESTAMP START 2026-11-10T14:26:19+00:00 | REVISION R000007
  // Navigation settles to its full-detail drawing once, then must stop.
  await page.waitForTimeout(1200);const idle=await page.evaluate(()=>octagonViewer.renderStats().batch.drawCalls);await page.waitForTimeout(300);assert.equal(await page.evaluate(()=>octagonViewer.renderStats().batch.drawCalls),idle,'Ordered view stops rendering after detail refinement');
// TIMESTAMP END 2026-11-10T14:26:19+00:00 | REVISION R000007
  const before=await page.evaluate(()=>Object.fromEntries(['fasteners','roofing'].map(name=>{const p=octagonViewer.optionalLayers.members[name].find(p=>octagonViewer.offset(p).some(x=>x!==0))||octagonViewer.optionalLayers.members[name][0];return [name,{id:p.id,center:p.center,offset:octagonViewer.offset(p)}];})));
  await page.check('#layerRoofPieces');await page.waitForFunction(()=>octagonViewer.optionalLayers.ready.roofing,null,{timeout:120000});
  assert(!requests.some(x=>/layer-fasteners/.test(x)),'Roofing never loads hardware');
  await page.check('#layerFasteners');await page.waitForFunction(()=>octagonViewer.optionalLayers.ready.fasteners,null,{timeout:120000});
  for(const [name,expected]of Object.entries(before)){
   const after=await page.evaluate(({name,id})=>{const p=octagonViewer.optionalLayers.members[name].find(p=>p.id===id);return {id:p.id,center:p.center,offset:octagonViewer.offset(p)};},{name,id:expected.id});assert.deepEqual(after,expected,'Deferred layer joins at the current motion position');
  }
  console.log('Layer positions preserved');
  result.loaded=await page.evaluate(()=>({stats:octagonViewer.renderStats(),layers:Object.fromEntries(Object.entries(octagonViewer.optionalLayers.members).map(([name,parts])=>[name,parts.length]))}));
  console.log(JSON.stringify({startup:result.startup,loaded:result.loaded,errors:result.errors}));
  for(const id of ['layerFasteners','layerRoofPieces']){await page.uncheck('#'+id);await page.check('#'+id);}
  for(const name of ['fasteners','roofing'])assert.equal(requests.filter(x=>new RegExp('layer-'+name+'\\.[^/]+pack').test(x)).length,1,'Each layer is downloaded once');
  await page.evaluate(()=>octagonViewer.setMotion('sphere',0));
  await page.click('#presetSkeleton');assert.equal(await page.locator('#layerFasteners').isChecked(),true);
  await page.uncheck('#layerFasteners');await page.uncheck('#layerRoofPieces');await page.click('#presetComplete');
  assert.equal(await page.locator('#layerFasteners').isChecked(),false);assert.equal(await page.locator('#layerRoofPieces').isChecked(),false);
  await page.selectOption('#motionMode','frame-assembly');await page.waitForFunction(()=>!document.getElementById('explode').disabled,null,{timeout:120000});
  await page.click('#disassemblyNext');
  await page.evaluate(()=>octagonViewer.setMotion('sphere',0));
// TIMESTAMP START 2026-11-10T16:40:40+00:00 | REVISION R000009
  await page.click('#viewTab');
  await page.locator('[data-focus-key="select:P0"]').evaluate(el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;});
// TIMESTAMP END 2026-11-10T16:40:40+00:00 | REVISION R000009
  await page.click('[data-focus-key="select:P0"]');assert((await page.locator('#selection').innerText()).includes('P0'));
  const mobile=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});mobile.on('pageerror',e=>result.errors.push(e.message));
  await mobile.goto(origin);await mobile.waitForFunction(()=>window.octagonViewer,null,{timeout:120000});
// TIMESTAMP START 2026-11-10T16:40:40+00:00 | REVISION R000009
  await mobile.click('#toggleControls');
// TIMESTAMP END 2026-11-10T16:40:40+00:00 | REVISION R000009

  assert(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await mobile.locator('#layerRoofPieces').check();await mobile.waitForFunction(()=>octagonViewer.optionalLayers.ready.roofing,null,{timeout:120000});
  await mobile.screenshot({path:'/workspace/scratch/octagonal-mobile.png',fullPage:true});
  assert.deepEqual(result.errors,[]);fs.writeFileSync('/workspace/scratch/octagonal-browser-results.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
// TIMESTAMP END 2026-11-10T13:28:50+00:00 | REVISION R000001
