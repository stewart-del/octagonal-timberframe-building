// TIMESTAMP START 2026-11-10T17:47:18-05:00 | REVISION R000001
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const {createRenderer}=require('../src/navigation-renderer.js');
const {hydrate}=require('../src/physical-parts.js');
const architecture=JSON.parse(fs.readFileSync('src/review-architectural-solids.json'));
const prototype=architecture.prototypes['CUP-T20SNDB'];
function exercise(instancing){
 const draws=[],uploads=[];
 const extension={vertexAttribDivisorANGLE(){},drawArraysInstancedANGLE(mode,start,count,instances){draws.push({mode,count,instances});}};
 const gl=new Proxy({TRIANGLES:4,LINES:1,getExtension:()=>instancing?extension:null,getShaderParameter:()=>true,getProgramParameter:()=>true,createBuffer:()=>({}),createShader:()=>({}),createProgram:()=>({}),getAttribLocation:()=>1,getUniformLocation:()=>1,bufferData(_target,values){uploads.push(values.length);},drawArrays(mode,start,count){draws.push({mode,count,instances:1});}}, {get:(object,key)=>key in object?object[key]:()=>{}});
 const renderer=createRenderer(gl,{fragmentShader:'',featureEdges:()=>[]});
 const copies=instancing?10000:3,parts=[];
 for(let i=0;i<copies;i++){
  const p=hydrate({id:'nail-'+i,mesh_instance:{prototype:'nail',transform:[[1,0,0,i],[0,1,0,0],[0,0,1,0]]}},{nail:prototype});
  parts.push(p);renderer.register(p);
 }
 let hidden=null;
 const options={viewProjection:[],stateVersion:1,isShown:p=>p.id!==hidden,offset:()=>[0,0,0],color:()=>[.5,.5,.5],opacity:()=>1,edges:false,edgeColor:()=>[0,0,0],highlighted:()=>false,surfaceContrast:false,pass:'opaque'};
 renderer.draw(options);const exact=draws.splice(0),initialUploads=uploads.length,builds=renderer.stats.instanceBuilds;
 for(let frame=0;frame<60;frame++)renderer.draw({...options,navigation:true});
 assert.equal(draws.reduce((sum,d)=>sum+d.instances,0),copies*60,'Every enabled nail remains drawn on every camera frame');
 assert(draws.every(d=>d.count>0&&d.count<exact[0].count*.6),'Hardware navigation meshes reduce submitted vertices');
 assert.equal(uploads.length,initialUploads,'Camera movement does not reupload transforms or meshes');
 assert.equal(renderer.stats.instanceBuilds,builds,'Camera movement reuses visibility and transform batches');
 draws.length=0;renderer.draw(options);assert.equal(draws[0].count,exact[0].count,'Stopping restores exact prototype detail');
 hidden='nail-0';draws.length=0;renderer.draw({...options,stateVersion:2,navigation:true});
 assert.equal(draws.reduce((sum,d)=>sum+d.instances,0),copies-1,'Visibility changes invalidate cached instances');
 console.log(JSON.stringify({instancing,copies,exactVertices:exact[0].count,movingVertices:draws[0].count,passes:60}));
}
exercise(true);exercise(false);
console.log('PASS: all hardware retained in motion, reduced vertices, cached transforms, exact detail restored, hidden piece removed, non-instanced fallback');
// TIMESTAMP END 2026-11-10T17:47:18-05:00 | REVISION R000001
