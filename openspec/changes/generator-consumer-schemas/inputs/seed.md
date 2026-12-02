# Seeds (secondary, never groomed)

- `openspec/changes/README.md` (branch `docs/triage-eighth-wave`), eighth wave, row 41: #709, #710,
  #695 (keyword item) → new `generator-consumer-schemas`, SMALL, one stage, its own worktree
  (manifest inputs: `make generate`).
- #709 "A slot named by a Python keyword cannot be written": slot `class` (`rml:class`), field
  `class_`, no alias, `extra="forbid"`; `Part.model_validate({"class": [...]})` fails with
  `extra_forbidden`; `testkit.round_trip` fails with `InvalidBody: a SubjectMap has no field
  'class_'`. Expected: `alias="class"` with `populate_by_name`; documents and mapper use the schema
  name. Seen at v0.22.0.
- #710 "canonical_prefixes has no consumer exclusion": `rml` bound to
  `http://semweb.mmlab.be/ns/rml#` (registry: `http://w3id.org/rml/`) fails lint; no way to
  override. Expected: an `exclude` as `standard_naming` takes, or a project-level setting.
- #695, item "One dotted-name test, rejecting Python keywords" (L1-W1, L5-S1):
  `uml/entrypoints/cli.py:_python_package` and `extensions/pydantic_split.py:_dotted_package` both
  accept `app.class`; one `is_dotted_name()` in the generator's shared code with `keyword.iskeyword`.

## Code facts read at `develop` 9977721cb (2026-12-02)

- `technical_checks.is_python_name(alias)` already rejects keywords. *Corrected by gate run 1:* the
  stock generator gives `class` the field `class_` with `alias="class"`; `pydantic_split.py` l.475
  then replaces the alias with `slot.source.alias` (`None`).
- `pydantic_split.after_generate_slot` / `_named_after_slot`: a slot named after itself keeps
  `slot.source.alias` as its alias.
- `RpModel` (`core/domain/base.py`) already sets `validate_by_name=True`, `serialize_by_alias=True`:
  `populate_by_name` needs no generator change.
- `schema_structure.json_name(slot)` = `underscore(alias or name)`: the documents service keys
  bodies by `class`; it fails today only because the model dumps `class_` (no alias).
- `mapper.py` l.209, l.253, l.354, l.356, l.405: `underscore(slot.name)` used as the field name
  (`getattr`, `data[...]`, `model_copy(update=...)`).
- `testkit/model_shape._field_key`: `class` is not a field, so the slot reads "without a field".
- `listing.py` uses `underscore(slot.name)` as query keys, not attributes: the schema name is right.
- linkml `CanonicalPrefixesRule` (config: `prefixmaps_contexts` only) has no `exclude`; both its
  messages start `Schema maps prefix '<prefix>'`.
- `steps._lint_problems(path)` runs `Linter(lint.yaml)`; `Run.target` is the `GenerationTarget`.
- `[tool.rp-generate]` keys are dashed aliases of `GenerationTarget` slots
  (`regenerate-command`).
- `module-size-and-layers` (open, merges last) ceilings: `pydantic_split.py` 734, `cli.py` under 300.
