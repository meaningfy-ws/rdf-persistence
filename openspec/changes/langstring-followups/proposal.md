# EPIC: langstring-support's review findings under the floor

## Appetite

TINY. One concern: tidy what the two review passes of `langstring-support` left under the floor.
No new concept, no behaviour change.

## Why

`langstring-support` (#474, #478) shipped with eight review findings recorded "under the floor"
(its `design.md` D-8 and D-17). The owner asked to fix them (2026-11-28: "Accept decisions, fix
what to do").

## Solution outline

Tests that state one idea each and cover what is untested, and three small structural tidy-ups,
each behind the existing tests. Golden and generated files do not change.

## Key decisions

- **DEC-1**: Fix the tests and structure findings F-1, F-3, F-6, F-8 (stage 1) and W4, W5 (stage
  2) of `langstring-support`; no behaviour changes — reason: they are test gaps and readability;
  rejected: folding them into a feature change.
- **DEC-2**: S6 (`Mapper._value` takes the class name) stays — reason: `slot.owner` names the class
  that declares a slot, a mixin for an inherited one, so the message would name the wrong class;
  rejected: taking the name from `slot.owner`.
- **DEC-3**: S7 (wire bodies as dicts) and S8 (`core/domain` imports pydantic) need no change —
  reason: a JSON body has no model, and `SparqlTerm`, `RpModel` set the pydantic precedent that
  `make check-architecture` allows.
- **DEC-4**: F-8 aligns the Examples table of the signed `decimal_numbers.feature` (both copies):
  whitespace only, no scenario changes, so no new sign-off.

## Rabbit-holes

- F-1's "422" step: the mapping of `InvalidBody` to 422 is the entrypoint's and tested there; the
  step asserts the service's `InvalidBody`, and says so.

## No-gos

- No behaviour change, no new public name, no change to a generated file beyond the manifests'
  generator input hashes.

---

## What Changes

Tests and three internal refactors (`components._trimmed`/`_shown_properties`,
`Documents._plain`); no requirement changes.

## Capabilities

`rp-generation` MODIFIED: "A decimal number has one form in JSON and TypeScript" states what
langstring-support delivered but left unstated (derived types; a rewritten property keeps its text).

## Impact

`rdf_persistence_generation/components.py`, `rdf_persistence/api/services/documents.py`;
`tests/unit/api/test_documents.py`, `tests/feature/test_decimal_numbers.py`,
`tests/generator/unit/test_openapi_components.py`, `tests/generator/unit/test_ext_typescript.py`,
`tests/unit/persistence/test_mapper_lang_string.py`, both copies of `decimal_numbers.feature`.
Golden thread: `langstring-support` (archived 2026-11-28), its D-8 and D-17.
