# TIMESTAMP START 2026-11-09T08:49:42-05:00 | REVISION R000001
"""No geometry changes or unproved receiver exemptions in identity repairs."""
from pathlib import Path
import copy
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from source_reference_repairs import build_repairs, repair_part


class SourceReferenceRepairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = {'status': 'SOURCE_BOUND_RETAINED_AND_RETIRED_IDS_MATCH', 'originalCount': 7436, 'retainedCount': 7434, 'retiredIds': ['FAST-ENV-W-STUD-03-0-06', 'FAST-ENV-W-STUD-14-0-06']}
        cls.repairs = build_repairs(cls.receipt)

    def test_source_union_maps_four_retired_segments_to_two_current_sills(self):
        self.assertEqual(self.repairs['referenceAliases'], {f'MUD-SILL-{side}-{end}': f'MUD-SIDE-SILL-{side}' for side in 'LR' for end in ('BACK', 'FRONT')})
        self.assertEqual(len(self.repairs['sillUnionProofs']), 2)

    def test_motion_obstacle_and_receiver_references_preserve_provenance(self):
        part = {'id': 'bench-fastener', 'requiresAbsentForAxialInsertion': ['MUD-SILL-L-BACK'], 'receiverIds': ['MUD-SILL-R-BACK', 'MUD-SILL-R-FRONT', 'unknown-current-material'], 'withdrawalReceiverIds': ['MUD-SILL-R-FRONT'], 'parentId': 'MUD-SILL-R-BACK', 'vertices': [[1, 2, 3]], 'replacesSourceIds': ['MUD-SILL-L-BACK']}
        before = copy.deepcopy(part)
        applied = []
        after = repair_part(part, self.repairs, applied)
        self.assertEqual(after['requiresAbsentForAxialInsertion'], ['MUD-SIDE-SILL-L'])
        self.assertEqual(after['receiverIds'], ['MUD-SIDE-SILL-R', 'unknown-current-material'])
        self.assertEqual(after['withdrawalReceiverIds'], ['MUD-SIDE-SILL-R'])
        self.assertEqual(after['parentId'], 'MUD-SIDE-SILL-R')
        self.assertEqual(after['vertices'], before['vertices'])
        self.assertEqual(after['replacesSourceIds'], before['replacesSourceIds'])
        self.assertEqual(part, before)
        self.assertEqual(applied[0]['fields']['parentId']['before'], 'MUD-SILL-R-BACK')

    def test_retirement_is_limited_to_exact_owner_and_index(self):
        retired = 'FAST-ENV-W-STUD-03-0-06'
        part = {'id': 'ENV-W-FRAME-STUD-03-SEG0', 'dedicatedAnchorIds': [retired, 'another-anchor'], 'receiverIds': [retired]}
        after = repair_part(part, self.repairs)
        self.assertEqual(after['dedicatedAnchorIds'], ['another-anchor'])
        self.assertEqual(after['receiverIds'], [retired])
        other = {**part, 'id': 'another-stud'}
        self.assertIs(repair_part(other, self.repairs), other)

    def test_unverified_or_broader_retirement_fails(self):
        for change in ({'status': 'UNVERIFIED'}, {'retiredIds': self.receipt['retiredIds'] + ['another-id']}, {'retainedCount': 7433}):
            with self.assertRaises(AssertionError):
                build_repairs({**self.receipt, **change})


if __name__ == '__main__':
    unittest.main()
# TIMESTAMP END 2026-11-09T08:49:42-05:00 | REVISION R000001
