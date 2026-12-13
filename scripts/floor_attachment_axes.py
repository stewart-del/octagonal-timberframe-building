# TIMESTAMP START 2026-11-09T08:33:56-05:00 | REVISION R000001
"""Derive floor nail/screw removal metadata after all placement replacements.

The frozen attachment and pier packages preserve their historical records.
Some pier replacements rotate a nail without rotating its inherited removal
vector. The final physical head and rigid pose determine that vector here;
occupied geometry, product identity, recipients and travel are never changed.
"""
from pathlib import Path
import copy
import hashlib
import numpy as np
import physical_fastener_axes


def source_bindings():
    root = Path(__file__).resolve().parents[1]
    paths = [Path(__file__), Path(physical_fastener_axes.__file__)]
    return {
        "floor_attachment_axis_" + path.stem: {
            "source": path.relative_to(root).as_posix(),
            "content_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in paths
    }


def with_final_physical_axis(part, prototypes):
    """Return a record whose withdrawal follows its actual modeled head.

    This is generator-side metadata construction, not a motion-check exemption.
    The unchanged independent physical-axis audit must still validate exports.
    """
    spec = part.get("fastenerSpec") or part.get("fastener_spec") or {}
    floor_product = spec.get("partNumber") in {"8DHDGPT500", "16DHDG-R /16D5HDG-R", "14221"}
    if not part.get("is_fastener") or (not floor_product and physical_fastener_axes.fastener_kind(part) is None):
        return part
    instance = part.get("mesh_instance")
    assert instance, (part["id"], "Floor fastener requires its actual shared product")
    matrix = np.asarray(instance["transform"], float)
    assert (
        matrix.shape == (3, 4)
        and np.isfinite(matrix).all()
        and np.max(abs(matrix[:, :3].T @ matrix[:, :3] - np.eye(3))) < 1e-10
        and abs(np.linalg.det(matrix[:, :3]) - 1) < 1e-10
    ), (part["id"], "Non-rigid final floor fastener pose")
    prototype = prototypes[instance["prototype"]]
    physical = prototype.get("metal", prototype)
    local = physical_fastener_axes.physical_head_axis(physical)
    expected = matrix[:, :3] @ local
    expected /= np.linalg.norm(expected)
    declared = np.asarray(part.get("withdrawal_direction", []), float)
    if (
        declared.shape == (3,)
        and np.isfinite(declared).all()
        and np.linalg.norm(declared) > 0
        and np.linalg.norm(expected - declared / np.linalg.norm(declared)) <= 1e-8
    ):
        return part
    updated = copy.deepcopy(part)
    updated["withdrawal_direction"] = expected.tolist()
    return updated
# TIMESTAMP END 2026-11-09T08:33:56-05:00 | REVISION R000001
