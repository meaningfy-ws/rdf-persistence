# Seeds of generation-across-targets (secondary, never groomed)

The three issues, copied verbatim from the lead's export
(`rdf-persistence/temp/issues/{648,649,651}.md`, read 2026-12-01). All three were opened on
2026-12-01 by the first consumer (MWB2), each a gap of `rp-generate` for a project with several
`[[tool.rp-generate]]` targets.

---

# #648 rp-generate: a module converted by rp-uml2linkml cannot be imported by another target (no python_package)
Source: github.com/meaningfy-ws/rdf-persistence/issues/648, opened 2026-12-01

(no `python_package`)

**Body.** An application converts its EA model into domain modules (one target) and keeps value
modules (`module_kind: value`) in other targets. A value class that should hold a domain class
(for example a preview class holding the notices that a stored record owns) must import the
converted module. `rp-generate` then imports the class from the module's `python_package`
(`rdf_persistence_generation/extensions/pydantic_split.py:259-272`, `target_module`; `:293-301`,
"a module of another target (PD-3)"), and `_required_annotation` raises when it is absent
(`:203-207`). The converter writes no `python_package` on converted modules
(`docs/modules/ROOT/pages/reference/uml-conventions.adoc:953-955`: "A `value` module needs
`python_package` added by hand when another target imports it … the converter writes none"), and a
converted module is never edited by hand. So the reuse that `rp-generation/spec.md` "A module of
another target is imported, not generated again" describes cannot happen for converted modules.

**Ask (one of):** the converter writes `python_package` on every converted module (from an option,
e.g. `--python-package app.domain.generated`, or from the prefix map); or `rp-generate` resolves an
imported module by the `[[tool.rp-generate]]` target whose root's closure holds it.

**Reproduction.**
1. A project with two targets: `models/app.yaml` (imports a converted module `app_records`,
   package `app.domain.generated`) and `models/values/preview.yaml` (`module_kind: value`, package
   `app.domain.generated.preview`).
2. In `preview.yaml`, add `imports: [../app_records]` and, on a class `Preview`, a slot
   `notices: {range: Notice, multivalued: true, inlined_as_list: true}`, where `Notice` is a class
   of `app_records`.
3. `rp-generate`. Expected (by the code above): `SchemaGenerationError: app_records has no
   python_package annotation`. Wanted: `Preview.notices: list[Notice]`, the class imported from
   `app.domain.generated.app_records`.

Until then, a consumer can only carry plain values (for example the notices' texts as strings)
instead of reusing the class.

---

# #649 rp-generate: check IRI clashes across the targets of a project
Source: github.com/meaningfy-ws/rdf-persistence/issues/649, opened 2026-12-01

**Body.** The hard checks compare IRIs within one target's schema view: slots of different names on
one IRI (`checks/hard.py:468-476`, #206) and an application class sharing its class IRI
(`checks/application.py:27,48`). A project with several `[[tool.rp-generate]]` targets can give one
IRI to two classes, two enums, or a class and a permissible value in different targets, and nothing
refuses it: for example the same class IRI declared in two value targets, or one IRI used as a slot
in one target and as an enum value's meaning in another. Once a value is written to a graph
(rp-aggregate-store "A value maps to and from a graph"), a read cannot tell the two apart.

**Ask:** after generating every target, refuse one IRI that names two classes or enums, a class or
enum and a slot or permissible value, or two slots of different ranges, keyed by (defining module,
name) so a module shared by two targets counts once.

**Reproduction.** Two targets whose value modules each declare a class `PlanItem` with
`class_uri: ex:PlanItem` (for example `models/values/a.yaml` and `models/values/b.yaml`, each its
own `[[tool.rp-generate]]` target). `rp-generate` passes; both generated classes carry the same
class IRI.

Until then, a consumer can only guard against it with its own test over its generation roots.

---

# #651 rp-generate: support resetting the schema lock at the same version
Source: github.com/meaningfy-ws/rdf-persistence/issues/651, opened 2026-12-01

## Summary
A rename or removal at the same `version:` is refused while a schema lock exists. A project that never keeps stored data across a schema change (it re-seeds) has no documented way to accept the change at that version; deleting the lock file is the only path, and it is undocumented.

## Context
- A consumer keeps one schema `version:` and re-seeds every deployment on a schema change, so it writes no migrations.
- When its model renames or removes a slot, `rp-generate` refuses: the change is `DESTRUCTIVE` or `NEEDS_STEP` at the same version (`rdf_persistence_generation/lock_step.py:77-92`), and the message says to set a new `version:` (`howto/migrate.adoc:102`).
- The run passes only when no lock exists: the `old is None` branch (`lock_step.py:100-110`) then writes a fresh lock at the same version. So the consumer deletes `schema.lock.json` before generating. It has done this on three schema changes.
- Library tag: `v0.22.0`.

## What is missing
A supported, documented way to say "accept this schema at the same version and write a fresh lock; there is no stored data to migrate". Today the step is a file deletion that passes a safeguard, which a reviewer reasonably reads as a workaround, and a consumer's runbook has nothing in the toolkit to cite.

## Expected behaviour / proposed capability
One of:
- an explicit reset, for example `rp-generate --reset-lock`, that writes a fresh lock at the current `version:` and records in the lock that it was reset (so a later run can tell a reset from a normal write); used on a schema with stored data it is still the consumer's choice, but it is visible;
- or the docs (`howto/migrate.adoc`, the lock reference) name "delete the lock, then generate" as the supported path for projects that never keep stored data across a schema change, with its consequence (stored data written under the old schema no longer matches).

```bash
# a slot renamed, version unchanged, deployments re-seeded
rp-generate --reset-lock
```

Used without a reason to (a lock with no refused change), it does nothing beyond a normal run.

## Why it belongs in the library
The refusal and the lock are the library's; any consumer that re-seeds instead of migrating meets the same refusal. Deleting a library-owned file to pass a library safeguard is the kind of workaround consumers should not need.

## Acceptance
- Given a lock at version "1" and a schema that renames a slot at version "1", when generation runs normally, then it is refused as today.
- Given the same, when the documented reset is used, then generation passes and the new lock at "1" records the reset.
- The migration how-to states the path for projects without stored data to migrate.

## Impact on the consumer
Nothing is blocked: the consumer deletes the lock before generating and documents it in its own runbook, citing this issue.

---

## Consumer evidence read (MWB2 at `831c9d82`, read only)

- `pyproject.toml`: five `[[tool.rp-generate]]` targets: the domain (`models/workbench.yaml`,
  `mwb2.domain.generated`, `migrations = "models/migrations"`), two technical
  (`models/technical/{api,problems}.yaml`) and two value targets
  (`models/values/{source_intake,values}.yaml`, packages under `mwb2.domain.generated.*`).
- `models/workbench.yaml` (the served root, hand-written) names no `python_package` and imports
  the converted root `mwb2`; the converted modules `models/mwb2_*.yaml` carry `module_kind` only.
- `models/mwb2_prefixes.yaml`: the converter's settings file (`schema_base`, `version: "1"`,
  `prefixes`); `Makefile` `convert-model` / `check-model` pass `--package MWB2 --root-name mwb2
  --exclude-package … --not-generated "loaded graph"`.
- `docs/modules/ROOT/pages/develop/rdf-persistence.adoc#schema-change`: "As deployments are
  re-seeded, delete `models/migrations/schema.lock.json` first, then run `make generate` … (a
  supported reset is asked in rdf-persistence#651). This is the one way to change the lock outside
  `make generate`." `develop/index.adoc#reseed`: the re-seed runbook.
- `models/migrations/` holds `schema.lock.json` only: no migration file.
