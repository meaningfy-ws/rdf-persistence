# Seed of cascade-refusals-docs (secondary; never deleted or groomed)

Captured 2026-11-30 from the lead's brief and issue #572.

## The brief

Plan one small change: the eight documentation gaps of
`docs/modules/ROOT/pages/howto/reference-collections.adoc` about the cascade's refusals (issue
#572), and the three code items guard-hardening left under the floor. Establish the true behaviour
from the code for every docs gap, so the plan states each answer with file and line. Where code and
docs disagree, say which is right and plan the fix, as a DEC if it is a choice. Appetite TINY or
SMALL, one stage, one PR. The docs part is checked by a cold reader answering the issue's question
from the page alone; the code items test-first. `toy-service-without-workarounds` may be built in
parallel: it edits the generic router and API, not the cascade; keep this change off those files.

## Issue #572 (as filed)

A cold reader of the how-to (guard-hardening stage 1) could not answer "which refusals can a
cascade give, in which order, and what is deleted?" from the page alone.

Gaps:

1. No full order of the cascade's refusals (`NotFound`, `InvalidIri`, `Forbidden`,
   `StoredDataInvalid`, `CommitTooLarge`, `BadQuery`, `Conflict`, `InUse`); only fragments.
2. HTTP statuses not tied to the Python errors (`NotFound`, `InvalidIri`, `StoredDataInvalid`,
   `LookupError`, `DatabaseGone` have no status; 409 `in-use` has no Python counterpart in the
   table).
3. `max_roots` against "more than 500 roots, the limit of one commit": the same limit, or
   configurable?
4. "A member that is already gone is skipped" against "either skipped or named in a `Conflict`,
   depending on the moment": the two do not agree.
5. The `Forbidden` row names the refused members; the HTTP bullet says only "403".
6. Terms used before they are explained: `rp_writes: service`, "stored file", `max_roots`, "a
   class that refuses deletion while referenced", "tenant root", `checked_target`,
   `StoredDataInvalid` (in *Deep reads* before its table).

Code, left under the floor:

7. The error-matrix row "a nested collection's class changes back between the heads and the read
   (same class, newer version)" has no test; no test fails if the cascade's `_rely_on` loop is
   deleted (T3 is a pin by the owner's choice, DEC-2 of guard-hardening).
8. `_require_nested_alike` returns versions under a `_require_` name (L3-W1); the CHANGELOG's #533
   entry sits under `Fixed`, not `Changed` (L4+L5-S1); the `RuntimeError` text could also say "or
   pass `rely_on_absent=` in a test" (L4+L5-W1).

## Sources read

- `openspec/changes/archive/2026-11-30-guard-hardening/design.md` (Context, D-2, D-7, D-10,
  *Stage 1 challenge*, error matrix, tests T3).
- `rdf_persistence/collaboration/services/reference_collections.py`,
  `collaboration/services/collaboration.py`, `persistence/services/session.py` (`GuardContext`,
  `_unwired_absence_guard`, `Transaction.remove`, `_rely_on`, `commit`, `_diagnose`),
  `access/services/access.py` (`AccessRules.require`), `api/entrypoints/problems.py`,
  `api/entrypoints/router.py` (`DocumentApi.remove`), `api/entrypoints/auth.py`,
  `api/entrypoints/kit.py`, `persistence/services/mapper.py`,
  `persistence/services/generated/settings/rp_persistence_settings.py`.
- `tests/unit/collaboration/test_collaboration_cascade.py`, `collaboration_data.py` (`before`),
  `rdf_persistence/testkit/fakes.py` (`after_read`), `tests/unit/persistence/test_session_absence_guard.py`,
  `tests/unit/collaboration/test_write_guards.py`.
- `CHANGELOG.md` *Unreleased*; `openspec/specs/rp-reference-collections/spec.md`;
  `openspec/changes/toy-service-without-workarounds/` (its files, to stay off them).
