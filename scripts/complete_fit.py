# TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
"""Complete local fitting and check each rigid placement in the default model.

Use a fresh working directory with fit_building.py's first fit as after.json,
then run fit_motion.py DIR and compile sweep_fit.cpp to DIR/sweep.so.
Run complete_fit.py DIR route, trim and schedule, in that order. Re-export
geometry via fitted_scene.py DIR. The seed stores only the initial order,
travel choices and broad-phase constraints. Verification does not trust it. Preserve the individually checked cupola,
post and brace moves. Fold the known interference graph into the installation
prerequisites, then verify actual relative motion on the final mesh.
"""
import json, sys, os, gzip, re, math, hashlib
from pathlib import Path
from collections import defaultdict, Counter
import numpy as np
import networkx as nx
from fit_motion import Checks, read, serial, normalize, norm, unit, UP, az, ROOT
from fit_building import is_nail, mesh, scene_from_payload, m, EPS
from physical_data import occupied_part
from fitted_scene import compressed
Y=UP
def save(name,data):
    name.write_text(json.dumps(data,separators=(',',':'),allow_nan=False))
def face(p):
    a,_,b=p['center']
    return az(round(math.atan2(-b,a)*4/math.pi-.5)+.5)

class Route:
    def __init__(self,w):
        self.w=w
        self.raw=raw=read(w/('uncut.json' if (w/'uncut.json').exists() else 'after.json'))
        self.P=P={p['id']:p for p in raw['parts']}
        self.q=q=read(w/'ordered.json')
        with gzip.open(ROOT/'scripts/fit-routing.json.gz') as f:seed=json.load(f)
        self.chunks=[ids for d,ids in seed['new-reverse'][::-1]]
        self.paths={k:normalize(v) for k,v in seed['new-corrected'].items()}
        self.bad=dict(seed['new-exceptions'])
        self.rank={k:i for i,g in enumerate(q['installation_events']) for k in g['member_ids']}
        self.orig={k:i for i,ids in enumerate(self.chunks) for k in ids}
        self.hit=seed['obstacles']
        self.t=Checks(w,raw,P)
        self.t.reset()
        for k in P:self.t.insert(k)
        assert set(P)==set(self.orig)==set(self.paths)
        assert set(self.hit)=={k for k,p in P.items() if not is_nail(p)}
    def redirect(self,key,v):
        self.paths[key]=[np.array(v)]
        self.hit[key]=sorted(set(self.t.collision(key,self.paths[key],{},True)))
    def redirect_group(self,ids,v):
        indices=sorted({self.where[k] for k in ids})
        g=self.chunks[indices[0]]
        for i in indices[1:]:
            g.extend(self.chunks[i])
            self.chunks[i]=[]
        for k in g:
            self.where[k]=indices[0]
            self.redirect(k,v)
    def prepare(self):
        P=self.P; q=self.q
        self.where=self.orig.copy()
        for key in list(self.bad):
            if key.startswith(('BOX-MAIN-','BOX-CUP-')) and ('-FASCIA' in key or '-SOFFIT' in key or '-DROP-' in key):
                self.redirect(key,-Y*.16)
            if key.startswith('CedarBreather-'):
                self.redirect(key,np.array(P[key]['removal_normal'])*.009)
            if key.startswith('AIR-W-PAN-BRIDGE-'):
                self.redirect(key,Y*.045)
            if key.startswith('BOOT-'):
                self.redirect(key,Y*.018)
        # The flashed wall has to be present before the roof membrane
        # turns up its face. Retain roof substrate and framing prerequisites.
        self.sheet=set()
        for k in P:
            if re.match(r'^BOX(?:FIX-BOX)?-CUP-[NSEW]{1,2}-(?:(?:LOWER-CENTER-)?COLUMN|RING-PACKOUT|WALL-PLY)',k):
                deps=q['prerequisite_groups_by_piece'][k]
                if 'all-roofs-before-wall-enclosure' in deps:
                    deps.remove('all-roofs-before-wall-enclosure')
                    deps.append('main-roof-substrate-before-weather-membranes')
                if k.endswith('-WALL-PLY'):
                    self.redirect(k,face(P[k])*.19)
                    self.sheet.add(k)
        for k in P:
            if k.startswith(('VDSA-CUPWALL-CORNER-','VDSA-CUPWALL-UPTURN-')):
                q['prerequisites_by_piece'][k]=sorted(set(q['prerequisites_by_piece'][k])|self.sheet)
            if k.startswith('VDSA-MAIN-HIP-'):
                self.bad[k]=self.hit[k]
            if k.startswith('FLOOR-CORK-'):self.redirect(k,Y*.28)
        # A rim edge and its pair of stand plates are handled together.
        for g in q['frameSteps']:
            if g['phase']=='Joists and rim' and any(k.startswith('FLOOR-RIM-') for k in g['paths']):
                ids=list(g['paths'])
                self.redirect_group(ids,Y*.34)
        for side,ix in [('-',2),('+',6)]:
            self.redirect_group(['FLOOR-RIM-'+str(ix)]+[k for k in P if k.startswith('FLOOR-EDGE-LEDGER-E'+side+'1-N')],Y*.34)
        print('prepared',len(self.where),self.t.checks,flush=True)
    def graph(self):
        g=nx.DiGraph()
        W=self.where
        def edge(a,b):
            if a!=b:g.add_edge(a,b)
        for k,idx in W.items():
            g.add_node(idx)
            for r in self.q['prerequisites_by_piece'][k]:edge(W[r],idx)
            for group in self.q['prerequisite_groups_by_piece'][k]:edge(group,idx)
        for group,ids in self.q['prerequisite_groups'].items():
            for a in ids:edge(W[a],group)
        # Chain the fitted upper timber joints in the checked order.
        prev=None
        for step in self.q['frameSteps']:
            f=step['phase']
            if f=='Eight main posts' or f=='Pier foundations' or f=='Joists and rim':prev=None
            if f=='Perimeter knee braces':prev=[]
            if f=='Cork underlayment':prev=None
            if prev is None:continue
            nodes={W[k] for k in step['paths']}
            for a in prev:
                for b in nodes:edge(a,b)
            prev=nodes
        for k in W:
            if k.endswith('-ANCHOR-ADHESIVE'):
                pier=k[:-len('-ANCHOR-ADHESIVE')]
                if pier in W:edge(W[pier],W[k])
        return g
    def solve(self):
        W=self.where
        for n in range(8):
            g=self.graph()
            # Preserve preferred motion and maintain tight subassemblies through
            # the free interval. Any cyclic joint is independently re-checked.
            for k,bs in self.hit.items():
                for b in bs:
                    if W[k]!=W[b] and (k not in self.bad or W[k]<350):g.add_edge(W[k],W[b])
            cycles=[a for a in nx.strongly_connected_components(g) if len(a)>1]
            if not cycles:break
            for cells in cycles:
                ids=[k for i in cells if isinstance(i,int) for k in self.chunks[i]]
                print('cycle',len(cells),len(ids),ids[:6],flush=True)
                assert len(ids)<100 and all(isinstance(i,int) and i<420 for i in cells)
                self.redirect_group(ids,Y*.34)
        else:raise ValueError('stalled')
        # Make a stable topological sort. Existing phase and position resolve
        # ties so that the cedar goes on before the windows and finish floor.
        def sorter(i):
            if isinstance(i,str):return -1,0
            return min(self.rank[k] for k in self.chunks[i]),i
        # Resolve order-only conflicts without losing a prerequisite.
        blocks=[]
        for k in sorted(self.bad,key=self.rank.get):
            i=W[k]
            for b in self.hit[k]:
                j=W[b]
                if i==j or g.has_edge(i,j):continue
                if nx.has_path(g,j,i):
                    if k in self.sheet and not b.startswith(('VDSA-MAIN-HIP','BOXFIX-BOX-CUP-')):print('blocked by',k,b,nx.shortest_path(g,j,i)[:16],flush=True)
                    blocks.append([k,b])
                else:g.add_edge(i,j)
        seq=[self.chunks[i] for i in nx.lexicographical_topological_sort(g,key=sorter) if isinstance(i,int)]
        # Keep the installed tape with its own carrier step, then lower
        # the cork onto the prefitted recesses. Preserve the individual
        # landing pockets for those strips, as on the other seven sheets.
        for j,g in enumerate(seq):
            cork=[k for k in g if k.startswith('FLOOR-CORK-')]
            if not cork or len(g)==1:continue
            assert len(cork)==1
            key=cork[0]
            g.remove(key)
            assert all(k.startswith('AIR-FLOOR-') for k in g)
            seq.insert(j+1,[key])
            for k in g:blocks.append([key,k])
        save(self.w/'baseorder.json',self.q)
        save(self.w/'seq.json',seq)
        save(self.w/'trial-paths.json',{k:serial(a) for k,a in self.paths.items()})
        save(self.w/'blocks.json',blocks)
        print('blocked',len(blocks),len(set(k for k,b in blocks)),Counter(k.split('-')[0] for k,b in blocks))
        print('largest',sorted([(len(g),g[0])for g in seq],reverse=True)[:14])
        self.t.free()
def clearances(w):
    """Machine local screw reliefs and trim the returns of the fitted finishes.
    Thin seals and the vent mat are rolled onto their final support in place.
    """
    if not (w/'uncut.json').exists():
        (w/'uncut.json').hardlink_to(w/'after.json')
        (w/'uncut-patch.json').hardlink_to(w/'patch.json')
    raw=read(w/'uncut.json')
    P={p['id']:p for p in raw['parts']}
    patched=set(read(w/'uncut-patch.json'))
    paths=read(w/'trial-paths.json')
    tools=defaultdict(list)
    applied=set()
    for k,b in read(w/'blocks.json'):
        if k.startswith(('AIR-RETURN-','AIR-W-PAN-BRIDGE-','BOOT-','CedarBreather-')):
            applied.add(k)
            continue
        assert len(paths[k])==1,k
        d=np.array(paths[k][0])
        if k.startswith(('FAST-','BOXFIX-')):
            assert b.startswith(('AIR-','VDSA-'))
            tools[b].append((k,d))
        else:
            assert k.startswith(('BOX-','FLOOR-CORK-','ENV-','REVEAL-')),k
            tools[k].append((b,-d))
    save(w/'applied.json',sorted(applied))
    print('Rolling',len(applied),'rigid reliefs',len(tools),flush=True)
    scene=scene_from_payload('top-entry',raw)
    mods={}
    for k,spec in tools.items():
        s=scene.solids[k]
        cutters=[]
        for b,d in spec:
            t=scene.solids[b]
            if b.startswith(('BOXFIX-','FAST-')):
                v=np.array(t.to_mesh64().vert_properties[:,:3])
                c=v.mean(0)
                v=c+(v-c)*1.003
                tool=m.Manifold.hull_points(np.vstack([v,v+d]))
            else:
                a=unit(d)
                e=unit(np.cross(a,np.eye(3)[np.argmin(np.abs(a))]))
                f=np.cross(a,e)
                rod=m.Manifold.hull_points(np.array([p+0.000009*(e*de+f*df) for p in [-a*.000006,d+a*.000006] for de,df in [(1,1),(-1,1),(0,-2)]]))
                tool=t.minkowski_sum(rod)
            assert tool.status()==m.Error.NoError and not tool.is_empty(),(k,b)
            cutters.append(tool)
        t=m.Manifold.batch_boolean([s]+cutters,m.OpType.Subtract)
        v=t.volume()/s.volume()
        parts=t.decompose()
        print(k,round(100*(1-v),6),len(parts),t.num_tri(),flush=True)
        assert v>.94, (k,v)
        if len(parts)>1:
            big=[a for a in parts if a.volume()>EPS]
            if len(big)==1:t=big[0]
        mods[k]=mesh(t)
        p=P[k]
        for key in ('mesh_instance','faces','display_mesh','edges'):p.pop(key,None)
        p.update(mods[k])
        if 'volume_m3' in p:p['volume_m3']=p['volumeM3']
        patched.add(k)
    save(w/'cuts.json',mods)
    save(w/'trim-output.json',raw)
    (w/'trim-output.json').replace(w/'after.json')
    save(w/'trim-patch.json',sorted(patched))
    (w/'trim-patch.json').replace(w/'patch.json')
    assert len(mods)==len(tools)

def schedule(w):
    raw=read(w/'after.json')
    P={p['id']:p for p in raw['parts']}
    q=read(w/'baseorder.json')
    orig={k:g for g in q['installation_events'] for k in g['member_ids']}
    seq=read(w/'seq.json')
    ids=set(read(w/'applied.json'))
    paths={k:normalize(v) if k not in ids else [np.zeros(3)] for k,v in read(w/'trial-paths.json').items()}
    check=Checks(w,raw,P)
    check.reset()
    events=[]
    batch={}
    prior=0
    for keys in seq:
        k=keys[0]
        source=orig[k]
        together=(len(keys)==1 and k not in ids and source['sequence']==prior and
                not set(q['prerequisites_by_piece'][k]).intersection(batch) and
                not check.collision(k,paths[k],batch))
        if not together:
            batch={}
            event=dict(source,member_ids=[],sequence=len(events)+1)
            if k in ids:
                assert len(keys)==1
                event.update(kind='apply',duration=.5)
            if len(keys)>1 and len({orig[a]['sequence'] for a in keys})>1:
                event.update(kind='coordinated_placement',duration=.43)
            events.append(event)
        for a in keys:
            batch[a]=paths[a]
            event['member_ids'].append(a)
        prior=source['sequence'] if len(keys)==1 and k not in ids else 0
    q['installation_events']=events
    q['progressive_application']=sorted(ids)
    q['summary']['ordered_events']=q['dependency_validation']['ordered_events']=len(events)
    q['summary']['phase_counts']=Counter(g['phase'] for g in events for k in g['member_ids'])
    q['summary']['dependency_edges']=sum(len(deps) for field in ('prerequisites_by_piece','prerequisite_groups_by_piece','prerequisite_groups') for deps in q[field].values())
    print('schedule',len(events),len(paths),len(ids),flush=True)
    save(w/'resolved-order.json',q)
    save(w/'corrected.json',{k:serial(v) for k,v in paths.items()})
    verify(w,q,paths,check)
def verify(w,q,paths,check):
    def run(steps):
        seen=set()
        check.reset()
        failures=[]
        for i,batch in enumerate(steps):
            current={}
            for k,path in batch.items():
                assert k not in seen
                seen.add(k)
                for b in set(check.collision(k,path,current,True)):
                    failures.append([i,k,b])
                current[k]=path
            for k in current:check.insert(k)
        print('motion',len(steps),len(seen),check.checks,len(failures),failures[:6],flush=True)
        return dict(steps=len(steps),pieces=len(seen),surface_pairs=check.checks,conflicts=failures)
    frame=run([{k:normalize(v) for k,v in g['paths'].items()} for g in q['frameSteps']])
    system=run([{k:paths[k] for k in g['member_ids']} for g in q['installation_events']])
    check.free()
    result=dict(frame=frame,system=system,progressive_application=len(q['progressive_application']),
        scope='Continuous relative sweeps along the local fitting paths in either direction. In-place films and mat progressively reveal a subset of the assembled surface. Nails exempt. No crane or delivery paths.')
    save(w/'verified-motion.json',result)
    assert not frame['conflicts'] and not system['conflicts']
    return result

if __name__=='__main__':
    w=Path(sys.argv[1])
    if sys.argv[2]=='route':
        route=Route(w)
        route.prepare()
        route.solve()
    if sys.argv[2]=="trim":clearances(w)
    if sys.argv[2]=="schedule":schedule(w)
# TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
