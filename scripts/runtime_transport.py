# TIMESTAMP START 2026-11-08T21:52:44-05:00 | REVISION R000001
"""Lossless little-endian mesh transport; canonical JSON sources stay unchanged.

The first uint32 stores the padded UTF-8 header length. The binary body starts
on an eight-byte boundary. Vertex coordinates retain all IEEE-754 Float64 bits;
triangle indices use Uint32 only when every source index is representable.
Identical numeric arrays share transport bytes. The browser reconstructs a fresh
array for each reference, so independently mutable parts never become aliases.
"""
from array import array
import json
import math
import struct
import sys

SCHEMA = 'octagon-mesh-transport-1'
REFERENCE = '$octagonMesh'
MAX_SAFE_INTEGER = (1 << 53) - 1


# TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
PACKED_SCHEMA = 'octagon-mesh-transport-2'


def _compact_inventory(encoded):
    """Group repeated, unmeshed optional records without changing inventory order."""
    foundation = encoded.get('foundation') if isinstance(encoded, dict) else None
    if not foundation:
        return []
    layouts = []
    for data in (foundation, foundation.get('architecture', {})):
        parts = data.get('parts', [])
        groups = {}
        for i, part in enumerate(parts):
            if isinstance(part, dict) and part.get('deferredLayer'):
                group = (tuple(part), part['deferredLayer'], part.get('group'), part.get('roof'),
                         json.dumps(part.get('fastener_spec')), json.dumps(part.get('fastenerSpec')),
                         json.dumps(part.get('product')))
                groups.setdefault(group, []).append(i)
        for indices in groups.values():
            if len(indices) < 4:
                continue
            first = parts[indices[0]]
            keys = list(first)
            # Comparing JSON spellings keeps signed zero and nested key order.
            # Only factor complete records without embedded numeric mesh references.
            if '__proto__' in keys or any(REFERENCE in json.dumps(parts[i]) for i in indices):
                continue
            fixed = {}
            for name in keys:
                token = json.dumps(first[name])
                if all(json.dumps(parts[i][name]) == token for i in indices[1:]):
                    fixed[name] = first[name]
            varying = [name for name in keys if name not in fixed]
            layout = len(layouts)
            layouts.append([keys, fixed, varying])
            for i in indices:
                parts[i] = [layout, *(parts[i][name] for name in varying)]
    return layouts


def _planes(values, width):
    raw = values.tobytes()
    return b''.join(raw[i::width] for i in range(width))


def encode_edges(raw):
    """Store each distinct xyz bit pattern once. Restore the exact original order."""
    import numpy as np
    if len(raw) % 24:
        raise ValueError('Expected complete pairs of Float32 xyz line vertices')
    rows = np.frombuffer(raw, dtype='V12')
    unique, first, order = np.unique(rows, return_index=True, return_inverse=True)
    rank = first.argsort()
    points = unique[rank]
    delta = np.diff(rank.argsort()[order].astype('<i8'), prepend=np.int64(0))
    if points.size > 0x7fffffff:
        raise ValueError('Too many distinct drawing points')
    steps = ((delta << 1) ^ (delta >> 63)).astype('<u4')
    return (struct.pack('<4sII', b'EDG2', points.size, rows.size)
            + _planes(points, 12) + _planes(steps, 4))


def _pack_geometry(ranges):
    """Reorder words for compression without rounding or merging distinct IEEE bits."""
    import numpy as np
    coordinates, triangles = bytearray(), bytearray()
    for kind, raw in ranges:
        (coordinates if kind == 'f64' else triangles).extend(raw)
    values, indices = np.unique(np.frombuffer(coordinates, dtype='<u8'), return_inverse=True)
    # Nearby corners often share indices. A reversible delta reduces high bytes.
    faces = np.frombuffer(triangles, dtype='<u4')
    difference = np.diff(faces, prepend=np.uint32(0)).view(np.int32)
    zigzag = ((difference << 1) ^ (difference >> 31)).astype('<u4')
    contents = (_planes(values.astype('<u8'), 8) + _planes(indices.astype('<u4'), 4)
                + _planes(zigzag, 4))
    return contents, [int(values.size), int(indices.size), int(faces.size)]


def encode_transport(value, *, compact=False):
# TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
    """Return a binary envelope whose decoded value equals JSON.parse(source)."""
    binary = bytearray()
# TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
    ranges = {}
    counts = {'f64': 0, 'u32': 0}
# TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006

    def matrix_kind(node, key):
        if key not in ('vertices', 'triangles', 'faces') or not isinstance(node, list) or not node:
            return None
        if not all(isinstance(row, list) and len(row) == 3 for row in node):
            return None
        if key == 'vertices':
            for row in node:
                for number in row:
                    if type(number) not in (int, float) or not math.isfinite(number):
                        return None
                    if type(number) is int and abs(number) > MAX_SAFE_INTEGER:
                        return None
            return 'f64'
        if all(type(number) is int and 0 <= number <= 0xffffffff for row in node for number in row):
            return 'u32'
        return None

    def encode(node, key=None):
        kind = matrix_kind(node, key)
        if kind:
            width, code = (8, 'd') if kind == 'f64' else (4, 'I')
            numbers = array(code, (number for row in node for number in row))
            if numbers.itemsize != width:
                raise ValueError('Unsupported native numeric array width')
            if sys.byteorder != 'little':
                numbers.byteswap()
            raw = numbers.tobytes()
            # The actual bytes participate in equality; no digest collision can
            # make two different meshes share a transport range.
            identity = (kind, raw)
            if identity not in ranges:
# TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
                if compact:
                    ranges[identity] = counts[kind]
                    counts[kind] += len(raw)
                else:
                    binary.extend(b'\0' * (-len(binary) % width))
                    ranges[identity] = len(binary)
                    binary.extend(raw)
# TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
            return {REFERENCE: [kind, ranges[identity], len(node), 3]}
        if isinstance(node, dict):
            if REFERENCE in node:
                raise ValueError('Reserved mesh transport marker occurs in source')
            if not all(isinstance(name, str) for name in node):
                raise ValueError('Mesh transport requires JSON object string keys')
            return {name: encode(child, name) for name, child in node.items()}
        if isinstance(node, list):
            return [encode(child) if isinstance(child, (dict, list)) else child for child in node]
        return node

    encoded = encode(value)
# TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
    if compact:
        binary, sizes = _pack_geometry(ranges)
        envelope = {'schema': PACKED_SCHEMA, 'byteLength': len(binary), 'value': encoded,
                    'sizes': sizes, 'layouts': _compact_inventory(encoded)}
    else:
        envelope = {'schema': SCHEMA, 'byteLength': len(binary), 'value': encoded}
    header = json.dumps(envelope, separators=(',', ':'), ensure_ascii=True,
                        allow_nan=False).encode('utf-8')
# TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
    header += b' ' * (-(4 + len(header)) % 8)
    if len(header) > 0xffffffff:
        raise ValueError('Mesh transport header exceeds its uint32 length')
    return struct.pack('<I', len(header)) + header + binary
# TIMESTAMP END 2026-11-08T21:52:44-05:00 | REVISION R000001
