> Derives from: EPIC `floor-behaviour-fixes` (proposal.md, DEC-1 to DEC-10); PD-1 to PD-18 in design.md; issues #252, #189, #192, #459, #235, #214, #271.

Every task: the failing test first, in the tier folder named, run red before the code; narrow
check `uv run pytest <file>` and `make lint`; task gate `make test-changed check-quality`. Commit
body `Refs: floor-behaviour-fixes <task> <PD>`. Builders never commit, never run `make generate`,
`uv sync` or a full lane; the lead does. No model change in this EPIC. Two stages, one PR each.

## 1. Stage 1: small behaviour fixes

- [x] 1.1 252-a (PD-1). Layer: persistence/services. Unit first in
  `tests/unit/persistence/test_session_referenced_removal.py`: the spec scenario "an untyped root
  added in the same commit" (fails today with `InUse`), and "a typed root added in the same
  commit" if no existing test holds it. Then `referrers._types_of`. Accept: both pass; the
  existing referrer tests pass unchanged.
- [x] 1.2 252-d and 252-g3 (PD-2, PD-3). Layers: api/services, collaboration/services,
  persistence/services. Unit first: a positional `readable` to `Aggregates.remove` raises
  `TypeError` (`tests/unit/api/test_iri_policy_adversarial.py`); "the message agrees in number"
  (`tests/unit/collaboration/test_referenced_removals.py`, one root and two roots); the veiled text
  for one and for several roots (`tests/unit/persistence/test_session_referenced_removal_dependents.py`).
  Then the signature and both texts; a CHANGELOG `[Unreleased]` `### ⚠ BREAKING` line for 252-d
  and a `### Changed` line for the texts. Accept: the tests pass; `router.py`'s call is unchanged.
- [x] 1.3 189-n and 189-o (PD-4, PD-5). Layer: generator checks. Unit first in
  `tests/generator/unit/test_boundary_check.py`: the theme failure contains `a technical target`;
  a target with technical modules `m1`, `m2` beside a domain one names `m1, m2`. Then
  `boundary.py`. Accept: both pass; `docs/.../user-manual/generate.adoc:369`'s sample still
  matches (one module).
- [x] 1.4 192-a (PD-6). Layer: generator checks and `steps.py`. Unit first in
  `tests/generator/unit/test_python_package_rule.py`: spec scenario "a package whose target does
  not generate the module" (`rp_access` naming `FILES_PACKAGE`), asserting the exact text
  `rp_access names python_package <FILES_PACKAGE>, whose target rp_files.yaml does not generate it`
  (a mismatch naming `rp_access` is reported today, so only the exact text is red); the
  existing "naming another toolkit target's package passes" test kept as the positive case; and a
  unit test of `python_package_problems` with a stub `generated_by` that records its calls: it is
  called once per named package, never on an application's run; the existing call at
  `tests/generator/unit/test_ext_pydantic_split.py:992` gains a `generated_by` that fails if
  called. Then the check and `steps._generated_by`. Lead: time `make generate` before and after (RISK-3), in the PR. Accept:
  the tests pass; `make check-generated` clean (the toolkit's own targets all pass E-2).
- [x] 1.5 W-1, W-2 (PD-7). Layer: api/entrypoints. Unit first in `tests/unit/api/test_openapi.py`:
  the five new rp-service-api scenarios (equal `Status` starts and is listed once; different
  bodies raise naming `Status` and the second class; a `$defs` entry named like an aggregate class
  with another body raises; two distinct classes named `HeldKeyProblem` raise; a class named
  `HTTPValidationError` raises), with test-only `Problem` subclasses. Then `_refusal_components`.
  Docs: `architecture/api.adoc` and `user-manual/access.adoc` per PD-7. Accept: the tests and the
  existing TC-3, TC-3b pass; `make check-docs` passes.
- [x] 1.6 W-3, W-4, W-5, S-1, S-2, S-3, S-5, S-6 (PD-8 to PD-11). Layers: api/entrypoints and
  tests. Tests first: W-5's parametrisation over every aggregate (`test_openapi.py`); W-3's
  refused body against the unwidened document (`tests/unit/api/test_contract.py`, expected not to
  conform); S-6's refused replace of an `Author` (`test_contract.py`, with `always_held` in
  `tests/toy_service.py`). Then the S-1 types, the S-2 docstring line, the S-3 `_listed`, the W-4
  docstring, the S-5 helper and fixture. Accept: the new tests pass; every existing test of the two
  files passes; `make typecheck` (inside `check-quality`) is clean.
- [x] 1.7 Lead: `make check-all`, the MEDIUM review set, fixes, the stage-1 PR into `develop`.
  Accept: green gates; the PR body lists the issue items closed (#252 a d g3, #189 n o, #192 a,
  #459 all but S-4).

## 2. Stage 2: guards and test infrastructure

- [x] 2.1 T-6 and T-4 (PD-15, PD-13). Layer: collaboration/services. The two strict xfails
  (`test_collaboration_nesting_adversarial.py:114,185`) lose their mark: they fail today, which is
  the red; plus the spec scenarios "the shortest way back is counted" and "a collection removed
  earlier in the transaction is no way back" if the xfail tests do not already state them. Then
  `_walk_from` and `_skeleton`/`_holders`. Accept: both pass; the 100 000-deep chain tests pass.
- [x] 2.2 T-5 (PD-14). Layer: collaboration/services. The xfail at `:363` loses its mark (red
  today), asserting `StoredDataInvalid` names L1 and L1, L2 remain. Then `delete_cascade`. Accept:
  passes; the cascade tests of a nesting collection of one member class pass unchanged.
- [x] 2.3 235-k (PD-12). Layers: persistence/services (`GuardContext.rely_on_absent`, the
  fragment, rendering at commit), collaboration/services (`_check_held_member_class`). Unit first
  in `tests/unit/persistence/` (a new `test_session_absence_guard.py`): the guard fails a commit on
  a stored graph that matches, passes when none matches, passes when the matching graph is one the
  transaction writes, and two absence guards in one commit do not join; and
  `Transaction._context` passes its own `rely_on_absent`, not the default. `rely_on_absent` is
  `GuardContext`'s last field, with a no-op default (PD-12), so the four direct constructions
  stay unchanged and must pass as they are:
  `tests/unit/collaboration/test_aggregate_validators.py:483`,
  `tests/unit/testkit/test_reader_conformance.py:92`,
  `tests/unit/collaboration/test_write_guards.py:190`,
  `tests/unit/collaboration/test_find_adversarial.py:103`. Then the collection
  scenarios in `test_collaboration_nesting_adversarial.py` with two transactions read before
  either commits: "a member-class change races a new holder" (`Conflict`, no IRI of P in the text),
  "with no holder", "in the transaction that frees it". Then the code. Docs:
  `architecture/data-flows.adoc` at lines 565 and 682 (they describe `GuardContext`) name the
  absence guard. Accept: the unit tests and the four constructions above pass on the fakes;
  `make check-docs` passes.
- [x] 2.4 235-k on Fuseki, after 2.3. `tests/integration/store/test_collaboration.py`: the race
  scenario on the real store. Accept: `make test-containers` passes it (the lead runs it).
- [x] 2.5 214-f (PD-16, PD-18). Layers: events/services, tests, docs. Unit first in
  `tests/unit/events/test_event_hub.py`: the four rp-events scenarios. Then `followers` and
  `backlog`; then `tests/events_follow.py`'s `listening`/`drained` on them, every caller of
  `listening`/`drained` (grep `listening(\|drained(` under `tests/`) passing the tenant, and the
  five other private reads moved (PD-16). Docs: `user-manual/test.adoc`
  "Hear a commit" per PD-18; `howto/reference-collections.adoc` gains the member-class race line
  and "k counts the shortest way back". Accept: the four tests pass;
  `grep -rn "_queues\|_max_queue =" tests` finds only `test_toolkit_wiring_adversarial.py:47` (`:44` before 2.5 moved it);
  every events test passes; `make check-docs` passes.
- [x] 2.6 #271 (PD-17, DEC-10), after 2.5. Lead-driven, by `superpowers:systematic-debugging`:
  design.md's investigation: step 1 (each stream named in its failure), step 2 (the bounded
  loop: `make test-unit` in the background as the load, at most 200 runs or 2 hours), then 3a (the
  hypotheses, one at a time) or, if nothing failed, 3b (one deterministic test per hypothesis:
  H1 a second follower kept subscribed while `bob` opens, H4 the listener's queue filled; fix what
  they show; else record "not reproduced"). Everything goes in `evidence/tc36-debugging.md`. A
  builder writes the step-1 messages, the 3b tests and a fix in the test; builder acceptance:
  `uv run pytest tests/unit/api/test_events_route.py` and `make test-changed check-quality`.
  Accept (lead): the 3b tests pass and are kept; `N = max(50, ceil(3 / rate))` consecutive runs
  pass under the same load after the fix; the test reads no private hub state; if the cause is in
  product code, a new PD is recorded in design.md before the fix (RISK-7).
- [x] 2.7 Feature, after 2.3 and 1.5: copy `features/floor_behaviour_fixes.feature` verbatim to
  `tests/feature/floor_behaviour_fixes.feature`, steps in
  `tests/feature/test_floor_behaviour_fixes.py`. Accept: every scenario passes and names its spec
  scenario.
- [x] 2.8 Lead: `make check-all`, `make test-containers`, the MEDIUM review set, fixes, the
  stage-2 PR, acceptance by the developer, the issue comments (#235 k l, #214 f, #271 closed;
  #252, #189, #192, #459 keep only their no-gos), archive.

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 1.6 · [x] 1.7 · [x] 2.1 · [x] 2.2 · [x] 2.3 · [x] 2.4 · [x] 2.5 · [x] 2.6 · [x] 2.7 · [x] 2.8

1.1 to 1.6 are independent (parallel builders, disjoint files except the CHANGELOG, which the lead
merges). 2.1 and 2.2 before 2.3 (same file); 2.5 before 2.6.

## Verification

`openspec validate floor-behaviour-fixes --strict`; per stage `make check-all` (and
`make test-containers` in stage 2); TC-36's bounded loop and its `N`-run acceptance (task 2.6); the clarity gate in `evidence/clarity-gate.md`.
