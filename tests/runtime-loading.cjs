// TIMESTAMP START 2026-11-04T23:48:03+00:00 | REVISION R000012
// TIMESTAMP START 2026-11-04T23:23:25+00:00 | REVISION R000011
// TIMESTAMP START 2026-11-04T20:33:26+00:00 | REVISION R000023
// TIMESTAMP START 2026-11-04T19:27:13+00:00 | REVISION R000001
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
// TIMESTAMP START 2026-11-04T19:29:44+00:00 | REVISION R000002
const zlib=require('node:zlib');
// TIMESTAMP START 2026-12-12T22:07:47-05:00 | REVISION R000007
const {execFileSync}=require('node:child_process'),os=require('node:os');
const transport=require('../src/runtime-transport.js'),bindings=require('../src/current-cache-bindings.js');
const readJSON=filename=>transport.decode(zlib.gunzipSync(fs.readFileSync(filename)));
const digest=value=>require('node:crypto').createHash('sha256').update(JSON.stringify(value)).digest('hex');
// TIMESTAMP END 2026-12-12T22:07:47-05:00 | REVISION R000007
// TIMESTAMP END 2026-11-04T19:29:44+00:00 | REVISION R000002
const root=path.resolve(__dirname,'..'),dist=path.join(root,'dist');
const html=fs.readFileSync(path.join(dist,'index.html'),'utf8');
const manifest=JSON.parse(html.match(/<script[^>]*id="site-assets"[^>]*>([\s\S]*?)<\/script>/)[1]);
// TIMESTAMP START 2026-12-12T22:07:47-05:00 | REVISION R000007
const loader=html.match(/<script>\s*([\s\S]+?)<\/script>/)[1];
// TIMESTAMP END 2026-12-12T22:07:47-05:00 | REVISION R000007
const bytes=p=>fs.statSync(path.join(dist,p)).size;
assert(Buffer.byteLength(html)<50000,'The page shell stays below 50 kB');
assert(!html.includes('id="model-data"'),'The shell must not embed a second model');
assert.equal((html.match(/<script defer src=/g)||[]).length,1,'The shared runtime loads once');
assert(fs.readFileSync(path.join(dist,'_headers'),'utf8').includes('max-age=31536000, immutable'));
for(const filename of [manifest.common,manifest.study,manifest.runtime,...Object.values(manifest.variants)])assert(fs.existsSync(path.join(dist,filename)));

async function check(search,expected){
 const calls=new Map(),errors=[],status={textContent:''};let failNext=false;
// TIMESTAMP START 2026-12-12T22:07:47-05:00 | REVISION R000007
 const context=vm.createContext({URL,Map,Promise,ArrayBuffer,Float32Array,Float64Array,Uint32Array,Uint8Array,TextDecoder,DataView,setTimeout,ReadableStream,Response,DecompressionStream,Number,Error,console:{error:e=>errors.push(e)},location:{href:'https://model.test/'+search},
  document:{getElementById:id=>id==='site-assets'?{textContent:JSON.stringify(manifest)}:status},fetch:async url=>{
// TIMESTAMP END 2026-12-12T22:07:47-05:00 | REVISION R000007
   const relative=new URL(url).pathname.slice(1);calls.set(relative,(calls.get(relative)||0)+1);
   if(failNext){failNext=false;return new Response(null,{status:503});}
   const data=fs.readFileSync(path.join(dist,relative));
   return new Response(data);
  }});
 vm.runInContext(loader,context);
// TIMESTAMP START 2026-12-12T22:07:47-05:00 | REVISION R000007
 const api=context.OctagonSiteLoader,data=await api.data;
// TIMESTAMP END 2026-12-12T22:07:47-05:00 | REVISION R000007
 assert.deepEqual(Object.keys(data.variants),[expected]);
 assert.deepEqual(Object.keys(data.wallJoinery.variants),[expected]);
 assert.deepEqual(Object.keys(data.disassembly.variants),[expected]);
// TIMESTAMP START 2026-12-12T22:07:47-05:00 | REVISION R000007
 const selected={...data.variants[expected],id:expected};
 assert(bindings.matches(data.wallJoinery.variants[expected],selected,'wall'),'Wall fit must be verified for this exact model');
 assert(!bindings.matches(data.wallJoinery.variants[expected],{...selected,sha256:'mismatch'},'wall'));
// TIMESTAMP END 2026-12-12T22:07:47-05:00 | REVISION R000007
 assert(!calls.has(manifest.study),'Earlier study waits until requested');
// TIMESTAMP START 2026-12-12T22:07:47-05:00 | REVISION R000007
 assert.deepEqual([...calls.keys()].sort(),[manifest.common,manifest.commonMesh,manifest.variants[expected],manifest.meshBuffers[expected]].sort(),'Exactly the selected model and shared pack plus both edge files');
// TIMESTAMP END 2026-12-12T22:07:47-05:00 | REVISION R000007
 const first=api.loadJSON(manifest.common),second=api.loadJSON(manifest.common);
 assert.strictEqual(first,second,'Concurrent readers share the same promise');
 assert.strictEqual(await first,await second,'The JSON is parsed once');
 assert.equal(calls.get(manifest.common),1);
 const lazy=api.loadJSON(manifest.study);assert.strictEqual(lazy,api.loadJSON(manifest.study));await lazy;
 assert.equal(calls.get(manifest.study),1);
// TIMESTAMP START 2026-12-12T22:07:47-05:00 | REVISION R000007
 assert.equal(digest(data.foundation),digest(readJSON(path.join(dist,manifest.common)).foundation));
 const sheets=data.foundation.parts.filter(p=>p.floorRole==='underlayment_sheet');
 assert.equal(sheets.length,28,'The runtime must load every installed cut sheet');
 assert(!data.meshCache.has('FLOOR-SUBFLOOR'),'The obsolete single floor slab must be absent');
 const allIds=Object.keys(data.commonMeshRanges).concat(Object.keys(data.meshRanges));
// TIMESTAMP START 2026-12-13T09:02:25-05:00 | REVISION R000003
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
// TIMESTAMP START 2026-12-13T10:39:25-05:00 | REVISION R000008
 const roof=data.foundation.architecture.parts.filter(p=>p.canopy);
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
 assert.equal(roof.length,613);
 assert.equal(roof.filter(p=>p.kneeBrace).length,61);
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
 assert.equal(data.meshCache.size,(expected==='top-entry'?3231:3223)+roof.length);
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
 assert(![...data.meshCache.keys()].some(k=>/PORCH|VALLEY|^MUD-(POST|ROOF|RAFTER)/.test(k)));
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP END 2026-12-13T10:39:25-05:00 | REVISION R000008
 assert(roof.every(p=>data.meshCache.has(p.id)));
// TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
 const pads=data.foundation.architecture.parts.filter(p=>p.padFor);
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
 assert.equal(new Set(pads.map(p=>p.padFor)).size,56);
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
 assert(pads.every(p=>data.meshCache.has(p.id)));
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
 for(const key of ['WRAP-W-BOARD-01','WRAP-NW-BOARD-25','WRAP-N-TREAD-5-2','WRAP-N-PAD'])
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
  assert(data.meshCache.has(key),'Missing porch mesh '+key);
 assert(!data.foundation.wrapPorch.retired.some(k=>data.meshCache.has(k)),'Retired west stair or pan still present');
// TIMESTAMP END 2026-12-13T09:02:25-05:00 | REVISION R000003
 assert.deepEqual([...data.meshCache.keys()].sort(),allIds.sort());
 assert(data.disassembly.variants[expected].physical_ids.every(id=>data.meshCache.has(id)),'Every routed piece must be covered');
 // Rebuild actual occupied edges, including the high-density crease algorithm.
 // Check all the original probes against a new build independent of the wire format.
 const probes=['P0','K0-A','R0',...sheets.map(p=>p.id)];
 const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'octagon-cache-check-'));
 try{
  const base=path.join(tmp,'current'),input=path.join(tmp,'input.json');
  const preserveZero=(_,v)=>Object.is(v,-0)?JSON.rawJSON('-0'):v;
  fs.writeFileSync(input,JSON.stringify({variants:data.variants,wallJoinery:data.wallJoinery,foundation:data.foundation,onlyIds:probes},preserveZero));
  execFileSync(process.execPath,[path.join(root,'scripts/build_mesh_cache.cjs'),input,base]);
  const ranges=JSON.parse(fs.readFileSync(base+'.json')),raw=fs.readFileSync(base+'.bin');
  for(const id of probes){
   const [start,count]=ranges[id],cached=data.meshCache.get(id);
   assert(count>0&&cached.length===count*2,'Incomplete drawing '+id);
   for(let i=0;i<count;i+=3){
    for(let k=0;k<3;k++)assert.equal(cached[2*i+k],raw.readFloatLE(4*(start+i+k)),id);
    assert.equal(cached[i*2+3],0);assert.equal(cached[i*2+4],1);assert.equal(cached[i*2+5],0);
   }
  }
 }finally{fs.rmSync(tmp,{recursive:true,force:true});}
// TIMESTAMP END 2026-12-12T22:07:47-05:00 | REVISION R000007
 failNext=true;
 const retryURL=manifest.study+'?retry-test';
 await assert.rejects(api.loadJSON(retryURL),/503/);
 await api.loadJSON(retryURL);
 assert.equal(calls.get(manifest.study),3,'A failed request is evicted so a retry can succeed');
 assert.equal(errors.length,0);
// TIMESTAMP START 2026-12-12T22:07:47-05:00 | REVISION R000007
// TIMESTAMP START 2026-12-14T20:07:23-05:00 | REVISION R000002
 return {id:expected,initialBytes:Buffer.byteLength(html)+bytes(manifest.commonMesh)+bytes(manifest.common)+bytes(manifest.runtime)+bytes(manifest.variants[expected])+bytes(manifest.meshBuffers[expected]),parts:data.meshCache.size};
// TIMESTAMP END 2026-12-14T20:07:23-05:00 | REVISION R000002
// TIMESTAMP END 2026-12-12T22:07:47-05:00 | REVISION R000007
}
(async()=>{
 const results=[];
 for(const [search,id] of [['','top-entry'],['?model=baseline','baseline'],['?model=proposed','proposed'],['?model=invalid','top-entry']])results.push(await check(search,id));
 const before=fs.statSync(path.join(root,'index.html')).size;
 for(const result of results)assert(result.initialBytes<before*.5,'Startup payload stays under half of the offline export');
 console.log(JSON.stringify({pass:true,results,checks:'selected data only; concurrent and repeated loads deduplicated; failed loads retry; exact cached drawing edges'}));
})().catch(error=>{console.error(error);process.exitCode=1;});
// TIMESTAMP END 2026-11-04T19:27:13+00:00 | REVISION R000001
// TIMESTAMP END 2026-11-04T20:33:26+00:00 | REVISION R000023

// TIMESTAMP END 2026-11-04T23:23:25+00:00 | REVISION R000011

// TIMESTAMP END 2026-11-04T23:48:03+00:00 | REVISION R000012
