# TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
"""Validate scoped current erection receipts before they can inform a schedule.

This module does not create a collision PASS. It retains and checks receipts from
the unchanged collision kernel, including both motion directions, current source
bindings and the actual earlier actors. Coordinated placement never merges the
physical members into one solid and never certifies a whole-building route.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 'octagon-scoped-erection-evidence-1'
EVIDENCE_PATH = 'src/assembly-erection-evidence.json.gz'
TOLERANCE = 1.6387064e-11
TIE_ORDER = [0, 4, 1, 5, 2, 6, 3, 7]
BRACES = {f'K{i}-{side}' for i in range(8) for side in 'AB'}
BEAMS = {f'B{i}' for i in range(8)}
CUPOLA = {pid for i in range(8) for pid in (f'C{i}', f'L{i}-S', f'L{i}-H')}
FRAME = {f'P{i}' for i in range(8)} | {f'SCHEM-{face}-rail{course}-0' for face, count in [('N', 4), ('S', 4), ('NW', 1), ('NE', 1), ('E', 1), ('SE', 1), ('SW', 1)] for course in range(count)}
QUALIFICATIONS = [
    'Individual staging, lifting equipment and temporary restraints are unverified.',
    'Locking pegs, later walls and roofs were outside the checked placement scopes.',
    'The eight-L fixture removal, material lifetimes and whole-building route remain unresolved.',
]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def part_fingerprint(parts):
    records = parts.values() if isinstance(parts, dict) else parts
    return digest({part['id']: digest(part) for part in records})


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ids(value, expected=None, label='members'):
    require(isinstance(value, list) and all(isinstance(pid, str) for pid in value), 'Invalid ' + label)
    require(len(value) == len(set(value)), 'Duplicate ' + label)
    if expected is not None:
        require(set(value) == set(expected), 'Incorrect ' + label)
    return set(value)


def number(value, label):
    require(isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value), 'Non-finite ' + label)
    return float(value)


def vector(value):
    require(isinstance(value, list) and len(value) == 3, 'Invalid translation vector')
    return tuple(number(x, 'translation') for x in value)


def same_vector(a, b):
    return all(abs(x - y) <= 1e-12 for x, y in zip(vector(list(a)), vector(list(b))))


def check_single_proof(proof, members, delta=None):
    require(isinstance(proof, dict) and proof.get('status') == 'PASS', 'Missing passing continuous receipt')
    ids(proof.get('member_ids'), members, 'continuous receipt members')
    motion = vector(proof.get('delta_m'))
    require(any(motion), 'Zero movement cannot establish insertion')
    if delta is not None:
        require(same_vector(motion, delta), 'Receipt translation differs from requested movement')
    require(proof.get('parked_pieces_checked') is True and proof.get('collisions') == [], 'Unchecked or colliding stationary actors')
    require(isinstance(proof.get('continuous_pair_checks'), int) and proof['continuous_pair_checks'] >= 0, 'Missing continuous pair accounting')
    require(proof.get('methods') and proof.get('coordinate_transform_method'), 'Missing continuous sweep method')
    tolerance = number(proof.get('overlap_tolerance_m3'), 'overlap tolerance')
    error = number(proof.get('aggregate_numerical_error_bound_m3'), 'numerical error bound')
    overlap = number(proof.get('maximum_intersection_m3'), 'maximum intersection')
    require(0 < tolerance <= TOLERANCE and error >= 0 and overlap >= 0 and error + overlap <= tolerance, 'Continuous receipt exceeds the unchanged tolerance')
    require(not proof.get('intentional_fastener_withdrawals'), 'Timber erection must not use fastener contact exemptions')
    return {'delta': motion, 'error': error, 'overlap': overlap}


def check_group_proof(proof, members):
    require(proof.get('status') == 'PASS', 'Missing passing coordinated receipt')
    ids(proof.get('memberIds'), members, 'coordinated receipt members')
    motion = vector(proof.get('deltaM'))
    rows = proof.get('memberProofs', [])
    require(len(rows) == len(members), 'Incomplete coordinated member receipts')
    require({tuple(row.get('member_ids', [])) for row in rows} == {(pid,) for pid in members}, 'Incorrect coordinated member coverage')
    checked = [check_single_proof(row, row['member_ids'], motion) for row in rows]
    error = number(proof.get('aggregateNumericalErrorBoundM3'), 'coordinated error bound')
    overlap = number(proof.get('maximumOverlapM3'), 'coordinated overlap')
    tolerance = number(proof.get('overlapToleranceM3'), 'coordinated tolerance')
    require(0 < tolerance <= TOLERANCE and sum(row['error'] for row in checked) <= error + 1e-25 and error <= tolerance, 'Coordinated numerical errors are not covered')
    require(max(row['overlap'] for row in checked) <= overlap + 1e-25 and overlap + error <= tolerance, 'Coordinated overlap and numerical error are not covered')
    return {'delta': motion, 'error': error, 'overlap': overlap}


def check_two_way(release, insertion, members, *, coordinated=False):
    require(isinstance(release, list) and release and isinstance(insertion, list) and len(release) == len(insertion), 'Both movement directions require actual receipts')
    checker = check_group_proof if coordinated else check_single_proof
    backwards = [checker(row, members) for row in release]
    forwards = [checker(row, members) for row in insertion]
    for back, forward in zip(reversed(backwards), forwards):
        require(same_vector(forward['delta'], [-x for x in back['delta']]), 'Insertion does not reverse the checked release path')
    return {'release_segments': len(release), 'insertion_segments': len(insertion)}


def check_static(proof, members):
    require(proof.get('status') == 'PASS' and proof.get('collisions') == [], 'Missing passing internal static audit')
    require(proof.get('physical_piece_count') == len(members), 'Incorrect internal static inventory')
    tolerance = number(proof.get('overlap_tolerance_m3'), 'static tolerance')
    require(0 < tolerance <= TOLERANCE and 0 <= number(proof.get('maximum_unpermitted_intersection_m3'), 'static intersection') <= tolerance, 'Internal static tolerance exceeded')
    require(not proof.get('intentional_fastener_contacts'), 'Unpegged timber preparation cannot rely on fastener contact exemptions')


def check_cupola_preparation(cupola):
    ids(cupola.get('memberIds'), CUPOLA, 'cupola preparation members')
    check_static(cupola.get('initialAudit', {}), CUPOLA)
    velocities = {}
    for motion in cupola.get('motions', []):
        for pid in ids(motion.get('member_ids')):
            require(pid not in velocities, 'Repeated cupola preparation actor')
            velocities[pid] = vector(motion.get('delta_m'))
    require(set(velocities) == CUPOLA, 'Incomplete cupola preparation velocities')
    expected = {frozenset((a, b)) for a, b in itertools.combinations(sorted(CUPOLA), 2) if not same_vector(velocities[a], velocities[b])}
    phases = cupola.get('boundedPairwiseRelativeReplay', [])
    require(len(phases) == 2 and {row.get('phase') for row in phases} == {'opening', 'closing'}, 'Cupola preparation requires both bounded opening and closing')
    for stage in phases:
        require(stage.get('status') == 'PASS', 'Cupola bounded replay did not pass')
        pairs = stage.get('pairs', [])
        actual = [frozenset(row.get('pair', [])) for row in pairs]
        require(set(actual) == expected and len(actual) == len(expected) == stage.get('pairCount'), 'Cupola relative-pair coverage is incomplete')
        checked = []
        for row in pairs:
            a, b = row['pair']
            delta = [(velocities[a][axis] - velocities[b][axis]) * (1 if stage['phase'] == 'opening' else -1) for axis in range(3)]
            checked.append(check_single_proof(row['proof'], [a], delta))
        tolerance = number(stage.get('overlapToleranceM3'), 'local preparation tolerance')
        error = number(stage.get('aggregateNumericalErrorBoundM3'), 'local preparation error')
        overlap = number(stage.get('maximumOverlapM3'), 'local preparation overlap')
        require(0 < tolerance <= TOLERANCE and sum(row['error'] for row in checked) <= error + 1e-24 and error <= tolerance, 'Cupola preparation error bound is incomplete')
        require(max(row['overlap'] for row in checked) <= overlap + 1e-25 and overlap + error <= tolerance, 'Cupola preparation overlap and numerical error are not covered')


def _receipt(document, key, expected_status):
    wrapped = document.get('receipts', {}).get(key)
    require(isinstance(wrapped, dict), 'Missing erection receipt: ' + key)
    report = wrapped.get('report', {})
    require(wrapped.get('content_sha256') == digest(report), 'Erection receipt content changed: ' + key)
    require(report.get('status') == expected_status, 'Erection receipt is not accepted: ' + key)
    require(report.get('sourcePayloadSha256') == document['source_payload_sha256'], 'Stale physical payload in receipt: ' + key)
    sources = report.get('sources', {})
    require(sources and all(document['sources'].get(name) == sha for name, sha in sources.items()), 'Stale or unbound source in receipt: ' + key)
    return report


def validate_evidence(document, *, parts=None, sources=None, payload_sha256=None, root=ROOT, check_sources=True):
    """Return only source- and scope-checked operations, never a motion certificate."""
    require(document.get('schema') == SCHEMA, 'Unknown erection evidence schema')
    require(document.get('motionVerified') is False and document.get('wholeBuildingReady') is False, 'Scoped erection evidence cannot certify the whole building')
    require(isinstance(document.get('source_payload_sha256'), str) and len(document['source_payload_sha256']) == 64, 'Missing physical payload binding')
    if payload_sha256 is not None:
        require(document['source_payload_sha256'] == payload_sha256, 'Erection evidence belongs to a different physical payload')
    if parts is not None:
        require(document.get('part_records_sha256') == part_fingerprint(parts), 'Erection evidence belongs to different current physical records')
    require(document.get('sources'), 'Erection evidence lacks source bindings')
    # This independently requires the current composition/archive closure and
    # frozen kernels, even if a receipt accidentally omits one of its sources.
    from assembly_step_publication import required_frame_sources
    required_sources = required_frame_sources(root)
    require(all(document['sources'].get(name) == sha for name, sha in required_sources.items()), 'Erection evidence omits or changes a required current source or frozen kernel')
    for name, expected in document['sources'].items():
        path = Path(name)
        require(not path.is_absolute() and '..' not in path.parts, 'Erection evidence source is outside the project')
        if sources is not None and name in sources:
            require(sources[name] == expected, 'Erection evidence differs from the current scene source: ' + name)
        if check_sources:
            require(hashlib.sha256((Path(root) / path).read_bytes()).hexdigest() == expected, 'Stale erection evidence source: ' + name)
    perimeter = _receipt(document, 'perimeter', 'PASS_SCOPED_BRACES_THEN_BEAMS')
    ties = _receipt(document, 'braced-frame-ties', 'PASS_SCOPED_BRACED_FRAME_AND_EIGHT_TIE_PLACEMENTS')
    local = _receipt(document, 'local-preparation', 'PASS_SCOPED_LOCAL_PREASSEMBLIES_BOUNDED_REPLAY')
    frame = _receipt(document, 'progressive-frame', 'PASS_SCOPED_PROGRESSIVE_BAY_CANDIDATE')
    frame_floor = ids(frame.get('staticActorIds'), label='verified progressive floor actors')
    frame_fixed = ids(frame.get('scopeActorIds'), frame_floor | FRAME, 'verified progressive scope actors')
    frame_receipt = frame.get('verificationReceipt', {})
    require(frame_receipt.get('status') == 'PASS_SCOPED_PROGRESSIVE_BAY_CANDIDATE' and frame_receipt.get('sourcePayloadSha256') == document['source_payload_sha256'], 'Progressive frame receipt is stale or incomplete')
    ids(frame_receipt.get('floorActorIds'), frame_floor, 'progressive receipt floor actors')
    require(frame.get('scopeChecks', {}).get('staticActorCount') == len(frame_floor) and frame.get('scopeChecks', {}).get('missingP2Prerequisites') == [], 'Progressive frame omits required floor prerequisites')
    frame_rows = frame_receipt.get('steps', [])
    require(len(frame_rows) == len(FRAME) and {row.get('id') for row in frame_rows} == FRAME, 'Incomplete progressive frame placement coverage')
    frame_earlier = set()
    for row in frame_rows:
        ids(row.get('earlierFrameIds'), frame_earlier, 'earlier progressive frame actors')
        check_two_way(row.get('releaseProofs'), row.get('insertionProofs'), [row['id']])
        frame_earlier.add(row['id'])
    fixed = ids(perimeter.get('fixedFloorFrameActorIds'), frame_fixed, 'perimeter fixed actors from the verified progressive prefix')
    if parts is not None:
        current_ids = set(parts) if isinstance(parts, dict) else {part['id'] for part in parts}
        require(fixed | BRACES | BEAMS | CUPOLA | {f'T{i}' for i in range(8)} | {f'K{i}-C' for i in range(8)} | {'M-TMP'} <= current_ids, 'Erection scope includes absent current actors')
    brace_entries = perimeter.get('braceEntries', [])
    require({row.get('memberId') for row in brace_entries} == BRACES and len(brace_entries) == 16, 'Incomplete perimeter brace coverage')
    for row in brace_entries:
        require(row.get('status') == 'PASS' and row.get('otherBracesRetained') is True, 'Perimeter brace did not retain its neighbors')
        require(row.get('receivingPostId') == 'P' + row['memberId'][1], 'Incorrect brace receiving post')
        check_two_way(row.get('releaseProofs'), row.get('insertionProofs'), [row['memberId']])
    beam_entries = perimeter.get('individualBeamSeating', [])
    require({row.get('memberId') for row in beam_entries} == BEAMS and len(beam_entries) == 8, 'Incomplete individual beam coverage')
    for row in beam_entries:
        require(row.get('status') == 'PASS' and row.get('otherBeamsRetained') is True and row.get('allBracesAssumedInstalled') is True, 'Individual beam scope omits earlier framing')
        check_two_way([row.get('releaseProof')], [row.get('insertionProof')], [row['memberId']])
    prefix = fixed | BRACES | BEAMS | {'M-TMP'}
    ids(ties.get('staticActorIds'), prefix, 'tie placement prefix')
    ids(ties.get('outerBracesRetained'), BRACES, 'retained perimeter braces')
    fixture = ties.get('fixtureEntryProofs', [])
    require(len(fixture) == 2, 'Missing fixture entry and release receipts')
    check_two_way(fixture[:1], fixture[1:], ['M-TMP'])
    preparations = {}
    for row in local.get('tieBracePairs', []):
        members = ids(row.get('memberIds'))
        require(len(members) == 2, 'Incorrect tie preparation scope')
        tie = next((pid for pid in members if pid.startswith('T')), '')
        require(tie in {f'T{i}' for i in range(8)} and members == {tie, f'K{tie[1:]}-C'}, 'Incorrect tie preparation members')
        require(tie not in preparations, 'Duplicate tie preparation')
        check_static(row.get('initialAudit', {}), members)
        check_two_way([row.get('releaseProof')], [row.get('insertionProof')], [f'K{tie[1:]}-C'])
        require(same_vector(row['insertionProof']['delta_m'], [0, 0.1, 0]), 'Tie preparation instruction requires the checked 100 mm upward insertion')
        preparations[tie] = row
    require(len(preparations) == 8, 'Incomplete tie preparation coverage')
    groups, steps, earlier = [], [], set()
    placements = ties.get('placements', [])
    require(len(placements) == 8, 'Incomplete tie placement sequence')
    for sequence, (index, row) in enumerate(zip(TIE_ORDER, placements), 1):
        members = {f'T{index}', f'K{index}-C'}
        ids(row.get('memberIds'), members, 'tie placement members')
        ids(row.get('earlierPairActorIds'), earlier, 'earlier tie placement actors')
        require(row.get('sequence') == sequence and row.get('allOuterBracesRetained') is True and row.get('status') == 'PASS', 'Tie placement order or braced prefix changed')
        check_two_way(row.get('releaseProofs'), row.get('insertionProofs'), members, coordinated=True)
        gid, sid = f'tie-brace-{index}', f'prepare-tie-brace-{index}'
        members = [f'T{index}', f'K{index}-C']
        groups.append({'id': gid, 'member_ids': members, 'kind': 'coordinated_placement', 'name': f'Place prepared tie T{index} and radial brace K{index}-C', 'preparation_step_ids': [sid], 'evidence_receipt': 'braced-frame-ties', 'scope': ties['scope'], 'qualifications': list(QUALIFICATIONS)})
        steps.append({'id': sid, 'member_ids': members, 'required_before_group_id': gid, 'name': f'Prepare tie T{index} and radial brace K{index}-C', 'instruction': 'Raise the unpegged radial brace 100 mm into its tie before moving the pair together.', 'status': 'SCOPED_JOINT_PREPARATION_VERIFIED', 'evidence_receipt': 'local-preparation', 'qualifications': [QUALIFICATIONS[0], 'This local insertion does not determine the staging supports or the locking-peg installation sequence.']})
        earlier.update(members)
    if 'cupola-transport' in document['receipts']:
        cupola = _receipt(document, 'cupola-transport', 'PASS_SCOPED_CUPOLA_FRAME_PLACEMENT')
        ids(cupola.get('fixedActorIds'), prefix | earlier, 'cupola complete frame prefix')
        ids(cupola.get('memberIds'), CUPOLA, 'cupola transported members')
        check_static(cupola.get('internalStaticAudit', {}), CUPOLA)
        check_two_way(cupola.get('releaseProofs'), cupola.get('insertionProofs'), CUPOLA, coordinated=True)
        check_cupola_preparation(local.get('cupolaRing', {}))
        gid, sid = 'cupola-post-and-ring-frame', 'prepare-cupola-post-and-ring-frame'
        members = sorted(CUPOLA)
        groups.append({'id': gid, 'member_ids': members, 'kind': 'coordinated_placement', 'name': 'Place the prepared cupola post and ring frame', 'preparation_step_ids': [sid], 'evidence_receipt': 'cupola-transport', 'scope': cupola['scope'], 'qualifications': list(QUALIFICATIONS)})
        steps.append({'id': sid, 'member_ids': members, 'required_before_group_id': gid, 'name': 'Close the unpegged cupola post and ring joints together', 'instruction': 'The current 24-member ring has checked coordinated opening and closing paths. Individual placement into its open staging arrangement has not been established.', 'status': 'SCOPED_JOINT_PREPARATION_VERIFIED', 'evidence_receipt': 'local-preparation', 'qualifications': ['Individual staging of the open ring, supporting fixtures and lifting restraints remain unresolved.', 'The checked closing motion is not a complete offsite preparation procedure.']})
    return {'coordinated_groups': groups, 'preparation_steps': steps, 'perimeter_braces_verified': True, 'tie_order': list(TIE_ORDER), 'fixed_frame_ids': sorted(fixed), 'scope': document['scope'], 'qualifications': list(QUALIFICATIONS), 'source_payload_sha256': document['source_payload_sha256'], 'accepted_placement_count': 16 + 8 + 1 + len(groups), 'receipt_summaries': [{'id': key, 'source_file': row['source_file'], 'source_file_sha256': row['source_file_sha256'], 'content_sha256': row['content_sha256'], 'status': row['report']['status'], 'scope': row['report'].get('scope', '')} for key, row in document['receipts'].items()]}


def load_evidence(path=ROOT / EVIDENCE_PATH, **kwargs):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        document = json.load(stream)
    validate_evidence(document, **kwargs)
    return document


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', required=True, type=Path)
    parser.add_argument('--perimeter', required=True, type=Path)
    parser.add_argument('--ties', required=True, type=Path)
    parser.add_argument('--preparation', required=True, type=Path)
    parser.add_argument('--frame', required=True, type=Path)
    parser.add_argument('--cupola', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / EVIDENCE_PATH)
    args = parser.parse_args()
    payload_bytes = args.payload.read_bytes()
    payload = json.loads(payload_bytes)
    document = {'schema': SCHEMA, 'source_payload_sha256': hashlib.sha256(payload_bytes).hexdigest(), 'part_records_sha256': part_fingerprint(payload['parts']), 'sources': {}, 'motionVerified': False, 'wholeBuildingReady': False, 'scope': 'Current scoped unpegged erection geometry only. Source-bound bidirectional receipts determine candidate component grouping and order; they do not establish staging, lifting, support, pegging, fixture removal or full construction.', 'receipts': {}}
    paths = {'perimeter': args.perimeter, 'braced-frame-ties': args.ties, 'local-preparation': args.preparation, 'progressive-frame': args.frame}
    if args.cupola:
        paths['cupola-transport'] = args.cupola
    for key, path in paths.items():
        raw = path.read_bytes()
        report = json.loads(raw)
        for name, sha in report.get('sources', {}).items():
            require(name not in document['sources'] or document['sources'][name] == sha, 'Conflicting receipt source: ' + name)
            document['sources'][name] = sha
        document['receipts'][key] = {'source_file': path.name, 'source_file_sha256': hashlib.sha256(raw).hexdigest(), 'content_sha256': digest(report), 'report': report}
    candidate_sha = document['receipts']['local-preparation']['report'].get('cupolaRing', {}).get('candidateVectorSourceSha256')
    if candidate_sha:
        document['sources']['docs/cupola-foot-prototype.json'] = candidate_sha
    result = validate_evidence(document, parts=payload['parts'], sources=payload['sources'], payload_sha256=hashlib.sha256(payload_bytes).hexdigest())
    args.output.write_bytes(gzip.compress(json.dumps(document, separators=(',', ':')).encode(), mtime=0))
    print(json.dumps({'status': 'PASS_SCOPED_EVIDENCE_VALIDATION', 'coordinated_groups': len(result['coordinated_groups']), 'preparation_steps': len(result['preparation_steps']), 'accepted_placement_count': result['accepted_placement_count'], 'sources': len(document['sources']), 'bytes': args.output.stat().st_size}))


if __name__ == '__main__':
    main()
# TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
