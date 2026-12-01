# EPIC: only services import adapters, in the UML converter

## Appetite

**TINY.** One contract line order, one guard test, one principle reworded. No behaviour change.

## Why

`uml-converter-followups` stage 8 (D-13, #628) reordered the converter's `uml-layers` contract to
`entrypoints > adapters > services > models`, reading `AGENTS.md` principle 1
(`entrypoints | adapters → services → domain`) as the house rule. The owner corrected it on
2026-12-01: **adapters are not allowed to import services; only services import adapters.** The
contract as merged lets an adapter import a service, and nothing pinned the order.

## Solution outline

1. `uml-layers` orders `entrypoints > services > adapters > models` again (as PD-6 of
   `uml-converter-followups` had it). No module imports against it today.
2. `test_uml_passes_pure.py::test_only_services_import_adapters_never_the_reverse` pins the order.
3. `AGENTS.md` principle 1 states the owner's rule and names the gap: the library's
   `themes-layered` contract and the `rp-package-boundaries` spec still read
   `entrypoints | adapters → services → domain`.

## Key decisions

- **DEC-1 The toolkit port stays (lead).** `services/context.ToolkitLookups` (D-13) is allowed under
  the rule (services may import adapters, they need not); it keeps the passes testable with a
  fake. Removing it is not needed to meet the rule.
- **DEC-2 The library waits for #630 (lead).** Its contract, spec and architecture page describe
  code built on the other direction; changing them without the code would make them false. #630
  carries the alignment.

## No-gos

No change to `rdf_persistence/`, its contracts, `rp-package-boundaries` or the architecture pages;
no behaviour change; no golden refreshed.

## What Changes

- `.importlinter`: `uml-layers` order and comment.
- `tests/generator/unit/test_uml_passes_pure.py`: the order test; `tests/audit/scenario-map.csv` its row.
- `AGENTS.md`: principle 1.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

(none)

## Impact

`.importlinter`, one test file, the scenario map, `AGENTS.md`. Refs: #628 (stage 8), #630.
