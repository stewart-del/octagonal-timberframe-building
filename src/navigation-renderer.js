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
// TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
function createBatchRenderer(gl,{fragmentShader}){
 if(!gl.getExtension('OES_element_index_uint'))return null;
 // Submit the same exact geometry while moving and at rest. Face and edge
 // buffers carry only their own paint. Visibility is handled by draw ranges.
 const vs='attribute vec3 position;attribute vec3 normal;attribute vec3 delta;attribute vec4 tint;uniform mat4 viewProjection;varying vec3 N;varying vec3 W;varying vec4 paint;void main(){W=position+delta;N=normal;paint=tint;gl_Position=viewProjection*vec4(W,1.0);}';
 const fs=fragmentShader.replace('uniform vec3 color;','varying vec4 paint;').replace('uniform float opacity;','').replace('void main(){','void main(){vec3 color=paint.rgb;float opacity=paint.a;');
 function shader(type,source){const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));return s;}
 const program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vs));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,fs));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 const attrs=Object.fromEntries(['position','normal','delta','tint'].map(n=>[n,gl.getAttribLocation(program,n)]));
 const u=Object.fromEntries(['viewProjection','lineMode','surfaceContrast'].map(n=>[n,gl.getUniformLocation(program,n)]));
 const rows=[],byId=new Map(),orders=new Map();
 let dirty=true,lastVersion=null,drawCalls=0,stateUploads=0,stateUpdates=0,navigationFrames=0,rebuilds=0;
 const asFloats=data=>data instanceof Float32Array?data:new Float32Array(data);
 function register(part,raw,edges){
  if(byId.has(part.id))throw Error('Repeated batched piece '+part.id);
  const row={part,raw:asFloats(raw),edges:asFloats(edges)};
  byId.set(part.id,row);rows.push(row);
 }
 function replace(part,raw,edges){
  const row=byId.get(part.id);
  if(!row)throw Error('Unknown batched piece '+part.id);
  row.raw=asFloats(raw);row.edges=asFloats(edges);dirty=true;
 }
 function storage(key){
  return {key,geometry:gl.createBuffer(),state:gl.createBuffer(),count:0,opaque:[],ghost:[]};
 }
 const faces=storage('raw'),lines=storage('edges'),stores=[faces,lines];
 let packedRows=0;
 function rebuild(){
  for(const store of stores){
   const values=new Float32Array(rows.reduce((n,r)=>n+r[store.key].length,0));
   let at=0;
   for(const row of rows){
    const data=row[store.key];
    row[store.key+'Range']={row,start:at/6,count:data.length/6,paint:new Float32Array(7)};
    values.set(data,at);at+=data.length;
   }
   store.count=at/6;
   store.values=new Float32Array(store.count*7);
   gl.bindBuffer(gl.ARRAY_BUFFER,store.geometry);
   gl.bufferData(gl.ARRAY_BUFFER,values,gl.STATIC_DRAW);
   gl.bindBuffer(gl.ARRAY_BUFFER,store.state);
   gl.bufferData(gl.ARRAY_BUFFER,store.values.byteLength,gl.DYNAMIC_DRAW);
  }
  for(const order of orders.values())order.previous=null;
  dirty=false;packedRows=rows.length;lastVersion=null;rebuilds++;
 }
 // Only changed, visible pieces need new GPU data. Hiding a piece removes
 // its ranges and leaves the exact paint available for the next toggle.
 const next=new Float32Array(7);
 function paint(store,range,delta,color,alpha){
  if(!range.count)return;
  (alpha===1?store.opaque:store.ghost).push(range);
  next[0]=delta[0];next[1]=delta[1];next[2]=delta[2];
  next[3]=color[0];next[4]=color[1];next[5]=color[2];next[6]=alpha;
  let i=0;
  while(i<7&&next[i]===range.paint[i])i++;
  if(i===7)return;
  range.paint.set(next);
  const start=range.start*7,end=(range.start+range.count)*7;
  store.values.set(next,start);
  for(let size=7;start+size<end;size*=2)
   store.values.copyWithin(start+size,start,Math.min(start+size,end-size));
  // Combine neighboring updates, including small gaps of unchanged data.
  const last=store.changed.at(-1);
  if(last&&start-last.end<=224)last.end=end;
  else store.changed.push({start,end});
 }
 function update(options){
  for(const store of stores){
   store.opaque.length=0;store.ghost.length=0;store.changed=[];
  }
  const plain=options.edgeColor(false),selected=options.edgeColor(true);
  for(const row of rows){
   const p=row.part;
   if(!options.isShown(p))continue;
   const alpha=options.opacity(p);
   if(!(alpha>0))continue;
   const highlight=options.highlighted(p),delta=options.offset(p);
   paint(faces,row.rawRange,delta,options.color(p),alpha);
   if(options.edges||highlight)paint(lines,row.edgesRange,delta,highlight?selected:plain,alpha);
  }
  for(const store of stores){
   if(!store.changed.length)continue;
   gl.bindBuffer(gl.ARRAY_BUFFER,store.state);
   for(const {start,end} of store.changed){
    gl.bufferSubData(gl.ARRAY_BUFFER,start*4,store.values.subarray(start,end));stateUploads++;
   }
  }
  stateUpdates++;
 }
 function submit(store,active,mode,ghost){
  if(!active.length)return;
  gl.bindBuffer(gl.ARRAY_BUFFER,store.geometry);
  for(const [name,start] of [['position',0],['normal',12]]){
   gl.enableVertexAttribArray(attrs[name]);gl.vertexAttribPointer(attrs[name],3,gl.FLOAT,false,24,start);
  }
  gl.bindBuffer(gl.ARRAY_BUFFER,store.state);
  for(const [name,size,start] of [['delta',3,0],['tint',4,12]]){
   gl.enableVertexAttribArray(attrs[name]);gl.vertexAttribPointer(attrs[name],size,gl.FLOAT,false,28,start);
  }
  if(!ghost&&active.length===packedRows){gl.drawArrays(mode,0,store.count);drawCalls++;return;}
  const key=store.key+(ghost?'Ghost':'Opaque');
  let order=orders.get(key);
  if(!order){order={buffer:gl.createBuffer(),indices:new Uint32Array(0)};orders.set(key,order);}
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,order.buffer);
  // Camera movement never changes opaque order. For translucent parts compare
  // range references directly instead of building two long strings per frame.
  if(!order.previous||((ghost||order.version!==stateUpdates)&&
     (active.length!==order.previous.length||active.some((r,i)=>r!==order.previous[i])))){
   const count=active.reduce((n,r)=>n+r.count,0);
   if(order.indices.length<count)order.indices=new Uint32Array(count);
   let at=0;
   for(const r of active)for(let i=0;i<r.count;i++)order.indices[at++]=r.start+i;
   gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,order.indices.subarray(0,count),gl.DYNAMIC_DRAW);
   order.previous=active.slice();order.count=count;
  }
  order.version=stateUpdates;
  gl.drawElements(mode,order.count,gl.UNSIGNED_INT,0);drawCalls++;
 }
 function draw(options){
  const changed=options.stateVersion===undefined||lastVersion!==options.stateVersion;
  // Optional roofing arrives in small chunks. A camera-only frame continues
  // using the complete previous scene until the layer is ready and invalidated.
  if(dirty||packedRows!==rows.length&&changed)rebuild();
  if(changed||lastVersion===null){update(options);lastVersion=options.stateVersion;}
  const ghost=options.pass==='ghost',pass=ghost?'ghost':'opaque';
  if(!faces[pass].length&&!lines[pass].length)return;
  if(ghost){
   for(const range of faces.ghost)range.row.distance=options.distance(range.row.part);
   for(const range of lines.ghost)if(!range.row.rawRange.count)range.row.distance=options.distance(range.row.part);
   const farFirst=(a,b)=>b.row.distance-a.row.distance;
   faces.ghost.sort(farFirst);lines.ghost.sort(farFirst);
  }else if(options.navigation)navigationFrames++;
  gl.useProgram(program);gl.uniformMatrix4fv(u.viewProjection,false,options.viewProjection);
  gl.uniform1f(u.surfaceContrast,options.surfaceContrast?1:0);
  try{
   gl.uniform1f(u.lineMode,0);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);
   try{submit(faces,faces[pass],gl.TRIANGLES,ghost);}finally{gl.disable(gl.POLYGON_OFFSET_FILL);}
   if(lines[pass].length){gl.uniform1f(u.lineMode,1);submit(lines,lines[pass],gl.LINES,ghost);}
  }finally{gl.disableVertexAttribArray(attrs.delta);gl.disableVertexAttribArray(attrs.tint);}
 }
 const visible=store=>store.opaque.reduce((n,r)=>n+r.count,0)+store.ghost.reduce((n,r)=>n+r.count,0);
 return {register,replace,draw,get count(){return rows.length;},get stats(){
  return {pieces:rows.length,vertices:faces.count,drawCalls,stateUploads,stateUpdates,navigationFrames,
   navigationVertices:faces.count,visibleVertices:visible(faces),visibleEdges:visible(lines),rebuilds};
 }};
}
// TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
const api={createRenderer,createBatchRenderer,navigationMesh};
if(root.OctagonPhysicalParts)Object.assign(root.OctagonPhysicalParts,api);
if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);
// TIMESTAMP END 2026-11-10T14:00:29+00:00 | REVISION R000005
