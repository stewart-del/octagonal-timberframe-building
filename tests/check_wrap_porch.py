# TIMESTAMP START 2026-12-13T08:51:43-05:00 | REVISION R000002
"""Intersect new porch parts with each other and nearby retained model solids."""
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from functools import lru_cache
import numpy as np
import manifold3d as m
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import wrap_porch as w

# TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
def check_canopy(layout,pieces):
    from shapely.geometry import Polygon, LineString
    from shapely.ops import unary_union
    # Use installed solids, independent of the descriptive dimensions.
# TIMESTAMP START 2026-12-13T10:39:25-05:00 | REVISION R000008
    from shapely import polygons
    def site(piece):
        return np.array(piece['vertices'])@w.BASIS.T
    def projection(p):
        tri=site(p)[np.array(p['triangles']),:2]
        # The union of projected upward faces covers the closed solid.
        # Only vertical faces have zero projected area.
        return unary_union(polygons(tri[np.linalg.det(tri[:,1:]-tri[:,:1])>1e-12]))
    def projected(prefix):
        return unary_union([projection(p) for k,p in pieces.items() if k.startswith(prefix)])
    fields=unary_union([projection(p) for p in pieces.values()
                        if p.get('surface') and p.get('canopyFace') is not None])
    backing=projected('WRAP-ROOF-DECK-')
    assert fields.symmetric_difference(backing).area<1e-7
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    # Check the full annulus against its intended perimeter and the actual
    # deck under the pans. There must be no missing hip or unclosed eighth bay.
    roof=layout['canopy']
    area=Polygon(roof['outer'],[roof['inner']])
    assert fields.symmetric_difference(area).area<1e-7
    joined=fields.buffer(1e-10)
    assert joined.geom_type=='Polygon' and len(joined.interiors)==1
    retained=projected(('ROOF-SHEATH-','VDSA-EAVE-STARTER-MAIN')+
                       tuple(f'CEDAR-MAIN{i}-C0{j}-' for i in range(8) for j in range(2)))
    surface=unary_union([fields,retained])
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
    d,p,q,r,s,t,u,a,b,c=np.array(layout['corners'])
    pad=w.E*1.037
    covered=Polygon([d,p,q,r,s,t,u+pad,a+pad,b,c])
    missing=covered.difference(surface)
    assert missing.area<1e-8,(missing.area,missing.bounds)
    # Rotation to site axes and back can leave sub-ulp slivers in GEOS.
    # Consolidate the projection only. Solid intersections use unrounded vertices.
    joined=surface.intersection(covered).buffer(1e-10)
    assert joined.geom_type=='Polygon' and not len(joined.interiors)
    # Measure actual fascia contact and overlap. A roof floating above
    # the octagon could pass every plan coverage test and still fail here.
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    for i,face in enumerate(('N','NW','W','SW','S','SE','E','NE')):
        index=i
        axis=np.array([-np.sin(i*np.pi/4),np.cos(i*np.pi/4)])
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
        apron=site(pieces[f'WRAP-ROOF-APRON-HEAD-{i}-0'])
        ledger=site(pieces[f'WRAP-ROOF-LEDGER-{i}'])
        trim=np.concatenate([site(p) for k,p in pieces.items()
                             if k.startswith(f'BOX-MAIN-{face}-FASCIA-')])
        cedar=np.concatenate([site(p) for k,p in pieces.items()
                              if k.startswith(f'CEDAR-MAIN{index}-C00-')])
        radius=lambda v:v[:,:2]@axis
        assert abs(radius(trim).max()-radius(ledger).min())<1e-8
        assert trim[:,2].min()<ledger[:,2].min()<ledger[:,2].max()<trim[:,2].max()
        drip=radius(cedar).max()
        assert drip-radius(apron).min()>.02 and radius(apron).max()>drip
        assert cedar[:,2].min()>apron[:,2].max()
        turn=site(pieces[f'WRAP-ROOF-UPSTAND-{i}-0'])
        extension=site(pieces[f'WRAP-ROOF-LAP-SLOPE-{i}'])
        leg=site(pieces[f'WRAP-ROOF-LAP-BACK-{i}'])
        assert abs(radius(leg).max()-radius(turn).min())<1e-8
        assert abs(radius(extension).max()-drip-4.5*w.IN)<1e-8
        assert radius(extension).min()<drip<radius(extension).max()<radius(apron).max()
        assert cedar[:,2].min()>extension[:,2].max()>turn[:,2].max()
        # Compare the two surfaces at the same distance from the wall.
        # The end returns reach farther inboard, past the ends of the lap.
        level_at_wall=(apron[:,2]+radius(apron)/12).max()
        assert np.min(extension[:,2]+radius(extension)/12-level_at_wall)>.015
        assert abs((extension[:,2]+radius(extension)*.20).min()-
                   (turn[:,2].max()+radius(turn).max()*.20))<1e-8
        # On each face every pan and apron has the same outward fall.
        for piece in pieces.values():
            if piece.get('surface') and piece.get('canopyFace')==i:
                vs=site(piece)
                assert abs((vs[:,2]+radius(vs)/12).max()-
                           (apron[:,2]+radius(apron)/12).max())<1e-8
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    front=LineString([d,p,q,r,s,t,u+pad,a+pad])
    outer=LineString([*roof['outer'],roof['outer'][0]])
    assert outer.difference(surface.boundary.buffer(1e-7)).length<1e-8
    assert abs(front.distance(outer)-31*w.IN)<1e-8
    guard=projected('WRAP-GUARD-').union(projected('WRAP-POST-'))
    # The guard caps project beyond the edge. Keep the full 30 in past them.
    assert guard.distance(outer)>=30*w.IN-1e-8
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
    bearing=unary_union([projection(p) for p in pieces.values() if p.get('wrapPorch') and
          (p.get('blockingFor') or '-JOIST-' in p['id'] or '-RIB-' in p['id'])])
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
    posts=0
    for k,piece in pieces.items():
        if piece.get('canopyPanel'):
            vertices=np.array(piece['vertices'])@w.BASIS.T
            for tri in piece['triangles']:
                v=vertices[tri]
                n=np.cross(v[1]-v[0],v[2]-v[0])
                if abs(n[2])>1e-9:
# TIMESTAMP START 2026-12-13T10:39:25-05:00 | REVISION R000008
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
                    slope=1/12
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
                    assert abs(np.linalg.norm(n[:2])/abs(n[2])-slope)<1e-8
# TIMESTAMP END 2026-12-13T10:39:25-05:00 | REVISION R000008
        if k.startswith('WRAP-ROOF-POST-'):
            footprint=projection(piece)
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
            pier=pieces[piece['postPier']]
            assert footprint.difference(projection(pier)).area<1e-8,k
            if piece['postSupport']=='blocked girder':
                assert footprint.difference(bearing).area<1e-8,k
                assert abs(piece['postBase']-w.DECK+1.5*w.IN)<1e-9
            else:
                assert abs(piece['postBase']-site(pier)[:,2].max())<1e-9
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
            posts+=1
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
    assert posts==32
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
    # Trace the route at deck height even over the lower steps.
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
    passage=-w.A-1.19
    route=LineString([[-w.A-.35,0],[passage,0],[passage,w.H],[passage,w.H+.4],
                      (c+r)/2,(b+s)/2,(b+t)/2,(u+a)/2+pad*.89]).buffer(.36)
    heights=[]
    for key,piece in pieces.items():
        if not (piece.get('canopy') or key.startswith(('MUD-','PORCH','BOX-MAIN','WIN-MAIN'))):
            continue
        low=min(x[1] for x in piece['vertices'])
        high=max(x[1] for x in piece['vertices'])
        if high<.15 or low>3.9:continue
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
        # Knee braces flank the circulation route. Check all of them against
        # the full-width passage below, including the entry and stair turns.
        if piece.get('canopy') and piece.get('postBase') is None and not piece.get('kneeBrace'):
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
            assert low-w.DECK>2.1,key
        if route.intersects(projection(piece)):heights.append((low-w.DECK,key))
    minimum=min(heights)
    assert minimum[0]>2.1,minimum
    print(dict(overhangIn=round(front.distance(outer)/w.IN,3),coveredM2=round(covered.area,3),
               routeMinimumM=round(minimum[0],3),posts=posts),flush=True)


def check(source):
# TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
    f=json.loads((ROOT/'src/floor-foundation-solids.json').read_text())
    f['fittedDetails']={}
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
    arch={'parts':[],'replaceSchematicIds':[]}
    change=w.integrate(f,arch)
    q=w.reschedule(json.load(gzip.open(ROOT/'src/fitted-schedule.json.gz')),*change)
    events={k:g['sequence'] for g in q['installation_events'] for k in g['member_ids']}
    pieces={p['id']:p for p in arch['parts']}
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
    for p in f['parts']:
        if p['id'].startswith('PIER-'):
            pieces[p['id']]=p
    # Keep both zones of each original pier in the actual audit, even at the hub.
    new=list(pieces)
    for k,pad in change[2].items():
        col=pieces[k+'-BELOW']
        base=pieces[pad]
        assert events[pad]<events[k]==events[k+'-BELOW']
        assert np.allclose(np.array(base['center'])[[0,2]],np.array(col['center'])[[0,2]],rtol=0,atol=1e-12)
        assert abs(min(v[1] for v in col['vertices'])-max(v[1] for v in base['vertices']))<1e-12
        assert abs(min(v[1] for v in base['vertices'])-w.GRADE+60*w.IN)<1e-12
        assert abs(base['volumeM3']-base['padWidthM']**2*base['padThicknessM'])<1e-12
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
    assert len(new)==len(arch['parts'])+34 and len(change[2])==56
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
    fit=json.load(gzip.open(ROOT/'src/fitted-parts.json.gz'))
    with open(source) as file:
        for line in file:
            record=json.loads(line)
            key=record['id']
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
            if key in events and key not in change[3]['prior'] and (
                    key not in pieces or key in change[2] and key.startswith('PIER-')):
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
                pieces[key]=fit['receivers'].get(key,fit['cover'].get(key,record))
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    for p in fit['finish']+fit['additional']:
        if p['id'] in events and p['id'] not in change[3]['prior']:
            pieces[p['id']]=p
    for src,dest in change[3]['donors'].items():
        pieces[dest]=dict(w.west_roof.turn(pieces[src]),id=dest)
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    w.west_roof.fit_mat(pieces)
    for k in ['WRAP-ROOF-POST-IN0','MUD-THRESHOLD-CAP','PIER-2']:
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
        assert k in pieces,k
# TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
    check_canopy(f['wrapPorch'],pieces)
    ids=list(pieces)
# TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
    mins,maxs=[],[]
    for k,p in pieces.items():
        verts=np.asarray(p['vertices'])
        mins.append(verts.min(0))
        maxs.append(verts.max(0))
    lo,hi=np.array(mins),np.array(maxs)
    @lru_cache(maxsize=3000)
    def obj(key):
        mesh=w.solid(pieces[key])
        assert mesh.status()==m.Error.NoError and mesh.volume()>0,key
        return mesh
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
    tol=1e-6*w.IN**3
    # Check contacts in the fitted mesh, independently from inventory counts.
    # A small displacement into the mating face must encounter real material.
    def seats(part,receiver,direction):
        displaced=obj(part).translate(1e-4*np.asarray(direction))
        contact=displaced^obj(receiver)
        assert contact.status()==m.Error.NoError and contact.volume()>tol,(part,receiver)
    braces=[k for k in new if pieces[k].get('kneeBrace')]
    assert len(braces)==61
    for k in braces:
        item=pieces[k]
        post,header=item['bracePost'],item['braceHeader']
        assert events[post]<events[k]<events[header]
        direction=np.array(q['paths'][k][0])
        seats(k,post,-direction/np.linalg.norm(direction))
        seats(k,header,[0,1,0])
        # A visible butt joint alone is insufficient. Each end has a tenon
        # projecting into the mortise and clears the other solid when seated.
        assert min(v[1] for v in pieces[header]['vertices'])+.04<max(v[1] for v in item['vertices'])
        assert len(obj(k).decompose())==1
    girders=[k for k in new if '-BEAM-' in k]
    for k in new:
        item=pieces[k]
        if not item.get('postPier'):
            continue
        for plate in item['postPlates']:
            seats(k,plate,[0,1,0])
            assert events[k]<events[plate]
        pier=item['postPier']
        assert events[pier]<events[k]
        if item['postSupport']=='pier':
            seats(k,pier,[0,-1,0])
        else:
            blocks=[b for b in new if pieces[b].get('blockingFor')==k]
            assert blocks,k
            under=[g for g in girders if (obj(pier).translate([0,.0001,0])^obj(g)).volume()>tol]
            assert len(under)==1,(k,under)
            for b in blocks:
                seats(k,b,[0,-1,0])
                seats(b,under[0],[0,-1,0])
                assert events[pier]<events[under[0]]<events[b]<events[k]
    print(dict(seatedBraceEnds=2*len(braces),seatedPosts=32),flush=True)
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    failed=[]
    checked=0
    assert len(change[3]['donors'])==1798
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
    def pairs(i,a,b):
        for j in np.flatnonzero(np.all((a<hi)&(b>lo),axis=1)):
            if i!=j:
                yield j
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    # Compare the rotated, uncut shell against adjoining roof and wall solids.
    # Fastener penetrations are not solid-to-solid envelope interfaces.
    import re
    finish=('ROOF-SHEATH-', 'CEDAR-', 'CedarBreather-', 'VDSA-', 'BOX-MAIN-',
            'ROOF-BLOCK-', 'ENV-', 'J2-', 'R2', 'R3', 'P2', 'P3', 'ROOF-CURB-')
    def shell(key):
        return (key.startswith(finish) and not key.startswith('CEDAR-MAT-')
                and '-8D-' not in key and not re.search(r'-N[0-9]+\Z',key))
    face=set(change[3]['donors'].values())
    clashes=[]
    total=0
    for i,k in enumerate(ids):
        if k not in face or not shell(k): continue
        for j in pairs(i,lo[i],hi[i]):
            other=ids[j]
            if (other in face and j<i) or not shell(other):continue
            common=obj(k)^obj(other)
            assert common.status()==m.Error.NoError,(k,other)
            total+=1
            if abs(common.volume())>tol:
                clashes.append((k,other,common.volume()/w.IN**3))
    print(dict(restoredWest=total,conflicts=len(clashes)),clashes[:12],flush=True)
    assert not clashes
    for i,k in enumerate(new):
        p=obj(k)
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
        assert abs(p.volume()-pieces[k]['volumeM3'])<tol
        for j in pairs(i,lo[i],hi[i]):
            if j<i:continue
            other=ids[j]
            common=p^obj(other)
            assert common.status()==m.Error.NoError,(k,other)
            checked+=1
            if abs(common.volume())>tol:
                failed.append((k,other,common.volume()/w.IN**3))
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
    print(dict(porchAndFoundation=len(new),assembledComparisons=checked,conflicts=len(failed),thresholdM3=tol),flush=True)
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
    for row in failed[:40]:
        print(*row)
    assert not failed
    # Every new movement is a single straight translation. An enclosing swept
    # hull is conservative. For a nonconvex solid that triggers a hit, test
    # the original mesh plus every leading face prism over the same segment.
    traversals=0
    swept_errors=[]
    for i,k in enumerate(new):
        direction=np.asarray(q['paths'][k][0])
        path_min=lo[i]+np.minimum(0,direction)
        path_max=hi[i]+np.maximum(0,direction)
        others=[j for j in pairs(i,path_min,path_max) if events[ids[j]]<events[k]]
        if not others:
            continue
        shape=obj(k)
        sweep=m.Manifold.batch_hull([shape,shape.translate(direction)])
        for j in others:
            traversals+=1
            hit=sweep^obj(ids[j])
            assert hit.status()==m.Error.NoError
            if hit.volume()<=tol:
                continue
            verts=np.array(pieces[k]['vertices'])
            for face in pieces[k]['triangles']:
                a,b,c=tri=verts[face]
                if np.dot(np.cross(b-a,c-a),direction)<=0:
                    continue
                hull=m.Manifold.hull_points(np.concatenate((tri,tri+direction)))
                section=hull^obj(ids[j])
                assert section.status()==m.Error.NoError
                if section.volume()>tol:
                    swept_errors.append((k,ids[j],section.volume()/w.IN**3))
                    break
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
    print(dict(movingPorchAndFoundation=len(new),sweptComparisons=traversals,conflicts=len(swept_errors)))
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
    for row in swept_errors[:20]:
        print(*row)
    assert not swept_errors
    return checked

if __name__=='__main__':
    if len(sys.argv)>1:
        check(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'adjacent.jsonl'
            subprocess.run(['node',str(ROOT/'tests/wrap-porch.cjs'),'--interfaces',str(src)],check=True,cwd=ROOT)
            check(src)
# TIMESTAMP END 2026-12-13T08:51:43-05:00 | REVISION R000002
