// TIMESTAMP START 2026-12-12T18:40:29-05:00 | REVISION R000001
'use strict';
const fs=require('node:fs');
function loops(polys,eps=2e-8){
 const pts=[],pool=new Map(),keys=new Map();
 function get(p){let u=Math.round(p[0]/eps),v=Math.round(p[1]/eps);for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){const k=pool.get((u+i)+','+(v+j));if(k!=null&&Math.hypot(pts[k][0]-p[0],pts[k][1]-p[1])<eps)return k}pool.set(u+','+v,pts.length);pts.push(p);return pts.length-1}
 function link(a,b){if(a===b)return;const rev=b+':'+a;if(keys.has(rev))keys.delete(rev);else keys.set(a+':'+b,[a,b])}
 for(let poly of polys){let ids=poly.map(get);ids.forEach((a,i)=>link(a,ids[(i+1)%ids.length]))}
 const edges=[...keys.values()];keys.clear();
 for(let [a,b] of edges){
  const [x,y]=pts[a],dx=pts[b][0]-x,dy=pts[b][1]-y,len=Math.hypot(dx,dy),along=[];
  for(let i=0;i<pts.length;i++){if(i===a||i===b)continue;const u=pts[i][0]-x,v=pts[i][1]-y;if(Math.abs(dx*v-dy*u)>eps*len)continue;const d=(u*dx+v*dy)/len;if(d>eps/2&&d<len-eps/2)along.push([d,i])}
  for(let [,i] of along.sort((p,q)=>p[0]-q[0])){link(a,i);a=i}link(a,b)
 }
 const out=[],next=new Map(keys.values());if(next.size!==keys.size)throw Error('Non-manifold contour');
 while(next.size){let i=next.keys().next().value,p=[],a=i;do{if(!next.has(a))throw Error('Broken contour '+pts[a]);p.push(pts[a]);const n=next.get(a);next.delete(a);a=n}while(a!==i);
 let changed=true;while(changed&&p.length>2){changed=false;for(let j=0;j<p.length;j++){let [x,y]=p[j],[a,b]=p[(j+p.length-1)%p.length],[c,d]=p[(j+1)%p.length];if(Math.abs((a-x)*(d-y)-(c-x)*(b-y))<eps*Math.hypot(a-c,b-d)){p.splice(j,1);changed=true;break}}}
 if(p.length>=3)out.push(p);
 }return out;
}
function area(p){return p.reduce((s,[x,y],i)=>{const [u,v]=p[(i+1)%p.length];return s+(x*v-y*u)/2},0)}
function surface(parts){
 const polys=[];
 for(const part of parts)for(const tri of part.triangles){
 const q=tri.map(i=>part.vertices[i]);if(q.every(p=>Math.abs(p[1])<1e-8)){const poly=q.map(([x,y,z])=>[x,z]);if(area(poly)<0)poly.reverse();polys.push(poly)}}
 return loops(polys)
}
function clip(poly,dx,dy,r){
 const out=[];
 let a=poly.at(-1);if(!a)return out;
 let m=a[0]*dx+a[1]*dy-r;
 for(const b of poly){let n=b[0]*dx+b[1]*dy-r;if((n>0)!==(m>0)){const t=m/(m-n);out.push([a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])])}if(n<=0)out.push(b);m=n;a=b}
 return out
}
function hexLayout(outline,angle=Math.PI/8,centerIn=2.5625){
 const I=.0254,w=5.125*I,c=centerIn*I,max=48*I,boards=[],rmax=Math.max(...outline.map(p=>Math.hypot(...p)));
 const range=(q,u,v)=>{let proj=q.map(([x,y])=>x*u+y*v);return [Math.min(...proj),Math.max(...proj)]};
 const cut=(q,u,v,a,b)=>clip(clip(q,u,v,b),-u,-v,-a);
 function add(q,ring,side,u,v){
  const [a,b]=range(q,u,v),[i,o]=range(q,-v,u);
  const areaM2=area(q);if(areaM2<=1e-10)throw Error("Bad piece");
  if(b-a>max+1e-8||o-i>w+1e-8)throw Error('Stock exceeded');
  boards.push({q,ring,side,u,v,lengthIn:(b-a)/I,widthIn:(o-i)/I,areaM2})
 }
 let hub=outline;
 const prev=Array.from({length:6},()=>[]);
 for(let k=0;k<6;k++)hub=clip(hub,Math.cos(angle+k*Math.PI/3),Math.sin(angle+k*Math.PI/3),c);
 add(hub,0,0,-Math.sin(angle),Math.cos(angle));
 for(let ring=1; c+(ring-1)*w<rmax;ring++)for(let side=0;side<6;side++){
  const t=angle+side*Math.PI/3,x=Math.cos(t),y=Math.sin(t),u=-y,v=x,s=1/Math.sqrt(3);
  let p=cut(outline,x,y,c+(ring-1)*w,c+ring*w);
  p=clip(clip(p,u-x*s,v-y*s,0),-u-x*s,-v-y*s,0);
  const seams=[];
  for(const q of loops([p])){
   const [a,b]=range(q,u,v),len=b-a;
   if(len<=max+1e-8){add(q,ring,side,u,v);continue}
   let best;
   for(let count=Math.ceil(len/max);count<=Math.ceil(len/max)+1;count++){
    const span=len/count;
    for(let off=0;off<=24;off++)for(const sign of (off?[1,-1]:[1])){
     const shift=sign*off*I;
     if(span+Math.abs(shift)>max+1e-9||span-Math.abs(shift)<8*I)continue;
     const ends=Array.from({length:count-1},(_,i)=>a+(i+1)*span+shift);
     const stagger=Math.min(12*I,...ends.flatMap(t=>prev[side].map(s=>Math.abs(s-t))));
     const cutAt=[a,...ends,b],sec=[];
     for(let j=0;j<count;j++)sec.push(...loops([cut(q,u,v,cutAt[j],cutAt[j+1])]));
     if(sec.length!==count)continue;
     const shortest=Math.min(...sec.map(e=>area(e)/w/I));
     const score=Math.min(shortest,16)*.5+stagger/I-count*.6-Math.abs(shift)*.12/I;
     if(!best||score>best.score)best={score,ends,sec}
    }
   }
   if(!best)throw Error('No finite cut plan');
   for(const piece of best.sec)add(piece,ring,side,u,v);
   seams.push(...best.ends);
  }
  prev[side]=seams;
 }
 const diff=area(outline)-boards.reduce((s,b)=>s+b.areaM2,0);if(Math.abs(diff)>1e-7)throw Error('Lost area '+diff);
 return boards;
}
function triangulate(poly){
 const triangles=[],refs=poly.map((_,i)=>i),turn=([a,b],[c,d],[e,f])=>(c-a)*(f-b)-(d-b)*(e-a);
 while(refs.length>2){let ok=false;
  for(let j=0;j<refs.length;j++){
   const a=refs[(j+refs.length-1)%refs.length],b=refs[j],c=refs[(j+1)%refs.length];
   if(turn(poly[a],poly[b],poly[c])<1e-13)continue;
   if(refs.some(i=>i!==a&&i!==b&&i!==c&&[[a,b],[b,c],[c,a]].every(([u,v])=>turn(poly[u],poly[v],poly[i])>=-1e-12)))continue;
   triangles.push([a,b,c]);refs.splice(j,1);ok=true;break
  }
  if(!ok)throw Error('Check polygon');
 }
 return triangles
}
function prism(q,lo,hi){
 const m=q.length,vertices=[lo,hi].flatMap(y=>q.map(([x,z])=>[x,y,z])),triangles=[];
 for(const [a,b,c]of triangulate(q)){triangles.push([a,b,c],[a+m,c+m,b+m])}
 for(let i=0;i<m;i++){let j=(i+1)%m;triangles.push([i,i+m,j],[j,i+m,j+m])}
 return {vertices,triangles}
}

function finish(parts){
 const old=parts.filter(p=>p.id.startsWith('FLOOR-BAMBOO-BOARD-'));
 if(old.length!==412)throw Error('Finish scope changed');
 const contours=surface(old);
 if(contours.length!==1)throw Error('Review post clearances');
 const {schematic,schematicKind,group,material,floorRole,displayRole,flooringProduct}=old[0];
 const palette=[[.77,.54,.29],[.84,.63,.36],[.8,.565,.314],[.72,.49,.266],[.805,.59,.335],[.88,.66,.39]];
 const boards=hexLayout(contours[0],5*Math.PI/24,2.5625);
 return boards.map((p,i)=>{
  const id='FLOOR-BAMBOO-HEX-'+String(i+1).padStart(3,'0');
  const mesh=prism(p.q,-.009525,0),center=[0,-.0047625,0];
  for(const [x,z] of p.q){center[0]+=x/p.q.length;center[2]+=z/p.q.length}
  if(p.lengthIn>48.000001||p.widthIn>5.125001)throw Error(id);
  return {id,name:p.ring?'Bamboo · ring '+p.ring+' · side '+(p.side+1)+' · '+(i+1):'Bamboo · center hexagon',
    schematic,schematicKind,group,material,floorRole,displayRole,is_timber:false,color:palette[(p.ring+2*p.side+i%3)%6],
    ...mesh,center,volumeM3:p.areaM2*.009525,underground:false,displayOpacity:1,
    exploded_offset:[0,1.8,0],removal_normal:[0,1,0],stock_frame:{axis:[p.u,0,p.v],width:[-p.v,0,p.u],depth:[0,1,0]},
    flooringProduct:{...flooringProduct,installation:'Pattern study. Confirm cut-end joinery with the supplier.'},
    proposedCutLengthIn:p.lengthIn,proposedCutWidthIn:p.widthIn,row:p.ring,ring:p.ring,side:p.side,
    factoryJointGeometry:'Mitered plank envelopes. Factory click profiles on cut edges are unspecified.',
    installation:'Center out over straight cork strips. Perimeter clearance follows the source layout.',
    status:'Proposed parquet layout. Attachment detail pending.'}
 });
}
if(require.main===module)process.stdout.write(JSON.stringify(finish(JSON.parse(fs.readFileSync(process.argv[2])).parts)));
module.exports={finish};
// TIMESTAMP END 2026-12-12T18:40:29-05:00 | REVISION R000001
