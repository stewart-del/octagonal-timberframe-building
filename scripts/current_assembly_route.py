# TIMESTAMP START 2026-11-09T08:31:10-05:00 | REVISION R000001
"""Determine continuously checked motions for the current physical component set.

Dependency order, proposed translations, and a replayed complete route are
different results. This adapter never edits the frozen collision kernel or
turns a direction, an old certificate, or an installation list into a proof.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from current_physical_scene import assert_current_sources, load_scene, payload
from plan_architectural_disassembly import (
    ROOT, Scene, VOLUME_TOLERANCE_M3, anchored_ids, apply_multi_stage,
    apply_stage, assert_rigid_columns, audit_final_joinery, audit_initial_scene,
    check_multi_stage, check_stage, clone_scene, column_pairs,
)

SCHEMA = 'octagon-current-assembly-route-1'


def digest(value):
    """Hash exact JSON values without rounding geometry or transforms."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def inventory_digest(parts):
    records = parts.values() if isinstance(parts, dict) else parts
    return digest(sorted(records, key=lambda p: p['id']))


def read_proposals(document):
    """Read paths as proposals, including scoped progressive-bay diagnostics."""
    result = {}
    document_sha = digest(document)
    if 'steps' in document and all('assemblyTranslationSequenceM' in step for step in document['steps']):
        rows = [(step['id'], [[(-np.asarray(delta, float)).tolist() for delta in reversed(step['assemblyTranslationSequenceM'])]])
                for step in document['steps']]
    else:
        assert document.get('schema') == 'octagon-motion-proposals-1', 'Unknown motion proposal schema'
        rows = [(pid, [entry['segments'] for entry in candidates]) for pid, candidates in document['parts'].items()]
    for pid, paths in rows:
        assert isinstance(pid, str) and pid, 'Proposal needs an actual component ID'
        result[pid] = []
        for segments in paths:
            checked = [_vector(delta) for delta in segments]
            assert checked and all(delta is not None for delta in checked), ('Invalid proposed translation', pid)
            result[pid].append({'source_field': 'external motion proposal; previous proofs ignored',
                                'proposal_kind': 'external proposal requiring current-scene checks',
                                'source_document_sha256': document_sha,
                                'segments': checked})
    return result


def _vector(value):
    try:
        result = np.asarray(value, dtype=float)
    except (TypeError, ValueError):
        return None
    if result.shape != (3,) or not np.isfinite(result).all() or np.linalg.norm(result) == 0:
        return None
    return result.tolist()


def source_candidates(part):
    """Read explicit source movements; no radial/normal/parking guess is made."""
    candidates = []
    release = part.get('erectionReleaseSteps')
    if isinstance(release, list) and release:
        steps = [_vector(value) for value in release]
        if all(step is not None for step in steps):
            candidates.append({'source_field': 'erectionReleaseSteps', 'segments': steps})
    translation = _vector(part.get('withdrawal_translation_m'))
    if translation is not None:
        candidates.append({'source_field': 'withdrawal_translation_m', 'segments': [translation]})
    direction = _vector(part.get('withdrawal_direction'))
    distance = part.get('withdrawal_distance_m')
    if direction is not None and isinstance(distance, (int, float)) and np.isfinite(distance) and distance > 0:
        axis = np.asarray(direction)
        candidates.append({'source_field': 'withdrawal_direction + withdrawal_distance_m',
                           'segments': [(axis / np.linalg.norm(axis) * distance).tolist()]})
    unique = {}
    for candidate in candidates:
        unique.setdefault(digest(candidate['segments']), candidate)
    return list(unique.values())


def geometry_candidates(scene, ids):
    """Propose bounded translations from the actual occupied mesh and source axes.

    These are search inputs, never proofs. Fastener extraction stays on its
    declared, physically audited axis; solid members may try actual face normals
    and principal axes. Every segment still uses the unchanged continuous sweep.
    """
    shapes = [scene.current(pid) for pid in ids]
    meshes = [shape.to_mesh64() for shape in shapes]
    vertices = np.concatenate([np.asarray(mesh.vert_properties)[:, :3] for mesh in meshes])
    directions = []
    keys = set()
    def add(value, origin, opposite=False):
        vector = _vector(value)
        if vector is None:
            return
        direction = np.asarray(vector)
        direction /= np.linalg.norm(direction)
        for axis in [direction, -direction] if opposite else [direction]:
            key = tuple(np.round(axis, 10))
            if key not in keys:
                keys.add(key)
                directions.append((axis, origin))
    for pid in ids:
        part = scene.parts[pid]
        for name in ['withdrawal_direction', 'removal_normal', 'outward_axis_world', 'axis_direction']:
            add(part.get(name), 'current component ' + name, opposite=not part.get('is_fastener'))
    fastener = all(scene.parts[pid].get('is_fastener') for pid in ids)
    if fastener and not directions:
        return []
    if not fastener:
        normal_candidates = []
        for mesh in meshes:
            points = np.asarray(mesh.vert_properties)[:, :3]
            faces = np.asarray(mesh.tri_verts)
            normals = np.cross(points[faces[:, 1]] - points[faces[:, 0]],
                               points[faces[:, 2]] - points[faces[:, 0]])
            lengths = np.linalg.norm(normals, axis=1)
            normal_candidates.extend((float(lengths[index]), normals[index])
                                     for index in np.argsort(lengths)[-12:][::-1] if lengths[index] > 0)
        for _, normal in sorted(normal_candidates, key=lambda item: -item[0]):
            add(normal, 'normal of an actual occupied-mesh face', opposite=True)
            if len(directions) >= 12:
                break
        centered = vertices - vertices.mean(axis=0)
        _, axes = np.linalg.eigh(centered.T @ centered)
        for axis in axes.T:
            add(axis, 'principal axis of the actual occupied mesh', opposite=True)
        for axis in np.eye(3):
            add(axis, 'bounded world-axis search', opposite=True)
    candidates = []
    if all(scene.parts[pid].get('displayRole') == 'floorFinish' for pid in ids):
        directions.sort(key=lambda value: -value[0][1])
    for direction, origin in directions[:24]:
        span = float(np.ptp(vertices @ direction))
        distances = sorted(set([.0254, .0508, .1016, .1524, .2032, .3048,
                                max(.0254, span + .00002), max(.1524, span * 2 + .00002)]))
        if fastener:
            distances = [max(.0254, span + .00002), max(.1524, span * 2 + .00002)]
        for distance in distances:
            candidates.append({'source_field': origin, 'proposal_kind': 'bounded geometry search',
                               'segments': [(direction * distance).tolist()]})
    return candidates


def source_motion_inventory(raw):
    """Report actual current route inputs even when the axis gate blocks loading."""
    parts = {p['id']: p for p in raw['parts']}
    assert len(parts) == len(raw['parts']), 'Duplicate current physical component'
    candidates = {pid: source_candidates(part) for pid, part in parts.items()}
    axis = raw.get('fastenerAxisAudit', {'status': 'UNAVAILABLE'})
    return {
        'schema': SCHEMA, 'status': 'PROPOSED_INPUTS_ONLY', 'motionVerified': False,
        'sources': raw['sources'], 'inventory_sha256': inventory_digest(parts),
        'physical_ids': sorted(parts), 'physical_piece_count': len(parts),
        'projection': raw.get('projection', {}), 'fastener_axis_audit': axis,
        'source_candidate_piece_count': sum(bool(value) for value in candidates.values()),
        'missing_source_motion_ids': sorted(pid for pid, value in candidates.items() if not value),
        'candidates_by_piece': {pid: value for pid, value in candidates.items() if value},
        'scope': 'Source-authored candidate translations only; no clearance or complete route is certified.',
    }


class PoseCacheScene(Scene):
    """Cache identical current poses while keeping every actor in the scene."""
    def current(self, pid):
        if not hasattr(self, '_pose_cache'):
            self._pose_cache = {}
        offset = tuple(float(value) for value in self.offsets[pid])
        previous = self._pose_cache.get(pid)
        if previous is None or previous[0] != offset:
            shape = self.solids[pid] if not any(offset) else self.solids[pid].translate(list(offset))
            self._pose_cache[pid] = (offset, shape)
        return self._pose_cache[pid][1]


def cached_scene(scene):
    cached = PoseCacheScene(scene.variant, scene.parts, scene.solids, scene.offsets,
                            scene.sources, scene.excluded, scene.version, scene.stages)
    if hasattr(scene, 'projection'):
        cached.projection = scene.projection
    return cached


def load_current(variant='top-entry', architecture_path=None, *, allow_staging=False):
    scene = load_scene(variant, architecture_path, allow_staging=allow_staging)
    scene.sources['scripts/current_assembly_route.py'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    assert_current_sources(scene.sources)
    return cached_scene(scene)


def _validate_dependencies(scene, dependencies):
    physical = set(scene.parts)
    assert dependencies.get('schema') == 'octagon-assembly-dependencies-1', 'Unknown dependency schema'
    assert set(dependencies['physical_ids']) == physical, 'Dependency inventory does not match current scene'
    prerequisites = dependencies['prerequisites_by_piece']
    assert set(prerequisites) == physical, 'Every current piece needs a dependency entry'
    for pid, required in prerequisites.items():
        assert isinstance(required, list) and len(required) == len(set(required)), ('Invalid prerequisites', pid)
        assert set(required) <= physical and pid not in required, ('Unknown/self prerequisite', pid)
    for name, expected in dependencies.get('sources', {}).items():
        if name in scene.sources:
            assert scene.sources[name] == expected, ('Dependency source is stale', name)
    groups = dependencies.get('prerequisite_groups', {})
    for name, members in groups.items():
        assert members and len(members) == len(set(members)) and set(members) <= physical, ('Invalid prerequisite group', name)
    for pid, names in dependencies.get('prerequisite_groups_by_piece', {}).items():
        assert pid in scene.parts and set(names) <= set(groups), ('Unknown prerequisite group', pid)
        assert all(pid not in groups[name] for name in names), ('Self prerequisite group', pid)
    return {pid: set(required) for pid, required in prerequisites.items()}


def _units(scene, dependencies):
    """Only actual continuous concrete columns may move as one physical unit."""
    units = {pid: (pid,) for pid in scene.parts}
    actual = {frozenset(pair) for pair in column_pairs(scene)}
    for group in dependencies.get('continuous_groups', []):
        members = tuple(sorted(group['member_ids']))
        assert frozenset(members) in actual, ('Unverified rigid moving group', members)
    for pair in actual:
        members = tuple(sorted(pair))
        for pid in members:
            units[pid] = members
    return units


def _unit_candidates(scene, ids, proposals=None):
    candidates = [list((proposals or {}).get(pid, [])) + source_candidates(scene.parts[pid]) for pid in ids]
    common = {}
    if candidates and all(candidates):
        common = {digest(value['segments']): value for value in candidates[0]}
        for group in candidates[1:]:
            allowed = {digest(value['segments']) for value in group}
            common = {key: value for key, value in common.items() if key in allowed}
    for candidate in geometry_candidates(scene, ids):
        common.setdefault(digest(candidate['segments']), candidate)
    return list(common.values())


def remaining_release_contacts(scene, ids):
    """A proposed release must actually separate the moving unit from its mates."""
    remaining = []
    gap_limit = 1e-5
    moving = set(ids)
    for pid in ids:
        shape = scene.current(pid)
        box = np.asarray(shape.bounding_box())
        for other in scene.parts:
            if other in moving:
                continue
            target = scene.current(other)
            bounds = np.asarray(target.bounding_box())
            if not np.all((box[3:] + gap_limit >= bounds[:3]) & (bounds[3:] + gap_limit >= box[:3])):
                continue
            gap = shape.min_gap(target, gap_limit * 2)
            assert np.isfinite(gap), ('Nonfinite release-contact gap', pid, other)
            if gap <= gap_limit:
                remaining.append({'moving_id': pid, 'obstacle_id': other, 'gap_m': float(gap)})
    return remaining


def _contact_detours(trial, ids, contacts, release):
    """Propose short tangential clearances from the actual touching obstacles."""
    normal = np.asarray(release, float)
    normal /= np.linalg.norm(normal)
    boxes = np.asarray([trial.current(pid).bounding_box() for pid in ids])
    center = (boxes[:, :3].min(axis=0) + boxes[:, 3:].max(axis=0)) / 2
    vectors = []
    for other in sorted({contact['obstacle_id'] for contact in contacts}):
        box = np.asarray(trial.current(other).bounding_box())
        vectors.append(center - (box[:3] + box[3:]) / 2)
    vectors.extend([axis * sign for axis in np.eye(3) for sign in [1, -1]])
    seen = set()
    for value in vectors:
        tangent = value - normal * float(value @ normal)
        length = float(np.linalg.norm(tangent))
        if length <= 1e-10:
            continue
        tangent /= length
        key = tuple(np.round(tangent, 10))
        if key in seen:
            continue
        seen.add(key)
        for distance in [.001, .01, .05, .1524]:
            yield (tangent * distance).tolist()


def attempt_source_path(scene, ids, candidate, *, allow_detours=True):
    """Try a whole path transactionally; a failed suffix cannot move the model."""
    trial = cached_scene(clone_scene(scene))
    if hasattr(scene, '_pose_cache'):
        trial._pose_cache = dict(scene._pose_cache)
    first = len(trial.stages)
    for index, delta in enumerate(candidate['segments']):
        stage_id = f'current-{trial.version + 1:06d}'
        proposed = {'id': stage_id, 'member_ids': list(ids), 'delta_m': delta}
        assert_rigid_columns(trial, proposed)
        try:
            proof = check_stage(trial, ids, delta, stop_first=True)
        except AssertionError as error:
            return None, {'status': 'BLOCKED', 'reason': 'Exact sweep could not establish its required bound',
                          'error': str(error), 'segment_index': index}
        if proof['status'] != 'PASS':
            return None, {'status': 'BLOCKED', 'reason': 'Current occupied geometry blocks the source motion',
                          'segment_index': index, 'proof': proof}
        applied = apply_stage(trial, ids, delta, proof,
                              'Withdraw ' + ', '.join(ids), stage_id)
        applied['source_motion_field'] = candidate['source_field']
        applied['proposal_kind'] = candidate.get('proposal_kind', 'source-authored translation')
    contacts = remaining_release_contacts(trial, ids)
    if contacts:
        if allow_detours and not any(scene.parts[pid].get('is_fastener') for pid in ids):
            detour_failures = []
            for detour in _contact_detours(trial, ids, contacts, candidate['segments'][-1]):
                extended = {**candidate,
                            'source_field': candidate['source_field'] + ' then contact-directed tangential clearance',
                            'proposal_kind': 'bounded geometry search with contact-directed detour',
                            'segments': candidate['segments'] + [detour]}
                cleared, result = attempt_source_path(scene, ids, extended, allow_detours=False)
                if cleared is not None:
                    return cleared, result
                detour_failures.append({'delta_m': detour, 'reason': result['reason']})
        else:
            detour_failures = []
        return None, {'status': 'BLOCKED', 'reason': 'Proposed movement leaves current physical contact',
                      'remaining_contacts': contacts, 'checked_detours': detour_failures}
    return trial, {'status': 'PASS', 'stage_count': len(trial.stages) - first}


def _checkpoint(directory, document, phase):
    if directory is None:
        return
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    name = re.sub(r'[^A-Za-z0-9_.-]+', '-', str(phase)).strip('-') or 'unclassified'
    serialized = json.dumps(document, separators=(',', ':'), allow_nan=False) + '\n'
    temporary = directory / 'checkpoint.pending'
    temporary.write_text(serialized)
    temporary.replace(directory / 'checkpoint.json')
    phases = directory / 'phases'
    phases.mkdir(exist_ok=True)
    (phases / (name + '.json')).write_text(serialized)


def plan_scene(scene, dependencies, *, checkpoint_directory=None, maximum_stages=None, focus_phase=None, diagnostic=False, defer_initial_audit=False, seed_stages=None, proposals=None):
    """Determine checked withdrawals in reverse dependency order.

    The result is always a candidate. Full independent replay is a separate
    command and does not trust this command's embedded pair proofs.
    """
    prerequisites = _validate_dependencies(scene, dependencies)
    scene = cached_scene(scene)
    assert scene.version == 0 and not scene.stages, 'Planning must begin from current assembled geometry'
    assert all(np.array_equal(offset, np.zeros(3)) for offset in scene.offsets.values()), 'Nonassembled starting pose'
    assert not defer_initial_audit or diagnostic, 'Only explicitly noncertifying diagnostics may defer the whole-scene assembly audit'
    initial = ({'status': 'UNVERIFIED', 'collisions': [],
                'reason': 'Whole-scene assembled clearance is a separate audit; every diagnostic motion still checks all current obstacles'}
               if defer_initial_audit else audit_initial_scene(scene))
    fixed = anchored_ids(scene)
    report = {
        'schema': SCHEMA, 'status': 'PARTIAL', 'motionVerified': False,
        'sources': dict(scene.sources), 'inventory_sha256': inventory_digest(scene.parts),
        'dependency_sha256': digest(dependencies), 'dependency_status': dependencies['status'],
        'physical_ids': sorted(scene.parts), 'anchored_ids': sorted(fixed),
        'projection': getattr(scene, 'projection', {}), 'initial_assembly': initial,
        'stages': scene.stages, 'blocked': [], 'moved_ids': [],
        'unmoved_ids': sorted(set(scene.parts) - fixed),
        'focus_phase': focus_phase, 'diagnostic_mode': diagnostic,
        'external_proposals_sha256': digest(proposals or {}),
        'scope': 'Current geometric withdrawal candidate; every proposed path is continuously checked and independent replay is required.',
    }
    initial_blockers = []
    if initial['status'] != 'PASS':
        initial_blockers = [{'member_ids': sorted({pid for pair in initial['collisions'] for pid in [pair['a'], pair['b']]}),
                             'reason': ('Whole-scene assembled clearance has not been established' if initial['status'] == 'UNVERIFIED'
                                        else 'The exact current assembled scene has unpermitted intersections')}]
        report['blocked'] = initial_blockers
        _checkpoint(checkpoint_directory, report, 'initial-assembly')
        if not diagnostic:
            return report
    units = _units(scene, dependencies)
    dependents = {pid: set() for pid in scene.parts}
    for pid, required in prerequisites.items():
        for parent in required:
            dependents[parent].add(pid)
    pending = set(scene.parts) - fixed
    group_consumers = {name: set() for name in dependencies.get('prerequisite_groups', {})}
    groups_by_piece = dependencies.get('prerequisite_groups_by_piece', {})
    for pid, names in groups_by_piece.items():
        for name in names:
            if pid in pending:
                group_consumers[name].add(pid)
    groups_by_member = {pid: set() for pid in scene.parts}
    for name, members in dependencies.get('prerequisite_groups', {}).items():
        for pid in members:
            groups_by_member[pid].add(name)
    def retained_later_pieces(ids):
        later = set().union(*(dependents[pid] for pid in ids)) & pending
        for name in set().union(*(groups_by_member[pid] for pid in ids)):
            later.update(group_consumers[name])
        return later - set(ids)
    order = {pid: index for index, pid in enumerate(dependencies.get('installation_order', []))}
    failed = {}
    phases = dependencies.get('phase_by_piece', {})
    last_phase = 'initial-assembly'
    if seed_stages:
        groups = []
        for stage in seed_stages:
            assert 'motions' not in stage, 'Seed groups need an explicit current coordinated-route adapter'
            ids = tuple(stage['member_ids'])
            assert ids and set(ids) <= set(scene.parts) and not set(ids) & fixed, 'Seed references absent pieces or fixed anchors'
            if groups and groups[-1][0] == ids:
                groups[-1][1].append(stage['delta_m'])
            else:
                groups.append((ids, [stage['delta_m']]))
        report['seed_translation_sha256'] = digest(seed_stages)
        report['seed_replay'] = {'status': 'SCOPED_CANDIDATE_REPLAY', 'accepted_stage_count': 0, 'failures': []}
        for ids, segments in groups:
            if maximum_stages is not None and len(scene.stages) + len(segments) > maximum_stages:
                report['seed_replay']['failures'].append({'member_ids': list(ids), 'reason': 'Requested planning checkpoint limit reached'})
                break
            if not set(ids) <= pending or retained_later_pieces(ids):
                report['seed_replay']['failures'].append({'member_ids': list(ids), 'reason': 'Seed does not follow current dependency state'})
                break
            candidate = {'source_field': 'prior diagnostic translations; all saved proofs ignored',
                         'proposal_kind': 'recomputed current-scene proposal', 'segments': segments}
            trial, outcome = attempt_source_path(scene, ids, candidate)
            if trial is None:
                report['seed_replay']['failures'].append({'member_ids': list(ids), **outcome})
                break
            scene = trial
            pending.difference_update(ids)
            for pid in ids:
                for name in groups_by_piece.get(pid, []):
                    group_consumers[name].discard(pid)
            report['seed_replay']['accepted_stage_count'] = len(scene.stages)
            if len(scene.stages) % 25 == 0:
                report.update(stages=scene.stages, moved_ids=sorted(set(scene.parts) - pending - fixed),
                              unmoved_ids=sorted(pending), blocked=initial_blockers)
                _checkpoint(checkpoint_directory, report, 'seed-replay')
                print(json.dumps({'seed_replayed_stages': len(scene.stages), 'moved_pieces': len(report['moved_ids'])}), flush=True)
    while pending:
        if maximum_stages is not None and len(scene.stages) >= maximum_stages:
            report['checkpoint_limit_reached'] = True
            break
        progress = False
        ready = {units[pid] for pid in pending if (focus_phase is None or phases.get(pid) == focus_phase)
                 and not retained_later_pieces(units[pid])}
        for ids in sorted(ready, key=lambda group: (-max(order.get(pid, -1) for pid in group), group)):
            if set(ids) & fixed:
                continue
            candidates = _unit_candidates(scene, ids, proposals)
            if not candidates:
                failed[ids] = {'member_ids': list(ids), 'reason': 'No usable physical-axis or occupied-geometry motion candidate for this unit'}
                continue
            if maximum_stages is not None:
                candidates = [candidate for candidate in candidates if len(scene.stages) + len(candidate['segments']) <= maximum_stages]
            if not candidates:
                failed[ids] = {'member_ids': list(ids), 'reason': 'Requested planning checkpoint limit reached'}
                continue
            diagnostics = []
            blocked_prefixes = {}
            for candidate in candidates:
                prefix_key = None
                if len(candidate['segments']) == 1:
                    delta = np.asarray(candidate['segments'][0])
                    length = float(np.linalg.norm(delta))
                    prefix_key = tuple(delta / length)
                    if blocked_prefixes.get(prefix_key, float('inf')) <= length:
                        diagnostics.append({'source_field': candidate['source_field'], 'status': 'BLOCKED',
                                            'reason': 'This translation contains an already checked colliding prefix'})
                        continue
                trial, outcome = attempt_source_path(scene, ids, candidate)
                if trial is not None and maximum_stages is not None and len(trial.stages) > maximum_stages:
                    diagnostics.append({'source_field': candidate['source_field'], 'status': 'BLOCKED',
                                        'reason': 'Requested checkpoint limit cannot include this complete detour'})
                    continue
                if trial is not None:
                    scene = trial
                    pending.difference_update(ids)
                    for pid in ids:
                        for name in groups_by_piece.get(pid, []):
                            group_consumers[name].discard(pid)
                    failed.pop(ids, None)
                    progress = True
                    phase = phases.get(ids[0], 'unclassified')
                    if phase != last_phase:
                        report.update(stages=scene.stages, moved_ids=sorted(set(scene.parts) - pending - fixed),
                                      unmoved_ids=sorted(pending), blocked=list(failed.values()))
                        _checkpoint(checkpoint_directory, report, last_phase)
                        last_phase = phase
                    if len(scene.stages) % 25 == 0:
                        report.update(stages=scene.stages, moved_ids=sorted(set(scene.parts) - pending - fixed),
                                      unmoved_ids=sorted(pending), blocked=initial_blockers + list(failed.values()))
                        _checkpoint(checkpoint_directory, report, last_phase)
                        print(json.dumps({'phase': last_phase, 'checked_stages': len(scene.stages),
                                          'moved_pieces': len(report['moved_ids'])}), flush=True)
                    break
                diagnostics.append({'source_field': candidate['source_field'], **outcome})
                if prefix_key is not None and any(row.get('overlap_m3', 0) > VOLUME_TOLERANCE_M3
                                                  for row in outcome.get('proof', {}).get('collisions', [])):
                    blocked_prefixes[prefix_key] = min(length, blocked_prefixes.get(prefix_key, float('inf')))
            else:
                failed[ids] = {'member_ids': list(ids), 'reason': 'The bounded motion search is blocked', 'attempts': diagnostics}
        if not progress:
            break
    blocked = initial_blockers + list(failed.values())
    reported = {pid for entry in blocked for pid in entry['member_ids']}
    for pid in sorted(pending - reported):
        reason = ('Outside the requested planning phase' if focus_phase is not None and phases.get(pid) != focus_phase
                  else 'A later-installed component remains in place')
        blocked.append({'member_ids': [pid], 'reason': reason,
                        'required_removals': sorted(retained_later_pieces(units[pid]))})
    report.update(stages=scene.stages, moved_ids=sorted(set(scene.parts) - pending - fixed),
                  unmoved_ids=sorted(pending), blocked=blocked,
                  status=('CANDIDATE_COMPLETE' if not pending and dependencies['status'] == 'DEPENDENCIES_ORDERED'
                          and initial['status'] == 'PASS' else 'PARTIAL_DIAGNOSTIC' if diagnostic else 'PARTIAL'))
    _checkpoint(checkpoint_directory, report, last_phase)
    return report


def replay_scene(scene, stages):
    """Independently recompute current occupied sweeps; saved proofs are ignored."""
    scene = cached_scene(scene)
    assert not scene.stages and scene.version == 0, 'Replay requires a fresh scene'
    assert all(np.array_equal(value, np.zeros(3)) for value in scene.offsets.values()), 'Replay must start assembled'
    initial = audit_initial_scene(scene)
    verification = {'status': 'BLOCKED', 'independent_full_scene_replay': True,
                    'initial_assembly': initial, 'stage_count': 0, 'continuous_pair_checks': 0,
                    'parked_pieces_retained': True, 'moving_group_pairs_checked': True,
                    'overlap_tolerance_m3': VOLUME_TOLERANCE_M3, 'failures': []}
    if initial['status'] != 'PASS':
        verification['failures'].append({'reason': 'Current assembled scene is blocked'})
        return scene, verification
    seen = set()
    fixed = anchored_ids(scene)
    for stage in stages:
        assert stage['id'] not in seen, 'Duplicate candidate stage ID'
        seen.add(stage['id'])
        motions = stage.get('motions', [stage])
        moved = {pid for motion in motions for pid in motion['member_ids']}
        assert moved <= set(scene.parts), 'Candidate references obsolete physical components'
        assert not moved & fixed, 'Candidate moves an intended fixed anchor'
        assert_rigid_columns(scene, stage)
        try:
            proof = check_multi_stage(scene, motions) if 'motions' in stage else check_stage(scene, stage['member_ids'], stage['delta_m'])
        except AssertionError as error:
            verification['failures'].append({'stage_id': stage['id'], 'reason': str(error)})
            return scene, verification
        if proof['status'] != 'PASS':
            verification['failures'].append({'stage_id': stage['id'], 'proof': proof})
            return scene, verification
        if 'motions' in stage:
            apply_multi_stage(scene, motions, proof, stage.get('label'), stage['id'])
        else:
            apply_stage(scene, stage['member_ids'], stage['delta_m'], proof, stage.get('label'), stage['id'])
        verification['continuous_pair_checks'] += proof['continuous_pair_checks']
        verification['stage_count'] += 1
    verification['status'] = 'PASS'
    return scene, verification


def audit_current_separation(scene):
    """Account for initially touching pairs across the complete current inventory."""
    ids = sorted(scene.parts)
    boxes = np.asarray([scene.solids[pid].bounding_box() for pid in ids], dtype=float)
    fixed = anchored_ids(scene)
    continuous = {frozenset(pair) for pair in column_pairs(scene)}
    contact = 1e-6
    separation = 1e-5
    remaining = []
    pairs = 0
    for index, pid in enumerate(ids):
        possible = np.flatnonzero(np.all(boxes[index, :3] <= boxes[index + 1:, 3:] + contact, axis=1)
                                  & np.all(boxes[index, 3:] + contact >= boxes[index + 1:, :3], axis=1)) + index + 1
        for other_index in possible:
            other = ids[int(other_index)]
            if frozenset((pid, other)) in continuous or {pid, other} <= fixed:
                continue
            if scene.solids[pid].min_gap(scene.solids[other], contact * 2) > contact:
                continue
            pairs += 1
            gap = scene.current(pid).min_gap(scene.current(other), separation * 2)
            assert np.isfinite(gap), ('Nonfinite current physical separation', pid, other)
            if gap <= separation:
                remaining.append({'a': pid, 'b': other, 'final_gap_m': float(gap)})
    return {'status': 'PASS' if not remaining else 'PARTIAL', 'initial_mating_pair_count': pairs,
            'remaining_mating_pairs': remaining, 'minimum_required_final_gap_m': separation,
            'scope': 'Every initially contacting current physical pair except the declared anchors and continuous-column display seams.'}


def _assert_current_binding(scene, candidate, dependencies):
    assert candidate.get('schema') == SCHEMA, 'Unknown current-route schema'
    assert candidate['sources'] == scene.sources, 'Route source manifest does not match the current scene'
    assert candidate['inventory_sha256'] == inventory_digest(scene.parts), 'Route physical inventory or metadata changed'
    assert set(candidate['physical_ids']) == set(scene.parts), 'Route component inventory changed'
    assert candidate['dependency_sha256'] == digest(dependencies), 'Route dependency document changed'
    _validate_dependencies(scene, dependencies)


def replay_current(candidate, dependencies, *, variant='top-entry', architecture_path=None, allow_staging=False):
    fresh = load_current(variant, architecture_path, allow_staging=allow_staging)
    assert_current_sources(dependencies.get('sources', {}))
    _assert_current_binding(fresh, candidate, dependencies)
    scene, verification = replay_scene(fresh, candidate['stages'])
    moved = {pid for stage in scene.stages for motion in stage.get('motions', [stage]) for pid in motion['member_ids']}
    fixed = anchored_ids(scene)
    unmoved = set(scene.parts) - moved - fixed
    first = {}
    for index, stage in enumerate(scene.stages):
        for motion in stage.get('motions', [stage]):
            for pid in motion['member_ids']:
                first.setdefault(pid, index)
    order_failures = []
    continuous = {frozenset(pair) for pair in column_pairs(scene)}
    for pid, parents in dependencies['prerequisites_by_piece'].items():
        for parent in parents:
            if pid in first and parent in first and first[pid] >= first[parent]:
                if frozenset((pid, parent)) not in continuous:
                    order_failures.append({'piece_id': pid, 'prerequisite_id': parent})
    groups = dependencies.get('prerequisite_groups', {})
    for pid, names in dependencies.get('prerequisite_groups_by_piece', {}).items():
        if pid not in first:
            continue
        for name in names:
            earlier = [parent for parent in groups[name] if parent in first and first[parent] <= first[pid]]
            if earlier:
                order_failures.append({'piece_id': pid, 'prerequisite_group_id': name,
                                       'violating_parent_ids': earlier})
    wall = {pid for pid, part in scene.parts.items() if part.get('displayRole') in ['wall', 'wallStructure']
            and not part.get('isPurchasedAssemblyProxy')}
    wall.update(pid for pid, part in scene.parts.items() if part.get('is_fastener')
                and (part.get('parentId') in wall or part.get('group') == 'wall_joinery_pegs'))
    installs = {}
    for pid in wall & set(first):
        installs.setdefault(first[pid], []).append(pid)
    order_failures.extend({'collective_wall_installation': sorted(ids)} for ids in installs.values() if len(ids) > 1)
    separation = None
    current_separation = None
    if verification['status'] == 'PASS' and not unmoved:
        separation = audit_final_joinery(scene)
        current_separation = audit_current_separation(scene)
    complete = (verification['status'] == 'PASS' and not unmoved and not order_failures
                and dependencies['status'] == 'DEPENDENCIES_ORDERED'
                and separation is not None and separation['status'] == 'PASS'
                and current_separation is not None and current_separation['status'] == 'PASS')
    assert_current_sources(scene.sources)
    return {**candidate, 'status': 'PASS' if complete else 'PARTIAL',
            'motionVerified': complete, 'verification': verification,
            'dependency_order_failures': order_failures, 'final_mating_separation': separation,
            'current_physical_separation': current_separation,
            'moved_ids': sorted(moved), 'unmoved_ids': sorted(unmoved), 'stages': scene.stages}


def _write(path, document):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, separators=(',', ':'), allow_nan=False) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variant', default='top-entry', choices=['top-entry', 'baseline', 'proposed'])
    parser.add_argument('--architecture', type=Path, default=ROOT / 'src/review-architectural-solids.json')
    parser.add_argument('--staging', action='store_true')
    parser.add_argument('--dependencies', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--checkpoints', type=Path)
    parser.add_argument('--maximum-stages', type=int)
    parser.add_argument('--phase', help='Determine one dependency phase while retaining every other physical obstacle')
    parser.add_argument('--diagnostic', action='store_true', help='Keep global initial-scene blockers explicit while testing scoped motions; never certify them as a complete route')
    parser.add_argument('--defer-initial-audit', action='store_true', help='Only for noncertifying diagnostics: run whole-scene assembled clearance separately')
    parser.add_argument('--replay', type=Path)
    parser.add_argument('--seed-candidate', type=Path, help='Use previous diagnostic translations as proposals and recompute every current-scene proof')
    parser.add_argument('--proposals', type=Path, help='Proposed per-component paths or scoped progressive-bay report; all motions are recomputed against current obstacles')
    parser.add_argument('--inventory-only', action='store_true')
    args = parser.parse_args()
    if args.inventory_only:
        result = source_motion_inventory(payload(args.variant, args.architecture, allow_staging=args.staging))
    else:
        assert args.dependencies, 'Current dependency document is required'
        dependencies = json.loads(args.dependencies.read_text())
        if args.replay:
            result = replay_current(json.loads(args.replay.read_text()), dependencies,
                                    variant=args.variant, architecture_path=args.architecture,
                                    allow_staging=args.staging)
        else:
            current = load_current(args.variant, args.architecture, allow_staging=args.staging)
            seed = json.loads(args.seed_candidate.read_text())['stages'] if args.seed_candidate else None
            proposals = read_proposals(json.loads(args.proposals.read_text())) if args.proposals else None
            result = plan_scene(current, dependencies, checkpoint_directory=args.checkpoints,
                                maximum_stages=args.maximum_stages, focus_phase=args.phase,
                                diagnostic=args.diagnostic, defer_initial_audit=args.defer_initial_audit,
                                seed_stages=seed, proposals=proposals)
            assert_current_sources(current.sources)
    _write(args.output, result)
    print(json.dumps({key: result[key] for key in ['status', 'motionVerified', 'physical_piece_count', 'source_candidate_piece_count'] if key in result}))


if __name__ == '__main__':
    main()
# TIMESTAMP END 2026-11-09T08:31:10-05:00 | REVISION R000001
