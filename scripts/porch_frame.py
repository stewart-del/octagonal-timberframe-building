# TIMESTAMP START 2026-12-13T12:31:28-05:00 | REVISION R000010
"""Geometry study for the independent porch bents. No rated connection capacities."""
import math
import numpy as np
import manifold3d as m

BRACES='Porch knee braces'
HIPS='Porch hip carriers'
HALF=.0762
SEAT=.1016
FAN_OFFSET=.295


def fan_position(side):
    # The last north post sits on the platform side of the stair.
    station=side-.38+FAN_OFFSET*math.tan(math.pi/8)
    return station/side,1-math.sqrt(2)*FAN_OFFSET/station


def frame(layout,add,record,bearing_pier,parts,ring,band,solid,plane,normals,depth,emit):
    import wrap_porch as w
    from porch_roof import POSTS,PLATES
    from shapely.geometry import Polygon
    roof=layout['canopy']
    r0=w.A+.23*w.L*(1+1/math.sqrt(2))/2
    r1=w.A+w.L-.38
    def top(r):
        return roof['high']-(r-roof['wall'])*roof['pitch']-depth
    def bottom(r):
        return top(r)-(.2032 if r==r0 else .1524)
    def tangent(n):
        return np.array([-n[1],n[0]])
    def block(p,d,a,b,width,low,high):
        return w.prism(w.rect(p,d,tangent(d),a,-width/2,b-a,width),low,high)
    plates={}
    for label,r in [('IN',r0),('OUT',r1)]:
        for i,n in enumerate(normals):
            plates[label+'-'+str(i)]=solid(band(i,r-SEAT,r+SEAT),bottom(r),
                                            lambda p:plane(i,p)-depth)
    # A full-depth timber under each compound hip abuts the inside faces
    # of both plate rings. Each side of the ridge has its own bearing bevel.
    carriers={}
    for i,corner in enumerate(ring(r0)):
        u=corner/np.linalg.norm(corner)
        v=tangent(u)
        halves=[]
        for k,sign in [((i-1)%8,-1),(i,1)]:
            mask=Polygon([d*u+t*v for d,t in [(4,0),(10,0),(10,sign*.089),(4,sign*.089)]])
            area=band(k,r0+SEAT,r1-SEAT).intersection(mask)
            halves.append(solid(area,bottom(r1),lambda p:plane(k,p)-depth))
        carriers[i]=halves[0]+halves[1]

    by_id={p['id']:p for p in parts}
    # Deck posts bear directly over a pier and girder, through full-height
    # blocking between joists. Planks stop at the post instead of carrying it.
    def trim(part,cutter):
        mesh=w.solid(part)-cutter
        assert mesh.status()==m.Error.NoError and mesh.volume()>0,part['id']
        data=mesh.to_mesh64()
        pts=data.vert_properties[:,:3]
        lo,hi=(pts@w.BASIS.T).min(0),(pts@w.BASIS.T).max(0)
        part.update(vertices=pts.tolist(),triangles=data.tri_verts.tolist(),
                    volumeM3=mesh.volume(),center=((pts.min(0)+pts.max(0))/2).tolist(),
                    localBounds=[lo[0],hi[0],lo[2],hi[2],lo[1],hi[1]])
    def deck_seat(p,u,key):
        under=w.DECK-1.5*w.IN
        low=w.DECK-7.5*w.IN
        filler=block(p,u,-HALF,HALF,2*HALF,low,under)
        opening=block(p,u,-HALF-.002,HALF+.002,2*HALF+.004,under-.01,w.DECK+.01)
        for name,part in by_id.items():
            x,X,_,_,y,Y=part['localBounds']
            if not (x-.12<=p[0]<=X+.12 and y-.12<=p[1]<=Y+.12):
                continue
            if '-JOIST-' in name or '-RIB-' in name:
                filler=filler-w.solid(part)
            if '-BOARD-' in name and (w.solid(part)^opening).volume()>1e-12:
                trim(part,opening)
        for j,body in enumerate(filler.decompose()):
            ident=add(f'BLOCK-{key}-{j}','Post bearing block',w.FRAME,'framing',body,
                      w.RIM,blockingFor='WRAP-ROOF-POST-'+key)
            record(w.FRAME,[ident])
        return under
    posts={}
    pier_list=np.array(layout['piers'])
    def post(key,p,r,u,framed,plates_at_post):
        if framed:
            distances=np.linalg.norm(pier_list-p,axis=1)
            assert distances.min()<1e-8,(key,distances.min())
            pier=f'MUD-SUPPORT-{distances.argmin()+1:02}'
            base=deck_seat(p,u,key)
        else:
            base=w.GRADE+8*w.IN
            pier=bearing_pier(p,base)
            if key in ('IN0','OUT0-0'):
                trim(by_id['WRAP-N-PAD'],w.prism(w.square(p,10*w.IN+.008),w.GRADE-.16,base))
        shoulder=bottom(r)
        shaft=block(p,u,-HALF,HALF,2*HALF,base,shoulder)
        tenon=block(p,u,-.026,.026,.096,shoulder-.004,shoulder+.05)
        for plate in plates_at_post:
            plates[plate]=plates[plate]-tenon
        posts[key]=dict(p=p,u=u,shaft=shaft,body=shaft+tenon,base=base,pier=pier,
                        framed=framed,shoulder=shoulder,plates=plates_at_post)

    for i,p in enumerate(ring(r0)):
        u=p/np.linalg.norm(p)
        post('IN'+str(i),p,r0,u,i in (1,2),[f'IN-{(i-1)%8}',f'IN-{i}'])
        post('CORNER'+str(i),ring(r1)[i],r1,u,False,[f'OUT-{(i-1)%8}',f'OUT-{i}'])
    for i,n in enumerate(normals):
        for j,x in enumerate([-(w.H-.35),w.H-.35]):
            if i==0 and j==1:
                x=w.H+FAN_OFFSET
            post(f'OUT{i}-{j}',r1*n+x*tangent(n),r1,n,i<3 and (i,j)!=(0,0),[f'OUT-{i}'])

    def brace(key,d,target,suffix=''):
        # The timber is cut to the actual square post, including the skew
        # faces on the octagon. Seat the toe horizontally, then lower the
        # receiving header over the upper tenon.
        item=posts[key]
        p=item['p']
        radial=isinstance(target,int)
        header=carriers if radial else plates
        z=bottom(r0 if key.startswith('IN') and not radial else r1)
        length=.695
        height=.144
        width=.1016
        def rake(x,y):
            return z-length+np.dot(np.array([x,y])-p,d)
        blank=block(p,d,.005,length,width,rake,lambda x,y:rake(x,y)+height)
        limit=block(p,d,0,length+.01,width+.01,z-length-.02,z)
        beam=(blank^limit)-item['shaft']
        mid=z-length+.082+height/2
        toe=block(p,d,.039,.113,.038,mid-.030,mid+.030)
        head=block(p,d,length-.104,length-.04,.038,z-.006,z+.045)
        item['body']=item['body']-toe
        header[target]=header[target]-head
        body=beam+toe+head
        assert len(body.decompose())==1,(key,target)
        name='HIP-'+str(target) if radial else 'PLATE-'+target
        emit('BRACE-'+key+'-'+name+suffix,('Radial' if radial else 'Perimeter')+' knee brace',
             BRACES,body,w.RAIL,kneeBrace=True,radialBrace=radial,
             bracePost='WRAP-ROOF-POST-'+key,braceHeader='WRAP-ROOF-'+name,
             approach=(.115*np.append(d,0)@w.BASIS).tolist())

    for i,n in enumerate(normals):
        v=tangent(n)
        brace('IN'+str(i),v,f'IN-{i}')
        brace('IN'+str((i+1)%8),-v,f'IN-{i}')
        for j in range(2):
            for sign in (-1,1):
                # No diagonal projecting over the top of the north flight.
                if (i,j,sign)==(0,1,-1):
                    continue
                brace(f'OUT{i}-{j}',sign*v,f'OUT-{i}','-A' if sign<0 else '-B')
        corner='CORNER'+str(i)
        brace(corner,-posts[corner]['u'],i)
        if i not in (1,2):
            brace('IN'+str(i),posts['IN'+str(i)]['u'],i)
    for key,item in posts.items():
        emit('POST-'+key,'Timber porch post with top tenon',POSTS,item['body'],w.RAIL,
             postBase=item['base'],postShoulder=item['shoulder'],postPier=item['pier'],
             postSupport='blocked girder' if item['framed'] else 'pier',
             postPlates=['WRAP-ROOF-PLATE-'+k for k in item['plates']])
    for key,body in plates.items():
        label,i=key.split('-')
        emit('PLATE-'+key,roof['faces'][int(i)]+' mitered plate',PLATES,body,w.RIM)
    for i,body in carriers.items():
        emit('HIP-'+str(i),'Radial hip carrier',HIPS,body,w.RIM)
    roof.update(postCount=len(posts),outerPlate=r1,innerPlate=r0,postWidth=2*HALF,
                hipCount=len(carriers),braces=sum(bool(p.get('kneeBrace')) for p in parts))
    return r0,r1
# TIMESTAMP END 2026-12-13T12:31:28-05:00 | REVISION R000010
