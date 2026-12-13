// TIMESTAMP START 2026-12-13T08:51:43-05:00 | REVISION R000002
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const root=path.resolve(__dirname,'..');
const physical=require('../src/physical-parts.js');
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
if(process.argv[2]==='--interfaces'){
  const scene=require('../scripts/current_physical_scene.cjs').compose({
   architecturePath:path.join(root,'src/review-architectural-solids.json'),allowStaging:true});
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
  // Keep the exact assembled solids at deck level, including any placed hardware.
  const stream=fs.createWriteStream(process.argv[3]);
  for(const record of scene.parts){
    const p=physical.hydrate(record,scene.prototypes);
    const verts=p.vertices;
    if(!verts.some(v=>v[1]<1.4)||!verts.some(v=>v[1]>-3.1))continue;
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
    if(!verts.some(v=>v[1]<-.4||v[0]*.38268343236509+v[2]*.923879532511287< -3 ||
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
                     v[0]*.923879532511287-v[2]*.38268343236509>3))continue;
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
    stream.write(JSON.stringify({id:p.id,vertices:verts,triangles:p.triangles,volumeM3:p.volumeM3})+'\n');
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
  }
  stream.end();
}else{
  const dist=path.join(root,'dist');
  const html=fs.readFileSync(path.join(dist,'index.html'),'utf8');
  const manifest=JSON.parse(html.match(/<script[^>]*id="site-assets"[^>]*>([\s\S]*?)<\/script>/)[1]);
  const read=k=>zlib.gunzipSync(fs.readFileSync(path.join(dist,k)));
  const {foundation:f}=require('../src/runtime-transport').decode(read(manifest.common));
  const q=JSON.parse(read(manifest.assemblySteps)),w=f.wrapPorch;
  const removed=new Set(w.retired),news=f.architecture.parts.filter(p=>p.wrapPorch);
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
  const pads=f.architecture.parts.filter(p=>p.padFor);
  assert.equal(pads.length,31);
  assert.equal(news.length,420);
  const original=JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,'src/fitted-schedule.json.gz'))));
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
  const actual=original.physical_ids.filter(k=>!removed.has(k)).concat([...news,...pads].map(p=>p.id));
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
  assert.deepEqual(new Set(actual),new Set(q.physical_ids));
  assert.equal(news.filter(p=>p.id.startsWith('WRAP-N-TREAD-')).length,24);
  for(const k of ['W','NW'])assert.equal(news.filter(p=>p.id.startsWith('WRAP-'+k+'-BOARD-')).length,25);
  assert(!q.physical_ids.some(k=>/^(MUD-STAIR|WOOD-STAIR|DRAIN-|MUD-FRONT-)/.test(k)));
  assert(!q.motionVerified&&!q.wholeBuildingReady);
  const layout={components:news};
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
  const api=require('../src/foundation-takeoff'),foundation={piers:f.layout.piers,pads};
  const takeoff=api.build(foundation,layout);
  assert.equal(takeoff.columns.length,31);
  assert.equal(takeoff.padCount,31);
  assert.equal(takeoff.pours.length,32);
  assert(Math.abs(takeoff.padVolumeM3-(17*24**2+14*20**2)*8*.0254**3)<1e-9);
  assert(Math.abs(takeoff.netVolumeM3-takeoff.padVolumeM3-takeoff.columnVolumeM3-takeoff.stairVolumeM3)<1e-9);
  assert(takeoff.columns.every(column=>Math.abs(column.belowGradeM-52*.0254)<1e-9));
  assert(api.footingDrawing(foundation,w.foundationStudy,w.basis).includes('60 in below grade'));
  assert(api.csv(takeoff).includes('TOTAL SQUARE FOOTINGS'));
  const order=new Map(q.installation_events.flatMap(g=>g.member_ids.map(k=>[k,g.sequence])));
  assert(pads.every(p=>order.get(p.id)<order.get(p.padFor)));
  assert(pads.every(p=>q.paths[p.padFor][0][1]>0));
  assert(order.get('WRAP-POST-0-CAP')>order.get('WRAP-GUARD-1-1-TOP'));
  assert(order.get('WRAP-N-TREAD-1-1')<order.get('WRAP-N-TREAD-8-3'));
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
  require('../src/architectural-plans');
  const plans=global.OctagonPlans;
  for(const view of ['top','side']){
    const result=plans.drawing({wrapPorch:w,wrapParts:news},{mudroom:true,view});
    assert(result.svg.includes('NORTH')&&result.svg.includes('WEST'));
    assert.equal(result.parts.length,news.length);
  }
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
  // Exercise the published scene, not just the ID list in the schedule.
  const packed=require('../src/runtime-transport').decode(read(manifest.variants['top-entry']));
  const variant=packed.variants['top-entry'],joinery=packed.wallJoinery.variants['top-entry'];
  const arch=require('../src/architecture'),wall=require('../src/wall-joinery');
  const model=arch.applyModel(wall.applyModel(variant.model,joinery),f.architecture);
  const room=require('../src/floor-foundation').roomLayout(model,
    wall.applyLayout(require('../src/schematic-walls').build(model.parts),joinery),f);
  const composed=arch.compose(model,[...room.components,...require('../src/roof-coverings').build(model).components,
     ...require('../src/mudroom').build(model).components],f.architecture);
  const parts=[...composed.model.parts,...composed.components].filter(p=>require('../src/display-presets').included(p,'complete'));
  const ids=new Set(parts.map(p=>p.id));
  assert.equal(ids.size,parts.length);
  assert.deepEqual([...ids].filter(id=>!order.has(id)),[]);
  assert.deepEqual([...order.keys()].filter(id=>!ids.has(id)),[]);
  for(const id of f.fittedIds)assert(ids.has(id),'Missing receiver '+id);
  for(const p of pads){
   const shaft=parts.find(k=>k.id===p.padFor+'-BELOW');
   const base= Math.min(...shaft.vertices.map(v=>v[1]));
   assert(Math.abs(base-Math.max(...p.vertices.map(v=>v[1])))<1e-9);
  }
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
  const {fittedPlayback}=require('../src/ordered-explode');
  for(const frame of [true,false]){
   const seq=fittedPlayback(q,parts,frame);
   const forward=frame?'frame-build':'assembly',reverse=frame?'frame-strip':'disassembly';
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
   assert.equal(seq.tracks.size,frame?1517:q.physical_ids.length);
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
   let n=0;
   for(const [key,{index,path:points}] of seq.tracks){
    assert(!seq.shown(key,0,forward)&&seq.shown(key,1,forward));
    assert(seq.shown(key,0,reverse)&&!seq.shown(key,1,reverse));
    assert.deepEqual(seq.offset(key,1,forward),[0,0,0]);
    for(let i=0;i<=points.length*4;i++){
     const u=(index+i/points.length/4)/seq.count;
     assert.equal(seq.shown(key,u,forward),seq.shown(key,1-u,reverse),key);
     const a=seq.offset(key,u,forward),b=seq.offset(key,1-u,reverse);
     assert(Math.hypot(...a.map((x,j)=>x-b[j]))<1.e-8,key);n++;
    }
   }
   console.log({frame,steps:seq.count,pieces:seq.tracks.size,poses:n});
  }
}
// TIMESTAMP END 2026-12-13T08:51:43-05:00 | REVISION R000002
