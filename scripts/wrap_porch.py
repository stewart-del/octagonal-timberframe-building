# TIMESTAMP START 2026-12-13T08:51:43-05:00 | REVISION R000002
"""Build the approved W / NW deck and north stair in site coordinates, in metres."""
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import subprocess

import manifold3d as m
import numpy as np

from assembly_step_publication import validate_document

ROOT = Path(__file__).resolve().parents[1]
IN = .0254
A = 14.305038547102168 * 12 * IN  # finished north siding plane
H = A * math.tan(math.pi/8)
L = 2*H
GRADE, DECK = -1.0783812, -6*IN
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
STEPS, RUN = 5, 11*IN
RISE = (DECK-GRADE)/(STEPS+1)
FLIGHT = STEPS*RUN
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
E, N = np.eye(2)
s, c = math.sin(math.pi/8), math.cos(math.pi/8)
BASIS = np.array([[s,0,c],[c,0,-s],[0,1,0]])
WOOD, RIM, RAIL, STONE = [.72,.47,.27], [.51,.29,.15], [.63,.37,.19], [.54,.55,.54]
FOUND, BASE, FRAME, FLOOR, LAND, STAIR, GUARD = (
    'Concrete foundations','Porch girders','Porch joists','West and northwest decking',
    'Turning landings and west entry','North stair and grade landing','Porch and stair guards')
# TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
import porch_roof, porch_frame, west_roof
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
PHASES = [FOUND,BASE,FRAME,FLOOR,LAND,STAIR,GUARD,*porch_roof.PHASES]
# TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005


def solid(record):
    return m.Manifold(m.Mesh64(np.asarray(record['vertices'],float),
                               np.asarray(record['triangles'],np.uint64)))


def prism(poly, low, high):
    # CCW in the horizontal east/north plane. Heights can follow stair rake.
    poly = np.asarray(poly)
    if np.linalg.det(poly[1:3]-poly[0]) < 0:
        poly = poly[::-1]
    n = len(poly)
    pts = [[x,y,z(x,y) if callable(z) else z] for z in (low,high) for x,y in poly]
    faces = []
    for i in range(n):
        j = (i+1)%n
        faces.extend([[i,j,j+n],[i,j+n,i+n]])
    for i in range(1,n-1):
        faces.extend([[0,i+1,i],[n,n+i,n+i+1]])
    return solid(dict(vertices=pts@BASIS,triangles=faces))


def square(p,w):
    return [p+(x*E+y*N)*w/2 for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]


def rect(p,u,v,x,y,w,d):
    a = p+x*u+y*v
    return [a,a+w*u,a+w*u+d*v,a+d*v]


def generate():
    a,b,c0,d = H*E+A*N, -H*E+A*N, -A*E+H*N, -A*E-H*N
    u, v = (b-c0)/L, (N-E)/math.sqrt(2)
    w0,w1,nw0,nw1,nn,ne = d-L*E,c0-L*E,c0+L*v,b+L*v,b+L*N,a+L*N
    output, events = [], defaultdict(list)
    outside = [d,w0,w1,nw0,nw1,nn,ne]
    layout = dict(side=L, deck=DECK, grade=GRADE, run=RUN, rise=RISE, apothem=A,
                  corners=np.array([*outside,a,b,c0]).tolist(),basis=BASIS.tolist(),
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
                  stepCount=STEPS, flight=FLIGHT, stairDirection='west', guardHeight=36*IN)
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
    def add(key,name,phase,role,obj,color=WOOD,**extra):
        assert obj.status()==m.Error.NoError and obj.volume()>0, key
        mesh=obj.as_original().simplify(1e-10).to_mesh64()
        points=mesh.vert_properties[:,:3]
        center=(points.min(0)+points.max(0))/2
        coords=points@BASIS.T
        lo,hi=coords.min(0),coords.max(0)
        ident = ('MUD-' if role=='foundation' else 'WRAP-')+key
        stone=color==STONE
        output.append(dict(id=ident,name=name,center=center.tolist(),vertices=points.tolist(),
            triangles=mesh.tri_verts.tolist(),volumeM3=obj.volume(),color=color,wrapPorch=True,
# TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
            material=extra.get('roofMaterial','cast-in-place concrete' if stone else 'exterior timber'),
# TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
# TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
            is_timber=not stone and extra.get('roofMaterial')!='copper',is_fastener=False,group='porch_construction',schematic=True,
# TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
            schematicKind='mudroom',displayRole='mudroom',mudroomRole=role,constructionPhase=phase,
            capacity_verified=False,geometryProfile='Porch layout study. Connections and load capacity remain unverified.',
            localBounds=[lo[0],hi[0],lo[2],hi[2],lo[1],hi[1]],**extra))
        return ident
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
    def record(phase,ids,approach=None):
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
        events[phase].append(dict(phase=phase,kind='cast' if phase==FOUND else 'place',
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
            member_ids=ids,status='ORDER_DETERMINED_PATH_UNVERIFIED'))
        if approach is not None:
            events[phase][-1]['approach']=approach
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
    def one(key,name,phase,role,obj,color=WOOD):
        record(phase,[add(key,name,phase,role,obj,color)])
    under,joist,girder = DECK-1.5*IN,DECK-7.5*IN,DECK-15.5*IN
    piers=[]
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    def bearing(pos,top=girder):
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
        piers.append(pos.tolist())
        number=len(piers)
        ids=[]
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
        for suffix,lo,hi in [('',GRADE,top),('-BELOW',GRADE-72*IN,GRADE)]:
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
            ids.append(add(f'SUPPORT-{number:02}{suffix}','Porch column '+str(number),FOUND,'foundation',
                          prism(square(pos,10*IN),lo,hi),STONE,underground=bool(suffix),displayOpacity=.28 if suffix else 1))
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
        record(FOUND,ids)
        return ids[0]
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010

# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    # The former gable and its four seats have been removed. Run the
    # west boards continuously through those locations.
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
    # The retained floor return already reaches the door. Close its exposed riser.
    one('ENTRY','West doorway step',LAND,'floor',
        prism(rect(-A*E,E,N,-.0179,-.474,.038,.948),DECK,-.077),RIM)
    # Two full-depth squares. Boards span the transverse joists.
    for label,p,along,out in [('W',d,N,-E),('NW',c0,u,v)]:
        def panel(x,y,w,depth,z0,z1):
            return prism(rect(p,along,out,x,y,w,depth),z0,z1)
        for j,x in enumerate([.35,L-.35]):
            for y in [.38,L-.38]:
                bearing(p+x*along+y*out)
            one(f'{label}-BEAM-{j+1}',label+' porch girder',BASE,'framing',
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
                panel(x-.1016,.025,.2032,L-.025,girder,joist),RIM)
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
        for j,y in enumerate(np.linspace(.057,L-.025,11)):
            one(f'{label}-JOIST-{j+1:02}',label+' porch joist',FRAME,'framing',
                panel(.002,y-.024,L-.004,.048,joist,under),RIM)
        boards=[]
        for j in range(25):
            board=panel(j*L/25+.002,.018,L/25-.004,L-.018,under,DECK)
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
            # Both bays now use uninterrupted planks.
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
            boards.append(add(f'{label}-BOARD-{j+1:02}',label+' porch board',FLOOR,'floor',
                              board,[WOOD[0]+(j%3-1)*.025,*WOOD[1:]]))
        for start in range(0,25,5):
            record(FLOOR,boards[start:start+5])

    # Level fan infill, separate from both square footprints.
    for label,p,x,y in [('TURN-W',c0,w1,nw0),('TURN-N',b,nw1,nn)]:
        f,g=x-p,y-p
        def fan(l,r,t0,t1):
            return [p+t*((1-k)*f+k*g) for k,t in [(l,t0),(r,t0),(r,t1),(l,t1)]]
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
        station,last=porch_frame.fan_position(L) if label=='TURN-N' else (.89,.86)
        for i,t in enumerate([.23,station]):
            for k in ([.5] if i==0 else [.19 if label=='TURN-N' else .14,last]):
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
                bearing(p+t*((1-k)*f+k*g))
            one(f'{label}-BEAM-{i+1}','Turning platform girder',BASE,'framing',
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
                prism(fan(.01,.99,t-.034,t+.034),girder,joist),RIM)
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
        for i,k in enumerate(np.linspace(.017,.983,8)):
            one(f'{label}-RIB-{i+1}','Landing rib',FRAME,'framing',
                prism(fan(k-.016,k+.016,.012,1),joist,under),RIM)
        for j in range(23):
            tile=prism(fan(.0001,.9999,(j+.025)/23,(j+.987)/23),under,DECK)
            one(f'{label}-BOARD-{j+1:02}','Level turning board',LAND,'floor',tile)

# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    # Keep both endpoints and turn the former lower steps into level landing.
    def north(x,w,lo,hi,y=.018,depth=L-.018):
        return prism(rect(b,E,N,x,y,w,depth),lo,hi)
    one('N-PAD','North stair foot landing',STAIR,'stair',
        north(FLIGHT+.002,L+1.035-FLIGHT,GRADE-.12,GRADE),STONE)
    for j,y in enumerate(np.linspace(.06,L-.06,7)):
        profile=[[.001,GRADE],[FLIGHT-.017,GRADE]]
        for i in reversed(range(STEPS)):
            z=DECK-(i+1)*RISE-1.5*IN
            profile.extend([[(i+1)*RUN-.017,z],[max(.001,i*RUN-.017),z]])
        origin=np.array([-H,A+y+.025,0])@BASIS
        transform=np.column_stack((BASIS[0],BASIS[2],-BASIS[1],origin))
        # Triangulate the section by index and use the original double-precision
        # heights for every tread bearing, including coplanar triangle edges.
        n=len(profile)
        pts=np.array([[x,z,t,1] for t in [0,.05] for x,z in profile])@transform.T
        faces=[]
        for l,r,k in m.triangulate([np.array(profile)]).tolist():
            faces.extend([[k,r,l],[l+n,r+n,k+n]])
        for k in range(n):
            t=(k+1)%n
            faces.extend([[k,t,t+n],[k,t+n,k+n]])
        stringer=solid(dict(vertices=pts,triangles=faces))
        one(f'N-STRINGER-{j+1}','North stair stepped carriage',STAIR,'stair',stringer,RIM)
    for i in reversed(range(STEPS)):
        z=DECK-(i+1)*RISE
        ids=[add(f'N-TREAD-{STEPS-i}-{j+1}',f'North stair tread {STEPS-i} of {STEPS}',STAIR,'stair',
                 north(i*RUN+j*RUN/2+.0015,RUN/2-.003,z-1.5*IN,z),
                 RAIL if j==1 else WOOD) for j in range(2)]
        ids.append(add(f'N-RISER-{STEPS-i}',f'North stair riser {STEPS-i}',STAIR,'stair',
                       north((i+1)*RUN-.017,.015,z-RISE,z-1.5*IN),RIM))
        record(STAIR,ids)
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009

    # Close the exposed floor edge beneath the siding. The stair follows
    # the wall face, with a narrow apron between the tread ends and the wall.
    one('N-APRON','North wall stair apron',STAIR,'stair',
        north(.001,L-.002,GRADE,-.001,.002,.016),RIM)
    one('NW-APRON','Northwest wall deck apron',LAND,'floor',
        prism(rect(c0,u,v,.001,.002,L-.002,.016),DECK,-.001),RIM)
    # Only exterior rails. Corner posts are inset, shared by adjoining runs.
    edge=[d-.085*E-.071*N,w0+.071*E+.071*N,w1+.071*E-.034*N,
          nw0-.071*v+.034*u,nw1-.071*v-.034*u,nn-.071*E-.071*N,
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
          nn+(FLIGHT-.071)*E-.071*N]
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
    def walk(x,y):
        return DECK-RISE*(.5+(x+H)/RUN)
    def flat(x,y):
        return DECK
    caps=[]
    def newel(key,p,base,z):
        ids=[add(key,'Exterior 4 × 4 guard post',GUARD,'framing',
                 prism(square(p,4*IN),base,z+36*IN),RAIL),
             add(key+'-CAP','Guard post cap',GUARD,'framing',
                 prism(square(p,.127),z+36*IN,z+37*IN),RIM)]
        record(GUARD,ids[:1])
        caps.append(ids[1])
    for j,(x,y) in enumerate(zip(edge,edge[1:])):
        stair=j==5
        z=walk if stair else flat
        if j==0:
            newel('POST-0',x,DECK,DECK)
        mid=(x+y)/2
        if stair:
            mid[0]=-.07
        count=2 if np.linalg.norm(y-x)>3 else 1
        nodes=[x,mid,y] if count==2 else [x,y]
        for q,(start,stop) in enumerate(zip(nodes,nodes[1:])):
            base=DECK-(1+int((stop[0]+H)/RUN))*RISE if stair else DECK
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
            # At the low end the uphill edge of the cap overlaps the rake.
            # Extend the post to clear the rail across the full cap width.
            clearance=max(0,.896+.0635*RISE/RUN-36*IN+.001) if stair else 0
            newel(f'POST-{j+1}-{q+1}',stop,base,z(*stop)+clearance)
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
            t=stop-start
            length=np.linalg.norm(t)
            t=t/length
            perp=np.array([-t[1],t[0]])
            label=f'GUARD-{j+1}-{q+1}'
            ids=[]
            for name,w,d0,d1 in [('BASE',.046,.084,.127),('TOP',.064,.805,.871),('CAP',.082,.871,.896)]:
                inset=(2*IN+w/2*min(abs(t)))/max(abs(t))+.0001
                rail=prism(rect(start,t,perp,inset,-w/2,length-2*inset,w),
                           lambda x,y:z(x,y)+d0,lambda x,y:z(x,y)+d1)
                ids.append(add(label+'-'+name,'North stair rail' if stair else 'Perimeter guard rail',
                               GUARD,'framing',rail,RIM if name=='CAP' else RAIL))
            n=math.ceil((length-.08)/.12)
            for i in range(1,n):
                pos=start+t*(.055+i*(length-.11)/n)
                picket=prism(rect(pos,t,perp,-.014,-.014,.028,.028),
                             lambda x,y:z(x,y)+.127,lambda x,y:z(x,y)+.805)
                ids.append(add(label+f'-PICKET-{i:02}','Vertical guard picket',GUARD,'framing',picket,RAIL))
            record(GUARD,ids)
    record(GUARD,caps)
# TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
    layout['piers']=piers
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
    porch_roof.build(layout,add,record,bearing,output)
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
    return output,events,layout

# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
# These are adjustable illustration inputs, not bearing or frost design values.
BEARING_DEPTH, THICKNESS = 60*IN, 8*IN
SHAFT = BEARING_DEPTH-THICKNESS
PAD_PHASE='Square spread footings'
STUDY='Illustrative depth and pad size only. Verify soil bearing, settlement, groundwater, frost and loads before construction.'


def add_footings(foundation, new, layout):
    main={p['id']:p for p in foundation['layout']['piers']}
    stems=[p for p in foundation['parts'] if p['id'].endswith('-BELOW') and p['id'].startswith('PIER-')]
    stems.extend(p for p in new if p.get('underground'))
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    assert len(stems)==len(main)+len(layout['piers'])
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
    footings={}
    for part in stems:
        key=part['id'].removesuffix('-BELOW')
        size=(24 if key in main else 20)*IN
        p=np.asarray(part['vertices'],float)
        grade=float(p[:,1].max())
        assert abs(grade-GRADE)<1e-9
        depth=grade-p[:,1].min()
        p[:,1]=grade+(p[:,1]-grade)*SHAFT/depth
        part['vertices']=p.tolist()
        part['center'][1]=grade-SHAFT/2
        part['volumeM3']*=SHAFT/depth
        if part.get('localBounds'):
            part['localBounds'][2:4]=[grade-SHAFT,grade]
        part['displayRole']='foundation'
        if key in main:
            main[key].update(embedDepthM=SHAFT,footing='PAD-'+key)
        pos=(np.array(part['center'])@BASIS.T)[:2]
        pad=prism(square(pos,size),grade-BEARING_DEPTH,grade-SHAFT)
        mesh=pad.to_mesh64()
        name='PAD-'+key
        footings[key]=name
        new.append(dict(id=name,name='Square spread footing under '+key,
            schematic=True,schematicKind='floorAssembly',group='floor_foundation_proposal',
            displayRole='foundation',is_timber=False,is_fastener=False,material='concrete',
            center=[part['center'][0],grade-SHAFT-THICKNESS/2,part['center'][2]],
            vertices=mesh.vert_properties[:,:3].tolist(),triangles=mesh.tri_verts.tolist(),
            volumeM3=pad.volume(),color=[.47,.53,.59],displayOpacity=.85,underground=True,
            padFor=key,padWidthM=size,padThicknessM=THICKNESS,padDepthM=BEARING_DEPTH,
            publishedDimensionsIn=[round(size/IN),round(size/IN),round(THICKNESS/IN)],
            constructionPhase=PAD_PHASE,capacity_verified=False,geometryProfile=STUDY))
    for p in new:
        if p.get('mudroomRole')=='foundation':
            p['displayRole']='foundation'
    layout['foundationStudy']=dict(depth=BEARING_DEPTH,shaft=SHAFT,thickness=THICKNESS,
        notice=STUDY,count=len(footings),mainWidth=24*IN,porchWidth=20*IN)
    foundation['layout']['warnings']=[STUDY if 'Six feet' in s else s for s in foundation['layout']['warnings']]
    return footings


def install_pads(q,footings,events):
    # Build pads first. Cast the two display zones of each shaft together, from
    # above its bearing plane. The same local paths run backward on removal.
    pads=[]
    frame=[]
    for key,name in footings.items():
        path=[[0,.55,0]]
        pads.append(dict(phase=PAD_PHASE,kind='cast',member_ids=[name],
                    status='ORDER_DETERMINED_PATH_UNVERIFIED'))
        q['paths'][name]=path
        q['prerequisites_by_piece'][name]=[]
        q['prerequisite_groups_by_piece'][name]=[]
        for stem in (key,key+'-BELOW'):
            q['paths'][stem]=[[0,.44,0]]
            q['prerequisites_by_piece'][stem].append(name)
        if key.startswith('PIER-'):
            frame.append(dict(phase=PAD_PHASE,duration=.16,paths={name:path}))
    for step in q['frameSteps']:
        for key in step['paths']:
            if key.startswith('PIER-'):
                step['paths'][key]=[[0,.44,0]]
    q['frameSteps']=frame+q['frameSteps']
    events[:0]=pads
    for i,g in enumerate(events,1):
        g['sequence']=i


def integrate(foundation, arch):
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    """Keep the entry threshold, restore the west roof and fit the eight eaves."""
    import gzip
    q=json.load(gzip.open(ROOT/'src/fitted-schedule.json.gz'))
    restored=west_roof.restore(foundation,arch,q)
    removed={k for event in q['installation_events'] for k in event['member_ids']
             if (event['phase'].startswith('Porch ') or 'PORCH' in k or 'VALLEY' in k
                 or k.startswith('MUD-')) and not k.startswith('MUD-THRESHOLD-')}
    removed.update(restored['obsolete'])
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
    assert not removed.intersection(k for g in q['frameSteps'] for k in g['paths'])
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
    new,events,layout=generate()
    footings=add_footings(foundation,new,layout)
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
    arch['parts']=[p for p in arch['parts'] if p['id'] not in removed]
    arch['parts'].extend(new)
    arch['replaceSchematicIds']=sorted(set(arch['replaceSchematicIds'])|removed)
    foundation['wrapPorch']=dict(layout,retired=sorted(removed))
    for key in removed:
        foundation['fittedDetails'].pop(key,None)
    foundation['fittedIds']=list(foundation['fittedDetails'])
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    return removed,events,footings,restored
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004


# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
def reschedule(q,removed,events,footings,restored):
    west_roof.schedule(q,restored)
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
    """Preserve every unaffected path and derive installation and removal together."""
    def kept(ids):
        return [k for k in ids if k not in removed]
    old=q['installation_events']
    revised=[]
    inserted=set()
    ids={phase:[k for g in batch for k in g['member_ids']] for phase,batch in events.items()}
    before={'Floor bearing and anchors':[FOUND],'Porch cast pan':[BASE,FRAME,FLOOR,LAND],
# TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
            'Porch wood stairs and landing':[STAIR,GUARD,*porch_roof.PHASES]}
# TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
    for event in old:
        for phase in before.get(event['phase'],[]):
            if phase not in inserted:
                revised.extend(events[phase])
                inserted.add(phase)
        members=kept(event['member_ids'])
        if members:
            revised.append(dict(event,member_ids=members))
    assert inserted==set(PHASES)
    for i,event in enumerate(revised,1):
        event['sequence']=i
    q['installation_events']=revised
    for name in ['paths','prerequisites_by_piece','prerequisite_groups_by_piece']:
        for k in removed:
            q[name].pop(k,None)
    by_piece=q['prerequisites_by_piece']
    for key,values in by_piece.items():
        by_piece[key]=kept(values)
    groups=q['prerequisite_groups']
    for key,values in groups.items():
        groups[key]=kept(values)
    after=q['prerequisite_groups_by_piece']
    for key,values in after.items():
        after[key]=[g for g in values if groups[g] and g!='porch-foundations-and-pan-before-posts']
    groups.pop('porch-foundations-and-pan-before-posts',None)
    for key in list(groups):
        if not groups[key]:
            del groups[key]
    cols=[g for g in q['continuous_groups'] if not removed.intersection(g['member_ids'])]
    q['continuous_groups']=cols
    for g in events[FOUND]:
        cols.append(dict(id=g['member_ids'][0],member_ids=g['member_ids'],
                         reason='One continuous square support with a translucent below-grade zone.'))
    for i,phase in enumerate(PHASES):
        group='porch-stage-'+str(i)
        if i:
            groups[group]=ids[PHASES[i-1]]
        previous=[]
        for event in events[phase]:
            for key in event['member_ids']:
# TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
# TIMESTAMP START 2026-12-13T10:39:25-05:00 | REVISION R000008
                # Limit vertical travel to the slot below the old drip. The
                # rest of the panel area is separate and approaches freely.
                dy=-.8 if i==0 else .44
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
                if key.startswith('WRAP-ROOF-PLATE-IN'):
                    dy=.08
                if key.startswith('WRAP-ROOF-LEDGER-'):
                    dy=.025
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
                if key.startswith(('WRAP-ROOF-DECK-HEAD-', 'WRAP-ROOF-APRON-HEAD-', 'WRAP-ROOF-CAP-')):
                    dy=.009
                if key.startswith(('WRAP-ROOF-UPSTAND-', 'WRAP-ROOF-LAP-')):
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
                    dy=.004
# TIMESTAMP END 2026-12-13T10:39:25-05:00 | REVISION R000008
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
                q['paths'][key]=[event.pop('approach',[0,dy,0])]
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
# TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
                by_piece[key]=previous if phase in [STAIR,GUARD] else []
                after[key]=[group] if i else []
            previous=event['member_ids']
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    # No legacy west gable post seats remain in the dependency graph.
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
    install_pads(q,footings,revised)
    all_new=list(footings.values())+sum((ids[p] for p in PHASES),[])
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
    physical=kept(q['physical_ids'])+all_new
    q['physical_ids']=physical
    q['inventory_sha256']=hashlib.sha256(json.dumps(sorted(physical),separators=(',',':')).encode()).hexdigest()
    q['progressive_application']=kept(q['progressive_application'])
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
    for milestone in q['milestones']:
        if milestone['id']=='foundation-floor':
            milestone['member_ids'][:0]=[pad for k,pad in footings.items() if k.startswith('PIER-')]
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
        milestone['member_ids']=kept(milestone['member_ids'])
        if milestone['id']=='porch-structure':
# TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
            milestone.update(name='Eight-sided roof, west and northwest bays, north stair and landing',
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
                             member_ids=milestone['member_ids']+[k for k in all_new if not k.startswith('PAD-PIER-')])
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
# TIMESTAMP START 2026-12-13T09:30:13-05:00 | REVISION R000005
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
    for name in ['scripts/wrap_porch.py','scripts/porch_roof.py','scripts/porch_frame.py','scripts/west_roof.py','src/fitted-schedule.json.gz']:
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP END 2026-12-13T09:30:13-05:00 | REVISION R000005
        q['sources'][name]=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
    counts=dict(physical_components=len(physical),ordered_components=len(physical),ordered_events=len(revised))
    q['summary'].update(**counts,continuous_columns=len(cols),compact_prerequisite_groups=len(groups),
        dependency_edges=sum(map(len,by_piece.values()))+sum(map(len,after.values())),
        phase_counts=dict(Counter(g['phase'] for g in revised for k in g['member_ids'])))
    q['dependency_validation'].update(counts)
    assert set(physical)==set(q['paths'])==set(by_piece)==set(after)
    at={k:g['sequence'] for g in revised for k in g['member_ids']}
    last={key:max(at[k] for k in values) for key,values in groups.items()}
# TIMESTAMP START 2026-12-13T09:06:20-05:00 | REVISION R000004
# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
    for k in [*all_new,*footings,*restored["donors"].values()]:
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
# TIMESTAMP END 2026-12-13T09:06:20-05:00 | REVISION R000004
        assert all(at[d]<at[k] for d in by_piece[k]) and all(last[g]<at[k] for g in after[k]),k
    return validate_document(q,ROOT)


def publish(dist,foundation,packed,q):
    (dist/foundation['fittedURL']).write_bytes(packed)
    audit=dict(status=q['status'],motionVerified=False,wholeBuildingReady=False,
               scope='Visual installation and reverse playback. Full building motion and load paths remain open.',
               summary=q['summary'],sources=q['sources'],inventory_sha256=q['inventory_sha256'])
    (dist/'review/assembly-audit.json').write_text(json.dumps(audit,indent=2))
# TIMESTAMP END 2026-12-13T08:51:43-05:00 | REVISION R000002
