# TIMESTAMP START 2026-11-10T16:45:53+00:00 | REVISION R000010
"""Audit the published review geometry without upgrading its construction status.

The same occupied solids, receiver policy and collision tolerance as the frozen
route checker are used. This report is diagnostic, not a route certificate.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import time
from current_physical_scene import ROOT, KERNEL_SOURCES, assert_current_sources, payload
from plan_architectural_disassembly import scene_from_payload, audit_initial_scene


def audit(output, checkpoints):
    checkpoints.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    raw = payload('top-entry', ROOT / 'src/review-architectural-solids.json', allow_staging=True)
    assert_current_sources(KERNEL_SOURCES)
    scene = scene_from_payload('top-entry', raw, {**raw['sources'], **KERNEL_SOURCES})
    print('Checking', len(scene.parts), 'occupied solids', flush=True)
    contacts = audit_initial_scene(scene)
    assert_current_sources(scene.sources)
    (checkpoints / 'assembled-contacts.json').write_text(json.dumps(contacts))
    schedule_path = ROOT / 'src/assembly-step-schedule.json.gz'
    schedule = json.loads(gzip.decompress(schedule_path.read_bytes()))
    assert_current_sources(schedule['sources'])
    assert set(schedule['physical_ids']) == set(scene.parts), 'Schedule and physical audit inventories differ'
    collisions = contacts['collisions']
    families = Counter(tuple(sorted(('-'.join(p['a'].split('-')[:2]), '-'.join(p['b'].split('-')[:2])))) for p in collisions)
    result = {
        'schema': 'octagon-building-audit-1',
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'status': 'BLOCKED' if collisions or schedule['blocked_piece_ids'] else 'REQUIRES_ROUTE_AND_CAPACITY_VERIFICATION',
        'motionVerified': False, 'structuralCapacityVerified': False,
        'scope': 'Current saved top-entry review design. Other variants and changed dimensions require separate audits. Visual playback is an illustration, not a construction or demolition procedure.',
        'site_inputs': {'county': 'Accomack County', 'slope_percent': [0, 2], 'source': 'Owner confirmation, 2026-11-10', 'timber_species': None, 'timber_grade': None},
        'projection': {k: v for k, v in raw['projection'].items() if k != 'architectureSource'},
        'sources': {**scene.sources, 'src/assembly-step-schedule.json.gz': hashlib.sha256(schedule_path.read_bytes()).hexdigest(), 'scripts/audit_current_building.py': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        'assembled_contacts': {**{k: v for k, v in contacts.items() if k not in ['collisions', 'intentional_fastener_contacts']},
            'collision_pair_count': len(collisions), 'intentional_fastener_contact_count': len(contacts['intentional_fastener_contacts']),
            'largest_interferences': sorted(collisions, key=lambda p: p['overlap_m3'], reverse=True)[:30],
            'families': [{'families': pair, 'pair_count': count} for pair, count in families.most_common()], 'collisions': collisions},
        'fastener_axes': raw['fastenerAxisAudit'],
        'installation_dependencies': {'status': schedule['status'], 'summary': schedule['summary'], 'unresolved_references': schedule['unresolved_references'], 'blockers': schedule['blocker_summaries'], 'temporary_lifetimes': schedule['temporary_lifetimes']},
        'unresolved_work': [
            'Resolve roof membrane, cedar, flashing and cupola termination thicknesses and laps using real cut pieces; do not erase intersections with display filters.',
            'Detail the porch threshold and west floor air-barrier return so the riser, backer and membrane occupy separate volumes.',
            'Provide the ten missing ventilation mat actors and fifteen main-window receiving bucks referenced by the installation schedule.',
            'Verify all insertion and withdrawal segments against remaining and parked solids, then independently replay the complete route and final separation.',
            'Resolve temporary fixture support and removal, coordinated lifts, material application and concrete curing stages.',
            'Check intended bearing contacts and clearances after the geometry is corrected; a blanket no-gap assertion is not established by an overlap test.',
            'Determine site loads, timber species/grade/moisture, joint capacities, anchorage and soil/foundation design; slope alone does not establish capacity.'
        ],
        'limits': ['Fastener-axis PASS does not establish purchase, capacity or withdrawal access.', 'No whole-building no-gap, stability or secure-joinery claim is made.', 'The existing posts-and-rails proof is scoped and cannot override whole-building blockers.'],
        'elapsed_seconds': time.monotonic() - started,
        '_change_history': {'revision': 'R000010', 'timestamp': '2026-11-10T16:45:53+00:00', 'ledger_origin': 'Cloud; authoritative Mac ledger not updated'}
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'physical_parts': len(scene.parts), 'collision_pairs': len(collisions), 'missing_receivers_or_materials': schedule['summary']['missing_reference_ids']}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--checkpoints', type=Path, required=True)
    args = parser.parse_args()
    audit(args.output, args.checkpoints)
# TIMESTAMP END 2026-11-10T16:45:53+00:00 | REVISION R000010
