# TIMESTAMP START 2026-11-09T08:33:56-05:00 | REVISION R000001
"""Real relocated floor nails retain their geometry and use final head axes."""
from pathlib import Path
import copy
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from floor_attachment_axes import with_final_physical_axis
from physical_fastener_axes import audit, physical_head_axis
from prepare_architecture import load_inputs

CHANGED_IDS = {
    "FLOOR-JOIST-TO-BEARING-" + suffix
    for suffix in ["0002", "0003", "0005", "0166", "0167", "0168", "0169", "0170"]
}


class FloorAttachmentAxes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        inputs, _ = load_inputs()
        package = inputs["floor_attachments"]
        cls.prototypes = package["prototypes"]
        pier = inputs["pier_attachments"]["fastener_instance_updates"]
        stage = inputs["staging_attachment_delta"]["fastener_instance_updates"]
        cls.parts = []
        for original in package["instances"]:
            part = copy.deepcopy(pier.get(original["id"], original))
            replacement = stage.get(part["id"])
            if replacement:
                name = part["mesh_instance"]["prototype"]
                part = {**part, **replacement, "mesh_instance": {**replacement["mesh_instance"], "prototype": name}}
            cls.parts.append(part)

    def test_real_source_rotations_are_repaired_without_changing_occupied_parts(self):
        old = copy.deepcopy(self.parts)
        def exported(records):
            return [{**part, "fastenerKind": "nail" if part["fastenerSpec"]["partNumber"].startswith(("8D", "16D")) else "screw"}
                    for part in records]
        before = audit(exported(old), self.prototypes)
        self.assertEqual(before["status"], "BLOCKED")
        self.assertEqual({failure["id"] for failure in before["failures"]}, CHANGED_IDS)
        fixed = [with_final_physical_axis(part, self.prototypes) for part in self.parts]
        self.assertEqual(self.parts, old)
        self.assertEqual({part["id"] for part, previous in zip(fixed, old) if part != previous}, CHANGED_IDS)
        self.assertEqual(audit(exported(fixed), self.prototypes)["status"], "PASS")
        for part, previous in zip(fixed, old):
            self.assertEqual({k: v for k, v in part.items() if k != "withdrawal_direction"},
                             {k: v for k, v in previous.items() if k != "withdrawal_direction"})
            self.assertEqual(with_final_physical_axis(part, self.prototypes), part)
            if part["id"] not in CHANGED_IDS:
                continue
            instance = part["mesh_instance"]
            prototype = self.prototypes[instance["prototype"]]
            prototype = prototype.get("metal", prototype)
            matrix = np.asarray(instance["transform"])
            world = {"vertices": (np.asarray(prototype["vertices"]) @ matrix[:, :3].T + matrix[:, 3]).tolist()}
            self.assertLess(np.linalg.norm(physical_head_axis(world) - part["withdrawal_direction"]), 1e-10)

    def test_non_rigid_pose_is_rejected(self):
        part = copy.deepcopy(next(p for p in self.parts if p["id"] in CHANGED_IDS))
        part["mesh_instance"]["transform"][0][0] += .1
        with self.assertRaisesRegex(AssertionError, "Non-rigid"):
            with_final_physical_axis(part, self.prototypes)

    def test_ambiguous_head_is_rejected_instead_of_guessing_polarity(self):
        part = copy.deepcopy(next(p for p in self.parts if p["id"] in CHANGED_IDS))
        import math
        cylinder = {"vertices": [[.1 * math.cos(k * math.pi / 8), .1 * math.sin(k * math.pi / 8), z]
                                 for z in [0, 3] for k in range(16)]}
        with self.assertRaisesRegex(AssertionError, "ambiguous"):
            with_final_physical_axis(part, {part["mesh_instance"]["prototype"]: cylinder})


if __name__ == "__main__":
    unittest.main()
# TIMESTAMP END 2026-11-09T08:33:56-05:00 | REVISION R000001
