<!-- Parents: #709, #710, #695 (keyword item); triage row 41 of the eighth wave
     (openspec/changes/README.md). Consumer need (D-12): the first consumer's RML mapping schema
     (a `class` slot, `rml` bound to the legacy RML namespace), which cannot be generated or written
     today. Requirements: `rp-generation` "Generation fails on missing IRIs, labels or definitions"
     (the lint), "The metamodel declares where its generated classes are imported from"
     (`python_package`). Seeds: inputs/seed.md. Questions: inputs/qa.md. -->

# EPIC: generator-consumer-schemas

## Appetite

SMALL. One stage, one PR. The generator package, the mapper and the testkit's model-shape check; one
new `GenerationTarget` slot; `make generate` in the change's own worktree.

## Why

A consumer schema that is valid LinkML cannot be generated or written. A slot named by a Python
keyword (`class`) generates the field `class_` with no alias, so no body, model or round trip can set
it (#709). A deliberate prefix binding (`rml` → the legacy RML namespace) fails the toolkit's lint,
and the consumer has no way to say it is deliberate (#710). The same keyword gap lets `app.class`
pass as a `python_package` in two places (#695).

## Solution outline

- **A keyword slot keeps its schema name on the wire.** The generator names the field `class_` with
  `alias="class"`; `RpModel` already validates by name and dumps by alias. The mapper reads and
  writes the field by its Python name, the documents service keeps the schema name as the JSON key,
  and the model-shape check finds the field.
- **A consumer names its deliberate bindings.** `[tool.rp-generate]` takes
  `canonical-prefixes-exclude = ["rml"]`; the lint drops `canonical_prefixes` problems about those
  prefixes and keeps every other.
- **One dotted-name test.** One `is_dotted_name()`, rejecting keywords, used by both
  `python_package` checks (where it lives: design.md D-3).

## Key decisions

All decided by the owner on 2026-12-02 (inputs/qa.md).

- **DEC-1** The field of a keyword slot is the stock `make_valid_python_identifier` name (`class_`)
  with the schema name as alias; no rename, no annotation. *Rejected:* refusing keyword slots in the
  lint (the vocabulary is the consumer's, `rml:class` is real).
- **DEC-2** One library helper gives a slot's field name, used by the mapper and the model-shape
  check; the documents service and listing keep the schema name (`json_name`, query keys).
- **DEC-3** (Q-1) The exclusion is a `GenerationTarget` slot, TOML key `canonical-prefixes-exclude`,
  a list of prefix names, per target. *Rejected:* a schema annotation; both.
- **DEC-4** (#695) One `is_dotted_name()` for both checks; `pydantic_split.py` grows by at most two
  lines, so this change need not wait for `module-size-and-layers`. (Where it lives is the PLAN's,
  design.md D-3.)
- **DEC-5** (Q-2) BREAKING: a keyword slot's dumped key changes from `class_` to `class`. Commit
  `feat!:`, a `BREAKING CHANGE:` line, a release note.
- **DEC-6** (Q-3) Proven at unit tier; no new `.feature`.

## Rabbit-holes

- Patching linkml's rule or registering a new one: filtering the toolkit's own problem list is
  enough.
- Renaming every `underscore(slot.name)` in the library: only the sites that touch model
  attributes change (DEC-2).

## No-gos

- No exclusion for any other lint rule; no project-wide `lint.yaml` override.
- No change to how a slot with a non-keyword alias is named (`rp.step`, `field_name: slot`).
- No change to listing query keys or the JSON-LD context.

---

## What Changes

- **BREAKING** A slot named by a Python keyword generates `<name>_` with `alias="<name>"`; its dumped
  and JSON key is the schema name.
- The mapper and `testkit` model-shape check read the field of a keyword slot.
- `[tool.rp-generate]` gains `canonical-prefixes-exclude`.
- `python_package` refuses a Python keyword in either check.

## Capabilities

### New Capabilities

### Modified Capabilities

- `rp-generation`: keyword slots, the prefix exclusion, the dotted-name check.

## Impact

`rdf_persistence_generation/` (`extensions/pydantic_split.py`, `steps.py`,
`uml/entrypoints/cli.py`, `model/rp_generation.yaml` and its generated module),
`rdf_persistence/schema/services/schema_structure.py`, `rdf_persistence/persistence/services/mapper.py`,
`rdf_persistence/testkit/model_shape.py`, `docs/…/user-manual/generate.adoc`. Manifest inputs:
`make generate`.

## As delivered

Delivered as shaped in one stage, PR #714 (merged 2026-12-02); #709 and #710 closed. What
Changes, Capabilities and Impact hold as written; the `rp-generation` delta is true of the code.

- **Differs from the PLAN, not the shape:** the toy's `class` is a `Note` attribute, not a schema
  slot in `Note.slots` (design.md D-8): the generated field, goldens and lock are the same.
- **#695 stays open:** this change took only its keyword item (`python_package`); the issue's
  other review findings belong to `generation-across-targets`'s floor.
- **Not done:** the review findings under the floor R-W1, R-W2, R-W3, R-S5 (tasks.md F-2), folded
  into the next change that touches `test_lint_exclude.py` or `schema_structure.py`. RISK-4 is
  #713.
