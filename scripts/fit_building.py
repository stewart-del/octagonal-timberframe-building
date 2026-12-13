# TIMESTAMP START 2026-12-12T18:40:29-05:00 | REVISION R000001
"""Rebuild and check occupied geometry in metres for the top entry study."""
from collections import Counter, defaultdict
import hashlib, gzip, json, sys, subprocess
from pathlib import Path
import numpy as np
import manifold3d as m
from plan_architectural_disassembly import scene_from_payload, ROOT, VOLUME_TOLERANCE_M3
from rtree.index import Index

INCH = .0254
EPS = min(1e-6 * INCH**3, VOLUME_TOLERANCE_M3)

def audit(scene):
    ids = [k for k,p in scene.parts.items() if not is_nail(p)]
    boxes = np.array([scene.solids[k].bounding_box() for k in ids])
    hits = []
    checks = 0
    peak = 0.
    from rtree.index import Property
    index = Index(properties=Property(dimension=3))
    for i,k in enumerate(ids):
        a = boxes[i]
        for j in index.intersection(a):
            b = boxes[j]
            if any(a[d+3] <= b[d] or b[d+3] <= a[d] for d in range(3)):
                continue
# TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
            # Check every candidate pair even when another script invokes this audit.
# TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
            common = scene.solids[k] ^ scene.solids[ids[j]]
            volume = common.volume()
            assert np.isfinite(volume) and common.status()==m.Error.NoError, (k, ids[j], common.status())
            checks += 1
            peak = max(peak,volume)
            if volume>EPS:
                hits.append((ids[j], k, volume/INCH**3))
        index.insert(i,a)
        if i%2000==0:print(i,len(hits),checks,flush=True)
    return dict(checked_parts=len(ids), exempt_nails=len(scene.parts)-len(ids), exact_tests=checks,
        tolerance_in3=EPS/INCH**3, max_in3=peak/INCH**3, intersections=hits)

def read(path):
    return json.load(open(path))

def run_audit():
    raw = read(sys.argv[2])
    result = audit(scene_from_payload('top-entry',raw))
    Path(sys.argv[3]).write_text(json.dumps(result))
    print({k:v if k!='intersections' else len(v) for k,v in result.items()})

def is_nail(p):
    return p.get('fastenerKind') == 'nail' or (p.get('is_fastener') and '-NAIL-' in p['id'] and not p.get('fastenerKind'))

def mesh(s):
    assert s.status()==m.Error.NoError and s.volume()>0, (s.status(),s.volume())
    data=s.to_mesh64()
    return dict(vertices=data.vert_properties[:,:3].tolist(),triangles=data.tri_verts.tolist(),volumeM3=s.volume())

def fit_windows():
    w=json.loads(json.load(gzip.open(ROOT/'scripts/fixtures/window-assembly-inputs.json.gz'))['files']['components']['content'])['units']
    for u in w:
        if u['level']!='main':continue
        a,b,c,d=u['ro']
        l,y,r,_=u['original_opening']
        n,t=np.array(u['normal']),np.array(u['tangent'])
        z=2*INCH
        def block(name,x0,x1,y0,y1):
            transform=np.array([t,[0.,1.,0.],n,u['origin']]).T
            value=m.Manifold.cube([x1-x0,y1-y0,z]).translate([x0,y0,z]).transform(transform.tolist())
            return name,value,n.tolist()
        if u['face']=='E':
            if u['id'].endswith('-L'):yield block('WIN-MAIN-E-CENTRAL-BUCK',c,-c,y,d)
            yield block(u['id']+'-BUCK-SILL',a,c,y,b)
        else:
            yield block(u['id']+'-BUCK-LEFT',l,a,y,d)
            yield block(u['id']+'-BUCK-RIGHT',c,r,y,d)
            yield block(u['id']+'-BUCK-SILL',a,c,y,b)

def roof_mats(scene):
    # Use the outside surface of each deck, including all apertures. Bridge
    # only its panel seams. Clip to the surrounding fitted solids below.
    from shapely import Polygon, union_all
    for tag in ['MAIN'+str(i) for i in range(8)]+['PORCHL','PORCHR']:
        first='CEDAR-'+tag+'-C00-S000'
        n=np.array(scene.parts[first]['removal_normal'])
        tang=np.cross(n,[0,1,0])
        tang/=np.linalg.norm(tang)
        R=np.column_stack([tang,np.cross(n,tang),n])
        prefix='ROOF-SHEATH-'+tag[-1]+'-' if tag.startswith('MAIN') else tag+'-DECK-'
        regions=[]
        for k,p in scene.parts.items():
            if not k.startswith(prefix) or p.get('is_fastener'):continue
            v=np.array(p['vertices'])@R
            top=v[:,2].max()
            for tri in v[np.array(p['triangles'])]:
                if tri[:,2].min()>top-1e-7:
                    regions.append(Polygon(tri[:,:2]))
        deck=union_all(regions, grid_size=1e-8).buffer(.0021,join_style=2).buffer(-.0021,join_style=2).simplify(1e-7)
        section=m.CrossSection([np.array(r.coords[:-1]) for g in getattr(deck,'geoms',[deck]) for r in [g.exterior,*g.interiors]],m.FillRule.EvenOdd)
        low=top+.025003*INCH
        # The drainage mat compresses over successive membrane laps. Relieve
        # each occupied footprint from below rather than cutting both faces
        # of thin overlapping folded sheets into the mat.
        high=top+.31*INCH
        value=section.extrude(high-low).transform(np.column_stack([R,n*low]).tolist())
        yield 'CedarBreather-'+tag,value,n.tolist()

def clearance_tool(scene,key):
    p=scene.parts[key]
    original=scene.solids[key]
    if p.get('fastenerKind')!='screw':
        # Outside clearance on backing and tape at the threshold.
        if key.startswith('AIR-'):
            return original.minkowski_sum(m.Manifold.cube([.00004]*3,True))
        return original
    v=original.to_mesh64().vert_properties[:,:3]
    axis=-np.array(p['withdrawal_direction'],float)
    axis/=np.linalg.norm(axis)
    u=np.cross(axis,[0.,1.,0.] if abs(axis[1])<.9 else [1.,0.,0.])
    u/=np.linalg.norm(u)
    R=np.column_stack([u,np.cross(axis,u),axis])
    local=v@R
    center=(local.max(0)+local.min(0))*.5
    radial=np.linalg.norm(local[:,:2]-center[:2],axis=1)
    levels=np.round(local[:,2]-center[2],10)
    zs=np.unique(levels)
    if len(zs)>12 or len(zs)<2:
        return original.minkowski_sum(m.Manifold.cube([.00004]*3,True))
    # Circumscribe each step at its actual axial position. Keep a free
    # withdrawal profile all the way to the head, including the shoulder.
    rings=[]
    n=16
    for z in zs:
        radii=radial[levels==z]
        rings.append((radii.min(),radii.max()))
    clear=0.000012
    sections=[]
    for i,(a,b) in enumerate(zip(zs,zs[1:])):
        r=max(rings[i][0],rings[i+1][1])
        r=max(r,*[t[1] for t in rings[i+1:]])
        r=(r+clear)/np.cos(np.pi/n)
        if sections and abs(r-sections[-1][2])<1e-8:sections[-1][1]=b
        else:sections.append([a,b,r])
    if len(sections)>1:
        # Some screws enter on a bevel. Continue the head pocket out of
        # the entry face so that neither rim catches on withdrawal.
        sections[0][0]-=.018
    holes=[m.Manifold.cylinder(b-a+2*clear,r,r,n).translate([0,0,a-clear]) for a,b,r in sections]
    result=m.Manifold.batch_boolean(holes,m.OpType.Add).transform(np.column_stack([R,R@center]).tolist())
    return result

def projected_notch(solid,other,n,depth):
    # Move only the local notch edge away from the cap/hip flashing. A
    # through-notch keeps the mat from interlocking with the valley folds.
    axis=np.array(n)
    t=np.cross(axis,[0,1,0]);t/=np.linalg.norm(t)
    R=np.column_stack([t,np.cross(axis,t),axis])
    low=depth-.31*INCH
    part=other.trim_by_plane(n,low).trim_by_plane((-axis).tolist(),-depth-.00002)
    if part.is_empty():return None
    footprint=part.transform(np.column_stack([R.T,np.zeros(3)]).tolist()).project().offset(.00006)
    if footprint.is_empty():return None
    return footprint.extrude(.36*INCH).transform(np.column_stack([R,axis*(low-.0002)]).tolist())

def primary_fit(scene, baseline, save):
    cuts=defaultdict(list)
    for a,b,v in baseline['intersections']:
        if is_nail(scene.parts[a]) or is_nail(scene.parts[b]):continue
        if scene.parts[a].get('fastenerKind')=='screw':a,b=b,a
        if not (scene.parts[b].get('fastenerKind')=='screw' or a.startswith(('CEDAR-','VDSA-','MUD-THRESHOLD'))):
            raise ValueError((a,b))
        cuts[a].append(b)
    for k,p in scene.parts.items():
        if k.startswith('FLOOR-SUBFLOOR-') and p.get('is_fastener') and '-SCREW-' in k:
            cuts[k.split('-SCREW-')[0]].append(k)
    tools={}
    for idx,(a,targets) in enumerate(cuts.items()):
        if idx%100==0:print('cuts',idx,a,flush=True)
        original=scene.solids[a]
        for b in targets:
            if b not in tools:
                if b.startswith('FLOOR-SUBFLOOR-'):
                    v=scene.solids[b].to_mesh64().vert_properties[:,:3]
                    x,y,z=(v.min(0)+v.max(0))/2
                    tools[b]=m.Manifold.cylinder(.09,.092*INCH/np.cos(np.pi/16),.092*INCH/np.cos(np.pi/16),16).rotate([-90,0,0]).translate([x,y-.045,z])
                else:tools[b]=clearance_tool(scene,b)
        s=m.Manifold.batch_boolean([original,*[tools[b] for b in targets]],m.OpType.Subtract)
        if a.startswith('CEDAR-'):s=max(s.decompose(),key=lambda c:c.volume())
        assert s.status()==m.Error.NoError and s.volume()>0,(a,s.status(),s.volume())
        if s.volume()<.75*original.volume() or len(s.decompose())>1:
            print('inspect',a,round(s.volume()/original.volume(),6),[round(i.volume()/INCH**3,7) for i in s.decompose()][:6],flush=True)
        save(a,s)
    # Clear nominally flush edges at the copper returns and trimmer seats.
    for i in range(8):
        angle=(i+.5)*np.pi/4
        d=np.array([np.cos(angle),-1/(3*np.cos(np.pi/8)),-np.sin(angle)])
        k='VDSA-CUP%d-FIELD-00'%i
        tool=scene.solids['CU-DRIP-CUP-EAVE-%d-S0'%i]
        save(k,scene.solids[k]-tool.translate(-d*.000008))
    for k,b in [('02',5),('10',1)]:
        name='FLOOR-NOTCH-TRIMMER-'+k+'-2'
        tool=scene.solids['POST-BEARING-STAND-%d-SIDE1'%b]
        save(name,scene.solids[name]-tool.minkowski_sum(m.Manifold.cube([.000012]*3,True)))
    # The two membrane edges meet at the centreline. Relieve the return by 5 microns.
    key='VDSA-CUP-HIP-7'
    v=np.array(scene.parts[key]['vertices'])
    v[:,1]-=.138071187*np.maximum(0,.000005-v[:,2])
    v[:,2]=np.maximum(v[:,2],.000005)
    save(key,m.Manifold(m.Mesh64(v,np.array(scene.parts[key]['triangles'],dtype=np.uint64))))

def add_missing(scene,save):
    from itertools import chain
    for key,solid,n in chain(fit_windows(),roof_mats(scene)):
        mat=key.startswith('CedarBreather')
        attributes=dict(id=key,name=('Ventilation mat · '+key[14:] if mat else key.replace('-',' ').title()),
            displayRole='roofCover' if mat else 'wallStructure',schematicKind='roofCover' if mat else 'wallFrame',
            group='roof_covering' if mat else 'wall_framing',color=[.33,.31,.29] if mat else [.73,.52,.32],
            material='CedarBreather ventilation mat envelope' if mat else 'wood window buck',
            schematic=True,is_timber=False,removal_normal=n,center=list((np.array(solid.bounding_box()[:3])+solid.bounding_box()[3:])/2),
            status='Proposed fit from the current deck and cedar bed' if mat else 'Proposed fit from the unit rough opening and jamb depth')
        original=solid.volume()
        box=np.array(solid.bounding_box())
        hits=[]
        if mat:
            axis=np.array(n);t=np.cross(axis,[0,1,0]);t/=np.linalg.norm(t)
            R=np.column_stack([t,np.cross(axis,t),axis])
            levels=solid.to_mesh64().vert_properties[:,:3]@axis
            low,high=min(levels),max(levels)
        for k,p in scene.parts.items():
            if is_nail(p):continue
            other=scene.solids[k]
            bb=other.bounding_box()
            if any(bb[i]>=box[3+i]-1e-10 or bb[3+i]<=box[i]+1e-10 for i in range(3)):continue
            if (solid^other).volume()>1e-15:
                if mat and k.startswith('VDSA-'):
                    local=other.transform(np.column_stack([R.T,np.zeros(3)]).tolist())
                    for layer in range(12):
                        z=low+layer*.025*INCH
                        if z>=high or z>local.bounding_box()[-1]:break
                        slice=local.trim_by_plane([0,0,1],z)
                        if slice.is_empty():break
                        plan=slice.project().offset(.000014*(13-layer))
                        if plan.is_empty():continue
                        relief=plan.extrude(z-low+.02501*INCH+.0001)
                        hits.append(relief.transform(np.column_stack([R,axis*(low-.0001)]).tolist()))
                    continue
                elif mat:
                    depth=np.max(solid.to_mesh64().vert_properties[:,:3]@np.array(n))
                    other=projected_notch(solid,other,n,depth)
                    if other is None:continue
                else:
                    other=clearance_tool(scene,k) if p.get('fastenerKind')=='screw' else other.minkowski_sum(m.Manifold.cube([.00004]*3,True))
                hits.append(other)
        solid=m.Manifold.batch_boolean([solid,*hits],m.OpType.Subtract)
        assert solid.status()==m.Error.NoError,(key,solid.status())
        parts=[s for s in solid.decompose() if s.volume()>EPS]
        assert parts,key
        if mat:parts=[s for s in parts if s.volume()>.0001*original]
        if len(parts)>1:solid=m.Manifold.compose(parts)
        else:solid=parts[0]
        print(key,len(hits),len(parts),round(solid.volume()/original,4),flush=True)
        assert solid.volume()>.45*original,key
        scene.parts[key]=attributes
        save(key,solid)

def rebuild(raw,baseline,work):
    raw['parts']=[p for p in raw['parts'] if not p['id'].startswith('FLOOR-BAMBOO-BOARD-')]
    raw['parts']+=read(work/'hex.json')
    scene=scene_from_payload('top-entry',raw)
    patch={}
    def save(key,value):
        scene.solids[key]=value
        patch[key]=mesh(value)
    cache=work/'bores4.gz'
    if cache.exists():
        patch=json.load(gzip.open(cache))
        scene.solids.update(scene_from_payload('top-entry',{'parts':[dict(id=k,**p) for k,p in patch.items()]}).solids)
    else:
        primary_fit(scene,baseline,save)
        cache.write_bytes(gzip.compress(json.dumps(patch,separators=(',',':')).encode(),1,mtime=0))
    matcache=work/'missing.gz'
    if matcache.exists():
        for p in json.load(gzip.open(matcache)):
            scene.parts[p['id']]=p
            patch[p['id']]={k:p[k] for k in ['vertices','triangles','volumeM3']}
    else:
        add_missing(scene,save)
    for k,geom in patch.items():
        p=scene.parts[k]
        for attr in ('mesh_instance','faces','display_mesh','edges'):p.pop(attr,None)
        p.update(geom)
        if 'volume_m3' in p:p['volume_m3']=geom['volumeM3']
    (work/'patch.json').write_text(json.dumps(list(patch)))
    raw['parts']=list(scene.parts.values())
    (work/'after.json').write_text(json.dumps(raw,separators=(',',':')))
    print('saved',len(raw['parts']),len(patch))

if __name__=='__main__' and sys.argv[1]=='fit':
    work=Path(sys.argv[2])
    rebuild(read(work/'before.json'),read(work/'baseline.json'),work)

if __name__=="__main__" and sys.argv[1]=="audit":run_audit()
def publish(work,final=False):
    from fitted_scene import compressed,sha
    from assembly_step_publication import validate_document
    q=read(work/('resolved-order.json' if final else 'ordered.json'))
    q['paths']=read(work/('corrected.json' if final else 'paths.json'))
    for name in ['src/fitted-parts.json.gz','src/assembly-step-schedule.json.gz','scripts/frame-paths.json.gz']:
        q['sources'][name]=sha(ROOT/name)
    assert set(q['paths'])==set(q['physical_ids'])
    validate_document(q)
    compressed('src/fitted-schedule.json.gz',q)
    physical=read(work/'final4.json')
    assert not physical['intersections'],physical['intersections'][:2]
    audit={'scope':'Top-entry study, saved dimensions. Geometry only. Structural capacity, site access, temporary shoring and lifting are outside the checks.',
        'sources':{n:sha(ROOT/n) for n in ['src/fitted-parts.json.gz','src/fitted-schedule.json.gz','scripts/fit_building.py','scripts/sweep_fit.cpp','scripts/fit_motion.py','scripts/fitted_scene.py','scripts/hex-floor.cjs','src/ordered-explode.js','src/viewer.template.html']},
        'components':len(q['physical_ids']),'assembly_steps':len(q['installation_events']),
        'assembled':physical,'frame_and_cupola':{'steps':len(q['frameSteps']),'parts':sum(len(g['paths']) for g in q['frameSteps'])},
        'motion':read(work/('verified-motion.json' if final else 'motion-check.json')),
        'finish':{'pattern':'Concentric hexagons','pieces':561,'underlayment':'8 cork pieces above 28 structural panels','thickness_in':.375,'floor_area_sqft':sum(t['volumeM3']/.009525 for t in read(work/'hex.json'))/.3048**2,'cut_edges':'External geometry only. Confirm miter attachment and carton lengths.'}}
# TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
    if not final:audit['motion']['review']=read(work/'fail.json')
    else:
        audit['connections']=read(work/'joints.json')
        assert not audit['connections']['exceptions']
        assert audit['motion']['system']['pieces']==len(q['physical_ids'])
        assert audit['motion']['system']['steps']==len(q['installation_events'])
        assert all(not audit['motion'][k]['conflicts'] for k in ('frame','system'))
        for name in ('scripts/complete_fit.py','scripts/fit-routing.json.gz','scripts/frame-paths.json.gz',
                     'tests/check_fitted_motion.py','tests/test_fitted_building.py','tests/fitted-playback.cjs'):
            audit['sources'][name]=sha(ROOT/name)
# TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
    (ROOT/'public/review/fitted-audit.json').write_text(json.dumps(audit,indent=2))

if __name__=='__main__' and sys.argv[1]=='publish':publish(Path(sys.argv[2]),'final' in sys.argv)
# TIMESTAMP END 2026-12-12T18:40:29-05:00 | REVISION R000001
