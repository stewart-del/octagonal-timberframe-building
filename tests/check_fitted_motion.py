# TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
"""Reconstruct the fitted model from committed assets and repeat the checks.

Run python3 tests/check_fitted_motion.py with Node, C++17 and the geometry
requirements available. No historical physical report or cached BVH is used.
"""
import sys, json, gzip, tempfile, subprocess, os
from pathlib import Path
from collections import Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from complete_fit import verify, Checks, normalize, read, save
from current_physical_scene import payload
from fit_building import audit, scene_from_payload, EPS, INCH
from center_brace_tenons import cylinder
from assembly_step_publication import validate_document

def load():
    raw=payload('top-entry',ROOT/'src/review-architectural-solids.json',allow_staging=True)
    with gzip.open(ROOT/'src/fitted-parts.json.gz') as f: fit=json.load(f)
    parts={p['id']:p for p in raw['parts'] if not p['id'].startswith('FLOOR-BAMBOO-BOARD-')}
    for p in fit['finish']+fit['additional']:
        assert p['id'] not in parts
        parts[p['id']]=p
    for k,x in (fit['cover']|fit['receivers']).items():
        p=parts[k]
        for name in ('faces','edges','display_mesh','mesh_instance'):p.pop(name,None)
        p.update(x)
        if 'volume_m3' in p:p['volume_m3']=x['volumeM3']
    raw['parts']=list(parts.values())
    return raw

def joints(scene,q):
    model=read(ROOT/'src/top-entry-proposed-model.json')
    groups=[q['installation_events'],q['frameSteps']]
    orders=[{k:i for i,g in enumerate(seq) for k in g.get('member_ids',g.get('paths'))} for seq in groups]
    failures=[];counts=Counter()
    for i in range(8):
        for part,size in [('P',8),('C',6)]:
            assert scene.parts[part+str(i)]['dimensions']['width_in']==size
    for j in model['tenon_schedule']:
        axis=np.asarray(j.get('projection_direction',j['insertion_direction']))
        depth=float(np.ptp(np.asarray(j['connector']['vertices'])@axis))
        assert abs(depth-j['projection_m'])<1.e-8,j['id']
        counts[round(depth/INCH)]+=1
        a,b=[scene.solids[j[k]] for k in ('donor','receiver')]
        gap=a.min_gap(b,.01)
        if gap>1.e-7:failures.append([j['id'],'gap',gap])
    print('joint depths (in)',dict(counts),'gaps',len(failures),failures[:4],flush=True)
    pegs=0
    least=1.e6
    for p in model['parts']:
        if not p.get('is_fastener') or p['id'].startswith('M-TMP-SCREW-'):continue
        k=p['id'];pg=p.get('peg_geometry',{})
        receivers=p.get('joint_members') or [pg['donor'],pg['receiver']]
        assert len(receivers)>=2,k
        peg=scene.solids[k]
        vertices=np.asarray(peg.to_mesh64().vert_properties[:,:3])
        axis=np.array(p.get('withdrawal_direction',p['axis_direction']),float)
        axis/=np.linalg.norm(axis)
        lo,hi=min(vertices@axis),max(vertices@axis)
        c=pg.get('bore_center_world',p['center']);r=p['dimensions']['width_m']/2
        # A narrow annulus just outside the dowel must intercept retained
        # material in each of the two intended mating members.
        surround=cylinder(c,axis,lo,hi,r+.02*INCH)-cylinder(c,axis,lo-.001,hi+.001,r+.001*INCH)
        area=surround.volume()/(hi-lo)
        for b in receivers:
            for order in orders:
                if order[k]<order[b]:failures.append([k,b,'order'])
            length=(surround^scene.solids[b]).volume()/area/INCH
            least=min(least,length)
            if length<.25:failures.append([k,b,'engagement',length])
        pegs+=1
    print('engagement',pegs,least,'issues',len(failures),failures[:8],flush=True)
    return dict(measured_joints=sum(counts.values()),projection_inches={str(k):v for k,v in counts.items()},frame_pegs=pegs,
        minimum_equivalent_surround_in=least,scope='Connector depth, contact, peg placement order and annular wood engagement in the two named members. No capacity claim.',exceptions=failures)

def run(work):
    raw=load()
    with gzip.open(ROOT/'src/fitted-schedule.json.gz') as f:q=validate_document(json.load(f))
    scene=scene_from_payload('top-entry',raw)
    assert set(scene.parts)==set(q['physical_ids'])==set(q['paths'])
    assert len(scene.parts)==33609
    stats=joints(scene,q)
    save(work/'joints.json',stats)
    collision=audit(scene)
    save(work/'final4.json',collision)
    print('solid checks',collision['exact_tests'],len(collision['intersections']),flush=True)
    assert not collision['intersections']
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++17","-O3","-fPIC","-shared",str(ROOT/'scripts/sweep_fit.cpp'),"-o",str(work/'sweep.so')],check=True)
    paths={k:normalize(v) for k,v in q['paths'].items()}
    films=set(q['progressive_application'])
    assert {k for k,v in paths.items() if all(not np.any(x) for x in v)}==films
    for g in q['installation_events']:
        if set(g['member_ids'])&films:assert len(g['member_ids'])==1 and g['kind']=='apply'
    verify(work,q,paths,Checks(work,raw,scene.parts))
    assert not stats['exceptions'],stats['exceptions'][:3]
if __name__=='__main__':
    if len(sys.argv)==2:run(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as d:run(Path(d))
# TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
