# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
"""Restore the west face from the uncut, rotationally equivalent north roof.
Rotate actual fitted solids, instance transforms and motion paths together.
"""
import re

NORTH=('ROOF-SHEATH-0-', 'CEDAR-MAIN0-', 'VDSA-MAIN0-', 'CEDAR-MAT-MAIN0-',
       'VDSA-EAVE-STARTER-MAIN0', 'CedarBreather-MAIN0', 'BOX-MAIN-N-',
       'BOXFIX-MAIN-N-', 'BOXNAIL-BOX-MAIN-N-')


def west_id(key):
    key=key.replace('MAIN0','MAIN2').replace('MAIN-N-','MAIN-W-')
    key=key.replace('ROOF-SHEATH-0-','ROOF-SHEATH-2-').replace('ROOF-CURB-0','ROOF-CURB-2')
    key=re.sub(r'ROOF-BLOCK-0-(\d+)-',lambda m:f'ROOF-BLOCK-2-{22+int(m[1])}-',key)
    key=key.replace('ENV-N-','ENV-W-').replace('ENV-NW-','ENV-SW-').replace('ENV-NE-','ENV-NW-')
    key=key.replace('FAST-ENV-W-TOP-0-DIAG-0','FAST-ENV-W-TOP-0-00')
    return re.sub(r'\b([PRJ])([01])\b',lambda m:m[1]+str(int(m[2])+2),key)


WEST=tuple(map(west_id,NORTH))


def rotate(v):
    x,y,z=v
    return [z,y,-x]


def turn(part):
    def convert(key,val):
        if isinstance(val,str):
            return west_id(val)
        if isinstance(val,dict):
            return {west_id(k):convert(k,v) for k,v in val.items()}
        if isinstance(val,list):
            if key in ('center','removal_normal','normal','withdrawal_direction','exploded_offset',
                       'label_position','strength_axis','rigid_seating_translation_in'):
                return rotate(val)
            if key in ('vertices','panel_bottom_polygon_m','panel_top_polygon_m'):
                return list(map(rotate,val))
            if key=='transform':
                return [val[2],val[1],[-x for x in val[0]]]
            if key in ('edges','triangles','faces'):
                return val
            return [convert('',v) for v in val]
        return val
    result=convert('',part)
    if 'roof_face' in result:
        result['roof_face']=2
    if result.get('face')=='N':
        result['face']='W'
    if 'id' in result:
        result['restoredWest']=True
        result.pop('causalSourcePoseSha256',None)
        result.pop('penetrationCheck',None)
        if 'causalMetadataStatus' in result:
            result['causalMetadataStatus']='ROTATED_LAYOUT_UNVERIFIED'
    return result


def fit_mat(parts):
    """Trim the restored ventilation mat to the actual west hip and cupola flashings."""
    import wrap_porch as w
    mat=parts['CedarBreather-MAIN2']
    body=w.solid(mat)
    for key in ('VDSA-MAIN-HIP-2','VDSA-MAIN-HIP-3','VDSA-CUPWALL-UPTURN-2',
                'VDSA-CUPWALL-CORNER-2','VDSA-CUPWALL-CORNER-3'):
        body=body-w.solid(parts[key])
    assert body.status()==w.m.Error.NoError and body.volume()>0
    mesh=body.to_mesh64()
    mat.update(vertices=mesh.vert_properties[:,:3].tolist(),
               triangles=mesh.tri_verts.tolist(),volumeM3=body.volume())


def restore(foundation,arch,q):
    donors={k:west_id(k) for k in q['physical_ids'] if k.startswith(NORTH)}
    prior={k for k in q['physical_ids'] if k.startswith(WEST)}
    if arch['parts']:
        parts={p['id']:p for p in arch['parts']}
        assert donors.keys()<=parts.keys(),donors.keys()-parts.keys()
        arch['parts']=[p for p in arch['parts'] if p['id'] not in prior]
        arch['parts'].extend(turn(parts[k]) for k in donors)
        fit_mat({p['id']:p for p in arch['parts']})
        fitted=foundation['fittedDetails']
        for k in prior:
            fitted.pop(k,None)
        fitted.update({dest:turn(fitted[k]) for k,dest in donors.items() if k in fitted})
    return dict(donors=donors,prior=prior,obsolete=prior-set(donors.values()))


def schedule(q,change):
    donors,prior=change['donors'],change['prior']
    def pair(keys):
        return [item for k in keys if k not in prior
                for item in ([k,donors[k]] if k in donors else [k])]
    for name in ('physical_ids','progressive_application'):
        q[name]=pair(q[name])
    for group in q['installation_events']+q['milestones']:
        group['member_ids']=pair(group['member_ids'])
    # The west door wall closes later than the north wall. Stage the inner
    # ledger and soffit in their original order after the west wall sheathing.
    events=q['installation_events']
    first=next(i for i,g in enumerate(events) if 'BOX-MAIN-W-INNER-LEDGER' in g['member_ids'])
    end=next(i for i,g in enumerate(events) if 'ENV-W-PLY-01' in g['member_ids'])+1
    delayed=[]
    for event in events[first:end]:
        ids=event['member_ids']
        trim=[k for k in ids if k.startswith(WEST[6:])]
        if trim:
            delayed.append(dict(event,member_ids=trim))
            event['member_ids']=[k for k in ids if k not in trim]
    events[end:end]=delayed
    for key,values in q['prerequisite_groups'].items():
        q['prerequisite_groups'][key]=pair(values)
    for key in prior:
        for field in ('paths','prerequisites_by_piece','prerequisite_groups_by_piece'):
            q[field].pop(key,None)
    for k,dest in donors.items():
        q['paths'][dest]=list(map(rotate,q['paths'][k]))
        q['prerequisites_by_piece'][dest]=list(map(west_id,q['prerequisites_by_piece'][k]))
        q['prerequisite_groups_by_piece'][dest]=q['prerequisite_groups_by_piece'][k][:]
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
