# TIMESTAMP START 2026-11-09T08:31:10-05:00 | REVISION R000001
"""Current route proposals retain geometry, source identity and honest coverage."""
from pathlib import Path
import sys
import unittest

import manifold3d as m
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from current_assembly_route import (
    SCHEMA, _assert_current_binding, attempt_source_path, audit_current_separation, digest,
    geometry_candidates, inventory_digest, plan_scene, read_proposals, replay_scene, source_candidates,
)
from plan_architectural_disassembly import scene_from_payload


def scene(records):
    mesh = m.Manifold.cube([.05, .05, .05]).to_mesh64()
    prototype = {'vertices': np.asarray(mesh.vert_properties)[:, :3].tolist(),
                 'triangles': np.asarray(mesh.tri_verts).tolist()}
    parts = []
    for pid, position, metadata in records:
        parts.append({'id': pid, 'material': 'wood', 'mesh_instance': {
            'prototype': 'cube', 'transform': [[1, 0, 0, position[0]],
                [0, 1, 0, position[1]], [0, 0, 1, position[2]]]}, **metadata})
    return scene_from_payload('fixture', {'parts': parts, 'prototypes': {'cube': prototype}}, {'stock.json': 'exact-source'})


def schedule(current, required):
    return {'schema': 'octagon-assembly-dependencies-1', 'status': 'DEPENDENCIES_ORDERED',
            'physical_ids': sorted(current.parts), 'prerequisites_by_piece': required,
            'installation_order': list(required), 'phase_by_piece': {pid: 'fixture' for pid in required}}


class CurrentAssemblyRouteTests(unittest.TestCase):
    def test_no_path_is_invented_from_explosion_or_axis_alone(self):
        self.assertEqual(source_candidates({'exploded_offset': [1, 0, 0], 'withdrawal_direction': [1, 0, 0]}), [])
        self.assertEqual(source_candidates({'withdrawal_direction': [2, 0, 0], 'withdrawal_distance_m': .25})[0]['segments'], [[.25, 0., 0.]])

    def test_parked_piece_remains_a_real_obstacle_and_cached_pass_is_ignored(self):
        current = scene([('A', [0, 0, 0], {}), ('B', [.5, 0, 0], {})])
        stages = [{'id': 'park-B', 'member_ids': ['B'], 'delta_m': [.5, 0, 0]},
                  {'id': 'cross-B', 'member_ids': ['A'], 'delta_m': [1.2, 0, 0], 'proof': {'status': 'PASS'}}]
        result, proof = replay_scene(current, stages)
        self.assertEqual(proof['status'], 'BLOCKED')
        self.assertEqual(proof['stage_count'], 1)
        self.assertEqual(set(result.parts), {'A', 'B'})
        self.assertTrue(any(row['obstacle_parked'] for row in proof['failures'][0]['proof']['collisions']))

    def test_failed_later_segment_cannot_partially_apply_a_path(self):
        current = scene([('A', [0, 0, 0], {}), ('B', [.5, .1, 0], {})])
        candidate = {'source_field': 'erectionReleaseSteps', 'segments': [[0, .1, 0], [1., 0, 0]]}
        trial, outcome = attempt_source_path(current, ['A'], candidate)
        self.assertIsNone(trial)
        self.assertEqual(outcome['segment_index'], 1)
        self.assertEqual(current.version, 0)
        self.assertTrue(np.array_equal(current.offsets['A'], np.zeros(3)))

    def test_receiver_waits_for_later_installed_piece_and_result_remains_candidate(self):
        current = scene([('A', [0, 0, 0], {'withdrawal_translation_m': [0, 0, .1]}),
                         ('B', [.5, 0, 0], {'withdrawal_translation_m': [0, .1, 0]})])
        result = plan_scene(current, schedule(current, {'A': [], 'B': ['A']}))
        self.assertEqual([stage['member_ids'] for stage in result['stages']], [['B'], ['A']])
        self.assertEqual(result['status'], 'CANDIDATE_COMPLETE')
        self.assertFalse(result['motionVerified'])

    def test_missing_path_blocks_its_earlier_receiver(self):
        current = scene([('A', [0, 0, 0], {'withdrawal_translation_m': [0, 0, .1]}),
                         ('B', [.5, 0, 0], {'is_fastener': True})])
        result = plan_scene(current, schedule(current, {'A': [], 'B': ['A']}))
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['stages'], [])
        self.assertEqual(result['unmoved_ids'], ['A', 'B'])
        self.assertTrue(any(entry.get('required_removals') == ['B'] for entry in result['blocked']))

    def test_missing_authored_path_is_determined_from_real_geometry(self):
        current = scene([('UNAUTHORED-BOARD', [0, 0, 0], {'removal_normal': [0, 1, 0]})])
        self.assertEqual(source_candidates(current.parts['UNAUTHORED-BOARD']), [])
        result = plan_scene(current, schedule(current, {'UNAUTHORED-BOARD': []}))
        self.assertEqual(result['status'], 'CANDIDATE_COMPLETE')
        self.assertEqual(result['stages'][0]['proposal_kind'], 'bounded geometry search')
        self.assertEqual(result['stages'][0]['proof']['status'], 'PASS')
        self.assertFalse(result['motionVerified'])

    def test_fastener_search_cannot_invent_a_lateral_extraction(self):
        current = scene([('NAIL', [0, 0, 0], {'is_fastener': True, 'withdrawal_direction': [0, 1, 0]})])
        self.assertTrue(geometry_candidates(current, ['NAIL']))
        self.assertTrue(all(delta[0] == 0 and delta[2] == 0 and delta[1] > 0
                            for candidate in geometry_candidates(current, ['NAIL']) for delta in candidate['segments']))

    def test_contact_directed_detour_keeps_the_first_release_continuous(self):
        current = scene([('A', [0, 0, 0], {}), ('PARKED', [.05, .1, 0], {})])
        trial, outcome = attempt_source_path(current, ['A'], {'source_field': 'actual upward face normal', 'segments': [[0, .1, 0]]})
        self.assertEqual(outcome['status'], 'PASS')
        self.assertEqual(len(trial.stages), 2)
        self.assertEqual(trial.stages[0]['delta_m'], [0., .1, 0.])
        self.assertTrue(all(stage['proof']['status'] == 'PASS' for stage in trial.stages))
        self.assertLess(trial.offsets['A'][0], 0)

    def test_scoped_placement_proofs_only_supply_reversed_candidate_vectors(self):
        document = {'status': 'PASS_SCOPED', 'steps': [{'id': 'A',
                     'assemblyTranslationSequenceM': [[0, -3, 0], [-.12, 0, 0]],
                     'releaseProofs': [{'status': 'PASS'}]}]}
        proposed = read_proposals(document)['A'][0]
        self.assertEqual(proposed['segments'], [[.12, -0., -0.], [-0., 3., -0.]])
        self.assertNotIn('releaseProofs', proposed)
        self.assertIn('requiring current-scene checks', proposed['proposal_kind'])

    def test_seed_candidate_with_fake_pass_is_checked_against_added_obstacle(self):
        current = scene([('A', [0, 0, 0], {'is_fastener': True}),
                         ('ADDED', [.5, 0, 0], {'is_fastener': True})])
        dependency = schedule(current, {'A': [], 'ADDED': []})
        result = plan_scene(current, dependency, diagnostic=True, defer_initial_audit=True,
                            seed_stages=[{'id': 'old-pass', 'member_ids': ['A'],
                                          'delta_m': [1., 0, 0], 'proof': {'status': 'PASS'}}])
        self.assertEqual(result['stages'], [])
        self.assertEqual(result['seed_replay']['accepted_stage_count'], 0)
        self.assertEqual(result['seed_replay']['failures'][0]['proof']['status'], 'BLOCKED')

    def test_checkpoint_budget_also_bounds_fresh_seed_replay(self):
        current = scene([('A', [0, 0, 0], {}), ('B', [.5, 0, 0], {})])
        dependency = schedule(current, {'A': [], 'B': ['A']})
        seed = [{'id': 'one', 'member_ids': ['B'], 'delta_m': [0, .1, 0]},
                {'id': 'two', 'member_ids': ['A'], 'delta_m': [0, .1, 0]}]
        result = plan_scene(current, dependency, diagnostic=True, defer_initial_audit=True,
                            seed_stages=seed, maximum_stages=1)
        self.assertEqual(len(result['stages']), 1)
        self.assertEqual(result['seed_replay']['accepted_stage_count'], 1)
        self.assertTrue(result['checkpoint_limit_reached'])
        self.assertEqual(result['unmoved_ids'], ['A'])

    def test_compact_prerequisite_group_orders_each_real_piece(self):
        current = scene([('ROOF1', [0, 0, 0], {'withdrawal_translation_m': [0, .1, 0]}),
                         ('ROOF2', [.5, 0, 0], {'withdrawal_translation_m': [0, .1, 0]}),
                         ('FINISH', [1., 0, 0], {'withdrawal_translation_m': [0, .1, 0]})])
        dependency = schedule(current, {'FINISH': [], 'ROOF1': [], 'ROOF2': []})
        dependency['prerequisite_groups'] = {'complete-roof': ['ROOF1', 'ROOF2']}
        dependency['prerequisite_groups_by_piece'] = {'FINISH': ['complete-roof']}
        result = plan_scene(current, dependency)
        self.assertEqual(result['stages'][0]['member_ids'], ['FINISH'])
        self.assertEqual(len(result['stages']), 3)
        self.assertFalse(any('complete-roof' in step['member_ids'] for step in result['stages']))

    def test_new_physical_component_contacts_cannot_escape_final_separation(self):
        current = scene([('NEW-BOARD', [0, 0, 0], {}), ('NEW-NAIL', [.05, 0, 0], {})])
        result = audit_current_separation(current)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['initial_mating_pair_count'], 1)
        current.offsets['NEW-NAIL'] = np.array([.1, 0, 0])
        self.assertEqual(audit_current_separation(current)['status'], 'PASS')

    def test_scoped_diagnostic_cannot_erase_an_unrelated_initial_collision(self):
        records = [('A', [0, 0, 0], {'withdrawal_translation_m': [0, .1, 0]}),
                   ('B', [.5, 0, 0], {}), ('C', [.525, 0, 0], {})]
        current = scene(records)
        dependency = schedule(current, {'A': [], 'B': [], 'C': []})
        dependency['phase_by_piece'] = {'A': 'finish', 'B': 'frame', 'C': 'frame'}
        normal = plan_scene(current, dependency, focus_phase='finish')
        self.assertEqual(normal['stages'], [])
        diagnostic = plan_scene(scene(records), dependency, focus_phase='finish', diagnostic=True)
        self.assertEqual(diagnostic['status'], 'PARTIAL_DIAGNOSTIC')
        self.assertEqual([stage['member_ids'] for stage in diagnostic['stages']], [['A']])
        self.assertEqual(diagnostic['initial_assembly']['status'], 'BLOCKED')
        self.assertEqual(diagnostic['physical_ids'], ['A', 'B', 'C'])
        self.assertFalse(diagnostic['motionVerified'])
        _, replay = replay_scene(scene(records), diagnostic['stages'])
        self.assertEqual(replay['status'], 'BLOCKED')

    def test_deferred_whole_scene_audit_is_never_a_route_certificate(self):
        current = scene([('A', [0, 0, 0], {'withdrawal_translation_m': [0, .1, 0]})])
        dependency = schedule(current, {'A': []})
        with self.assertRaisesRegex(AssertionError, 'noncertifying'):
            plan_scene(current, dependency, defer_initial_audit=True)
        result = plan_scene(current, dependency, diagnostic=True, defer_initial_audit=True)
        self.assertEqual(result['status'], 'PARTIAL_DIAGNOSTIC')
        self.assertEqual(result['initial_assembly']['status'], 'UNVERIFIED')
        self.assertEqual(len(result['stages']), 1)
        self.assertFalse(result['motionVerified'])

    def test_continuous_column_cannot_move_one_zone(self):
        current = scene([('PIER-0', [0, 0, 0], {}), ('PIER-0-BELOW', [0, -.05, 0], {})])
        with self.assertRaisesRegex(AssertionError, 'cannot split'):
            replay_scene(current, [{'id': 'split', 'member_ids': ['PIER-0'], 'delta_m': [1, 0, 0]}])

    def test_route_rebinding_rejects_geometry_metadata_sources_and_dependencies(self):
        current = scene([('A', [0, 0, 0], {})])
        dependency = schedule(current, {'A': []})
        candidate = {'schema': SCHEMA, 'sources': dict(current.sources),
                     'physical_ids': ['A'], 'inventory_sha256': inventory_digest(current.parts),
                     'dependency_sha256': digest(dependency)}
        _assert_current_binding(current, candidate, dependency)
        candidate['sources'] = {'stock.json': 'old-source'}
        with self.assertRaisesRegex(AssertionError, 'source manifest'):
            _assert_current_binding(current, candidate, dependency)
        candidate['sources'] = dict(current.sources)
        current.parts['A']['withdrawal_direction'] = [0, 1, 0]
        with self.assertRaisesRegex(AssertionError, 'inventory or metadata'):
            _assert_current_binding(current, candidate, dependency)


if __name__ == '__main__':
    unittest.main()
# TIMESTAMP END 2026-11-09T08:31:10-05:00 | REVISION R000001
