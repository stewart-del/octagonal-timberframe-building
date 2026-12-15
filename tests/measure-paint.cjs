// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
'use strict';
// Run with PREVIEW_URL set to the built viewer. Use a new browser context for
// each sample. The WebGL drawing is timed separately from the browser's LCP.
const assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const url=process.env.PREVIEW_URL||'http://127.0.0.1:8766/';
const samples=Number(process.env.SAMPLES||3);
async function check(browser,width,height,trial){
 const mobile=width<760;
 const context=await browser.newContext({
  viewport:{width,height},deviceScaleFactor:mobile?2:1,isMobile:mobile,hasTouch:mobile
 });
 try{
  const page=await context.newPage(),requests=[],errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  page.on('request',request=>{if(request.url().includes('/assets/'))requests.push(request.url());});
  await page.addInitScript(()=>{
   window.timberMeasurements={};
   for(const type of ['largest-contentful-paint','paint']){
    new PerformanceObserver(list=>{
     for(const entry of list.getEntries()){
      if(entry.entryType==='largest-contentful-paint'){
       window.timberMeasurements.lcp=entry.startTime;
       window.timberMeasurements.largest=entry.element?.tagName;
      }else if(entry.name==='first-contentful-paint')window.timberMeasurements.fcp=entry.startTime;
     }
    }).observe({type,buffered:true});
   }
  });
  const session=await context.newCDPSession(page);
  await session.send('Network.enable');
  await session.send('Network.setCacheDisabled',{cacheDisabled:true});
  await session.send('Network.emulateNetworkConditions',{
   offline:false,latency:mobile?145:40,downloadThroughput:(mobile?1.6:10)*125000,uploadThroughput:750000
  });
  await session.send('Emulation.setCPUThrottlingRate',{rate:mobile?4:1});
  await page.goto(url,{waitUntil:'commit',timeout:90000});
  const preview=page.locator('#firstView img');
  await preview.waitFor({state:'visible',timeout:30000});
  await page.waitForFunction(()=>document.querySelector('#firstView img')?.naturalWidth>0);
  assert(await page.evaluate(()=>!window.octagonViewer),'The initial drawing must precede viewer boot');
  await page.waitForFunction(()=>window.octagonViewer&&performance.getEntriesByName('octagon-first-drawing').length,null,{timeout:180000});
  await page.waitForFunction(()=>window.timberMeasurements.lcp&&window.timberMeasurements.fcp);
  const result=await page.evaluate(()=>({
   ...window.timberMeasurements,
   modelMs:performance.getEntriesByName('octagon-first-drawing')[0].startTime,
   renderer:octagonViewer.renderStats().mode,scrollWidth:document.documentElement.scrollWidth,
   width:innerWidth,transferBytes:performance.getEntriesByType('resource').filter(e=>e.name.includes('/assets/')).reduce((total,e)=>total+e.transferSize,0)
  }));
  assert.equal(await page.locator('#firstView').count(),0);
  assert.equal(await page.locator('#scene').count(),1);
  assert(result.scrollWidth<=result.width);
  assert.equal(requests.length,new Set(requests).size,'An asset was requested more than once');
  assert(!requests.some(name=>/earlier-joint|layer-fasteners|layer-roofing|occupied-detail|receiver-fit|manifold|assembly-steps/.test(name)));
// TIMESTAMP START 2026-12-14T20:07:09-05:00 | REVISION R000001
  assert.equal(requests.filter(name=>name.includes('/frame-preview.')).length,0);
  assert.equal(result.largest,'IMG','The inline drawing is the largest paint');
// TIMESTAMP END 2026-12-14T20:07:09-05:00 | REVISION R000001
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({mobile,trial,...result}));
 }finally{await context.close();}
}
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH,
  args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try{
  for(const [width,height] of [[1440,970],[390,844]])
   for(let i=1;i<=samples;i++)await check(browser,width,height,i);
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
