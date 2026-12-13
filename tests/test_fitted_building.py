# TIMESTAMP START 2026-12-12T18:40:29-05:00 | REVISION R000001
"""Source and dependency checks independent of the 3D playback code."""
import gzip,json,hashlib,unittest,os
from pathlib import Path
from collections import Counter
from shapely import Polygon,union_all
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
def doc(path):return json.load(gzip.open(ROOT/path))
class FittedStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q=doc('src/fitted-schedule.json.gz')
        cls.overlay=doc('src/fitted-parts.json.gz')
        cls.audit=json.loads((ROOT/'public/review/fitted-audit.json').read_text())
    def test_dependencies(self):
        q=self.q
        order={k:i for i,g in enumerate(q['installation_events']) for k in g['member_ids']}
        self.assertEqual(len(order),sum(len(g['member_ids']) for g in q['installation_events']))
        self.assertEqual(set(order),set(q['physical_ids']))
        self.assertEqual(set(order),set(q['paths']))
        self.assertEqual(q['blocked_piece_ids'],[])
        self.assertEqual(q['unresolved_references'],[])
        maximum={k:max([order[a] for a in v],default=-1) for k,v in q['prerequisite_groups'].items()}
        for k,after in q['prerequisites_by_piece'].items():
            for a in after:self.assertLessEqual(order[a],order[k],(a,k))
            for group in q['prerequisite_groups_by_piece'][k]:self.assertLessEqual(maximum[group],order[k],(group,k))
        for g in q['coordinated_groups']+q['continuous_groups']:
            self.assertEqual(len({order[k] for k in g['member_ids']}),1)
        self.assertLess(order['M-TMP'],min(order['T'+str(i)] for i in range(8)))
        self.assertLess(max(order['FLOOR-CORK-%02d-00'%i] for i in range(8)),order['FLOOR-BAMBOO-HEX-001'])
# TIMESTAMP START 2026-12-12T19:09:46-05:00 | REVISION R000004
    def test_routing(self):
        q=self.q
        applied=set(q['progressive_application'])
        self.assertEqual(len(applied),51)
        self.assertTrue(all(k.startswith(('AIR-','BOOT-','CedarBreather-')) for k in applied))
        self.assertEqual({k for k,path in q['paths'].items() if not np.any(path)},applied)
        order={k:i for i,g in enumerate(q['installation_events']) for k in g['member_ids']}
        walls=[order[k] for k in order if k.startswith('BOX-CUP-') and k.endswith('-WALL-PLY')]
        flash=[order[k] for k in order if k.startswith('VDSA-CUPWALL-')]
        self.assertEqual(len(walls),8)
        self.assertLess(max(walls),min(flash))
        for tag,steps in [('system',q['installation_events']),('frame',q['frameSteps'])]:
            motion=self.audit['motion'][tag]
            self.assertEqual(motion['steps'],len(steps))
            self.assertEqual(motion['conflicts'],[])
            self.assertGreater(motion['surface_pairs'],0)
        self.assertEqual(self.audit['connections']['exceptions'],[])
        self.assertEqual(self.audit['connections']['measured_joints'],184)
        self.assertEqual(self.audit['connections']['frame_pegs'],120)
    def test_finish(self):
# TIMESTAMP END 2026-12-12T19:09:46-05:00 | REVISION R000004
        planks=self.overlay['finish']
        self.assertEqual(len(planks),561)
        shapes=[]
        for p in planks:
            self.assertLessEqual(p['proposedCutLengthIn'],48.000001)
            self.assertLessEqual(p['proposedCutWidthIn'],5.125001)
            self.assertEqual({v[1] for v in p['vertices']},{-.009525,0})
            poly=Polygon([(v[0],v[2]) for v in p['vertices'] if v[1]==0])
            self.assertTrue(poly.is_valid)
            self.assertAlmostEqual(poly.area*.009525,p['volumeM3'],10)
            shapes.append(poly)
        area=sum(p.area for p in shapes)
        merged=union_all(shapes,grid_size=1.e-8)
        self.assertAlmostEqual(merged.area,area,6)
        self.assertAlmostEqual(area,54.227091,5)
        self.assertEqual(len(shapes[0].exterior.coords),7)
        self.assertEqual(max(p['ring'] for p in planks),33)
        self.assertFalse(any(k.startswith('FLOOR-BAMBOO-BOARD-') for k in self.q['physical_ids']))
        self.assertEqual(len([k for k in self.q['physical_ids'] if k.startswith('FLOOR-CORK-')]),8)
        self.assertEqual(len([k for k in self.q['physical_ids'] if k.startswith('FLOOR-SUBFLOOR-') and len(k.split('-'))==3]),28)
    def test_sources(self):
        for path,digest in self.audit['sources'].items():
            self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),digest,path)
        self.assertEqual(self.audit['assembled']['intersections'],[])
        self.assertEqual(self.audit['assembled']['tolerance_in3'],1e-6)
        self.assertEqual(self.audit['motion']['frame']['conflicts'],[])
        new={p['id'] for p in self.overlay['additional']}
        self.assertEqual(new,{v['missing_id'] for v in doc('src/assembly-step-schedule.json.gz')['unresolved_references']})
        self.assertEqual(self.audit['assembled']['checked_parts']+self.audit['assembled']['exempt_nails'],len(self.q['physical_ids']))
if __name__=='__main__':unittest.main()
# TIMESTAMP END 2026-12-12T18:40:29-05:00 | REVISION R000001
