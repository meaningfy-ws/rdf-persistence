> Derives from: EPIC `uml-converter-followups` ([proposal.md](proposal.md#key-decisions), #590). Decisions: DEC-1 to DEC-6, design.md PD-1 to PD-5.

Each task names its decisions and tests ([design.md#test-design](design.md#test-design)) and writes
its failing or guarding test first (R-0003). No golden is refreshed: a task whose golden changes
stops and reports to the lead ([design.md#pd-1](design.md#pd-1)).

**Every building task edits the generator package, an input of all 28 `rp-manifest.json` files.**
Until `make generate` runs, every pytest session in that worktree stops. So each building task
runs in its own worktree (`.worktrees/uml-converter-followups-<task>`, from the stage branch),
runs `make install`, then `make generate` before its first test and again after its last edit, and
commits the regenerated manifests with the code. Only the manifests' `inputs` entries may change;
any other diff under `**/generated/**` stops the task. The lead brings each commit onto the stage
branch. The builder guards of `AGENTS.md` (*Guards for builders*) go into every brief word for word.

## 0. Before stage 1 (lead)

- [ ] 0.1 Branch `refactor/uml-converter-followups` off a fresh `develop`; `git log
  f3f2819b3..origin/develop -- rdf_persistence_generation/uml/` is empty, or the lead reconciles
  [inputs/qa.md#triage](inputs/qa.md#triage) first ([RISK-2](design.md#risk-2)); `make reindex`,
  GitNexus impact on `Context`, `Classified`, `lay_out`, `share`, `split_toolkit` (HIGH or
  CRITICAL to the owner). A failed re-index is recorded as a D- (I-23).
- [ ] 0.2 Comment on #590 (R-0012): the triage, each item planned or dropped with its reason
  ([inputs/qa.md#triage](inputs/qa.md#triage)).

## 1. Stage 1: structure and tests (one PR)

- [ ] 1.1 Guard and map ([PD-5](design.md#pd-5), S3). Layer: tests; no generator file, so no
  `make generate`. Files: `tests/generator/unit/test_uml_context_writes.py` (S3: green on today's
  code; its flagged case proves it can fail), `tests/audit/scenario-map.csv` (the 11 rows of I-16,
  S3's row). Commit alone. Acceptance: S3 green; `make refresh-map` exits 0.
- [ ] 1.2 Constants ([PD-2](design.md#pd-2) I-6, I-7, I-8, S2, S4), after 1.1. Files:
  `packages.py`, `modules.py`, `qea.py`, `convert.py`, `ea_terms.py`, `shapes.py`, `links.py`,
  `multiplicity.py`, `test_uml_packages.py` (S2 first, red), `test_uml_ea_terms.py` (S4 first,
  red: the three marks in `EA_TERMS`, tuple targets read), the map row of S2. Acceptance: S1, S2, S4 green; `PATH_SEPARATOR` and the value `2` defined once under `uml/`.
- [ ] 1.3 Dead state and small shapes ([PD-2](design.md#pd-2) I-9 to I-14, I-21), after 1.2
  (shares `convert.py`). Files: `layout.py`, `convert.py`, `xsd_types.py`, `aggregates.py`,
  `classes.py`, `test_uml_definitions.py`, `test_uml_pass_signatures.py`. First: S1 green on the
  code before. Acceptance: S1 green; `convert.py` holds no `noqa: PLR0913`; `make lint`.
- [ ] 1.4 `ctx.classified` ([PD-3](design.md#pd-3), DEC-3), after 1.3. Files: `context.py`,
  `convert.py`, `classes.py`, `links.py`, `mixins.py`, `roles.py`, `tags.py`, `workflows.py`,
  `xsd_types.py`, `tests/generator/unit/test_uml_roles.py`, `test_uml_context_writes.py` (the
  case `ctx.classified.elements[k] = v` flagged, first). First: S1 and S7 green before.
  Acceptance: S1, S7 and every `test_uml_*.py` green; `Classified`'s seven attributes declared
  once.
- [ ] 1.5 Stage close (lead): `make check-all`, `make check-generated`
  ([design.md#error-matrix](design.md#error-matrix)); GitNexus `detect_changes`; one review pass
  (SMALL); PR into `develop`.

## 2. Stage 2: indexes (one PR)

- [ ] 2.1 Indexes ([PD-4](design.md#pd-4), DEC-4), on `refactor/uml-converter-followups-stage-2`
  from the merged `develop`. Files: `layout.py`, `shared_slots.py`, `toolkit_slots.py`. First: S1
  and `test_uml_aggregates*.py` green on the code before. Acceptance: the same green after;
  `_used_in` gone; one `by_label` per `lay_out`; one `slot_by_uri` per usage in `split_toolkit`.
- [ ] 2.2 Stage close (lead): `make check-all`, `make check-generated`, `detect_changes`, one
  review pass, PR; comment on #590 what each stage did; close #590 when the PR merges.

## Parallel work

`toy-service-without-workarounds` edits `rp_api_entrypoints.yaml` and runs `make generate`;
`batch-class-reads` edits the library's `rdf_persistence/api/services/aggregates.py`. Neither
edits `uml/` or its tests. **Shared generated files:** the 28 `rp-manifest.json` files (this change
rewrites every `uml/` hash; the other rewrites its schema's entries and the API's generated files).
**Rebase rule:** whichever merges second rebases on `develop`; on a conflict in a manifest or any
`**/generated/**` file, take `develop`'s version, finish the rebase, run `make generate` once and
commit the result; `make check-generated` proves it. Never resolve a hash by hand.

## Open issues (R-0012)

- [ ] #590: commented by 0.2, closed by 2.2.

## Roadmap

- [ ] 0.1 · [ ] 0.2 · [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 1.4 · [ ] 1.5 · [ ] 2.1 · [ ] 2.2

## Verification

Builders: their test file, `make lint`, then `make test-changed check-quality` once in the
background, in their own worktree after `make generate`. The lead, per stage: `make check-all`,
`make check-generated`, S1 unchanged, `openspec validate uml-converter-followups --strict`.
