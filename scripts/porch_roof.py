# TIMESTAMP START 2026-12-13T12:06:08-05:00 | REVISION R000009
"""Continuous eight-face standing-seam roof below the main cedar eaves.
The deck keeps its existing footprint. Additional posts bear on separate piers.
This is model geometry only. Structural connections and loads need review.
"""
import math

import manifold3d as m
import numpy as np
from shapely.geometry import Polygon, box
from shapely.affinity import affine_transform

POSTS, PLATES, RAFTERS, BOARD, FINISH = (
    'Porch roof posts', 'Porch roof plates and eave connections', 'Porch roof rafters',
    'Porch roof decking and fascia', 'Standing seam panels and flashing')
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
import porch_frame
PHASES = [POSTS, porch_frame.BRACES, PLATES, porch_frame.HIPS, RAFTERS, BOARD, FINISH]
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010

FASCIA = 4.704763425157337
DRIP = 4.7291467189804175
SLOPE = 1/12
COPPER = [.54,.34,.225]


# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
def build(layout, add, record, bearing_pier, parts):
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
    import wrap_porch as w
    E,N,A,H,L = w.E,w.N,w.A,w.H,w.L
    inch = w.IN
    wall = FASCIA+.003
    rim = A+L+31*inch
    high = 2.448
    kick = DRIP+4.5*inch
    eave = high-(rim-wall)*SLOPE
    names=['North','Northwest','West','Southwest','South','Southeast','East','Northeast']
    normals=np.array([N,N-E,-E,-E-N,-N,E-N,E,E+N])
    normals[1::2]/=math.sqrt(2)
    diag = math.tan(math.pi/8)
    # Each corner is shared by its two neighbors, including the closing hip.
    def ring(r):
        h=r*diag
        return np.array([[h,r],[-h,r],[-r,h],[-r,-h],[-h,-r],[h,-r],[r,-h],[r,h]])
    def edges(i,r):
        a=ring(r)
        return a[i],a[(i+1)%8]
    def band(i,lo,hi):
        a,b=edges(i,lo)
        c,d=edges(i,hi)
        return Polygon([a,b,d,c])
    start,end=ring(wall),ring(rim)
    shapes=[band(i,wall,rim) for i in range(8)]
    def plane(i,p):
        return high-(np.dot(normals[i],p)-wall)*SLOPE
    layout['canopy']=dict(overhang=rim-A-L,inner=start.tolist(),outer=end.tolist(),
        landing=1.037,eave=eave,high=high,pitch=SLOPE,drip=DRIP,fascia=FASCIA,
        underlap=DRIP-wall,kick=kick,mainDripHeight=2.50380941386,wall=wall,rim=rim,
        planes=[np.array(sh.exterior.coords[:-1]).tolist() for sh in shapes],
        hips=np.stack([start,end],axis=1).tolist(),faces=names,
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
        study='Framing study only. Verify timber sections, joints, uplift, soil bearing, settlement, wind loads, flashing and drainage.')
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
    def roofpart(label,title,phase,body,color=w.RAIL,material='exterior timber',**etc):
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
        approach=etc.pop('approach',None)
        key=add('ROOF-'+label,title,phase,'roof' if phase in (BOARD,FINISH) else 'framing',
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
                body,color,mudroomScreen=True,mudroomRoof=True,canopy=True,
                roofMaterial=material,**etc)
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
        record(phase,[key],approach)
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
    def polygon_solid(poly,low,high):
        # Exact top and bottom facets, including each hip.
        vs=np.asarray(poly.exterior.coords[:-1])
        if not poly.exterior.is_ccw:
            vs=vs[::-1].copy()
        n=len(vs)
        pts=np.asarray([[x,y,z(p) if callable(z) else z] for z in (low,high)
                        for p in vs for x,y in [p]])@w.BASIS
        tris=[]
        for a,b,c in m.triangulate([vs]).tolist():
            tris.extend([[a,c,b],[a+n,b+n,c+n]])
        for i in range(n):
            j=(i+1)%n
            tris.extend([[i,j,j+n],[i,j+n,i+n]])
        return w.solid(dict(vertices=pts,triangles=tris))
    def strip(poly,normal,lo,hi):
        x,y=normal
        window=affine_transform(box(lo,-25,hi,25),[x,-y,y,x,0,0])
        result=poly.intersection(window)
        return [p for p in getattr(result,'geoms',[result]) if p.area>1e-9]
    depth=.105
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
    r0,r1=porch_frame.frame(layout,add,record,bearing_pier,parts,ring,band,
                             polygon_solid,plane,normals,depth,roofpart)
    bearing=porch_frame.SEAT
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
    for i,radial in enumerate(normals):
        tangent=np.array([radial[1],-radial[0]])
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
        z=high-(r0+bearing-wall)*SLOPE-depth
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
        roofpart('LEDGER-'+str(i),names[i]+' eave ledger',PLATES,
                 w.prism(w.rect(FASCIA*radial,radial,tangent,0,-1.48,r0-bearing-FASCIA,2.96),
                         z-.084,z),w.RIM,ledgerFace=i)
    # Separate the head from each field, leaving a short installation
    # path below the existing cedar edge. Every panel drains outward.
    for i,(name,poly,normal) in enumerate(zip(names,shapes,normals)):
        def facet(shape,d0,d1):
            return polygon_solid(shape,lambda p:plane(i,p)-d0,lambda p:plane(i,p)-d1)
        tangent=np.array([-normal[1],normal[0]])
        a,b=-rim*diag,rim*diag
        cover=.006
        boundary=wall+.18
        zone=band(i,boundary,rim-.032)
# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
        # Seat the jack rafters against continuous, paired hip rafters.
        for corner in [i,(i+1)%8]:
            pt=start[corner]
            cross=np.array([-pt[1],pt[0]])/np.linalg.norm(pt)
            flank=strip(zone,cross,-.089,.089)[0]
            roofpart(f'HIPRAFTER-{corner}-{i}',name+' beveled hip rafter',RAFTERS,
                     facet(flank,depth,.039),w.RAIL)
            zone=zone.difference(flank)
        for k,at in enumerate(np.linspace(a+.054,b-.054,math.ceil((b-a)/.46)+1)):
            for p in strip(zone,tangent,at-.024,at+.024):
                roofpart(f'RAFTER-{i}-{k}',name+' rafter',RAFTERS,facet(p,depth,.039))
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
        roofpart(f'FASCIA-{i}',name+' fascia',BOARD,facet(band(i,rim-.032,rim),.122,.039),w.RIM)
        head=band(i,wall,boundary)
        area=band(i,boundary,rim)
        for label,sh in [('HEAD',head),('FIELD',area)]:
            roofpart(f'DECK-{label}-{i}-0',name+' roof deck',BOARD,facet(sh,.039,cover),
                     w.WOOD,canopyPanel=True,canopyFace=i)
        roofpart(f'APRON-HEAD-{i}-0',name+' flashing under the cedar drip',FINISH,
                 facet(head,cover,0),COPPER,'copper',canopyFace=i,surface=True)
        stops=np.linspace(a,b,math.ceil((b-a)/.405)+1)
        for k,(left,right) in enumerate(zip(stops,stops[1:])):
            for n,p in enumerate(strip(area,tangent,left-.000001 if not k else left,
                                         right+.000001 if k==len(stops)-2 else right)):
                tint=[.008,-.006,0][k%3]
                roofpart(f'PAN-{i}-{k}-{n}',name+' standing seam pan',FINISH,
                         facet(p,cover,0),[.53+tint,.40+tint,.315+tint],'copper',
                         canopyFace=i,surface=True)
        lines=area.buffer(-.084,join_style='mitre')
        for k,at in enumerate(stops[1:-1]):
            for n,p in enumerate(strip(lines,tangent,at-.009,at+.009)):
                roofpart(f'SEAM-{i}-{k}-{n}',name+' folded seam',FINISH,
                         facet(p,0,-.022),[.45,.31,.22],'copper',canopyFace=i)
        roofpart(f'UPSTAND-{i}-0',name+' apron upturn',FINISH,
                 polygon_solid(band(i,wall,wall+.003),lambda p:plane(i,p),high+.034),COPPER,'copper')
        back=FASCIA+.001270
        def bottom(p):
            return high+.034-(np.dot(normal,p)-wall-.003)*.20
        roofpart('LAP-BACK-'+str(i),name+' counterflashing back',FINISH,
                 polygon_solid(band(i,back,wall),high+.010,bottom),COPPER,'copper')
        roofpart('LAP-SLOPE-'+str(i),name+' drip extension over the apron',FINISH,
                 polygon_solid(band(i,back,kick),bottom,lambda p:bottom(p)+.0016),
                 COPPER,'copper',canopyFace=i)
    # Two coplanar returns per hip. Each half lies on its own slope.
    for k,corner in enumerate(start):
        across=np.array([-corner[1],corner[0]])/np.linalg.norm(corner)
        for i in ((k-1)%8,k):
            cap=strip(band(i,wall+.003,rim),across,-.051,.051)[0]
            roofpart(f'CAP-{k}-{i}',names[i]+' hip cap',FINISH,
                     polygon_solid(cap,lambda p:plane(i,p),lambda p:plane(i,p)+.009),
                     COPPER,'copper',canopyFace=i)
# TIMESTAMP END 2026-12-13T12:06:08-05:00 | REVISION R000009
