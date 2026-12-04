# Clarity gate log

- run 1, 2026-12-04, 8.6/10, fail
- run 2, 2026-12-04, 9.0/10, pass (read only the gaps of run 1)

Planner's own gate (the shaping member, after the owner's answers of 2026-12-04 were folded in),
not a fresh reviewer's: by `openspec/changes/README.md` the PLAN reads "gated" only once a fresh
reviewer scores it. Accept line: 8.8 (R-0005).

## Run 1 (`design.md` + `tasks.md`, SMALL)

| Criterion | Weight | Score | Note |
|---|---|---|---|
| Actionability | 0.25 | 9 | every task names its files and its acceptance |
| Specificity | 0.20 | 8.5 | the altitude paragraph, the theme column's content, the todo-or-step test of the ledger and the backlog's location for the marker EPIC were not stated |
| Consistency | 0.15 | 8.5 | the close archived the change before the todos and the reconciliation that edit it (against DEC-10); one error row and task 0.1 still spoke of pending answers |
| Structure | 0.15 | 9 | tables for the superseded seed rows, anti-patterns, errors |
| Disambiguation | 0.15 | 8.5 | the builder ban on `docs/rules/` read as a ban on the lead too; "unticked box" did not separate an open todo from a missed step |
| Reference clarity | 0.10 | 7.5 | tasks cited D-n without `design.md#d-n` anchors (checklist item 12) |

Weighted: 2.25 + 1.70 + 1.275 + 1.35 + 1.275 + 0.75 = 8.6. Minimums for SMALL met: 6
anti-pattern rows (3), 9 error rows (3), worked examples D-1 and D-2 (1).

## Gaps folded in (one pass)

- D-7 added: the altitude paragraph's text and the theme column's source and form.
- D-4: an open todo is a box under "Open issues", "Follow-ups" or "Todos" that says why; every
  other unticked box, and a ticked box that says it was not done, gets a ledger row.
- Close reordered: todos (2.1), review and reconciliation (2.2), then archive, `make check-all`
  and PR (2.3); the algorithm's step 4 says the same.
- Task 2.1 names where the marker EPIC goes: a row in `openspec/changes/README.md` § The backlog.
- Preamble: nobody edits the archive; only the lead writes `docs/rules/` through `rules.py`.
- Every task now links its D-n anchor (`design.md#d-1-…` to `#d-7-…`, `#error-matrix`).
- Stale text replaced: task 0.1 is the stage start (0.0 records shaping); the "owner answers
  differently" row became "B15 moved the page"; the rulebook row became "`rules.py` refuses or
  finds an overlap".

## Run 2 (the gaps only)

| Criterion | Weight | Score |
|---|---|---|
| Actionability | 0.25 | 9 |
| Specificity | 0.20 | 9 |
| Consistency | 0.15 | 9 |
| Structure | 0.15 | 9 |
| Disambiguation | 0.15 | 9 |
| Reference clarity | 0.10 | 9 |

Weighted: 9.0, pass.

## Left open, by design (held by a task, not by the PLAN text)

- The superseded seed rows of D-2 are re-read from their archives in task 1.2; an unconfirmed row
  goes to the PR body.
- The wording of the two ADDED `rp-service-api` requirements is confirmed against the code in
  task 1.3 and narrowed if the code says less.

## Fresh reviewer (2026-12-04)

Read `proposal.md`, `design.md`, `tasks.md`, the four spec deltas, `inputs/qa.md`, the planner's
runs above, `AGENTS.md`, and checked the PLAN's claims in the worktree (code, tests, docs anchors,
the scenario map). The owner's answers are not reopened.

### Claims confirmed

- 16 living requirements have no scenario-map row (script over `openspec/specs/*/spec.md` against
  `tests/audit/scenario-map.csv`); after the hook and the three `soa-review` requirements leave,
  12 remain, as D-5 says.
- `session.py:1794` reads `(PD-2, PD-3)` in `commit`'s docstring; the module docstring cites
  other PD ids, so the cite is ambiguous as F-P2-006 says.
- `background/soa/decisions.adoc`: DEC-21 summary row at `:49-51`, `=== Commit policy strict` at
  `:397`, DEC-37 at `:505-508` (the task says `:507`; close enough to find).
- `architecture/index.adoc` § Decisions taken (`:306`) holds O-1 and O-2; `generation.adoc`
  § The decision (O-1) (`:23`); `develop/agents.adoc` § Habits (`:211`); `capabilities.adoc` has
  the `soa-review` row (`:136`); `config.yaml` "Decisions so far" (`:14`).
- The MODIFIED `rp-aggregate-store` block carries the living text plus the folded rule and
  scenario, unchanged; the REMOVED blocks name requirements that exist verbatim.
- The tenant listing is `router.py:801` and `tenancy.py:878` (`visible_tenants`).

### Attack findings

| # | Where | Finding | Fix |
|---|---|---|---|
| F1 | `specs/rp-service-api/spec.md` (context URL requirement); D-5; task 1.3 | The REST `Link` header is built from `settings.base` (`kit.py:261`), the IRI base, which is required: there is no "no public URL configured" case for it. The fallback to `/` belongs to the **event** envelope's `context_link(settings.public_url, prefix)` (`kit.py:336`). The ADDED text and its second scenario describe the event path, not the `Link` header, and D-5 maps the requirement to `tests/unit/events/test_events.py`, which tests the event helper. | Rewrite the requirement in the PLAN now: the `Link` context URL is `settings.base`, then the mount path, then the context file, never the `Host`; drop the "no public URL" scenario (or make it a separate event-envelope requirement, which DEC-13 does not ask for). Map it to `test_router.py` (`test_plain_json_points_at_the_context_by_a_link_header`) and to the mount test in `test_service_kit.py` if one exists; the `Host` scenario has no test seen, so it is a B3 todo or is dropped. Take `test_events.py` out of D-5. |
| F2 | `specs/rp-service-api/spec.md` (tenant listing); D-5 | The scenarios do not match the tests D-5 names: no test lists with `limit` 2 under a global role over three tenants, and "member of A, no role on B" is not the shape of `test_a_tenant_the_caller_has_no_grant_in_is_not_visible`. The requirement also omits two things the code does: a tenant being deleted is not listed (`test_a_tenant_being_deleted_is_gone_from_the_listing_and_the_read`), and a filter or a sort key is refused (`router.py:805`). The tests D-5 names are service-level; route-level ones exist in `tests/unit/api/test_allowed_actions_adversarial.py` and `test_router_hardening.py:306`. The error matrix covers only an ADDED text that says *more* than the code. | Write the scenarios to the tests that exist (paged by IRI with `total` 3; outsider sees nothing; global role sees all); add "a deleting tenant is not listed" and "a filter or sort is refused (400 problem)" as scenarios or state they stay unspecified; add the route-level tests to D-5. One error-matrix row: "ADDED text says less than the code" → add the scenario if a test proves it, else leave it out and name it in the report. |
| F3 | D-1 versus `AGENTS.md` principle 2's kept first sentence | Principle 2 keeps "Every model artefact is generated from the LinkML schemas", while the new paragraph says "Generate only what a compiler or type checker reads". SHACL shapes, the JSON-LD context and frames are generated files today, and they are the "configuration". A builder or a later EPIC can read the two as contradictory (RISK-2 in action). | In D-1 say the split is about *code*: generated code only for contracts; behaviour is model-derived *data* (itself generated from LinkML, never hand-written) read at start-up. One clause in the paragraph settles it. |
| F4 | task 2.1, "`openspec/changes/README.md` § The backlog" | No such section: the file has `## The backlog, in order (reshaped 2026-11-12)` with nine dated wave subsections, and none holds the review's B1 to B17. A builder or the lead cannot tell which table gets the row or its columns. | Name the exact heading and table (or say "a new `### The review's backlog (2026-12-04)` subsection with columns …"), or point to where B1 to B17 are listed now. |
| F5 | task 1.5, D-3 versus Q-B2-2 (a) as asked | Option (a) said the rules are "drafted by `rule-learner` … approved on the rule card and merged by PR". The PLAN goes straight to `rules.py` with "the owner sees them in the PR". The rule-card step is dropped without a decision. | Add to 1.5: draft through `rule-learner`, show the one rule card to the owner, write only what is approved through `rules.py`; or record that the owner's "as written" stands as the approval. |
| F6 | D-2 seed row "`tenant-dump-restore` DEC-7 → `schema-migrations`" and others | Rows are seeded without what each said or what holds now; task 1.2 re-reads them, and an unconfirmed row goes to the PR body. Acceptable for SMALL, but some seeds may be narrowings rather than reversals (`soa-python-rdf-orm` DEC-21 → `atomic-commit` is one to check: not verified here), and the table has no way to say so. | In 1.2's accept, say a narrowing reads "narrowed by" in *Superseded by*, so the table does not overstate. |

Minimums for SMALL hold: 6 anti-pattern rows, 9 error rows, worked examples D-1, D-2, D-7.

### Scores

| Criterion | Weight | Score | Note |
|---|---|---|---|
| Actionability | 0.25 | 9 | every task names files and acceptance; F4 leaves one location open |
| Specificity | 0.20 | 8.5 | F1 states the wrong source and fallback; F4 |
| Consistency | 0.15 | 8.5 | F1, F2: delta scenarios and D-5 test mapping disagree with the code; F3 |
| Structure | 0.15 | 9 | tables for seed rows, anti-patterns, errors, scores |
| Disambiguation | 0.15 | 9 | open todo versus missed step is clear; F5, F6 small |
| Reference clarity | 0.10 | 9 | deep anchors throughout; F4 points to a heading that does not exist |

Weighted: 2.25 + 1.70 + 1.275 + 1.35 + 1.35 + 0.90 = **8.825**.

### Verdict

**Accepted** (8.8 to 8.99, R-0005): fold F1 to F6 in without a re-run. F1 is the one that matters:
as written, the ADDED context-URL requirement specifies the event path under the REST header's
name, and task 1.3's narrowing alone would not drop the false scenario because D-5 hands it a test
(`test_events.py`) that seems to prove it.

Folded in by the planner (2026-12-04): F1 to F6.
