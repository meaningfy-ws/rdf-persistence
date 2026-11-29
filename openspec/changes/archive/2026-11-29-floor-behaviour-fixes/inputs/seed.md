# Seed: floor-behaviour-fixes (secondary input; never groomed)

The GitHub issues below, copied verbatim (body and comments) on 2026-11-28 from
`meaningfy-ws/rdf-persistence` by the lead into `temp/issues/<n>.md`; the planner copied them here
unchanged. The items in scope are named in `proposal.md`; the rest of each issue is context.
The reservation of this change id and the split of each issue: `openspec/changes/archive/2026-11-25-review-floors/inputs/qa.md`
(OPEN-1, OPEN-3, OPEN-4).

The brief the lead gave (2026-11-28): #252 (a, d, g3), #189 (n, o), #192 (a), #459 (W-1 to W-5,
S-1 to S-6), #235 (k, l), #214 (f), #271; expected appetite MEDIUM, two stages; out: #252 b, c,
#235 n, #235 o1, #192 c, d, g, #125.

---

## Issue #252 (source: GitHub, read 2026-11-28)

# #252 Referrer guard: the remaining follow-ups of #227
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

--- comment 2026-11-25:
`review-floors` (PRs #393, #400, #401) delivered this issue's behaviour-preserving items: e (`more_count` beside `hidden_count`), f (import contract), g1, g2, g4, h1, h2, h3 (docstrings and the slug text), i1, i2 (shared test helpers), j1, j2 (characterisation tests).

What stays here (the owner's answers to OPEN-1/OPEN-2 in `openspec/changes/review-floors/inputs/qa.md`):
- a (`_types_of` of an untyped root), d (`Aggregates.remove(readable)` keyword-only), g3 (the `InUse` message's number): behaviour changes, for a follow-up `floor-behaviour-fixes` EPIC.
- b (generic DELETE opens a collaboration for every class), c (diagnosis reads every row): query-changing, until a profile shows their cost.



---

## Issue #189 (source: GitHub, read 2026-11-28)

# #189 Follow-ups of target-kind-from-the-model: review floor and tutorial cold read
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

--- comment 2026-11-19:
Docs follow-up, found while upgrading a consuming application to v0.7.0: `user-manual/generate.adoc` says a technical module goes in its own target, and also that a request body your routes use stays in the domain target. It does not say which rule wins for an application's own route shapes (a consumer technical module such as `api.yaml` whose classes its services use), nor that their OpenAPI schemas then come from FastAPI rather than `openapi-components.json`. Proposed: one sentence and a short example in that page stating the rule for consumer route shapes.

--- comment 2026-11-20:
**A further follow-up: a technical target re-emits the toolkit's TypeScript modules** (found by a consumer moving to v0.7.0, at `c671fefb`).

A consumer with two targets, a domain one and a technical one whose schema imports nothing but `linkml:types` and the toolkit's modules, gets the toolkit's TypeScript twice. The technical target's TypeScript folder holds, beside its own `api.ts` (33 lines), `rp_access.ts`, `rp_core.ts`, `rp_service.ts` and `rp_tenancy.ts` (617 lines), and its `index.ts` re-exports all of them. The domain target's folder emits the same modules, so the application has two sources for each toolkit type (`Action`, `GrantSet`, `TenantSummary`, …), and nothing in the technical module uses them.

**Expected:** a target emits the toolkit modules once, or a technical target references the toolkit's TypeScript instead of re-emitting it (for example, a key naming where the toolkit modules live, or emitting only the modules the target's own classes use). Both folders type-check today, so nothing is blocked; the cost is duplicate types that can drift if the two targets are ever generated from different toolkit versions.

**Acceptance:** Given two targets, a domain one and a technical one, When `rp-generate` runs, Then each toolkit TypeScript module is written once, and the technical target's `index.ts` exports only its own module's types (plus whatever its classes need).

--- comment 2026-11-25:
`review-floors` (PRs #393, #400, #401) delivered:
- p: the redundant `TargetKind()` is removed.
- q: the spec scenario's wording.
- r: one assertion per step.
- s: layered packages in the config tests.
- t: the getting-started cold read.
- u: the route-shapes rule and the OpenAPI source, in `model.adoc` and `generate.adoc`.

What stays here: n (the theme failure names the derived kind) and o (the `, ` separator), for the `floor-behaviour-fixes` EPIC (OPEN-1). The TypeScript re-emission (v) is split into #402 (OPEN-5).


--- comment 2026-11-27:
Item (v), the toolkit's TypeScript re-emitted by every TypeScript target, is done: split into #402 and delivered by #425 (`typescript-toolkit-modules`). Items n and o stay here.

---

## Issue #192 (source: GitHub, read 2026-11-28)

# #192 Follow-ups of domain-model-per-theme (review, under the floor)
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

--- comment 2026-11-25:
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

## Issue #459 (source: GitHub, read 2026-11-28)

# #459 openapi-refusal-problems: follow-ups left under the review floor
Follow-ups from the L1–L5 review of `openapi-refusal-problems` (#457). None is Critical, so the change merges without them (fix floor: Critical only).

**W-1 A shared nested definition is refused as a clash.** In `_refusal_components` (`rdf_persistence/api/entrypoints/openapi.py`), two registered refusal classes that both bring the same `$defs` entry (for example one enum `Status` used by both) stop start-up with `ValueError: refusal problem Status is already a component schema`, although the two definitions are identical. Fix: when a name is already in `found` with an equal schema, skip it; raise only when the bodies differ, naming the class that brought it. Related: the clash check covers only the routes' components (`raw`), not FastAPI's own (`HTTPValidationError`, `ValidationError`); either check those names too or narrow the docs' "already a component schema" (`architecture/api.adoc`, `user-manual/access.adoc`). Today's classes bring no `$defs`, so nothing is refused yet.

**W-2 Two error-matrix rows have no test.** `tests/unit/api/test_openapi.py` covers the class-name clash (`Book`) but not a `$defs` name that clashes with a component, nor two distinct classes sharing a name. Add both, plus the shared-`$defs` pass case from W-1.

**S-1 Types.** `_accepting_refusals` takes bare `dict` / `list[dict]`; use `dict[str, object]` and `list[dict[str, str]]` as `_without_item_schemas` does.

**S-2 Docstring.** The new `ValueError` sentence in `install_service`'s `Raises:` (`service.py`) is spliced into one long line; give it its own line.

**S-3 Shorter `_listed`.** `list(dict.fromkeys(c for c in registered if c is not Problem))` keeps the first-seen order.

**S-4 Grouping.** If more document post-processing arrives, group the three helpers (`_listed`, `_refusal_components`, `_accepting_refusals`) in one collaborator. Not needed now.
--- comment 2026-11-28:
More from the review of task 1.2 (tests only), also under the floor:

**W-3 Red not shown.** TC-4's four explicit cases (`tests/unit/api/test_contract.py`) were not run against the code before the widening; the claim that they fail there rests on `Problem` being closed (`additionalProperties: false`). Run them once against the parent commit and keep the evidence, or add a test that validates a refused body against the unwidened document.

**W-4 Docstring overstates.** `test_the_refusing_toy_keeps_to_its_document_on_create` runs generated create cases; random isbns almost never hit `held`/`malformed`, so it barely reaches the widened answer. The explicit cases cover it; reword the docstring.

**S-5 Repeated setup.** The create and replace refusal tests repeat `from_asgi`, `bearer`, `make_ids`, the `Case` call and the validation; lift the tail into one helper. The `refusing` fixture can `return` instead of `yield`.

**S-6 Another class.** No refusal case on a replace of a different aggregate class (outside TC-4's scope).
--- comment 2026-11-28:
**W-5 S1 asserts one aggregate.** `test_a_generic_write_answers_the_refusal_problem_too` checks the widening on `books` only; the other aggregates are guarded by `test_only_the_widened_answers_differ` (nothing else changes), not by a check that each create/replace is widened. Parametrise over every key of `kit.documents.aggregates`. (From the stage checker.)

---

## Issue #235 (source: GitHub, read 2026-11-28)

# #235 nested-collections follow-ups: the member-class race and the floor
Follow-ups of `nested-collections` (#198, PR #234), accepted on 2026-11-21 with follow-ups. Each item is recorded in `openspec/changes/archive/*-nested-collections/design.md`, Delivery decisions D-3 to D-5.

## The race (D-5): an absence guard
Across two transactions, T1 changes the member class of a collection S (it found no nesting collection holding S) while T2 makes a nesting collection P hold S, and T2 commits first. T1 has nothing to rely on, because version guards cannot state that a holder is absent, so both commit. Deep reads of P then raise `StoredDataInvalid` until a replace puts S's member class back. In the other order T2 relies on S's version and gets a `Conflict`. Closing it needs a guard that holds only if no nesting collection of S's class names S (a `FILTER NOT EXISTS` fragment in the commit's request, as the unique-key guards check absence).

## Under the floor, pinned by `xfail(strict=True)` tests in `tests/unit/collaboration/test_collaboration_nesting_adversarial.py`
- T-4: the same-transaction overlay ignores removes, so a cycle through a collection removed earlier in the same commit is refused (on the safe side).
- T-5: `delete_cascade` deletes a stored nested collection of another member class (written past the guard), where a deep read raises `StoredDataInvalid`.
- T-6: the "(k more)" of the cycle refusal counts the first way back the walk meets, not the shortest.

## Under the floor, from the review
- S-1: arguments threaded through three methods of the write guard's collection check.
- S-3: a static method that calls another by class name.
- C-1's check costs every replace of a collection one `graphs_with` query for its holders.

## Not tested
- A subclass of a collection class nested in its parent (the toy library has none).
- A sub-collection held by two nesting parents (allowed; the how-to says so).

--- comment 2026-11-25:
`review-floors` (PRs #393, #400, #401) delivered m1 and m2 (the collection check takes one value; `_exact_heads` is a module function), and o2 (a test that a sub-collection held by two nesting parents is allowed), plus five adversarial probes of the refactor.

What stays here:
- k (the D-5 race) and l (T-4, T-5, T-6, still strict xfails): a later EPIC on the nesting guards (OPEN-3).
- n (C-1, one `graphs_with` per replace): query-changing (OPEN-2).
- o1 (a subclass of a collection class nested in its parent): needs a toy model change (rabbit-hole).



---

## Issue #214 (source: GitHub, read 2026-11-28)

# #214 testkit: a public way to wait until a stream follower is subscribed
## Summary

A consumer that tests "a commit reaches a reader" with `open_event_stream` (#204, PR #213) must
commit only after the stream is subscribed, since a follower hears only what follows. `EventHub`
offers no public way to tell that a follower is subscribed: it has only `subscribe` and `offer`.
The toolkit's own tests poll the private `hub._queues` (`listening`, `drained`; RISK-5 of
`testkit-event-stream`). The how-to `user-manual/test.adoc#event-stream` ("Hear a commit") tells
consumers to "wait until the stream is subscribed (your fixture, never a fixed sleep)", and a
consumer cannot write that fixture without private state or a sleep.

## Proposed capability

One of these:
- a public read on the hub, for example `EventHub.followers(tenant) -> int`;
- a testkit helper, for example `until_following(hub, tenant, n=1, timeout=...)`.

Then use it in the toolkit's `listening`/`drained` and in the how-to.

## Also owed on the same page (review W3 of PR #213)

The how-to does not state several outcomes that the docstring and `design.md` already record:
- the lifespan's start-up and shutdown are outside `timeout` (D-7);
- an app that raises after the head ends the read without re-raising (D-6);
- `RuntimeError` when there is no response;
- `ValueError` for a bad argument.

## Origin

Review finding W4 of `testkit-event-stream` stage 1 (PR #213), recorded under the floor in its
`design.md`.

--- comment 2026-11-25:
`review-floors` (PRs #393, #400, #401) documented today's outcomes of `open_event_stream` in `user-manual/test.adoc` (214-g). The public way to wait for a follower (214-f) stays here, for its own SMALL EPIC (OPEN-4).



---

## Issue #271 (source: GitHub, read 2026-11-28)

# #271 TC-36 events-route test races under load
TC-36, `tests/unit/api/test_events_route.py::test_a_reader_whose_queue_filled_resumes_and_gets_every_missed_activity_once`, failed once under the full suite's load in `make check-all`:

```
TimeoutError: /fast/libraries/<id>/rp-events: 0 of 3 events within 30.0 s
```

and passed twelve reruns of the events tests in random order. A race in the test's use of the hub's queues (`hub._max_queue = 2`, `drained(hub)`) when the event loop is starved; the test body is unchanged since before `test-debt-paydown`.

Found while delivering `test-debt-paydown` (`openspec/changes/archive/2026-11-21-test-debt-paydown/handover.md`, item 2; `evidence/gates-stage1.md`).


