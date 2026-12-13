# TIMESTAMP START 2026-11-09T08:46:38-05:00 | REVISION R000001
"""All source porch roof actors survive a whole-roof architectural replacement."""
from pathlib import Path
import copy
import json
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from porch_roof_parts import build, load_inputs

ROOT = Path(__file__).resolve().parents[1]


class PorchFrameInventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = json.loads(subprocess.run(['node', '-e', "process.stdout.write(JSON.stringify(require('./src/mudroom.js').build(require('./src/top-entry-proposed-model.json')).components));"], cwd=ROOT, check=True, capture_output=True, text=True).stdout)
        cls.before = copy.deepcopy(cls.original)
        cls.inputs, _ = load_inputs()
        cls.result = build(cls.original)
        cls.parts = {part['id']: part for part in cls.result['parts']}

    def test_exact_source_roof_members_and_pegs_are_retained(self):
        expected = {f'MUD-RAFTER-{side}-{index}' for side in 'LR' for index in range(1, 5)}
        expected.update(f'MUD-ROOF-TIE-{index}' for index in range(1, 4))
        expected.update(f'MUD-PEG-PJ-{index:03d}' for index in (121, 124, 127, 130, 133, 136, 137, 138, 139, 140, 141, 142, 143))
        receipt = self.result['report']['originalFrameInventory']
        self.assertEqual(set(receipt['retainedRoofIds']), expected)
        source = {part['id']: part for part in self.original}
        for pid in expected:
            for key in ('vertices', 'triangles'):
                self.assertEqual(self.parts[pid][key], source[pid][key], (pid, key))
            if self.parts[pid].get('is_fastener'):
                self.assertTrue(self.parts[pid]['receiverIds'], pid)
                self.assertTrue(self.parts[pid]['withdrawalReceiverIds'], pid)
        self.assertEqual(self.original, self.before)

    def test_original_frame_has_exactly_one_composition_owner(self):
        receipt = self.result['report']['originalFrameInventory']
        groups = [receipt[name] for name in ('replacementIds', 'retainedRoofIds', 'legacyOwnedIds')]
        ids = [pid for group in groups for pid in group]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), {part['id'] for part in self.inputs['original_frame']['parts']})
        self.assertEqual(receipt['retiredByThisRecipe'], [])
        self.assertEqual(len(self.parts), 233)

    def test_architectural_filter_keeps_every_roof_actor(self):
        # Exercise the actual browser composer rather than duplicating its filter.
        code = "const A=require('./src/architecture.js');const fs=require('fs');const d=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(A.compose({parts:[]},d.original,{parts:d.parts,replacePorchRoof:true,replaceSchematicKinds:[],replaceSchematicIds:[],prototypes:d.prototypes}).components.map(p=>p.id)));"
        process = subprocess.run(['node', '-e', code], cwd=ROOT, check=True, capture_output=True, text=True, input=json.dumps({'original': self.original, 'parts': self.result['parts'], 'prototypes': {key: row.get('metal', row) for key, row in self.result['prototypes'].items()}}))
        ids = json.loads(process.stdout)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(set(self.result['report']['originalFrameInventory']['originalIds']) <= set(ids))


if __name__ == '__main__':
    unittest.main()
# TIMESTAMP END 2026-11-09T08:46:38-05:00 | REVISION R000001
