# Design: uml-layers-direction

> Derives from: EPIC `uml-layers-direction` ([proposal.md](proposal.md#key-decisions)); the owner's
> rule of 2026-12-01; corrects D-13 of `uml-converter-followups` (archived).

## Decisions

- <a id="pd-1"></a>**PD-1 The order.** `uml-layers` layers: `entrypoints`, `services`, `adapters`,
  `models` (top imports below). `uml-passes-are-pure` is unchanged: services and models still never
  import `adapters.qea`, `adapters.write` or `entrypoints`.
- <a id="pd-2"></a>**PD-2 The guard.** One test reads the contract and asserts the list; it fails on
  the order #628 merged (shown red before the fix) and passes after.

## Test design

| Id | Proves | Where |
|---|---|---|
| S1 | the order is entrypoints > services > adapters > models | `test_uml_passes_pure.py::test_only_services_import_adapters_never_the_reverse` |
| S2 | no module imports against it | `make check-architecture` |

## Delivery decisions

- **D-1 Lead-built (lead).** Two files and a doc line, all read by the lead; no builder, no review
  pass beyond the gates (TINY).
