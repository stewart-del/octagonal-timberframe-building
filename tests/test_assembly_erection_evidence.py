# TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
"""Reject stale, partial or numerically unsupported current erection receipts."""
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from assembly_erection_evidence import TOLERANCE, check_single_proof, check_two_way, digest, validate_evidence


class ErectionEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(ROOT / 'src/assembly-erection-evidence.json.gz', 'rt') as stream:
            cls.current = json.load(stream)

    def changed_receipt(self, key, modify):
        document = copy.deepcopy(self.current)
        receipt = document['receipts'][key]
        modify(receipt['report'])
        receipt['content_sha256'] = digest(receipt['report'])
        return document

    def validate(self, document):
        return validate_evidence(document, check_sources=False)

    def test_current_complete_receipts_have_nine_distinct_preparations(self):
        accepted = validate_evidence(self.current)
        self.assertEqual(len(accepted['coordinated_groups']), 9)
        self.assertEqual(len(accepted['preparation_steps']), 9)
        members = [pid for group in accepted['coordinated_groups'] for pid in group['member_ids']]
        self.assertEqual(len(members), len(set(members)))
        self.assertEqual(len(members), 40)
        self.assertEqual(accepted['accepted_placement_count'], 34)
        self.assertTrue(all(step.get('qualifications') for step in accepted['preparation_steps']))
        self.assertIn('Individual staging', accepted['preparation_steps'][-1]['qualifications'][0])

    def test_stale_payload_and_changed_physical_records_are_rejected(self):
        document = self.changed_receipt('braced-frame-ties', lambda report: report.update(sourcePayloadSha256='0' * 64))
        with self.assertRaisesRegex(ValueError, 'Stale physical payload'):
            self.validate(document)
        with self.assertRaisesRegex(ValueError, 'different current physical records'):
            validate_evidence(self.current, parts=[{'id': 'CHANGED'}], check_sources=False)

    def test_source_omission_does_not_reduce_the_required_input_gate(self):
        document = copy.deepcopy(self.current)
        del document['sources']['scripts/bounded_local_sweep.py']
        with self.assertRaisesRegex(ValueError, 'required current source or frozen kernel'):
            self.validate(document)

    def test_beam_inverse_vector_without_actual_insertion_receipt_is_rejected(self):
        document = self.changed_receipt('perimeter', lambda report: report['individualBeamSeating'][0].pop('insertionProof'))
        with self.assertRaisesRegex(ValueError, 'continuous receipt'):
            self.validate(document)

    def test_perimeter_cannot_omit_a_verified_floor_obstacle(self):
        document = self.changed_receipt('perimeter', lambda report: report['fixedFloorFrameActorIds'].remove('FLOOR-CENTRAL-HUB'))
        with self.assertRaisesRegex(ValueError, 'verified progressive prefix'):
            self.validate(document)

    def test_tie_and_cupola_cannot_skip_earlier_frame_members(self):
        document = self.changed_receipt('braced-frame-ties', lambda report: report['placements'][1].update(earlierPairActorIds=[]))
        with self.assertRaisesRegex(ValueError, 'earlier tie placement actors'):
            self.validate(document)
        document = self.changed_receipt('cupola-transport', lambda report: report['fixedActorIds'].remove('T7'))
        with self.assertRaisesRegex(ValueError, 'cupola complete frame prefix'):
            self.validate(document)

    def test_cupola_preparation_requires_complete_both_direction_pair_coverage(self):
        document = self.changed_receipt('local-preparation', lambda report: report['cupolaRing']['boundedPairwiseRelativeReplay'].pop())
        with self.assertRaisesRegex(ValueError, 'both bounded opening and closing'):
            self.validate(document)
        document = self.changed_receipt('local-preparation', lambda report: report['cupolaRing']['boundedPairwiseRelativeReplay'][0]['pairs'].pop())
        with self.assertRaisesRegex(ValueError, 'relative-pair coverage'):
            self.validate(document)

    def test_instruction_cannot_outlive_its_actual_preparation_vector(self):
        def alter(report):
            row = report['tieBracePairs'][0]
            row['releaseProof']['delta_m'] = [0, -0.2, 0]
            row['insertionProof']['delta_m'] = [0, 0.2, 0]
        document = self.changed_receipt('local-preparation', alter)
        with self.assertRaisesRegex(ValueError, '100 mm upward insertion'):
            self.validate(document)

    def test_overlap_and_error_must_fit_one_unchanged_tolerance_budget(self):
        proof = copy.deepcopy(self.current['receipts']['local-preparation']['report']['tieBracePairs'][0]['releaseProof'])
        proof['maximum_intersection_m3'] = 0.8 * TOLERANCE
        proof['aggregate_numerical_error_bound_m3'] = 0.8 * TOLERANCE
        with self.assertRaisesRegex(ValueError, 'unchanged tolerance'):
            check_single_proof(proof, proof['member_ids'])

    def test_motion_path_requires_reverse_deltas_and_stationary_actor_checks(self):
        row = self.current['receipts']['local-preparation']['report']['tieBracePairs'][0]
        insertion = copy.deepcopy(row['insertionProof'])
        insertion['delta_m'] = [0.1, 0, 0]
        with self.assertRaisesRegex(ValueError, 'reverse the checked release path'):
            check_two_way([row['releaseProof']], [insertion], row['releaseProof']['member_ids'])
        insertion = copy.deepcopy(row['insertionProof'])
        insertion['parked_pieces_checked'] = False
        with self.assertRaisesRegex(ValueError, 'stationary actors'):
            check_single_proof(insertion, insertion['member_ids'])

    def test_changed_receipt_or_whole_building_claim_is_rejected(self):
        document = copy.deepcopy(self.current)
        document['receipts']['perimeter']['report']['scope'] = 'Changed after hashing'
        with self.assertRaisesRegex(ValueError, 'receipt content changed'):
            self.validate(document)
        document = copy.deepcopy(self.current)
        document['wholeBuildingReady'] = True
        with self.assertRaisesRegex(ValueError, 'whole building'):
            self.validate(document)


if __name__ == '__main__':
    unittest.main()
# TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
