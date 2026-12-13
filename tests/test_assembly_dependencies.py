# TIMESTAMP START 2026-11-09T08:32:09-05:00 | REVISION R000001
"""Adversarial checks for source-bound installation ordering, never motion."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from assembly_dependencies import build_schedule, validate_schedule
# TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
from unittest.mock import patch
# TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002


def part(pid, **metadata):
    return {'id': pid, 'name': pid, 'constructionPhase': 'Main wall framing', **metadata}


class AssemblyDependencyTests(unittest.TestCase):
    # TIMESTAMP START 2026-11-11T19:16:58+00:00 | REVISION R000001
    def test_all_roofs_and_their_fixings_precede_wall_enclosure(self):
        roofs = [part('MAIN', constructionPhase='Main roof'),
                 part('CUPOLA', constructionPhase='Cupola roof'),
                 part('PORCH', constructionPhase='Porch roof'),
                 part('FLASHING', constructionPhase='Porch roof flashing'),
                 part('FLASHING-NAIL', constructionPhase='Cupola roof and flashing',
                      is_fastener=True, parentId='FLASHING')]
        walls = [part('INFILL', displayRole='wallStructure', group='schematic_walls'),
                 part('SHEATHING', constructionPhase='Main wall sheathing'),
                 part('SIDING', constructionPhase='Main siding')]
        report = build_schedule(walls + roofs)
        order = {pid: index for index, pid in enumerate(report['installation_order'])}
        self.assertLess(max(order[p['id']] for p in roofs), min(order[p['id']] for p in walls))
        self.assertEqual(validate_schedule(report)['status'], 'PASS')

    def test_unresolved_roof_cannot_release_wall_enclosure(self):
        report = build_schedule([
            part('PORCH', constructionPhase='Porch roof', assemblyPrerequisiteWoodIds=['ABSENT']),
            part('INFILL', displayRole='wallStructure', group='schematic_walls'),
            part('SIDING', constructionPhase='Main siding')])
        self.assertEqual(report['installation_order'], [])
        self.assertEqual(set(report['blocked_piece_ids']), {'PORCH', 'INFILL', 'SIDING'})
    # TIMESTAMP END 2026-11-11T19:16:58+00:00 | REVISION R000001

    def test_siding_fasteners_finish_before_next_course(self):
        parts = [part('P0'), part('LOW', displayRole='wall', installationLayer='siding', wallFace='N', sidingCourse=0), part('HIGH', displayRole='wall', installationLayer='siding', wallFace='N', sidingCourse=1), part('LOW-NAIL', is_fastener=True, parentId='LOW'), part('HIGH-NAIL', is_fastener=True, parentId='HIGH')]
        report = build_schedule(list(reversed(parts)))
        order = {pid: n for n, pid in enumerate(report['installation_order'])}
        self.assertLess(order['LOW'], order['LOW-NAIL'])
        self.assertLess(order['LOW-NAIL'], order['HIGH'])
        self.assertLess(order['HIGH'], order['HIGH-NAIL'])
        self.assertEqual(len(report['installation_events']), len(parts))
        self.assertFalse(report['motionVerified'])
        self.assertEqual(report, build_schedule(parts))

    def test_causal_receivers_do_not_reintroduce_later_cover(self):
        report = build_schedule([part('WOOD'), part('COVER'), part('NAIL', is_fastener=True, parentId='WOOD', receiverIds=['WOOD', 'COVER'], assemblyPrerequisiteWoodIds=['WOOD'], removalPrerequisites=['COVER'])])
        self.assertEqual(report['prerequisites_by_piece']['NAIL'], ['WOOD'])
        self.assertEqual(report['installation_order'], ['WOOD', 'NAIL', 'COVER'])

    def test_broad_bore_indices_cannot_override_causal_receivers(self):
        report = build_schedule([part('WOOD'), part('COVER', fastenerIds=['NAIL'], incomingReceivingWoodFastenerIds=['NAIL']), part('NAIL', is_fastener=True, parentId='WOOD', receiverIds=['WOOD', 'COVER'], withdrawalReceiverIds=['WOOD'], removalPrerequisites=['COVER'])])
        self.assertEqual(report['installation_order'], ['WOOD', 'NAIL', 'COVER'])
        self.assertEqual(report['cycles'], [])

    def test_later_window_trim_is_not_a_global_cladding_prerequisite(self):
        report = build_schedule([part('FRAME', displayRole='wallStructure', envelopeRole='notched_cladding_stud'), part('REVEAL', constructionPhase='Main siding'), part('TRIM', displayRole='wallStructure', envelopeRole='LP540_window_door_trim'), part('NAIL', is_fastener=True, parentId='REVEAL', constructionPhase='Main siding', assemblyPrerequisiteWoodIds=['REVEAL'], removalPrerequisites=['TRIM'])])
        self.assertEqual(report['cycles'], [])
        self.assertEqual(report['installation_order'], ['FRAME', 'REVEAL', 'NAIL', 'TRIM'])

    def test_nested_peg_metadata_names_both_real_receivers(self):
        report = build_schedule([part('DONOR'), part('RECEIVER'), part('PEG', is_fastener=True, peg_geometry={'donor': 'DONOR', 'receiver': 'RECEIVER'})])
        self.assertEqual(report['prerequisites_by_piece']['PEG'], ['DONOR', 'RECEIVER'])

    def test_structural_floor_and_posts_follow_required_layers(self):
        parts = [part('PIER-0', material='concrete'), part('FLOOR-BEAM-0'), part('FLOOR-JOIST-0'), part('FLOOR-SUBFLOOR-0'), part('P0'), part('T0', group='radial_ties')]
        report = build_schedule(parts)
        self.assertEqual(report['installation_order'], [p['id'] for p in parts])

    def test_porch_deck_fixings_precede_weather_membrane(self):
        parts = [part('MUD-SUPPORT-L-BACK', material='concrete'), part('MUD-PAN-L-BACK', material='concrete', constructionPhase='Porch cast pan'), part('MUD-POST-L-BACK'), part('MUD-PLATE-L'), part('MUD-RAFTER-L-0'), part('PORCHL-DECK-0', constructionPhase='Porch roof sheathing'), part('DECK-NAIL', is_fastener=True, parentId='PORCHL-DECK-0', receiverIds=['MUD-RAFTER-L-0']), part('MEMBRANE', constructionPhase='Porch roof ice and water shield'), part('CEDAR', constructionPhase='Porch roof')]
        report = build_schedule(parts)
        self.assertEqual(report['installation_order'], [p['id'] for p in parts])
        self.assertEqual(validate_schedule(report)['status'], 'PASS')

    def test_unordered_material_still_has_explicit_lifecycle_gap(self):
        report = build_schedule([part('FILM', material='adhesive membrane', assemblyPrerequisiteMaterialIds=['ABSENT'])])
        self.assertEqual(report['installation_order'], [])
        self.assertEqual(report['lifecycle_requirements'][0]['member_ids'], ['FILM'])
        self.assertEqual(report['summary']['missing_reference_ids'], 1)

    def test_current_ids_required_and_blocked_descendants_omitted(self):
        report = build_schedule([part('WOOD', assemblyPrerequisiteWoodIds=['DELETED']), part('NAIL', is_fastener=True, parentId='WOOD'), part('INDEPENDENT')])
        self.assertEqual(report['installation_order'], ['INDEPENDENT'])
        self.assertEqual(set(report['blocked_piece_ids']), {'WOOD', 'NAIL'})
        self.assertEqual(report['summary']['missing_references'], 1)

    def test_cycle_is_named_without_arbitrary_order(self):
        report = build_schedule([part('A', assemblyPrerequisiteWoodIds=['B']), part('B', assemblyPrerequisiteWoodIds=['A']), part('C', assemblyPrerequisiteWoodIds=['A'])])
        self.assertEqual(report['installation_order'], [])
        self.assertEqual(report['cycles'][0]['member_ids'], ['A', 'B'])
        self.assertEqual(report['blocked_piece_ids'], ['A', 'B', 'C'])
        self.assertEqual(len(report['cycles'][0]['edges']), 2)

    def test_concrete_regions_are_one_operation_not_independent_pieces(self):
        parts = [part('PIER-0', material='concrete'), part('PIER-0-BELOW', material='concrete'), part('CAP', assemblyPrerequisiteWoodIds=['PIER-0-BELOW'])]
        report = build_schedule(parts)
        self.assertEqual(report['installation_events'][0]['member_ids'], ['PIER-0', 'PIER-0-BELOW'])
        self.assertEqual(report['installation_events'][0]['kind'], 'cast')
        self.assertEqual(len(report['installation_events']), 2)
        self.assertEqual(len(report['installation_order']), 3)

    def test_window_appearance_is_alias_of_one_purchased_physical_unit(self):
        parts = [part('WINDOW', isPurchasedAssemblyProxy=True), part('WINDOW-PANE', windowReference=True, referenceAssemblyId='WINDOW')]
        report = build_schedule(parts)
        self.assertEqual(report['physical_ids'], ['WINDOW'])
        self.assertEqual(report['visual_aliases'], {'WINDOW-PANE': 'WINDOW'})
        with self.assertRaises(ValueError):
            build_schedule(parts[1:])

    def test_roof_barrier_blocks_finish_when_roof_is_unresolved(self):
        report = build_schedule([part('ROOF', displayRole='roofCover', assemblyPrerequisiteWoodIds=['MISSING']), part('FLOOR', constructionPhase='Finish flooring')])
        self.assertEqual(report['installation_order'], [])
        self.assertIn('roof-complete-before-bamboo', report['prerequisite_groups_by_piece']['FLOOR'])

    def test_source_declared_missing_mat_blocks_its_shingles(self):
        report = build_schedule([part('DECK'), part('MAT-NAIL', is_fastener=True, parentId='CedarBreather-MAIN0', receiverIds=['DECK']), part('SHINGLE', support_kind='mat_envelope', roof='MAIN0', kind='field_shingle', course=0)])
        self.assertEqual(report['installation_order'], ['DECK'])
        self.assertEqual(report['unresolved_references'][0]['missing_id'], 'CedarBreather-MAIN0')
        self.assertEqual(report['unresolved_references'][0]['classification'], 'ABSENT_SOURCE_MATERIAL')
        self.assertEqual(set(report['blocked_piece_ids']), {'MAT-NAIL', 'SHINGLE'})

    def test_posts_precede_each_wall_piece_and_fixture_precedes_trusses(self):
        report = build_schedule([part('P0'), part('WALL', displayRole='wallStructure'), part('M-TMP'), part('T0'), part('R0'), part('C0')])
        self.assertIn('P0', report['prerequisites_by_piece']['WALL'])
        for pid in ['T0', 'R0', 'C0']:
            self.assertIn('M-TMP', report['prerequisites_by_piece'][pid])

    def test_actual_girt_joints_define_progressive_post_bays(self):
        parts = [part(pid) for pid in ['P0', 'P1', 'P2']]
        for gid, pair in [('SCHEM-NW-rail0-0', ['P2', 'P1']), ('SCHEM-N-rail0-0', ['P1', 'P0'])]:
            parts.append(part(gid, displayRole='wallStructure'))
            for index, receiver in enumerate(pair):
                parts.append(part(gid + '-PEG-' + str(index), is_fastener=True, donor=gid, receiver=receiver))
        parts.append(part('OTHER-WALL', displayRole='wallStructure'))
        report = build_schedule(parts)
        # The source path has P0 and P2 ends; choose the natural first endpoint.
        self.assertEqual(report['progressive_bay_candidate']['bays'][0]['first_post'], 'P0')
        order = {pid: index for index, pid in enumerate(report['installation_order'])}
        for earlier, later in [('P0', 'SCHEM-N-rail0-0'), ('SCHEM-N-rail0-0', 'P1'), ('P1', 'SCHEM-NW-rail0-0'), ('SCHEM-NW-rail0-0', 'P2'), ('P2', 'OTHER-WALL')]:
            self.assertLess(order[earlier], order[later])
        self.assertNotIn('P2', report['prerequisites_by_piece']['SCHEM-NW-rail0-0'])
        for suffix in ('0', '1'):
            self.assertTrue({'P1', 'P2', 'SCHEM-NW-rail0-0'} <= set(report['prerequisites_by_piece']['SCHEM-NW-rail0-0-PEG-' + suffix]))
            self.assertLess(order['P2'], order['SCHEM-NW-rail0-0-PEG-' + suffix])
        self.assertEqual(report, build_schedule(list(reversed(parts))))
        self.assertEqual(validate_schedule(report)['status'], 'PASS')

    def test_closed_girt_graph_does_not_get_an_invented_bay_order(self):
        parts = [part(pid) for pid in ['P0', 'P1', 'P2']]
        for index, pair in enumerate([['P0', 'P1'], ['P1', 'P2'], ['P2', 'P0']]):
            gid = f'SCHEM-N-rail{index}-0'
            parts.append(part(gid, displayRole='wallStructure'))
            for end, receiver in enumerate(pair):
                parts.append(part(f'PEG-{index}-{end}', is_fastener=True, donor=gid, receiver=receiver))
        report = build_schedule(parts)
        self.assertEqual(report['progressive_bay_candidate']['status'], 'UNRESOLVED_GIRT_TOPOLOGY')
        self.assertFalse(any(pid.startswith('SCHEM-') for pid in report['installation_order']))
        self.assertEqual(len(report['progressive_bay_candidate']['bays']), 0)

    def test_coupled_preassemblies_and_descendants_have_no_pretend_numbers(self):
        parts = [part('P0'), part('B0', group='eave_ring'), part('M-TMP'), part('T0', group='radial_ties'), part('K0-C', group='braces'), part('C0'), part('L0-H'), part('R0'), part('CC0'), part('CR0'), part('J0-0', group='secondary_approx'), part('ROOF-PANEL', constructionPhase='Main roof sheathing', displayRole='roofCover'), part('FLOOR-FINISH', constructionPhase='Finish flooring')]
        report = build_schedule(parts)
        self.assertEqual(report['installation_order'], ['P0', 'B0', 'M-TMP'])
        self.assertEqual(len(report['unresolved_subassemblies']), 2)
        self.assertTrue({'T0', 'K0-C', 'C0', 'L0-H', 'R0', 'ROOF-PANEL', 'FLOOR-FINISH'} <= set(report['blocked_piece_ids']))
        fixture = report['temporary_lifetimes'][0]
        self.assertEqual(fixture['install_after_ids'], ['B0'])
        self.assertIn('R0', fixture['must_be_present_for_ids'])
        self.assertIsNone(fixture['removal_sequence'])

    def test_axial_absence_requires_fastener_before_obstacle(self):
        report = build_schedule([part('JOIST'), part('RIM'), part('SCREW', is_fastener=True, parentId='JOIST', requiresAbsentForAxialInsertion=['RIM'])])
        self.assertEqual(report['installation_order'], ['JOIST', 'SCREW', 'RIM'])

    def test_duplicate_and_self_dependencies_do_not_pass(self):
        with self.assertRaises(ValueError):
            build_schedule([part('A'), part('A')])
        report = build_schedule([part('A', assemblyPrerequisiteWoodIds=['A'])])
        self.assertEqual(report['status'], 'BLOCKED')
        self.assertEqual(report['installation_events'], [])

    def test_input_metadata_is_not_changed(self):
        parts = [part('A'), part('B', assemblyPrerequisiteWoodIds=['A'])]
        before = copy.deepcopy(parts)
        build_schedule(parts)
        self.assertEqual(parts, before)

    def test_independent_validation_rejects_reordered_installation(self):
        report = build_schedule([part('A'), part('B', assemblyPrerequisiteWoodIds=['A'])])
        self.assertEqual(validate_schedule(report)['status'], 'PASS')
        report['installation_order'].reverse()
        report['installation_events'].reverse()
        for index, event in enumerate(report['installation_events'], 1):
            event['sequence'] = index
        with self.assertRaisesRegex(AssertionError, 'Unsatisfied prerequisite'):
            validate_schedule(report)

    def test_independent_validation_rejects_skipped_course_barrier(self):
        report = build_schedule([part('LOW', installationLayer='siding', wallFace='N', sidingCourse=0), part('HIGH', installationLayer='siding', wallFace='N', sidingCourse=1)])
        report['installation_order'].reverse()
        report['installation_events'].reverse()
        for index, event in enumerate(report['installation_events'], 1):
            event['sequence'] = index
        with self.assertRaisesRegex(AssertionError, 'Unsatisfied phase/course'):
            validate_schedule(report)

    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    def checked_operations(self, indexes=()):
        """Isolate graph behavior; the separate evidence tests exercise receipts."""
        groups, preparation = [], []
        for index in indexes:
            gid, sid = f'tie-brace-{index}', f'prepare-tie-brace-{index}'
            members = [f'T{index}', f'K{index}-C']
            groups.append({'id': gid, 'member_ids': members, 'kind': 'coordinated_placement', 'name': gid, 'preparation_step_ids': [sid], 'evidence_receipt': 'test-receipt'})
            preparation.append({'id': sid, 'member_ids': members, 'required_before_group_id': gid})
        return {'coordinated_groups': groups, 'preparation_steps': preparation, 'perimeter_braces_verified': True, 'tie_order': list(indexes), 'scope': 'Isolated dependency graph fixture', 'qualifications': ['No motion claim from this test fixture'], 'source_payload_sha256': 'a' * 64, 'accepted_placement_count': len(groups), 'receipt_summaries': []}

    def test_checked_tie_pairs_share_one_event_with_explicit_preparation(self):
        parts = [part('P0'), part('B0', group='eave_ring'), part('M-TMP')]
        parts += [part(pid, group=group) for index in (0, 4) for pid, group in [(f'T{index}', 'radial_ties'), (f'K{index}-C', 'braces')]]
        parts.append(part('T0-PEG', is_fastener=True, joint_members=['T0', 'K0-C']))
        with patch('assembly_erection_evidence.validate_evidence', return_value=self.checked_operations([0, 4])):
            report = build_schedule(parts, erection_evidence={})
            self.assertEqual(report, build_schedule(list(reversed(parts)), erection_evidence={}))
        steps = {pid: event['sequence'] for event in report['installation_events'] for pid in event['member_ids']}
        self.assertEqual(steps['T0'], steps['K0-C'])
        self.assertEqual(steps['T4'], steps['K4-C'])
        self.assertLess(steps['T0'], steps['T4'])
        self.assertLess(steps['T0'], steps['T0-PEG'])
        self.assertEqual(report['continuous_groups'], [])
        self.assertEqual(len(report['preparation_steps']), 2)
        self.assertEqual(len(report['installation_order']), len(parts))
        self.assertFalse(report['wholeBuildingReady'])
        self.assertFalse(report['motionVerified'])
        self.assertEqual(validate_schedule(report)['status'], 'PASS')
        self.assertTrue(report['temporary_lifetimes'])

    def test_current_joint_sources_place_braces_before_individual_beams(self):
        parts = [part('P0'), part('K0-A', group='braces'), part('K0-B', group='braces'), part('B0', group='eave_ring'), part('B7', group='eave_ring'), part('M-TMP')]
        parts += [part('PEG-A', is_fastener=True, joint_members=['K0-A', 'B7']), part('PEG-B', is_fastener=True, joint_members=['K0-B', 'B0'])]
        with patch('assembly_erection_evidence.validate_evidence', return_value=self.checked_operations()):
            report = build_schedule(parts, erection_evidence={})
        self.assertIn('K0-A', report['prerequisites_by_piece']['B7'])
        self.assertIn('K0-B', report['prerequisites_by_piece']['B0'])
        steps = {pid: event['sequence'] for event in report['installation_events'] for pid in event['member_ids']}
        self.assertLess(max(steps['K0-A'], steps['K0-B']), min(steps['B0'], steps['B7']))
        self.assertNotEqual(steps['B0'], steps['B7'])
        self.assertLess(max(steps['B0'], steps['B7']), steps['M-TMP'])
        self.assertEqual(validate_schedule(report)['status'], 'PASS')

    def test_independent_validator_rejects_missing_preparation_and_split_pair(self):
        parts = [part('T0', group='radial_ties'), part('K0-C', group='braces')]
        with patch('assembly_erection_evidence.validate_evidence', return_value=self.checked_operations([0])):
            report = build_schedule(parts, erection_evidence={})
        missing = copy.deepcopy(report)
        missing['preparation_steps'] = []
        with self.assertRaisesRegex(AssertionError, 'Unknown preparation'):
            validate_schedule(missing)
        split = copy.deepcopy(report)
        event = split['installation_events'][0]
        split['installation_events'] = [{**event, 'sequence': index, 'member_ids': [pid]} for index, pid in enumerate(event['member_ids'], 1)]
        with self.assertRaisesRegex(AssertionError, 'Incomplete coordinated'):
            validate_schedule(split)
        report['wholeBuildingReady'] = True
        with self.assertRaisesRegex(AssertionError, 'construction readiness'):
            validate_schedule(report)
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002


if __name__ == '__main__':
    unittest.main()
# TIMESTAMP END 2026-11-09T08:32:09-05:00 | REVISION R000001
