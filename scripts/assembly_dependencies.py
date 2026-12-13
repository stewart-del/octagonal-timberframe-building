# TIMESTAMP START 2026-11-09T08:32:09-05:00 | REVISION R000001
"""Determine installation dependencies from the exact current physical scene.

This is an ordering document, never a motion or construction certificate. Source
contact lists are not generally installation prerequisites: later covers and
nearby wood occur in those lists. Explicit causal fields take precedence.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
import hashlib
import heapq
import json
from pathlib import Path
import re

SCHEMA = 'octagon-assembly-dependencies-1'
ROOT = Path(__file__).resolve().parents[1]
# TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
STAMP = '2026-11-09T09:26:49-05:00'
# TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
HIERARCHY_SOURCES = ('scripts/plan_construction_order.py', 'tests/test_construction_order.py')
REFERENCE_ANCHORS = {'PIER-C', 'PIER-C-BELOW', 'FLOOR-CENTRAL-HUB'}
PHASES = [
    'Concrete foundations', 'Floor bearing and anchors', 'Floor beams',
    'Floor joists and blocking', 'Structural floor panels', 'Main posts',
    'Eight-L erection fixture', 'Main timber framing', 'Cupola framing',
    'Porch cast pan', 'Porch roof structure', 'Main roof backing',
    'Main roof sheathing', 'Main and porch roof sheathing',
    'Porch roof sheathing', 'Cupola ceiling', 'Cupola roof and flashing',
    'Cupola roof', 'Main roof ice and water shield',
    'Porch roof ice and water shield', 'Porch roof flashing', 'Main roof ventilation mats',
    'Porch roof ventilation mats', 'Main roof',
    'Porch roof', 'Main and porch roofing', 'Main wall framing',
    'Floor air-barrier return backers and plywood',
    'Floor air-barrier return attachments', 'Main wall sheathing',
    'Main wall roof-edge closures after porch', 'Cupola eave closures',
    'Porch eave closures after porch roof', 'Floor air-barrier tape and steel-head boots',
    'Main siding', 'Main windows after siding', 'Cupola windows',
    'Finish floor cork underlayment', 'Finish flooring',
    'Bookshelf feet after floor air tapes', 'Bookshelves',
    'Porch wood stairs and landing', 'Porch drainage after cure',
    'Porch furnishings after main walls', 'Porch furnishings', 'Porch framing',
]
PHASE_PRIORITY = {name: index for index, name in enumerate(PHASES)}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def natural(value):
    return tuple((1, int(p)) if p.isdigit() else (0, p) for p in re.split(r'(\d+)', str(value)))


def phase_for(part, lookup):
    """Use source phases, then exact existing member families as display order."""
    pid = part['id']
    if re.fullmatch(r'PIER-(?:C|(?:MID-)?\d+)(?:-BELOW)?', pid) or re.fullmatch(r'MUD-SUPPORT-[LR]-(?:FRONT|BACK)(?:-BELOW)?', pid):
        return 'Concrete foundations'
    parent = part.get('parentId') or part.get('parent_id') or ''
    if part.get('is_fastener') and parent.startswith('CedarBreather-'):
        return 'Porch roof ventilation mats' if parent.startswith('CedarBreather-PORCH') else 'Main roof ventilation mats'
    source = part.get('constructionPhase')
    if source:
        return 'Main wall framing' if source == 'main wall framing' else source
    if pid == 'FLOOR-CENTRAL-HUB' or pid.startswith(('FLOOR-STAND-', 'POST-BEARING-', 'FLOOR-PIER-')):
        return 'Floor bearing and anchors'
    if pid.startswith('FLOOR-BEAM-'):
        return 'Floor beams'
    if pid.startswith(('FLOOR-JOIST-', 'FLOOR-BLOCKING-', 'FLOOR-RIM-', 'FLOOR-NOTCH-', 'FLOOR-TRIMMER-', 'FLOOR-EDGE-LEDGER-')):
        return 'Floor joists and blocking'
    if pid.startswith('FLOOR-SUBFLOOR-'):
        return 'Structural floor panels'
    if re.fullmatch(r'P[0-7]', pid):
        return 'Main posts'
    if pid == 'M-TMP':
        return 'Eight-L erection fixture'
    if part.get('group') in {'eave_ring', 'radial_ties', 'radial_rafters', 'braces', 'secondary_approx', 'joinery_pegs', 'construction_fasteners'}:
        return 'Main timber framing'
    if part.get('group') in {'cupola_posts', 'cupola_bands', 'cupola_rafters', 'cupola_ceiling'}:
        return 'Cupola framing'
    if part.get('group') in {'schematic_walls', 'wall_locking_pegs', 'wall_joinery_pegs'}:
        return 'Main wall framing'
    if part.get('group') == 'bookshelf_furniture':
        return 'Bookshelves'
    if part.get('displayRole') == 'floorFinish' or pid.startswith('FLOOR-BOARD-'):
        return 'Finish flooring'
    if part.get('group') == 'mudroom':
        return 'Porch framing'
    if part.get('is_fastener'):
        parent = lookup.get(part.get('parentId') or part.get('parent_id'))
        if parent is not None and not parent.get('is_fastener'):
            return phase_for(parent, lookup)
    return 'Unclassified source component'


def _course_key(part):
    """Recognize existing siding IDs when their legacy source lacks wallFace."""
    if part.get('is_fastener'):
        return None
    if part.get('envelopeRole') == 'lap_siding_board' or part.get('installationLayer') == 'siding' or part.get('wallRole') == 'siding' or part.get('sidingCourse') is not None:
        face = part.get('wallFace') or part.get('face')
        match = re.fullmatch(r'LAP-([A-Z]+)-(\d+)-\d+(?:-.*)?', part['id'])
        if not face and match:
            face = match[1]
        course = part.get('sidingCourse', part.get('courseIndex', part.get('course')))
        if isinstance(face, str) and isinstance(course, int) and not isinstance(course, bool):
            return ('siding:' + face, course)
        return ('invalid-siding', None)
    if part.get('kind') in {'field_shingle', 'cap_leaf'}:
        roof, course = part.get('roof'), part.get('course')
        if isinstance(roof, str) and isinstance(course, int) and not isinstance(course, bool):
            return ('cedar:' + roof, course)
    return None


def progressive_bays(physical):
    """Derive the open perimeter-girt path from actual peg joint identities.

    This selects a construction candidate, not a whole-scene movement proof.
    It fails closed when the current double-ended girt graph is not one path.
    """
    ends = defaultdict(set)
    for part in physical.values():
        donor, receiver = part.get('donor'), part.get('receiver')
        if part.get('is_fastener') and donor in physical and re.fullmatch(r'SCHEM-[A-Z]+-rail\d+-\d+', donor) and isinstance(receiver, str) and re.fullmatch(r'P[0-7]', receiver):
            ends[donor].add(receiver)
    girts = {pid: pair for pid, pair in ends.items() if len(pair) == 2}
    if not girts:
        return {'status': 'NO_DOUBLE_ENDED_GIRT_SOURCE', 'bays': [], 'girt_ids': []}
    adjacency, by_pair = defaultdict(set), defaultdict(list)
    for pid, pair in girts.items():
        a, b = sorted(pair, key=natural)
        adjacency[a].add(b)
        adjacency[b].add(a)
        by_pair[frozenset(pair)].append(pid)
    endpoints = sorted([pid for pid, neighbors in adjacency.items() if len(neighbors) == 1], key=natural)
    if len(endpoints) != 2 or any(len(neighbors) > 2 for neighbors in adjacency.values()):
        return {'status': 'UNRESOLVED_GIRT_TOPOLOGY', 'bays': [], 'girt_ids': sorted(girts, key=natural)}
    previous, current, visited, bays = None, endpoints[0], set(), []
    while current not in visited:
        visited.add(current)
        next_posts = adjacency[current] - {previous}
        if not next_posts:
            break
        following = next(iter(next_posts))
        bays.append({'first_post': current, 'girt_ids': sorted(by_pair[frozenset((current, following))], key=natural), 'closing_post': following})
        previous, current = current, following
    if visited != set(adjacency):
        return {'status': 'UNRESOLVED_GIRT_TOPOLOGY', 'bays': [], 'girt_ids': sorted(girts, key=natural)}
    return {'status': 'SOURCE_TOPOLOGY_CANDIDATE', 'bays': bays, 'girt_ids': sorted(girts, key=natural), 'scope': 'Place one post, insert its bay girts, then close their opposite sockets with the next post. Current joint IDs establish the path; continuous full-building motion and temporary support remain separate checks.'}


# TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
def build_schedule(parts, *, sources=None, projection=None, excluded=None, blocked_ids=(), erection_evidence=None):
# TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    """Return source-bound order, or explicit unknowns/cycles without filling gaps.

    Compact prerequisite groups are logical barriers, never physical actors.
    Consumers must honor both prerequisites_by_piece and the group mappings.
    """
    records = list(parts.values()) if isinstance(parts, dict) else list(parts)
    ids = [part['id'] for part in records]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate physical component IDs')
    all_parts = {part['id']: part for part in records}
    aliases = {}
    physical = {}
    for part in records:
        parent = part.get('referenceAssemblyId') or part.get('unitId')
        if part.get('windowReference'):
            if parent not in all_parts or not all_parts[parent].get('isPurchasedAssemblyProxy'):
                raise ValueError('Window appearance reference lacks physical purchased unit: ' + part['id'])
            aliases[part['id']] = parent
        else:
            physical[part['id']] = part
    for row in excluded or []:
        if row.get('physicalParentId'):
            if row['physicalParentId'] not in physical:
                raise ValueError('Excluded appearance reference lacks current physical owner')
            aliases[row['id']] = row['physicalParentId']
    physical_ids = sorted(physical, key=natural)
    physical = {pid: physical[pid] for pid in physical_ids}
    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    verified_erection = None
    if erection_evidence is not None:
        from assembly_erection_evidence import validate_evidence
        verified_erection = validate_evidence(erection_evidence, parts=physical, sources=sources)
    coordinated_groups = verified_erection['coordinated_groups'] if verified_erection else []
    preparation_steps = verified_erection['preparation_steps'] if verified_erection else []
    coordinated_by_id = {row['id']: row for row in coordinated_groups}
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    phase = {pid: phase_for(physical[pid], physical) for pid in physical_ids}
    prerequisites = {pid: set() for pid in physical_ids}
    edge_reasons = defaultdict(set)
    issues = []
    missing = set()
    direct_blocked = set(blocked_ids)
    unknown_blockers = direct_blocked - physical.keys()
    if unknown_blockers:
        raise ValueError('Unknown externally blocked component IDs: ' + ', '.join(sorted(unknown_blockers)))

    def values(part, key):
        value = part.get(key, [])
        if value is None:
            return []
        if not isinstance(value, (tuple, list)) or any(not isinstance(x, str) for x in value):
            issues.append({'kind': 'invalid_metadata', 'member_ids': [part['id']], 'source_field': key, 'reason': 'Expected a list of current physical component IDs'})
            direct_blocked.add(part['id'])
            return []
        return value

    def edge(before, after, reason, *, self_is_error=False):
        before, after = aliases.get(before, before), aliases.get(after, after)
        if before == after:
            if self_is_error:
                issues.append({'kind': 'self_dependency', 'member_ids': [after], 'reason': reason})
                direct_blocked.add(after)
            return
        if before not in physical or after not in physical:
            absent = before if before not in physical else after
            owner = after if after in physical else before
            key = (absent, owner, reason)
            if key not in missing:
                missing.add(key)
                issues.append({'kind': 'missing_reference', 'member_ids': [owner], 'missing_id': absent, 'reason': reason})
            if owner in physical:
                direct_blocked.add(owner)
            return
        prerequisites[after].add(before)
        edge_reasons[(before, after)].add(reason)

    fasteners_by_parent = defaultdict(set)
    mat_parents = {str(part.get('parentId'))[len('CedarBreather-'):]: part['parentId'] for part in physical.values() if part.get('is_fastener') and str(part.get('parentId', '')).startswith('CedarBreather-')}
    for pid in physical_ids:
        part = physical[pid]
        if part.get('support_kind') == 'mat_envelope' and part.get('roof') in mat_parents:
            edge(mat_parents[part['roof']], pid, 'Source field shingle mat_envelope support and same-roof mat fastener parent')
        for field in ('assemblyPrerequisiteWoodIds', 'assemblyPrerequisiteMaterialIds', 'floorEarlierReceiverIds'):
            for before in values(part, field):
                edge(before, pid, 'Source ' + field, self_is_error=True)
        if part.get('is_fastener'):
            parent = part.get('parentId') or part.get('parent_id')
            if parent and parent != pid:
                edge(parent, pid, 'Fastener follows its source parent')
                fasteners_by_parent[parent].add(pid)
            explicit = 'assemblyPrerequisiteWoodIds' in part or 'assemblyPrerequisiteMaterialIds' in part
            # A causal receiver list already distinguishes earlier substrate from
            # later layers; a broad contact list must not override that distinction.
            if not explicit:
                field = 'withdrawalReceiverIds' if 'withdrawalReceiverIds' in part else 'receiverIds'
                for before in values(part, field):
                    edge(before, pid, 'Source fastener ' + field)
            for before in values(part, 'joint_members'):
                edge(before, pid, 'Peg follows both actual joint members')
            for field in ('primaryReceiverId', 'donor', 'receiver'):
                if isinstance(part.get(field), str):
                    edge(part[field], pid, 'Source fastener ' + field)
            for field in ('donor', 'receiver'):
                member = part.get('peg_geometry', {}).get(field)
                if isinstance(member, str):
                    edge(member, pid, 'Source peg_geometry.' + field)
            if not prerequisites[pid]:
                issues.append({'kind': 'fastener_receivers_missing', 'member_ids': [pid], 'reason': 'No current receiving part is declared for this fastener'})
                direct_blocked.add(pid)
        for field in ('removalPrerequisites', 'requiresAbsentForAxialInsertion'):
            for later in values(part, field):
                edge(pid, later, 'Reverse source ' + field, self_is_error=True)
        if not part.get('is_fastener'):
            for field in ('fastenerIds', 'nail_ids', 'lockingPegIds', 'fastenerBoreIds', 'dedicatedAnchorIds', 'incomingReceivingWoodFastenerIds'):
                for later in values(part, field):
                    fastener = physical.get(later)
                    if fastener is None:
                        edge(pid, later, 'Receiving piece references missing source ' + field)
                        continue
                    causal = set(fastener.get('assemblyPrerequisiteWoodIds') or []) | set(fastener.get('assemblyPrerequisiteMaterialIds') or [])
                    if not causal:
                        causal.update(fastener.get('withdrawalReceiverIds', fastener.get('receiverIds', [])))
                    causal.update(x for x in (fastener.get('parentId'), fastener.get('parent_id')) if x)
                    # Broad bore/contact indices include later covers. Only the
                    # fastener's current causal metadata establishes receiving order.
                    if field in {'nail_ids', 'lockingPegIds'} or pid in causal:
                        edge(pid, later, 'Receiving piece precedes source ' + field)

    posts = [pid for pid in physical_ids if re.fullmatch(r'P[0-7]', pid)]
    bay_candidate = progressive_bays(physical)
    early_girts = set(bay_candidate['girt_ids'])
    if bay_candidate['status'] == 'UNRESOLVED_GIRT_TOPOLOGY':
        direct_blocked.update(early_girts)
        issues.append({'kind': 'girt_erection_topology_unresolved', 'member_ids': sorted(early_girts, key=natural), 'reason': 'Current double-ended girt joints do not form the source-confirmed open perimeter path; no sequential post/bay order is assigned'})
    for bay in bay_candidate['bays']:
        for pid in bay['girt_ids']:
            edge(bay['first_post'], pid, 'Progressive bay candidate: insert each girt into the standing first post')
            edge(pid, bay['closing_post'], 'Progressive bay candidate: install opposite post after its bay girts')
            for fastener in physical.values():
                if fastener.get('is_fastener') and fastener.get('donor') == pid and fastener.get('receiver') in (bay['first_post'], bay['closing_post']):
                    for post in (bay['first_post'], bay['closing_post']):
                        edge(post, fastener['id'], 'Seat the complete source-defined two-post girt bay before installing either locking peg')
    for pid, part in physical.items():
        if part.get('displayRole') == 'wallStructure' and not part.get('is_fastener') and pid not in early_girts:
            for post in posts:
                edge(post, pid, 'Candidate hierarchy: standing perimeter posts before remaining individual wall infill')
        if 'M-TMP' in physical and re.fullmatch(r'[CTR][0-7]', pid):
            edge('M-TMP', pid, 'Source construction hierarchy: eight-L fixture present before ties, cupola and independent hips')

    unresolved_subassemblies = []

    def unresolved_subassembly(name, members, reason):
        members = sorted(set(members) & physical.keys(), key=natural)
        if not members:
            return
        direct_blocked.update(members)
        row = {'id': name, 'member_ids': members, 'status': 'INTERNAL_INSTALLATION_ORDER_UNRESOLVED', 'reason': reason}
        unresolved_subassemblies.append(row)
        issues.append({'kind': 'subassembly_order_unresolved', **row})

    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    # Only fresh, bidirectional current receipts can replace these gates. Local
    # preparation remains distinct from the final coordinated placement event.
    for index in range(8):
        tie, brace = f'T{index}', f'K{index}-C'
        if tie in physical and brace in physical and f'tie-brace-{index}' not in coordinated_by_id:
            unresolved_subassembly(f'tie-brace-{index}', [tie, brace], 'The source route carries this tie and its radial knee brace together. Current coupled transport, final engagement and support steps are unresolved; an isolated offsite joint check does not determine that final placement.')
    cupola = [pid for pid in physical if re.fullmatch(r'C[0-7]|L[0-7]-[SH]', pid)]
    if any(pid.startswith('L') for pid in cupola) and any(pid.startswith('C') for pid in cupola) and 'cupola-post-and-ring-frame' not in coordinated_by_id:
        unresolved_subassembly('cupola-post-and-ring-frame', cupola, 'The source route raises the C/L frame as a coordinated preassembly. Current transport, post-foot engagement and temporary support steps remain unresolved; isolated ring opening/closing does not determine final placement.')
    perimeter_braces = [pid for pid in physical if re.fullmatch(r'K[0-7]-[AB]', pid)]
    if not verified_erection or not verified_erection['perimeter_braces_verified']:
        unresolved_subassembly('perimeter-knee-braces', perimeter_braces, 'The earlier route used carried post/brace groups. Current individual brace placement after progressive bay erection is unresolved; no arbitrary internal order is assigned.')
    else:
        receiving_beams = defaultdict(set)
        for part in physical.values():
            if part.get('is_fastener'):
                joint = set(part.get('joint_members') or [])
                for brace in joint.intersection(perimeter_braces):
                    receiving_beams[brace].update(pid for pid in joint if re.fullmatch(r'B[0-7]', pid))
        for brace in perimeter_braces:
            if len(receiving_beams[brace]) != 1:
                unresolved_subassembly('receiving-beam-for-' + brace, [brace], 'Current source joint metadata must identify the one perimeter beam receiving this brace before its checked seating order can be used.')
            for beam in receiving_beams[brace]:
                edge(brace, beam, 'Current source joint_members and bidirectional brace-before-beam erection receipt')
        previous = []
        for index in verified_erection['tie_order']:
            members = coordinated_by_id[f'tie-brace-{index}']['member_ids']
            for before in previous:
                for after in members:
                    edge(before, after, 'Current paired placement receipt retains every earlier pair in the checked order')
            previous = members
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002

    # A continuous concrete column is one operation with two display regions.
    groups = []
    owner = {pid: pid for pid in physical_ids}
    for below in physical_ids:
        above = below[:-6] if below.endswith('-BELOW') else ''
        if above in physical and (above.startswith('PIER-') or above.startswith('MUD-SUPPORT-')):
            if not all('concrete' in str(physical[x].get('material', '')).lower() for x in (above, below)):
                issues.append({'kind': 'continuous_column_material', 'member_ids': [above, below], 'reason': 'Named continuous column regions do not both declare concrete'})
                direct_blocked.update((above, below))
                continue
            owner[below] = above
            groups.append({'id': above, 'member_ids': [above, below], 'reason': 'One continuous concrete column; above- and below-ground display regions move together'})
    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    coordinated_by_owner = {}
    for row in coordinated_groups:
        members = row['member_ids']
        if not set(members) <= physical.keys() or any(owner[pid] != pid for pid in members):
            raise ValueError('Coordinated placement has missing or already grouped members: ' + row['id'])
        unit = min(members, key=natural)
        for pid in members:
            owner[pid] = unit
        coordinated_by_owner[unit] = row
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    units = defaultdict(list)
    for pid in physical_ids:
        units[owner[pid]].append(pid)

    # Course barriers include the lower boards' own nails before the next course.
    prerequisite_groups, group_by_piece = {}, defaultdict(set)

    def barrier(name, before_ids, after_ids):
        before, after = set(before_ids), set(after_ids)
        if not before or not after:
            return
        if before & after:
            raise ValueError('An assembly phase barrier includes its own consumer: ' + name)
        prerequisite_groups[name] = sorted(before, key=natural)
        for pid in after:
            group_by_piece[pid].add(name)

    # These are source construction phase constraints, not collision paths.
    # Compact barriers keep broad phase requirements linear in component count.
    foundations = [pid for pid in physical_ids if re.fullmatch(r'PIER-(?:C|(?:MID-)?\d+)(?:-BELOW)?', pid)]
    beams = [pid for pid in physical_ids if re.fullmatch(r'FLOOR-BEAM-\d+', pid)]
    floor_frame = [pid for pid in physical_ids if pid.startswith(('FLOOR-JOIST-', 'FLOOR-BLOCKING-', 'FLOOR-RIM-', 'FLOOR-NOTCH-', 'FLOOR-TRIMMER-', 'FLOOR-EDGE-LEDGER-')) and not physical[pid].get('is_fastener')]
    floor_fixings = [pid for pid in physical_ids if physical[pid].get('is_fastener') and (physical[pid].get('parentId') in floor_frame)]
    deck = [pid for pid in physical_ids if pid.startswith('FLOOR-SUBFLOOR-')]
    barrier('foundations-before-floor-beams', foundations, beams)
    barrier('floor-beams-before-joists', beams, [pid for pid in floor_frame if pid.startswith('FLOOR-JOIST-')])
    barrier('floor-framing-before-structural-deck', floor_frame + floor_fixings, deck)
    barrier('structural-deck-before-main-posts', deck, posts)
    for pid in posts:
        cap = f'POST-BEARING-STAND-{pid[1:]}-HEAD'
        if cap in physical:
            edge(cap, pid, 'Post seats on its current steel bearing cap')
    main_frame = [pid for pid, part in physical.items() if not part.get('is_fastener') and part.get('group') in {'eave_ring', 'radial_ties', 'radial_rafters', 'braces', 'secondary_approx'}]
    barrier('main-posts-before-main-framing', posts, main_frame)
    beams_main = [pid for pid in physical if re.fullmatch(r'B[0-7]', pid)]
    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    if verified_erection:
        barrier('checked-perimeter-braces-before-individual-beams', perimeter_braces, beams_main)
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    ties = [pid for pid in physical if re.fullmatch(r'T[0-7]|K[0-7]-C', pid)]
    hips = [pid for pid in physical if re.fullmatch(r'R[0-7]', pid)]
    ceilings = [pid for pid in physical if re.fullmatch(r'CC[0-7]', pid)]
    cupola_rafters = [pid for pid in physical if re.fullmatch(r'CR[0-7]', pid)]
    jacks = [pid for pid, part in physical.items() if part.get('group') == 'secondary_approx']
    ceiling_hub = ['CUP-KINGPOST'] if 'CUP-KINGPOST' in physical else []
    current_ceiling = [pid for pid in physical_ids if phase[pid] == 'Cupola ceiling']
    barrier('perimeter-beams-before-eight-l', beams_main, ['M-TMP'] if 'M-TMP' in physical else [])
    barrier('eight-l-before-tie-braces', ['M-TMP'] if 'M-TMP' in physical else [], ties)
    barrier('ties-before-cupola-frame', ties, cupola)
    barrier('cupola-frame-before-independent-hips', cupola, hips)
    barrier('hips-before-secondary-roof', hips, ceilings + cupola_rafters + jacks + ceiling_hub + current_ceiling)
    barrier('ceiling-members-before-current-ceiling-wood', ceilings, current_ceiling)
    barrier('cupola-ceiling-members-before-cupola-rafters', ceilings, cupola_rafters)
    barrier('cupola-rafters-before-main-jacks', cupola_rafters, jacks)
    roof_support = [pid for pid, part in physical.items() if not part.get('is_fastener') and phase[pid] in {'Main roof backing', 'Main roof sheathing', 'Cupola roof', 'Cupola roof and flashing'}]
    barrier('secondary-roof-before-covering-supports', ceilings + cupola_rafters + jacks, roof_support)
    main_deck = [pid for pid in physical_ids if phase[pid] in {'Main roof sheathing', 'Main roof backing'}]
    main_deck = sorted(set(main_deck).union(*(fasteners_by_parent[pid] for pid in main_deck)), key=natural)
    main_membranes = [pid for pid in physical_ids if phase[pid] == 'Main roof ice and water shield']
    main_cedar = [pid for pid in physical_ids if phase[pid] in {'Main roof', 'Main and porch roofing'}]
    barrier('main-roof-substrate-before-weather-membranes', main_deck, main_membranes)
    barrier('main-roof-weather-membranes-before-cedar', main_membranes, main_cedar)
    porch_foundations = [pid for pid in physical_ids if re.fullmatch(r'MUD-SUPPORT-[LR]-(?:FRONT|BACK)(?:-BELOW)?', pid)]
    porch_pan = [pid for pid in physical_ids if phase[pid] == 'Porch cast pan' and not physical[pid].get('is_fastener')]
    porch_posts = [pid for pid in physical_ids if re.fullmatch(r'MUD-POST-[LR]-(?:FRONT|BACK)', pid)]
    porch_plates = [pid for pid in physical_ids if pid in {'MUD-PLATE-L', 'MUD-PLATE-R', 'MUD-HEADER-FRONT'}]
    porch_roof_frame = [pid for pid in physical_ids if not physical[pid].get('is_fastener') and pid.startswith(('MUD-RAFTER-', 'MUD-ROOF-'))]
    porch_deck = [pid for pid in physical_ids if pid.startswith(('PORCHL-DECK-', 'PORCHR-DECK-')) and not physical[pid].get('is_fastener')]
    porch_deck_complete = sorted(set(porch_deck).union(*(fasteners_by_parent[pid] for pid in porch_deck)), key=natural)
    porch_membranes = [pid for pid in physical_ids if phase[pid] == 'Porch roof ice and water shield']
    barrier('porch-foundations-before-cast-pan', porch_foundations, porch_pan)
    barrier('porch-foundations-and-pan-before-posts', porch_foundations + porch_pan, porch_posts)
    barrier('porch-posts-before-roof-plates', porch_posts, porch_plates)
    barrier('porch-plates-before-roof-frame', porch_plates, porch_roof_frame)
    barrier('porch-frame-before-roof-deck', porch_roof_frame, porch_deck)
    barrier('porch-deck-and-fixings-before-membranes', porch_deck_complete, porch_membranes)
    barrier('porch-weather-membranes-before-cedar', porch_membranes, [pid for pid in physical_ids if phase[pid] in {'Porch roof', 'Porch roof ventilation mats'}])
    barrier('main-and-porch-decks-before-valley-flashing', main_deck + porch_deck_complete, [pid for pid in physical_ids if phase[pid] == 'Porch roof flashing'])
    cupola_enclosure = [pid for pid in physical_ids if phase[pid] == 'Cupola eave closures']
    barrier('cupola-frame-before-cupola-eave-closures', cupola + cupola_rafters, cupola_enclosure)
    barrier('cupola-frame-and-enclosure-before-windows', cupola + cupola_enclosure, [pid for pid in physical_ids if phase[pid] == 'Cupola windows'])
    later_wall = [pid for pid, part in physical.items() if not part.get('is_fastener') and pid not in early_girts and part.get('displayRole') == 'wallStructure']
    barrier('primary-frame-before-remaining-wall-infill', beams_main + ties + cupola + hips, later_wall)
    siding = [pid for pid in physical_ids if phase[pid] == 'Main siding']
    barrier('primary-frame-before-main-wall-sheathing', beams_main + ties + cupola + hips, [pid for pid in physical_ids if phase[pid] == 'Main wall sheathing'])
    # Display wallStructure includes later window trim. Only source framing
    # members belong before all cladding; later trim retains its causal edges.
    bare_wall = [pid for pid in later_wall if physical[pid].get('group') == 'schematic_walls' or physical[pid].get('envelopeRole') in {'notched_cladding_stud', 'top_or_RO_cladding_receiver'}]
    barrier('main-wall-framing-before-siding', beams_main + ties + cupola + hips + bare_wall, siding)
    # TIMESTAMP START 2026-11-11T19:16:58+00:00 | REVISION R000001
    # Phase priority alone lets a ready wall overtake a roof awaiting supports.
    # Require every roof layer and its fixings before nonstructural enclosure.
    # The progressive-bay girts remain in frame raising, before the roof.
    roof_phases = {
        'Main roof backing', 'Main roof sheathing', 'Main and porch roof sheathing',
        'Porch roof structure', 'Porch roof sheathing', 'Cupola roof and flashing',
        'Cupola roof', 'Main roof ice and water shield',
        'Porch roof ice and water shield', 'Porch roof flashing',
        'Main roof ventilation mats', 'Porch roof ventilation mats',
        'Main roof', 'Porch roof', 'Main and porch roofing',
    }
    all_roof_layers = [pid for pid in physical_ids if phase[pid] in roof_phases]
    all_roof_layers = sorted(set(all_roof_layers).union(
        *(fasteners_by_parent[pid] for pid in all_roof_layers)), key=natural)
    enclosure_phases = {
        'Main wall sheathing', 'Main siding', 'Main windows after siding',
        'Cupola windows', 'Main wall roof-edge closures after porch',
        'Cupola eave closures', 'Porch eave closures after porch roof',
    }
    enclosure = later_wall + [pid for pid in physical_ids if phase[pid] in enclosure_phases]
    barrier('all-roofs-before-wall-enclosure', all_roof_layers, enclosure)
    # TIMESTAMP END 2026-11-11T19:16:58+00:00 | REVISION R000001
    barrier('porch-frame-and-deck-before-main-roof-edge-closures', hips + porch_roof_frame + porch_deck_complete, [pid for pid in physical_ids if phase[pid] == 'Main wall roof-edge closures after porch'])
    barrier('porch-roof-before-porch-eave-closures', porch_roof_frame + porch_deck_complete, [pid for pid in physical_ids if phase[pid] == 'Porch eave closures after porch roof'])
    barrier('main-wall-before-late-porch-furnishings', [pid for pid in physical_ids if phase[pid] == 'Main wall framing'], [pid for pid in physical_ids if phase[pid] == 'Porch furnishings after main walls'])
    barrier('main-siding-before-purchased-main-windows', siding, [pid for pid in physical_ids if phase[pid] == 'Main windows after siding'])
    floor_tapes = [pid for pid in physical_ids if phase[pid] == 'Floor air-barrier tape and steel-head boots']
    barrier('floor-air-tapes-before-bookshelves', floor_tapes, [pid for pid in physical_ids if phase[pid] in {'Bookshelves', 'Bookshelf feet after floor air tapes'}])
    courses = defaultdict(lambda: defaultdict(list))
    for pid in physical_ids:
        key = _course_key(physical[pid])
        if key is None:
            continue
        if key[1] is None:
            issues.append({'kind': 'siding_course_missing', 'member_ids': [pid], 'reason': 'Siding needs a source wall face and integer installation course'})
            direct_blocked.add(pid)
        else:
            courses[key[0]][key[1]].append(pid)
    for surface, rows in sorted(courses.items()):
        previous = None
        for course, boards in sorted(rows.items()):
            if previous is not None:
                name = f'{surface}:course:{previous}'
                lower = rows[previous]
                prerequisite_groups[name] = sorted(set(lower).union(*(fasteners_by_parent[x] for x in lower)), key=natural)
                for board in boards:
                    group_by_piece[board].add(name)
            previous = course
    roof_ids = [pid for pid in physical_ids if physical[pid].get('displayRole') in {'roofCover', 'roofStructure'}]
    finish_ids = [pid for pid in physical_ids if phase[pid] in {'Finish floor cork underlayment', 'Finish flooring'}]
    barrier('cork-underlayment-before-bamboo', [pid for pid in physical_ids if phase[pid] == 'Finish floor cork underlayment'], [pid for pid in physical_ids if phase[pid] == 'Finish flooring'])
    if roof_ids and finish_ids:
        prerequisite_groups['roof-complete-before-bamboo'] = roof_ids
        for pid in finish_ids:
            group_by_piece[pid].add('roof-complete-before-bamboo')

    graph = {unit: set() for unit in units}
    for after, before_ids in prerequisites.items():
        for before in before_ids:
            if owner[after] != owner[before]:
                graph[owner[after]].add(owner[before])
    group_nodes = {}
    for index, (name, members) in enumerate(sorted(prerequisite_groups.items())):
        node = ('group', index)
        group_nodes[name] = node
        graph[node] = {owner[pid] for pid in members}
    for pid, names in group_by_piece.items():
        graph[owner[pid]].update(group_nodes[name] for name in names)
    successors = defaultdict(set)
    for after, before_ids in graph.items():
        for before in before_ids:
            successors[before].add(after)
    blocked_nodes = {owner[pid] for pid in direct_blocked}
    queue = deque(blocked_nodes)
    while queue:
        for next_node in successors[queue.popleft()]:
            if next_node not in blocked_nodes:
                blocked_nodes.add(next_node)
                queue.append(next_node)
    indegree = {node: len(before) for node, before in graph.items()}

    def priority(node):
        if isinstance(node, tuple):
            return (-1, (), node[1])
        return (min(PHASE_PRIORITY.get(phase[p], 1000) for p in units[node]), natural(node), -1)

    ready = [(priority(node), node) for node in graph if not indegree[node] and node not in blocked_nodes]
    heapq.heapify(ready)
    unit_order, seen = [], set()
    while ready:
        _, node = heapq.heappop(ready)
        seen.add(node)
        if isinstance(node, str):
            unit_order.append(node)
        for next_node in successors[node]:
            indegree[next_node] -= 1
            if not indegree[next_node] and next_node not in blocked_nodes:
                heapq.heappush(ready, (priority(next_node), next_node))
    unresolved_nodes = set(graph) - seen
    # Iterative SCC discovery avoids recursion depth limits on 33,000 actors.
    visited, finish = set(), []
    for start in sorted(unresolved_nodes, key=priority):
        if start in visited:
            continue
        stack = [(start, False)]
        while stack:
            node, closing = stack.pop()
            if closing:
                finish.append(node)
            elif node not in visited:
                visited.add(node)
                stack.append((node, True))
                stack.extend((child, False) for child in graph[node] if child in unresolved_nodes and child not in visited)
    assigned, cycles = set(), []
    for start in reversed(finish):
        if start in assigned:
            continue
        component, stack = set(), [start]
        assigned.add(start)
        while stack:
            node = stack.pop()
            component.add(node)
            for child in successors[node]:
                if child in unresolved_nodes and child not in assigned:
                    assigned.add(child)
                    stack.append(child)
        if len(component) > 1 or start in graph[start]:
            members = sorted([p for node in component if isinstance(node, str) for p in units[node]], key=natural)
            cycle_edges = [{'before': a, 'after': b, 'reasons': sorted(reasons)} for (a, b), reasons in edge_reasons.items() if owner[a] in component and owner[b] in component]
            cycles.append({'member_ids': members, 'edges': cycle_edges, 'prerequisite_group_ids': sorted(name for name, node in group_nodes.items() if node in component)})
    cycles.sort(key=lambda row: natural(row['member_ids'][0]) if row['member_ids'] else ())
    def event_kind(unit):
        part = physical[unit]
        material = str(part.get('material', '')).lower()
        return 'fasten' if part.get('is_fastener') else 'cast' if 'concrete' in material else 'apply' if any(word in material for word in ('adhesive', 'tape', 'membrane', 'weld')) else 'place'

    events = []
    for unit in unit_order:
        members = sorted(units[unit], key=natural)
        # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
        event = {'sequence': len(events) + 1, 'member_ids': members, 'phase': phase[unit], 'name': physical[unit].get('name') or unit, 'kind': event_kind(unit), 'status': 'ORDER_DETERMINED_PATH_UNVERIFIED', 'reference_anchor': bool(set(members) & REFERENCE_ANCHORS)}
        if unit in coordinated_by_owner:
            group = coordinated_by_owner[unit]
            event.update({'coordinated_group_id': group['id'], 'preparation_step_ids': group['preparation_step_ids'], 'name': group['name']})
        events.append(event)
        # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    order = [pid for event in events for pid in event['member_ids']]
    blocked = sorted(set(physical_ids) - set(order), key=natural)
    unclassified = [pid for pid in physical_ids if phase[pid] == 'Unclassified source component']
    if unclassified:
        issues.append({'kind': 'phase_unclassified', 'member_ids': unclassified, 'reason': 'Current source lacks an installation phase; component dependencies remain as declared'})
    for cycle in cycles:
        issues.append({'kind': 'dependency_cycle', 'member_ids': cycle['member_ids'], 'reason': 'Source installation/withdrawal requirements form a cycle; no order is assigned'})
    lifecycle = [{'member_ids': sorted(units[unit], key=natural), 'kind': event_kind(unit), 'status': 'LIFECYCLE_UNVERIFIED', 'reason': 'Material preparation, forming, application and cure are not represented by a rigid installation path'} for unit in sorted(units, key=natural) if event_kind(unit) in {'cast', 'apply'}]
    temporary_lifetimes = []
    if 'M-TMP' in physical:
        temporary_lifetimes.append({'member_ids': ['M-TMP'], 'status': 'REMOVAL_TIMING_UNRESOLVED', 'install_after_ids': beams_main, 'must_be_present_for_ids': ties + cupola + hips, 'removal_sequence': None, 'reason': 'The original eight-L fixture must precede the first tie/hip and remain through the source frame engagement sequence. No current temporary-support release, hardware-removal and fixture-exit operation is verified; no removal step is invented.'})
    milestones = [
        {'id': 'foundation-floor', 'name': 'Concrete foundations and complete structural floor', 'member_ids': sorted(set(foundations + floor_frame + floor_fixings + deck + beams), key=natural)},
        {'id': 'perimeter-bays', 'name': 'Progressive perimeter posts and thirteen girt placements', 'member_ids': sorted(set(posts) | early_girts, key=natural)},
        {'id': 'perimeter-frame', 'name': 'Perimeter beams and knee braces', 'member_ids': sorted(set(beams_main + perimeter_braces), key=natural)},
        {'id': 'eight-l-ties', 'name': 'Eight-L fixture and tie/brace preparation', 'member_ids': (['M-TMP'] if 'M-TMP' in physical else []) + ties},
        {'id': 'cupola-frame', 'name': 'Cupola post and ring preassembly', 'member_ids': cupola},
        {'id': 'independent-hips', 'name': 'Seat each independent hip rafter', 'member_ids': hips},
        {'id': 'secondary-roof', 'name': 'Ceiling members, cupola rafters and roof jacks', 'member_ids': ceilings + ceiling_hub + current_ceiling + cupola_rafters + jacks},
        {'id': 'weather-shell', 'name': 'Roof backing, sheathing, membranes and coverings', 'member_ids': sorted(set(roof_support + main_deck + main_membranes + main_cedar), key=natural)},
        {'id': 'porch-structure', 'name': 'Porch foundations, pan, posts and roof', 'member_ids': sorted(set(porch_foundations + porch_pan + porch_posts + porch_plates + porch_roof_frame + porch_deck_complete + porch_membranes), key=natural)},
    ]
    for row in milestones:
        row['status'] = 'CONTAINS_UNRESOLVED_MEMBERS' if set(row['member_ids']) & set(blocked) else 'DEPENDENCY_ORDER_ONLY'
    missing_by_id = defaultdict(lambda: {'requiring_piece_ids': set(), 'reasons': set()})
    for absent, pid, reason in missing:
        missing_by_id[absent]['requiring_piece_ids'].add(pid)
        missing_by_id[absent]['reasons'].add(reason)
    unresolved_references = [{'missing_id': absent, 'requiring_piece_ids': sorted(row['requiring_piece_ids'], key=natural), 'reasons': sorted(row['reasons']), 'classification': 'ABSENT_SOURCE_MATERIAL' if absent.startswith('CedarBreather-') else 'ABSENT_SOURCE_RECEIVING_WOOD' if absent.startswith('WIN-MAIN-') and 'BUCK' in absent else 'ABSENT_CURRENT_COMPONENT'} for absent, row in sorted(missing_by_id.items())]
    blocker_summaries = []
    for classification, description in (
        ('ABSENT_SOURCE_MATERIAL', 'Roof ventilation mat layers are required by the source shingles and mat fasteners but have no current physical actors.'),
        ('ABSENT_SOURCE_RECEIVING_WOOD', 'Main-window timber bucks are required by current fasteners but have no current physical actors or source-proved replacements.'),
        ('ABSENT_CURRENT_COMPONENT', 'Other current component references are unresolved; each missing identity is listed separately.'),
    ):
        absent = [row['missing_id'] for row in unresolved_references if row['classification'] == classification]
        if absent:
            blocker_summaries.append({'kind': classification, 'count': len(absent), 'ids': absent, 'description': description})
    if unresolved_subassemblies:
        blocker_summaries.append({'kind': 'FINAL_PLACEMENT_OPERATIONS', 'count': len(unresolved_subassemblies), 'ids': [row['id'] for row in unresolved_subassemblies], 'description': 'Final placement of coupled tie/brace, cupola post/ring and perimeter-brace operations remains unresolved. Local offsite preparation does not determine their full-building transport and engagement.'})
    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    if verified_erection:
        blocker_summaries.append({'kind': 'ERECTION_OPERATION_QUALIFICATIONS', 'count': len(preparation_steps), 'ids': [row['id'] for row in preparation_steps], 'description': 'The scoped frame placements and local joint motions are checked. Individual staging, lifting and temporary restraints, locking-peg timing and a complete construction lifecycle remain unverified; the cupola closing check does not establish individual placement into its open staging arrangement.'})
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    if temporary_lifetimes:
        blocker_summaries.append({'kind': 'TEMPORARY_FIXTURE_REMOVAL', 'count': len(temporary_lifetimes), 'ids': ['M-TMP'], 'description': 'The eight-L erection fixture precedes frame engagement, but its support-release and removal timing remains unresolved.'})
    if lifecycle:
        blocker_summaries.append({'kind': 'MATERIAL_LIFETIMES', 'count': len(lifecycle), 'ids': [], 'description': 'Concrete forming, pouring and curing, and flexible material application require lifecycle operations beyond translating final solids.'})
    blocked_set = set(blocked)
    blocked_prerequisites = {pid: sorted(prerequisites[pid] & blocked_set, key=natural) for pid in blocked}
    blocked_groups = {pid: sorted(name for name in group_by_piece[pid] if any(member in blocked_set for member in prerequisite_groups[name])) for pid in blocked if group_by_piece[pid]}
    result = {
        # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
        'schema': SCHEMA, 'revision': 'R000002', 'timestamp': STAMP,
        # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
        'variant': (projection or {}).get('variant'),
        'status': 'BLOCKED' if blocked or issues else 'DEPENDENCIES_ORDERED',
        'scope': 'Current physical component installation dependencies only. Sequence numbers do not certify joint access, continuous movement, temporary support, material lifetimes or structural capacity.',
        'motionVerified': False, 'wholeBuildingReady': False,
        'sources': dict(sorted((sources or {}).items())),
        'inventory_sha256': digest(physical_ids), 'physical_ids': physical_ids,
        'phase_by_piece': phase,
        'prerequisites_by_piece': {pid: sorted(prerequisites[pid], key=natural) for pid in physical_ids},
        'prerequisite_groups': prerequisite_groups,
        'prerequisite_groups_by_piece': {pid: sorted(names) for pid, names in sorted(group_by_piece.items())},
        'constraints': [{'before': a, 'after': b, 'reasons': sorted(reasons)} for (a, b), reasons in sorted(edge_reasons.items())],
        'installation_order': order, 'installation_events': events,
        'blocked_piece_ids': blocked, 'direct_blocked_piece_ids': sorted(direct_blocked, key=natural),
        'blocked_prerequisite_ids_by_piece': blocked_prerequisites,
        'blocked_prerequisite_groups_by_piece': blocked_groups,
        'unresolved_references': unresolved_references,
        'cycles': cycles, 'issues': issues, 'continuous_groups': groups,
        # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
        'coordinated_groups': coordinated_groups, 'preparation_steps': preparation_steps,
        'erection_evidence': ({key: verified_erection[key] for key in ['scope', 'qualifications', 'source_payload_sha256', 'accepted_placement_count', 'receipt_summaries']} if verified_erection else None),
        # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
        'visual_aliases': dict(sorted(aliases.items())), 'lifecycle_requirements': lifecycle,
        'progressive_bay_candidate': bay_candidate, 'unresolved_subassemblies': unresolved_subassemblies,
        'temporary_lifetimes': temporary_lifetimes, 'milestones': [row for row in milestones if row['member_ids']],
        'blocker_summaries': blocker_summaries,
        'summary': {'physical_components': len(physical_ids), 'ordered_components': len(order), 'ordered_events': len(events), 'blocked_components': len(blocked), 'dependency_edges': len(edge_reasons), 'compact_prerequisite_groups': len(prerequisite_groups), 'cycles': len(cycles), 'missing_references': len(missing), 'missing_reference_ids': len(missing_by_id), 'continuous_columns': len(groups), 'visual_aliases': len(aliases), 'unclassified_phases': len(unclassified), 'lifecycle_operations_unverified': len(lifecycle), 'unresolved_subassembly_operations': len(unresolved_subassemblies), 'temporary_removals_unresolved': len(temporary_lifetimes), 'progressive_bays': len(bay_candidate['bays']), 'progressive_bay_components': len(early_girts) + len({pid for bay in bay_candidate['bays'] for pid in (bay['first_post'], bay['closing_post'])}), 'phase_counts': dict(Counter(phase.values()))},
    }
    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    result['summary'].update({'coordinated_placement_groups': len(coordinated_groups), 'local_preparation_steps': len(preparation_steps), 'scoped_erection_placements_checked': verified_erection['accepted_placement_count'] if verified_erection else 0})
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    return result


def validate_schedule(report):
    """Independently reject missing actors, invented ordering, or skipped gates."""
    assert report['schema'] == SCHEMA, 'Unknown assembly dependency schema'
    physical = set(report['physical_ids'])
    assert len(physical) == len(report['physical_ids']), 'Duplicate inventory IDs'
    order = report['installation_order']
    assert len(order) == len(set(order)), 'A physical piece appears more than once'
    assert set(order).isdisjoint(report['blocked_piece_ids']), 'Blocked piece received an installation index'
    assert set(order) | set(report['blocked_piece_ids']) == physical, 'Incomplete inventory accounting'
    events = report['installation_events']
    assert [pid for event in events for pid in event['member_ids']] == order, 'Event order differs from piece order'
    step = {}
    for number, event in enumerate(events, 1):
        assert event['sequence'] == number and event['member_ids'], 'Invalid event numbering'
        step.update({pid: number for pid in event['member_ids']})
    continuous = {frozenset(row['member_ids']) for row in report['continuous_groups']}
    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    coordinated = {row['id']: row for row in report.get('coordinated_groups', [])}
    preparations = {row['id']: row for row in report.get('preparation_steps', [])}
    grouped_members = [pid for row in coordinated.values() for pid in row['member_ids']]
    assert len(grouped_members) == len(set(grouped_members)), 'Repeated coordinated placement member'
    for group in coordinated.values():
        assert frozenset(group['member_ids']) not in continuous, 'Coordinated timbers are not continuous solids'
        assert group.get('kind') == 'coordinated_placement' and group.get('evidence_receipt'), 'Missing coordinated placement evidence'
        assert group.get('preparation_step_ids'), 'Missing scoped preparation steps'
        for sid in group['preparation_step_ids']:
            assert sid in preparations, 'Unknown preparation step'
            preparation = preparations[sid]
            assert preparation['required_before_group_id'] == group['id'] and set(preparation['member_ids']) == set(group['member_ids']), 'Incorrect preparation member coverage'
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    for event in events:
        members = set(event['member_ids'])
        # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
        group = coordinated.get(event.get('coordinated_group_id'))
        if group:
            assert set(group['member_ids']) == members and event.get('preparation_step_ids') == group['preparation_step_ids'], 'Incomplete coordinated installation event'
        assert len(members) == 1 or frozenset(members) in continuous or group, 'Unsupported collective installation'
        # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
        for pid in members:
            for before in report['prerequisites_by_piece'][pid]:
                assert before in members or before in step and step[before] < step[pid], 'Unsatisfied prerequisite: ' + before + ' -> ' + pid
            for name in report['prerequisite_groups_by_piece'].get(pid, []):
                for before in report['prerequisite_groups'][name]:
                    assert before in step and step[before] < step[pid], 'Unsatisfied phase/course requirement: ' + name + ' -> ' + pid
    assert not physical.intersection(report['visual_aliases']), 'Appearance alias counted as physical product'
    assert report['motionVerified'] is False, 'Dependency ordering cannot certify motion'
    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    assert report['wholeBuildingReady'] is False, 'Scoped erection evidence cannot certify construction readiness'
    for group in coordinated.values():
        member_steps = {step[pid] for pid in group['member_ids'] if pid in step}
        assert len(member_steps) <= 1 and (not member_steps or all(pid in step for pid in group['member_ids'])), 'Coordinated members must share one placement event'
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    return {'status': 'PASS', 'physical_components': len(physical), 'ordered_components': len(order), 'ordered_events': len(events), 'scope': 'Dependency document consistency only; no geometric or construction certification'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--variant', choices=['baseline', 'proposed', 'top-entry'], default='top-entry')
    parser.add_argument('--architecture', type=Path, default=ROOT / 'src/review-architectural-solids.json')
    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    parser.add_argument('--erection-evidence', type=Path, default=ROOT / 'src/assembly-erection-evidence.json.gz')
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    args = parser.parse_args()
    if args.payload:
        raw = json.loads(args.payload.read_text())
    else:
        from current_physical_scene import payload
        raw = payload(args.variant, args.architecture, allow_staging=True)
    for name, expected in raw['sources'].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Physical scene source changed; regenerate the payload: ' + name)
    sources = {**raw['sources'], 'scripts/assembly_dependencies.py': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    sources.update({name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in HIERARCHY_SOURCES})
    # TIMESTAMP START 2026-11-09T09:26:49-05:00 | REVISION R000002
    erection = None
    if args.erection_evidence.exists():
        from assembly_erection_evidence import load_evidence
        erection = load_evidence(args.erection_evidence, parts=raw['parts'], sources=raw['sources'], payload_sha256=hashlib.sha256(args.payload.read_bytes()).hexdigest() if args.payload else None)
        sources.update(erection['sources'])
        sources.update({'scripts/assembly_erection_evidence.py': hashlib.sha256((ROOT / 'scripts/assembly_erection_evidence.py').read_bytes()).hexdigest(), str(args.erection_evidence.resolve().relative_to(ROOT)): hashlib.sha256(args.erection_evidence.read_bytes()).hexdigest()})
    report = build_schedule(raw['parts'], sources=sources, projection=raw.get('projection'), excluded=raw.get('excluded'), erection_evidence=erection)
    if erection:
        report['erection_evidence'].update({'path': str(args.erection_evidence.resolve().relative_to(ROOT)), 'sha256': hashlib.sha256(args.erection_evidence.read_bytes()).hexdigest()})
    # TIMESTAMP END 2026-11-09T09:26:49-05:00 | REVISION R000002
    report['construction_hierarchy_sources'] = {'paths': list(HIERARCHY_SOURCES), 'scope': 'Source construction hierarchy only; historical grouped motion is not inherited as a current path certificate.'}
    architecture_source = Path(raw.get('projection', {}).get('architectureSource') or args.architecture)
    architecture_metadata = json.loads(architecture_source.read_text())
    if architecture_metadata.get('referenceRepairs'):
        report['source_reference_repairs'] = architecture_metadata['referenceRepairs']
        report['sources'].update(architecture_metadata['referenceRepairs']['sources'])
    if architecture_metadata.get('porchRoofComposition'):
        porch = architecture_metadata['porchRoofComposition']
        report['sources'].update({'scripts/porch_roof_parts.py': porch['generator_sha256'], 'scripts/fixtures/porch-roof-inputs.json.gz': porch['fixture_sha256']})
    report['sources'] = dict(sorted(report['sources'].items()))
    for name, expected in report['sources'].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Dependency source changed during generation; regenerate the physical payload: ' + name)
    report['fastener_axis_status'] = raw.get('fastenerAxisAudit', {}).get('status', 'UNAVAILABLE')
    report['dependency_validation'] = validate_schedule(report)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, separators=(',', ':')) + '\n')
    print(json.dumps({'status': report['status'], **report['summary']}, indent=2))


if __name__ == '__main__':
    main()
# TIMESTAMP END 2026-11-09T08:32:09-05:00 | REVISION R000001
