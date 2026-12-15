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
// TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
  // Include the retained eaves, main roof, openings and every level of the new canopy.
// TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
  const stream=fs.createWriteStream(process.argv[3]);
  for(const record of scene.parts){
    const p=physical.hydrate(record,scene.prototypes);
    const verts=p.vertices;
// TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
    if(!verts.some(v=>v[1]<4.25)||!verts.some(v=>v[1]>-3.1))continue;
// TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    // The new eaves cross all eight faces. Include the entire building
    // at these heights, including the previously unsampled south and east.
    if(!verts.length)continue;
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    // No compass filter applies to the wraparound design.
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
    stream.write(JSON.stringify({id:p.id,vertices:verts,triangles:p.triangles,volumeM3:p.volumeM3})+'\n');
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
  }
  stream.end();
}else{
// TIMESTAMP START 2026-12-13T09:48:58-05:00 | REVISION R000006
  const dist=path.join(root,'dist');
  const template=fs.readFileSync(path.join(root,'src/viewer.template.html'),'utf8');
  const controls=[...template.matchAll(/<button\b[^>]*\bid="([^"]+)"/g)].map(m=>m[1]);
  assert.equal(new Set(controls).size,controls.length,'Every button must have a distinct ID');
  assert(controls.includes('roofPlan')&&controls.includes('porchSheet'));
  assert(template.includes("$('porchSheet').onclick=$('porchPlans').onclick="));
  assert.equal((template.match(/\$\('roofPlan'\)\.onclick=/g)||[]).length,1);
// TIMESTAMP END 2026-12-13T09:48:58-05:00 | REVISION R000006
  const html=fs.readFileSync(path.join(dist,'index.html'),'utf8');
  const manifest=JSON.parse(html.match(/<script[^>]*id="site-assets"[^>]*>([\s\S]*?)<\/script>/)[1]);
  const read=k=>zlib.gunzipSync(fs.readFileSync(path.join(dist,k)));
  const {foundation:f}=require('../src/runtime-transport').decode(read(manifest.common));
  const q=JSON.parse(read(manifest.assemblySteps)),w=f.wrapPorch;
  const removed=new Set(w.retired),news=f.architecture.parts.filter(p=>p.wrapPorch);
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
  const pads=f.architecture.parts.filter(p=>p.padFor);
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
  assert.equal(pads.length,56);
  assert(controls.includes('porchSwitch')&&controls.includes('braceView'));
  assert(template.includes('role="switch" aria-label="Show porch"'));
  // Exercise the actual focus and camera code for every porch link.
  const noop=()=>{},ctx={
    $:()=>({}),applyDisplayPreset:noop,releaseMouseLook:noop,setNavigation:noop,
    clearMovement:noop,clearPieceSelection:noop,resize:noop,syncDisplayControls:noop,
    updateMudroomControls:noop,requestRender:noop,hiddenPieces:new Set(),
    schematicLayout:{walls:[{face:'W'}],foundation:{pads}},mudroomLayout:{components:news},
    PLAN_DATA:{wrapParts:news},wrap:w,optionalLayers:{enabled:{roofing:true}},
    aspect:16/9,camera:{},orbitBasis:()=>({forward:[0,0,-1],right:[1,0,0],up:[0,1,0]}),
    dot:(a,b)=>a.reduce((sum,x,i)=>sum+x*b[i],0),vsub:(a,b)=>a.map((x,i)=>x-b[i]),
    window:{location:{}},MODEL_CONTEXT:{id:'top-entry'},porchOn:true,
    rememberPorch:on=>{ctx.porchOn=on;}
  };
  const viewFn=name=>template.match(new RegExp('function '+name+'\\([^]*?\\n}'))[0];
  require('node:vm').runInNewContext(viewFn('viewMudroom')+'\n'+viewFn('openStudyView'),ctx);
  for(const name of ['porch','north-stair','porch-open','north-stair-open','porch-frame']){
    ctx.window.location.hash='#'+name;
    ctx.openStudyView();
    assert.equal(ctx.framingOnly,name==='porch-frame');
    assert.equal(ctx.stairFocus,name.startsWith('north-stair'));
    assert.equal(ctx.mudroomCutaway,name.endsWith('-open'));
    assert(Number.isFinite(ctx.camera.distance)&&ctx.camera.target.every(Number.isFinite));
  }
  ctx.porchOn=false;
  ctx.openStudyView();
  assert.equal(ctx.porchOn,false,'Reloading a saved link must respect the switch');
  ctx.viewMudroom();
  assert.equal(ctx.porchOn,true,'Selecting Porch must reveal the addition');
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
// TIMESTAMP START 2026-12-13T10:39:25-05:00 | REVISION R000008
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
  assert.equal(news.length,1054);
  const roof=news.filter(p=>p.canopy);
  assert.equal(roof.length,613);
  const braces=roof.filter(p=>p.kneeBrace),posts=roof.filter(p=>p.postPier);
  assert.equal(braces.length,61);
  assert.equal(braces.filter(p=>p.radialBrace).length,14);
  assert.equal(posts.length,32);
  assert.equal(new Set(posts.map(p=>p.postPier)).size,32);
  assert.equal(posts.filter(p=>p.postSupport==='blocked girder').length,7);
  assert(posts.every(p=>p.capacity_verified===false&&p.postPlates.length));
  assert.equal(roof.filter(p=>p.id.startsWith('WRAP-ROOF-HIP-')).length,8);
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
  assert.equal(roof.filter(p=>p.canopyPanel).length,16);
  assert(roof.every(p=>p.mudroomScreen&&p.mudroomRoof));
  assert(Math.abs(w.canopy.overhang-31*.0254)<1e-9);
  assert.equal(w.canopy.pitch,1/12);
  assert.equal(w.canopy.faces.length,8);
  assert.equal(w.canopy.hips.length,8);
  assert(w.canopy.underlap>.02&&w.canopy.wall<w.canopy.drip);
  assert(w.canopy.mainDripHeight>w.canopy.high&&w.canopy.high>w.canopy.eave);
  assert(!roof.some(p=>p.collector||/GABLE|BRIDGE|CEDAR/.test(p.id)));
  assert.equal(roof.filter(p=>p.ledgerFace!=null).length,8);
  assert.equal(roof.filter(p=>p.id.startsWith('WRAP-ROOF-UPSTAND-')).length,8);
  const pans=roof.filter(p=>p.id.startsWith('WRAP-ROOF-PAN-'));
  assert(pans.length>100&&pans.every(p=>p.material==='copper'&&!p.is_timber));
  assert.equal(new Set(pans.map(p=>p.canopyFace)).size,8);
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP END 2026-12-13T10:39:25-05:00 | REVISION R000008
// TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
  const original=JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,'src/fitted-schedule.json.gz'))));
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
  const restored=f.architecture.parts.filter(p=>p.restoredWest);
  assert.equal(restored.length,1798);
  const actual=original.physical_ids.filter(k=>!removed.has(k)).concat([...news,...pads,...restored].map(p=>p.id));
  assert.equal(q.physical_ids.length,new Set(q.physical_ids).size);
  assert(!q.physical_ids.some(k=>/PORCH|VALLEY|^MUD-(POST|ROOF|RAFTER)/.test(k)));
  const cedar=i=>q.physical_ids.filter(k=>k.startsWith('CEDAR-MAIN'+i+'-')).sort();
  assert.equal(cedar(0).length,1305);
  assert.deepEqual(cedar(2),cedar(0).map(k=>k.replace('MAIN0','MAIN2')));
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
  assert.deepEqual(new Set(actual),new Set(q.physical_ids));
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
  assert.equal(news.filter(p=>p.id.startsWith('WRAP-N-TREAD-')).length,10);
  assert.equal(w.stepCount,5);
  assert(Math.abs(w.rise*6-(w.deck-w.grade))<1e-9);
  assert(Math.abs(w.run-11*.0254)<1e-9&&Math.abs(w.flight-55*.0254)<1e-9);
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
  for(const k of ['W','NW'])assert.equal(news.filter(p=>p.id.startsWith('WRAP-'+k+'-BOARD-')).length,25);
  assert(!q.physical_ids.some(k=>/^(MUD-STAIR|WOOD-STAIR|DRAIN-|MUD-FRONT-)/.test(k)));
  assert(!q.motionVerified&&!q.wholeBuildingReady);
  const layout={components:news};
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
  const api=require('../src/foundation-takeoff'),foundation={piers:f.layout.piers,pads};
  const takeoff=api.build(foundation,layout);
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
  assert.equal(takeoff.columns.length,56);
  assert.equal(takeoff.padCount,56);
  assert.equal(takeoff.pours.length,57);
  assert(Math.abs(takeoff.padVolumeM3-(17*24**2+39*20**2)*8*.0254**3)<1e-9);
  const house=api.build(foundation,layout,{includePorch:false});
  assert.equal(house.columns.length,17);
  assert.equal(house.padCount,17);
  assert.equal(house.stairVolumeM3+house.porchVolumeM3,0);
  assert(house.pours.every(p=>p.id.startsWith('PAD-PIER-')));
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
  assert(Math.abs(takeoff.netVolumeM3-takeoff.padVolumeM3-takeoff.columnVolumeM3-takeoff.stairVolumeM3)<1e-9);
  assert(takeoff.columns.every(column=>Math.abs(column.belowGradeM-52*.0254)<1e-9));
  assert(api.footingDrawing(foundation,w.foundationStudy,w.basis).includes('60 in below grade'));
  assert(api.csv(takeoff).includes('TOTAL SQUARE FOOTINGS'));
  const order=new Map(q.installation_events.flatMap(g=>g.member_ids.map(k=>[k,g.sequence])));
  assert(pads.every(p=>order.get(p.id)<order.get(p.padFor)));
  assert(pads.every(p=>q.paths[p.padFor][0][1]>0));
  assert(order.get('WRAP-POST-0-CAP')>order.get('WRAP-GUARD-1-1-TOP'));
// TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
  assert(order.get('WRAP-N-TREAD-1-1')<order.get('WRAP-N-TREAD-5-2'));
  for(const id of ['WRAP-N-TREAD-5-2','WRAP-GUARD-6-1-CAP'])
    assert(roof.every(p=>order.get(p.id)>order.get(id)));
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
  for(const p of braces){
   assert(order.get(p.bracePost)<order.get(p.id)&&order.get(p.id)<order.get(p.braceHeader));
   assert.equal(q.paths[p.id][0][1],0);
  }
  const stages=['POST','BRACE','PLATE','HIP','RAFTER','DECK','PAN','CAP'].map(label=>
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
    roof.filter(p=>p.id.startsWith('WRAP-ROOF-'+label+'-')).map(p=>order.get(p.id)));
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
  for(let k=1;k<stages.length;k++){
    assert(stages[k].length&&Math.max(...stages[k-1])<Math.min(...stages[k]));
  }
// TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
  require('../src/architectural-plans');
  const plans=global.OctagonPlans;
  for(const view of ['top','side']){
    const result=plans.drawing({wrapPorch:w,wrapParts:news},{mudroom:true,view});
    assert(result.svg.includes('NORTH')&&result.svg.includes('WEST'));
// TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
    assert.equal(result.parts.length,news.length);
// TIMESTAMP START 2026-12-13T10:39:25-05:00 | REVISION R000008
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    assert(result.svg.includes('31 in')&&!/GABLE|West gable/.test(result.svg));
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    assert(result.svg.includes(view==='top'?'WRAPAROUND ROOF':'SIX EQUAL RISES'));
    if(view==='top')assert(result.svg.includes('2,059 sq ft'));
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
    assert(result.svg.includes('1 in 12 pitch')&&result.svg.includes('4.50 in beyond'));
    assert(result.svg.includes('DRIP EDGE')&&!result.svg.includes('channels'));
// TIMESTAMP END 2026-12-13T10:39:25-05:00 | REVISION R000008
    assert(!result.svg.includes('NaN')&&!result.svg.includes('Roof omitted'));
// TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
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
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
  const {fittedPlayback}=require('../src/ordered-explode');
  const optionSource=template.slice(template.indexOf('const PorchOption='),template.indexOf('let porchOn='));
  const presets=require('node:vm').runInNewContext(optionSource+'\nPorchOption');
  const off=presets.mainOnly(q,parts);
  assert.equal(off.parts.length,parts.length-news.length-39-2);
  assert(!off.parts.some(p=>p.wrapPorch||p.id.startsWith('MUD-')||p.id.startsWith('PAD-MUD-')));
  assert(off.parts.some(p=>p.id==='CedarBreather-MAIN2'));
  const without=fittedPlayback(off.report,off.parts),full=fittedPlayback(q,parts);
  const baseIds=new Set(off.parts.map(p=>p.id));
  assert.equal(without.tracks.size,baseIds.size);
  assert(!without.steps.some(g=>g.member_ids.some(id=>!baseIds.has(id))));
  for(const [id,row] of without.tracks){
   const u=(row.index+.5)/without.count;
   assert.equal(without.shown(id,u,'assembly'),without.shown(id,1-u,'disassembly'));
   const t=presets.retime(without,full,u,true);
   assert(Math.abs(t*full.count-full.tracks.get(id).index-.5)<1e-8);
   assert(Math.abs(presets.retime(full,without,1-t,false)-(1-u))<1e-8);
  }
  console.log({porchOffSteps:without.count,porchOffPieces:baseIds.size});
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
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
