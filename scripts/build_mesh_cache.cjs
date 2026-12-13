// TIMESTAMP START 2026-11-04T23:23:25+00:00 | REVISION R000011
// TIMESTAMP START 2026-11-04T20:33:26+00:00 | REVISION R000023
// TIMESTAMP START 2026-11-04T19:29:44+00:00 | REVISION R000002
'use strict';
const fs=require('node:fs');
require('../src/edge-measurements.js');
require('../src/schematic-walls.js');
require('../src/floor-foundation.js');
const roof=require('../src/roof-coverings.js');
const porch=require('../src/mudroom.js');
const joinery=require('../src/wall-joinery.js');
// TIMESTAMP START 2026-11-05T12:40:59+00:00 | REVISION R000041
const architecture=require('../src/architecture.js');
// TIMESTAMP END 2026-11-05T12:40:59+00:00 | REVISION R000041
const input=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const identifier=Object.keys(input.variants)[0],value=input.variants[identifier];
// TIMESTAMP START 2026-11-05T12:40:59+00:00 | REVISION R000041
const fit=input.wallJoinery.variants[identifier],fittedModel=joinery.applyModel(value.model,fit);
// TIMESTAMP END 2026-11-05T12:40:59+00:00 | REVISION R000041
// TIMESTAMP START 2026-11-05T06:13:38+00:00 | REVISION R000027
const foundation=input.foundation||require('../src/floor-foundation-solids.json');
// TIMESTAMP START 2026-11-05T12:40:59+00:00 | REVISION R000041
const model=architecture.applyModel(fittedModel,foundation.architecture);
// TIMESTAMP END 2026-11-05T12:40:59+00:00 | REVISION R000041
const onlyIds=input.onlyIds?new Set(input.onlyIds):null;
// TIMESTAMP END 2026-11-05T06:13:38+00:00 | REVISION R000027
const walls=OctagonFloorFoundation.roomLayout(model,joinery.applyLayout(TimberSchematicWalls.build(model.parts),fit),foundation);
// TIMESTAMP START 2026-11-05T12:40:59+00:00 | REVISION R000041
const composed=architecture.compose(model,[...walls.components,...roof.build(model).components,...porch.build(model).components],foundation.architecture);
const parts=[...composed.model.parts,...composed.components];
// TIMESTAMP END 2026-11-05T12:40:59+00:00 | REVISION R000041
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
const excluded=new Set(input.excludeIds||[]);
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
const ranges={},buffers=[];
let offset=0;
// TIMESTAMP START 2026-12-12T19:04:35-05:00 | REVISION R000003
// Dense, indexed manifold meshes have paired edges. For drawing, discard
// coplanar triangle edges in a single pass. Measurement tools keep using the
// full welded, subdivided analysis when a part is inspected.
function creaseLines(part){
 const points=part.vertices,edges=new Map(),result=[],size=points.length,cutoff=Math.cos(Math.PI/1800);
 const vertex=p=>result.push(...p,0,1,0);
 for(const tri of part.triangles){
  const [a,b,c]=tri.map(i=>points[i]),ux=b[0]-a[0],uy=b[1]-a[1],uz=b[2]-a[2],vx=c[0]-a[0],vy=c[1]-a[1],vz=c[2]-a[2];
  let x=uy*vz-uz*vy,y=uz*vx-ux*vz,z=ux*vy-uy*vx;
  const length=Math.hypot(x,y,z);
  if(length<1e-17)continue;
  const normal=[x/length,y/length,z/length];
  for(let j=0;j<3;j++){
   const i=tri[j],k=tri[(j+1)%3],key=Math.min(i,k)*size+Math.max(i,k),other=edges.get(key);
   if(!other){edges.set(key,normal);continue;}
   if(other[0]*normal[0]+other[1]*normal[1]+other[2]*normal[2]<cutoff){vertex(points[i]);vertex(points[k]);}
   edges.delete(key);
  }
 }
 for(const key of edges.keys()){vertex(points[Math.floor(key/size)]);vertex(points[key%size]);}
 return result;
}
// TIMESTAMP END 2026-12-12T19:04:35-05:00 | REVISION R000003
for(const part of parts){
 // TIMESTAMP START 2026-11-05T06:13:38+00:00 | REVISION R000027
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
// TIMESTAMP START 2026-11-10T13:28:50+00:00 | REVISION R000001
 if((onlyIds&&!onlyIds.has(part.id))||excluded.has(part.id)||part.mesh_instance||part.deferredLayer)continue;
// TIMESTAMP END 2026-11-10T13:28:50+00:00 | REVISION R000001
 // Instanced hardware computes feature edges once from its shared prototype
 // in the renderer; no repeated world-space nail edge payload is needed.
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
 // TIMESTAMP END 2026-11-05T06:13:38+00:00 | REVISION R000027
 if(ranges[part.id])throw Error('Duplicate mesh cache identifier: '+part.id);
 // Only positions travel over the network; every line vertex has normal [0,1,0].
 // TIMESTAMP START 2026-11-05T06:13:38+00:00 | REVISION R000027
// TIMESTAMP START 2026-11-05T13:07:26+00:00 | REVISION R000043
// TIMESTAMP START 2026-12-12T19:04:35-05:00 | REVISION R000003
 const raw=part.triangles?.length>240?creaseLines(part):TimberEdgeMeasurements.featureEdges(part.vertices||[],part.triangles||[]);
// TIMESTAMP END 2026-12-12T19:04:35-05:00 | REVISION R000003
// TIMESTAMP END 2026-11-05T13:07:26+00:00 | REVISION R000043
 // TIMESTAMP END 2026-11-05T06:13:38+00:00 | REVISION R000027
 const values=new Float32Array(raw.filter((value,index)=>index%6<3));
 ranges[part.id]=[offset,values.length];offset+=values.length;
 buffers.push(Buffer.from(values.buffer));
}
fs.writeFileSync(process.argv[3]+'.bin',Buffer.concat(buffers));
fs.writeFileSync(process.argv[3]+'.json',JSON.stringify(ranges));
// TIMESTAMP END 2026-11-04T19:29:44+00:00 | REVISION R000002
// TIMESTAMP END 2026-11-04T20:33:26+00:00 | REVISION R000023

// TIMESTAMP END 2026-11-04T23:23:25+00:00 | REVISION R000011
