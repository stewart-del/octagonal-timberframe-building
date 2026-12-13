// TIMESTAMP START 2026-11-10T14:00:29+00:00 | REVISION R000005
// Drawing-only caches. Geometry hydration and physical verification remain unchanged.
(function(root){
'use strict';
function createRenderer(gl,{fragmentShader,featureEdges}){
 const extension=gl.getExtension('ANGLE_instanced_arrays'),transformQualifier=extension?'attribute':'uniform';
 // Shared prototype buffers also serve WebGL implementations without ANGLE.
 const vertexShader=`attribute vec3 position;attribute vec3 normal;${transformQualifier} vec4 transform0;${transformQualifier} vec4 transform1;${transformQualifier} vec4 transform2;uniform mat4 viewProjection;varying vec3 N;varying vec3 W;void main(){vec4 p=vec4(position,1.0);W=vec3(dot(transform0,p),dot(transform1,p),dot(transform2,p));N=vec3(dot(transform0.xyz,normal),dot(transform1.xyz,normal),dot(transform2.xyz,normal));gl_Position=viewProjection*vec4(W,1.0);}`;
 function shader(type,source){const value=gl.createShader(type);gl.shaderSource(value,source);gl.compileShader(value);if(!gl.getShaderParameter(value,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(value));return value;}
 const program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vertexShader));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,fragmentShader));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 const attributes=Object.fromEntries(['position','normal',...(extension?['transform0','transform1','transform2']:[])].map(name=>[name,gl.getAttribLocation(program,name)])),uniforms=Object.fromEntries(['viewProjection','color','lineMode','opacity','surfaceContrast',...(!extension?['transform0','transform1','transform2']:[])].map(name=>[name,gl.getUniformLocation(program,name)]));
 const records=[],templates=new Map(),batchCache=new Map();let instanceGeneration=0,instanceBuilds=0;
 function buffer(data){const value=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,value);gl.bufferData(gl.ARRAY_BUFFER,data instanceof Float32Array?data:new Float32Array(data),gl.STATIC_DRAW);return value;}
 function register(part){
  const key=part.mesh_instance.prototype,prototype=part.instancePrototype;
  if(!templates.has(key)){
   const raw=[];
   for(const triangle of prototype.triangles){const [a,b,c]=triangle.map(index=>prototype.vertices[index]),ab=b.map((n,i)=>n-a[i]),ac=c.map((n,i)=>n-a[i]),normal=[ab[1]*ac[2]-ab[2]*ac[1],ab[2]*ac[0]-ab[0]*ac[2],ab[0]*ac[1]-ab[1]*ac[0]],length=Math.hypot(...normal)||1;for(const point of [a,b,c])raw.push(...point,...normal.map(n=>n/length));}
   const edges=featureEdges(prototype.vertices,prototype.triangles);
   /* TIMESTAMP START 2026-11-10T17:47:18-05:00 | REVISION R000001 */
const light=navigationMesh(new Float32Array(raw),0,2);
   templates.set(key,{prototype,buffer:buffer(raw),navigationBuffer:buffer(light),navigationCount:light.length/6,edgeBuffer:buffer(edges),count:raw.length/6,edgeCount:edges.length/6});
/* TIMESTAMP END 2026-11-10T17:47:18-05:00 | REVISION R000001 */
  }
  records.push(part);instanceGeneration++;
 }
 /* TIMESTAMP START 2026-11-10T17:47:18-05:00 | REVISION R000001 */
function draw({viewProjection,isShown,offset,color,opacity,edges,edgeColor,highlighted,surfaceContrast,pass,stateVersion,navigation=false}){
/* TIMESTAMP END 2026-11-10T17:47:18-05:00 | REVISION R000001 */
  let cached=batchCache.get(pass);
  if(stateVersion===undefined||!cached||cached.version!==stateVersion||cached.generation!==instanceGeneration){
   if(cached)for(const b of cached.batches.values())if(b.buffer)gl.deleteBuffer(b.buffer);
   const batches=new Map();
  for(const part of records){
   if(!isShown(part))continue;const alpha=opacity(part);if((pass==='opaque')!==(alpha===1))continue;
   const tint=color(part),key=part.mesh_instance.prototype+'|'+tint.join(',')+'|'+alpha+'|'+highlighted(part);let batch=batches.get(key);
   if(!batch){batch={template:templates.get(part.mesh_instance.prototype),tint,alpha,highlighted:highlighted(part),values:[]};batches.set(key,batch);}
   const delta=offset(part),matrix=part.mesh_instance.transform;
   for(let row=0;row<3;row++)batch.values.push(matrix[row][0],matrix[row][1],matrix[row][2],matrix[row][3]+delta[row]);
  }
   for(const batch of batches.values())if(extension)batch.buffer=buffer(new Float32Array(batch.values));
   cached={batches,version:stateVersion,generation:instanceGeneration};batchCache.set(pass,cached);instanceBuilds++;
  }
  const batches=cached.batches;
  if(!batches.size)return;
  gl.useProgram(program);gl.uniformMatrix4fv(uniforms.viewProjection,false,viewProjection);gl.uniform1f(uniforms.surfaceContrast,surfaceContrast?1:0);
  function bindMesh(value){gl.bindBuffer(gl.ARRAY_BUFFER,value);for(const [name,start] of [['position',0],['normal',12]]){const location=attributes[name];gl.enableVertexAttribArray(location);extension?.vertexAttribDivisorANGLE(location,0);gl.vertexAttribPointer(location,3,gl.FLOAT,false,24,start);}}
  function submit(batch,mode,count){
   if(extension){extension.drawArraysInstancedANGLE(mode,0,count,batch.values.length/12);return;}
   for(let at=0;at<batch.values.length;at+=12){for(let row=0;row<3;row++)gl.uniform4fv(uniforms['transform'+row],batch.values.slice(at+row*4,at+row*4+4));gl.drawArrays(mode,0,count);}
  }
  try{
   for(const batch of batches.values()){
    if(extension){gl.bindBuffer(gl.ARRAY_BUFFER,batch.buffer);
     for(let row=0;row<3;row++){const location=attributes['transform'+row];gl.enableVertexAttribArray(location);gl.vertexAttribPointer(location,4,gl.FLOAT,false,48,row*16);extension.vertexAttribDivisorANGLE(location,1);}}
    /* TIMESTAMP START 2026-11-10T17:47:18-05:00 | REVISION R000001 */
gl.uniform3fv(uniforms.color,batch.tint);gl.uniform1f(uniforms.opacity,batch.alpha);gl.uniform1f(uniforms.lineMode,0);
    const lightweight=navigation&&!batch.highlighted;
    bindMesh(lightweight?batch.template.navigationBuffer:batch.template.buffer);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);
    try{submit(batch,gl.TRIANGLES,lightweight?batch.template.navigationCount:batch.template.count);}finally{gl.disable(gl.POLYGON_OFFSET_FILL);}
/* TIMESTAMP END 2026-11-10T17:47:18-05:00 | REVISION R000001 */
    if(edges||batch.highlighted){gl.uniform3fv(uniforms.color,edgeColor(batch.highlighted));gl.uniform1f(uniforms.lineMode,1);bindMesh(batch.template.edgeBuffer);submit(batch,gl.LINES,batch.template.edgeCount);}
   }
  }finally{if(extension)for(let row=0;row<3;row++){const location=attributes['transform'+row];extension.vertexAttribDivisorANGLE(location,0);gl.disableVertexAttribArray(location);}}
 }
 return {register,draw,get count(){return records.length;},get templateCount(){return templates.size;},get stats(){return {instanceBuilds};}};
}
// Temporary camera meshes cluster nearby vertices without altering source solids.
// Representatives are original coordinates; thin sheets retain separate faces.
/* TIMESTAMP START 2026-11-10T17:47:18-05:00 | REVISION R000001 */
function navigationMesh(raw,minimumVertices=180,divisions=4){
 if(raw.length<minimumVertices*6)return raw;
/* TIMESTAMP END 2026-11-10T17:47:18-05:00 | REVISION R000001 */
 const min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 for(let i=0;i<raw.length;i+=6)for(let k=0;k<3;k++){min[k]=Math.min(min[k],raw[i+k]);max[k]=Math.max(max[k],raw[i+k]);}
 /* TIMESTAMP START 2026-11-10T17:47:18-05:00 | REVISION R000001 */
const grid=min.map((v,k)=>Math.max(1e-7,Math.min(.025,(max[k]-v)/divisions))),points=[],buckets=new Map(),faces=new Set(),out=[];
/* TIMESTAMP END 2026-11-10T17:47:18-05:00 | REVISION R000001 */
 for(let i=0;i<raw.length;i+=18){const ids=[];
  for(let v=0;v<3;v++){const at=i+v*6,key=[0,1,2].map(k=>Math.round((raw[at+k]-min[k])/grid[k])).join(',');
   if(!buckets.has(key)){buckets.set(key,points.length);points.push([raw[at],raw[at+1],raw[at+2]]);}ids.push(buckets.get(key));
  }
  if(ids[0]===ids[1]||ids[1]===ids[2]||ids[0]===ids[2])continue;
  const key=ids.slice().sort((a,b)=>a-b).join(',');if(faces.has(key))continue;faces.add(key);
  for(const id of ids)out.push(...points[id],raw[i+3],raw[i+4],raw[i+5]);
 }
 return out.length&&out.length<raw.length?new Float32Array(out):raw;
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
 const rows=[],byId=new Map(),indexCache=new Map();let dirty=true,drawCalls=0,stateUploads=0,stateUpdates=0,navigationFrames=0,lastVersion=null;
 let activeOpaque=[],activeGhost=[];
 function storage(){return {geometry:gl.createBuffer(),state:gl.createBuffer(),values:null,count:0};}
 const faces=storage(),lines=storage(),navigationFaces=storage();
 function register(part,raw,edges){
  if(byId.has(part.id))throw Error('Repeated batched piece '+part.id);
  // Viewer-owned typed buffers are immutable until replace supplies new ones.
  const row={part,raw:raw instanceof Float32Array?raw:new Float32Array(raw),edges:edges instanceof Float32Array?edges:new Float32Array(edges),state:null};row.navigationRaw=navigationMesh(row.raw);rows.push(row);byId.set(part.id,row);dirty=true;
 }
 function replace(part,raw,edges){const row=byId.get(part.id);if(!row)throw Error('Unknown batched piece '+part.id);row.raw=raw instanceof Float32Array?raw:new Float32Array(raw);row.edges=edges instanceof Float32Array?edges:new Float32Array(edges);row.navigationRaw=navigationMesh(row.raw);dirty=true;}
 function rebuild(){
  for(const [store,key,range] of [[faces,'raw','faceRange'],[lines,'edges','edgeRange'],[navigationFaces,'navigationRaw','navigationRange']]){
   const count=rows.reduce((sum,r)=>sum+r[key].length,0),values=new Float32Array(count);let start=0;
   for(const row of rows){values.set(row[key],start);row[range]=[start/6,row[key].length/6];start+=row[key].length;row.state=null;}
   store.count=count/6;store.values=new Float32Array(store.count*11);
   gl.bindBuffer(gl.ARRAY_BUFFER,store.geometry);gl.bufferData(gl.ARRAY_BUFFER,values,gl.STATIC_DRAW);
   gl.bindBuffer(gl.ARRAY_BUFFER,store.state);gl.bufferData(gl.ARRAY_BUFFER,store.values,gl.DYNAMIC_DRAW);
  }
  dirty=false;lastVersion=null;
 }
 function update(options){
  const changed=[];
  for(const row of rows){const p=row.part,shown=options.isShown(p),highlight=shown&&options.highlighted(p),alpha=shown?options.opacity(p):0;
   const tint=options.color(p),edge=options.edgeColor(highlight),delta=options.offset(p),state=new Float32Array([...delta,...tint,alpha,...edge,alpha&&(options.edges||highlight)?alpha:0]);
   if(row.state&&state.every((v,i)=>v===row.state[i]))continue;
   row.state=state;changed.push(row);
   for(const [store,range] of [[faces,'faceRange'],[lines,'edgeRange'],[navigationFaces,'navigationRange']]){const [start,count]=row[range];for(let v=start;v<start+count;v++)store.values.set(state,v*11);}
  }
  stateUpdates++;
  activeOpaque=rows.filter(r=>r.state[6]===1);activeGhost=rows.filter(r=>r.state[6]>0&&r.state[6]<1);
  // Adjacent changed ranges share an upload. Orbit-only frames upload nothing.
  for(const [store,range] of [[faces,'faceRange'],[lines,'edgeRange'],[navigationFaces,'navigationRange']]){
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
  if(dirty)rebuild();
  if(options.stateVersion===undefined||lastVersion!==options.stateVersion){update(options);lastVersion=options.stateVersion;}
  const ghost=options.pass==='ghost',active=ghost?activeGhost:activeOpaque;if(!active.length)return;
  if(ghost){for(const row of active)row.distance=options.distance(row.part);active.sort((x,y)=>y.distance-x.distance);}
  gl.useProgram(program);gl.uniformMatrix4fv(u.viewProjection,false,options.viewProjection);gl.uniform1f(u.surfaceContrast,options.surfaceContrast?1:0);gl.uniform1f(u.pass,ghost?1:0);
  function submit(store,range,mode){
   bind(store);
   // Dense opaque scenes use sequential vertices; sparse views skip hidden ranges.
   if(!ghost&&active.length>rows.length*.65){gl.drawArrays(mode,0,store.count);drawCalls++;return;}
   // Reuse the index buffer on camera-only frames.
   const key=options.pass+range,signature=active.map(r=>r.part.id+':'+r[range].join(',')).join('|');
   let cached=indexCache.get(key);
   if(!cached||cached.signature!==signature){
    const count=active.reduce((sum,r)=>sum+r[range][1],0),order=new Uint32Array(count);let at=0;
    for(const r of active){const [start,n]=r[range];for(let k=0;k<n;k++)order[at++]=start+k;}
    cached={buffer:cached?.buffer||gl.createBuffer(),signature,count};indexCache.set(key,cached);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,cached.buffer);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,order,gl.DYNAMIC_DRAW);
   }else gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,cached.buffer);
   gl.drawElements(mode,cached.count,gl.UNSIGNED_INT,0);
   drawCalls++;
  }
  try{
   gl.uniform1f(u.lineMode,0);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);
   try{if(options.navigation){navigationFrames++;submit(navigationFaces,'navigationRange',gl.TRIANGLES);}else submit(faces,'faceRange',gl.TRIANGLES);}finally{gl.disable(gl.POLYGON_OFFSET_FILL);}
   if(!options.navigation&&(options.edges||active.some(r=>options.highlighted(r.part)))){gl.uniform1f(u.lineMode,1);submit(lines,'edgeRange',gl.LINES);}
  }finally{for(const n of ['delta','tint','edgeTint'])gl.disableVertexAttribArray(a[n]);}
 }
 return {register,replace,draw,get count(){return rows.length;},get stats(){return {pieces:rows.length,vertices:faces.count,drawCalls,stateUploads,stateUpdates,navigationFrames,navigationVertices:navigationFaces.count,visibleVertices:activeOpaque.reduce((n,r)=>n+r.faceRange[1],0)+activeGhost.reduce((n,r)=>n+r.faceRange[1],0)};}};
}
const api={createRenderer,createBatchRenderer,navigationMesh};
if(root.OctagonPhysicalParts)Object.assign(root.OctagonPhysicalParts,api);
if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);
// TIMESTAMP END 2026-11-10T14:00:29+00:00 | REVISION R000005
