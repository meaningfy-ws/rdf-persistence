# Hand-over: generator-boundary, after stage 2

## Done
Stage 2 "roles and workflows from the model" (tasks 2.1 to 2.7), PR into `develop`
(`feat: generate roles and workflows from the model`), merged with `--admin` on the local gates
(the owner, DD-10).

- The root schema carries `rp_policy` (B5's policy document) and `rp_workflows`, explicit
  `tag`/`value` form; `model_behaviour.py` reads them, the hard rule `behaviour` checks them.
- The `policy` step (`behaviour_files.py`, after `context`) writes `<root>.roles.yaml` and
  `workflows/<name>.workflow.yaml` into the Python folder, loads them back with the library's
  loaders, records them as manifest outputs.
- The docs read the annotations (`documented_behaviour.py` chooses them or the deprecated files,
  one warning per kind, read until 0.34.0); one Mermaid state diagram per workflow.
- `rp-uml2linkml` writes the annotations, no roles or workflow file; the write-time check is
  `uml/adapters/staged_behaviour.py`; old files under `--out` are reported `stale-file` unless a
  manifest there records them (`manifest.recorded_outputs_of`, base: the nearest `pyproject.toml`).
- The toy library and the test fixture carry the annotations; their files are generated.
- Stage 2's tests carry `spec` markers; the map is generated (`scenario-map-from-markers` D-8).

## Decided since the PLAN
DD-11 to DD-17 and the "Stage 2 review" entry (design.md, `## Delivery decisions`), each the
lead's under R-0007, for the owner's validation at the end: DD-11 (B5's drift: no PLAN change),
DD-12 (`behaviour_problems` takes the recorded outputs), DD-13 (`policy_file` joins `LOADERS` in
2.2), DD-14 (workflow files without defaults), DD-15 (eight UML tests removed: their behaviour is
removed by the delta), DD-16 (two reference scenarios refuse the annotation instead of a file;
`examples/first-api` stays on its file until its pin moves), DD-17 (0.32.0 shipped mid-stage:
read until 0.34.0; changelog under `[Unreleased]`).

## Gates (stage 2)
- Review L2+L3 (one pass, DD-9): 2 Critical (the generator imported the facade; manifest paths
  resolved against `--out`), both fixed; 5 Warning and 5 Suggestion under the floor (tasks.md).
- Full runs found more failures this stage caused, fixed in the same pass: two size ceilings
  (`asciidoc.py`'s source choice moved to `documented_behaviour.py`; `steps.py` 317 to 334), a
  hand-written dataclass, four generator tests the narrow checks did not reach, and two
  workflow-file edits written for the old flow style (one from #845).
- Last runs: `make check-all` on `8e70462f5` (quality, examples, map; unit 11,608 passed, its
  two stage failures fixed in `3e1c09819`, one load timeout in `test_events_route.py` that passes
  alone); on `3e1c09819` feature 382 and generator 2,823 passed; `make check-spec` green.
- Checker (one pass): `met=3 not_met=2 not_checked=1`. The owner chose to fix both unmet items:
  the access and workflow guides now show the toy's own annotation (they showed the fixture's),
  and TC-2.3-2's test carries the "hand-written files of an older schema" marker and compares the
  pages. Item 6 (existing assertions unchanged) the lead checked: outside the named exceptions only
  `test_ext_mermaid.py`'s two comparisons changed, now walking `workflows/` too. After those fixes:
  `test_ext_asciidoc.py`, `check-map`, `check-docs` and `check-quality` green (P-0049).
- GitNexus: reindexed at `3e1c09819`; `detect_changes` against develop: 159 symbols in 103 files,
  13 affected flows, all on the new behaviour paths (`documented_behaviour`, `write_behaviour`,
  `check_behaviour`); no library production code but generated manifests.

## Open
- Under the floor from the stage-2 review (tasks.md open issues): share one load-back between the
  policy step and the converter's check and move `render_files` off `pipeline` (L3-3, L3-4); prove
  TC-2.3-2's pages (L2-2); four markers (L2-3); TC-2.2-3 from a generated folder (L2-5).
- Stage-1 findings still open (tasks.md); the converter's dead `files` plumbing (DD-15).
- `examples/first-api` moves to `rp_policy` when its pinned release reaches 0.33 (DD-16).
- The reference page says "(no workflow file beside the schema)" for a class whose workflow is not
  defined (`templates/.../module.adoc.jinja:59`); with workflows in the model it should say "(no
  workflow of that name)" (a template change, `make generate`; todo in tasks.md).
- Lesson for briefs: builders' narrow checks missed tests outside their edited files (generator
  lane: diagrams folder, hard-rule table, moved loader patch, purity list). A brief that adds a
  rule, a step, a folder or a module names the registry tests that enumerate them.

## Next: stage 3 "the EA drift check and form hints"
1. Stage start: rebase on `develop`, `make reindex` (ask the coordinator for the slot; until one
   announces itself, check `pgrep -f "node.*gitnexus analyze"` is empty), then Wave A: 3.1 (the
   SHACL 1.2 UI draft's terms, lead or a builder with web access) ∥ 3.3 (`--compare`); Wave B: 3.2
   (form hints, after 3.1); Wave C: 3.4 docs; Wave D: 3.5 close.
2. 3.3 edits `uml/adapters/write.py` (`schema_text`), which stage 2 changed (`_recorded`,
   `staged_behaviour`); 3.2 edits `checks/hard.py` and `extensions/shacl.py`. Every task but 3.1
   and 3.4 edits a generator input: own worktree, `make generate` there. Reuse this stage's
   `temp/brief-common.md` pattern (guards word for word, no `sleep`/`tail` waits, the report shape,
   `rules.py load --activity coding --brief` verbatim) and add the registry-test lesson above.
3. Stage 3 closes the epic: the full review (L1, L2, L3 apart, L4 with L5) over the whole change
   (DD-9), then the stage-2 findings worth doing fold in; P-0004 reconciliation before the last
   merge; then section 4 (tell MWBv2's owner, through the owner; tell B6, B7, B11's planners).
