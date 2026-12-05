# Attack on the PLAN (planner, 2026-12-01)

The planner tried to break the PLAN before scoring it: the input, state or order of events under
which it fails, and the assumption which, if false, sinks it. Each finding went into the PLAN.
Run by the planner itself (the brief asked for it; no fresh reviewer).

| # | Attack | Found by | Outcome |
|---|---|---|---|
| A1 | 4/4's `adapters.generated` ignore lands in stage 2, when no entrypoint imports such a model yet | reading import-linter's `contracts/layers.py`, `forbidden.py` (2.6 on disk at the time; confirmed for the pinned 2.11 by the gate's run 1, `application/contract_utils.py:37-92`): `unmatched_ignore_imports_alerting` defaults to `error` | **PLAN fix**: the ignore and L4 move to task 3.1 (D-8, tasks 2.1 and 3.1) |
| A2 | The planted-import tests copy a contract with the 20-pair waiting list into a scratch package that has none of those modules | same default | **PLAN fix**: `scratch_config` empties `ignore_imports` (D-8); error-matrix row |
| A3 | Stage 3 removes an import but leaves its pair: `make check-architecture` errors mid-stage | same default | **PLAN fix**: each task deletes the pair in the edit that removes the import (D-8, tasks 3.1 to 3.3) |
| A4 | Renaming `rp_access_services.yaml` and `rp_events_services.yaml` breaks `SERVED_SCHEMAS` in `schema/services/schema.py`, an `rp-manifest.json` input, and could reorder served components | `rdf_persistence/schema/services/schema.py:29-44` | **Reversed after the gate's run 2**: `rp-generation`'s requirement names a schema `rp_<theme>_<layer>.yaml` (or a group's), and `layout_table.Placed` derives the module the same way, so three schemas are renamed after all; `schema.py`'s two constants follow in task 3.1, keeping `SERVED_SCHEMAS`' order (D-11, [inputs/plan-detail.md](../inputs/plan-detail.md#d-11-the-technical-schemas-of-stage-3)) |
| A5 | Retargeting through `[tool.rp-generate]` alone leaves the schema's `python_package` annotation pointing at `services` | `grep python_package rdf_persistence/model/technical/*/*.yaml` (`rp_access_services`, `rp_access_settings` carry one) | **PLAN fix**: task 3.1 edits the annotation where present |
| A6 | DEC-8 places `VerifiedCaller` in `adapters.generated`, but four entrypoints import it and 4/4 forbids entrypoints → adapters | survey §2.2 | **Decision**: DEC-12 (entrypoints may import `adapters.generated`, not adapter code); qa Q12 |
| A7 | The verifier's `iris` is read through `kit.verifier.iris.effective_policy.principal_template` in `api/entrypoints/service.py:229`; a Protocol with `principal` only breaks mypy there | `service.py:_require_same_principals` | **PLAN fix**: `PrincipalIris` has `principal` and `effective_policy.principal_template` (D-12, DEC-11) |
| A8 | The spec's "lowest layer every user may import" reads, under the new order, as "every technical model in `adapters`" | spec text, `rp-package-boundaries` | **Spec fix**: "highest layer" (D-10, the delta) |
| A9 | A longer import path re-wraps an import in a listed module during stage 3, so the module passes its ceiling | the path lengths (`services` = `adapters` = 8 letters; `.callers` adds 8) | **Error-matrix row**: raise the ceiling by the re-wrapped lines in the same edit (DEC-3) |
| A10 | A parallel change grows a listed module or adds an adapter edge between stages | `collections-of-route` tasks.md names `router.py`, `openapi.py` | **RISK-1**; D-3 measures on the stage's `develop` |
| A11 | The guard in the library's unit lane reads the generator: does it break "library tests do not import the generator"? | `tests/unit/tooling/test_library_tests_stay_apart.py` (reads `import` statements only) | holds: the guard reads files by path (D-1) |
| A12 | The pin on `uml-layers` (#629 S2-S3) would be written twice | `tests/generator/unit/test_uml_passes_pure.py:68` | **Scope fix**: already done; DEC-5 says so and #629's comment todo carries it |
| A13 | The generator imports a moved module, making stage 3 a manifest-input change for every target | `grep` of `rdf_persistence_generation/` for the moved paths: none | holds: only the five schemas are inputs (tasks preamble) |
| A14 | In a chain-ordered package (`links`), a reversed sibling edge also forms a cycle; is the contract's failure still the first signal? | design Example 2 | holds: import-linter reads the source statically, before any import runs; the feature's examples use edges the order refuses |

## Fix pass after the gate's run 1 (2026-12-01)

| Gap | Fix |
|---|---|
| A: 4/4 checks chains; entrypoint → service → adapter breaks it | `allow_indirect_imports = true` on 4/4 in task 3.1 (D-8, DEC-12); L4's indirect case; re-simulated on today's tree with `lint-imports` 2.11 ([probes/plan_stage3_sim.ini](probes/plan_stage3_sim.ini)): `sim-generated`, `sim-telemetry` and the adapter-code control all KEPT. The simulation covers the entrypoint side; the services' new imports of the adapters layer exist only after the moves, so task 3.1's `make check-architecture` is the full proof |
| B: `kit`, `problems` import telemetry | DEC-13 (a named exception, recommended), qa Q16, task 3.2, spec and feature scenarios |
| C: verifier calls | 29 Python and 5 AsciiDoc calls listed in [inputs/ceilings.md](../inputs/ceilings.md) by [probes/probe_verifier_calls.py](probes/probe_verifier_calls.py); the ADR stays |
| D: non-import references | task 3.1 names `architecture/generation.adoc` 340-384 and `test_shape_snapshot.py:46,50` |
| E: version, inert pairs | 2.11 cited in D-8; `themes-layered` lists the 9 same-theme pairs only |
| F: ceilings in `temp/` | [inputs/ceilings.md](../inputs/ceilings.md); probes in [probes/](probes/) |
| G: scenarios | "an entrypoint reaches an adapter through a service", "an entrypoint logs through telemetry" |

**The assumption which, if false, sinks the PLAN:** that moving a schema's target package changes
no generated content but file locations (D-13). If the generator derives anything served from the
package path (a component name, a JSON-LD context URL, a TypeScript module name the served
client imports), stage 3 is not behaviour-preserving. Checked so far: every schema keeps
`default_prefix: rp`, so class URIs hold; `components.generated_folder(schema)` follows the
schema's target. Not checked (needs `make generate`, which the planner may not run): the
TypeScript and the served contexts. Task 3.1's acceptance makes the goldens the test; a diff
stops the task and goes to the owner.
