> Derives from: EPIC `record-rules-and-decisions` (proposal.md), backlog row B2 of
> `toolkit-critical-review`. Decisions DEC-1 to DEC-16 are the EPIC's; D-1 to D-7 below are the
> PLAN's. The owner answered Q-04 to Q-07, Q-16, Q-B2-1 to Q-B2-3 on 2026-12-04, all as
> recommended ([inputs/qa.md](inputs/qa.md#owners-answers-2026-12-04-through-the-lead-all-eight-as-recommended)).

## Context

The review closed on 2026-12-04 with 17 backlog EPICs. B2 runs first, beside B1 and B15, because
B10 needs option B written down and every later EPIC writes decisions into the same record that
B2 repairs. The re-check ([inputs/recheck.md](inputs/recheck.md)) found 15 findings still true, two
narrower (the 422 is already in the spec; the review already keys on spec capabilities) and three
closed with no work. Nothing is fixed in code since the pin.

Constraints: archived changes are history (DEC-10); agents' rules change only through the
rulebook, from the owner's words (DEC-9); `module-size-and-layers` owns the layer text; B15 owns
page moves.

## Goals / Non-Goals

**Goals:** an agent reads option B in `AGENTS.md` and the architecture overview; every known
reversal is findable in one table with `<change-id> DEC-n` on both sides; the living specs hold only
toolkit behaviour, with the two missing behaviours declared; every requirement a test proves has a
scenario-map row; three record conventions are rules.

**Non-Goals:** the marker-generated map (DEC-7, own EPIC); a sweep of bare citations (DEC-8); any
archived file edited (DEC-10); new tests; the altitude sweep beyond one requirement (DEC-12).

## Decisions

### D-1. The text of principle 2

`AGENTS.md` principle 2 keeps its first sentences and gains one paragraph (the delivered text may
differ in wording, not in substance):

> **Generate contracts, configure behaviour** (option B, owner 2026-12-03,
> `toolkit-critical-review` P6). The split is about *code*. Generated code is only what a compiler
> or type checker reads: the Python classes, the TypeScript types and, once built, a typed client.
> Everything that says what the server or the UI *does* with a model (routes, validation, payload
> shape, forms, access, workflows) is model-derived *data*, read at start-up by generic code, in a
> W3C form where one fits: SHACL (and SHACL UI hints), JSON-LD contexts and frames, the ODRL
> vocabulary. That data is still generated from LinkML, never written by hand: the first sentence
> of this principle holds for both sides. Today routes and validation already follow it; roles and
> workflows are configured but not yet derived from the model nor in a W3C form (B5, B10). A new
> artefact names which side it is on.

O-3 in `architecture/index.adoc` § Decisions taken says the same in one row and links the P6
paper; `generation.adoc` § The decision (O-1) gains one sentence: "O-1 is the Python half of O-3."
The accepted risk (SHACL 1.2 UI is a Working Draft, F-P4-014) is stated in O-3.

### D-2. The superseded table

On `architecture/index.adoc`, after § Decisions taken: `== Superseded decisions`, columns
*Decision* (`<change-id> DEC-n`, or the change and its no-go when it had no id), *What it said*,
*Superseded by* (`<change-id> DEC-n` or a rule id, written "narrowed by …" when the later change
keeps part of the decision rather than reversing it), *What holds now*. Seed rows, each re-read
from its archived change in task 1.2 before it is written (whether each is a reversal or a
narrowing is settled by that re-read, not here):

| Decision | Superseded by |
|---|---|
| `soa-python-rdf-orm` DEC-21 (commit policy `strict`) | `atomic-commit` (several aggregates commit atomically) |
| `soa-python-rdf-orm` DEC-37, typed query half | `record-rules-and-decisions` DEC-4 (dropped) |
| `generator-package`: generator tests on every PR | `ci-minimal-gate` DEC-2 (nightly) |
| `test-lanes`: no-go on `pytest-testmon` | `agent-test-control` |
| `test-lanes` DEC-5, `agent-test-control` DEC-5, DEC-6 (`make test-changed` as task gate) | rule P-0049 |
| `aggregate-validators`, `aggregate-guards`: no query API on the reader | `consumer-write-rules`, `write-rule-hidden-matches` |
| `toy-service-without-workarounds`: no opt-out of move routes | `workflow-route-control` |
| `release-pipeline`: `VERSION` deleted | `align-project-setup` DEC-3 |
| `tenant-dump-restore` DEC-7 | `schema-migrations` |
| `technical-models` DEC-4 | `target-kind-from-the-model` |
| `thematic-structure` DEC-2 | `domain-model-per-theme` |
| `uml-to-linkml` D-5, D-12 | `generator-module-cycles`, `langstring-support` |
| `tenant-prefix-registry`: malformed body 400 | `record-rules-and-decisions` DEC-3 (422) |

The layer reversal (`toolkit-v1-foundation` PD-1) is not added: `module-size-and-layers` records
its own. A row that the re-read cannot confirm is left out and listed in the PR body.

### D-3. The three rules (DEC-9)

The owner's words (Q-B2-2, 2026-12-04, "as written"): "cite decisions as `<change-id> DEC-n`; a
change names what it reverses; tick or strike every box before archive". That "as written" is the
owner's approval of the three rules' wording: it stands in for the rule card, so no
`rule-learner` draft or card follows. Each rule note carries those words as its `source`. The
lead writes the three through `rules.py` (task 1.5); a builder never does; the PR still shows
them to the owner. The `do:` text of each, in the rulebook's form:

1. When citing a decision in code, docs or a change: write `<change-id> DEC-n` (or `PD-n`, `D-n`);
   a bare id only inside the change that defines it.
2. When a change reverses or narrows an earlier decision or no-go: name it as
   `<change-id> DEC-n` in the change's Key decisions, and add its row to the superseded table.
3. Before archiving a change: every task box is ticked, or struck with the reason and where the
   work went.

### D-4. The archive ledger (DEC-10)

`inputs/archive-ledger.md` in this change: one row per item of F-P2-009 (the eleven cited lines,
plus any other unticked box in the 30 files that is not an R-0012 open todo) and F-DOC-002 (the
four dead targets). Columns: archived file and line, what it says, what happened (PR or commit that
did it, or "moved to <issue or change>", or "not done"), source of that answer (`git log`, PR, the
later change). An item the builder cannot settle reads "unknown" with what was searched.

A box is an open todo (R-0012), not a missed step, when it sits under a heading named "Open
issues", "Follow-ups" or "Todos" and says why; those are left out of the ledger. Every other
unticked box, and every ticked box whose text says it was not done, gets a row.

### D-5. Scenario-map rows (DEC-16)

After the deltas, 12 of the 16 unmapped requirements remain (the hook and `soa-review` leave),
plus the two ADDED ones. For each: a test that proves it gets a row at `requirement` or
`scenario` level, `confidence` and `evidence` filled as the map's other rows are. The ADDED
scenarios map to these existing tests (the event envelope's `tests/unit/events/test_events.py`
is not one of them: it tests another path):

| ADDED scenario | Tests |
|---|---|
| a page of the tenants, by IRI | `tests/unit/tenancy/test_tenancy.py::test_the_visible_tenants_are_those_the_caller_may_read_paged_by_iri` |
| an outsider sees nothing | `test_tenancy.py::test_a_tenant_the_caller_has_no_grant_in_is_not_visible`; route level, its prohibition variant: `tests/unit/api/test_allowed_actions_adversarial.py::test_a_prohibition_of_read_on_the_tenant_refuses_the_read_and_the_listing_hides_it` |
| a global role sees every tenant | `test_tenancy.py::test_a_global_role_sees_every_tenant` |
| a tenant being deleted is not listed | `test_tenancy.py::test_a_tenant_being_deleted_is_not_visible`; route level `test_allowed_actions_adversarial.py::test_a_tenant_being_deleted_is_gone_from_the_listing_and_the_read` |
| a filter or a sort is refused | `tests/unit/api/test_listing_routes_read.py::…::test_the_tenant_listing_takes_only_limit_and_offset`, `tests/unit/api/test_listing_routes.py::test_the_tenant_listing_still_refuses_a_contains_filter` |
| the link is the base and the context file | `tests/unit/api/test_router.py::test_plain_json_points_at_the_context_by_a_link_header` |
| a mounted service | `tests/unit/api/test_router_hardening.py::test_the_link_header_includes_the_prefix_the_service_is_mounted_under` |
| a forged Host header | `test_router_hardening.py::test_the_link_header_of_a_listing_does_not_follow_the_host_header` |

The one-query cost of the listing (`test_router_hardening.py::test_listing_tenants_costs_the_same_queries_however_many_there_are`)
is one of F-P3-010's internal guarantees and stays unspecified (DEC-13). If a scenario has no
test, the requirement's text is narrowed to what is tested, or a todo goes to B3. Rows naming
"The tenant root is recognised whatever the IRI's type" are re-keyed to its parent.

### D-6. One stage, lead-heavy

SMALL: one stage, one PR. The rule step (1.5), the docstring (1.6) and the close (2.1 to 2.3) are
the lead's; 1.1 to 1.4 are docs and CSV work for one builder per task, in one wave. Review set for
SMALL: one review pass plus the checker
([`develop/agents.adoc`](../../../docs/modules/ROOT/pages/develop/agents.adoc)).

### D-7. The altitude paragraph and the theme column

The paragraph for `openspec/specs/README.md` (DEC-12):

> **Altitude.** A requirement states one behaviour a caller (a consumer, a client, an operator)
> can observe. A detail of that behaviour (a type it accepts, a single edge case) is a scenario of
> the requirement, not a requirement of its own. A requirement with no natural parent stays as it
> is. Grooming moves a detail under its parent with a MODIFIED and a REMOVED delta, never by hand.

The theme column of `requirements/capabilities.adoc` (DEC-14), headed *Package themes*, names for
each `rp-*` capability the `rdf_persistence` or `rdf_persistence_generation` sub-packages whose
code it specifies, taken from the `rp- spec` column of the review's catalogue
(`archive/2026-12-04-toolkit-critical-review/analysis/requirements-catalogue.md`) and the row
F-P3-009 of `p3-declared.md` (for example `rp-tenancy`: `tenancy`, `persistence` (session);
`rp-messages`: `provenance`). A capability with no package (`rp-release`,
`rp-developer-checks`) reads "none (process)".

## Algorithm / approach

1. Stage start (0.1): rebase, repeat the re-check for the edited files, `make reindex`.
2. Wave A, in parallel: principle and O-3 (1.1); superseded table and study page (1.2); spec
   deltas confirmed against the code and the map rows (1.3); the ledger (1.4).
3. Lead: rules through the rulebook (1.5); description and docstring (1.6).
4. Lead: open-issue todos, then the review pass and its fixes, then the archive in the same PR
   (deltas merge into `openspec/specs/`, `soa-review` folder deleted), `make check-all`, PR.
   Nothing in the change is edited after its archive (DEC-10).

Idempotency: every edit is text; re-running a task re-applies the same text. The archive step runs
once; a failed archive is redone from the branch.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Fix a box or link inside `openspec/changes/archive/` | write its ledger row | DEC-10 |
| Write a `docs/rules/` file by hand | the rulebook, from the owner's words | DEC-9, repository rule |
| Rewrite bare citations met in passing | leave them; only new or edited cites | DEC-8 |
| Restate the layer direction in principle 2 | leave it to principle 1 and `module-size-and-layers` | overlap |
| Write O-3 as a design of SHACL UI or the policy file | state the rule and today's state | B5, B10, B11 own the design |
| Map a requirement to a test that does not prove it | narrow the text or file a B3 todo | a wrong row hides the gap |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| B15 has moved `background/soa/decisions.adoc` or `requirements/capabilities.adoc` before 1.2 or 1.3 | the path is gone at the rebase (0.1) | edit the page at its new path; the task's substance is unchanged |
| A superseded-table row cannot be confirmed from the archive | task 1.2 re-read | leave it out, list it in the PR body |
| `soa-review/spec.md` is left with no requirement after archive | `openspec validate --all --strict` in `make check-quality` | delete the folder in the archive commit |
| Scenario-map rows name the removed tenant-root requirement | `make check-map` (strict, in `make check-all`) | re-key them in the archive commit (D-5) |
| An ADDED requirement states less than the code does (a behaviour found in 1.3 that no scenario names) | task 1.3 reads the route and its tests | add the scenario when a test proves the behaviour; else leave it out and name it in the report |
| An ADDED requirement states more than the code does | task 1.3 reads the code and its tests | narrow the text to the code; a real gap becomes a B3 todo, never a code change here |
| A docs xref breaks (new section, removed row) | `make check-docs` | fix the link in the same task |
| `module-size-and-layers` or B15 merges first and conflicts | rebase on develop | re-apply in place; neither owns the paragraphs B2 edits |
| `CLAUDE.md` gains text by mistake | `make check-bindings` | revert; B2 edits `AGENTS.md` only |
| `rules.py` refuses a rule note, or finds an active rule that already says it | its exit status and message (task 1.5) | fix the refused field and run it once more; on an overlap, `confirm` or `update` the existing rule instead of adding one, and name it in `develop/agents.adoc` |

## Risks / Trade-offs

- **RISK-1** (outside the work: develop moves). Likelihood medium, impact low. The re-check is
  repeated for the files B2 edits at stage start (task 0.1).
- **RISK-2** (who is hurt: agents in later EPICs). If O-3 is worded loosely, B5, B10 and B11 read
  it differently. Mitigation: D-1 text, cold read in the review pass. Accepted residue: the
  wording of W3C forms will tighten as those EPICs land.
- **RISK-3** (what we accept). Bare citations stay ambiguous in old code (DEC-8); the hand map stays
  coarse until the marker EPIC (DEC-7).
- **RISK-4** (parallel work). B15 moves `background/soa/` and reshapes `requirements/`; B2's edits
  ride along with the move. Whichever merges second rebases.

## Test design

No new test (No-gos). The change is checked by: `openspec validate record-rules-and-decisions
--strict` (shaping and after each delta edit); `make check-quality` (docs xrefs, spec validation,
bindings) per task; `make check-all` once before the PR (strict map); a grep that
`background/soa/decisions.adoc` marks DEC-21 and DEC-37 as superseded or dropped; the review pass
cold-reads principle 2 and O-3. The ADDED and MODIFIED scenarios are proven by the existing tests
named in D-5.

## Open Questions

None. Q-04 to Q-07, Q-16, Q-B2-1 to Q-B2-3 are answered ([inputs/qa.md](inputs/qa.md)).

## Delivery decisions

Taken by the lead in the epic session of 2026-12-04 (R-0007); the owner may overrule any.

- **D-8. The archive is its own PR.** The owner's session brief: the stage PR ends with the
  hand-over note, then `openspec archive` runs in a second PR. This overrides 2.3's "in the
  branch" and "the owner merges": the lead merges each PR on green CI (`gh pr merge --merge
  --admin`, the owner's grant for this change only). Consequence: until the archive the two ADDED
  requirements and the folded tenant-root requirement are not in `openspec/specs/`, so the strict
  `make check-map` would refuse rows naming them; their map rows and the re-key go into the
  archive PR, with the `soa-review` folder's deletion.
- **D-9. Review set: one pass, no checker.** The owner's session brief names one review pass for
  SMALL, which is `epic-delivery`'s SMALL set; D-6's "plus the checker" is dropped. The stage's
  `make check-all` and CI are the check.
- **D-10. Tasks 1.1 and 1.2 go to one builder, in that order**: both edit
  `architecture/index.adoc`; 1.3 and 1.4 run beside it on disjoint files.
- **D-11. P-0055 is scoped to planning, delivery and writing, not coding**: `rules.py` warns that
  `activity:coding` already holds more than 30 active rules; code written in an epic is under
  `activity:delivery`.
- **D-12. Impact after the index rebuild.** The shared GitNexus index was being rebuilt from
  scratch by another session at stage start, so `make reindex` was stopped and the one impact
  check (the docstring of 1.6) runs after its notice.

### Review findings (one L2+L3 pass, 7 findings, none Critical)

Accepted and fixed by the lead as light chores: W1 (tasks 2.2 and 2.3 now read as D-8 and D-9
decide), W2 (principle 2 and O-3 name roles and workflows as the one known exception until B5 and
B10, so the rule and today's state no longer read as a contradiction), S6 (the backlog row reads
"stage delivered"). Under the floor, not fixed:

- W3: "configure behaviour" could be read as hand configuration; the body says the data is
  generated, and the heading is the owner's (D-1).
- W4: "a new artefact names which side it is on" names no place; the EPICs that add one (B5, B10,
  B11) settle it.
- W5: O-3 repeats principle 2 near word for word; D-1 asked for both, a later docs pass may
  shorten one.
- S7: `agent-test-control` DEC-6 (seeded in D-2) is not a reversal (the builder guards still hold
  in `AGENTS.md`), so it has no row; named in the PR body.
