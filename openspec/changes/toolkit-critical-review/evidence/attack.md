# Attack on the PLAN (2026-12-03)

One independent `general-purpose` subagent read the EPIC, the PLAN and the Q&A record, and checked
facts in the worktree (converter code, Makefile, counts). The lead re-checked the load-bearing
claims (main checkout HEAD `8451b28de`; `check-quality` composition at `Makefile:372`;
`openspec validate --strict` passes with `skip_specs`) before folding them in.

| # | Counterexample | Severity | Folded into |
|---|---|---|---|
| 1 | Main checkout already off the pin; reindex and Serena would read the wrong code | blocks | D-13, error matrix, task 1.3 |
| 2 | A clean converter read-back does not prove EA accepts the `.qea` | weakens | D-9 (EA-written rows as model, Integrity Check as done), error matrix |
| 3 | The converter needs `--package` and a prefixes file; "clean" undefined | weakens | D-9, task 4.3 |
| 4 | `make check-quality` is the wrong gate | minor | D-11, tasks |
| 5 | Strict validation of a spec-less change unverified | possible block | checked: passes; Context |
| 6 | Nine agents leave no room for recovery under DEC-9 | weakens | D-5: second passes and fix passes by SendMessage, tenth spawn needs the owner |
| 7 | Sampling skips medium and low, the catalogue, and fixed items | weakens | D-12 |
| 8 | M5 cannot hold P2, P3 and the docs inventory | weakens | D-5: P2 to M3, inventory to M4 |
| 9 | Uneven P1 split; docstrings leak spec ids | minor | D-5 (testkit to M1; leaks stated) |
| 10 | Owner checkpoints chained in stage C | weakens | task 1.4 moved early; V3 before the P6 decision (4.7, 4.8) |

Also folded: the missing hand-over note (D-1, every stage), the Mermaid tool named (D-9), the
binary `.qea` commit (D-9), and the docs check's blind spot on `openspec/changes/` (D-11).
