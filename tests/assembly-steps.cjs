// TIMESTAMP START 2026-11-09T08:35:08-05:00 | REVISION R000001
'use strict';
const assert=require('node:assert/strict'),A=require('../src/assembly-steps.js');
const parts=[{id:'PIER',name:'Continuous column'},{id:'PIER-BELOW',name:'Buried column segment'},{id:'BOARD',name:'Board'},{id:'NAIL',name:'Nail'},{id:'HELD',name:'Held rail'}];
const report={schema:'octagon-assembly-dependencies-1',variant:'top-entry',motionVerified:false,wholeBuildingReady:false,physical_ids:parts.map(part=>part.id),installation_events:[{sequence:1,member_ids:['PIER','PIER-BELOW'],phase:'Foundations',kind:'cast',status:'ORDER_DETERMINED_PATH_UNVERIFIED'},{sequence:2,member_ids:['BOARD'],phase:'Walls',kind:'place',status:'ORDER_DETERMINED_PATH_UNVERIFIED'},{sequence:3,member_ids:['NAIL'],phase:'Walls',kind:'fasten',status:'ORDER_DETERMINED_PATH_UNVERIFIED'}],prerequisites_by_piece:{BOARD:['PIER'],NAIL:['BOARD'],HELD:['BOARD']},phase_by_piece:{HELD:'Walls'},blocked_piece_ids:['HELD'],issues:[{member_ids:['HELD'],reason:'Closed joints prevent the checked translation.'}]};
const options={variant:'top-entry',parts},view=A.createView(report,options);
assert.equal(view.eventCount,3);assert.equal(view.orderedPieceCount,4);assert.equal(view.blockedPieceCount,1);assert.equal(view.rows.find(row=>row.id==='HELD').sequence,null);assert.equal(view.rows.find(row=>row.id==='NAIL').prerequisites[0],'BOARD');assert.equal(view.rows.find(row=>row.id==='PIER-BELOW').sequence,1);assert.equal(view.motionVerified,false);
assert.throws(()=>A.createView(report,{...options,parametric:true}),/saved design/);
assert.throws(()=>A.createView(report,{...options,variant:'baseline'}),/Removable joinery/);
assert.throws(()=>A.createView(report,{...options,parts:[...parts,{id:'NEW-NAIL'}]}),/current components/);
assert.throws(()=>A.createView({...report,motionVerified:true},options),/qualification/);
const omitted=structuredClone(report);omitted.blocked_piece_ids=[];assert.throws(()=>A.createView(omitted,options),/missing current/);
const duplicate=structuredClone(report);duplicate.installation_events[1].member_ids.push('PIER');assert.throws(()=>A.createView(duplicate,options),/Repeated/);
assert(A.csv(view).includes('"NAIL","Nail","Walls","fasten","BOARD"'));
const paired=structuredClone(report);paired.installation_events=[paired.installation_events[0],{sequence:2,member_ids:['BOARD','NAIL'],phase:'Prepared frame',kind:'place',status:'ORDER_DETERMINED_PATH_UNVERIFIED',coordinated_group_id:'prepared-pair',preparation_step_ids:['prepare-pair']}];paired.coordinated_groups=[{id:'prepared-pair',kind:'coordinated_placement',member_ids:['BOARD','NAIL'],preparation_step_ids:['prepare-pair'],qualifications:['Lifting remains unresolved.']}];paired.preparation_steps=[{id:'prepare-pair',member_ids:['BOARD','NAIL'],required_before_group_id:'prepared-pair',instruction:'Prepare the two separate components before placement.',status:'SCOPED_JOINT_PREPARATION_VERIFIED'}];
const pairedView=A.createView(paired,options);assert.equal(pairedView.coordinatedGroupCount,1);assert.equal(pairedView.rows.find(row=>row.id==='BOARD').sequence,2);assert.deepEqual(pairedView.rows.find(row=>row.id==='BOARD').placeWith,['NAIL']);assert.match(A.csv(pairedView),/Lifting remains unresolved/);
const unprepared=structuredClone(paired);unprepared.preparation_steps=[];assert.throws(()=>A.createView(unprepared,options),/preparation records/);
for(const modification of [step=>step.member_ids=['BOARD'],step=>step.instruction='',step=>step.status='UNVERIFIED']){const invalid=structuredClone(paired);modification(invalid.preparation_steps[0]);assert.throws(()=>A.createView(invalid,options),/preparation records/);}
console.log('Assembly schedule guards, individual fasteners, continuous columns, explicit coordinated placements and unresolved steps: PASS');
// TIMESTAMP END 2026-11-09T08:35:08-05:00 | REVISION R000001
