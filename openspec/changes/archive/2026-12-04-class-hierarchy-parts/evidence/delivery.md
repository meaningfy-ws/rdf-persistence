# Delivery evidence: class-hierarchy-parts

## Stage 1

### 0.1 Symbols re-read on e7ef4e2bf (2026-12-03)

`catalogue-port` merged (archive `2026-12-03-catalogue-port`). Symbols re-read on `develop` at
e7ef4e2bf: every symbol of design.md's Context table and D-1 to D-14 is where the PLAN cites it
(`specificity.most_specific`, `served_root`; `schema_structure.family`, `holds_owned_part`;
`pydantic_split.after_generate_slot`, `_get_imports`, `_defer`, `_generator`, `render`;
`typescript.range`, `_generator`; `components._generated`; `jsonld_context.build_frame`;
`Mapper._value`, `_read`, `_write`, `_model`, `_slots_of`; `Documents._typed`, `_type_of`,
`_typed_parts`, `_double_values`, `_double_value`, `_named_class`, `_settle`, `body_class`,
`stored_class`, `served_class`; `openapi.py`'s shared `_write`; `referrer_naming.named`,
`located`; `reference_collections.collection_class`; `aggregate_validators._most_specific`,
`_select`, `_chain`; `checks/hard._described_problems`; `strategies._slot_values`;
`conformance.graph_of`; `core/domain/base._keeps_type`, `RpModel._read_type`). No amendment.

`_settle`'s replace guard for a served subclass through its parent's route (D-7): a replace is
parsed with `kind`, the stored class (`Aggregates.replace` → `_replace_class`), not the route's
class; the guard then accepts a root typed that class only and refuses one typed any other class of
the family. A study shelf replaced through `…/shelves/{id}` is thus checked as a `StudyShelf`:
reachable, and its body must stay a `StudyShelf`. Nothing to change in stage 2's D-7.

### 0.2 GitNexus impact (read-only, index not re-run per the session brief)

The index reports itself 981 commits behind HEAD and does not know `specificity.most_specific`
(added by review-floor-sweep); its answers are a floor, not the blast radius.

| Symbol | Risk | Note |
|---|---|---|
| `after_generate_slot`, `pydantic_split.render` | UNKNOWN (no callers resolved) | called by linkml's generator and the pipeline; covered by the generator tests and `make generate` |
| `build_frame` | LOW | one caller, `jsonld_context.render` |
| `Mapper._value` | CRITICAL by process count (shared axes LOW) | one direct caller; every read path goes through it; the change only adds a branch for nesting slots whose range has members |
| `Documents._typed_parts`, `_double_value` | HIGH by process count (shared axes LOW) | one direct caller each; create and replace paths |
| `RpModel` | CRITICAL (202 direct: every generated model) | D-13 adds one wrap serializer that changes the dump of marked classes only |
| `most_specific` and the rest | not found (stale index) | read by hand in 0.1 |

The HIGH and CRITICAL answers are the blast radius the PLAN states (design.md Context, D-4, D-5,
D-13); delivery decision DD-1 (design.md) records going ahead on the PLAN's own mitigation.
