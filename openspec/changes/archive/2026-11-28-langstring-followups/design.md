> Derives from: EPIC `langstring-followups` (proposal.md, DEC-1 to DEC-4); `langstring-support` D-8, D-17.

## Context

The findings (archived `langstring-support/design.md` D-8, D-17), located in the code at
`origin/develop` after v0.18.0:

- **F-1** `tests/feature/test_decimal_numbers.py:142-145`, step "the answer is 422 …": its message
  says the *service* answers 422; the entrypoint maps `InvalidBody` to 422, tested by
  `tests/unit/api/test_problems.py::test_every_error_class_of_the_toolkit_has_a_problem_kind`
  (row `(exceptions.InvalidBody, 422, "invalid-body")`, `:43`). The two document tests the reviewer
  named (`test_documents.py:708` accepted rows, `:721` the boolean) are already one idea each: they
  stay.
- **F-3** untested: langstring-support D-1 (an OpenAPI property rewritten to string keeps `title`
  and `description`) and a type derived from `decimal` or `float` in the OpenAPI components
  (`components.py` `_derives_from`) and in TypeScript `_scalar` (`typescript.py:101`).
- **F-6** `components.py`: `_trimmed` (`:135`) and `_shown_properties` (`:149`) both call
  `_hidden_properties` (`:55`).
- **F-8** the Examples rows "the text 3" of `decimal_numbers.feature` are misaligned, in
  `tests/feature/decimal_numbers.feature` and its signed source
  `openspec/changes/archive/2026-11-28-langstring-support/features/decimal_numbers.feature`.
- **W4** `tests/unit/persistence/test_mapper_lang_string.py:124`
  (`test_a_tagged_literal_is_refused_outside_a_lang_slot_and_a_plain_one_inside_it`, an early
  `return` for the accepted rows) and `:136`
  (`test_the_refusal_of_a_tag_points_at_the_fix_and_that_of_a_plain_literal_at_the_migration`, two
  `pytest.raises`).
- **W5** `Documents._plain(value, *, language_strings=False)` (`documents.py:367`), called with the
  flag only from `_valued` (`:292`).

## Goals / Non-Goals

**Goals:** each finding closed as below; every existing test green; generated files byte-identical
except the manifests' generator input hashes.
**Non-Goals:** S6, S7, S8 (DEC-2, DEC-3); behaviour changes.

## Decisions

- <a id="pd-1"></a>**PD-1** (F-1) Only the feature step changes: its message reads "the write was refused with
  InvalidBody (the entrypoint answers 422, test_problems.py)", and its docstring names that test.
- <a id="pd-2"></a>**PD-2** (F-3) In `tests/generator/unit/test_openapi_components.py`, at the end of the measures
  section (after its last test, about `:265`), on an inline schema built like `MULTIVALUED_MEASURES`
  there (a served class: `AggregateRoot` mixin and `rp_path`) with types `money` (`typeof: decimal`)
  and `ratio` (`typeof: float`) and slots `price` (range `money`, with a title and a description)
  and `share` (range `ratio`): `price` and `share` are `{"type": "string"}`, and `price` keeps its
  title and description. In `tests/generator/unit/test_ext_typescript.py`, after the `_scalar`
  table test, on the same schema text: both fields are `string`.
- <a id="pd-3"></a>**PD-3** (F-6) `_trimmed` computes `_hidden_properties(view, name)` once and passes the result to
  `_shown_properties` as a parameter.
- <a id="pd-4"></a>**PD-4** (F-8) Align the Examples table of both copies (whitespace only; editing the archived
  signed copy is intended, DEC-4); `cmp` the two.
- <a id="pd-5"></a>**PD-5** (W4) `:124` becomes two parametrised tests, accepted rows and refused rows; `:136`
  becomes two tests, one `pytest.raises` each. Same rows and assertions.
- <a id="pd-6"></a>**PD-6** (W5) `_plain` loses `language_strings`; a new method `_plain_language_strings(value)`
  accepts a value object `{"@value", "@language"}`, recurses through lists like `_plain`, and is
  called only where `_valued` called `_plain(value, language_strings=True)`. It keeps today's
  handling of every other value exactly: an object holding only `@id` is accepted, any other object
  refused with the same message ("a language string is a value object…").

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| move behaviour while splitting `_plain` | keep `_valued`'s three branches and their order | `_plain` is CRITICAL (API writes) |
| touch a scenario of a signed feature | whitespace only in the Examples table | a scenario change goes to the owner |
| refresh a golden or regenerate to "fix" a diff | revert the refactor | no generated file may change |

## Error matrix

| Failure mode | Detected by | Handling |
|---|---|---|
| A refactor changes output | the existing tests, the goldens, `make check-generated` | the gate fails; revert the refactor |
| The two feature copies differ | `cmp` | align both again |
| A split test loses a row | the row count per test before and after (reported) | restore the row |

## Risks / Trade-offs

- **RISK-1** (accepted): W5 touches `Documents._plain`, CRITICAL in GitNexus (API writes); the
  document, feature and container tests cover it unchanged.

## Open Questions

None.
