// TIMESTAMP START 2026-11-08T21:52:44-05:00 | REVISION R000001
(function(root){
'use strict';
const SCHEMA='octagon-mesh-transport-1',REFERENCE='$octagonMesh';
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
const PACKED='octagon-mesh-transport-2';
function unpackGeometry(bytes,start,header){
 const sizes=header.sizes;
 if(!Array.isArray(sizes)||sizes.length!==3||sizes.some(n=>!Number.isSafeInteger(n)||n<0)||
    sizes[0]*8+(sizes[1]+sizes[2])*4!==header.byteLength)throw Error('Invalid mesh plane lengths');
 const [distinct,coordinates,faces]=sizes;
 let offset=start;
 function planes(count,width){
  const result=new Uint8Array(count*width);
  for(let column=0;column<width;column++){
   for(let pos=column;pos<result.length;pos+=width)result[pos]=bytes[offset++];
  }
  return new DataView(result.buffer);
 }
 const table=planes(distinct,8),refs=planes(coordinates,4),deltas=planes(faces,4);
 const indices=new Uint32Array(faces);
 for(let i=0,last=0;i<faces;i++){
  const value=deltas.getUint32(i*4,true);
  indices[i]=last=(last+((value>>>1)^-(value&1)))>>>0;
 }
 const vertices=new Float64Array(coordinates);
 for(let i=0;i<coordinates;i++){
  const target=refs.getUint32(i*4,true);
  if(target>=distinct)throw Error('Invalid vertex dictionary index');
  vertices[i]=table.getFloat64(target*8,true);
 }
 return {vertices,indices};
}
function* restoreInventory(value,layouts){
 if(!Array.isArray(layouts))throw Error('Invalid inventory layouts');
 if(!layouts.length)return;
 const foundation=value.foundation;
 // A copied specification must stay independently editable after decoding.
 function copy(item){
  if(!item||typeof item!=='object')return item;
  if(Array.isArray(item))return item.map(copy);
  const result={...item};
  for(const key of Object.keys(result))if(typeof result[key]==='object')result[key]=copy(result[key]);
  return result;
 }
 const templates=layouts.map(([keys,fixed,varying])=>{
  // Predeclare the keys in source order. Keep each independent object in a
  // consistent shape, including the long fastener inventory descriptions.
  if(keys.includes('__proto__')||keys.length!==Object.keys(fixed).length+varying.length||
     keys.some(key=>!Object.hasOwn(fixed,key)&&!varying.includes(key)))throw Error('Invalid inventory layout');
  const defaults=Object.fromEntries(keys.map(key=>[key,fixed[key]]));
  const mutable=Object.keys(fixed).filter(key=>fixed[key]&&typeof fixed[key]==='object');
  return {defaults,mutable,varying};
 });
 for(const data of [foundation,foundation.architecture]){
  if(!data?.parts)continue;
  for(let i=0;i<data.parts.length;i++){
   if(i>0&&i%1024===0)yield;
   const row=data.parts[i];
   if(!Array.isArray(row))continue;
   const template=templates[row[0]];
   if(!Number.isInteger(row[0])||!template||row.length!==template.varying.length+1)throw Error('Invalid inventory row');
   const {defaults,mutable,varying}=template;
   const part={...defaults};
   for(const key of mutable)part[key]=copy(defaults[key]);
   for(let j=0;j<varying.length;j++)part[varying[j]]=row[j+1];
   data.parts[i]=part;
  }
 }
}
function* decodeStages(input){
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
 const isBuffer=Object.prototype.toString.call(input)==='[object ArrayBuffer]';
 if(!isBuffer&&!ArrayBuffer.isView(input))throw Error('Invalid mesh transport buffer');
 const bytes=isBuffer?new Uint8Array(input):new Uint8Array(input.buffer,input.byteOffset,input.byteLength);
 if(bytes.byteLength<4)throw Error('Incomplete mesh transport header');
 const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),size=view.getUint32(0,true),start=4+size;
 if(size===0||start%8!==0||start>bytes.byteLength)throw Error('Invalid mesh transport header length');
 let header;
 try{header=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes.subarray(4,start)));}
 catch(_){throw Error('Invalid mesh transport JSON header');}
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
 if(!header||typeof header!=='object'||Array.isArray(header)||![SCHEMA,PACKED].includes(header.schema)||!Object.hasOwn(header,'value'))throw Error('Unknown mesh transport schema');
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
 if(!Number.isSafeInteger(header.byteLength)||header.byteLength<0||header.byteLength!==bytes.byteLength-start)throw Error('Invalid mesh transport body length');
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
 yield;
 const packed=header.schema===PACKED?unpackGeometry(bytes,start,header):null;
 if(packed)yield;
 function hydrate(node,key){
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
  if(!node||typeof node!=='object')return node;
  if(!Array.isArray(node)&&Object.hasOwn(node,REFERENCE)){
   const range=node[REFERENCE];
   if(Object.keys(node).length!==1||!Array.isArray(range)||range.length!==4)throw Error('Invalid mesh transport reference');
   const [kind,offset,rows,columns]=range,width=kind==='f64'?8:kind==='u32'?4:0;
   if(!width||(kind==='f64'?key!=='vertices':!['triangles','faces'].includes(key)))throw Error('Invalid mesh transport numeric type');
   const length=rows*3*width;
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
   const numbers=packed&&(kind==='f64'?packed.vertices:packed.indices);
   const limit=numbers?numbers.byteLength:header.byteLength;
   if(columns!==3||!Number.isSafeInteger(offset)||offset<0||offset%width!==0||!Number.isSafeInteger(rows)||rows<=0||!Number.isSafeInteger(length)||offset>limit||length>limit-offset)throw Error('Invalid mesh transport numeric range');
   const result=new Array(rows);let position=start+offset,slot=offset/width;
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
   for(let row=0;row<rows;row++){
    const values=new Array(3);
    for(let column=0;column<3;column++){
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
     const number=numbers?numbers[slot++]:kind==='f64'?view.getFloat64(position,true):view.getUint32(position,true);
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
     if(!Number.isFinite(number))throw Error('Non-finite mesh transport coordinate');
     values[column]=number;position+=width;
    }
    result[row]=values;
   }
   return result;
  }
  if(Array.isArray(node)){
   // Scalar rows need no recursive visits or copies. Large unsupported/ragged
   // arrays retain their JSON representation and original ordering.
   for(let index=0;index<node.length;index++)if(node[index]&&typeof node[index]==='object')node[index]=hydrate(node[index]);
  }else{
   for(const name of Object.keys(node))if(node[name]&&typeof node[name]==='object')node[name]=hydrate(node[name],name);
  }
  return node;
 }
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
 const result=hydrate(header.value);
 if(packed){
  yield;
  yield* restoreInventory(result,header.layouts);
 }
 return result;
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
}
// TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
function decodeEdges(buffer){
 const view=new DataView(buffer),bytes=new Uint8Array(buffer);
 if(bytes.length<12||view.getUint32(0,false)!==0x45444732)throw Error('Invalid drawing stream');
 const distinct=view.getUint32(4,true),count=view.getUint32(8,true),base=12+distinct*12;
 if(count%2||distinct>count||base+4*count!==bytes.length)throw Error('Invalid drawing stream length');
 const table=new Uint8Array(distinct*12);
 for(let column=0,at=12;column<12;column++){
  for(let pos=column;pos<table.length;pos+=12)table[pos]=bytes[at++];
 }
 const source=new Uint32Array(table.buffer),target=new Uint32Array(count*3);
 for(let i=0,point=0,j=0;i<count;i++){
  const k=base+i;
  const value=bytes[k]|bytes[k+count]<<8|bytes[k+count*2]<<16|bytes[k+count*3]<<24;
  point+=(value>>>1)^-(value&1);
  if(point<0||point>=distinct)throw Error('Invalid drawing point');
  target[j++]=source[point*3];target[j++]=source[point*3+1];target[j++]=source[point*3+2];
 }
 return target.buffer;
}
function decode(input){
 const stages=decodeStages(input);
 let step;
 do{step=stages.next();}while(!step.done);
 return step.value;
}
async function decodeAsync(input){
 // Allow rendering and input between JSON, geometry and small inventory batches.
 const stages=decodeStages(input);
 let nextBreak=Date.now()+12;
 while(true){
  const step=stages.next();
  if(step.done)return step.value;
  if(Date.now()>=nextBreak){
   if(root.scheduler?.yield)await root.scheduler.yield();
   else if(root.setTimeout)await new Promise(resolve=>root.setTimeout(resolve,0));
   nextBreak=Date.now()+12;
  }
 }
}
const api={decode,decodeAsync,decodeEdges};root.OctagonRuntimeTransport=api;
// TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof globalThis!=='undefined'?globalThis:this);
// TIMESTAMP END 2026-11-08T21:52:44-05:00 | REVISION R000001
