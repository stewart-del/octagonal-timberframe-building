// TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
'use strict';
// Run against dist with gzip for HTML, JS and SVG. PREVIEW_URL can also
// target an unchanged reference build (set REFERENCE=1 to record its jumps).
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const url=process.env.PREVIEW_URL||'http://127.0.0.1:8844/';
const trials=Number(process.env.SAMPLES||3);
const summary=values=>{
 const a=values.slice().sort((x,y)=>x-y);
 return [0.5,0.95,1].map(p=>+a[Math.ceil(a.length*p)-1].toFixed(2));
};
async function sample(browser,mobile,trial){
 const context=await browser.newContext({viewport:mobile?{width:390,height:844}:{width:1440,height:970},
  deviceScaleFactor:mobile?2:1,isMobile:mobile,hasTouch:mobile});
 try{
  const page=await context.newPage(),errors=[];
  page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
  await page.addInitScript(()=>{
   window.metrics={frames:[],long:[]};
   for(const type of ['largest-contentful-paint','paint','longtask']){
    new PerformanceObserver(list=>{
     for(const e of list.getEntries()){
      if(e.entryType==='largest-contentful-paint'){metrics.lcp=e.startTime;metrics.tag=e.element?.tagName;}
      if(e.name==='first-contentful-paint')metrics.fcp=e.startTime;
      if(e.entryType==='longtask')metrics.long.push(e.duration);
     }
    }).observe({type,buffered:true});
   }
   const request=window.requestAnimationFrame.bind(window);
   window.requestAnimationFrame=fn=>fn.name!=='render'?request(fn):request(t=>{
    const at=performance.now();fn(t);metrics.frames.push(performance.now()-at);
   });
  });
  if(process.env.THROTTLE){
   const cdp=await context.newCDPSession(page);
   await cdp.send('Network.enable');
   await cdp.send('Network.setCacheDisabled',{cacheDisabled:true});
   await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:mobile?145:40,
    downloadThroughput:(mobile?1.6:10)*125000,uploadThroughput:750000});
   await cdp.send('Emulation.setCPUThrottlingRate',{rate:mobile?4:1});
  }
  await page.goto(url,{waitUntil:'commit'});
  await page.waitForFunction(()=>metrics.lcp&&metrics.tag==='IMG'||!!window.octagonViewer);
  const paint=await page.evaluate(()=>({fcp:metrics.fcp,lcp:metrics.lcp,tag:metrics.tag,
   header:document.querySelector('header').offsetHeight,overflow:document.documentElement.scrollWidth-innerWidth}));
  console.log(JSON.stringify({mobile,trial,...paint}));
  assert(paint.overflow<=1);
  if(process.env.PAINT_ONLY)return;
  await page.waitForFunction(()=>window.octagonViewer&&performance.getEntriesByName('octagon-first-drawing').length,null,{timeout:120000});
  await page.waitForTimeout(350);
  const scene=await page.evaluate(()=>{
   const v=octagonViewer,gl=document.querySelector('#scene').getContext('webgl');
   return {timing:performance.getEntriesByName('octagon-first-drawing')[0].startTime,
    long:metrics.long,first:metrics.frames,stats:v.renderStats(),
    viewport:[gl.drawingBufferWidth,gl.drawingBufferHeight],header:document.querySelector('header').offsetHeight,
    overflow:document.documentElement.scrollWidth-innerWidth,
    porch:v.schematicParts.filter(p=>p.wrapPorch&&v.isShown(p)).length};
  });
  console.log(JSON.stringify({mobile,trial,scene}));
  assert(scene.porch>0&&scene.overflow<=1);
  assert.equal(scene.header,paint.header);
  const capture=async label=>{
   const data=await page.screenshot({...(process.env.QA_OUTPUT?{path:process.env.QA_OUTPUT+'-'+(mobile?'mobile':'desktop')+'-'+label+'.png'}:{})});
   return require('node:crypto').createHash('sha256').update(data).digest('hex');
  };
  await capture('initial');
  for(const porch of [true,false,true]){
   if(!porch||await page.getAttribute('#porchSwitch','aria-checked')==='false'){
    await page.click('#porchSwitch');
    await page.waitForTimeout(250);
   }
   assert.equal(await page.getAttribute('#porchSwitch','aria-checked'),String(porch));
   const result=await page.evaluate(async()=>{
    const scene=document.querySelector('#scene'),v=octagonViewer;
    const next=()=>new Promise(requestAnimationFrame);
    const frames=[],before=v.renderStats();
    metrics.frames=[];
    let last=await next();
    for(let i=0;i<64;i++){
     scene.dispatchEvent(new WheelEvent('wheel',{deltaY:i%2?12:-12,cancelable:true}));
     const now=await next();frames.push(now-last);last=now;
    }
    return {frames:frames.slice(4),cpu:metrics.frames.slice(4),before,after:v.renderStats(),
     glError:scene.getContext('webgl').getError()};
   });
   const moving=await capture(porch?'moving':'off-moving');
   await page.waitForTimeout(920);
   const settled=await capture(porch?'settled':'off-settled');
   const {before,after}=result;
   console.log(JSON.stringify({mobile,porch,interval:summary(result.frames),render:summary(result.cpu),
    changed:moving!==settled,vertices:after.batch.visibleVertices,draws:after.batch.drawCalls-before.batch.drawCalls}));
   assert.equal(result.glError,0);
   assert.equal(after.batch.stateUpdates,before.batch.stateUpdates);
   assert.equal(after.batch.stateUploads,before.batch.stateUploads);
   assert(result.cpu.length>=58);
   if(!process.env.REFERENCE)assert.equal(moving,settled,'Camera stop changed the picture');
  }
  const box=await page.locator('#scene').boundingBox();
  await page.mouse.move(box.x+box.width*.4,box.y+box.height*.6);
  await page.mouse.down();
  await page.mouse.move(box.x+box.width*.65,box.y+box.height*.45,{steps:35});
  await page.mouse.up();
  const turned=await capture('orbit');
  await page.waitForTimeout(920);
  const final=await capture('rest');
  if(!process.env.REFERENCE)assert.equal(turned,final,'Orbit stop changed the picture');
  assert.deepEqual(errors,[]);
 }finally{await context.close();}
}
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH});
 try{
  for(const mobile of [false,true])for(let i=1;i<=trials;i++)await sample(browser,mobile,i);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
// TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
