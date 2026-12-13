// TIMESTAMP START 2026-11-10T13:28:50+00:00 | REVISION R000001
(function(root){
'use strict';
// An exploded diagram follows the recorded order; it is not a collision proof.
function create(report,parts){
 const byId=new Map(parts.map(p=>[p.id,p])),tracks=new Map(),anchors=new Set(['FLOOR-CENTRAL-HUB','PIER-C','PIER-C-BELOW']);
 const steps=report.installation_events.slice().reverse().filter(step=>step.member_ids.some(id=>!anchors.has(id)));
 steps.forEach((step,index)=>{
  // Prepared subassemblies and continuous columns translate together.
  const owners=step.member_ids.map(id=>byId.get(id));
  if(owners.some(p=>!p))throw Error('Unknown component in ordered diagram');
  const owner=owners.find(p=>!p.is_fastener)||owners[0],center=owner.center||owner.label_position||[0,0,0];
  const axis=owner.removal_normal||owner.exploded_offset||[center[0],Math.max(.5,center[1]*.5),center[2]],length=Math.hypot(...axis)||1;
  const delta=axis.map(x=>x/length*3);
  for(const id of step.member_ids){if(anchors.has(id))continue;if(tracks.has(id))throw Error('Repeated ordered component');tracks.set(id,{index,delta});}
 });
 const clamp=p=>Math.max(0,Math.min(1,Number.isFinite(p)?p:0));
 function offset(id,p){const track=tracks.get(id);if(!track)return [0,0,0];const t=clamp(clamp(p)*steps.length-track.index);return track.delta.map(x=>x*t);}
 function next(p,direction,predicate=()=>true){
  const position=clamp(p)*steps.length;
  if(direction>0){for(let i=Math.floor(position+1e-9);i<steps.length;i++)if(steps[i].member_ids.some(predicate))return (i+1)/steps.length;return 1;}
  for(let i=Math.ceil(position-1e-9)-1;i>=0;i--)if(steps[i].member_ids.some(predicate))return i/steps.length;
  return 0;
 }
 return {offset,next,count:steps.length,blocked:report.blocked_piece_ids.length,phaseAt:p=>{
  const step=steps[Math.min(steps.length-1,Math.floor(clamp(p)*steps.length))];
  return 'Ordered diagram · '+Math.min(steps.length,Math.floor(clamp(p)*steps.length))+' / '+steps.length+' · '+(step?.phase||'')+'. '+report.blocked_piece_ids.length+' unresolved components stay seated. Movement paths are not verified.';
 }};
}
// TIMESTAMP START 2026-11-10T13:53:58+00:00 | REVISION R000003

// Complete visual playback uses dependency order without claiming verified paths.
function createPlayback(report,parts){
// TIMESTAMP START 2026-12-12T18:40:29-05:00 | REVISION R000001
 if(report.paths&&report.frameSteps)return fittedPlayback(report,parts);
// TIMESTAMP END 2026-12-12T18:40:29-05:00 | REVISION R000001
 const byId=new Map(parts.filter(p=>!p.windowReference).map(p=>[p.id,p]));
 const anchors=new Set(['FLOOR-CENTRAL-HUB','PIER-C','PIER-C-BELOW']),parent=new Map([...byId.keys()].map(id=>[id,id]));
 function find(id){let root=id;while(parent.get(root)!==root)root=parent.get(root);while(id!==root){const next=parent.get(id);parent.set(id,root);id=next;}return root;}
 for(const group of [...report.installation_events,...report.coordinated_groups||[],...report.continuous_groups||[]]){
  const ids=group.member_ids.filter(id=>byId.has(id));for(const id of ids.slice(1))parent.set(find(id),find(ids[0]));
 }
 const phases=new Map(Object.entries(report.phase_by_piece||{})),sequence=new Map();
 report.installation_events.forEach((e,i)=>e.member_ids.forEach(id=>{phases.set(id,e.phase);sequence.set(id,i);}));
 const phaseRank=phase=>{
  const rules=[/Concrete foundations/i,/Floor bearing/i,/joists|blocking/i,/Structural floor/i,/Main posts/i,/Main timber|erection fixture/i,/Cupola framing/i,/Porch cast|Porch framing|Porch roof structure/i,/roof backing/i,/roof sheathing/i,/roof ice|roof ventilation|Main roof$|Porch roof$|Cupola roof/i,/roofing/i,/wall framing/i,/wall sheathing/i,/siding/i,/windows/i,/Finish floor cork/i,/Finish flooring/i];
  const at=rules.findIndex(r=>r.test(phase));return at<0?14:at;
 };
 const nodes=new Map();
 for(const p of byId.values()){
  const id=find(p.id),phase=phases.get(p.id)||p.constructionPhase||p.name||'Building components';
  if(!nodes.has(id))nodes.set(id,{id,member_ids:[],phase,rank:phaseRank(phase),order:sequence.get(p.id)??1e9,out:new Set(),incoming:0});
  const node=nodes.get(id);node.member_ids.push(p.id);node.order=Math.min(node.order,sequence.get(p.id)??1e9);
 }
 function edge(from,to){if(!from||!to||from===to||from.out.has(to))return;from.out.add(to);to.incoming++;}
 const nodeFor=id=>byId.has(id)?nodes.get(find(id)):null;
 // Group barrier nodes avoid expanding each large prerequisite list for every nail.
 for(const [id,members]of Object.entries(report.prerequisite_groups||{})){
  const node={id:'group:'+id,member_ids:[],rank:-1,order:0,out:new Set(),incoming:0};nodes.set(node.id,node);
  for(const member of members)edge(nodeFor(member),node);
 }
 for(const p of byId.values()){
  const node=nodeFor(p.id);
  for(const before of report.prerequisites_by_piece?.[p.id]||[])edge(nodeFor(before),node);
  for(const group of report.prerequisite_groups_by_piece?.[p.id]||[])edge(nodes.get('group:'+group),node);
  if(p.is_fastener)for(const before of [p.parentId,...p.assemblyPrerequisiteWoodIds||[],...p.joint_members||[]])edge(nodeFor(before),node);
 }
 const heap=[],compare=(a,b)=>a.rank-b.rank||a.order-b.order||a.id.localeCompare(b.id);
 function push(node){let i=heap.length;heap.push(node);while(i){const j=(i-1)>>1;if(compare(heap[j],node)<=0)break;heap[i]=heap[j];i=j;}heap[i]=node;}
 function pop(){const top=heap[0],last=heap.pop();if(heap.length){let i=0;while(i*2+1<heap.length){let j=i*2+1;if(j+1<heap.length&&compare(heap[j+1],heap[j])<0)j++;if(compare(last,heap[j])<=0)break;heap[i]=heap[j];i=j;}heap[i]=last;}return top;}
 for(const node of nodes.values())if(!node.incoming)push(node);
 const steps=[],visited=new Set();
 while(heap.length){const node=pop();visited.add(node.id);if(node.member_ids.some(id=>!anchors.has(id)))steps.push(node);for(const next of node.out)if(--next.incoming===0)push(next);}
 if(visited.size!==nodes.size)throw Error('Assembly visualization has a dependency cycle.');
 const tracks=new Map();
 steps.forEach((step,index)=>{
  const owner=step.member_ids.map(id=>byId.get(id)).find(p=>!p.is_fastener)||byId.get(step.member_ids[0]);
  const center=owner.center||owner.label_position||[0,0,0],axis=owner.removal_normal||owner.exploded_offset||[center[0],Math.max(.5,center[1]*.5),center[2]],length=Math.hypot(...axis)||1,delta=axis.map(x=>x/length*3);
  for(const id of step.member_ids)if(!anchors.has(id))tracks.set(id,{index,delta});
 });
 const clamp=p=>Math.max(0,Math.min(1,Number.isFinite(p)?p:0));
 const position=(p,mode)=>clamp(mode==='assembly'?p:1-p)*steps.length;
 function offset(id,p,mode){const track=tracks.get(id);if(!track)return [0,0,0];const t=1-clamp(position(p,mode)-track.index);return track.delta.map(x=>x*t);}
 function shown(id,p,mode){if(mode!=='assembly'||anchors.has(id))return true;const track=tracks.get(id);return !!track&&position(p,mode)>track.index;}
 function next(p,direction,mode,predicate=()=>true){
  const forward=mode==='assembly'?direction:-direction,at=position(p,mode);let target=forward>0?steps.length:0;
  if(forward>0){for(let i=Math.floor(at+1e-9);i<steps.length;i++)if(steps[i].member_ids.some(predicate)){target=i+1;break;}}
  else for(let i=Math.ceil(at-1e-9)-1;i>=0;i--)if(steps[i].member_ids.some(predicate)){target=i;break;}
  return mode==='assembly'?target/steps.length:1-target/steps.length;
 }
 function phaseAt(p,mode){const at=position(p,mode),step=steps[Math.min(steps.length-1,Math.floor(at))];return (mode==='assembly'?'Assembly':'Disassembly')+' · '+Math.round(clamp(p)*100)+'% · '+(step?.phase||'Complete')+'. Visual sequence; movement paths are not verified.';}
 return {offset,shown,next,phaseAt,count:steps.length,steps,tracks,anchors};
}
// TIMESTAMP START 2026-12-12T18:40:29-05:00 | REVISION R000001
// Every installation has exactly one mirrored withdrawal. Keep a common
// parameter along each coordinated stroke so neighboring joints stay paired.
// TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
// Only the strip currently being laid or lifted has dynamic geometry.
// Clip each face, sharing edge intersections so no triangulation seams appear.
function appliedSurface(part,fraction){
 if(fraction>=1)return part;
 const v=part.vertices,lo=[Infinity,Infinity,Infinity],hi=lo.map(x=>-x);
 for(const p of v)for(let i=0;i<3;i++){lo[i]=Math.min(lo[i],p[i]);hi[i]=Math.max(hi[i],p[i]);}
 const span=hi.map((x,i)=>x-lo[i]),axis=span.indexOf(Math.max(...span));
 const at=lo[axis]+fraction*span[axis],vertices=[],triangles=[],lookup=new Map();
 function vertex(key,point){
  if(!lookup.has(key)){lookup.set(key,vertices.length);vertices.push(point);}
  return lookup.get(key);
 }
 for(const face of part.triangles){
  const ids=[];
  for(let j=0;j<3;j++){
   const a=face[j],b=face[(j+1)%3],u=v[a][axis]-at,w=v[b][axis]-at;
   if(u<=0)ids.push(vertex(a,v[a]));
   if(u*w<0)ids.push(vertex(Math.min(a,b)+'/'+Math.max(a,b),v[a].map((x,i)=>x+(v[b][i]-x)*u/(u-w))));
  }
  for(let j=2;j<ids.length;j++)triangles.push([ids[0],ids[j-1],ids[j]]);
 }
 return {...part,vertices,triangles,faces:triangles,partialSheet:true};
}
function fittedPlayback(report,parts,frameOnly=false){
 const sheets=new Set(frameOnly?[]:report.progressive_application||[]);
// TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
 const known=new Set(parts.map(p=>p.id));
 const steps=frameOnly?report.frameSteps.map(g=>({...g,member_ids:Object.keys(g.paths)})):report.installation_events;
 const tracks=new Map(),chapters=[],seen=new Set(),anchors=new Set();
 let total=0;
 for(const [index,g] of steps.entries()){
  if(!seen.has(g.phase)){chapters.push({phase:g.phase,index});seen.add(g.phase);}
  const span=g.duration||Math.max(.08,Math.min(.58,g.kind==='fasten'?.105:g.member_ids.length>1?.18:.23));
  total+=span;
  for(const id of g.member_ids){
   const path=(frameOnly?g.paths:report.paths)[id];
// TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
   const rolling=sheets.has(id);
   if(!known.has(id)||tracks.has(id)||!path?.length||path.some(v=>v.length!==3||!v.every(Number.isFinite))||
      (rolling?g.kind!=='apply'||g.member_ids.length!==1||path.some(v=>Math.hypot(...v)!==0):Math.hypot(...path.at(-1))<1e-6))throw Error('Invalid path for '+id);
// TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
   tracks.set(id,{index,path});
  }
 }
 if(!frameOnly&&(tracks.size!==known.size||report.physical_ids.some(k=>!tracks.has(k))))throw Error('The fitted sequence requires the saved top-entry model.');
 const zero=[0,0,0],clamp=t=>Math.min(1,Math.max(0,t)),forward=m=>m==='assembly'||m==='frame-build';
 const position=(p,m)=>clamp(forward(m)?p:1-p)*steps.length;
 function offset(id,p,mode){
  const row=tracks.get(id);
  if(!row)return zero;
  const x=row.index+1-position(p,mode);
  if(x<=1e-10)return zero;
  if(x>=1-1e-10)return row.path.at(-1);
  const f=x*row.path.length,i=Math.floor(f),a=i?row.path[i-1]:zero,b=row.path[i];
  return b.map((v,j)=>a[j]+(v-a[j])*(f-i));
 }
 function shown(id,p,mode){
  const row=tracks.get(id);
  return !!row&&position(p,mode)>row.index+1e-10;
 }
 function next(p,direction,mode,filter=()=>true){
  const step=forward(mode)?direction:-direction,at=position(p,mode);
  let idx=step>0?Math.floor(at+1e-9):Math.ceil(at-1e-9)-1;
  for(;idx>=0&&idx<steps.length;idx+=step){
   if(!steps[idx].member_ids.some(filter))continue;
   const fraction=(idx+(step>0?1:0))/steps.length;
   return forward(mode)?fraction:1-fraction;
  }
  return direction>0?1:0;
 }
 function phaseAt(p,mode){
  const at=position(p,mode),i=Math.max(0,Math.min(steps.length-1,forward(mode)?Math.floor(at+1e-9):Math.ceil(at-1e-9)-1)),step=steps[i];
  const end=p>=1-1e-10,phase=end?(forward(mode)?'Fully assembled':'Fully removed'):step.phase;
  return phase+' · '+(end?steps.length:Math.floor(clamp(p)*steps.length+1e-9))+' / '+steps.length+(step.member_ids.length===1&&!end?' · '+step.member_ids[0]:'');
 }
 function go(index,mode){
  return forward(mode)?index/steps.length:1-(index+1)/steps.length;
 }
 function seconds(i,mode){
  const step=steps[forward(mode)?i:steps.length-i-1];
  return step?.duration||(step?.kind==='fasten'?.105:step?.member_ids.length>1?.18:.23);
 }
// TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
 function sheetAt(p,mode){
  const pos=position(p,mode),fraction=pos-Math.floor(pos),step=steps[Math.floor(pos)];
  if(!step||fraction<1e-10||fraction>1-1e-10||!sheets.has(step.member_ids[0]))return null;
  return {id:step.member_ids[0],fraction};
 }
 return {offset,shown,phaseAt,next,chapters,go,steps,count:steps.length,tracks,anchors,seconds,total,frameOnly,sheetAt};
// TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
}
// TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
const api={create,createPlayback,fittedPlayback,appliedSurface};
// TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
// TIMESTAMP END 2026-12-12T18:40:29-05:00 | REVISION R000001
root.OctagonOrderedExplode=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
// TIMESTAMP END 2026-11-10T13:53:58+00:00 | REVISION R000003
})(globalThis);
// TIMESTAMP END 2026-11-10T13:28:50+00:00 | REVISION R000001
