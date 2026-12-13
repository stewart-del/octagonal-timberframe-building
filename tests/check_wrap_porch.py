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

def check(source):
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
    assert len(new)==len(arch['parts'])+34 and len(change[2])==31
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
    fit=json.load(gzip.open(ROOT/'src/fitted-parts.json.gz'))
    with open(source) as file:
        for line in file:
            record=json.loads(line)
            key=record['id']
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
            if key in events and (key not in pieces or key in change[2] and key.startswith('PIER-')):
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
                pieces[key]=fit['receivers'].get(key,fit['cover'].get(key,record))
    for p in fit['finish']+fit['additional']:
        pieces[p['id']]=p
    for k in ['MUD-POST-L-FRONT','MUD-THRESHOLD-CAP','PIER-2']:
        assert k in pieces,k
    ids=list(pieces)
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
    tol=1e-6*w.IN**3
    failed=[]
    checked=0
    def pairs(i,a,b):
        for j in np.flatnonzero(np.all((a<hi)&(b>lo),axis=1)):
            if i!=j:
                yield j
    for i,k in enumerate(new):
        p=obj(k)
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
