# Q&A record: test-time-cuts

Secondary input, never groomed. The developer answered in the session, 2026-11-28.

## Before shaping

- *"One green seed reused across worktrees that are branched off the same develop commit,
  right?"* Yes, with a refinement. testmon records code fingerprints, not commits, and its paths
  are relative to the rootdir (checked: `file_fp.filename` holds `rdf_persistence/...`), so the
  data moves between worktrees. The planner also reads the seed's commit
  (`.testmondata.commit`) and counts every path that differs from it as changed. On the same
  commit the seed is exact; on an older one it stays correct but selects and falls back more.
  The key is the commit and the package set (`selection_data check` already refuses data
  recorded under other packages).
- *"What is the manifest for?"* `rp-manifest.json` records the sha256 of every input that shapes
  a generated folder (schemas, templates, generator code, linkml version) and of its outputs.
  `check-freshness` and the freshness pytest plugin compare it with the files now, to catch stale
  or hand-edited generated code without regenerating. No library code reads it.

## Round 1

| Q | Question | Answer |
|---|---|---|
| Q-1 | Appetite | MEDIUM (recommended) |
| Q-2 | How is one green seed shared? | A cache keyed by commit and packages under `~/.cache/meaningfy/`; `make test-seed` copies a match instead of running (recommended) |
| Q-3 | A seed that ends with failing tests | Kept in its worktree with a warning, never shared (recommended) |
| Q-4 | How are points 2, 3 and 5 enforced? | Rules and the brief, plus a guard that stops a wide single-process run outside make (recommended) |

## Round 2

| Q | Question | Answer |
|---|---|---|
| Q-5 | Risk: a shared seed selects too few tests | Mitigate (key on commit and packages, share only green seeds, check the copy) and accept the rest: the lead's `make check-all` before the PR is the backstop (recommended) |
| Q-6 | Risk: the guard stops a legitimate run | Guard only outside make, outside CI, on one process, above 300 tests; `RP_WIDE_RUN=1` lets it through (recommended) |
| Q-7 | Scenarios the EPIC proves | All four: manifest-only change; seed cache hit and miss; red seed not shared; wide-run guard |
| Q-8 | The two smaller items | Take the freshness plugin's speed; leave slow-test marking out |

## PLAN attack (2026-11-28, fresh reviewer): scope correction to DEC-1

The attack found that a schema edit (`rdf_persistence/model/*.yaml`) falls back to `test-fast`
by itself (shared infrastructure, `tests/changed.py:69-70`, case `8-model-yaml-with-data`), and
the core `shapes.ttl` and `context.jsonld` do too, so DEC-1 does not stop the fallback for a
schema change. The fallback is right there: every theme reads the schemas. DEC-1 stands, its
claimed gain narrowed to generator and template changes (the case seen in the logs, where `make
generate` rewrites every manifest); the EPIC's Why, outline and success line say so, and RISK-6
records it. A claim corrected, not the bet changed.

## After round 2 (planner's note)

The freshness check measured 0.36 s import and 0.68 s check in process (load 23); the 3 s gap of
the first sample was mostly load. A cache can save at most the check, about 0.7 s per run. DEC-7
therefore measures first and builds the cache only above a threshold; the developer can drop the
item at the scenario sign-off.
