# M-1: the generated map against the hand map (task 1.6)

Run by the lead on 2026-12-05, on the branch rebased on develop `ed3793d41` (B10 stage 1, #839).
Inputs: `scenario-map-before.csv` (the hand map at that commit, 7,313 rows) and the
`tests/audit/scenario-map.csv` that `make scenario-map` wrote after the marking (7,300 rows). The
script's own output is `marking-output.txt`.

## Result

**Equal as sets; one multiplicity difference, explained below (DD-6). No mapping is lost or
changed.**

| Count | Value |
|---|---|
| Hand rows | 7,313 |
| Exact duplicates dropped (7 columns) | 22 |
| Rows of the 17 tests this stage renamed or removed (gone from collection) | 18 |
| Rows of the 28 tests this stage added or renamed, marked by hand (step 6) | 28 |
| Tests in both maps | 7,157 |
| Their rows: before / after | 7,273 / 7,272 |
| Projections only before / only after | 1 / 0 |
| Projections as sets | equal |
| `rows from markers`, `rows kept from the map` | 7,300, 0 |
| Marking script | 593 files, 3,789 functions, 291 table entries, 17 unplaced |

The 17 unplaced tests are exactly the 17 gone from collection: tests of this stage's own tooling,
renamed or removed by tasks 1.1 to 1.3. *Rows kept from the map* is 0, the number of unplaced tests
still collected (DD-5).

## The one difference

`tests/unit/api/test_assignee_release.py::test_an_assignee_who_may_no_longer_read_is_released` had
two requirement-level hand rows with the same projection (rp-workflow, "Losing read access releases
an assignment", high), differing only in their evidence notes (two parametrize cases). The script
wrote two identical decorators; D-2 makes identical markers one row. The lead removed the repeated
decorator. The test keeps all three of its distinct mappings.

## Duplicates dropped (22)

Seven in `tests/unit/tenancy/test_relayed_since.py` (rp-events, "Server-sent events respect
access") and fifteen in `tests/unit/core/test_telemetry.py` (rp-observability); each a row repeated
with the same seven columns. The full list is the `duplicate` lines of the M-1 run.

## The `part` lists (D-7 step 1, RISK-7)

`marking-output.txt` lists 110 rows flagged `part` and 40 rows holding the word without the token.
The lead read both:

- Every flagged row uses `part` as the token (`; part`, `; part (…)`).
- 32 of the unflagged rows use the word in its ordinary sense (a part of an aggregate, part of an
  IRI). Correctly not flagged.
- 8 rows write the flag as `(part: …)` inside another phrase. They read as partial coverage, but
  the signed token rule does not match them, so they become plain rows. Under the floor as **S5**
  (design.md); one `part=True` per marker if the owner wants them flagged:
  - `tests/unit/collaboration/test_collection_class.py::test_a_nesting_study_shelf_accepts_a_collection_stored_as_shelf_and_study_shelf`
  - `tests/unit/collaboration/test_collection_class.py::test_a_cascade_deletes_a_collection_stored_as_shelf_and_study_shelf_as_a_nested_member`
  - `tests/unit/tooling/test_refresh_map.py::test_check_judges_each_row_and_writes_nothing`
  - `tests/unit/tooling/test_refresh_map.py::test_checked_returns_the_report_and_the_row_count_it_parsed`
  - `tests/unit/tooling/test_check_docs.py::test_fix_spec_links_rewrites_a_link_after_a_code_span`
  - `tests/unit/tooling/test_check_docs.py::test_a_target_outside_the_root_is_broken_and_only_an_inside_one_is_fixed`
  - `tests/unit/tooling/test_check_docs.py::test_main_fix_spec_links_exits_one_when_a_link_is_left`
  - `tests/integration/store/test_activity_iri_policy.py::test_a_served_commit_records_its_activity_at_the_placed_iri`

S2 (a level-none row with the `part` token) does not occur: no such row in the hand map.

## Re-run after B14 stage 3 (#841, develop `4fb644bf8`)

B14 stage 3 merged before this stage did and added hand rows for ten tests (two new files,
`test_test_control_distribution.py` and `test_test_control_shims.py`, and two tests of
`test_technical_split.py`). The rebase took develop's code; the lead marked those ten tests by hand
from develop's rows (D-8) and regenerated from a header-only map (DD-5). M-1 against develop's map
(7,323 rows): equal as sets; the same single collapsed pair; `rows from markers: 7310, rows kept
from the map: 0`; `make check-map`: `scenario map in step: 7310 rows, 7195 collected tests`.

## Stage 2, task 2.1 (develop `b73c20ce8`)

Run by the lead on 2026-12-05 on `feat/scenario-map-from-markers-2`.

- `make scenario-map` on develop as it stood: `rows from markers: 7337, rows kept from the map: 0`.
  No late merge brought hand rows, so no test needed marking by hand and M-1 has no test to cover.
- S5 (DD-7): `part=True` added to the eight markers listed above. The two tests in
  `test_collection_class.py` ran on the module default, so each now carries its own marker (the
  default plus `part=True`); the other six already carried one.
- Regenerated from a header-only map (DD-5): `rows from markers: 7337, rows kept from the map: 0`.
  Against develop's map, exactly the eight rows changed, each only from evidence `marker` to
  `marker; part`. No other row changed.

## After the marking

`make format`, `make lint` and `make check-map` (`scenario map in step: 7300 rows, 7185 collected
tests`) pass; a second `make scenario-map` changes no byte.
