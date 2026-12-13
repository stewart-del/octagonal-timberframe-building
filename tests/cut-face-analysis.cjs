const assert=require('node:assert/strict'),fs=require('node:fs'),A=require('../src/cut-face-analysis.js');
const cube={id:'TEST',material:'wood',axis_start:[0,0,0],stock_frame:{axis:[1,0,0],width:[0,1,0],depth:[0,0,1]},vertices:[[0,0,0],[2,0,0],[2,1,0],[0,1,0],[0,0,1],[2,0,1],[2,1,1],[0,1,1]],triangles:[[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]]};
const before=JSON.stringify(cube),r=A.analysePart(cube,{revision:'baseline'});assert.equal(JSON.stringify(cube),before);assert.equal(r.faces.length,6);assert.equal(new Set(r.faces.flatMap(f=>f.triangleIndices)).size,12);assert.equal(r.faces.reduce((s,f)=>s+f.areaM2,0),10);assert(r.faces.filter(f=>f.classification.includes('End')).every(f=>f.angles.offSquareDeg===0));assert(r.faces.filter(f=>f.classification.includes('Stock-aligned')).every(f=>f.angles.offSquareDeg===90));assert(r.edges.every(e=>e.faceIds.length===2));assert(r.edges.every(e=>Math.abs(e.planeAngleDeg-90)<1e-9));assert.equal(A.analysePart(cube,{revision:'baseline'}),r);
// Sloping cut end x=2+0.5*y gives geometric miter normal yaw atan(-.5).
const changed=JSON.parse(before);for(const v of changed.vertices)if(v[0]===2)v[0]+=.5*v[1];const q=A.analysePart(changed,{revision:'proposal'});assert(q.faces.some(f=>Math.abs(Math.abs(f.angles.miterDeg)-26.565051177)<1e-7));assert.notEqual(q.geometryFingerprint,r.geometryFingerprint);assert.notEqual(q.faces[0].id,null);
// In-place geometry and parameter changes cannot reuse stale cached results.
const old=A.analysePart(changed,{revision:'same',parameters:{rise:1}});changed.vertices[1][0]+=.2;const newer=A.analysePart(changed,{revision:'same',parameters:{rise:1}});assert.notEqual(old,newer);assert.notEqual(old.geometryFingerprint,newer.geometryFingerprint);assert.notEqual(A.analysePart(changed,{revision:'same',parameters:{rise:2}}),newer);
// Rotation of mesh and stock axes together preserves local angles.
const rotated=JSON.parse(before),rot=v=>[-v[1],v[0],v[2]];rotated.vertices=rotated.vertices.map(rot);rotated.stock_frame=Object.fromEntries(Object.entries(rotated.stock_frame).map(([k,v])=>[k,rot(v)]));const rr=A.analysePart(rotated);assert.deepEqual(rr.faces.map(f=>f.angles.offSquareDeg).sort(),r.faces.map(f=>f.angles.offSquareDeg).sort());
const missing=JSON.parse(before);delete missing.stock_frame;const mr=A.analysePart(missing);assert(mr.frame===null&&mr.faces.every(f=>f.angles.miterDeg===null));
// Two disconnected coplanar regions are two faces, not one invented combined cut.
const separated={id:'PATCH',vertices:[[0,0,0],[1,0,0],[0,1,0],[2,0,0],[3,0,0],[2,1,0]],triangles:[[0,1,2],[3,4,5]]};assert.equal(A.analysePart(separated).faces.length,2);
// Partial shared-edge/T-junction triangulation is one connected coplanar face.
const tee={id:'TEE',vertices:[[0,0,0],[2,0,0],[0,1,0],[1,0,0],[0,-1,0]],triangles:[[0,1,2],[0,4,3]]};assert.equal(A.analysePart(tee).faces.length,1);
// TIMESTAMP START 2026-11-02T15:19:38-05:00 | REVISION R004803
// TIMESTAMP START 2026-11-10T16:53:04+00:00 | REVISION R000012
const model=JSON.parse(fs.readFileSync(__dirname+'/../src/model-data.json')),snapshot=JSON.stringify(model);const t=Date.now(),all=A.analyseModel(model,{revision:'actual-baseline'});assert.equal(JSON.stringify(model),snapshot);assert.equal(all.parts.length,model.parts.length);assert.equal(model.parts.filter(p=>p.is_timber).length,129);
// TIMESTAMP END 2026-11-10T16:53:04+00:00 | REVISION R000012
// TIMESTAMP END 2026-11-02T15:19:38-05:00 | REVISION R004803
for(const p of model.parts.filter(p=>p.is_timber)){const a=all.parts.find(x=>x.partId===p.id);assert(a.faces.length>0);assert.equal(a.skippedTriangleCount,0);assert.equal(new Set(a.faces.flatMap(f=>f.triangleIndices)).size,p.triangles.length);for(const f of a.faces){assert(f.areaM2>0&&Number.isFinite(f.areaM2));assert(f.angles.offSquareDeg===null||Number.isFinite(f.angles.offSquareDeg));assert(f.contactStatus.includes('No mating-contact'));}}
const csv=A.toCSV(all);assert(csv.includes('geometry_fingerprint')&&csv.includes('actual-baseline')&&csv.includes('unknown'));assert(A.toCSV(r).includes('TEST-F001'));
// TIMESTAMP START 2026-11-02T15:19:38-05:00 | REVISION R004803
// TIMESTAMP START 2026-11-10T16:53:04+00:00 | REVISION R000012
console.log(JSON.stringify({pass:true,actualPieces:all.parts.length,timbers:129,faces:all.parts.reduce((s,p)=>s+p.faces.length,0),elapsedMs:Date.now()-t,coverage:'mesh triangles accounted for; manufacturing-cut coverage NOT certified'}));
// TIMESTAMP END 2026-11-10T16:53:04+00:00 | REVISION R000012
// TIMESTAMP END 2026-11-02T15:19:38-05:00 | REVISION R004803

const proposed=JSON.parse(fs.readFileSync(__dirname+'/../src/step-lap-proposed-model.json'));for(const id of ['R0','J0-0','B0']){const x=A.analysePart(model.parts.find(p=>p.id===id),{revision:'baseline'}),y=A.analysePart(proposed.parts.find(p=>p.id===id),{revision:'proposed'});assert.notEqual(x.geometryFingerprint,y.geometryFingerprint);assert(y.faces.length>0);assert.equal(new Set(y.faces.flatMap(f=>f.triangleIndices)).size,proposed.parts.find(p=>p.id===id).triangles.length);}
(async()=>{let yields=0;const a=await A.analyseModelAsync({parts:[cube,cube]},{revision:'async'},async()=>{yields++});assert.equal(yields,2);assert.equal(a.parts.length,2);let cancel=false;const b=await A.analyseModelAsync({parts:[cube,cube]},{isCancelled:()=>cancel},async()=>{cancel=true});assert.equal(b,null);console.log('PASS: live proposed meshes, async yielding and cancellation');})().catch(e=>{console.error(e);process.exitCode=1});
