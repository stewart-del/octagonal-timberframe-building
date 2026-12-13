// TIMESTAMP START 2026-11-09T08:59:37-05:00 | REVISION R000002
(function(root){
'use strict';
/* Playback is restricted to one continuously checked erection phase. */
const vector=value=>Array.isArray(value)&&value.length===3&&value.every(Number.isFinite);
const clamp=value=>Math.max(0,Math.min(1,Number.isFinite(value)?value:0));
function create(plan,parts,{variant,parametric=false,modelSourceSha256}={}){
 if(parametric)throw Error('Posts and rails playback applies to the saved design dimensions.');
 if(plan?.schema!=='octagon-frame-assembly-1'||plan.variant!==variant)throw Error('Posts and rails playback applies to the Removable joinery proposal.');
 if(plan.status!=='PASS_SCOPED_PROGRESSIVE_BAY_CANDIDATE'||plan.wholeBuildingReady!==false)throw Error('The checked frame phase is unavailable.');
 if(!modelSourceSha256||plan.modelSourceSha256!==modelSourceSha256)throw Error('The frame sequence does not match this model.');
 const available=new Set(parts.map(part=>part.id)),fixed=new Set(plan.staticActorIds||[]),scope=new Set(plan.scopeActorIds||[]),byId=new Map(),earlier=new Set();
 if(!fixed.size||fixed.size!==plan.staticActorIds.length||scope.size!==plan.scopeActorIds?.length||[...scope].some(id=>!available.has(id))||[...fixed].some(id=>!scope.has(id)))throw Error('The frame sequence has an incomplete component scope.');
 const steps=(plan.steps||[]).map((step,index)=>{
  if(step.sequence!==index+1||!step.memberIds?.length||step.proofSummary?.status!=='PASS'||step.proofSummary?.continuous!==true)throw Error('A frame placement has no continuous movement check.');
  const prior=new Set(step.earlierFrameIds||[]);
  if(prior.size!==earlier.size||[...earlier].some(id=>!prior.has(id)))throw Error('A frame placement is missing earlier installed obstacles.');
  const segments=step.assemblyTranslationSequenceM;
  if(!vector(step.initialOffsetM)||!Array.isArray(segments)||!segments.length||segments.some(delta=>!vector(delta)||Math.hypot(...delta)<=0))throw Error('A frame placement has an invalid translation path.');
  const endpoint=step.initialOffsetM.slice();
  for(const delta of segments)for(let axis=0;axis<3;axis++)endpoint[axis]+=delta[axis];
  if(endpoint.some(value=>Math.abs(value)>1e-9))throw Error('A frame placement does not finish at its modeled position.');
  for(const id of step.memberIds){if(!scope.has(id)||fixed.has(id)||byId.has(id))throw Error('A frame component is repeated or outside the checked scope.');byId.set(id,index);earlier.add(id);}
  return {...step,initialOffsetM:step.initialOffsetM.slice(),assemblyTranslationSequenceM:segments.map(delta=>delta.slice())};
 });
 if(!steps.length||fixed.size+byId.size!==scope.size)throw Error('The checked frame scope is missing a placement.');
 const count=steps.length;
 function localProgress(id,progress){return clamp(progress)*count-byId.get(id);}
 function shown(id,progress){return fixed.has(id)||(byId.has(id)&&localProgress(id,progress)>=-1e-10);}
 function offset(id,progress){
  if(!byId.has(id))return [0,0,0];
  const step=steps[byId.get(id)],local=clamp(localProgress(id,progress)),result=step.initialOffsetM.slice();
  if(local===1)return [0,0,0];
  const travel=local*step.assemblyTranslationSequenceM.length;
  for(const [index,delta]of step.assemblyTranslationSequenceM.entries()){
   const fraction=clamp(travel-index);for(let axis=0;axis<3;axis++)result[axis]+=delta[axis]*fraction;
  }
  return result;
 }
 function next(progress,direction){
  const point=clamp(progress)*count;
  return clamp((direction<0?Math.ceil(point-1e-9)-1:Math.floor(point+1e-9)+1)/count);
 }
 function phaseAt(progress){
  if(clamp(progress)>=1)return 'Posts and rails placed · '+count+' checked placements';
  const index=Math.min(count-1,Math.floor(clamp(progress)*count+1e-10));
  return 'Placement '+(index+1)+' of '+count+' · '+steps[index].memberIds.join(', ');
 }
 return {shown,offset,next,phaseAt,stepCount:count,scopeActorIds:[...scope],staticActorCount:fixed.size,scope:plan.scope,wholeBuildingReady:false};
}
const api={create};root.OctagonFrameAssembly=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof globalThis!=='undefined'?globalThis:this);
// TIMESTAMP END 2026-11-09T08:59:37-05:00 | REVISION R000002
