<!-- TIMESTAMP START 2026-11-10T16:45:53+00:00 | REVISION R000010 -->
# Assembly and disassembly audit — November 10, 2026

The current saved top-entry review model is **blocked for whole-building construction sequencing**. Its visual assembly animation is not a collision-checked route or a structural qualification.

A fresh occupied-solid audit retained all 33,435 physical actors, including the optional roofing and fasteners. It screened 558,932,895 bounding-box pairs and computed 369,418 exact candidate intersections. It found **15,030 unpermitted overlapping pairs**, at the unchanged limit of 0.000001 cubic inch. Authored nail and screw penetration into declared receiving wood or approved flexible layers is separately identified; this does not exempt metal clashes or wooden pegs.

The largest clash is the porch threshold riser against the west floor return backer: approximately **112.168 cubic inches**. Roof membrane/cedar interfaces account for much of the repeated interference. Porch valley copper, cupola wall terminations and the threshold air-barrier return also require physical detailing. The audit records every pair, rather than hiding these parts or reducing the tolerance.

The saved dependency schedule has **25 absent prerequisite actors**: ten ventilation mats and fifteen main-window receiving bucks. It leaves 17,534 components without a resolved installation step. There are also 495 unverified material lifecycle operations, nine coordinated erection placements requiring qualification, and an unresolved temporary-fixture removal. A topological visual timeline cannot resolve these missing parts, supporting stages or movement paths.

A separate fresh replay of the current primary cavity data passed **129 timber records**, with **120 modeled wooden pegs**, 25 open-entry records and no uncovered winding samples. Source-bound current-scene and cavity adversarial tests also passed. This primary fit result does not override the architectural interference failures. An attempted regeneration with the older `audit_revised_joinery.py` crashed in the native geometry library; the completed replay instead audited the saved current cavity solids directly with the production audit function and native solid conversion.

The owner confirmed **Accomack County** and **0–2% slope**. Timber species, grade and moisture remain unspecified. Site design loads, joint capacity, lifting/restraint, anchorage and foundation/soil design remain unqualified. No whole-building stability, secure-joinery or no-gap claim is made. Intended bearing contacts and necessary construction clearances must be checked after correcting the conflicting geometry.

## Reproduce the whole-building check

```sh
python3 scripts/audit_current_building.py \
  --output public/review/assembly-audit.json \
  --checkpoints /absolute/durable/audit-directory
```

The [machine-readable audit](../public/review/assembly-audit.json) includes exact physical source hashes, all interference pairs, prerequisite blockers, tolerance and scope. It is available from **Assembly steps → Download geometry and assembly audit**. It is diagnostic evidence, not a route certificate.

## Website repairs

Complete and the other presets now restore an assembled scene from all five motion modes, cancel pending sequence changes, clear isolation and restore framing. The checked posts-and-rails phase still starts at its own beginning. Fastener and roofing toggles retain their independent states. Window reference geometry no longer makes valid presets appear as Custom. Porch and connection views recover from partial assembly. Detailed architectural plans calculate bounds without exceeding JavaScript argument limits.

Cloud change history is transportable; the authoritative Mac ledger has not been updated.
<!-- TIMESTAMP END 2026-11-10T16:45:53+00:00 | REVISION R000010 -->

<!-- TIMESTAMP START 2026-11-10T17:02:01+00:00 | REVISION R000015 -->
## Additional verification limits

A changed-dimension trial at 5:12 pitch, 96-inch wall height and 10-inch cupola extension generated a model, but independent boundary verification rejected post P4 for zero-area triangles. This trial does **not** establish valid parametric joinery. The saved-design cavity replay above remains a different, passing scope. The parameter generator needs a separate triangulation repair and geometry replay before these changed dimensions can be qualified.

The older `floor-selection.cjs` harness fails before exercising selection because it binds a mutable viewer context as a constant. Actual browser search, part selection, focus, isolation and restoration were exercised separately. Passing browser controls are not evidence of physical construction readiness.

Concrete takeoff was also repaired during the feature audit: current porch pieces can omit cached local bounds, so the calculator now derives them from their actual vertices in the porch coordinate system. Exact mesh volume integration remains in place. Regressions passed with and without cached bounds for all three saved variants.
<!-- TIMESTAMP END 2026-11-10T17:02:01+00:00 | REVISION R000015 -->
