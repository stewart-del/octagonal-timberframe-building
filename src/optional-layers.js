// TIMESTAMP START 2026-11-10T13:28:50+00:00 | REVISION R000001
(function(root){
'use strict';
function layer(part){
 if(part.is_fastener||part.group==='joinery_pegs'||part.group==='wall_joinery_pegs')return 'fasteners';
// TIMESTAMP START 2026-11-10T13:55:48+00:00 | REVISION R000004
 // Explicit structural roles take precedence over legacy covering metadata.
 if(part.displayRole==='roofCover'||(!part.displayRole&&part.schematicKind==='roofCover'))return 'roofing';
// TIMESTAMP END 2026-11-10T13:55:48+00:00 | REVISION R000004
 return null;
}
function create(parts,{load,hydrate,register,schedule=()=>new Promise(resolve=>setTimeout(resolve,0))}){
 const enabled={fasteners:false,roofing:false},ready={fasteners:false,roofing:false},pending=new Map();
 const members={fasteners:parts.filter(p=>layer(p)==='fasteners'),roofing:parts.filter(p=>layer(p)==='roofing')};
 function shown(part){const name=layer(part);return !name||(enabled[name]&&ready[name]);}
 async function ensure(name){
  if(!Object.hasOwn(enabled,name))throw Error('Unknown optional layer');
  if(ready[name])return;
  if(!pending.has(name))pending.set(name,(async()=>{
   const bundle=await load(name);
   // Validate the entire bundle before touching the live scene, so retry is safe.
   for(const part of members[name])if(part.deferredLayer&& !bundle?.parts?.[part.id])throw Error('Missing optional component '+part.id);
   for(let i=0;i<members[name].length;i++){
    const part=members[name][i];
    if(part.deferredLayer){
     const value=hydrate(bundle.parts[part.id],bundle.prototypes||{});
     Object.defineProperties(part,Object.getOwnPropertyDescriptors(value));
     delete part.deferredLayer;
    }
    register(part,bundle?.meshCache?.get(part.id));
    if(i%64===63)await schedule();
   }
   ready[name]=true;
  })().finally(()=>pending.delete(name)));
  return pending.get(name);
 }
 async function set(name,value){
  if(!Object.hasOwn(enabled,name))throw Error('Unknown optional layer');
  enabled[name]=!!value;
  if(value)await ensure(name);
 }
 return {enabled,ready,members,shown,ensure,set};
}
const api={layer,create};root.OctagonOptionalLayers=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);
// TIMESTAMP END 2026-11-10T13:28:50+00:00 | REVISION R000001
