# Worked examples of generation-across-targets (secondary; moved out of design.md for its budget)

Toy-like names; `ex:` is a test prefix `http://example.org/`. Cited by `design.md#algorithm--approach`.

## #648: a value target holds a converted class

Settings file `python_package: app.domain.generated`; the module `records.yaml` converted with it
(annotation `python_package: app.domain.generated`, as on the converted root). Value target
`preview.yaml` (package `app.domain.generated.preview`) imports `../records` and declares
`Preview.notices: {range: Notice, multivalued: true, inlined_as_list: true}`. Generated:
`from app.domain.generated.records import Notice`; no `Notice` class in the preview package; the
import check passes. With `python_package: app.other` instead, the preview code imports from
`app.other.records`, which does not exist: the import check fails naming the module (E-3).

## #649: one class IRI in two value targets

`a.yaml` and `b.yaml`, two value targets, each with `PlanItem` on `ex:PlanItem`. Output, exit 1,
no file written:

```
project check: [project_iri] http://example.org/PlanItem: names the class PlanItem of models/values/a.yaml; the class PlanItem of models/values/b.yaml: give each its own IRI, or import one module from the other
```

`b.yaml` importing `a.yaml` instead: one entry (one file, one name), passes. A toolkit module in
the line is named by its `id` (it lies outside the project folder), for example
`the class Comment of https://meaningfy.ws/ns/rdf-persistence/core`.

## #651: a slot removed at version "1"

The target declares `migrations = "migrations"` and `reseeds = true`; the lock at "1" has the slot
`ex:shelf` of `ex:Book`; the schema at "1" no longer has it; the folder holds the lock only.

- Plain run: `lock check: slot removed (deletes data): <http://example.org/shelf> of
  <http://example.org/Book>: set a new version: in the root schema, then regenerate`, exit 1.
- `--reset-lock`: prints `rp-generate: --reset-lock: library.yaml: accepted at version 1: slot
  removed (deletes data): <http://example.org/shelf> of <http://example.org/Book>`; the lock gains
  `"reset_changes": ["slot removed (deletes data): <http://example.org/shelf> of <http://example.org/Book>"]`.
- Next plain run, no change: the same lock, record kept.
- Version "2" (no flag): a migration is drafted, the lock at "2" has no record.
- Without `reseeds = true` on any target of the run: `rp-generate: --reset-lock needs reseeds =
  true on a target with migrations`, exit 2.
- With `1__2.yaml` in the folder and `reseeds = true`: `lock check: --reset-lock: migrations holds
  migrations, so this target keeps its data: remove reseeds or raise version: instead`, exit 1.
