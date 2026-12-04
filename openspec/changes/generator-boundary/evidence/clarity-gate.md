# Clarity gate of generator-boundary

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`. Acceptance at 8.8 or above (R-0005). At most two runs; run 2
reads only the gaps run 1 listed.

run 1, 2026-12-04, 8.85/10, pass under R-0005 (planner's own score)
run 2, 2026-12-04, 8.70/10, fail (fresh reviewer, independent of the planner; `ast` call-graph
scan of `schema_structure.py` at `532a41fe7`)
fold-in, 2026-12-04: every item of run 2 verified in the code at `532a41fe7` by the planner (its
own `ast` call-graph scan of the module and of both packages' imports from it) and folded in
(table below).
run 3, 2026-12-04, 9.3/10, pass (the same fresh reviewer re-scored the fold-in at the lead's
request; it confirmed the split 17/16/68, the closure holding both ways, and that 68 staying names
is right, its earlier 45 being the old table's remainder). Its three non-blocking gaps folded in:

| # | Gap | Fix |
|---|---|---|
| N1 | D-8 vs D-5: with `--out` a target's Python folder (TC-2.1-10), the converter would ask to delete the policy file `rp-generate` wrote | D-8 and the rp-uml-import text skip files an `rp-manifest.json` in `--out` records as outputs; TC-2.4-7 |
| N2 | D-1: a re-exported constant has no `__module__` | D-1 also parses the allowed module with `ast` and refuses a name it imports from an unlisted library module; TC-1.1-10b |
| N3 | D-2: the shim's import of `served_structure.py` | D-2: imported lazily inside `__getattr__` |

Also reworded in D-2: 68 is correct; 45 was the old table's remainder.

## Run 2 (fresh reviewer): 8.7, fail. Items and fixes

| # | Item (kind) | Verified | Fix |
|---|---|---|---|
| B1 | D-2's table breaks its own rule: staying names call names it moved to the generator, library-only names call generator names, staying names call library-only names (blocker) | yes: the planner's call-graph scan (L = closure of library imports, G = closure of generator imports) reproduces it; e.g. `generation_view` → `apply_defaults` → `is_toolkit_schema` (`schema_structure.py:595`, `:583`), `aggregate_keys` → `is_scoped`, `holds_text` → `holds_iri` | D-2 rewritten from the graph: stay = L ∩ G (57 functions, 11 constants; checked closed under calls), `served_structure.py` = L − G (16 public, 151 lines; calls no generator name), `schema_reading.py` = not L (17 public, 119 lines); counts restated in proposal (Why, DEC-3, What Changes) and recheck.md; TC-1.3-1 checks only the moved names; TC-1.3-3, TC-1.4-5 added. The reviewer counted 45 staying public names, the scan 68 (57 + 11 constants): a counting difference, the rule is the same |
| B2 | `technical_checks.py:33` imports the facade to read `__all__`, a third breach (blocker) | yes: `technical_checks.py:31-35` `_exported_names` | D-1 `FACADE_READERS`; D-3 row; TC-1.1-8; DEC-1 |
| G1 | Stage rule pathspec misses recorded outputs outside `generated/` | yes: 9 `docs/modules/ROOT/partials/model/*.mmd`, `rdf_persistence/model/migrations/schema.lock.json` (and a fixture's `migrations/schema.lock.json`) | stage rule: every manifest's recorded `outputs` hashes unchanged; only manifests differ |
| G2 | D-1 bypasses: `from pkg import mod`, re-exported names, dynamic imports | yes: `import_module` at `testkit/__init__.py:31`, `testkit/conformance.py:89`, `checks/importable.py:51` | D-1 three bypass rules, `DYNAMIC_IMPORTERS`; TC-1.1-9 to -12; error rows |
| G3 | D-8 upgrade trap: `_stale_files` stops reporting old roles and workflow files, then DEC-6 fails the next `rp-generate` | yes: `uml/adapters/write.py:62-67` report them only when the run writes one | D-8: always reported as `stale-file`, "delete it"; how-to and changelog (2.6); TC-2.4-6; rp-uml-import scenario "files an earlier conversion wrote" |
| G4 | D-9 `--compare`: name the renderer; report orphaned modules | yes: `write.py:190` `yaml_dumper.dump(schema, …)`; `_stale_in` pattern `<root>_*.yaml` at `:63` | D-9: shared `schema_text(schema)`; `extra <path>`; DEC-8, spec scenario "an orphaned module", TC-3.3-8, error row |
| G5 | D-6 dump form and an empty `agents` | yes (enums and `[]` would leak) | D-6: `model_dump(mode="json", exclude_none=True)`, `agents` popped when empty; TC-2.2-1 |
| G6 | proposal Impact silent on the one regeneration | yes | Impact: "Every consumer, once" (RISK-11) |

## EPIC readiness (lightweight, before the PLAN)

Problem stated with evidence (Why); appetite named; no-gos present; every key decision a `DEC-`
with its rejected alternative; the four open questions marked as assumptions, not left silent.
Pass.

## Attack before the gate

Counterexamples found and folded in before run 1:

| # | Counterexample | Fold |
|---|---|---|
| A1 | A target whose Python folder is the schema's folder writes its policy file there; the next run would refuse it as a hand-written file beside the schema | D-5 exempts a file the target's own manifest records as an output; error row; TC-2.1-10; rp-generation requirement text |
| A2 | The converter dumps the schema; a dumper that writes the short annotation form would produce a schema LinkML cannot load | spiked: LinkML's dumper keeps `tag`/`value` and the dump reloads (recheck.md); TC-2.4-5 pins it |
| A3 | The drift check compared the report, which may hold the `.qea` path and differ per machine | D-9, DEC-8 and the spec compare the LinkML schema files only |
| A4 | The conformance testkit imports `api.services.shacl`, which B5 moves; stage 1 may start before B5's move | D-1 names both entries by B5's state |
| A5 | `library_interface.py` imported by `manifest.py`, which must import no `linkml` | D-1: standard library only |
| A6 | The fixture's roles and workflow files would sit beside an annotated schema and fail the run | 2.5 deletes them and points the seven tests at the generated files (table "Tests moved") |
| A7 | Five new manifest inputs make every consumer's manifests stale after upgrade | RISK-11; changelog in 2.6 |
| A8 | Moving library-only names breaks the two deep imports the user docs show | D-2: facade export and a one-release shim for exactly those two; RISK-5 for the rest |
| A9 | `lock.py`'s `term` could be swapped for rdflib's `n3()` to drop a reach; `term` escapes and refuses, `n3()` does not | kept; `core.domain.sparql` joins `READING` |

## Run 1 (planner)

| # | Checklist item | Result |
|---|---|---|
| 1 | Actionable | every task names files, layer, test file, the test that fails first, acceptance |
| 2 | Current, not aspirational | facts re-checked at `532a41fe7` (recheck.md); B2 and B5 marked planned, not delivered |
| 3 | Single source | decisions in proposal (DEC) and design (D), tasks link them |
| 4 | Assumptions visible | the four questions answered by the developer (qa.md), each cited by its DEC; RISK-8 names the unrecorded transitive inputs |
| 5 | Grounded claims | counts and lines from grep and `ast` scans, two spikes |
| 6 | Error handling | error matrix, 21 rows |
| 7 | Examples | three worked examples (LARGE) |
| 8 | Structure | stages, waves, roadmap, open issues |
| 9 | Deep links | D-n anchors, file:line |
| 10 | Test coverage | TC tables for 1.1 to 1.4, 2.1 to 2.4, 3.2, 3.3; spec scenarios for each ADDED requirement |
| 11 | Moved tests named with their lane | table "Tests moved or rewritten" |
| 12 | Risks | RISK-1 to RISK-11 with likelihood, impact, mitigation or acceptance |
| 13 | MECE | the four import kinds of D-1 are disjoint and cover every scanned import; the D-2 rule sends each name to exactly one place |

| Criterion | Weight | Score |
|---|---|---|
| Actionability | 0.25 | 9 |
| Specificity | 0.20 | 9 |
| Consistency | 0.15 | 8.5 |
| Structure | 0.15 | 9 |
| Disambiguation | 0.15 | 8.5 |
| Reference clarity | 0.10 | 9 |
| **Weighted** | | **8.85** |

Gaps left, each accepted under R-0005 and visible in the PLAN:

- The SHACL 1.2 UI terms are not named: task 3.1 reads the draft and fills `FORM_TERMS`; the
  `rp:` fallback is fixed (the owner's accepted risk, F-P4-014).
- D-2's table comes from a name search; each builder confirms with Serena and the rule decides a
  misclassified name.
- (Closed 2026-12-04) The four answers came back as assumed (Q-02 (c), Q-B10-1 to -3 (a)); no
  re-shape, the score stands.

No accepted `DEC-` below 8.8. Scenario sign-off by the developer is pending (the lead's).
