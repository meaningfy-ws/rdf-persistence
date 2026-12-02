# Seed: review-floor-sweep

Secondary input, never groomed. The eight issues as fetched on 2026-12-01 into the main checkout's `temp/issues/<n>.md` (body and comments), copied verbatim below. Source: GitHub issues of meaningfy-ws/rdf-persistence.

---

<!-- source: issue #620, fetched 2026-12-01 -->

# #620 chore: close the review findings left by tooling-and-changelog-hygiene
created 2026-12-01T00:57:45Z

## Why

The review of `tooling-and-changelog-hygiene` (PR #619) left four findings under the floor: none
breaks a check today, each makes the developer tooling harder to trust or to change.

## What

- [ ] **A fixer case with a link after an inline code span** (`tests/unit/tooling/test_check_docs.py`,
  `docs/tools/check_docs.py` `spec_links`). Every fixer case puts the link before any code span on
  its line. The offset arithmetic over code spans (`part_at`) reads right but is untested: were it
  wrong, `make fix-spec-links` would rewrite the wrong characters of a spec. Add one case,
  `` `x` [a](../../../../docs/a.adoc "t") ``.
- [ ] **`check_changelog` does four checks in one function and parses the sections twice**
  (`docs/tools/check_docs.py`): `top` comes from a second regex though `changelog_sections` already
  parsed the sections, and `\[Unreleased\]` is hard-coded beside the `UNRELEASED` constant. Use
  `sections` for `top` and extract the repeated-heading check.
- [ ] **`_check_main` parses the map a second time to count rows** (`tests/audit/refresh_map.py`):
  let `check` return the row count, or pass the parsed rows in. `refresh` still reads through
  `read_map` (design DD-2 of the change, kept for the over-long-row case).
- [ ] **The directory-link case of `test_a_too_deep_spec_link_is_reported`** (`[a](../../../docs)`)
  is another equivalence class (a link naming no file) than the scenario its row names; move it or
  drop it.

## Trace

Refs: tooling-and-changelog-hygiene DD-12 (W4, S5, S6, S7), #584



---

<!-- source: issue #608, fetched 2026-12-01 -->

# #608 docs: tidy the cascade's docstrings, how-to and spec after cascade-refusals-docs
created 2026-11-30T23:35:12Z

Follow-up of `cascade-refusals-docs` (#572): the review findings and cold-read remarks left under the floor (one review pass, only Critical findings fixed). Each is small; none changes behaviour. They are recorded in that change's `design.md`, *Under the floor*.

## Code docs

- [ ] `ReferenceCollections.delete_cascade` (`rdf_persistence/collaboration/services/reference_collections.py`): the docstring says "a member that is already gone is skipped" with no moment, and its `Conflict` entry omits "or was removed". The how-to and the spec now state the moments: a member removed before the cascade added its removal to the request is skipped; one removed after that is a `Conflict` naming it.
- [ ] `_alike_nested_versions`: the docstring summary spans two lines; make it one line, with the PD-14 rule in the body.

## The collections how-to (`howto/reference-collections.adoc`)

- [ ] "Only 400 and 413 add a `detail`" is false for step 3's 422 `invalid-body`, which is in `_EXPLAINED` but unreachable over the route. Say "of the reachable answers", or drop the 422 from the row.
- [ ] `If-Match: *` reads the current version (`negotiation.matched_version`), so a missing collection is 404 before step 5. The route-order list and the stale-version note do not say so.
- [ ] Step 5's 400 and 404 are answered by the route first (the class check, `_require_stored`); the table gives them statuses without saying so.
- [ ] `Conflict.iris` and "no version explains the refusal" (step 15) are used without an introduction.
- [ ] The `checked_target` sentence sits inside the `members` paragraph (l.149); move it to a sentence of its own.

## Spec

- [ ] `rp-reference-collections`, the cascade requirement: the skip moment has no scenario of its own (its tests, `test_a_member_that_is_already_gone_is_skipped` and `test_a_member_that_goes_after_the_heads_is_skipped_too`, map to the requirement); add one, and fix the stray line break in the requirement text ("deleted. A / refusal").



---

<!-- source: issue #607, fetched 2026-12-01 -->

# #607 test: tighten the transition route tests and docs left under the floor
created 2026-11-30T23:29:06Z

The review of PR #606 (`toy-service-without-workarounds`, lenses L2 and L3) raised no Critical
finding. These eight were left under the floor (design.md, *Delivery decisions*, "Under the
floor"); each is small and none changes what the routes do.

## Tests and the scenario map

- [ ] **The "another class" tests store nothing at the IRI they ask.**
  `tests/unit/api/test_transition_route.py` (`test_a_move_to_an_iri_of_another_class_is_not_found`)
  and `tests/unit/api/test_transitions_route.py` (`test_an_iri_of_another_class_is_not_found`) swap
  `/shelves/` for `/books/` in a shelf's URL; with the toy's default IRI template that is another,
  empty IRI. They prove "nothing stored: 404", not "the IRI holds another class: 404". Serve the
  toy with an IRI policy whose aggregate template has no `{rp_path}` or `{type}`, or rename the
  tests and their map rows.
- [ ] **"a deleted book" deletes a book never moved.**
  `test_a_deleted_book_has_no_history_route_answer` should move the book twice first, as the spec
  scenario says (the records stay in the provenance graph).
- [ ] **Map rows over-claim.** `tests/audit/scenario-map.csv`: the two rows above claim the
  scenario they do not yet prove; the spec scenarios "a role not on the edge" and "no If-Match"
  have no `scenario` row (both are covered inside the refusal table, mapped as `requirement`).
- [ ] **"a reader with no edge role reads it" is not proven.** The comment in
  `tests/unit/api/test_transitions_route.py` (about line 35) says the reader has no edge role, but
  `REVIEW_FOR_REVIEWERS` gives `reader` both `in_review` edges. Read with a principal granted `read`
  and no edge role, or drop the claim.
- [ ] **(Rejected in this PR, listed for the record.)** HTTP cases for the move's 403 from a
  Prohibition and 404 for a caller who sees nothing: both are proven a tier lower (`Transitions`,
  the gate), so P-0048 adds none; reopen only if the route ever checks them itself.

## Code and docs

- [ ] **Unused `caller`.** `DocumentApi.transitions` and its closure in `add_workflow_routes`
  (`rdf_persistence/api/entrypoints/router.py`) take a `caller` they never use; drop it from both.
- [ ] **The move's refusal table omits three statuses.** `docs/modules/ROOT/pages/howto/workflow.adoc`,
  *Make a transition*, *Over HTTP*: add the gate's 403 (the caller sees the aggregate but may not
  read it), 406 (`Accept`) and 413 (body too large).
- [ ] **(Answered, no action.)** The full gate ran on the head before the model-shape snapshot
  refresh; that commit only rewrote `tests/fixtures/model-shape.yaml`, and its one test re-ran
  green (P-0049).

Refs: toy-service-without-workarounds, PR #606



---

<!-- source: issue #516, fetched 2026-12-01 -->

# #516 Follow-ups from generic-api-collection-routes' review floor
created 2026-11-29T11:55:43Z

The review findings below Critical from `generic-api-collection-routes` (stage 1 #513; stage 2, #487), left under the floor (epic-delivery: only Critical findings are fixed in the stage). The record with the reasons is in the archived change's design.md, *Stage 1 challenge* and *Stage 2 challenge*. Pick, group or close as you see fit.

## Substantive

- [x] (done in #566, guard-hardening) **Cascade's service-written check (D-16; stage 1 L3-5, stage 2 L1-1, L4+L5-1).** DEC-13's check sits in the router and reads the readable members; `Collaboration.delete_cascade` deletes every named one, so a Python call to it deletes service-written members. Unreachable over HTTP under the toolkit's access rules. Proposal: move the check into `delete_cascade`, after its `max_roots` bound (which also stops reading every member's head before `max_roots` refuses).
- [ ] **L1-2** A commit `InUse`/`KeyConflict` naming an IRI the batch also writes can point `Operation-Index` at an operation that did not fail (a wrong hint on a refused request).
- [ ] **L4+L5-4** `write_all` fills a missing field with `""` instead of refusing it; check it cannot store an invalid value.
- [ ] **L4+L5-2** A batch reads each PUT/DELETE aggregate twice, one session each at plan time.
- [ ] **L4+L5-3** The referrers route reads and judges every referrer on every page.
- [ ] **L3-1 / L4+L5-5** `TenantApi._plan` reaches into `DocumentApi(kit, cls)._version_of`.
- [ ] **L3-2** An `assert` in `TenantApi._plan`.
- [ ] **L3-3** `request.state.operation_index` set and cleared by hand in two places.
- [ ] **L3-4** `write_all`'s `_plan`/`_apply` repeat `create`'s minting and part-naming rule and `replace`'s kept-values merge.

## Tests

- [ ] Stage 2 L2-3, L2-4: some "nothing written" checks read a listing or JSON, not graphs.
- [ ] Stage 1 L2-3, L2-4; stage 2 L2-5, L2-6, L2-8: tier overlaps (planned by the PLAN) and reused fixture field names.
- [ ] `assert_problem` in `tests/toy_service.py` cannot validate an `in-use` body (`Problem` forbids the extra fields); tests use `InUseProblem.model_validate`.

## Suggestions

- Stage 2 L1-4 (shape/duplicate checks before the permission check, no leak), L3-5..L3-8 (the `at` protocol, `TenantOpenApi(view=None)`, quoted annotations, `router.py`'s size), L4+L5-6..8 (status map, a set for planned IRIs, a span for the batch).

## Docs (the checkers' cold-reader notes)

- [ ] `howto/reference-collections.adoc#cascade-over-http` assumes the reader knows `delete_cascade`, `max_roots` and `ReferenceCollection`; the examples omit the auth header and where the `If-Match` value comes from (a GET first).
- [ ] `howto/reverse-references.adoc#over-http` uses `collab.referrers` without introducing `collab`.
- [ ] `user-manual/serve.adoc#transactions`: `rp_path`, `max_roots`, `max_body_bytes` used without saying what they are or linking them; `<version of b>` not said to be the `ETag` from a GET; the paragraph on what the guards see never says why a cycle across the batch is caught but "in use" is not; "no operation can name the new IRI of another" has no example of what to do instead; no mention that a caller without tenant `read` gets 404 with no header; no 428/409 example for a missing or stale `if_match`.

Refs: generic-api-collection-routes



---
comment by costezki at 2026-11-30T11:50:50Z:
The first substantive item (the cascade's service-written check moved into `delete_cascade` after `max_roots`) is done by guard-hardening stage 1 (#566). The rest of this list stays parked.

---

<!-- source: issue #252, fetched 2026-12-01 -->

# #252 Referrer guard: the remaining follow-ups of #227
created 2026-11-21T14:29:40Z

The rest of #227, left out of #251, which did only the items that keep behaviour unchanged: the judged root named explicitly, `ReferrerRow` as a generated record, and the guard lifted out of `Transaction` into `persistence/services/referrers.py`.

## Changes behaviour

- `_types_of` returns `[""]` for an untyped root, so the same-commit check sees a referrer the store guard never would; return `[]`.
- The generic DELETE route opens a collaboration for every class; open it only for a refusing class (#227 comment, S1).
- Diagnosis of a refused cascade reads all rows of every referenced root; only the first needs rows, the rest an `ASK` (L1 S1).
- `Aggregates.remove(readable)` keyword-only like its siblings.

## Structure and docs

- `more_count` lives in `rp_api_entrypoints.yaml`, its twin `hidden_count` in `rp_collaboration_services.yaml`: give the pair one home.
- `collaboration-layers` import contract: add `referrer_naming` and `referenced_removals` (full review L3 W1).
- Small: `referrers & allowed` computed twice and `shown` a list in `ReferencedRemovals.in_use`; `named()` takes `list`; the `InUse` message's number; `_problem(schema: str)` to a model type.
- Docstrings: `in_use_problem` (the referrers come from the diagnosis read or the same-commit check, S2); `Aggregates.remove` should warn that an unfiltered `InUse` must not be shown to a caller by name (L1 S2); the `in-use` slug description in `rp_api_entrypoints.yaml` (S3).

## Tests

- `author_iri(n)` and the `Author`/`writtenBy` IRIs in `tests/toy.py`; the session test files' shared stub, opener and fixture in a `conftest.py`.
- A test of `KeyConflict` winning over `InUse` (PD-4); a test that the PD-5 type read is skipped when no link names a removed root.

The D-T-1 test item is done: #226 replaced it (#251).


---
comment by costezki at 2026-11-25T21:45:06Z:
`review-floors` (PRs #393, #400, #401) delivered this issue's behaviour-preserving items: e (`more_count` beside `hidden_count`), f (import contract), g1, g2, g4, h1, h2, h3 (docstrings and the slug text), i1, i2 (shared test helpers), j1, j2 (characterisation tests).

What stays here (the owner's answers to OPEN-1/OPEN-2 in `openspec/changes/review-floors/inputs/qa.md`):
- a (`_types_of` of an untyped root), d (`Aggregates.remove(readable)` keyword-only), g3 (the `InUse` message's number): behaviour changes, for a follow-up `floor-behaviour-fixes` EPIC.
- b (generic DELETE opens a collaboration for every class), c (diagnosis reads every row): query-changing, until a profile shows their cost.


---
comment by costezki at 2026-11-29T12:38:49Z:
Done in `floor-behaviour-fixes` (PR #511):
- **a** `_types_of` returns `[]` for an untyped root, so the same-commit check and the store guard agree.
- **d** **BREAKING** `Aggregates.remove(..., *, readable=None, may_read=None)`: keyword-only, in the CHANGELOG.
- **g3** the `InUse` texts agree in number ("is" for one root, "are" for several); the veiled text likewise.

Still open, with their trigger:
- **b** (the DELETE route opens a collaboration for every class) and **c** (the refused cascade's diagnosis reads all rows): they change the queries; they wait for a profile under load that shows their cost (`review-floors` OPEN-2).
- The structure, docs and tests items (the `more_count`/`hidden_count` home, the import contract, the small tidy-ups, the docstrings, the shared test helpers, the two missing tests) were not in this change's scope.


---

<!-- source: issue #192, fetched 2026-12-01 -->

# #192 Follow-ups of domain-model-per-theme (review, under the floor)
created 2026-11-19T14:21:44Z

Follow-ups from the review of `domain-model-per-theme` (#191), recorded under the floor in its `design.md` (§ Delivery decisions). None blocks 0.7.0; each is a Warning or Suggestion.

**Correctness, worth doing first**
- [ ] The E-2 check accepts any toolkit package, even one whose target does not have the module in its closure; the failure then shows only at import time. Check that the target with the named package generates the module (D-9).
- [ ] `is_stored_file` scans every class on every call (`schema_structure.py`), once per root class at a consumer's service start (`router.py`) and once per class at generation. Find the stored-file class once per view.

**Generator structure**
- [ ] The theme targets are recognised three ways (`METAMODEL_ROOT` file name, a module count in `render`, a root-set subset in `steps._stores_its_roots_here`). Declare it on `GenerationTarget` in `rp_generation.yaml`, and use the same property to skip writing the partial `shapes.ttl`, `context.jsonld` and frames the theme targets ship but nothing loads.
- [ ] `steps._toolkit_packages` and `_metamodel_root_names` re-read `pyproject.toml` (ignoring `--project`) and reload `rp.yaml` per target. Carry the targets on `Run`.
- [ ] `TOOLKIT_ROOTS` is patched in eleven modules by the tests (`ROOTS_USERS`); read it through one accessor or a `Run` field.
- [ ] `_generated_here` (generator) and `generated_schemas` (library) implement one predicate with two readers of `python_package`; keep one, and consider moving these generator-only helpers into `rdf_persistence_generation/`.
- [ ] `METAMODEL_ROOT` and `PYPROJECT` repeat existing constants; one home each, compare resolved paths.
- [ ] `enum_meanings`/`TENANT_STATE_IRIS` stay in `schema` for tests only, and the `vocabulary` docstring is stale; move the constant to the theme that owns `TenantState` or drop it.

**Tests**
- [ ] Asserts with `and` chains or no message (`test_no_old_module_paths.py`, `test_hard_check.py` with a `noqa: PT018`, `test_theme_domain_targets.py`, `test_theme_layout.py`); one duplicate test.
- [ ] One helper module for the theme map (now written in five places); test modules stop importing from test modules; read targets with `read_targets`, not raw TOML.
- [ ] Assert each `<theme>/domain/generated/` holds exactly its modules.
- [ ] The `v0.6.0` fixtures: compare Turtle by graph with a diff message, and decide whether they stay after 0.7.0.
- [ ] The hand-written `schema` import check repeats `themes-ordered`; keep only the behaviour tests.


---
comment by costezki at 2026-11-25T21:45:11Z:
`review-floors` (PRs #393, #400, #401) delivered:
- b: the stored-file class computed once per caller.
- e: `toolkit_roots()` as the one reader, with a guard test.
- f: one `is_generated_with` predicate.
- g: one home per constant (names only).
- h: the test-only vocabulary moved to `tests/schema_helpers.py`.
- i: assertions split, with messages.
- j2: the theme map on the generator side, `tests/generator/theme_map.py`. The two library-side places keep their own reading, because the library/generator test guard forbids the import (D-5).
- k: each theme's `domain/generated/` is pinned.
- m: the repeat of `themes-ordered` is dropped.

j1 and l were already done.

What stays here:
- a: the E-2 closure check, a behaviour change (OPEN-1).
- c: the theme-target flag and the partial artefacts (OPEN-6).
- d: honouring `--project` (OPEN-6).
- g: the resolved-path comparison (OPEN-6).


---
comment by costezki at 2026-11-29T12:39:02Z:
Done in `floor-behaviour-fixes` (PR #511):
- **a** E-2 checks that the toolkit target whose package a module names generates that module; else it fails naming the module, the package and that target's root schema. `make generate` took 41 s before and 40 s after; the toolkit's own targets pass the stronger check (`make check-generated` clean).

Still open, with their trigger:
- **c, d, g** (the theme-target flag, the targets on `Run`/`--project`, resolved paths): the generator's structure, waiting for `review-floors` OPEN-6.
- `is_stored_file`'s scan and the tests items were not in this change's scope.


---

<!-- source: issue #189, fetched 2026-12-01 -->

# #189 Follow-ups of target-kind-from-the-model: review floor and tutorial cold read
created 2026-11-19T12:46:48Z

Follow-ups from `target-kind-from-the-model` (PR #188). They were left under the review floor or found by the cold read. Each is recorded in `openspec/changes/archive/2026-11-19-target-kind-from-the-model/design.md`, under Delivery decisions.

**Review findings left under the floor**
- [ ] **S2:** the theme failure ("is not in a theme: …", `rdf_persistence_generation/checks/boundary.py`) does not name the derived kind. The requirement "A target's kind is derived from its modules" says every failure names the target, the package and the derived kind. Either add the kind to the message or narrow the requirement.
- [ ] **S3:** `mixed_kind_problems` joins the technical modules with `,`, but PD-2 writes `m1, m2`. No test covers two technical modules.
- [ ] **S4:** `TargetKind(kind)` in `kind_folder_problems` is redundant now that `kind` is typed.
- [ ] **S1:** the spec scenario "a domain module in a technical target" says *toolkit target*, but its feature test runs a consumer target. Align the two.
- [ ] **S5:** `technical_models.feature`: one `Then` asserts three things (testing checklist rule 9).

**Tests**
- [ ] Six config-parsing tests keep packages with no layer (`test_freshness.py:343,365`, `test_generate_config.py:68,87,89`, `test_generation_inputs.py:82`). They never run the boundary step; move them for consistency (DEC-4).

**Docs: cold read of `tutorials/getting-started.adoc`**
- [ ] The page never mentions `domain/__init__.py` (it comes from this change). Python treats `domain/` as a namespace package without it, so it is optional, but the example ships one.
- [ ] The cold read's other 11 points were in the page before this change: terms used but never defined (`ServiceKit`, `UnitOfWork`, `generated_models`), no `cd library`, no sample output, and what the generator emits.


---
comment by costezki at 2026-11-19T22:23:59Z:
Docs follow-up, found while upgrading a consuming application to v0.7.0: `user-manual/generate.adoc` says a technical module goes in its own target, and also that a request body your routes use stays in the domain target. It does not say which rule wins for an application's own route shapes (a consumer technical module such as `api.yaml` whose classes its services use), nor that their OpenAPI schemas then come from FastAPI rather than `openapi-components.json`. Proposed: one sentence and a short example in that page stating the rule for consumer route shapes.

---
comment by costezki at 2026-11-20T09:08:54Z:
**A further follow-up: a technical target re-emits the toolkit's TypeScript modules** (found by a consumer moving to v0.7.0, at `c671fefb`).

A consumer with two targets, a domain one and a technical one whose schema imports nothing but `linkml:types` and the toolkit's modules, gets the toolkit's TypeScript twice. The technical target's TypeScript folder holds, beside its own `api.ts` (33 lines), `rp_access.ts`, `rp_core.ts`, `rp_service.ts` and `rp_tenancy.ts` (617 lines), and its `index.ts` re-exports all of them. The domain target's folder emits the same modules, so the application has two sources for each toolkit type (`Action`, `GrantSet`, `TenantSummary`, …), and nothing in the technical module uses them.

**Expected:** a target emits the toolkit modules once, or a technical target references the toolkit's TypeScript instead of re-emitting it (for example, a key naming where the toolkit modules live, or emitting only the modules the target's own classes use). Both folders type-check today, so nothing is blocked; the cost is duplicate types that can drift if the two targets are ever generated from different toolkit versions.

**Acceptance:** Given two targets, a domain one and a technical one, When `rp-generate` runs, Then each toolkit TypeScript module is written once, and the technical target's `index.ts` exports only its own module's types (plus whatever its classes need).

---
comment by costezki at 2026-11-25T21:45:12Z:
`review-floors` (PRs #393, #400, #401) delivered:
- p: the redundant `TargetKind()` is removed.
- q: the spec scenario's wording.
- r: one assertion per step.
- s: layered packages in the config tests.
- t: the getting-started cold read.
- u: the route-shapes rule and the OpenAPI source, in `model.adoc` and `generate.adoc`.

What stays here: n (the theme failure names the derived kind) and o (the `, ` separator), for the `floor-behaviour-fixes` EPIC (OPEN-1). The TypeScript re-emission (v) is split into #402 (OPEN-5).


---
comment by costezki at 2026-11-27T22:31:33Z:
Item (v), the toolkit's TypeScript re-emitted by every TypeScript target, is done: split into #402 and delivered by #425 (`typescript-toolkit-modules`). Items n and o stay here.
---
comment by costezki at 2026-11-29T12:39:01Z:
Done in `floor-behaviour-fixes` (PR #511):
- **S2 (n)** the theme failure names the derived kind (`a technical target`).
- **S3 (o)** `mixed_kind_problems` joins the technical modules with `, `, with a test of two modules.

Still open: S4, S1, S5, the six config-parsing tests and the cold-read points of `tutorials/getting-started.adoc`. They were not in this change's scope; no trigger is recorded for them.


---

<!-- source: issue #125, fetched 2026-12-01 -->

# #125 aggregate-events: review findings under the floor
created 2026-11-16T00:32:06Z

Follow-up of `aggregate-events` (archived, `openspec/changes/archive/2026-11-16-aggregate-events/design.md`, "End-of-epic review" and "Stage 1+2 review"): findings the reviews raised and the lead rejected under the floor (not Critical).

Triaged with the developer on 2026-11-16. Fixed by #129: the browser sample after a stream ends, tenant values in the logs, the traceback of a poison record, the import contract, the D-10 test, the docs (invalid envelope, Redis auth and TLS) and the checker's text fixes.

**Open: when a real load or a consumer needs them**
- A broker outage re-decodes the whole pending backlog every round, on every commit's wake; no backoff, no paging of `READ_PENDING`. (L4 W1)
- A resume (`Last-Event-ID`) loads up to 7 days of activities in one query; not paged. (L4 W5, L1 S1)
- No cap on open streams per principal or tenant; each re-reads access every second. (L4 W6)
- A broker outage also freezes browser streams (the hub is offered after the publish). (L4 S12)
- At shutdown the hub cannot end open streams (unverified). (L4 S13)
- Timing knobs (`access_ttl`, `keep_alive`, `resume_window`, `max_queue`, relay `interval`) are not exposed through `install_service`. (L3 S1, L4 S6)
- Tests: no test fails without `relay.wake()` on commit (L2 W-b); no redelivery by `claim_idle` within one run (L2 W-f); the Redis conformance `failing` hook closes the bus instead of stopping the broker (D-9, L2 W-d).

**Won't fix** (structure or style, no defect behind them): `receive` in `entrypoints` (L3 W1); plumbing IRIs built by `removesuffix` (L3 S2, L4 S1); the outbox queries in `Session` (L3 S3, L4 S4); tests reading private state, unasserted PUTs (L2 S-d); a plumbing-IRI test built like the code (L2 S-b); `tests/integration/adapters/` mapped to `events` only (L3 S5); FastAPI's 15 s ping beside the keep-alive (L4 S7); the small clean-ups (L4 S2, S3, S5, S8, S9, S10).


---
comment by costezki at 2026-11-16T00:55:15Z:
From the stage 3 checker (not blocking): `entrypoints/sse.py:1` docstring and the comment at `entrypoints/router.py:415` still name the path `events` (it is `rp-events` since D-15); `tests/feature/test_events.py:3-5` docstring calls two different pairs of scenarios "the last two"; the `check-all` row of the durations table in `develop/index.adoc` shows 7287 tests from before the fix pass (the run on the stage 3 head passed 7355, 18 skipped, 13m00s).
---
comment by costezki at 2026-11-16T16:28:15Z:
Triaged with the developer on 2026-11-16. #129 fixes seven findings (browser sample, values in logs, poison traceback, import contract, D-10 test, docs, text fixes). The body now keeps open only what waits for real load or a consumer, and lists what will not be fixed.
---
comment by costezki at 2026-11-25T21:45:14Z:
`review-floors` (PRs #393, #400, #401) delivered:
- i1: a test that fails without `relay.wake()`.
- i2: a Redis test of redelivery by `claim_idle` within one run.

h6 and j were already done.

#125 stays open, as triaged on 2026-11-16, for h1-h5 (outage backoff, resume paging, stream caps, hub offered after publish, shutdown). It also holds i3 (stopping the Redis broker mid-test), which is a rabbit-hole: a restarted testcontainers broker gets a new mapped port, so the bus under test cannot reconnect (OPEN-8).


