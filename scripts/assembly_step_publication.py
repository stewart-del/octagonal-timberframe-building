# TIMESTAMP START 2026-11-09T08:35:08-05:00 | REVISION R000001
"""Publish a source-bound dependency schedule without making a motion claim."""
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import math
import re

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 'octagon-assembly-dependencies-1'


def validate_document(data, root=ROOT, *, check_sources=True):
    if data.get('schema') != SCHEMA:
        raise ValueError('Unknown assembly dependency schedule')
    if data.get('motionVerified') is not False or data.get('wholeBuildingReady') is not False:
        raise ValueError('A dependency schedule cannot publish a completed movement certificate')
    if data.get('variant') not in ['top-entry', 'baseline', 'proposed']:
        raise ValueError('Unknown assembly model variant')
    ids = data.get('physical_ids', [])
    physical = set(ids)
    if not ids or len(physical) != len(ids):
        raise ValueError('Empty or duplicate assembly component inventory')
    assigned = []
    for index, event in enumerate(data.get('installation_events', []), 1):
        if event.get('sequence') != index or not event.get('member_ids'):
            raise ValueError('Assembly events must have consecutive steps and actual components')
        if event.get('status') != 'ORDER_DETERMINED_PATH_UNVERIFIED':
            raise ValueError('Dependency events must retain their unverified movement status')
        assigned.extend(event['member_ids'])
    blocked = data.get('blocked_piece_ids', [])
    if len(assigned) != len(set(assigned)) or len(blocked) != len(set(blocked)):
        raise ValueError('Repeated assembly component assignment')
    if set(assigned) & set(blocked) or set(assigned) | set(blocked) != physical:
        raise ValueError('Every current component must have an ordered event or an explicit unresolved record')
    coordinated = {group['id']: group for group in data.get('coordinated_groups', [])}
    preparations = {step['id']: step for step in data.get('preparation_steps', [])}
    if len(coordinated) != len(data.get('coordinated_groups', [])) or len(preparations) != len(data.get('preparation_steps', [])):
        raise ValueError('Repeated assembly preparation or coordinated placement')
    for event in data.get('installation_events', []):
        if event.get('coordinated_group_id'):
            group = coordinated.get(event['coordinated_group_id'])
            prep = event.get('preparation_step_ids', [])
            if (not group or group.get('kind') != 'coordinated_placement'
                    or sorted(group['member_ids']) != sorted(event['member_ids'])
                    or not prep or sorted(prep) != sorted(group.get('preparation_step_ids', []))
                    or len(prep) != len(set(prep))
                    or any(preparations.get(key, {}).get('required_before_group_id') != group['id']
                           or sorted(preparations.get(key, {}).get('member_ids', [])) != sorted(group['member_ids'])
                           or not isinstance(preparations.get(key, {}).get('instruction'), str)
                           or not preparations[key]['instruction'].strip()
                           or preparations[key].get('status') != 'SCOPED_JOINT_PREPARATION_VERIFIED'
                           for key in prep)):
                raise ValueError('Coordinated placement lacks its actual members or preparation')
    sources = data.get('sources', {})
    if not sources:
        raise ValueError('Assembly schedule lacks source provenance')
    if coordinated:
        from assembly_erection_evidence import EVIDENCE_PATH, validate_evidence
        evidence = data.get('erection_evidence', {})
        if evidence.get('path') != EVIDENCE_PATH or sources.get(evidence['path']) != evidence.get('sha256'):
            raise ValueError('Coordinated placements lack bound erection evidence')
        with gzip.open(Path(root) / evidence['path'], 'rt', encoding='utf-8') as stream:
            document = json.load(stream)
        accepted = validate_evidence(document, root=root, check_sources=check_sources,
                                     payload_sha256=evidence.get('source_payload_sha256'))
        for key in ['coordinated_groups', 'preparation_steps']:
            if data.get(key) != accepted[key]:
                raise ValueError('Published ' + key + ' differ from their checked erection evidence')
        for key in ['source_payload_sha256', 'accepted_placement_count', 'receipt_summaries', 'scope', 'qualifications']:
            if evidence.get(key) != accepted[key]:
                raise ValueError('Published erection evidence summary changed: ' + key)
    if check_sources:
        for name, expected in sources.items():
            path = Path(name)
            if path.is_absolute() or '..' in path.parts:
                raise ValueError('Assembly source must be inside the project')
            actual = hashlib.sha256((Path(root) / path).read_bytes()).hexdigest()
            if actual != expected:
                raise ValueError('Assembly schedule is stale for ' + name)
    return data


def load_schedule(root=ROOT):
    path = Path(root) / 'src/assembly-step-schedule.json.gz'
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        return validate_document(json.load(stream), root)


def save_schedule(document, output, root=ROOT):
    validate_document(document, root)
    if 'installation_order' in document:
        from assembly_dependencies import validate_schedule
        validate_schedule(document)
    # Keep the full reasoning graph in its evidence report. The deferred viewer
    # needs only the actual order, dependencies, unresolved records and sources.
    keys = ['schema', 'variant', 'status', 'scope', 'motionVerified', 'wholeBuildingReady',
            'sources', 'inventory_sha256', 'physical_ids', 'prerequisites_by_piece',
            'prerequisite_groups', 'prerequisite_groups_by_piece', 'blocked_piece_ids',
            'issues', 'cycles', 'continuous_groups', 'unresolved_references',
            'summary', 'fastener_axis_status', 'dependency_validation',
            'blocker_summaries', 'milestones', 'temporary_lifetimes',
            'unresolved_subassemblies', 'progressive_bay_candidate',
            'coordinated_groups', 'preparation_steps', 'erection_evidence']
    published = {key: document[key] for key in keys if key in document}
    published['installation_events'] = [{key: event[key] for key in
        ['sequence', 'member_ids', 'phase', 'kind', 'status', 'coordinated_group_id', 'preparation_step_ids'] if key in event}
        for event in document['installation_events']]
    published['phase_by_piece'] = {pid: document.get('phase_by_piece', {}).get(pid, 'Unresolved installation')
                                   for pid in document['blocked_piece_ids']}
    validate_document(published, root)
    raw = json.dumps(published, ensure_ascii=True, separators=(',', ':')).encode()
    Path(output).write_bytes(gzip.compress(raw, mtime=0))
    return {'physicalComponents': len(document['physical_ids']),
            'orderedEvents': len(document['installation_events']),
            'unresolvedComponents': len(document['blocked_piece_ids']),
            'motionVerified': False, 'bytes': Path(output).stat().st_size}


def required_frame_sources(root=ROOT):
    """Require the actual cache, composition and occupied-geometry input graph."""
    from current_cache_bindings import verify
    root = Path(root)
    required = dict(verify(root)['repositoryInputs'])
    names = ['scripts/current_physical_scene.cjs', 'scripts/current_physical_scene.py',
             'scripts/physical_fastener_axes.py', 'src/architecture.js',
             'src/current-cache-bindings.js', 'src/physical-parts.js', 'src/display-presets.js',
             'src/review-architectural-solids.json']
    for name in names:
        required[name] = hashlib.sha256((root / name).read_bytes()).hexdigest()
    metadata = json.loads((root / 'src/review-architectural-solids.json').read_text())
    archives = [*metadata.get('geometryArchives', []), *metadata.get('partArchives', [])]
    if metadata.get('geometryArchive'):
        archives.append({'path': metadata['geometryArchive'], 'sha256': metadata['geometryArchiveSha256']})
    for archive in archives:
        path = Path(archive['path'])
        if path.is_absolute() or '..' in path.parts:
            raise ValueError('Physical archive must stay beside its metadata')
        required['src/' + path.as_posix()] = archive['sha256']
    # The same immutable kernel identities required by current_physical_scene.
    required.update({
        'scripts/plan_architectural_disassembly.py': '32cf8a371afc150ef8dcfdd5753522e3e8076abdc164c040d767c5a5f0fd3f35',
        'scripts/bounded_local_sweep.py': 'a4eb7baeb45df29f0a086e925ab2e3bf9e1ead3a01822f03bc8c18235663d721',
        'scripts/physical_contacts.py': '683e6bf0d228a01851aa81ce121b8aa23a0c15daefad10e096d9ed69b1abbaea'})
    return required


def validate_frame_plan(data, root=ROOT, *, check_sources=True):
    if (data.get('schema') != 'octagon-frame-assembly-1'
            or data.get('variant') != 'top-entry'
            or data.get('status') != 'PASS_SCOPED_PROGRESSIVE_BAY_CANDIDATE'
            or data.get('wholeBuildingReady') is not False):
        raise ValueError('Only the checked posts and rails phase can be published')
    fixed, scope = data.get('staticActorIds', []), data.get('scopeActorIds', [])
    if not fixed or len(set(fixed)) != len(fixed) or len(set(scope)) != len(scope) or not set(fixed) <= set(scope):
        raise ValueError('Incomplete frame obstacle scope')
    receipt = data.get('verificationReceipt', {})
    if (receipt.get('status') != data['status'] or receipt.get('sources') != data.get('sources')
            or receipt.get('sourcePayloadSha256') != data.get('sourcePayloadSha256')
            or receipt.get('floorActorIds') != fixed
            or receipt.get('stepCount') != len(data.get('steps', []))
            or len(receipt.get('steps', [])) != len(data.get('steps', []))
            or receipt.get('unchangedOverlapToleranceM3') != 1.6387064e-11):
        raise ValueError('Frame sequence does not match its checked receipt and obstacle scope')
    prior = set()
    def vector(value):
        return isinstance(value, list) and len(value) == 3 and all(isinstance(v, (float, int)) and not isinstance(v, bool) and math.isfinite(v) for v in value)
    for index, step in enumerate(data.get('steps', []), 1):
        proof = step.get('proofSummary', {})
        if step.get('sequence') != index or proof.get('status') != 'PASS' or proof.get('continuous') is not True:
            raise ValueError('Frame placement lacks a continuous movement check')
        if set(step.get('earlierFrameIds', [])) != prior:
            raise ValueError('Frame placement omits earlier installed obstacles')
        ids = step.get('memberIds', [])
        if not ids or len(set(ids)) != len(ids) or set(ids) & (set(fixed) | prior) or not set(ids) <= set(scope):
            raise ValueError('Repeated or out-of-scope frame component')
        initial, segments = step.get('initialOffsetM'), step.get('assemblyTranslationSequenceM')
        if not vector(initial) or not isinstance(segments, list) or not segments or any(not vector(s) or math.hypot(*s) <= 0 for s in segments):
            raise ValueError('Invalid frame translation path')
        if any(abs(initial[axis] + sum(s[axis] for s in segments)) > 1e-9 for axis in range(3)):
            raise ValueError('Frame placement must finish at its modeled position')
        checked = receipt['steps'][index - 1]
        if (ids != [checked.get('id')] or checked.get('earlierFrameIds') != step.get('earlierFrameIds')
                or checked.get('assemblyTranslationSequenceM') != segments):
            raise ValueError('Frame playback path differs from its checked movement')
        for key, expected_deltas in [('releaseProofs', [[-v for v in s] for s in reversed(segments)]),
                                     ('insertionProofs', segments)]:
            checks = checked.get(key, [])
            if len(checks) != len(expected_deltas):
                raise ValueError('Frame movement lacks its complete forward and reverse checks')
            for check, delta in zip(checks, expected_deltas):
                bounds = [check.get('maximum_intersection_m3'), check.get('aggregate_numerical_error_bound_m3')]
                if (check.get('status') != 'PASS' or check.get('member_ids') != ids
                        or check.get('delta_m') != delta or check.get('collisions') != []
                        or check.get('overlap_tolerance_m3') != 1.6387064e-11
                        or check.get('parked_pieces_checked') is not True
                        or any(not isinstance(v, (float, int)) or not math.isfinite(v) or v < 0 for v in bounds)
                        or sum(bounds) > 1.6387064e-11):
                    raise ValueError('Frame translation lacks passing bounded collision evidence')
        prior.update(ids)
    if not prior or prior | set(fixed) != set(scope):
        raise ValueError('Frame scope lacks component placements')
    if not data.get('sources') or any(not re.fullmatch('[0-9a-f]{64}', data.get(key, '')) for key in ['modelSourceSha256', 'sourcePayloadSha256']):
        raise ValueError('Frame sequence lacks source provenance')
    if check_sources:
        required = required_frame_sources(root)
        if any(data['sources'].get(name) != expected for name, expected in required.items()):
            raise ValueError('Frame sequence omits or changes a required current physical source')
        for name, expected in data['sources'].items():
            path = Path(name)
            if path.is_absolute() or '..' in path.parts:
                raise ValueError('Frame source must be inside the project')
            if hashlib.sha256((Path(root) / path).read_bytes()).hexdigest() != expected:
                raise ValueError('Frame sequence is stale for ' + name)
        if hashlib.sha256((Path(root) / 'src/top-entry-proposed-model.json').read_bytes()).hexdigest() != data['modelSourceSha256']:
            raise ValueError('Frame sequence refers to another model')
    return data


def save_frame_plan(document, output, root=ROOT):
    validate_frame_plan(document, root)
    raw = json.dumps(document, ensure_ascii=True, separators=(',', ':')).encode()
    Path(output).write_bytes(gzip.compress(raw, mtime=0))
    return {'placements': len(document['steps']), 'obstacles': len(document['staticActorIds']),
            'wholeBuildingReady': False, 'bytes': Path(output).stat().st_size}


def load_frame_plan(root=ROOT):
    with gzip.open(Path(root) / 'src/frame-assembly-plan.json.gz', 'rt', encoding='utf-8') as stream:
        return validate_frame_plan(json.load(stream), root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', default=str(ROOT / 'src/assembly-step-schedule.json.gz'))
    parser.add_argument('--frame', action='store_true', help='Publish only the checked posts and rails phase')
    args = parser.parse_args()
    writer = save_frame_plan if args.frame else save_schedule
    print(json.dumps(writer(json.loads(Path(args.input).read_text()), args.output)))
# TIMESTAMP END 2026-11-09T08:35:08-05:00 | REVISION R000001
