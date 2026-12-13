// TIMESTAMP START 2026-11-10T13:53:58+00:00 | REVISION R000003
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),zlib=require('node:zlib');
const {createPlayback}=require('../src/ordered-explode.js');
const report=JSON.parse(zlib.gunzipSync(fs.readFileSync('src/assembly-step-schedule.json.gz')));
const pieces=report.physical_ids.map(id=>({id,center:[1,2,3]}));
const scene=createPlayback(report,pieces),step=id=>scene.tracks.get(id)?.index??-1;
assert.equal(scene.tracks.size+scene.anchors.size,pieces.length,'Every physical piece is animated or explicitly anchored');
for(const p of pieces){
 assert.deepEqual(scene.offset(p.id,1,'assembly'),[0,0,0],'Assembly seats every part exactly');
 assert.deepEqual(scene.offset(p.id,0,'disassembly'),[0,0,0]);
 assert.equal(scene.shown(p.id,1,'assembly'),true);
 for(const progress of [0,.2,.75,1]){const a=scene.offset(p.id,progress,'assembly'),b=scene.offset(p.id,1-progress,'disassembly');assert(a.every((x,i)=>Math.abs(x-b[i])<1e-10),'Reverse playback matches within floating-point roundoff');}
}
for(const [id,requirements]of Object.entries(report.prerequisites_by_piece))for(const before of requirements)
 if(scene.tracks.has(id)&&scene.tracks.has(before))assert(step(before)<=step(id),before+' must precede '+id);
for(const [id,groups]of Object.entries(report.prerequisite_groups_by_piece))for(const group of groups)for(const before of report.prerequisite_groups[group])
 if(scene.tracks.has(id)&&scene.tracks.has(before))assert(step(before)<=step(id),group+' must precede '+id);
for(const group of report.continuous_groups)assert.equal(new Set(group.member_ids.map(step)).size,1,'Continuous columns move together');
assert(step('M-TMP')<step('T0'),'Erection fixture precedes ties');
assert(step('P0')<step('B0'),'Posts precede beams');
// TIMESTAMP START 2026-11-11T19:16:58+00:00 | REVISION R000001
const phases=new Map(Object.entries(report.phase_by_piece));
report.installation_events.forEach(event=>event.member_ids.forEach(id=>phases.set(id,event.phase)));
const roofPhases=new Set(['Main roof','Porch roof','Cupola roof','Main and porch roofing','Porch roof flashing','Cupola roof and flashing']);
const roofSteps=pieces.filter(p=>roofPhases.has(phases.get(p.id))).map(p=>step(p.id));
const enclosureSteps=pieces.filter(p=>['Main wall sheathing','Main siding','Main windows after siding','Cupola windows'].includes(phases.get(p.id))).map(p=>step(p.id));
assert(Math.max(...roofSteps)<Math.min(...enclosureSteps),'All main, cupola and porch roofing and flashing precede wall sheathing, siding and windows');
const mainRoofStart=Math.min(...pieces.filter(p=>phases.get(p.id)==='Main roof').map(p=>step(p.id)));
for(const id of report.progressive_bay_candidate.girt_ids)assert(step(id)<mainRoofStart,'Frame-raising rails remain ahead of the main roof');
// TIMESTAMP END 2026-11-11T19:16:58+00:00 | REVISION R000001
const last=scene.steps.at(-1).member_ids[0];
assert.equal(scene.next(0,1,'assembly',id=>id===last),1,'Next skips hidden detail and jumps to the next visible piece');
assert.equal(scene.next(1,-1,'assembly',id=>id===last),(scene.count-1)/scene.count);
const custom={installation_events:[{member_ids:['beam'],phase:'Main timber framing'}],physical_ids:['beam','nail','roof'],prerequisites_by_piece:{roof:['beam']}};
const test=createPlayback(custom,[{id:'beam',center:[1,0,0]},{id:'nail',center:[1,0,0],is_fastener:true,parentId:'beam'},{id:'roof',center:[1,3,0],removal_normal:[0,1,0]}]);
assert(test.tracks.get('nail').index>test.tracks.get('beam').index,'Fastener follows its actual parent');
assert(test.tracks.get('roof').index>test.tracks.get('beam').index);
assert.deepEqual(test.offset('roof',0,'assembly'),[0,3,0]);
assert.equal(test.shown('roof',0,'assembly'),false);
assert.throws(()=>createPlayback({...custom,prerequisites_by_piece:{beam:['roof'],roof:['beam']}},[{id:'beam'},{id:'roof'}]),/cycle/);
const physical=require('../src/physical-parts.js'),navigation=require('../src/navigation-renderer.js');
const model=JSON.parse(fs.readFileSync('src/top-entry-proposed-model.json'));
const raw=physical.triangleBuffer(model.parts.find(p=>p.id==='P0')),saved=raw.slice(),light=navigation.navigationMesh(raw);
assert.deepEqual(raw,saved,'Navigation never modifies physical drawing coordinates');assert(light.length<raw.length/2,'Navigation removes subpixel detail');
const points=new Set();for(let i=0;i<raw.length;i+=6)points.add(Array.from(raw.slice(i,i+3)).join(','));
for(let i=0;i<light.length;i+=6)assert(points.has(Array.from(light.slice(i,i+3)).join(',')),'Reduced drawing uses original vertex positions');
console.log('Full visual sequence covers '+pieces.length+' physical parts; dependency order, endpoints, reverse motion, parent fasteners, columns and hidden-layer skipping passed');
// TIMESTAMP END 2026-11-10T13:53:58+00:00 | REVISION R000003
