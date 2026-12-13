# TIMESTAMP START 2026-11-09T08:35:08-05:00 | REVISION R000001
from pathlib import Path
import copy
import gzip
import hashlib
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from assembly_step_publication import validate_document, save_schedule, load_schedule, validate_frame_plan, save_frame_plan, load_frame_plan


class AssemblySchedulePublication(unittest.TestCase):
    def fixture(self, root):
        (root / 'src').mkdir()
        (root / 'src/geometry.json').write_text('actual geometry')
        return {'schema': 'octagon-assembly-dependencies-1', 'variant': 'top-entry',
                'motionVerified': False, 'wholeBuildingReady': False,
                'physical_ids': ['BOARD', 'NAIL', 'HELD'], 'blocked_piece_ids': ['HELD'],
                'sources': {'src/geometry.json': hashlib.sha256(b'actual geometry').hexdigest()},
                'installation_events': [{'sequence': i, 'member_ids': [piece],
                                         'status': 'ORDER_DETERMINED_PATH_UNVERIFIED'}
                                        for i, piece in enumerate(['BOARD', 'NAIL'], 1)]}

    def test_roundtrip_preserves_separate_order_and_motion_status(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            save_schedule(data, root / 'src/assembly-step-schedule.json.gz', root)
            result = load_schedule(root)
            self.assertEqual(result['installation_events'], data['installation_events'])
            self.assertEqual(result['blocked_piece_ids'], ['HELD'])
            self.assertFalse(result['motionVerified'])
            (root / 'src/geometry.json').write_text('changed actual geometry')
            with self.assertRaisesRegex(ValueError, 'stale'):
                load_schedule(root)

    def test_missing_duplicate_and_false_motion_claims_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            for key, value in [('motionVerified', True), ('blocked_piece_ids', []),
                               ('physical_ids', ['BOARD', 'NAIL', 'HELD', 'HELD'])]:
                changed = copy.deepcopy(data)
                changed[key] = value
                with self.assertRaises(ValueError):
                    validate_document(changed, root)
            changed = copy.deepcopy(data)
            changed['installation_events'][1]['member_ids'] = ['BOARD']
            with self.assertRaisesRegex(ValueError, 'Repeated'):
                validate_document(changed, root)

    def test_frame_publication_preserves_scope_and_rejects_missing_obstacles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'src').mkdir()
            model = root / 'src/top-entry-proposed-model.json'
            model.write_text('current model')
            sha = hashlib.sha256(model.read_bytes()).hexdigest()
            data = {'schema': 'octagon-frame-assembly-1', 'variant': 'top-entry',
                    'status': 'PASS_SCOPED_PROGRESSIVE_BAY_CANDIDATE', 'wholeBuildingReady': False,
                    'modelSourceSha256': sha, 'sourcePayloadSha256': hashlib.sha256(b'payload').hexdigest(),
                    'sources': {'src/top-entry-proposed-model.json': sha},
                    'staticActorIds': ['FLOOR'], 'scopeActorIds': ['FLOOR', 'POST', 'RAIL'],
                    'steps': [{'sequence': index, 'memberIds': [pid], 'earlierFrameIds': earlier,
                               'initialOffsetM': [0, 3, 0], 'assemblyTranslationSequenceM': [[0, -3, 0]],
                               'proofSummary': {'status': 'PASS', 'continuous': True}}
                              for index, pid, earlier in [(1, 'POST', []), (2, 'RAIL', ['POST'])]]}
            def proof(pid, delta):
                return {'status': 'PASS', 'member_ids': [pid], 'delta_m': delta,
                        'collisions': [], 'overlap_tolerance_m3': 1.6387064e-11,
                        'parked_pieces_checked': True, 'maximum_intersection_m3': 0,
                        'aggregate_numerical_error_bound_m3': 1e-15}
            data['verificationReceipt'] = {
                'status': data['status'], 'sources': data['sources'].copy(),
                'sourcePayloadSha256': data['sourcePayloadSha256'], 'floorActorIds': ['FLOOR'],
                'stepCount': 2, 'unchangedOverlapToleranceM3': 1.6387064e-11,
                'steps': [{'id': step['memberIds'][0], 'earlierFrameIds': step['earlierFrameIds'].copy(),
                           'assemblyTranslationSequenceM': [[0, -3, 0]],
                           'releaseProofs': [proof(step['memberIds'][0], [0, 3, 0])],
                           'insertionProofs': [proof(step['memberIds'][0], [0, -3, 0])]}
                          for step in data['steps']]}
            with patch('assembly_step_publication.required_frame_sources', return_value=data['sources']):
                save_frame_plan(data, root / 'src/frame-assembly-plan.json.gz', root)
                self.assertEqual(load_frame_plan(root), data)
                for modify in [lambda d: d.update(wholeBuildingReady=True),
                               lambda d: d['steps'][1].update(earlierFrameIds=[]),
                               lambda d: d['steps'][1].update(initialOffsetM=[0, 4, 0]),
                               lambda d: d['steps'][0]['proofSummary'].update(continuous=False),
                               lambda d: d['verificationReceipt'].update(floorActorIds=[]),
                               lambda d: d['verificationReceipt']['steps'][0]['insertionProofs'][0].update(maximum_intersection_m3=2e-11),
                               lambda d: d['verificationReceipt']['steps'][0].update(insertionProofs=[]),
                               lambda d: d['steps'][0].update(assemblyTranslationSequenceM=[[1, -3, 0]], initialOffsetM=[-1, 3, 0])]:
                    changed = copy.deepcopy(data)
                    modify(changed)
                    with self.assertRaises(ValueError):
                        validate_frame_plan(changed, root)
                model.write_text('different model')
                with self.assertRaisesRegex(ValueError, 'stale'):
                    load_frame_plan(root)
            with patch('assembly_step_publication.required_frame_sources', return_value={**data['sources'], 'src/required-floor.json': 'floor'}):
                with self.assertRaisesRegex(ValueError, 'required current physical source'):
                    validate_frame_plan(data, root)

    def test_coordinated_placement_requires_members_preparation_and_evidence_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            data['installation_events'] = [{'sequence': 1, 'member_ids': ['BOARD', 'NAIL'],
                'status': 'ORDER_DETERMINED_PATH_UNVERIFIED', 'coordinated_group_id': 'pair',
                'preparation_step_ids': ['prepare-pair']}]
            data['coordinated_groups'] = [{'id': 'pair', 'member_ids': ['BOARD', 'NAIL'],
                'kind': 'coordinated_placement', 'preparation_step_ids': ['prepare-pair']}]
            data['preparation_steps'] = [{'id': 'prepare-pair', 'required_before_group_id': 'pair',
                'member_ids': ['BOARD', 'NAIL'], 'instruction': 'Prepare the checked pair.',
                'status': 'SCOPED_JOINT_PREPARATION_VERIFIED'}]
            evidence_path = 'src/assembly-erection-evidence.json.gz'
            evidence_bytes = gzip.compress(json.dumps({'test': 'receipt'}).encode(), mtime=0)
            (root / evidence_path).write_bytes(evidence_bytes)
            evidence_sha = hashlib.sha256(evidence_bytes).hexdigest()
            data['sources'][evidence_path] = evidence_sha
            summary = {'source_payload_sha256': 'a' * 64, 'accepted_placement_count': 1,
                       'receipt_summaries': [], 'scope': 'Checked pair only.', 'qualifications': ['Lifting unresolved.']}
            data['erection_evidence'] = {'path': evidence_path, 'sha256': evidence_sha, **summary}
            accepted = copy.deepcopy({key: data[key] for key in ['coordinated_groups', 'preparation_steps']})
            accepted.update(summary)
            with patch('assembly_erection_evidence.validate_evidence', return_value=accepted) as verifier:
                validate_document(data, root)
                verifier.assert_called_once_with({'test': 'receipt'}, root=root, check_sources=True,
                                                 payload_sha256='a' * 64)
                for mutate in [lambda d: d.update(preparation_steps=[]),
                               lambda d: d['coordinated_groups'][0].update(member_ids=['BOARD']),
                               lambda d: d['erection_evidence'].update(sha256='unbound'),
                               lambda d: d['preparation_steps'][0].update(member_ids=['BOARD']),
                               lambda d: d['preparation_steps'][0].update(instruction=''),
                               lambda d: d['preparation_steps'][0].update(status='UNVERIFIED'),
                               lambda d: d['preparation_steps'][0].update(instruction='An unchecked procedure.'),
                               lambda d: d['coordinated_groups'][0].update(qualifications=['Changed scope.']),
                               lambda d: d['erection_evidence'].update(accepted_placement_count=2)]:
                    changed = copy.deepcopy(data)
                    mutate(changed)
                    with self.assertRaises(ValueError):
                        validate_document(changed, root)


if __name__ == '__main__':
    unittest.main()
# TIMESTAMP END 2026-11-09T08:35:08-05:00 | REVISION R000001
