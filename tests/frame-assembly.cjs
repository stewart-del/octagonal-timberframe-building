// TIMESTAMP START 2026-11-09T08:59:37-05:00 | REVISION R000002
const assert=require('node:assert/strict');
const frame=require('../src/frame-assembly.js');
const plan={schema:'octagon-frame-assembly-1',variant:'top-entry',status:'PASS_SCOPED_PROGRESSIVE_BAY_CANDIDATE',wholeBuildingReady:false,modelSourceSha256:'source',scope:'Two placements against the floor and all earlier members.',staticActorIds:['floor'],scopeActorIds:['floor','post','rail'],steps:[
 {sequence:1,memberIds:['post'],earlierFrameIds:[],initialOffsetM:[0,3,0],assemblyTranslationSequenceM:[[0,-3,0]],proofSummary:{status:'PASS',continuous:true}},
 {sequence:2,memberIds:['rail'],earlierFrameIds:['post'],initialOffsetM:[.12,3,0],assemblyTranslationSequenceM:[[0,-3,0],[-.12,0,0]],proofSummary:{status:'PASS',continuous:true}}
]};
const parts=['floor','post','rail','later-roof'].map(id=>({id})),context={variant:'top-entry',modelSourceSha256:'source'};
const sequence=frame.create(plan,parts,context);
assert.equal(sequence.shown('floor',0),true);
assert.equal(sequence.shown('post',0),true);
assert.equal(sequence.shown('rail',0),false);
assert.equal(sequence.shown('later-roof',1),false);
assert.deepEqual(sequence.offset('post',0),[0,3,0]);
assert.deepEqual(sequence.offset('post',.25),[0,1.5,0]);
assert.deepEqual(sequence.offset('post',.5),[0,0,0]);
assert.equal(sequence.shown('rail',.5),true);
assert.deepEqual(sequence.offset('rail',.5),[.12,3,0]);
assert.deepEqual(sequence.offset('rail',.75),[.12,0,0]);
assert.deepEqual(sequence.offset('rail',.875),[.06,0,0]);
assert.deepEqual(sequence.offset('rail',1),[0,0,0]);
assert.equal(sequence.next(0,1),.5);
assert.equal(sequence.next(.5,1),1);
assert.equal(sequence.next(1,-1),.5);
assert.equal(sequence.next(.5,-1),0);
assert.equal(sequence.next(.6,-1),.5);
assert.equal(sequence.next(.6,1),1);
assert.match(sequence.phaseAt(.5),/Placement 2 of 2/);
assert.match(sequence.phaseAt(1),/2 checked placements/);
assert.equal(sequence.wholeBuildingReady,false);
for(const change of [
 p=>p.wholeBuildingReady=true,
 p=>p.modelSourceSha256='old-source',
 p=>p.scopeActorIds.push('absent'),
 p=>p.steps[1].earlierFrameIds=[],
 p=>p.steps[1].proofSummary.continuous=false,
 p=>p.steps[1].memberIds=['post'],
 p=>p.steps[1].initialOffsetM[0]=.13,
 p=>p.steps[0].sequence=2,
 p=>p.steps[1].assemblyTranslationSequenceM[0][0]=NaN
]){const altered=structuredClone(plan);change(altered);assert.throws(()=>frame.create(altered,parts,context));}
assert.throws(()=>frame.create(plan,parts,{...context,parametric:true}),/saved design/);
assert.throws(()=>frame.create(plan,parts,{...context,variant:'baseline'}),/Removable/);
console.log('PASS: checked frame paths, exact step boundaries, scope visibility, stale source and missing-obstacle guards.');
// TIMESTAMP END 2026-11-09T08:59:37-05:00 | REVISION R000002
