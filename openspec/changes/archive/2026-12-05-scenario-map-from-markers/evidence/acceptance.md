# Acceptance demo (stage 2, DD-9)

The owner asked for the live demo on 2026-12-05 and left the assessment to the lead. The lead ran it
on `feat/scenario-map-from-markers-2` at `40a193fcc`, then restored both edits and regenerated the
map. The tree was clean afterwards, with no byte changed.

| Step | Did | Expected | Saw | Verdict |
|---|---|---|---|---|
| 1 | Renamed `test_collection_class.py::test_a_nesting_study_shelf_accepts_…` to `test_demo_renamed_nesting_study_shelf`, then ran `make scenario-map` | one row moves to the new id with the same mapping | `Removed ids (1)`, the old id; `New ids with no row (0)`; `rows from markers: 7327`. The map diff showed one row gone and one row added under the new id, with the same columns (`marker; part`) | pass |
| 2 | Removed `part=True` from that test's marker, without regenerating, then ran `make check-map` | `check-map` fails and names the row | exit 5 (`make` error); *Not generated (2)* lists the row "only in the file" (`marker; part`) and "only generated" (`marker`); then `Run make scenario-map to write the generated map` | pass |

**Verdict: accepted.** A rename needs no hand work, and a marker that drifts from the committed map
fails `check-map`, which names the fix. These are the two behaviours that stage 2 leaves contributors
with. Assessed by the lead on the owner's delegation.
