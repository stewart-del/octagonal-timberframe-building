// TIMESTAMP START 2026-11-08T22:10:22-05:00 | REVISION R000002
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const physical=require('../src/physical-parts.js'),{featureEdges}=require('../src/edge-measurements.js');
const sub=(a,b)=>a.map((v,i)=>v-b[i]),add=(a,b)=>a.map((v,i)=>v+b[i]),mul=(a,s)=>a.map(v=>v*s),dot=(a,b)=>a.reduce((n,v,i)=>n+v*b[i],0),length=a=>Math.hypot(...a),unit=a=>mul(a,1/(length(a)||1));
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const source=fs.readFileSync('src/viewer.template.html','utf8'),reference={fallbackFeatureCache:new Map(),MODEL_CONTEXT:{parametric:true},OctagonPhysicalParts:physical,featureEdges,vsub:sub,vadd:add,vmul:mul,dot,length};
vm.createContext(reference);vm.runInContext(source.slice(source.indexOf('function fallbackSegmentIndex('),source.indexOf('function drawFallback()')),reference);
function recording(){let path=[];const events=[];return {events,setTransform(){},fillRect(){events.length=0;},beginPath(){path=[];},moveTo(x,y){path.push([x,y]);},lineTo(x,y){path.push([x,y]);},closePath(){},fill(){events.push({kind:'fill',path:path.map(p=>p.slice()),style:this.fillStyle});},stroke(){events.push({kind:'stroke',path:path.map(p=>p.slice()),style:this.strokeStyle,width:this.lineWidth});}};}
function target(){const surfaceContext=recording(),surface={getContext:()=>surfaceContext},visible={presented:[],setTransform(){},drawImage(){this.presented.push(surfaceContext.events.slice());}};return {visible,surface,surfaceContext};}
function options(parts,extra={}){return {parts,width:400,height:400,dpr:1,isShown:p=>p.shown!==false,offset:p=>p.offset||[0,0,0],opacity:p=>p.alpha??1,highlighted:p=>!!p.selected,edges:true,lineWidth:1,featureEdges,
 project:p=>p[2]<-9.9995?null:{x:200+p[0]*12,y:200-p[1]*12,distance:Math.hypot(p[0]-4,p[1]-7,p[2]+10)},
 fillStyle:(p,n,highlighted,alpha)=>{const normal=unit(n),key=Math.max(0,dot(normal,unit([-.4,.8,.5]))),fill=Math.max(0,dot(normal,unit([.7,.3,-.6]))),light=Math.min(1.2,.56+.64*key+.18*fill);return p.id+':'+(highlighted?[.12,.62,.75]:[.6,.4,.2]).map(c=>Math.round(Math.max(0,Math.min(1,(c*.72+.28)*light))*255)).join(',')+':'+alpha;},
 strokeStyle:(highlighted,alpha)=>highlighted+':'+alpha,...extra};}
function legacy(o){const paint=recording(),faces=[];for(const part of o.parts){if(!o.isShown(part))continue;const offset=o.offset(part);for(const tri of part.triangles||[]){const points=tri.map(i=>add(part.vertices[i],offset)),projected=points.map(o.project);if(projected.some(p=>!p))continue;faces.push({part,tri,projected,normal:unit(cross(sub(points[1],points[0]),sub(points[2],points[0]))),depth:projected.reduce((n,p)=>n+p.distance,0)/3});}}
 faces.sort((a,b)=>b.depth-a.depth);for(const face of faces){const {part,tri,projected}=face,alpha=o.opacity(part),highlighted=o.highlighted(part);paint.beginPath();paint.moveTo(projected[0].x,projected[0].y);for(let i=1;i<3;i++)paint.lineTo(projected[i].x,projected[i].y);paint.closePath();paint.fillStyle=o.fillStyle(part,face.normal,highlighted,alpha);paint.fill();if(o.edges||highlighted){paint.strokeStyle=o.strokeStyle(highlighted,alpha);paint.lineWidth=o.lineWidth;for(const [a,b] of reference.fallbackFaceEdges(part,tri)){const pa=o.project(add(a,o.offset(part))),pb=o.project(add(b,o.offset(part)));if(!pa||!pb)continue;paint.beginPath();paint.moveTo(pa.x,pa.y);paint.lineTo(pb.x,pb.y);paint.stroke();}}}return paint.events;}
function equivalent(actual,expected){assert.equal(actual.length,expected.length,'Every painted triangle and clipped true edge must remain present');for(let i=0;i<actual.length;i++){const a=actual[i],b=expected[i];assert.equal(a.kind,b.kind,'Painter operation '+i);assert.equal(a.style,b.style,'Rounded surface lighting '+i);assert.equal(a.width,b.width);assert.equal(a.path.length,b.path.length);for(let j=0;j<a.path.length;j++)for(let k=0;k<2;k++)assert(Math.abs(a.path[j][k]-b.path[j][k])<1e-8,`Projected vertex/edge mismatch ${i}/${j}/${k}: ${a.path[j][k]} vs ${b.path[j][k]}`);}}
const prototype={vertices:[[.13,.27,.39],[1.17,.09,.22],[.21,1.43,.31],[.19,.24,1.37]],triangles:[[0,2,1],[0,1,3],[0,3,2],[1,2,3]]};
function instance(id,matrix){return physical.hydrate({id,mesh_instance:{prototype:'test',transform:matrix}}, {test:prototype});}
const identity=[[1,0,0,0],[0,1,0,0],[0,0,1,0]];
async function main(){
 const a=.42,c=Math.cos(a),s=Math.sin(a),ordinary={id:'ordinary',vertices:prototype.vertices.map(p=>p.slice()),triangles:prototype.triangles,offset:[.1,.2,.3]},rotated=instance('rotated',[[c,-s,0,3],[s,c,0,-2],[0,0,1,.4]]),reflected=instance('reflected',[[-1,0,0,-2],[0,1,0,1],[0,0,1,.2]]),scaled=instance('scaled',[[1.3,0,0,2],[0,.7,0,3],[0,0,1.4,1]]);
 rotated.offset=[.2,-.1,.4];rotated.selected=true;scaled.alpha=.35;
 const sample=[ordinary,rotated,reflected,scaled],capture=target(),renderer=physical.createCanvasRenderer(capture.visible,{createSurface:()=>capture.surface,sliceMs:1000}),o=options(sample),expected=legacy(o);
 assert.equal(await renderer.render(o),true);equivalent(capture.visible.presented[0],expected);assert.equal(renderer.stats.faces,16);assert.equal(renderer.stats.projectedVertices,16);assert.equal(renderer.stats.completed,1);assert.equal(renderer.stats.pending,false);
 // Vertex and detail replacements invalidate both normals and exact clipped edges.
 ordinary.vertices=ordinary.vertices.map(p=>[p[0]+.3,p[1]+.2,p[2]]);ordinary.triangles=ordinary.triangles.slice(0,3);assert.equal(await renderer.render(o),true);equivalent(capture.visible.presented[1],legacy(o));
 let analyses=0;const shared=Array.from({length:2200},(_,i)=>({id:'shared-'+i,mesh_instance:{prototype:'test',transform:identity.map(row=>row.slice())},instancePrototype:prototype,triangles:prototype.triangles}));
 for(const part of shared)Object.defineProperty(part,'vertices',{get:()=>{throw Error('Rigid rendering must not expand world vertices');}});
 const sharedTarget=target(),phases=new Set();let tick=0,sharedRenderer;
 sharedRenderer=physical.createCanvasRenderer(sharedTarget.visible,{createSurface:()=>sharedTarget.surface,clock:()=>tick++,sliceMs:5,schedule:async()=>{phases.add(sharedRenderer.stats.phase);await Promise.resolve();}});
 await sharedRenderer.render(options(shared,{featureEdges:(v,t)=>{analyses++;return featureEdges(v,t);}}));
 assert.equal(analyses,1,'All copies share one prototype edge analysis');assert.equal(sharedRenderer.stats.faces,8800);assert.equal(sharedRenderer.stats.projectedVertices,8800);assert(sharedRenderer.stats.workingFaceBytes<=8800*24);assert(sharedRenderer.stats.yields>0);assert.deepEqual([...phases].sort(),['gathering','painting','sorting']);
 const actualOrder=sharedTarget.visible.presented[0].filter(e=>e.kind==='fill').map(e=>e.style.split(':')[0]);
 const bareShared=Array.from({length:2200},(_,i)=>({id:'shared-'+i,vertices:prototype.vertices,triangles:prototype.triangles}));
 assert.deepEqual(actualOrder,legacy(options(bareShared,{edges:false})).map(e=>e.style.split(':')[0]),'Multi-chunk merge keeps exact painter depth and stable part/triangle ties');
 // A cancelled job may resume, but it must not present or change the newer state.
 let cancelTick=0;const pending=[],cancelTarget=target(),cancelRenderer=physical.createCanvasRenderer(cancelTarget.visible,{createSurface:()=>cancelTarget.surface,clock:()=>cancelTick++,sliceMs:1,schedule:()=>new Promise(resolve=>pending.push(resolve))});
 const obsolete=cancelRenderer.render(options([ordinary]));assert.equal(pending.length,1);cancelRenderer.cancel();const current=cancelRenderer.render(options([ordinary]));const currentGeneration=cancelRenderer.stats.generation;assert.equal(cancelRenderer.stats.pending,true);
 pending.shift()();assert.equal(await obsolete,false);assert.equal(cancelRenderer.stats.generation,currentGeneration);assert.equal(cancelRenderer.stats.pending,true);assert.equal(cancelTarget.visible.presented.length,0);
 let completed=false;current.then(()=>{completed=true;});for(let i=0;!completed&&i<1000;i++){if(pending.length)pending.shift()();await Promise.resolve();await Promise.resolve();}assert(completed,'Cooperative current frame must complete');assert.equal(await current,true);assert.equal(cancelTarget.visible.presented.length,1);assert.equal(cancelRenderer.stats.completed,1);assert.equal(cancelRenderer.stats.pending,false);
 // Preserve the old near-plane rule; reject only triangles wholly offscreen.
 const clippedTarget=target(),clipped=physical.createCanvasRenderer(clippedTarget.visible,{createSurface:()=>clippedTarget.surface}),outside={id:'outside',vertices:[[100,0,0],[101,0,0],[100,1,0]],triangles:[[0,1,2]]},near={id:'near',vertices:[[0,0,-10],[1,0,0],[0,1,0]],triangles:[[0,1,2]]},crossing={id:'crossing',vertices:[[-30,0,0],[30,0,0],[0,2,0]],triangles:[[0,1,2]]};
 await clipped.render(options([outside,near,crossing]));assert.equal(clipped.stats.faces,1);equivalent(clippedTarget.visible.presented[0],legacy(options([crossing])));
// TIMESTAMP START 2026-11-10T14:05:02+00:00 | REVISION R000006
 assert(source.includes('canvasRenderer.stats.generation===frameGeneration'),'Viewer overlays must reject a superseded completion');
 const requestCode=source.slice(source.indexOf('function requestRender('),source.indexOf('// TIMESTAMP END 2026-11-10T13:53:58+00:00 | REVISION R000003',source.indexOf('function requestRender(')));
 let cancellations=0,queued=0;const context={requested:false,sceneVersion:0,canvasRenderer:{cancel(){cancellations++;}},requestAnimationFrame(){queued++;},render(){},setTimeout:()=>1,clearTimeout(){}};
 require('node:vm').runInNewContext(requestCode,context);context.requestRender();context.requestCameraRender();
 assert.equal(cancellations,2,'Even a queued camera frame cancels stale canvas work');assert.equal(queued,1);assert.equal(context.sceneVersion,1,'Camera changes preserve the scene cache');
// TIMESTAMP END 2026-11-10T14:05:02+00:00 | REVISION R000006
 console.log(JSON.stringify({status:'PASS',ordinaryAndTransformedTriangles:16,sharedInstances:2200,stableSortedFaces:8800,prototypeEdgeAnalyses:analyses,cooperativePhases:[...phases],cancellation:true,nearPlaneAndScreenRejection:true}));
}
main().catch(error=>{console.error(error);process.exitCode=1;});
// TIMESTAMP END 2026-11-08T22:10:22-05:00 | REVISION R000002
