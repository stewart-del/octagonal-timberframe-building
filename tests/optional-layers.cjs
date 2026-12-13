// TIMESTAMP START 2026-11-10T13:28:50+00:00 | REVISION R000001
'use strict';
const assert=require('node:assert/strict'),layers=require('../src/optional-layers.js'),ordered=require('../src/ordered-explode.js');
async function run(){
 const nail={id:'nail',is_fastener:true,deferredLayer:'fasteners',center:[1,2,3]},roof={id:'roof',displayRole:'roofCover',deferredLayer:'roofing',center:[3,4,5]},post={id:'P0',center:[1,1,1]};
 const mesh={vertices:[[0,0,0],[1,0,0],[0,1,0]],triangles:[[0,1,2]]};let fetches=0,registrations=0,release;
 const ready=new Promise(resolve=>release=resolve),api=layers.create([nail,roof,post],{load:async name=>{fetches++;await ready;return {parts:{[name==='fasteners'?'nail':'roof']:mesh}};},hydrate:p=>p,register:()=>registrations++});
 assert(api.shown(post));assert(!api.shown(nail));assert(!api.shown(roof));assert.equal(fetches,0);
 const a=api.set('fasteners',true),b=api.set('fasteners',true);await api.set('fasteners',false);release();await Promise.all([a,b]);
 assert.equal(fetches,1);assert.equal(registrations,1);assert(!api.shown(nail),'Turning off during loading wins');
 await api.set('fasteners',true);assert(api.shown(nail));assert.equal(fetches,1);assert.deepEqual(nail.center,[1,2,3]);assert.deepEqual(nail.vertices,mesh.vertices);assert(!api.shown(roof));
 const failed=layers.create([{id:'bad',is_fastener:true,deferredLayer:'fasteners'}],{load:async()=>{if(fetches++===1)throw Error('offline');return {parts:{bad:mesh}};},hydrate:p=>p,register:()=>{}});
 await assert.rejects(failed.set('fasteners',true),/offline/);await failed.set('fasteners',true);assert(failed.ready.fasteners);
 const report={installation_events:[{member_ids:['P0'],phase:'Frame'},{member_ids:['roof'],phase:'Roof'},{member_ids:['nail'],phase:'Fasteners'}],blocked_piece_ids:['blocked']};
 const motion=ordered.create(report,[post,roof,nail]);
 assert.deepEqual(motion.offset('roof',0),[0,0,0]);assert.deepEqual(motion.offset('roof',1/3),[0,0,0]);assert(motion.offset('nail',1/3).some(x=>x!==0));assert.deepEqual(motion.offset('blocked',1),[0,0,0]);
 assert.equal(motion.next(0,1,id=>id==='P0'),1,'Next skips hidden optional layers');assert.equal(motion.next(1,-1,id=>id==='P0'),2/3);assert.match(motion.phaseAt(1),/not verified/);
 const column=ordered.create({installation_events:[{member_ids:['PIER-0','PIER-0-BELOW']}],blocked_piece_ids:[]},[{id:'PIER-0',center:[2,0,0]},{id:'PIER-0-BELOW',center:[2,-1,0]}]);
 assert.deepEqual(column.offset('PIER-0',.5),column.offset('PIER-0-BELOW',.5));
 const fs=require('node:fs'),vm=require('node:vm'),source=fs.readFileSync(require('node:path').join(__dirname,'../src/viewer.template.html'),'utf8');
 const start=source.indexOf('async function loadOptionalGeometry(){'),end=source.indexOf('// TIMESTAMP END',start);
 const foundation={parts:[{id:'nail',deferredLayer:'fasteners'}],architecture:{parts:[{id:'roof',deferredLayer:'roofing'}]}};
 const context={FLOOR_FOUNDATION_DATA:foundation,SAVED_MODEL_CONTEXT:{meshCache:new Map()},OctagonSiteLoader:{manifest:{layers:{}},ensureLayer:async name=>({parts:{[name==='fasteners'?'nail':'roof']:mesh},prototypes:{[name]:mesh},meshCache:new Map([[name,new Float32Array(0)]])})}};
 vm.runInNewContext(source.slice(start,end),context);await context.loadOptionalGeometry();
 assert.deepEqual(foundation.parts[0].vertices,mesh.vertices);assert.deepEqual(foundation.architecture.parts[0].vertices,mesh.vertices);assert(!foundation.parts[0].deferredLayer);assert(foundation.prototypes.fasteners);assert(foundation.architecture.prototypes.roofing);assert.equal(context.SAVED_MODEL_CONTEXT.meshCache.size,2);
 console.log('Optional layers: deferred loading, concurrency, cancellation, retry, coordinates, reverse order and continuous columns passed');
}
run().catch(error=>{console.error(error);process.exitCode=1;});
// TIMESTAMP END 2026-11-10T13:28:50+00:00 | REVISION R000001

// TIMESTAMP START 2026-11-10T13:55:48+00:00 | REVISION R000004
assert.equal(require('../src/optional-layers.js').layer({displayRole:'roofStructure',schematicKind:'roofCover'}),null,'Porch framing remains in the initial structural layer');
// TIMESTAMP END 2026-11-10T13:55:48+00:00 | REVISION R000004
