// TIMESTAMP START 2026-11-05T04:09:58+00:00 | REVISION R000018
/* Quantities follow the installed model, independently of display/explode state. */
(function(root){
'use strict';
const I=.0254,FT=12*I,YD3=27*FT**3;
const num=(value,places=3)=>Number(value.toFixed(places)).toLocaleString('en-US',{maximumFractionDigits:places});
// TIMESTAMP START 2026-11-05T08:49:48+00:00 | REVISION R000037
function meshVolume(part){
 const origin=part.vertices[0],v=part.vertices.map(p=>p.map((x,i)=>x-origin[i]));let volume=0;
 for(const [ia,ib,ic] of part.triangles){const a=v[ia],b=v[ib],c=v[ic];volume+=(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6;}
 if(!(volume>0&&Number.isFinite(volume)))throw Error('Invalid concrete occupied mesh: '+part.id);return volume;
}
// TIMESTAMP END 2026-11-05T08:49:48+00:00 | REVISION R000037
// TIMESTAMP START 2026-11-10T16:59:11+00:00 | REVISION R000014
function localBounds(part,porch){
 if(part.localBounds)return part.localBounds;
 const bounds=[Infinity,-Infinity,Infinity,-Infinity,Infinity,-Infinity];
 for(const vertex of part.vertices){const point=porch.local(vertex);for(let k=0;k<3;k++){bounds[2*k]=Math.min(bounds[2*k],point[k]);bounds[2*k+1]=Math.max(bounds[2*k+1],point[k]);}}
 if(!bounds.every(Number.isFinite))throw Error('Missing concrete geometry: '+part.id);
 return bounds;
}
// TIMESTAMP END 2026-11-10T16:59:11+00:00 | REVISION R000014
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
function build(foundation,porch,{allowance=.10,tubeStockLengthM=12*FT,actualTubeDiameterM=null,includePorch=true}={}){
 if(!includePorch){
  porch={components:[]};
  foundation={...foundation,pads:foundation.pads?.filter(p=>p.padFor.startsWith('PIER-'))};
 }
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
 if(!(allowance>=0&&allowance<=1))throw Error('Concrete allowance must be between zero and one');
 const columns=foundation.piers.map(p=>{
  const diameterM=actualTubeDiameterM??p.diameterM,lengthM=p.aboveGradeM+p.embedDepthM;
  if(!(diameterM>0&&lengthM>0&&tubeStockLengthM>=lengthM))throw Error('Invalid tube diameter or stock shorter than cut length');
  return {id:p.id,area:'Main building',shape:'round',diameterM,lengthM,aboveGradeM:p.aboveGradeM,belowGradeM:p.embedDepthM,centerM:[p.centerM[0],p.gradeY_M,p.centerM[2]],topY_M:p.topY_M,bottomY_M:p.gradeY_M-p.embedDepthM,netVolumeM3:Math.PI*diameterM**2*lengthM/4,form:'Sonotube round concrete form',stockLengthM:tubeStockLengthM,offcutM:tubeStockLengthM-lengthM,diameterBasis:actualTubeDiameterM==null?'Nominal modeled diameter; confirm actual inside diameter':'User-entered actual inside diameter'};
 });
 const supportParts=porch.components.filter(p=>p.mudroomRole==='foundation');
 const ids=[...new Set(supportParts.map(p=>p.id.replace(/-BELOW$/,'')))];
 for(const id of ids){
  const zones=supportParts.filter(p=>p.id===id||p.id===id+'-BELOW'),above=zones.find(p=>!p.underground),below=zones.find(p=>p.underground);
  if(zones.length!==2||!above||!below)throw Error('Missing continuous porch column zone: '+id);
// TIMESTAMP START 2026-11-10T16:59:11+00:00 | REVISION R000014
  const a=localBounds(above,porch),b=localBounds(below,porch);
// TIMESTAMP END 2026-11-10T16:59:11+00:00 | REVISION R000014

  if(Math.abs(a[2]-b[3])>1e-9||[0,1,4,5].some(k=>Math.abs(a[k]-b[k])>1e-9))throw Error('Discontinuous porch column: '+id);
  const widthM=a[1]-a[0],depthM=a[5]-a[4],lengthM=a[3]-b[2];
  columns.push({id,area:'Porch',shape:'rectangular',widthM,depthM,lengthM,aboveGradeM:a[3]-a[2],belowGradeM:b[3]-b[2],centerM:[above.center[0],a[2],above.center[2]],topY_M:a[3],bottomY_M:b[2],netVolumeM3:widthM*depthM*lengthM,form:'Square forms; not a round Sonotube'});
 }
// TIMESTAMP START 2026-11-05T08:49:48+00:00 | REVISION R000037
 const total=items=>items.reduce((sum,p)=>sum+p.netVolumeM3,0),columnVolumeM3=total(columns);
 const pours=porch.components.filter(p=>['floor','stair'].includes(p.mudroomRole)&&p.material.startsWith('cast-in-place concrete')).map(p=>{
// TIMESTAMP START 2026-11-10T16:59:11+00:00 | REVISION R000014
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
  const b=localBounds(p,porch);return {id:p.id,name:p.name,area:p.mudroomRole==='stair'?'Exterior stairs and landings':'Porch pan and drain channel',shape:'formed mesh',dimensionsM:[b[1]-b[0],b[3]-b[2],b[5]-b[4]],netVolumeM3:meshVolume(p),form:p.wrapPorch?'North stair landing':'Shared pan/stair formwork',volumeBasis:'Actual closed occupied mesh; slope, drain and outlet voids retained'};
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP END 2026-11-10T16:59:11+00:00 | REVISION R000014

 });
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
 if(includePorch&&!pours.length)throw Error('Missing modeled stair landing concrete');
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
 const pads=foundation.pads||[],byColumn=new Map(pads.map(p=>[p.padFor,p]));
 if(pads.length&&(byColumn.size!==columns.length||pads.length!==columns.length))throw Error('Footing count mismatch');
 let padVolumeM3=0;
 if(pads.length)for(const column of columns){
  const p=byColumn.get(column.id);
  if(!p||Math.abs(column.bottomY_M-(p.center[1]+p.padThicknessM/2))>1e-8)throw Error('Footing elevation mismatch for '+column.id);
  const volume=meshVolume(p);padVolumeM3+=volume;
  pours.push({id:p.id,name:p.name,area:column.area+' footings',shape:'square pad',
   dimensionsM:[p.padWidthM,p.padThicknessM,p.padWidthM],netVolumeM3:volume,form:'Square footing study'});
 }
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
 const panVolumeM3=total(pours.filter(p=>p.area==='Porch pan and drain channel')),stairVolumeM3=total(pours.filter(p=>p.area==='Exterior stairs and landings')),netVolumeM3=columnVolumeM3+panVolumeM3+stairVolumeM3+padVolumeM3;
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
 return {columns,pours,padVolumeM3,padCount:pads.length,allowance,columnVolumeM3,panVolumeM3,stairVolumeM3,netVolumeM3,orderVolumeM3:netVolumeM3*(1+allowance),mainVolumeM3:total(columns.filter(p=>p.area==='Main building')),porchVolumeM3:total(columns.filter(p=>p.area==='Porch')),tubeCount:columns.filter(p=>p.shape==='round').length,tubeStockLengthM,totalTubeOffcutM:columns.reduce((s,p)=>s+(p.offcutM||0),0),squareColumnFormSideAreaM2:columns.filter(p=>p.shape==='rectangular').reduce((s,p)=>s+2*(p.widthM+p.depthM)*p.lengthM,0),basis:'Column heights stop at the upper surface of each footing. The pad and landing quantities use the modeled solids. Buried and exposed zones count as one shaft.',exclusions:'Reinforcement, excavation, bedding, mix and anchors remain unspecified.',designStatus:'Geometry takeoff, not foundation sizing. Verify soils, frost depth, bearing, reinforcement, concrete strength, anchors and bracing before ordering.'};
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP END 2026-11-05T08:49:48+00:00 | REVISION R000037
}
function quantity(volumeM3){return num(volumeM3/YD3,4)+' yd³ / '+num(volumeM3/FT**3,3)+' ft³ / '+num(volumeM3,4)+' m³';}
function section(p){return p.shape==='round'?num(p.diameterM/I)+' in diameter':num(p.widthM/I)+' × '+num(p.depthM/I)+' in square';}
function csv(report){
// TIMESTAMP START 2026-11-05T08:49:48+00:00 | REVISION R000037
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
 const rows=[['ID','Area','Form','Section or bounding dimensions (in)','Total length (in)','Above grade (in)','Below grade (in)','Net concrete (yd3)','Net concrete (m3)','Stock length (ft)','Offcut (ft)'],...report.columns.map(p=>[p.id,p.area,p.form,section(p),p.lengthM/I,p.aboveGradeM/I,p.belowGradeM/I,p.netVolumeM3/YD3,p.netVolumeM3,p.stockLengthM?p.stockLengthM/FT:'',p.offcutM?p.offcutM/FT:'']),...report.pours.map(p=>[p.id,p.area,p.form,p.dimensionsM.map(x=>num(x/I,5)).join(' × '),'','','',p.netVolumeM3/YD3,p.netVolumeM3,'','']),['TOTAL COLUMNS','','','','','','',report.columnVolumeM3/YD3,report.columnVolumeM3],['TOTAL SQUARE FOOTINGS','','','','','','',report.padVolumeM3/YD3,report.padVolumeM3],['TOTAL PAN AND CHANNEL','','','','','','',report.panVolumeM3/YD3,report.panVolumeM3],['TOTAL STAIRS AND LANDINGS','','','','','','',report.stairVolumeM3/YD3,report.stairVolumeM3],['TOTAL MODELED CONCRETE','','','','','','',report.netVolumeM3/YD3,report.netVolumeM3],['ORDER WITH '+num(report.allowance*100)+'% ALLOWANCE','','','','','','',report.orderVolumeM3/YD3,report.orderVolumeM3]];
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP END 2026-11-05T08:49:48+00:00 | REVISION R000037
 return rows.map(row=>row.map(value=>'"'+String(typeof value==='number'?Number(value.toFixed(8)):value).replace(/"/g,'""')+'"').join(',')).join('\r\n')+'\r\n';
}
function render(host,report,document){
 host.replaceChildren();
 const add=(tag,text,parent=host)=>{const el=document.createElement(tag);el.textContent=text;parent.appendChild(el);return el;};
 add('h3','Forms and concrete · '+report.columns.length+' continuous columns');
// TIMESTAMP START 2026-11-05T08:49:48+00:00 | REVISION R000037
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
 add('p','Net modeled concrete '+quantity(report.netVolumeM3));
 if(report.padCount)add('p',report.padCount+' square footings use '+quantity(report.padVolumeM3)+'. Each is included once in the net total.');
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP END 2026-11-05T08:49:48+00:00 | REVISION R000037
 add('p','Order allowance '+num(report.allowance*100)+'%: '+quantity(report.orderVolumeM3));
// TIMESTAMP START 2026-11-05T08:49:48+00:00 | REVISION R000037
 add('p','Main columns: '+quantity(report.mainVolumeM3)+'. Porch columns: '+quantity(report.porchVolumeM3)+'.');
// TIMESTAMP START 2026-12-13T08:51:43-05:00 | REVISION R000002
 add('p',(report.panVolumeM3?'Porch pan and channel '+quantity(report.panVolumeM3)+'. ':'')+'Exterior stairs and landings use '+quantity(report.stairVolumeM3)+'.');
// TIMESTAMP END 2026-12-13T08:51:43-05:00 | REVISION R000002
// TIMESTAMP END 2026-11-05T08:49:48+00:00 | REVISION R000037
 const round=report.columns.filter(p=>p.shape==='round'),example=round[0];
 if(example)add('p',round.length+' round forms, '+section(example)+': cut each to '+num(example.lengthM/I)+' inches from '+num(report.tubeStockLengthM/FT)+'-foot stock. Each leaves '+num(example.offcutM/FT)+' feet; total offcut '+num(report.totalTubeOffcutM/FT)+' feet. '+example.diameterBasis+'.');
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
 add('p',report.porchVolumeM3?report.columns.filter(p=>p.shape==='rectangular').length+' porch columns need square forms.':'Porch off. Quantities cover the main building only.');
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
 const table=add('table',''),head=add('thead','',table),hr=add('tr','',head);
 for(const label of ['Pier / form','Section','Full pour length','Exposed / buried','Net concrete'])add('th',label,hr);
 const body=add('tbody','',table);
 for(const p of report.columns){const tr=add('tr','',body);for(const value of [p.id+' · '+p.form,section(p),num(p.lengthM/I,5)+' in',num(p.aboveGradeM/I,5)+' / '+num(p.belowGradeM/I)+' in',num(p.netVolumeM3/YD3,6)+' yd³'])add('td',value,tr);}
// TIMESTAMP START 2026-11-05T08:49:48+00:00 | REVISION R000037
// TIMESTAMP START 2026-12-13T08:51:43-05:00 | REVISION R000002
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
 add('h4',report.padCount?(report.stairVolumeM3?'Square footings and north stair landing':'Main building footings'):'Additional concrete');
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
// TIMESTAMP END 2026-12-13T08:51:43-05:00 | REVISION R000002
 const poursTable=add('table',''),poursHead=add('thead','',poursTable),poursRow=add('tr','',poursHead);
 for(const label of ['Piece','Maximum bounding width × height × depth','Net concrete'])add('th',label,poursRow);
 const poursBody=add('tbody','',poursTable);
 for(const p of report.pours){const row=add('tr','',poursBody);for(const value of [p.id+' · '+p.name,p.dimensionsM.map(x=>num(x/I,5)).join(' × ')+' in',num(p.netVolumeM3/YD3,6)+' yd³'])add('td',value,row);}
// TIMESTAMP END 2026-11-05T08:49:48+00:00 | REVISION R000037
 add('p',report.basis);add('p',report.exclusions);add('p',report.designStatus);
 const link=add('a','Sonoco round-form dimensions and pouring instructions');link.href='https://www.sonoco.com/sites/default/files/files/Sonotube%C2%AE%20Round%20Concrete%20Forms%20product%20brochure.pdf';link.target='_blank';link.rel='noopener';
}
// TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
function footingDrawing(foundation,study,basis){
 const {pads,piers}=foundation,points=pads.map(p=>{
  const dot=u=>p.center.reduce((sum,v,k)=>sum+u[k]*v,0);
  return {p,e:dot(basis[0]),n:dot(basis[1])};
 });
 const svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 1040" role="img" aria-label="Spread footings and below-grade depth comparison"><rect width="1100" height="1040" fill="#fffdf8"/><g font-family="Arial,sans-serif" fill="#20334c">'];
 const text=(x,y,t,size=16,weight=400)=>svg.push('<text x="'+x+'" y="'+y+'" font-size="'+size+'" font-weight="'+weight+'">'+t+'</text>');
 const line=(x,y,X,Y,dash='')=>svg.push('<path d="M'+x+' '+y+'L'+X+' '+Y+'" stroke="#72808b" stroke-width="1.5" stroke-dasharray="'+dash+'"/>');
 const rect=(x,y,w,h,fill)=>svg.push('<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+fill+'" stroke="#23364a" stroke-width="1.4"/>');
 const inches=m=>Math.round(m/I);
 text(40,50,'SQUARE FOOTINGS   /   STUDY',26,700);text(40,81,study.notice,15);
 line(40,100,1060,100);text(40,136,'01   /   Plan   ·   North up',19,700);
 for(const {p,e,n} of points){
// TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
  const x=355+36*e,y=466-36*n,w=p.padWidthM*36,main=p.padFor.startsWith('PIER-');
  rect(x-w/2,y-w/2,w,w,main?'#afc6da':'#efc591');
  if(main)svg.push('<circle cx="'+x+'" cy="'+y+'" r="'+(.2032*36)+'" fill="#f9faf9" stroke="#20334c"/>');
  else rect(x-.127*36,y-.127*36,.254*36,.254*36,'#fff9f4');
// TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
 }
 line(685,125,685,780);
 text(714,137,'02   /   Section through a pier',19,700);
 const grade=304,scale=4.1,base=grade+inches(study.depth)*scale,top=base-inches(study.thickness)*scale;
 rect(756,grade,241,base-grade,'#f1e9d8');line(718,grade,1046,grade);
 text(913,grade-12,'Grade',15,600);
 rect(844,grade-24*scale,16*scale,top-grade+24*scale,'#cad6df');
 rect(876.8-inches(study.mainWidth)*scale/2,top,inches(study.mainWidth)*scale,base-top,'#92b2cd');
 text(923,401,inches(study.shaft)+' in shaft',15,600);
 text(938,base-10,inches(study.thickness)+' in pad',15,600);
 text(748,base+25,'Pad bottom at '+inches(study.depth)+' in below grade',16,600);
 line(724,grade+72*scale,1047,grade+72*scale,'6 5');
 text(748,grade+72*scale+24,'Previous shaft bottom at 72 in',15);
 text(711,681,'The wider base changes the area',17);text(711,705,'in contact with the soil. Actual loads',17);
 text(711,729,'and allowable bearing still need',17);text(711,753,'site-specific review.',17);
 line(40,792,1060,792);
 for(const [main,label,side,count,y] of [[true,'Building',study.mainWidth,piers.length,843],[false,'Porch',study.porchWidth,pads.length-piers.length,896]]){
// TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
  if(!count)continue;
  rect(44,y-20,22,22,main?'#afc6da':'#efc591');
// TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
  const shaftArea=main?Math.PI*8**2:10**2,area=inches(side)**2;
  text(83,y,label+'   /   '+count+' pads',18,600);
  text(313,y,inches(side)+' × '+inches(side)+' × '+inches(study.thickness)+' in',18,600);
  text(572,y,area+' in² per pad   ·   '+(area/shaftArea).toFixed(2)+' × shaft area',18);
 }
 line(40,931,1060,931);
 text(40,970,'Concept dimensions only. Soil conditions and frost protection may require a different depth or size.',17,600);
 text(40,998,'Shaft length below grade excludes pad thickness. Plate locations follow the current 3D model.',16);
 svg.push('</g></svg>');return svg.join('');
}
const api={build,quantity,section,csv,render,footingDrawing};root.OctagonFoundationTakeoff=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
// TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
})(typeof globalThis!=='undefined'?globalThis:this);
// TIMESTAMP END 2026-11-05T04:09:58+00:00 | REVISION R000018
