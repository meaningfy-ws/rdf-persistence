# #612 root cause: the context term `id` goes to the last slot that writes it

Read and probed by the planner on 2026-12-01 (`temp/probe_612.py`, run with the main checkout's
interpreter, which has the `generate` extra; linkml 1.12.1).

## Mechanism

- The stock `ContextGenerator.visit_slot` (`linkml/generators/jsonldcontextgen.py` l.373-445)
  writes `context_body[underscore(aliased_slot_name)] = slot_def`, `"@id"` for an identifier slot.
  It never checks whether the key is taken: the last slot visited wins.
- `ToolkitContextGenerator.visit_slot` (`rdf_persistence_generation/extensions/jsonld_context.py`
  l.67-80) passes the term from `_term_of` (the alias, or the slot name under `field_name: slot`,
  D-55) and adds no check either. `end_schema` forces `type` to `@type`, but nothing guards `id`.
- Slots are visited in the merged schema's order (`view.merge_imports()`, `render_context`
  l.171-176), so the winner depends on the import order.

## Writers of the term `id`, in visiting order (develop, v0.23.0)

| Schema | Writers | Generated `id` |
|---|---|---|
| `model/technical/api/rp_api_entrypoints.yaml` | `operation_id` (alias), `result_id` (alias), `id` (identifier, `rp_core`) | `"@id"` |
| `model/technical/testkit/rp_testkit.yaml` | `sse_id` (alias); no identifier | `{"@id": "sseId"}` |
| `model/technical/access/rp_access_adapters.yaml` | `zitadel_id` (alias); no identifier | `{"@id": "zitadelId"}` |

## History of the API context's `id`

| Tag | `"id"` in `api/entrypoints/generated/context.jsonld` |
|---|---|
| v0.20.0 | `"@id"` (no batch models yet) |
| v0.21.0 | `{"@id": "resultId"}` (the batch models, commit `9edb8d68a`) |
| v0.22.0 | `{"@id": "resultId"}` |
| v0.23.0 | `"@id"`, by accident: `rp_api_entrypoints.yaml` imports `rp_workflow` since `8fa37c2a1`, which moved `rp_core`'s `id` after `result_id` in the merged order |

So 0.23.0 hides the bug in the toolkit's own context, but nothing holds it: a consumer schema whose
imports put the API module after the core shadows `id` again, and the toolkit's next import change
can too. The terms `operation_id` and `result_id` are absent from every context today (overwritten).

## The CHANGELOG

`CHANGELOG.md` has no entry for the batch write of 0.21.0 at all (`grep -i "batch\|WriteResult"`:
only a 0.3.0 line on `commit(batches=True)`), so neither 0.21.0 nor 0.22.0 tells a consumer that its context's `id` moved.

## Out of the bug, seen on the way

- Other aliases collide the same way between non-identifier slots (`rp_path` of
  `operation_rp_path` and `result_rp_path`; v0.22.0 context l.271): one of the two loses its term.
  Neither is ever read as JSON-LD; not this change's (proposal, Rabbit-holes).
- `Problem.problem_type` (alias `type`) is read as `@type` by design (`end_schema`); not this change's.
