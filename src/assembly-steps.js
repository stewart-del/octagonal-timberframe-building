// TIMESTAMP START 2026-11-09T08:35:08-05:00 | REVISION R000001
(function(root){
'use strict';
/* A component dependency schedule is separate from checked motion playback. */
function createView(report,{variant,parametric=false,parts=[]}={}){
 if(parametric)throw Error('Assembly steps apply to the saved design dimensions. Reset dimensions to review them.');
 if(report?.schema!=='octagon-assembly-dependencies-1'||report.variant!==variant)throw Error('These assembly steps apply to the Removable joinery proposal. Select that model to review them.');
 if(report.motionVerified!==false||report.wholeBuildingReady!==false)throw Error('Unexpected assembly schedule qualification.');
 const byId=new Map(parts.map(part=>[part.id,part])),physical=new Set(report.physical_ids||[]);
 if(physical.size!==byId.size||[...physical].some(id=>!byId.has(id)))throw Error('The assembly schedule does not match the current components.');
 const events=new Map(),blocked=new Set(report.blocked_piece_ids||[]),reasons=new Map();
 const coordinated=new Map((report.coordinated_groups||[]).map(group=>[group.id,group])),preparation=new Map((report.preparation_steps||[]).map(step=>[step.id,step]));
 if(coordinated.size!==(report.coordinated_groups||[]).length||preparation.size!==(report.preparation_steps||[]).length)throw Error('Repeated assembly preparation or placement group.');
 for(const [index,event]of (report.installation_events||[]).entries()){
  if(event.sequence!==index+1||event.status!=='ORDER_DETERMINED_PATH_UNVERIFIED'||!event.member_ids?.length)throw Error('Invalid numbered assembly step.');
  if(event.coordinated_group_id){
   const group=coordinated.get(event.coordinated_group_id),prep=event.preparation_step_ids||[];
   if(!group||group.kind!=='coordinated_placement'||JSON.stringify([...group.member_ids].sort())!==JSON.stringify([...event.member_ids].sort())||!prep.length||new Set(prep).size!==prep.length||JSON.stringify([...prep].sort())!==JSON.stringify([...(group.preparation_step_ids||[])].sort())||prep.some(id=>{const step=preparation.get(id);return step?.required_before_group_id!==group.id||JSON.stringify([...(step?.member_ids||[])].sort())!==JSON.stringify([...group.member_ids].sort())||typeof step?.instruction!=='string'||!step.instruction.trim()||step.status!=='SCOPED_JOINT_PREPARATION_VERIFIED';}))throw Error('Prepared subassembly placement is missing its component or preparation records.');
  }
  for(const id of event.member_ids){if(!physical.has(id)||events.has(id)||blocked.has(id))throw Error('Repeated or obsolete assembly component.');events.set(id,event);}
 }
 if([...blocked].some(id=>!physical.has(id))||events.size+blocked.size!==physical.size)throw Error('The assembly schedule is missing current components.');
 for(const issue of report.issues||[])for(const id of issue.member_ids||[]){if(!reasons.has(id))reasons.set(id,new Set());const reason=issue.kind==='missing_reference'?'Required component '+issue.missing_id+' is absent from the current model.':issue.reason||'Installation detail unresolved.';reasons.get(id).add(reason);}
 for(const cycle of report.cycles||[])for(const id of cycle.member_ids||[]){if(!reasons.has(id))reasons.set(id,new Set());reasons.get(id).add('The recorded installation dependencies form a cycle.');}
 const groups=report.prerequisite_groups||{};
 function prerequisites(id){
  const explicit=[...(report.prerequisites_by_piece?.[id]||[])];
  for(const groupId of report.prerequisite_groups_by_piece?.[id]||[]){const group=groups[groupId],members=Array.isArray(group)?group:group?.member_ids||[];explicit.push((group?.name||group?.label||groupId.replaceAll('-',' '))+' ('+members.length+' components)');}
  return explicit;
 }
 const rows=[...physical].map(id=>{
  const part=byId.get(id),event=events.get(id),group=coordinated.get(event?.coordinated_group_id),prepare=group?(group.preparation_step_ids||[]).map(key=>preparation.get(key)):[],placeWith=group?group.member_ids.filter(member=>member!==id):[];
  const qualified=group?['Place together with '+placeWith.join(', ')+'.',...prepare.map(step=>step.instruction),...(group.qualifications||[]),'Complete assembly movement remains unverified.'].join(' '):'Movement path not yet verified.';
  return {id,name:part.name||event?.name||id,sequence:event?.sequence??null,phase:event?.phase||report.phase_by_piece?.[id]||'Unresolved installation',kind:event?.kind||'',prerequisites:prerequisites(id),placeWith,status:event?'Order determined':'Needs resolution',reason:event?qualified:[...(reasons.get(id)||['Waiting for an earlier unresolved component.'])].join(' ')};
 });
 rows.sort((a,b)=>(a.sequence??Infinity)-(b.sequence??Infinity)||a.id.localeCompare(b.id,undefined,{numeric:true}));
 return {rows,phases:[...new Set(rows.map(row=>row.phase))],eventCount:report.installation_events.length,orderedPieceCount:events.size,blockedPieceCount:blocked.size,physicalPieceCount:physical.size,coordinatedGroupCount:coordinated.size,motionVerified:false};
}
function csv(view){
 const cell=value=>'"'+String(value??'').replaceAll('"','""')+'"';
 return [['Step','Component','Name','Phase','Action','Install after','Order status','Movement or unresolved detail'],...view.rows.map(row=>[row.sequence,row.id,row.name,row.phase,row.kind,row.prerequisites.join(' | '),row.status,row.reason])].map(row=>row.map(cell).join(',')).join('\r\n');
}
const api={createView,csv};root.OctagonAssemblySteps=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof globalThis!=='undefined'?globalThis:this);
// TIMESTAMP END 2026-11-09T08:35:08-05:00 | REVISION R000001
