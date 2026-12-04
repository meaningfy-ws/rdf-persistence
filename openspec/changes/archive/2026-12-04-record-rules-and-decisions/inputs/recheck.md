# Re-check of B2's findings against develop (RISK-1 of the review; secondary, never groomed)

The findings were made at `1431881bb`. Re-checked on 2026-12-04 in the worktree
`record-rules-and-decisions` at `a6768f990` (develop after the review's archive, #763). `R/` is
`openspec/changes/archive/2026-12-04-toolkit-critical-review/`. Paths are now; "line" is the line
at `a6768f990`.

Summary: 20 findings re-checked (the DEC-21 todo is F-P2-004). **15 still true**, **2 changed**
(narrower, the work shrinks: F-P2-018, F-P3-009), **3 closed with no work** (F-P2-014 already
met; F-P3-001 and F-P0-016 are `info`, context only). Nothing is fixed in code since the pin.

| Finding | Claim (short) | Now | Evidence now |
|---|---|---|---|
| F-P6-001 | Generation and start-up configuration mixed, no stated rule | still true | `AGENTS.md` principle 2 names LinkML as the single source only; `architecture/generation.adoc:23-35` (O-1) says routes, mapper and repositories are not generated but states no rule for behaviour or W3C forms; `architecture/index.adoc:306-315` lists O-1, O-2 only. Configured at start-up: `api/entrypoints/router.py:1-4`, `collaboration/services/workflows.py:215` (`Workflows.from_files`), `api/entrypoints/service.py:77` (`declined_moves`) |
| F-P2-004 | DEC-21 reversed without record; docs still state it | still true | `docs/modules/ROOT/pages/background/soa/decisions.adoc:49-51` (summary row) and `:397` (`=== Commit policy strict (DEC-21)`); no `commit_policy` in `rdf_persistence`; `DEC-21` absent from `archive/2026-11-13-atomic-commit/proposal.md` |
| F-P2-005 | DEC-37's typed `Person_` over `Field` never built, not recorded as dropped | still true | no `class Field` or `class <Name>_` in `rdf_persistence`; `background/soa/decisions.adoc:507` still reads "*Decided (DEC-37):* the generator emits a typed companion (`Person_`)" |
| F-P2-006 | Decision ids not unique; code cites bare ids | still true | 1,127 `DEC-n`/`PD-n` cites in `rdf_persistence` and `rdf_persistence_generation` `.py` files, 84 with a change id before them (e.g. `provenance/services/provenance.py:1` "message-bus PD-3"); `persistence/services/session.py:1794` "(PD-2, PD-3)" still bare. Docs: 371 cites, 2 prefixed |
| F-P2-007 | ≥ 11 reversals, most not named by the reversing change | still true | archives unchanged; the list is `R/analysis/p2-history.md` § 5 (D1, D4, D6, D7, D10, D11, D16) and row F-P2-007 (four more). `temp/M3/p2-notes.md` named there is not in this worktree: the four extra reversals are re-read from their archived changes in task 1.2 |
| F-P2-009 | Archived changes carry unticked tasks; one ticks a task not done | still true, wider | the eleven lines cited still read as cited (checked one by one); across the archive 30 `tasks.md` files hold 86 unticked boxes, some of them legitimate open todos (R-0012) |
| F-P2-014 | 27 intended capabilities neither built nor declared | already met | `R/analysis/requirements-catalogue.md` holds 28 `historical only` rows (M5 did it); no further work |
| F-P2-018 / Q-04 | Malformed prefix body: 422 delivered, 400 decided | changed | the living spec already reads 422 (`openspec/specs/rp-service-api/spec.md:1759,1775`, `422 invalid-prefix-declaration`; the delta was corrected, `archive/2026-12-02-tenant-prefix-registry/proposal.md:165-166`). Only the decision record is missing: the shape still says 400 (`:66`) |
| F-P3-001 | Specs and code agree (338 of 341) | info, no work | context only |
| F-P3-002 | A spec requirement names a hook the repository does not ship | still true | `openspec/specs/rp-developer-checks/spec.md:108` "Agents' shell commands do not poll" ("The repository's Claude Code settings SHALL run a `PreToolUse` hook"); `AGENTS.md` (Working here): "this repository ships none of its own" |
| F-P3-008 | Requirement altitude varies | still true | `rp-aggregate-store/spec.md:317` "The tenant root is recognised whatever the IRI's type"; `rp-service-api/spec.md:1236` "A collaboration and a session name their tenant"; `rp-service-api` 59 requirements |
| F-P3-009 / F-P1A-029 | P1's module grouping differs from the spec capabilities | changed | the review's own catalogue and backlog already key on the `rp-*` capabilities (the "already met" list of `R/analysis/p8-synthesis.md:119`); what remains is that no living page maps a package theme (`collaboration`, `persistence`, `tenancy`) to the capabilities that specify it. `docs/modules/ROOT/pages/requirements/capabilities.adoc` lists capabilities only |
| F-P3-010 | Public behaviour without spec: tenant listing route, context URL from the service base | still true | tenant listing: `api/entrypoints/router.py:813` → `tenancy/services/tenancy.py:878` `visible_tenants` (one page by IRI with the total); `rp-service-api` mentions "the tenant listing" (`:199`, `:2084`) but no requirement states it. Context URL: `api/entrypoints/kit.py:261` `settings.base` + mount + context file; no requirement states it. Tests exist: `tests/unit/tenancy/test_tenancy.py::test_the_visible_tenants_are_those_the_caller_may_read_paged_by_iri` and others |
| F-P3-013 / Q-06 | No status for a requirement met by a document or a manual step | still true | the status vocabulary lives only in the archived review (`R/design.md` D-4); no living catalogue exists |
| F-P3-014 / Q-07 | `soa-review` beside 25 `rp-*` capabilities | still true | `ls openspec/specs`: 25 `rp-*`, `soa-review`, `README.md`; `requirements/capabilities.adoc:136-138` lists it |
| F-P3-015 | 16 requirements without a scenario-map row | still true, set changed | recount over 343 requirements and 7,062 rows: 16 unmapped, now including `rp-catalogue` "Many aggregates are read by IRI" and `rp-developer-checks` "Every docs link resolves to a page and an anchor" (newer than the pin) |
| F-P0-016 | Path churn undercounts | info, no work | context for P2's counts only |
| F-DOC-002 | Archived changes link four docs targets that do not exist | still true | `archive/2026-11-28-workflow-assignees/tasks.md:27` (3 occurrences of `#_the_gates` / `#_grant_and_prohibit`); `archive/2026-11-28-model-reference-docs/tasks.md:59`; `archive/2026-11-10-tenant-root-loads/tasks.md:64` (`howto/adopt.adoc`); `archive/2026-11-28-aggregate-composition/inputs/consumer-model-rules.md:30` |
| F-P7-013 / Q-16 | Scenario map kept by hand, 63 % at requirement level | still true | `tests/audit/scenario-map.csv`: 7,062 rows; requirement 4,447 (63 %), scenario 1,824, capability 733, none 58; `tests/audit/refresh_map.py`, `make refresh-map` (`Makefile:150`); no `spec` marker in `pytest.ini` |
| F-P1B-021 | Package description omits generator and service kit | still true | `pyproject.toml:14` `description = "Serialisation and triple store persistence (incl. transactions)"` |
| Todo DEC-21 superseded | (F-P2-004) | still true | as F-P2-004 |

## Overlaps found

- `module-size-and-layers` (in flight) edits `AGENTS.md` principle 1, `architecture/index.adoc`
  (~line 523) and `openspec/config.yaml` `context:`, and adds to `rp-developer-checks`. B2 edits
  `AGENTS.md` principle 2, `architecture/index.adoc` § Decisions taken (line 306) and removes a
  different `rp-developer-checks` requirement: different paragraphs, a rebase at most.
- B15 (docs restructure, shaped in parallel) moves `background/soa/` into an Archive section and
  reshapes `requirements/`. B2 edits `background/soa/decisions.adoc` and
  `requirements/capabilities.adoc` in place; whichever lands second rebases.
- No in-flight delta touches the requirements B2 modifies or removes (checked `second-store`,
  `class-hierarchy-parts`, `graphql-read-api`, `fine-grained-access`, `ldes-view`).
