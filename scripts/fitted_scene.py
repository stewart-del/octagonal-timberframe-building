# TIMESTAMP START 2026-12-12T18:40:29-05:00 | REVISION R000001
"""Apply the incremental fit to a verified source model. Never modify a source cache."""
import gzip,hashlib,json
from pathlib import Path
from runtime_transport import encode_transport
from assembly_step_publication import validate_document
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def compressed(name,data):
    payload=json.dumps(data,separators=(',',':'),allow_nan=False).encode()
    (ROOT/name).write_bytes(gzip.compress(payload,6,mtime=0))

def export_geometry(work):
    data=json.loads((work/'after.json').read_bytes())
    keys=set(json.loads((work/'patch.json').read_bytes()))
    result={'finish':[],'additional':[],'cover':{},'receivers':{}}
    for p in data['parts']:
        k=p['id']
        if k.startswith('FLOOR-BAMBOO-HEX-'):result['finish'].append(p)
        elif k in keys:
            if k.startswith('CedarBreather-') or (k.startswith('WIN-') and 'BUCK' in k):
                result['additional'].append(p)
                continue
            field='cover' if k.startswith(('CEDAR-','VDSA-','MUD-THRESHOLD-')) else 'receivers'
            result[field][k]={n:p[n] for n in ('vertices','triangles','volumeM3')}
    assert len(result['finish'])==561 and len(result['additional'])==25
    print({k:len(v) for k,v in result.items()},flush=True)
    compressed('src/fitted-parts.json.gz',result)

def apply_fit(foundation,arch):
    overlay=json.load(gzip.open(ROOT/'src/fitted-parts.json.gz'))
    prev=foundation['parts']
    foundation['parts']=[p for p in prev if not p['id'].startswith('FLOOR-BAMBOO-BOARD-')]
    assert len(prev)-len(foundation['parts'])==412
    foundation['parts']+=overlay['finish']
    arch['parts']+=overlay['additional']
    current={p['id']:p for p in arch['parts']}
    for k,value in overlay['cover'].items():
        if k.startswith('MUD-THRESHOLD-'):continue
        p=current[k]
        for key in ('display_mesh','mesh_instance','edges','faces'):p.pop(key,None)
        p.update(value)
    foundation['entryFit']={k:v for k,v in overlay['cover'].items() if k.startswith('MUD-THRESHOLD-')}
    foundation['fittedDetails']=overlay['receivers']
    foundation['fittedIds']=list(overlay['receivers'])
    return foundation

def prepare_detail(foundation):
    # One content-addressed binary request for screw seats. The offline
    # viewer receives the identical arrays directly in its foundation data.
    raw=gzip.compress(encode_transport(foundation['fittedDetails']),5,mtime=0)
    foundation['fittedURL']='assets/receiver-fit.'+hashlib.sha256(raw).hexdigest()[:16]+'.pack.gz'
    return raw

def schedule_for_fit(base):
    q=json.load(gzip.open(ROOT/'src/fitted-schedule.json.gz'))
    assert q['variant']==base['variant']=='top-entry'
    assert len(q['physical_ids'])==len(base['physical_ids'])-412+561+25
    assert set(q['physical_ids'])==set(q['paths']) and not q['blocked_piece_ids']
    assert all(q['sources'].get(k)==v for k,v in base['sources'].items())
    return validate_document(q,ROOT)

def publish_fit(dist,foundation,packed):
    path=dist/foundation['fittedURL']
    path.write_bytes(packed)
    data=json.loads((ROOT/'public/review/fitted-audit.json').read_text())
    for rel,h in data['sources'].items():assert sha(ROOT/rel)==h,rel
    (dist/'review/assembly-audit.json').write_text(json.dumps(data,indent=2))

if __name__=='__main__':
    import sys
    export_geometry(Path(sys.argv[1]))
# TIMESTAMP END 2026-12-12T18:40:29-05:00 | REVISION R000001
