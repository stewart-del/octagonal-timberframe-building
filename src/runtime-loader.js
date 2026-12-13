// TIMESTAMP START 2026-11-04T23:23:25+00:00 | REVISION R000011
// TIMESTAMP START 2026-11-04T20:33:26+00:00 | REVISION R000023
// TIMESTAMP START 2026-11-04T19:27:13+00:00 | REVISION R000001
(function(root){
'use strict';
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
const pending=new Map(),decodedEdges=new WeakMap(),detailBundles=new Map();
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
// Some hosts already decode .gz responses. Look only at the two magic bytes,
// then replay every peeked byte into the same stream, including split headers.
async function unpack(response){
 if(!response.body?.getReader||!root.ReadableStream){
  const raw=new Uint8Array(await response.arrayBuffer());
  return raw[0]===31&&raw[1]===139?
   new Response(new Response(raw).body.pipeThrough(new DecompressionStream('gzip'))):new Response(raw);
 }
 const reader=response.body.getReader(),prefix=[],magic=[];
 while(magic.length<2){
  const {done,value}=await reader.read();
  if(done)break;
  prefix.push(value);
  for(let n=0;n<value.length&&magic.length<2;n++)magic.push(value[n]);
 }
 const stream=new root.ReadableStream({
  start(controller){for(const chunk of prefix)controller.enqueue(chunk);prefix.length=0;},
  async pull(controller){
   const {done,value}=await reader.read();
   if(done)controller.close();else controller.enqueue(value);
  },
  cancel(reason){return reader.cancel(reason);}
 });
 return new Response(magic[0]===31&&magic[1]===139?stream.pipeThrough(new DecompressionStream('gzip')):stream);
}
function resource(path,type){
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
 const url=new URL(path,root.location.href).href,key=type+':'+url;
 if(!pending.has(key)){
  // TIMESTAMP START 2026-11-04T19:29:44+00:00 | REVISION R000002
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
  const request=fetch(url,{cache:'force-cache',priority:type==='edges'?'low':'auto'}).then(async response=>{
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
   if(!response.ok)throw Error('Could not load model data ('+response.status+')');
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
   if(new URL(url).pathname.endsWith('.gz'))response=await unpack(response);
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
   // TIMESTAMP START 2026-11-08T21:51:47-05:00 | REVISION R000001
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
   if(type==='json'&&new URL(url).pathname.endsWith('.pack.gz')){
    const {decodeAsync,decode}=root.OctagonRuntimeTransport;
    return (decodeAsync||decode)(await response.arrayBuffer());
   }
   if(type==='edges')return root.OctagonRuntimeTransport.decodeEdges(await response.arrayBuffer());
   return type==='json'?response.json():response.arrayBuffer();
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
   // TIMESTAMP END 2026-11-08T21:51:47-05:00 | REVISION R000001
  }).catch(error=>{pending.delete(key);throw error;});
  // TIMESTAMP END 2026-11-04T19:29:44+00:00 | REVISION R000002
  pending.set(key,request);
 }
 return pending.get(key);
}
function showError(error){
 const node=root.document.getElementById('parameterStatus');
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
 if(node)node.textContent='The model could not load. Reload to try again. '+error.message;
 const notice=root.document.getElementById('firstViewStatus');
 if(notice)notice.textContent='The interactive model could not load. Reload the page to retry.';
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
 root.console.error(error);
}
function configure(manifest){
 api.manifest=manifest;
 // TIMESTAMP START 2026-11-05T06:13:38+00:00 | REVISION R000027
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
 api.detailReady=!manifest.detail;api.detailPromise=detailBundles.get(manifest.detail)||null;
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
 // TIMESTAMP END 2026-11-05T06:13:38+00:00 | REVISION R000027
 const requested=new URL(root.location.href).searchParams.get('model');
 const id=requested==='baseline'||requested==='proposed'?requested:'top-entry';
 // TIMESTAMP START 2026-11-04T19:29:44+00:00 | REVISION R000002
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
 const edgeType=manifest.edgeEncoding==='EDG2'?'edges':'buffer';
 api.data=Promise.all([resource(manifest.common,'json'),resource(manifest.variants[id],'json'),resource(manifest.meshBuffers[id],edgeType),manifest.commonMesh?resource(manifest.commonMesh,edgeType):null]).then(async([common,selected,buffer,sharedBuffer])=>{
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
  const shared=sharedBuffer?edgeCache(new Float32Array(sharedBuffer),common.commonMeshRanges):new Map();
  const meshCache=new Map([...shared,...edgeCache(new Float32Array(buffer),selected.meshRanges)]);
  if(api.detailPromise){const detail=await api.detailPromise;for(const [key,value]of detail.meshCache)meshCache.set(key,value);api.detailReady=true;}
  return {...common,...selected,meshCache};
 });
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
 // TIMESTAMP END 2026-11-04T19:29:44+00:00 | REVISION R000002
 api.data.catch(showError);
 return api.data;
}
// TIMESTAMP START 2026-11-05T06:13:38+00:00 | REVISION R000027
function edgeCache(values,ranges){
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
 const cached=decodedEdges.get(ranges);if(cached?.buffer===values.buffer&&cached.byteOffset===values.byteOffset&&cached.length===values.length)return cached.cache;
 const cache=new Map();
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
 for(const [part,[offset,length]] of Object.entries(ranges)){
  if(!Number.isInteger(offset)||!Number.isInteger(length)||offset<0||length<0||offset+length>values.length||length%6)throw Error('Invalid drawing-edge cache');
  const raw=new Float32Array(length*2);
  for(let i=0;i<length;i+=3){const j=i*2;raw[j]=values[offset+i];raw[j+1]=values[offset+i+1];raw[j+2]=values[offset+i+2];raw[j+4]=1;}
  cache.set(part,raw);
 }
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
 decodedEdges.set(ranges,{buffer:values.buffer,byteOffset:values.byteOffset,length:values.length,cache});
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
 return cache;
}
function ensureDetail(){
 if(!api.manifest.detail)return Promise.resolve(null);
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
 const detailPath=api.manifest.detail;
 if(!api.detailPromise)api.detailPromise=detailBundles.get(detailPath);
 if(!api.detailPromise){api.detailPromise=resource(detailPath,'buffer').then(buffer=>{
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
  if(buffer.byteLength<4)throw Error('Incomplete occupied-mesh detail');
  const size=new DataView(buffer).getUint32(0,true);
  if(size%4||size+4>buffer.byteLength||(buffer.byteLength-size-4)%4)throw Error('Invalid occupied-mesh detail header');
  const data=JSON.parse(new TextDecoder().decode(new Uint8Array(buffer,4,size)));
  if(data.schema!=='octagon-occupied-detail-1')throw Error('Unknown occupied-mesh detail format');
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
  const result={...data,meshCache:edgeCache(new Float32Array(buffer,4+size),data.meshRanges)};if(api.manifest.detail===detailPath)api.detailReady=true;return result;
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
 }).catch(error=>{detailBundles.delete(detailPath);if(api.manifest.detail===detailPath)api.detailPromise=null;throw error;});detailBundles.set(detailPath,api.detailPromise);}
 return api.detailPromise;
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
}
// TIMESTAMP START 2026-11-10T13:28:50+00:00 | REVISION R000001
const layerBundles=new Map();
function ensureLayer(name){
 const layer=api.manifest.layers?.[name];if(!layer)return Promise.resolve(null);
 if(!layerBundles.has(layer.data)){
  layerBundles.set(layer.data,Promise.all([resource(layer.data,'json'),resource(layer.edges,'buffer')]).then(([data,buffer])=>({...data,meshCache:edgeCache(new Float32Array(buffer),data.meshRanges)})).catch(error=>{layerBundles.delete(layer.data);throw error;}));
 }
 return layerBundles.get(layer.data);
}
// TIMESTAMP END 2026-11-10T13:28:50+00:00 | REVISION R000001
// TIMESTAMP START 2026-11-10T13:28:50+00:00 | REVISION R000001
const api={configure,ensureDetail,ensureLayer,loadJSON:path=>resource(path,'json'),loadBuffer:path=>resource(path,'buffer'),showError};
// TIMESTAMP END 2026-11-10T13:28:50+00:00 | REVISION R000001
// TIMESTAMP END 2026-11-05T06:13:38+00:00 | REVISION R000027
root.OctagonSiteLoader=api;
})(globalThis);
// TIMESTAMP END 2026-11-04T19:27:13+00:00 | REVISION R000001
// TIMESTAMP END 2026-11-04T20:33:26+00:00 | REVISION R000023

// TIMESTAMP END 2026-11-04T23:23:25+00:00 | REVISION R000011
