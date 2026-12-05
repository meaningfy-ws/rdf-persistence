# Hand-over: stage 1 to stage 2

Written by the lead on 2026-12-05 when stage 1 closed in #842. Stage 2 starts on the coordinator's
(`rdf-persistence-6c`) go after #842 merges; a fresh session reads this note, then tasks.md 2.1 to
2.3, design.md D-6 and *Delivery decisions*, and `evidence/equivalence.md`.

## Where it stands

- develop holds the marking: every test carries a `spec` marker (own, module `pytestmark` or a
  `SPEC_SCENARIOS` entry); `tests/audit/scenario-map.csv` is generated (7,310 rows, all from
  markers, none kept from the hand map).
- D-6 rule 2 (hand rows kept) is still in the code: a branch that merged without a map conflict
  can still bring hand rows. `make scenario-map` prints `rows kept from the map: M`; M > 0 is what
  2.1 cleans up.
- The branches open when stage 1 merged (B4 stage 3 among them; the coordinator holds the list)
  rebase onto it by D-8: take develop's map, mark their new tests, `make scenario-map`.

## What stage 2 does

1. **2.1 (lead):** on a fresh develop, run `make scenario-map`; for each test in
   *rows kept from the map*, add its marker **by hand** from its hand row (not by re-running
   `mark_from_map.py`: S3, review L2-2), then regenerate until the count is 0; append the M-1 for
   those tests to `evidence/equivalence.md`.
2. **2.2 (builder):** remove rule 2, the re-keying (`renames`, `git_renames`, `--moved`, `--base`),
   the `refresh-map` alias, `mark_from_map.py` and its test; TC-9b replaces TC-9a; the docs drop
   the stage 1 note. The open issues of tasks.md (L2-1, L3-1, L3-2) fit this task; the owner says
   which to take.
3. **2.3 (lead):** gates, review, PR, then the archive PR and the `test-suite-care` skillery issue
   offer (RISK-3).

## Owner decisions pending

- **S5:** eight hand rows wrote partial coverage as `(part: …)`; their markers carry no `part`
  (list in `evidence/equivalence.md`). Recommended: add `part=True` to those eight markers in 2.1,
  since the hand map stated the flag.
- **Review warnings L2-1, L3-1, L3-2** (tasks.md *Open issues*): recommended to take all three in
  2.2, since 2.2 rewrites the same tests and modules.

## Lessons from stage 1

- The first generation after marking keeps every bare test's hand row (D-6 order); start it from a
  header-only map (DD-5).
- `make reindex` failed once; the clean plus `analyze --force` path of agents.adoc worked.
- `uv sync` without `--all-extras` drops the test extras; use the Makefile's form.
