# TIMESTAMP START 2026-11-09T08:49:42-05:00 | REVISION R000001
"""Repair only exact identities whose replacement or retirement is source-proved.

These edits never change geometry, poses, products or contact policy. Retired
fasteners are removed only from their two obsolete anchor indices. Continuous
side-sill identities replace their former display segments in causal references.
"""
from pathlib import Path
import copy
import gzip
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
STAIRS = ROOT / 'scripts/fixtures/wood-stair-inputs.json.gz'
RETIRED_ANCHOR_INDICES = {
    'ENV-W-FRAME-STUD-03-SEG0': 'FAST-ENV-W-STUD-03-0-06',
    'ENV-W-FRAME-STUD-14-SEG0': 'FAST-ENV-W-STUD-14-0-06',
}
REFERENCE_LIST_FIELDS = (
    'receiverIds', 'withdrawalReceiverIds', 'assemblyPrerequisiteWoodIds',
    'assemblyPrerequisiteMaterialIds', 'floorEarlierReceiverIds',
    'requiresAbsentForAxialInsertion', 'removalPrerequisites',
    'withdrawalObstacleCandidateIds', 'joint_members',
)
REFERENCE_SCALAR_FIELDS = ('parentId', 'parent_id', 'primaryReceiverId', 'donor', 'receiver')


def source_bindings():
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (Path(__file__), STAIRS)}


def build_repairs(wall_inventory, stairs=None):
    """Require the already-verified wall inventory and frozen sill union proof."""
    assert wall_inventory['status'] == 'SOURCE_BOUND_RETAINED_AND_RETIRED_IDS_MATCH', 'Unverified wall anchor retirement'
    assert set(wall_inventory['retiredIds']) == set(RETIRED_ANCHOR_INDICES.values()), 'Unexpected wall anchor retirement'
    assert wall_inventory['originalCount'] - wall_inventory['retainedCount'] == 2, 'Unexpected wall inventory difference'
    if stairs is None:
        fixture = json.loads(gzip.decompress(STAIRS.read_bytes()))
        assert fixture['schema'] == 'source-bound-real-wood-stairs-1', 'Unknown wood stair source'
        row = fixture['files']['stairs']
        assert hashlib.sha256(row['content'].encode()).hexdigest() == row['content_sha256'], 'Wood stair source changed'
        stairs = json.loads(row['content'])
    removed = set(stairs['removedSourceIds'])
    current = {part['id']: part for part in stairs['parts']}
    aliases, proofs = {}, []
    for row in stairs['continuousSideSillProofs']:
        target = row['id']
        assert target in current and target not in removed, 'Continuous side sill is not a current source part'
        assert row['rawConnectedComponents'] == 1 and row['unionDifferenceIn3'] == 0, 'Side sill replacement is not a proved identical union'
        assert len(row['replaces']) == 2 and set(row['replaces']) <= removed, 'Side sill retirement is not source-declared'
        assert set(current[target]['replacesSourceIds']) == set(row['replaces']), 'Side sill replacement metadata disagrees'
        for old in row['replaces']:
            assert old not in aliases and old not in current, 'Ambiguous or still-current side sill identity'
            aliases[old] = target
        proofs.append({key: copy.deepcopy(row[key]) for key in ('id', 'replaces', 'rawConnectedComponents', 'unionDifferenceIn3')})
    assert set(aliases) == {f'MUD-SILL-{side}-{end}' for side in 'LR' for end in ('BACK', 'FRONT')}, 'Unexpected side sill replacement scope'
    return {
        'status': 'EXACT_SOURCE_REFERENCE_REPAIRS',
        'referenceAliases': dict(sorted(aliases.items())),
        'retiredAnchorIndices': dict(RETIRED_ANCHOR_INDICES),
        'sillUnionProofs': proofs,
        'wallInventoryReceipt': copy.deepcopy(wall_inventory),
        'sources': source_bindings(),
        'scope': 'Four retired sill-segment references map to their source-proved continuous physical sills; only the two obsolete dedicated-anchor indices are removed. No other absent reference is ignored.',
    }


def repair_part(part, repairs, applied=None):
    """Return a copy only when a source-proved causal identity needs repair."""
    aliases = repairs['referenceAliases']
    changes = {}
    for field in REFERENCE_LIST_FIELDS:
        if field in part:
            before = part[field]
            assert isinstance(before, list), ('Invalid physical reference list', part['id'], field)
            after = list(dict.fromkeys(aliases.get(value, value) for value in before))
            if after != before:
                changes[field] = after
    for field in REFERENCE_SCALAR_FIELDS:
        if part.get(field) in aliases:
            changes[field] = aliases[part[field]]
    retired = repairs['retiredAnchorIndices'].get(part['id'])
    if retired and retired in part.get('dedicatedAnchorIds', []):
        changes['dedicatedAnchorIds'] = [value for value in part['dedicatedAnchorIds'] if value != retired]
    if not changes:
        return part
    if applied is not None:
        applied.append({'id': part['id'], 'fields': {key: {'before': copy.deepcopy(part[key]), 'after': copy.deepcopy(value)} for key, value in changes.items()}})
    return {**part, **changes}
# TIMESTAMP END 2026-11-09T08:49:42-05:00 | REVISION R000001
