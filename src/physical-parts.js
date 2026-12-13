// TIMESTAMP START 2026-11-05T04:29:18+00:00 | REVISION R000022
(function(root){
'use strict';
function hydrate(part,prototypes){
 if(!part.mesh_instance)return part;
 const instance=part.mesh_instance,prototype=prototypes[instance.prototype];
 if(!prototype||!prototype.vertices?.length||!prototype.triangles?.length)throw Error('Missing physical prototype '+instance.prototype);
 const matrix=instance.transform;
 if(matrix.length!==3||matrix.some(row=>row.length!==4||row.some(n=>!Number.isFinite(n))))throw Error('Invalid physical transform '+part.id);
 let vertices;
// TIMESTAMP START 2026-11-05T09:01:08+00:00 | REVISION R000039
 const result={...(prototype.fastener_spec&&!part.fastener_spec?{fastener_spec:prototype.fastener_spec}:{}),...part,triangles:prototype.triangles,faces:prototype.triangles};
// TIMESTAMP END 2026-11-05T09:01:08+00:00 | REVISION R000039
 Object.defineProperty(result,'instancePrototype',{value:prototype});
 Object.defineProperty(result,'vertices',{enumerable:true,get:()=>vertices??(vertices=prototype.vertices.map(v=>matrix.map(row=>row[0]*v[0]+row[1]*v[1]+row[2]*v[2]+row[3])))});
 return result;
}
// TIMESTAMP START 2026-11-08T21:51:01-05:00 | REVISION R000001
const prototypeDrawingEdges=new WeakMap(),instanceDrawingEdges=new WeakMap();
function triangleBuffer(part){
 const vertices=part.vertices||[],triangles=part.triangles||[],values=new Float32Array(triangles.length*18);let at=0;
 for(const triangle of triangles){
  const a=vertices[triangle[0]],b=vertices[triangle[1]],c=vertices[triangle[2]];if(!a||!b||!c)continue;
  const ab0=b[0]-a[0],ab1=b[1]-a[1],ab2=b[2]-a[2],ac0=c[0]-a[0],ac1=c[1]-a[1],ac2=c[2]-a[2];
  let n0=ab1*ac2-ab2*ac1,n1=ab2*ac0-ab0*ac2,n2=ab0*ac1-ab1*ac0;const scale=1/(Math.hypot(n0,n1,n2)||1);n0*=scale;n1*=scale;n2*=scale;
  for(let corner=0;corner<3;corner++){const point=vertices[triangle[corner]];values[at++]=point[0];values[at++]=point[1];values[at++]=point[2];values[at++]=n0;values[at++]=n1;values[at++]=n2;}
 }
 return at===values.length?values:values.subarray(0,at);
}
// TIMESTAMP START 2026-11-08T22:10:22-05:00 | REVISION R000002
function createCanvasRenderer(context,{clock=()=>performance.now(),schedule=()=>new Promise(resolve=>setTimeout(resolve,0)),sliceMs=8,createSurface}={}){
 const meshes=new WeakMap(),emptyEdges=new Float64Array(0);let generation=0,surface=null;
 const stats={pending:false,completed:0,generation:0,parts:0,faces:0,projectedVertices:0,yields:0,phase:'idle'};
 function cancel(){generation++;stats.generation=generation;if(stats.pending){stats.pending=false;stats.phase='cancelled';}}
 function rigid(matrix){return matrix.every((a,i)=>matrix.every((b,j)=>Math.abs(a[0]*b[0]+a[1]*b[1]+a[2]*b[2]-(i===j?1:0))<1e-10));}
 function determinant(m){return m[0][0]*(m[1][1]*m[2][2]-m[1][2]*m[2][1])-m[0][1]*(m[1][0]*m[2][2]-m[1][2]*m[2][0])+m[0][2]*(m[1][0]*m[2][1]-m[1][1]*m[2][0]);}
 function meshFor(part,options){
  const matrix=part.mesh_instance?.transform,shared=matrix&&rigid(matrix),owner=shared?part.instancePrototype:part;
  if(!owner)throw Error('Missing physical prototype '+part.mesh_instance.prototype);
  const vertices=owner.vertices||[],triangles=owner.triangles||[],edgeSource=shared?null:options.cachedEdges?.(part);let mesh=meshes.get(owner);
  if(!mesh||mesh.vertices!==vertices||mesh.triangles!==triangles||mesh.edgeSource!==edgeSource){
   const normals=new Float64Array(triangles.length*3);
   for(let i=0;i<triangles.length;i++){const triangle=triangles[i],a=vertices[triangle[0]],b=vertices[triangle[1]],c=vertices[triangle[2]];if(!a||!b||!c)continue;const ab0=b[0]-a[0],ab1=b[1]-a[1],ab2=b[2]-a[2],ac0=c[0]-a[0],ac1=c[1]-a[1],ac2=c[2]-a[2];let x=ab1*ac2-ab2*ac1,y=ab2*ac0-ab0*ac2,z=ab0*ac1-ab1*ac0;const scale=1/(Math.hypot(x,y,z)||1);normals[i*3]=x*scale;normals[i*3+1]=y*scale;normals[i*3+2]=z*scale;}
   mesh={vertices,triangles,normals,edgeSource,segments:null,clipped:new Array(triangles.length)};meshes.set(owner,mesh);
  }
  return {mesh,matrix:shared?matrix:null,normalSign:shared&&determinant(matrix)<0?-1:1};
 }
 function edgeIndex(segments){
  const cells=new Map(),overflow=[],size=.25,padding=3e-6;
  function range(points){const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];for(const p of points)for(let k=0;k<3;k++){lo[k]=Math.min(lo[k],p[k]);hi[k]=Math.max(hi[k],p[k]);}for(let k=0;k<3;k++){lo[k]=Math.floor((lo[k]-padding)/size);hi[k]=Math.floor((hi[k]+padding)/size);}return {lo,hi,count:(hi[0]-lo[0]+1)*(hi[1]-lo[1]+1)*(hi[2]-lo[2]+1)};}
  function visit(r,fn){for(let x=r.lo[0];x<=r.hi[0];x++)for(let y=r.lo[1];y<=r.hi[1];y++)for(let z=r.lo[2];z<=r.hi[2];z++)fn(x+','+y+','+z);}
  segments.forEach((s,i)=>{const r=range(s);if(r.count>4096){overflow.push(i);return;}visit(r,key=>{if(!cells.has(key))cells.set(key,[]);cells.get(key).push(i);});});
  return points=>{const r=range(points);if(r.count>4096)return segments;const found=new Set(overflow);visit(r,key=>{for(const i of cells.get(key)||[])found.add(i);});return [...found].sort((a,b)=>a-b).map(i=>segments[i]);};
 }
 function clippedEdges(mesh,index,featureEdges){
  if(mesh.clipped[index])return mesh.clipped[index];
  if(!mesh.segments){const raw=mesh.edgeSource||featureEdges(mesh.vertices,mesh.triangles),segments=[];for(let i=0;i<raw.length;i+=12)segments.push([Array.from(raw.slice(i,i+3)),Array.from(raw.slice(i+6,i+9))]);mesh.segments=segments;mesh.candidates=edgeIndex(segments);}
  const triangle=mesh.triangles[index],points=triangle.map(i=>mesh.vertices[i]),result=[],tolerance=3e-6;
  for(const [a,b] of mesh.candidates(points))for(let k=0;k<3;k++){
   const x=points[k],y=points[(k+1)%3],sx=y[0]-x[0],sy=y[1]-x[1],sz=y[2]-x[2],extent=Math.hypot(sx,sy,sz);if(extent<tolerance)continue;
   const scale=1/extent,dx=sx*scale,dy=sy*scale,dz=sz*scale,ax=a[0]-x[0],ay=a[1]-x[1],az=a[2]-x[2],bx=b[0]-x[0],by=b[1]-x[1],bz=b[2]-x[2],ta=ax*dx+ay*dy+az*dz,tb=bx*dx+by*dy+bz*dz;
   if(Math.hypot(ax-dx*ta,ay-dy*ta,az-dz*ta)>tolerance||Math.hypot(bx-dx*tb,by-dy*tb,bz-dz*tb)>tolerance)continue;
   const lo=Math.max(0,Math.min(ta,tb)),hi=Math.min(extent,Math.max(ta,tb));if(hi-lo>tolerance){result.push(x[0]+dx*lo,x[1]+dy*lo,x[2]+dz*lo,x[0]+dx*hi,x[1]+dy*hi,x[2]+dz*hi);break;}
  }
  return mesh.clipped[index]=result.length?new Float64Array(result):emptyEdges;
 }
 function world(point,row){const m=row.matrix,o=row.offset;return m?[m[0][0]*point[0]+m[0][1]*point[1]+m[0][2]*point[2]+m[0][3]+o[0],m[1][0]*point[0]+m[1][1]*point[1]+m[1][2]*point[2]+m[1][3]+o[1],m[2][0]*point[0]+m[2][1]*point[1]+m[2][2]*point[2]+m[2][3]+o[2]]:[point[0]+o[0],point[1]+o[1],point[2]+o[2]];}
 async function render(options){
  const token=++generation,started=clock();Object.assign(stats,{pending:true,generation:token,phase:'gathering',parts:0,faces:0,projectedVertices:0,yields:0});let deadline=clock()+sliceMs;
  const current=()=>token===generation;
  async function pause(){stats.yields++;await schedule();if(!current())return false;deadline=clock()+sliceMs;return true;}
  try{
   const shown=[];let capacity=0;
   for(let i=0;i<options.parts.length;i++){const part=options.parts[i];if(options.isShown(part)){shown.push(part);capacity+=(part.mesh_instance?part.instancePrototype.triangles:part.triangles||[]).length;}if((i&255)===0&&clock()>=deadline&&!await pause())return false;}
   const faceRows=new Uint32Array(capacity),faceTriangles=new Uint32Array(capacity),depths=new Float64Array(capacity),rows=[];let count=0;
   for(let pi=0;pi<shown.length;pi++){
    const part=shown[pi],row={part,...meshFor(part,options),offset:options.offset(part)},mesh=row.mesh,projected=new Float64Array(mesh.vertices.length*3);let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity,behind=false;
    row.projected=projected;
    for(let vi=0;vi<mesh.vertices.length;vi++){const point=options.project(world(mesh.vertices[vi],row)),at=vi*3;if(point){projected[at]=point.x;projected[at+1]=point.y;projected[at+2]=point.distance;minX=Math.min(minX,point.x);maxX=Math.max(maxX,point.x);minY=Math.min(minY,point.y);maxY=Math.max(maxY,point.y);}else{projected[at]=NaN;behind=true;}if((vi&255)===0&&clock()>=deadline&&!await pause())return false;}
    stats.projectedVertices+=mesh.vertices.length;
    // Screen rejection is conservative; Canvas cannot paint beyond this margin.
    if(!behind&&(maxX< -2||maxY< -2||minX>options.width+2||minY>options.height+2))continue;
    const ri=rows.length;rows.push(row);
    for(let ti=0;ti<mesh.triangles.length;ti++){
     const tri=mesh.triangles[ti],a=tri[0]*3,b=tri[1]*3,c=tri[2]*3;
     if(Number.isFinite(projected[a])&&Number.isFinite(projected[b])&&Number.isFinite(projected[c])&&!(Math.max(projected[a],projected[b],projected[c])< -2||Math.min(projected[a],projected[b],projected[c])>options.width+2||Math.max(projected[a+1],projected[b+1],projected[c+1])< -2||Math.min(projected[a+1],projected[b+1],projected[c+1])>options.height+2)){
      faceRows[count]=ri;faceTriangles[count]=ti;depths[count]=(projected[a+2]+projected[b+2]+projected[c+2])/3;count++;
     }
     if((ti&511)===0&&clock()>=deadline&&!await pause())return false;
    }
    if((pi&15)===0&&clock()>=deadline&&!await pause())return false;
   }
   if(!current())return false;Object.assign(stats,{parts:rows.length,faces:count,phase:'sorting',gatherMs:clock()-started});
   let order=new Uint32Array(count),scratch=new Uint32Array(count);for(let i=0;i<count;i++)order[i]=i;
   const compare=(a,b)=>(depths[b]-depths[a])||(a-b),chunk=4096;
   for(let at=0;at<count;at+=chunk){order.subarray(at,Math.min(count,at+chunk)).sort(compare);if(clock()>=deadline&&!await pause())return false;}
   for(let span=chunk;span<count;span*=2){
    for(let start=0;start<count;start+=span*2){const middle=Math.min(count,start+span),end=Math.min(count,start+span*2);let left=start,right=middle;
     for(let out=start;out<end;out++){scratch[out]=right>=end||(left<middle&&compare(order[left],order[right])<=0)?order[left++]:order[right++];if((out&2047)===0&&clock()>=deadline&&!await pause())return false;}
    }
    const swap=order;order=scratch;scratch=swap;
   }
   if(!current())return false;stats.phase='painting';stats.sortMs=clock()-started-stats.gatherMs;
   if(!surface)surface=createSurface?createSurface():context.canvas.ownerDocument.createElement('canvas');
   surface.width=Math.round(options.width*options.dpr);surface.height=Math.round(options.height*options.dpr);const paint=surface.getContext('2d');
   paint.setTransform(options.dpr,0,0,options.dpr,0,0);paint.globalAlpha=1;paint.fillStyle='#f1f3ed';paint.fillRect(0,0,options.width,options.height);
   for(let i=0;i<count;i++){
    const face=order[i],row=rows[faceRows[face]],ti=faceTriangles[face],mesh=row.mesh,triangle=mesh.triangles[ti],pp=row.projected,part=row.part,alpha=options.opacity(part),highlighted=options.highlighted(part),ni=ti*3,m=row.matrix,local=mesh.normals;
    const normal=m?[row.normalSign*(m[0][0]*local[ni]+m[0][1]*local[ni+1]+m[0][2]*local[ni+2]),row.normalSign*(m[1][0]*local[ni]+m[1][1]*local[ni+1]+m[1][2]*local[ni+2]),row.normalSign*(m[2][0]*local[ni]+m[2][1]*local[ni+1]+m[2][2]*local[ni+2])]:[local[ni],local[ni+1],local[ni+2]];
    paint.beginPath();paint.moveTo(pp[triangle[0]*3],pp[triangle[0]*3+1]);paint.lineTo(pp[triangle[1]*3],pp[triangle[1]*3+1]);paint.lineTo(pp[triangle[2]*3],pp[triangle[2]*3+1]);paint.closePath();paint.fillStyle=options.fillStyle(part,normal,highlighted,alpha);paint.fill();
    if(options.edges||highlighted){paint.strokeStyle=options.strokeStyle(highlighted,alpha);paint.lineWidth=options.lineWidth;const edges=clippedEdges(mesh,ti,options.featureEdges);
     for(let at=0;at<edges.length;at+=6){const a=options.project(world(edges.subarray(at,at+3),row)),b=options.project(world(edges.subarray(at+3,at+6),row));if(!a||!b)continue;paint.beginPath();paint.moveTo(a.x,a.y);paint.lineTo(b.x,b.y);paint.stroke();}
    }
    if((i&127)===0&&clock()>=deadline&&!await pause())return false;
   }
   if(!current())return false;
   context.setTransform(1,0,0,1,0,0);context.globalAlpha=1;context.drawImage(surface,0,0);context.setTransform(options.dpr,0,0,options.dpr,0,0);
   Object.assign(stats,{pending:false,completed:stats.completed+1,phase:'complete',paintMs:clock()-started-stats.gatherMs-stats.sortMs,totalMs:clock()-started,workingFaceBytes:capacity*16+count*8});return true;
  }catch(error){if(current()){stats.pending=false;stats.phase='error';}throw error;}
 }
 return {render,cancel,get stats(){return {...stats};}};
}
// TIMESTAMP END 2026-11-08T22:10:22-05:00 | REVISION R000002
function drawingEdges(part,featureEdges){
 if(!part.mesh_instance)return featureEdges(part.vertices||[],part.triangles||[]);
 const instance=part.mesh_instance,prototype=part.instancePrototype,matrix=instance.transform;
 if(!prototype)throw Error('Missing physical prototype '+instance.prototype);
 // Rigid transforms preserve the prototype's feature angles and segments.
 // Recompute from occupied world vertices if a future instance adds scaling.
 const rigid=matrix.every((a,i)=>matrix.every((b,j)=>Math.abs(a.slice(0,3).reduce((sum,n,k)=>sum+n*b[k],0)-(i===j?1:0))<1e-10));
 if(!rigid)return featureEdges(part.vertices||[],part.triangles||[]);
 const values=matrix.flat(),previous=instanceDrawingEdges.get(part);
 if(previous?.prototype===prototype&&previous.featureEdges===featureEdges&&values.every((n,i)=>n===previous.matrix[i]))return previous.edges;
 let cached=prototypeDrawingEdges.get(prototype);
 if(!cached||cached.featureEdges!==featureEdges){cached={featureEdges,edges:featureEdges(prototype.vertices,prototype.triangles)};prototypeDrawingEdges.set(prototype,cached);}
 const source=cached.edges,edges=new Float64Array(source.length);
 for(let i=0;i<source.length;i+=6){for(let row=0;row<3;row++)edges[i+row]=matrix[row][0]*source[i]+matrix[row][1]*source[i+1]+matrix[row][2]*source[i+2]+matrix[row][3];edges[i+4]=1;}
 instanceDrawingEdges.set(part,{prototype,featureEdges,matrix:values,edges});return edges;
}
function createRenderer(gl,{fragmentShader,featureEdges}){
 const extension=gl.getExtension('ANGLE_instanced_arrays'),transformQualifier=extension?'attribute':'uniform';
 // Shared prototype buffers also serve WebGL implementations without ANGLE.
 const vertexShader=`attribute vec3 position;attribute vec3 normal;${transformQualifier} vec4 transform0;${transformQualifier} vec4 transform1;${transformQualifier} vec4 transform2;uniform mat4 viewProjection;varying vec3 N;varying vec3 W;void main(){vec4 p=vec4(position,1.0);W=vec3(dot(transform0,p),dot(transform1,p),dot(transform2,p));N=vec3(dot(transform0.xyz,normal),dot(transform1.xyz,normal),dot(transform2.xyz,normal));gl_Position=viewProjection*vec4(W,1.0);}`;
// TIMESTAMP END 2026-11-08T21:51:01-05:00 | REVISION R000001
 function shader(type,source){const value=gl.createShader(type);gl.shaderSource(value,source);gl.compileShader(value);if(!gl.getShaderParameter(value,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(value));return value;}
 const program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vertexShader));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,fragmentShader));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
// TIMESTAMP START 2026-11-08T21:51:01-05:00 | REVISION R000001
 const attributes=Object.fromEntries(['position','normal',...(extension?['transform0','transform1','transform2']:[])].map(name=>[name,gl.getAttribLocation(program,name)])),uniforms=Object.fromEntries(['viewProjection','color','lineMode','opacity','surfaceContrast',...(!extension?['transform0','transform1','transform2']:[])].map(name=>[name,gl.getUniformLocation(program,name)]));
 const records=[],templates=new Map(),instanceBuffer=extension?gl.createBuffer():null;
// TIMESTAMP END 2026-11-08T21:51:01-05:00 | REVISION R000001
// TIMESTAMP START 2026-11-08T21:51:01-05:00 | REVISION R000001
 function buffer(data){const value=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,value);gl.bufferData(gl.ARRAY_BUFFER,data instanceof Float32Array?data:new Float32Array(data),gl.STATIC_DRAW);return value;}
// TIMESTAMP END 2026-11-08T21:51:01-05:00 | REVISION R000001
 function register(part){
  const key=part.mesh_instance.prototype,prototype=part.instancePrototype;
  if(!templates.has(key)){
   const raw=[];
   for(const triangle of prototype.triangles){const [a,b,c]=triangle.map(index=>prototype.vertices[index]),ab=b.map((n,i)=>n-a[i]),ac=c.map((n,i)=>n-a[i]),normal=[ab[1]*ac[2]-ab[2]*ac[1],ab[2]*ac[0]-ab[0]*ac[2],ab[0]*ac[1]-ab[1]*ac[0]],length=Math.hypot(...normal)||1;for(const point of [a,b,c])raw.push(...point,...normal.map(n=>n/length));}
   const edges=featureEdges(prototype.vertices,prototype.triangles);
   templates.set(key,{prototype,buffer:buffer(raw),edgeBuffer:buffer(edges),count:raw.length/6,edgeCount:edges.length/6});
  }
  records.push(part);
 }
 function draw({viewProjection,isShown,offset,color,opacity,edges,edgeColor,highlighted,surfaceContrast,pass}){
  const batches=new Map();
  for(const part of records){
   if(!isShown(part))continue;const alpha=opacity(part);if((pass==='opaque')!==(alpha===1))continue;
   const tint=color(part),key=part.mesh_instance.prototype+'|'+tint.join(',')+'|'+alpha+'|'+highlighted(part);let batch=batches.get(key);
   if(!batch){batch={template:templates.get(part.mesh_instance.prototype),tint,alpha,highlighted:highlighted(part),values:[]};batches.set(key,batch);}
   const delta=offset(part),matrix=part.mesh_instance.transform;
   for(let row=0;row<3;row++)batch.values.push(matrix[row][0],matrix[row][1],matrix[row][2],matrix[row][3]+delta[row]);
  }
  if(!batches.size)return;
  gl.useProgram(program);gl.uniformMatrix4fv(uniforms.viewProjection,false,viewProjection);gl.uniform1f(uniforms.surfaceContrast,surfaceContrast?1:0);
// TIMESTAMP START 2026-11-08T21:51:01-05:00 | REVISION R000001
  function bindMesh(value){gl.bindBuffer(gl.ARRAY_BUFFER,value);for(const [name,start] of [['position',0],['normal',12]]){const location=attributes[name];gl.enableVertexAttribArray(location);extension?.vertexAttribDivisorANGLE(location,0);gl.vertexAttribPointer(location,3,gl.FLOAT,false,24,start);}}
  function submit(batch,mode,count){
   if(extension){extension.drawArraysInstancedANGLE(mode,0,count,batch.values.length/12);return;}
   for(let at=0;at<batch.values.length;at+=12){for(let row=0;row<3;row++)gl.uniform4fv(uniforms['transform'+row],batch.values.slice(at+row*4,at+row*4+4));gl.drawArrays(mode,0,count);}
  }
// TIMESTAMP END 2026-11-08T21:51:01-05:00 | REVISION R000001
  try{
   for(const batch of batches.values()){
// TIMESTAMP START 2026-11-08T21:51:01-05:00 | REVISION R000001
    if(extension){gl.bindBuffer(gl.ARRAY_BUFFER,instanceBuffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(batch.values),gl.DYNAMIC_DRAW);
     for(let row=0;row<3;row++){const location=attributes['transform'+row];gl.enableVertexAttribArray(location);gl.vertexAttribPointer(location,4,gl.FLOAT,false,48,row*16);extension.vertexAttribDivisorANGLE(location,1);}}
// TIMESTAMP END 2026-11-08T21:51:01-05:00 | REVISION R000001
    gl.uniform3fv(uniforms.color,batch.tint);gl.uniform1f(uniforms.opacity,batch.alpha);gl.uniform1f(uniforms.lineMode,0);bindMesh(batch.template.buffer);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);
// TIMESTAMP START 2026-11-08T21:51:01-05:00 | REVISION R000001
    try{submit(batch,gl.TRIANGLES,batch.template.count);}finally{gl.disable(gl.POLYGON_OFFSET_FILL);}
    if(edges||batch.highlighted){gl.uniform3fv(uniforms.color,edgeColor(batch.highlighted));gl.uniform1f(uniforms.lineMode,1);bindMesh(batch.template.edgeBuffer);submit(batch,gl.LINES,batch.template.edgeCount);}
// TIMESTAMP END 2026-11-08T21:51:01-05:00 | REVISION R000001
   }
// TIMESTAMP START 2026-11-08T21:51:01-05:00 | REVISION R000001
  }finally{if(extension)for(let row=0;row<3;row++){const location=attributes['transform'+row];extension.vertexAttribDivisorANGLE(location,0);gl.disableVertexAttribArray(location);}}
// TIMESTAMP END 2026-11-08T21:51:01-05:00 | REVISION R000001
 }
 return {register,draw,get count(){return records.length;},get templateCount(){return templates.size;}};
}
// TIMESTAMP START 2026-11-05T05:14:11+00:00 | REVISION R000024
const sourceCache=new WeakMap();
// TIMESTAMP START 2026-11-05T09:01:08+00:00 | REVISION R000039
// TIMESTAMP START 2026-11-05T14:38:03+00:00 | REVISION R000047
function resolveSourceData(data,directory){
 const archives=data.geometryArchives||(data.geometryArchive?[{path:data.geometryArchive,sha256:data.geometryArchiveSha256}]:[]),partArchives=data.partArchives||[];
 if((!archives.length&&!partArchives.length)||(data.geometryResolved&&(!partArchives.length||data.partsResolved)))return data;
 if(data.geometryArchives&&data.geometryArchive)throw Error('Ambiguous physical archive declaration');
 if(sourceCache.has(data))return sourceCache.get(data);
 if(typeof require!=='function'||!directory)throw Error('Build must resolve compressed physical source data before browser publication');
 const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib'),crypto=require('node:crypto'),geometry={};
 function read(archive,kind){const raw=fs.readFileSync(path.join(directory,archive.path));if(crypto.createHash('sha256').update(raw).digest('hex')!==archive.sha256)throw Error('Physical '+kind+' archive changed');return JSON.parse(zlib.gunzipSync(raw));}
 let parts=data.parts||[];
 if(partArchives.length){
  if(Object.hasOwn(data,'parts'))throw Error('Ambiguous inline and archived part records');
  const ids=new Set();parts=[];
  for(const archive of partArchives){const decoded=read(archive,'part');if(decoded.schema!=='octagon-physical-part-records-1'||decoded.parts.length!==archive.count)throw Error('Invalid physical part archive');for(const part of decoded.parts){if(ids.has(part.id))throw Error('Repeated physical part across archives');ids.add(part.id);parts.push(part);}}
 }
 for(const archive of archives){
  const decoded=read(archive,'mesh').parts;
  for(const [id,value]of Object.entries(decoded)){if(Object.hasOwn(geometry,id))throw Error('Repeated physical geometry across archives');geometry[id]=value;}
 }
 const result={...data,geometryResolved:true,...(partArchives.length?{partsResolved:true}:{}),parts:parts.map(p=>{
  if(!p.geometry_ref)return p;
  if(p.geometry_ref!==p.id||!geometry[p.id])throw Error('Missing occupied mesh '+p.id);
  const part={...p,...geometry[p.id]};delete part.geometry_ref;return part;
 })};sourceCache.set(data,result);return result;
}
// TIMESTAMP END 2026-11-05T14:38:03+00:00 | REVISION R000047
// TIMESTAMP END 2026-11-05T09:01:08+00:00 | REVISION R000039

// TIMESTAMP END 2026-11-05T05:14:11+00:00 | REVISION R000024
// TIMESTAMP START 2026-11-05T06:06:56+00:00 | REVISION R000026
const boundsCache=new WeakMap(),prototypeBounds=new WeakMap();
function rawBounds(vertices){
 const min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 for(const p of vertices)for(let k=0;k<3;k++){min[k]=Math.min(min[k],p[k]);max[k]=Math.max(max[k],p[k]);}
 const corners=Array.from({length:8},(_,bits)=>min.map((v,k)=>(bits&(1<<k))?max[k]:v));return {min,max,corners};
}
function bounds(part){
 const version=part.mesh_instance||part.vertices,cached=boundsCache.get(part);if(cached?.version===version)return cached.value;
 let value;
 if(part.mesh_instance){
  const prototype=part.instancePrototype;if(!prototypeBounds.has(prototype))prototypeBounds.set(prototype,rawBounds(prototype.vertices));
  const matrix=part.mesh_instance.transform;value=rawBounds(prototypeBounds.get(prototype).corners.map(p=>matrix.map(row=>row[0]*p[0]+row[1]*p[1]+row[2]*p[2]+row[3])));
 }else value=rawBounds(part.vertices||[]);
 boundsCache.set(part,{version,value});return value;
}
function rayBounds(origin,direction,box,delta=[0,0,0],limit=Infinity){
 let near=0,far=limit;
 for(let k=0;k<3;k++){
  const lo=box.min[k]+delta[k],hi=box.max[k]+delta[k];
  if(Math.abs(direction[k])<1e-15){if(origin[k]<lo||origin[k]>hi)return false;continue;}
  let a=(lo-origin[k])/direction[k],b=(hi-origin[k])/direction[k];if(a>b)[a,b]=[b,a];near=Math.max(near,a);far=Math.min(far,b);if(near>far)return false;
 }
 return far>=0;
}
function createBatchRenderer(gl,{fragmentShader}){
 // A shared draw retains each piece's own vertex range, motion and selection.
 // This changes rendering submission only; occupied meshes remain separate.
 if(!gl.getExtension('OES_element_index_uint'))return null;
 const vs=`attribute vec3 position;attribute vec3 normal;attribute vec3 delta;attribute vec4 tint;attribute vec4 edgeTint;uniform mat4 viewProjection;uniform mediump float lineMode;varying vec3 N;varying vec3 W;varying vec4 paint;void main(){W=position+delta;N=normal;paint=mix(tint,edgeTint,lineMode);gl_Position=paint.a<=0.0?vec4(2.0,2.0,2.0,1.0):viewProjection*vec4(W,1.0);}`;
 const fs=fragmentShader.replace('uniform vec3 color;','varying vec4 paint;uniform float pass;').replace('uniform float opacity;','').replace('void main(){','void main(){if(paint.a<=0.0||(pass<0.5&&paint.a<1.0)||(pass>0.5&&paint.a>=1.0))discard;vec3 color=paint.rgb;float opacity=paint.a;');
 function shader(type,source){const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));return s;}
 const program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vs));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,fs));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 const a=Object.fromEntries(['position','normal','delta','tint','edgeTint'].map(n=>[n,gl.getAttribLocation(program,n)])),u=Object.fromEntries(['viewProjection','lineMode','surfaceContrast','pass'].map(n=>[n,gl.getUniformLocation(program,n)]));
 const rows=[],byId=new Map(),indices=gl.createBuffer();let dirty=true,drawCalls=0,stateUploads=0;
 function storage(){return {geometry:gl.createBuffer(),state:gl.createBuffer(),values:null,count:0};}
 const faces=storage(),lines=storage();
 function register(part,raw,edges){
  if(byId.has(part.id))throw Error('Repeated batched piece '+part.id);
// TIMESTAMP START 2026-11-08T21:51:01-05:00 | REVISION R000001
  // Viewer-owned typed buffers are immutable until replace supplies new ones.
  const row={part,raw:raw instanceof Float32Array?raw:new Float32Array(raw),edges:edges instanceof Float32Array?edges:new Float32Array(edges),state:null};rows.push(row);byId.set(part.id,row);dirty=true;
// TIMESTAMP END 2026-11-08T21:51:01-05:00 | REVISION R000001
 }
// TIMESTAMP START 2026-11-08T21:51:01-05:00 | REVISION R000001
 function replace(part,raw,edges){const row=byId.get(part.id);if(!row)throw Error('Unknown batched piece '+part.id);row.raw=raw instanceof Float32Array?raw:new Float32Array(raw);row.edges=edges instanceof Float32Array?edges:new Float32Array(edges);dirty=true;}
// TIMESTAMP END 2026-11-08T21:51:01-05:00 | REVISION R000001
 function rebuild(){
  for(const [store,key,range] of [[faces,'raw','faceRange'],[lines,'edges','edgeRange']]){
   const count=rows.reduce((sum,r)=>sum+r[key].length,0),values=new Float32Array(count);let start=0;
   for(const row of rows){values.set(row[key],start);row[range]=[start/6,row[key].length/6];start+=row[key].length;row.state=null;}
   store.count=count/6;store.values=new Float32Array(store.count*11);
   gl.bindBuffer(gl.ARRAY_BUFFER,store.geometry);gl.bufferData(gl.ARRAY_BUFFER,values,gl.STATIC_DRAW);
   gl.bindBuffer(gl.ARRAY_BUFFER,store.state);gl.bufferData(gl.ARRAY_BUFFER,store.values,gl.DYNAMIC_DRAW);
  }
  dirty=false;
 }
 function update(options){
  const changed=[];
  for(const row of rows){const p=row.part,shown=options.isShown(p),highlight=shown&&options.highlighted(p),alpha=shown?options.opacity(p):0;
   const tint=options.color(p),edge=options.edgeColor(highlight),delta=options.offset(p),state=new Float32Array([...delta,...tint,alpha,...edge,alpha&&(options.edges||highlight)?alpha:0]);
   if(row.state&&state.every((v,i)=>v===row.state[i]))continue;
   row.state=state;changed.push(row);
   for(const [store,range] of [[faces,'faceRange'],[lines,'edgeRange']]){const [start,count]=row[range];for(let v=start;v<start+count;v++)store.values.set(state,v*11);}
  }
  // Adjacent changed ranges share an upload. Orbit-only frames upload nothing.
  for(const [store,range] of [[faces,'faceRange'],[lines,'edgeRange']]){
   gl.bindBuffer(gl.ARRAY_BUFFER,store.state);let first=null,end=null;
   const flush=()=>{if(first!==null&&end>first){gl.bufferSubData(gl.ARRAY_BUFFER,first*44,store.values.subarray(first*11,end*11));stateUploads++;}};
   for(const row of changed){const [start,count]=row[range];if(first===null){first=start;end=start+count;}else if(start===end)end+=count;else{flush();first=start;end=start+count;}}
   flush();
  }
 }
 function bind(store){
  gl.bindBuffer(gl.ARRAY_BUFFER,store.geometry);for(const [name,size,start] of [['position',3,0],['normal',3,12]]){gl.enableVertexAttribArray(a[name]);gl.vertexAttribPointer(a[name],size,gl.FLOAT,false,24,start);}
  gl.bindBuffer(gl.ARRAY_BUFFER,store.state);for(const [name,size,start] of [['delta',3,0],['tint',4,12],['edgeTint',4,28]]){gl.enableVertexAttribArray(a[name]);gl.vertexAttribPointer(a[name],size,gl.FLOAT,false,44,start);}
 }
 function draw(options){
  if(dirty)rebuild();update(options);
  const ghost=options.pass==='ghost',active=rows.filter(r=>r.state[6]>0&&(ghost?r.state[6]<1:r.state[6]===1));if(!active.length)return;
  if(ghost)active.sort((x,y)=>options.distance(y.part)-options.distance(x.part));
  gl.useProgram(program);gl.uniformMatrix4fv(u.viewProjection,false,options.viewProjection);gl.uniform1f(u.surfaceContrast,options.surfaceContrast?1:0);gl.uniform1f(u.pass,ghost?1:0);
  function submit(store,range,mode){
   bind(store);
   if(ghost){const count=active.reduce((sum,r)=>sum+r[range][1],0),order=new Uint32Array(count);let at=0;for(const r of active){const [start,n]=r[range];for(let k=0;k<n;k++)order[at++]=start+k;}gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,indices);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,order,gl.DYNAMIC_DRAW);gl.drawElements(mode,count,gl.UNSIGNED_INT,0);}
   else gl.drawArrays(mode,0,store.count);
   drawCalls++;
  }
  try{
   gl.uniform1f(u.lineMode,0);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);
   try{submit(faces,'faceRange',gl.TRIANGLES);}finally{gl.disable(gl.POLYGON_OFFSET_FILL);}
   if(options.edges||active.some(r=>options.highlighted(r.part))){gl.uniform1f(u.lineMode,1);submit(lines,'edgeRange',gl.LINES);}
  }finally{for(const n of ['delta','tint','edgeTint'])gl.disableVertexAttribArray(a[n]);}
 }
 return {register,replace,draw,get count(){return rows.length;},get stats(){return {pieces:rows.length,vertices:faces.count,drawCalls,stateUploads};}};
}
// TIMESTAMP START 2026-11-08T21:51:01-05:00 | REVISION R000001
// TIMESTAMP START 2026-11-08T22:10:22-05:00 | REVISION R000002
const api={hydrate,triangleBuffer,drawingEdges,createCanvasRenderer,createRenderer,createBatchRenderer,resolveSourceData,bounds,rayBounds};root.OctagonPhysicalParts=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
// TIMESTAMP END 2026-11-08T22:10:22-05:00 | REVISION R000002
// TIMESTAMP END 2026-11-08T21:51:01-05:00 | REVISION R000001
// TIMESTAMP END 2026-11-05T06:06:56+00:00 | REVISION R000026
})(typeof globalThis!=='undefined'?globalThis:this);
// TIMESTAMP END 2026-11-05T04:29:18+00:00 | REVISION R000022
