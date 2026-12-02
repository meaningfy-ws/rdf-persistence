# Design: generator-consumer-schemas

> PLAN, design half. Parent EPIC: `generator-consumer-schemas` (proposal.md), #709, #710, #695.
> Decisions DEC-1 to DEC-6 are the EPIC's; D-1 to D-4 below are the PLAN's.

## D-1

**A keyword slot's field (DEC-1, DEC-2).**

Generator. The stock generator already names slot `class` `class_` with `alias="class"`
(linkml `pydanticgen.py` l.575-583), and `_named_after_slot` is already true for it
(`is_python_name("class")` is false). The bug is `pydantic_split.py` l.475, which replaces the alias
with `slot.source.alias` (`None`). Fix, one line: `fields["alias"] = slot.source.alias or
slot.attribute.alias`. `_named_after_slot` does not change.

Library. `schema_structure.field_name(name: str) -> str`: `underscore(name)`, with `_` appended
when that is a keyword (`keyword.iskeyword`), which is what linkml's `make_valid_python_identifier`
gives for every lower-case keyword. It takes the slot's name, so both `SlotDefinition` (mapper) and
`SlotShape` (`model_shape`) callers pass `slot.name`. The mapper (`mapper.py` l.209, l.253, l.354,
l.356, l.405) and `testkit/model_shape._field_key` (its `by_name`) call it in place of
`underscore(slot.name)`. Nothing else changes: `json_name`, the documents service and listing keep
the schema name.

Example: slot `class`, `slot_uri: lib:class` → `class_: list[str] | None = Field(None, alias="class", …)`;
`Note.model_validate({"class": [x]}) == Note.model_validate({"class_": [x]})`;
`note.model_dump()["class"] == [x]`.

## D-2

**The prefix exclusion (DEC-3).**

- `rp_generation.yaml`: slot `canonical_prefixes_exclude` (title "Canonical prefixes exclude",
  a description), alias `canonical-prefixes-exclude`, `slot_uri: rp:canonicalPrefixesExclude`,
  `range: string`, multivalued, on `GenerationTarget`. No `cli_flag`.
- `steps.py`: `_lint_problems(path, excluded)` skips a problem whose `rule_name` is
  `canonical_prefixes` and whose message's prefix, read by
  `CANONICAL_PREFIX = re.compile(r"^Schema maps prefix '([^']+)'")`, is in `excluded`;
  `lint_problems(run)` passes `run.target.canonical_prefixes_exclude or []`. Both linkml messages
  (linkml `rules.py` l.445-457) start that way with the schema's prefix, so naming it silences both
  for that binding and nothing else.
- `user-manual/generate.adoc`: the key in the `[tool.rp-generate]` table, one line on when to use it.

## D-3

**One dotted-name test (DEC-4).** `schema_structure.is_dotted_name(text: str) -> bool`: every
dot-separated part `isidentifier()` and not `keyword.iskeyword`. It lives in the library, not in
`technical_checks.py`, because `uml` is in the import contract `works-without-the-generate-extra`
(`.importlinter` l.130-153) and `technical_checks.py` imports linkml. Used by
`uml/entrypoints/cli._python_package` and `pydantic_split._dotted_package`. `pydantic_split.py`
grows by at most 2 lines in total for D-1 and D-3 (734 today).

## D-4

**The test bed.** The toy library's `Note` (`tests/fixtures/library/books.yaml`) gains an optional
multivalued slot `class` (title "Class", a description, `slot_uri: lib:class`, `range: uriorcurie`;
the hard check requires title and description). `make generate` regenerates the toy's Python,
TypeScript, OpenAPI, context, shapes, lock and docs; `make refresh-served-golden` the served
goldens, whose diff is checked to hold only the new slot.

## Anti-patterns

| Don't | Why |
|---|---|
| Rename every `underscore(slot.name)` | listing keys and JSON keys are schema names (DEC-2) |
| Lint-refuse keyword slot names | the vocabulary is the consumer's (DEC-1) |
| Patch or subclass linkml's rule | the toolkit filters its own problem list (rabbit-hole) |
| Match the whole linkml message | only the leading prefix is needed; less to break on upgrade |
| Import `technical_checks` from `uml` | breaks `works-without-the-generate-extra` (D-3) |
| Hand-edit generated files or goldens | `make generate`, the refresh targets (AGENTS.md) |

## Error matrix

| Input or state | Result | Test |
|---|---|---|
| Slot `class`, no alias | field `class_`, alias `class` | T1 |
| Dict with `class` or `class_` | both validate; dump writes `class` | T1 |
| Dict with both `class` and `class_` | `ValidationError` (`extra_forbidden`); a body gives `InvalidBody` | T1 |
| Keyword slot with a Python alias (`alias: klass`) | generator: stock field `klass`, unchanged; mapper: RISK-4 | — |
| Soft keyword (`type`, `match`) | a valid name, unchanged | T5 |
| Mapper writes then reads a `Note` with `class_` set | isomorphic graph, equal model | T2 |
| Book with that note through `round_trip` | passes | T2 |
| model-shape check on the toy | neither "slot without a field" nor "field without a slot" for `class` | T3 |
| `rml` legacy binding, no key | lint fails, `canonical_prefixes` | T4 |
| Same with `canonical-prefixes-exclude = ["rml"]` | lint passes | T4 |
| Key names `rml`; schema also binds `dct` non-canonically | lint fails on `dct` only | T4 |
| Key names a prefix the schema does not bind | no effect, no error | T4 |
| Key not a list of strings | `ConfigError` (target validation, as today) | T4 |
| `python_package` `app.class` (UML prefixes file; schema annotation) | `PrefixesFileError`; `SchemaGenerationError` | T5 |
| `app.models`, `app.match` | accepted | T5 |
| linkml changes the message's start | T4 fails (RISK-1) | T4 |

## Risks

- **RISK-1** A linkml upgrade rewords the message; the filter stops matching and the consumer's
  lint fails again. Likelihood low, impact medium (loud, not silent). Mitigation: T4 lints through
  real linkml.
- **RISK-2** A consumer reads `class_` from a dump. Likelihood low (the slot could not be written),
  impact low. Accepted, and declared BREAKING (DEC-5).
- **RISK-3** The toy's new slot ripples through goldens and the lock. Likelihood high, impact low:
  the diff is generated and reviewed in task 1.4 for the new slot only.
- **RISK-4** Pre-existing, out of scope: the mapper reads every slot by `underscore(slot.name)`, so
  a slot with a Python alias other than its name (`alias: klass`) has field `klass` and the mapper
  raises `AttributeError`. No toolkit or toy slot does this today. Accepted; a follow-up issue
  (task 1.5).

## Delivery decisions

Taken by the lead (R-0007), shown to the owner at the end.

- **D-5** One builder runs tasks 1.1 to 1.4 in order, in the one worktree
  `.worktrees/generator-consumer-schemas`. Every task edits a manifest input and needs
  `make generate` before any pytest, so the tasks cannot run in parallel; one builder per task
  would cost four fresh starts for about forty lines of production code (R-0020). The builder
  runs `make generate` there (it owns the worktree); it does not commit.
- **D-6** The session started in the main checkout, so Serena reads the main checkout: the builder
  reads and edits only by absolute worktree paths, with Read, Grep and Edit, not Serena.
- **D-7** The toy's new slot also changes the reviewed shape snapshot (`tests/fixtures/model-shape.yaml`,
  `make refresh-snapshot`): RISK-3, the diff holds only `Note.class`.
- **D-8** (lead-fixed, after the first `make check-all`) `class` is a `Note` *attribute*, not a
  schema slot listed in `Note.slots`: 27 generator tests plant faults by replacing the text
  `slots: [text, about]` and `slots:\n  isbn:` in `books.yaml`, and the first placement removed
  both anchors. The generated field, goldens and lock are the same. `make test-containers` is
  not re-run for it: no adapter changed and the model is the same.

### Review of stage 1 (L2+L3, one pass): no Critical; under the floor

- R-W1 `test_lint_exclude.py`: the non-list `ConfigError` test passes without the change (an
  unknown key is refused too); assert the type message or drop it with its map row.
- R-W2 `test_lint_exclude.py`: the test repeats `steps.PREFIX_RULE` and `CANONICAL_PREFIX`;
  import them.
- R-W3 the keyword field-name rule lives in `schema_structure.field_name`, `technical_checks`
  l.49 and the stock generator; pinned by `test_a_field_name_is_what_the_generator_names_the_field`;
  name that test in a comment at both.
- R-S4 no case proves the `rule_name` guard of `steps._excluded`; accepted (needs another rule's
  fixture naming the prefix).
- R-S5 add the soft keywords `match` and `type` to the `field_name` pinning test.
- R-S6 T3 runs on a hand-built model; the toy case rests on the shape snapshot; accepted.
