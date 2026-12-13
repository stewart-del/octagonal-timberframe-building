# TIMESTAMP START 2026-12-12T18:40:29-05:00 | REVISION R000001
"""Create a reversible placement sequence for the fitted top-entry scene."""
from collections import Counter, defaultdict
from pathlib import Path
import json, gzip, hashlib, sys, math, ctypes as ct, heapq, re, itertools
import numpy as np
from rtree.index import Index, Property
from fit_building import is_nail, ROOT, read
from physical_data import occupied_part

def base_paths():
    db=json.load(gzip.open(ROOT/'scripts/frame-paths.json.gz'))
    jacks=[g for g in db if g['phase']=='Short rafters']
    db=[g for g in db if g not in jacks]
    i=next(i for i,g in enumerate(db) if g['phase']=='Cupola roof decking')
    db[i:i]=jacks
    return db

def foundation_paths():
    for s in json.load(gzip.open(ROOT/'src/frame-assembly-plan.json.gz'))['steps']:
        path=(-np.cumsum(s['assemblyTranslationSequenceM'][::-1],axis=0)).tolist()
        for id in s['memberIds']:yield id,path

ranks=['Concrete foundations','Floor bearing','Floor joists','Structural floor','Main posts','Main timber framing','Eight-L','Cupola framing','Porch cast','Porch framing','Porch roof structure','Main roof backing','roof sheathing','Cupola roof','ice and water','roof flashing','ventilation mats','Main roof','Porch roof','Main and porch roofing','Floor air-barrier','Cupola eave','Cupola ceiling','Cupola windows','roof-edge closures','Porch eave','Main wall framing','Main wall sheathing','Main siding','Main windows','Porch drainage','Porch wood','Porch furnishings','Finish floor cork','Finish flooring','Bookshel']
def stage(phase):
    return next((i for i,f in enumerate(ranks) if f.lower() in phase.lower()),30)

def plan(q,P):
    phases=q['phase_by_piece'].copy()
    saved={}
    for g in q['installation_events']:
        for k in g['member_ids']:phases[k]=g['phase'];saved[k]=g
    groups=q['prerequisite_groups']
    reqs=q['prerequisites_by_piece']
    indirect=q['prerequisite_groups_by_piece']
    old={k for k in phases if k.startswith('FLOOR-BAMBOO-BOARD-')}
    for k in old:
        for d in (phases,reqs,indirect):d.pop(k,None)
    for k in P:
        if k.startswith('WALL-PEG'):phases[k]='Wall joinery pegs'
        elif k.startswith('SCHEM-') and phases[k]=='Main wall framing' and k not in dict(foundation_paths()):
            phases[k]='Wall rails and jambs'
        if k.startswith('FLOOR-BAMBOO-HEX-'):
            phases[k]='Finish flooring'
            indirect[k]=['cork-underlayment-before-bamboo','roof-complete-before-bamboo']
        if k.startswith('CedarBreather-'):
            porch='PORCH' in k
            phases[k]=('Porch' if porch else 'Main')+' roof ventilation mats'
            indirect[k]=['porch-weather-membranes-before-cedar' if porch else 'main-roof-weather-membranes-before-cedar']
        if k.startswith('WIN-MAIN-') and 'BUCK' in k:
            phases[k]='Main wall framing'
            face=k.split('-')[2]
            reqs[k]=['SCHEM-'+face+'-rail-'+a for a in ['jamb-left','jamb-right','sill','header']]
        reqs.setdefault(k,[])
        indirect.setdefault(k,[])
    for j in range(8):
        for suffix in ['-HEAD']:
            reqs['POST-BEARING-STAND-'+str(j)+suffix].extend(['FLOOR-RIM-'+str(j),'FLOOR-RIM-'+str((j-1)%8)])
        reqs['FLOOR-BEAM-'+str(j)].append('PIER-'+str(j)+'-ANCHOR-ADHESIVE')
        reqs['PIER-'+str(j)+'-ANCHOR-ADHESIVE'].append('PIER-'+str(j))
        reqs['PIER-'+str(j)+'-ANCHOR-NUT'].append('PIER-'+str(j)+'-ANCHOR-PLATE')
    for issue in q['unresolved_references']:
        for k in issue['requiring_piece_ids']:reqs[k].append(issue['missing_id'])
    assert set(phases)==set(P),(set(P)-set(phases),set(phases)-set(P))
    core=base_paths()
    # Keep independent jacks after the cupola rafters. The full schedule
    # also preserves the proven progressive perimeter bay order.
    frame=dict(foundation_paths())
    old_index={k:i for i,s in enumerate(core) for k in s['paths']}
    merged={k:k for k in P}
    for g in q['continuous_groups']+q['coordinated_groups']:
        for k in g['member_ids']:merged[k]=g['member_ids'][0]
    actors=defaultdict(list)
    for k in P:actors[merged[k]].append(k)
    prev={k:set() for k in actors}
    for group,members in groups.items():
        prev['#'+group]={merged[k] for k in members}
    for k,p in P.items():
        if p.get('is_fastener'):
            for r in [p.get('parentId'),*p.get('assemblyPrerequisiteWoodIds',[]),*p.get('joint_members',[])]:
                if r in P and r!=k:reqs[k].append(r)
        reqs[k]=sorted(set(reqs[k]))
        a=merged[k]
        prev[a].update(merged[r] for r in reqs[k] if merged[r]!=a)
        prev[a].update('#'+g for g in indirect[k])
    for a,b in zip(frame,list(frame)[1:]):prev[merged[b]].add(merged[a])
    # Explicit height order and support dependencies omitted in the old plan.
    for i in range(8):
        prev[merged['CUP-KINGPOST']].add(merged['CC'+str(i)])
        prev[merged['CR'+str(i)]].add(merged['CUP-KINGPOST'])
    edges=defaultdict(list)
    for k,deps in prev.items():
        for b in deps:edges[b].append(k)
    def priority(k):
        if k.startswith('#'):return (-1,'',0,0,'')
        f=phases[k];num=old_index.get(k,99999)
        if k.startswith('PIER-') and 'ANCHOR' in k:return (1,'!',0,0,k)
        if k.startswith('SCHEM-') and k not in frame:return (22,'rails',0,0,k)
        if k.startswith('WALL-PEG-'):return (22,'rails',1,0,k)
        if k.startswith('CEDAR-HIP'):return (20,'hip',0,0,k)
        if k.startswith('VDSA-CUPWALL'):return (15,'return',0,0,k)
        if k.startswith('VDSA-MAIN') and 'FIELD-' in k:return (14,'field',0,0,k)
        if k.startswith('FLOORBOXFIX-'):return (18,'air',0,0,k)
        if k.startswith('ENV-') and 'FRAME-' in k:return (26,'1frame',0,0,k)
        if k.startswith('FAST-ENV') and '-STUD-' in k:return (26,'2stud',0,0,k)
        if k.startswith('MUD-POST-'):return (8,'post',0,0,k)
        if k.startswith('MUD-') and any(n in k for n in ('GUARD','PICKET')):return (32,'rail',0,0,k)
        if k.startswith('DRAIN-') and 'NDS' in k:return (31,'grate',0,0,k)
        if k.startswith('FLOOR-') and 'EDGE-FILL' in k:return (2,'fill',0,0,k)
        if k in frame:return (4,'bays',list(frame).index(k),0,k)
        if k in old_index:
            phase=core[num]['phase']
            layer=stage(f)
            if 'roofing' in f.lower() or f=='Cupola roof':layer=13
            if num<old_index['P0']:layer=0 if k.startswith('PIER-') else 3 if k.startswith('FLOOR-SUBFLOOR') else 1
            if old_index['P0']<=num<=old_index['J7-OUT2']:layer=5
            if k.startswith('FLOOR-CORK'):layer=stage('Finish floor cork')
            if k.startswith('FLOOR-BAMBOO-'):layer=stage('Finish flooring')
            return (layer,'0',num,0,k)
        return (stage(f),f,1 if P[k].get('is_fastener') else 0,saved.get(k,{}).get('sequence',99999),k)
    queue=[(priority(k),k) for k in prev if not prev[k]]
    heapq.heapify(queue)
    events=[];done=set()
    while queue:
        _,a=heapq.heappop(queue)
        batch=[a]
        if a in actors:
            f=phases[a]
            idx=old_index.get(a)
            fast=bool(P[a].get('is_fastener'))
            limit=40 if fast else 10 if a.startswith(('CEDAR-','ENV-','VDSA-','FLOOR-BAMBOO')) else 4
            if a in frame or len(actors[a])>1 or a.startswith(('SCHEM-','MUD-POST')):limit=1
            while len(batch)<limit and queue:
                k=queue[0][1]
                if k not in actors or k in frame or len(actors[k])>1 or phases[k]!=f or old_index.get(k)!=idx or bool(P[k].get('is_fastener'))!=fast:break
                batch.append(heapq.heappop(queue)[1])
            ids=[p for k in batch for p in actors[k]]
            original=saved.get(a,{})
            event=dict(sequence=len(events)+1,member_ids=ids,phase=f,kind=original.get('kind','fasten' if fast else 'place'),status='ORDER_DETERMINED_PATH_UNVERIFIED')
            for key in ('coordinated_group_id','preparation_step_ids'):
                if key in original:event[key]=original[key]
            events.append(event)
        for k in batch:
            done.add(k)
            for child in edges[k]:
                prev[child].remove(k)
                if not prev[child]:heapq.heappush(queue,(priority(child),child))
    if len(done)!=len(prev):
        import networkx as nx
        g=nx.DiGraph({k:list(v) for k,v in prev.items() if v})
        raise ValueError(nx.find_cycle(g)[:16])
    q.update(physical_ids=list(P),blocked_piece_ids=[],issues=[],cycles=[],unresolved_references=[],blocker_summaries=[],phase_by_piece={},installation_events=events,
        status='ORDER_DETERMINED_PATH_UNVERIFIED',scope='Fitted top-entry sequence. Installations and their reverse use the same local paths. Hoisting and support design are outside this view.')
    q['inventory_sha256']=hashlib.sha256(json.dumps(sorted(P),separators=(',',':')).encode()).hexdigest()
    q['summary'].update(physical_components=len(P),ordered_components=len(P),ordered_events=len(events),blocked_components=0,missing_references=0,missing_reference_ids=0,phase_counts=Counter(phases.values()),dependency_edges=sum(map(len,reqs.values()))+sum(map(len,indirect.values()))+sum(map(len,groups.values())))
    q['dependency_validation'].update(physical_components=len(P),ordered_components=len(P),ordered_events=len(events))
    # Continue treating the steel bridge as present during the occupied study.
    q['frameSteps']=core
    print('scheduled',len(P),len(events),flush=True)
    return q

ZERO=np.zeros(3)
UP=np.array([0.,1.,0.])
def norm(a):return float(np.linalg.norm(a))
def unit(a):return np.array(a)/(norm(a) or 1.)

class Checks:
    def __init__(self,work,raw,P):
        lib=ct.CDLL(str((work/'sweep.so').resolve()))
        lib.create_surface.argtypes=[ct.c_void_p,ct.c_int]
        lib.create_surface.restype=ct.c_void_p
        lib.swept.argtypes=[ct.c_void_p,ct.c_void_p,ct.c_void_p,ct.c_double]
        lib.swept.restype=ct.c_int
        lib.release_surface.argtypes=[ct.c_void_p]
        self.index=Index(properties=Property(dimension=3))
        self.surfaces={};self.boxes={};self.keys=[]
        self.lib=lib;self.checks=0
        for k,p in P.items():
            if is_nail(p):continue
            geo=occupied_part(p,raw['prototypes'])
            v=np.array(geo['vertices'],float)
            faces=np.ascontiguousarray(v[np.array(geo['triangles'])])
            self.surfaces[k]=lib.create_surface(faces.ctypes.data,len(faces))
            self.boxes[k]=v.min(0),v.max(0)
            self.keys.append(k)
    def insert(self,k):
        if k not in self.boxes:return
        lo,hi=self.boxes[k]
        self.index.insert(self.ids[k],np.r_[lo,hi])
    def reset(self):
        self.index=Index(properties=Property(dimension=3))
        self.ignore=set()
        self.ids={k:i for i,k in enumerate(self.keys)}
        self.checks=0
    def test(self,k,b,o,end):
        if b not in self.surfaces or k not in self.surfaces:return False
        shift=np.array([o,end],dtype=np.float64)
        self.checks+=1
        return bool(self.lib.swept(self.surfaces[k],self.surfaces[b],shift.ctypes.data,1.e-9))
    def collision(self,k,path,group,all_hits=False):
        if k not in self.surfaces:return []
        lo,hi=self.boxes[k];hits=[]
        for j,(o,end) in enumerate(zip([ZERO]+path,path)):
            if norm(end-o)<1.e-12:continue
            box=np.r_[lo+np.minimum(o,end),hi+np.maximum(o,end)]
            for n in self.index.intersection(box):
                b=self.keys[n]
                if b==k or b in self.ignore:continue
                if self.test(k,b,o,end):
                    hits.append(b)
                    if not all_hits:return hits
        for b,path2 in group.items():
            if b==k or b not in self.surfaces:continue
            i=j=0
            while i<len(path) and j<len(path2):
                end=min((i+1)/len(path),(j+1)/len(path2))
                start=max(i/len(path),j/len(path2))
                def at(p,t,n):
                    a=p[n-1] if n else ZERO
                    return a+(p[n]-a)*(t*len(p)-n)
                a=at(path,start,i)-at(path2,start,j)
                b1=at(path,end,i)-at(path2,end,j)
                if norm(b1-a)>1.e-12 and self.test(k,b,a,b1):
                    hits.append(b)
                    if not all_hits:return hits
                    break
                if end*len(path)>=i+1-1e-10:i+=1
                if end*len(path2)>=j+1-1e-10:j+=1
        return hits
    def free(self):
        for a in self.surfaces.values():self.lib.release_surface(a)
        self.surfaces.clear()

def az(i):return np.array([math.cos(i*math.pi/4),0.,-math.sin(i*math.pi/4)])
def options(k,p,P):
    axis=p.get('withdrawal_direction')
    if axis and norm(axis)>0:
        d=max(.065,p.get('withdrawal_distance_m') or .16)
        for distance in [d,.075,.035,.012]:yield [unit(axis)*distance]
        return
    c=p.get('center',[0.,0.,0.])
    outward=unit([c[0],0,c[2]])
    face=round(math.atan2(-c[2],c[0])*4/math.pi-.5)+.5
    n=az(face);t=az(face+2)
    if p.get('removal_normal'):yield [unit(p['removal_normal'])*.19]
    if k.startswith(('CEDAR','ROOF-','VDSA','CUP-ROOF','PORCH','FLOOR','PIER','PLY-CEIL','MUD-SUPPORT','MUD-POST')):
        yield [UP*.24]
    if k.startswith('WIN-MAIN-') and 'BUCK' in k:yield [-n*.21]
    if k.startswith(('ENV-','BOX-','AIR-','WIN-','LAP-','SCHEM-')):yield [n*.28]
    if norm(p.get('exploded_offset') or [0,0,0])>.001:yield [unit(p['exploded_offset'])*.24]
    faces=[UP,n,-n,-UP,t,-t,az(face-.5),az(face+.5),-az(face-.5),-az(face+.5)]
    for scale in (.16,.055,.017):
        for d in faces:yield [scale*d]
    for h in [1,-1]:
        for v in [.333,.5,1,2,3]:
            for d in [n,t,-n,-t]:yield [unit(UP*h+d*v)*.09]

def normalize(path):return [np.array(o,float) for o in path]
def serial(path):return [p.tolist() for p in path]

def check_motion(work,raw,q,P):
    test=Checks(work,raw,P)
    paths={k:normalize(p) for g in q['frameSteps'] for k,p in g['paths'].items()}
    def framecheck():
        test.reset();fail=[]
        for i,g in enumerate(q['frameSteps']):
            batch={}
            for k in g['paths']:
                for b in test.collision(k,paths[k],batch,True):fail.append([k,b])
                batch[k]=paths[k]
            for k in batch:test.insert(k)
        (work/'framefail.json').write_text(json.dumps(fail))
        print('frame pairs',test.checks,len(fail),fail[:6],flush=True)
        return dict(surface_pairs=test.checks,conflicts=fail)
    q['frameResult']=framecheck()
    paths.update({k:normalize(p) for k,p in foundation_paths()})
    if len(sys.argv)>2 and sys.argv[2]=='resolve':
        resolve(work,test,paths,P,q)
        return
    test.reset();fail={};paths_found={};phases=Counter()
    for i,g in enumerate(q['installation_events']):
        batch={}
        for k in g['member_ids']:
            p=P[k];path=paths.get(k)
            if path is None:
                path=next(options(k,p,P))
            hits=test.collision(k,path,batch)
            if hits and not (k in paths and (len(path)>1 or k.startswith('FLOOR-BAMBOO-'))):
                for trial in options(k,p,P):
                    if test.collision(k,trial,batch):continue
                    path=trial;hits=[];break
            if hits and k not in paths and not p.get('is_fastener'):
                for delta in [.01,.006,.003]:
                    if not hits:break
                    for d in [path[0],UP,-UP,az(round(math.atan2(-p.get('center',[0,0,0])[2],p.get('center',[0,0,0])[0])*4/math.pi-.5)+.5)]:
                        trial=[unit(d)*delta]
                        if test.collision(k,trial,batch):continue
                        path=trial;hits=[];break
            if hits:
                fail[k]=test.collision(k,path,batch,True)
                phases[g['phase']]+=1
            batch[k]=path
            paths_found[k]=serial(path)
        for k in batch:test.insert(k)
        if i%250==0:print(i,len(fail),test.checks,flush=True)
    (work/'fail.json').write_text(json.dumps(fail))
    (work/'paths.json').write_text(json.dumps(paths_found,separators=(',',':')))
    (work/'motion-check.json').write_text(json.dumps(dict(frame=q['frameResult'],system=dict(pairs=test.checks,fail=len(fail)))))
    print('total',test.checks,len(fail),phases,flush=True)
    test.free()
def resolve(work,test,protected,P,q):
    # Remove accessible pieces in reverse prerequisite order. When neighbours
    # are captive, search for the smallest removable rigid subassembly.
    test.reset()
    for k in P:test.insert(k)
    paths={k:normalize(p) for k,p in read(work/'paths.json').items()}
    bad=read(work/'fail.json')
    events=q['installation_events']
    stamp={k:i for i,g in enumerate(events) for k in g['member_ids']}
    owner={k:k for k in P}
    for g in q['continuous_groups']+q['coordinated_groups']:
        for k in g['member_ids']:owner[k]=g['member_ids'][0]
    members=defaultdict(list)
    for k in P:members[owner[k]].append(k)
    deps=defaultdict(set);later=defaultdict(set)
    def edge(a,b):
        if a!=b:deps[b].add(a);later[a].add(b)
    for k in P:
        for a in q['prerequisites_by_piece'][k]:edge(owner[a],owner[k])
        for group in q['prerequisite_groups_by_piece'][k]:edge('#'+group,owner[k])
    for key,items in q['prerequisite_groups'].items():
        for k in items:edge(owner[k],'#'+key)
    # Keep the original ordering of the progressive bays and fitted frame.
    prev=None
    for g in events:
        items=set(owner[k] for k in g['member_ids'] if k in protected and not is_nail(P[k]))
        if not items:continue
        for a in prev or []:
            for b in items:edge(a,b)
        prev=items
    alive=set(members)|{k for k in deps if k.startswith('#')}
    ready=[];dormant={};records=[];exceptions=[];nremoved=0
    def queue(k):
        if k not in alive or later[k]:return
        if k.startswith('#'):drop(k);return
        heapq.heappush(ready,(-stamp[k],k))
    def drop(k):
        if k not in alive:return
        alive.remove(k)
        if k in members:
            test.ignore.update(members[k]);dormant.pop(k,None)
        for a in deps[k]:
            later[a].discard(k)
            queue(a)
    for k in list(alive):queue(k)
    from functools import lru_cache
    @lru_cache(maxsize=180000)
    def obstacle_set(k,key):
        return frozenset(test.collision(k,list(np.frombuffer(key).reshape(-1,3)),{},True))
    def clashes(k,path):
        return [a for a in obstacle_set(k,np.array(path,dtype=np.float64).tobytes()) if a not in test.ignore]
    def trial(keys,tracks):
        batch={};blocks=set()
        for k in keys:
            if k in test.surfaces:
                blocks.update(b for b in clashes(k,tracks[k]) if b not in keys)
        return blocks
    def candidates(key):
        p=P[key];first=paths[key]
        yield first
        if key in protected and len(first)>1:return
        if p.get('withdrawal_direction'):
            axis=unit(p['withdrawal_direction'])
            for s in [.09,.045,.019,.008]:yield [axis*s]
            return
        if key.startswith('FLOOR-BAMBOO-'):return
        center=p.get('center',[0,0,0]);f=round(math.atan2(-center[2],center[0])*4/math.pi-.5)+.5
        n=az(f);t=az(f+2)
        extra=[unit(first[0]),UP,n,-n,-UP,t,-t,az(f-.5),az(f+.5),-az(f-.5),-az(f+.5)]
        for a in (.12,.026,.008):
            for d in extra:yield [d*a]
        for d in [n,t,-n,-t]:
            for y in [1,-1,3,-3,1/3,-1/3]:yield [unit(UP*y+d)*.025]
    def choose(k):
        keys=members[k];choices=[]
        for num,path in enumerate(candidates(k)):
            tracks={p:paths[p] if num==0 else path for p in keys}
            blocks=trial(keys,tracks)
            if not blocks:return tracks,None
            choices.append((len(blocks),num,blocks,path))
        return None,sorted(choices,key=lambda row:row[:2])
    def cluster(k,initial,delta,limit):
        own={k};keys=set(members[k]);tasks=[owner[a] for a in initial]
        dirty=[]
        while tasks or dirty:
            if not tasks:
                b=dirty.pop()
                if b in test.surfaces:tasks.extend(owner[a] for a in clashes(b,delta) if a not in keys)
                continue
            node=tasks.pop()
            if node in own or node not in alive:continue
            own.add(node)
            if len(later[node])>limit+12:return None
            if node not in members:
                tasks.extend(later[node]);continue
            # Avoid wholesale prefabrication of the main frame as a shortcut.
            if any(a in protected and re.fullmatch(r'(?:[PBTRC][0-7]|CR[0-7]|CC[0-7]|CUP-KINGPOST)',a) for a in members[node]):return None
            keys.update(members[node])
            if len(keys)>limit:return None
            tasks.extend(later[node])
            dirty.extend(members[node])
        return {x:delta for x in sorted(keys,key=lambda i:(stamp[i],i))}
    def accept(entry):
        nonlocal nremoved
        nremoved+=len(entry)
        records.append([serial(list(entry.values())[0]) if len(entry)>1 and all(np.array_equal(v,list(entry.values())[0]) for v in entry.values()) else None,list(entry)])
        paths.update(entry)
        for name in list(entry):drop(owner[name])
    def pack(limit,cap):
        ranked=[]
        for k,choices in sorted(dormant.items(),key=lambda pair:-stamp[pair[0]]):
            if k not in alive:continue
            for _,num,obs,path in choices[:cap]:
                if len(path)!=1:continue
                entry=cluster(k,obs,path,limit)
                if entry:
                    ranked.append((len(entry),-stamp[k],num,k,entry))
                    break
        if not ranked:return 0
        n=0
        for _,__,___,k,entry in sorted(ranked,key=lambda p:p[:4]):
            if any(x in test.ignore for x in entry):continue
            if trial(set(entry),entry):continue
            accept(entry);n+=1
        return n
    round_no=0
    while alive:
        round_no+=1
        while ready:
            _,k=heapq.heappop(ready)
            if k not in alive or later[k]:continue
            result,why=choose(k)
            if result:accept(result)
            else:dormant[k]=why
        if not alive:break
        retry=[k for k,v in dormant.items() if any(all(i in test.ignore for i in r[2]) for r in v)]
        if retry:
            for k in retry:queue(k)
            continue
        print('frontier',round_no,nremoved,len(dormant),test.checks,flush=True)
        if not dormant:raise RuntimeError(('cycle',len(alive),list(alive)[:4]))
        if pack(9,7) or pack(48,10) or pack(160,12):continue
        k=max(dormant,key=lambda a:stamp[a])
        obs=next(iter(dormant[k]))[2]
        print('blocked',k,sorted(obs)[:3],flush=True)
        exceptions.append([k,sorted(obs)])
        accept({i:paths[i] for i in members[k]})
    (work/'new-reverse.json').write_text(json.dumps(records,separators=(',',':')))
    (work/'new-corrected.json').write_text(json.dumps({k:serial(p) for k,p in paths.items()},separators=(',',':')))
    (work/'new-exceptions.json').write_text(json.dumps(exceptions))
    print('solved',len(records),nremoved,len(exceptions),test.checks,flush=True)
    test.free()

if __name__=='__main__':
    work=Path(sys.argv[1])
    raw=read(work/'after.json')
    P={p['id']:p for p in raw['parts']}
    q=plan(json.load(gzip.open(ROOT/'src/assembly-step-schedule.json.gz')),P)
    (work/'ordered.json').write_text(json.dumps(q,separators=(',',':')))
    if len(sys.argv)>2:check_motion(work,raw,q,P)
# TIMESTAMP END 2026-12-12T18:40:29-05:00 | REVISION R000001
