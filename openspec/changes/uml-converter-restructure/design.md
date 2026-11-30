# Design: uml-converter-restructure

> Derives from: EPIC `uml-converter-restructure` ([proposal.md](proposal.md), DEC-1 to DEC-10);
> issue #343.

## Context

Code at `develop` 6d5187e5, as [`inputs/qa.md`](inputs/qa.md#what-the-code-check-found-item-by-item-develop-6d5187e5)
lists it; symbols are the reference. Every generator module is an `rp-manifest.json` input: the
worktree rule is in [`tasks.md`](tasks.md) (preamble). Record shapes the model guard accepts are
plain slotted classes ([`session-and-converter-structure` D-15](../archive/2026-11-30-session-and-converter-structure/design.md#d-15)).

## Goals / Non-Goals

**Goals:** DEC-1's items done; S1, S2, the six #545 goldens
(`tests/generator/fixtures/uml/characterisation/*.txt`), `test_uml_golden.py` and every generator
test green after each move; S3 to S7 hold. **Non-Goals:** [`proposal.md#no-gos`](proposal.md#no-gos).

## Decisions

- <a id="pd-1"></a>**PD-1 Characterisation first (DEC-10).** Recorded before any move, into
  `tests/generator/fixtures/uml/characterisation/`:
  - **S1, the reader** (`test_uml_qea_characterisation.py`, two goldens): `QeaBuilder` files dumped
    with `dump.yaml_text(read_qea(...))`. `reader_nested`: subtree `Lib` with `Lib/a`, `Lib/a/b`, a
    package `x` outside `Lib` whose class an association reaches. `reader_excluded`: the same file
    read with `excluded=("a/b",)` and with `("b",)`, both dumps in one golden.
  - **S2, the converter** (six drawings added to `test_uml_characterisation.py`, built with
    `tests/generator/uml_model.py`): `packages` (nested paths, an excluded package's class reached
    by a link, an outside class, `module_kind` tags of two kinds); `module_clash` (packages `a/x`
    and `b/x` giving one module name; two sibling packages of one name under one parent, the first
    with no note, the second with one; a module whose packages' kinds disagree); `shared_slots`
    (one slot name on classes of three packages, so a home is chosen and the imports grow once);
    `toolkit_slots` (an attribute on a toolkit slot IRI, a collection's `has_part` member role, a
    lone self role, a narrowed parent); `typed_attributes` (XSD types, `rdf:PlainLiteral`, an empty
    and a not-generated enumeration, multiplicities
    `0..1`, `1..*`, `3`, none, `x..y`); `association_class` (a link with `sub_type="Class"` and no
    `association_class`, whose end a composition would own).
  Recorded with `RP_REFRESH_GOLDEN=1 uv run pytest <file>`, then run plain twice, once under
  `PYTHONHASHSEED=1`.
- <a id="pd-2"></a>**PD-2 `uml/definitions.py` (DEC-7).** `annotation`, `description_of` (moved
  from `classes.py`, bodies unchanged) and `has_note(note) = description_of(note) is not None`.
  `convert._write_module` writes `description_of(note) or f"The {first} package …"`;
  `aggregates._OwnedEnds.owned_ends` tests `has_note(each.note)`: equal to today, since replacing
  `\r\n` cannot make a stripped text empty or not. Importers: `classes`, `slots`, `shapes`, `links`,
  `conventions`, `convert`, `aggregates`.
- <a id="pd-3"></a>**PD-3 Split `slots.py` (DEC-5).** Bodies unchanged; a private helper goes with
  its only caller; a name with two callers in two modules becomes public in the first row that
  holds it.

  | Module | Takes from `slots.py` | Imports (new modules) |
  |---|---|---|
  | `multiplicity.py` | `MULTIPLICITY`, `UNSPECIFIED`, the bound regexes, `MANY` (was `_MANY`), `MINIMUM`, `MAXIMUM` (were `_MINIMUM`, `_MAXIMUM`), `parse_bounds`, `_bounds`, `own_minimum`, `own_maximum`, `attribute_bounds`, `check_bounds` | — |
  | `shapes.py` | `URI`, `OWNED`, `LOADED_GRAPH`, `ANNOTATED`, `COMPOSITE`, `FROM_ATTRIBUTE`, `FROM_LINK`, `SHAPE_FIELDS`, `LIMIT_FIELDS`, `EXPLICIT_FLAGS`, `Usage`, `shape_of`, `is_owned`, `differing_fields`, `slot_of`, `usage_of`, `slot_identity` | `multiplicity`, `definitions` |
  | `xsd_types.py` | `PLAIN_LITERAL`, `XSD_RANGES`, `_typed`, `_typed_by_not_generated`, `_plain_type`, `_enum_named` | `shapes` |
  | `shared_slots.py` | `SharedSlots`, `choose_homes`, `shared_edges`, `share` and their helpers | `shapes`, `multiplicity`, `modules` |
  | `toolkit_slots.py` | `HAS_PART`, `MEMBER_CLASS`, `split_toolkit`, `name_slots`, `use_toolkit_slots`, `_cardinality_text` and their helpers | `shapes`, `multiplicity`, `shared_slots` |
  | `slots.py` | `attribute_usages`, `_attribute_usage` | `shapes`, `multiplicity`, `xsd_types`, `definitions` |

  No edge points back up the table, so there is no cycle. Callers (`convert`, `links`,
  `aggregates`, `conventions`) and three test files (`test_uml_rules.py`,
  `test_uml_conventions.py`, `test_uml_aggregates.py`) import from the new homes.
- <a id="pd-4"></a>**PD-4 `uml/layout.py` (DEC-6).** Takes `Layout`, `Edges`, `_references`,
  `_grown`, `_settle`, `_module_names` and `_lay_out` (public as `lay_out`) from `convert.py`,
  bodies unchanged; imports `modules` and `shared_slots`.
- <a id="pd-5"></a>**PD-5 One owner per rule (DEC-2).** `uml/packages.py` (pure) holds
  `chain(package_id, parent_of, name_of)` (today's `modules._chain`, loop guard kept),
  `is_within(path, base)`, `is_excluded(full, below, excluded)`, `is_converted(path, root,
  excluded)`, `subtree_root`, and `package_paths` with its helpers `_all_packages`, `_path_below`;
  it imports `PATH_SEPARATOR` from `modules.py`, which keeps the module names and `reachable`.
  `qea._package_paths` joins `chain(...)` over its rows; `qea._is_within` and
  `qea._Reading._is_converted` are deleted, and `_Reading.__init__` and `_check_excluded` call
  `packages.is_converted` and `packages.is_within`. The reader's and the converter's exclusion
  tests stay two functions on one `is_within`. `uml/connectors.py` (pure) holds
  `is_association_class(link) = bool(link.association_class) or link.sub_type ==
  ASSOCIATION_CLASS` and `wrong_direction(link)` (today's `links._wrong_direction`);
  `links._refusal` and `aggregates._accepted` call both; `_accepted` stays equal to today for every
  link the reader writes, and differs only for S2's `association_class` drawing, which `links.py`
  already refuses. `classes._admit`'s object-type branch stays, documented as the
  guard for a hand-built model; the reader admits object types (`CONVERTED_TYPES`).
- <a id="pd-6"></a>**PD-6 `UmlBases` and `Usage` (DEC-4).** `rp_generation.yaml` gains `UmlBases`
  (`class_uri: rp:UmlBases`; new slots `base_class`, a string, and `mixin_names`, a multivalued
  string). `mixins.compose` returns it; `classes.build_class` reads it; `Composed` is deleted.
  `Usage`'s docstring states DEC-4's reason.
- <a id="pd-7"></a>**PD-7 Indexes (DEC-1).** Each built once, before the loop that reads it; each
  result keeps today's order, and an index that replaces a `next(...)` scan keeps the first match
  (built with `setdefault`, in the order of the scan it replaces).

  | Scan today | Index |
  |---|---|
  | `_Reach.descendants` over every element per call | `_descendants` per class, computed with `_ancestors`, sorted by name |
  | `_Reach.applicable` over the compositions per call | `_applicable` per class |
  | `_Screening.unmarked_parts_of` over the compositions per whole; `fill_inside`'s `pop(0)` | compositions by whole; a `deque`; the filters `part_id in element`, `not in inside` still applied at each read, since `inside` grows |
  | `check_reach`'s `set(lost)` per loop pass | one set per pass |
  | `convert._references`' `next(...)` per child | a `by_id` map |
  | `Layout.members` over every element per module | members by path |
  | `_write_module`'s note scan of `ctx.paths` per module | first note by `below` |
  | `xsd_types._enum_named` over every element per attribute | enumerations by label, built once in `convert._usages`, passed to `attribute_usages` and `_typed` |
  | `qea._realisation`'s object-id set per row | a set built in `_load_objects` |
  | `t_diagramobjects` selected by `_boundaries` and `_placed` | selected once in `__init__` |
- <a id="pd-8"></a>**PD-8 Purity (DEC-8).** `test_uml_passes_pure.py` holds `PASS_MODULES` and
  asserts (a) it equals every `uml/*.py` stem but `qea`, `write`, `cli`, `toolkit`, `__init__`;
  (b) `.importlinter`'s new `uml-passes-are-pure` contract (`type = forbidden`, forbidding
  `rdf_persistence_generation.uml.qea`, `.write`, `.cli`) lists exactly them as `source_modules`;
  (c) by `ast`, none imports `sqlite3`, `os`, `pathlib`, `shutil`, `tempfile`, `io` or calls
  `open`. A new module of `uml/` then fails (a) until both lists name it.
- <a id="pd-9"></a>**PD-9 Passes return values (DEC-3).** `context.py` gains `Classified`, a plain
  slotted class. Each result is stored by `convert.py` on the line after the call:

  | Function (module) | Returns | `convert.py` stores |
  |---|---|---|
  | `collect_elements(ctx, model)` (`classes`), helpers and clash checks take the `Classified` | `Classified(elements, left_out, left_out_enums, class_names, tags, tag_values, drawn_toolkit)` | the seven attributes |
  | `parents(ctx, model)` (`classes`) | `(parent_of, drawn_parents)` | `drawn_parents` |
  | `name_slots(ctx, generated, toolkit)` (`toolkit_slots`) | `dict[int, dict[str, str]]` | `slot_aliases` |
  | `abstract_roots(ctx, ranges, parent_of)` (`classes`, was `mark_abstract_roots`) | `dict[int, bool]`: the value assigned today for each class it decides | `is_abstract_root` of those classes only (an undecided one keeps `None`) |

  `Context.resolve`'s `unknown_prefixes` and every `ctx.findings` call stay: they are the run's
  collector, sorted on output.

## Algorithm / approach

**Example 1, one owner for the path (PD-5).** Packages `Model(1)`, `Lib(2, parent 1)`,
`a(3, parent 2)`, `b(4, parent 3)`; `--package Lib --exclude-package b`. `chain(4)` = `(Model,
Lib, a, b)`. The reader joins it to `Model/Lib/a/b`, resolves `Lib` by its tail, and
`is_converted` drops `b` (`/b/` is in `/Model/Lib/a/b/`). The converter's `package_paths` has
`root = (Model, Lib)` and gives `b`, when an outside class sits in it, `below = (a, b)`,
`is_excluded = True`: the class is left out `excluded`. Today's results, from one `chain` and one
`is_within`.

**Example 2, the return values (PD-9).** Today `_build` calls `collect_elements(ctx, model)`, which
fills `ctx.elements`, then `parents(ctx, model)`, which reads it. After: `found =
collect_elements(ctx, model)`, then `ctx` stores `found`'s attributes, then `parent_of, drawn =
parents(ctx, model)`, then `ctx.drawn_parents = drawn`. The order is the order of lines in
`_build`, and S7 fails if `classes.py` writes `ctx.drawn_parents` again.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Leave `slots.py` re-exporting the moved names | Update callers and tests (PD-3) | A shim keeps two homes |
| Make the reader's and the converter's exclusion texts agree | Two functions on one `is_within` (PD-5) | A behaviour change, a no-go |
| Generate `Usage` or a `NamedTuple` for its order | Keep it, reason in its docstring (DEC-4) | The model guard refuses it; a generated model does not sort as a tuple |
| Key an index by a value two elements share with a plain `dict[...] = ...` | `setdefault`, in the scan's order (PD-7) | The last match would replace today's first |

## Error matrix

| Failure mode | Detected by | Response | Fallback |
|---|---|---|---|
| A move changes an output byte | S1, S2, the six #545 goldens, `test_uml_golden.py` | the builder's task gate fails; fix the move | revert the move |
| A golden differs between two runs (hash order) | PD-1's second run | the case goes to the lead; its dump sorts that list | drop the case, record why |
| A new module imports in a cycle | Python at import; `make check-architecture` | follow PD-3's import column | keep the helper in its caller |
| `association_class` (S2) differs after PD-5 | S2 | stop; `aggregates._accepted` keeps its own test, recorded as a delivery decision | `links.py` alone uses the predicate |
| `make generate` changes a generated output other than PD-6's | `make check-generated` | stop; the change is not a move | revert |
| An index changes an order or a match | S2, `test_uml_aggregates*.py` | sort or match as today | drop that index, record it |
| A module of `uml/` is missing from the purity lists | S5 (a), (b) | add it to both | none |
| A pass still writes `Context` after stage 3 | S7 | move the write to `convert.py` | none |
| Another change edited `uml/` before a stage starts | `git log` on the stage's base (task 0.1) | re-record S1, S2 on the new head first | none |

## Risks / Trade-offs

- <a id="risk-1"></a>**RISK-1** (low, medium) another change edits `uml/` meanwhile: fresh `develop` per stage, S1 and S2 recorded there.
- <a id="risk-2"></a>**RISK-2** (low, low) the unified predicate changes a hand-built model's problems: S2, the error-matrix fallback.
- <a id="risk-3"></a>**RISK-3** (medium, medium) `make generate` in a shared worktree stops other sessions: `tasks.md`'s preamble.
- <a id="risk-4"></a>**RISK-4** (low, low) `UmlBases` changes the generation model's files: accepted (DEC-4); the diff holds that class only.

## Test design

| Id | Proves | Where (lane `make test-generator`) |
|---|---|---|
| S1 | The reader's output: one file, three readings, two goldens | `tests/generator/unit/test_uml_qea_characterisation.py` |
| S2 | Six more drawings convert identically (PD-1) | `tests/generator/unit/test_uml_characterisation.py` |
| S3 | `packages.is_within`, `chain` (a parent loop ends), `is_excluded`, `is_converted`; `connectors.is_association_class`, `wrong_direction`: a positive and a negative case each | `tests/generator/unit/test_uml_packages.py`, `test_uml_connectors.py` |
| S4 | `has_note`: `None`, `""`, `" \r\n "` are no note; `"x"` is one | `tests/generator/unit/test_uml_definitions.py` |
| S5 | PD-8's (a), (b), (c); `make check-architecture` runs the contract | `tests/generator/unit/test_uml_passes_pure.py` |
| S6 | `compose` returns `UmlBases`; a domain parent and two mixins keep their order | `tests/generator/unit/test_uml_toolkit.py` |
| S7 | Outside `convert.py` and `context.py`, no module of `uml/` has an `Assign`, `AugAssign` or `Delete` whose target is `ctx.<attr>` or a subscript of it, or a call of `setdefault`, `add`, `append`, `update`, `pop`, `extend`, `clear` on `ctx.<attr>`, for `<attr>` other than `findings`; nor assigns `<x>.is_root` or `<x>.is_abstract_root` | `tests/generator/unit/test_uml_context_writes.py` |

**Tests moved or rewritten:** only the imports of `test_uml_rules.py`, `test_uml_conventions.py`,
`test_uml_aggregates.py` (PD-3) change; same lane, same assertions.

## Delivery decisions

- <a id="d-1"></a>**D-1** Builders do not use Serena: each building task runs in its own worktree
  (`tasks.md` preamble) and the session's Serena is rooted at the main checkout, so builders read
  and edit with absolute worktree paths (Read, Grep, Edit, `ast-grep`)
  (`develop/agents.adoc#serena-worktree`).
- <a id="d-2"></a>**D-2** Branches are `feat/uml-converter-restructure` (stage 1),
  `feat/uml-converter-restructure-stage-2` and `-stage-3`, as the owner named them at the session
  start; task 0.1's `-stage-1` suffix is dropped.
- <a id="d-3"></a>**D-3** Review set per stage is one L2+L3 pass (P-0005, which overrides the
  MEDIUM default of two grouped runs); the full review (L1, L2, L3 single, L4+L5 one) runs once,
  on stage 3. Tester: no (the PLAN has no `## Invariants` row asking for one; the goldens are the
  proof).
- <a id="d-4"></a>**D-4** PD-1 as recorded (task 1.1): `a/x` and `b/x` give two module names
  (`app_a__x`, `app_b__x`), so `module_clash` draws `a/x` and `A/x`, which give one; `shared_slots`
  links its three packages (`genre→book`, `chapter→genre`) so a home is chosen rather than the
  `shared_slot_across_packages` problem; multiplicity `3` is drawn `3..3`. A conversion problem
  suppresses every schema, so two clean drawings were added to record what the problem drawings
  cannot: `typed_accepted` (the accepted types, ranges and multiplicities) and `module_twins` (two
  sibling packages of one name, the second with a note). Ten goldens, not eight.
- <a id="d-5"></a>**D-5** The pure split of PD-3 leaves `slots.py` (two functions of rank B) and
  `toolkit_slots.py` (three of rank B) at module rank B, which `make clean-code` (`xenon
  --max-modules A`) refuses; the 780-line `slots.py` passed only because its many small functions
  diluted them. Kept: PD-3's homes and the gate. Changed: "bodies unchanged" is relaxed for
  `_attribute_usage`, `attribute_usages` and `_member_roles` (the fewest that reach rank A; the
  other two B functions are unchanged), which give statements to the private helpers
  `_note_stereotype`, `_in_position_order` and `_is_member_candidate` beside them;
  `_is_member_candidate` reads `usage.shape.range` before the slot lookup, both side-effect free. Rejected: relaxing the gate for these modules (it weakens a
  check for every later change); moving `attribute_usages` elsewhere (against DEC-5). S1, S2 and
  the existing goldens prove the output unchanged.
- <a id="d-6"></a>**D-6** GitNexus `detect_changes` rates stage 1 CRITICAL (140 symbols, 355
  processes). The rating comes from moving whole modules: every moved symbol counts as changed. The
  library processes it lists (`Members`, `Referrers`, `Create` …) reach `uml/` only by name, such as
  `MULTIPLICITY`, and the library never imports the generator (`library-never-imports-the-generator`).
  No behaviour moved: S1, S2, the existing goldens and `make check-generated` prove the output
  unchanged. So the stage proceeds within the owner's grant for this epic, and the rating is shown
  to the owner in the final report rather than held for a question.
- <a id="d-7"></a>**D-7** Stage 1's review (L2+L3) found no Critical. Two Warnings weaken stage 2's
  own proof, so they are taken up as a stage-2 characterisation task (2.0), committed alone before
  2.1. Under DEC-10 they are new goldens on unchanged code, not a fix pass. W2: `toolkit_slots`
  misses a lone self role on a collection and an attribute on a real toolkit slot IRI. W3: S1's
  two exclusion forms give the same model, so it cannot catch an over-matching `is_within`. W1
  (`slots.py` imports the private `xsd_types._typed`) goes to 2.4, which edits `xsd_types.py`.
  W5 (`convert.py`'s module docstring names the old homes) goes to 2.1, which edits `convert.py`.
  W4 and S9 were wrong statements in this file, fixed by the lead (`lead-fixed`).
- <a id="d-8"></a>**D-8** The error-matrix fallback of PD-5 applied in task 2.2.
  `aggregates._accepted` calling `connectors.is_association_class` (field *or* `sub_type == "Class"`)
  removed a `[boundary_owned]` problem from S2's `association_class` golden, which is a behaviour
  change. PD-5 had assumed `links.py`'s refusal would mask it, but the composition check runs on
  its own. So `_accepted` keeps its own association-class test (the field only), and
  `links._refusal` alone uses `is_association_class`. The direction rule still gets one owner:
  for an association, `_accepted`'s direction clause equals `wrong_direction(link) is None`, so it
  calls `connectors.wrong_direction` (`lead-fixed`, three lines). That closes
  `session-and-converter-structure` D-17's floor: the direction rule is no longer written in two
  homes.
- <a id="d-9"></a>**D-9** Task 2.4 dropped `convert.py` to Xenon rank B. Under D-5's rule it gains
  the helpers `_enumerations` (PD-7's enumerations by label) and `_module_notes` (the first note by
  `below`), which `_usages` and `_assemble` call. `_write_module` takes the notes index as a sixth
  parameter, under one `# noqa: PLR0913` that gives the reason. Every PD-7 row is in and none was
  dropped. Task 2.3's `make generate` renumbers `shapes.ttl`'s canonical blank nodes around the
  new `UmlBases` shape. That is the generated model change RISK-4 accepts, not a separate
  change.
- <a id="d-10"></a>**D-10** Stage 2's review (L2+L3) found no Critical. Under the floor: W1 (the
  docstring of `aggregates._ends` names the removed `links._wrong_direction`), S1 (the comment on
  `qea`'s diagram rows says "two placers" where three readers use them), S2 (the `modules.py`
  docstring still says "where a package sits"). These three are docstring-only and go to stage 3's
  close (3.3) as light chores. S3 (`wrong_direction`'s non-association branch has no row) is
  rejected: every connector golden reaches that branch through `links._refusal`.
- <a id="d-11"></a>**D-11** The full review on stage 3 (L1, L2, L3 single, L4+L5 one; P-0005) found
  no Critical. Three items are light chores (`lead-fixed`):
  - `qea.py` takes `PATH_SEPARATOR` from `modules`, so the reader and `packages` share one
    separator (L4+L5 W1, DEC-2).
  - `Classified`'s docstring gives the reason it is hand-written (L3 W1).
  - `classes.py` and `convert.py` name the current homes (L2 S4, S5), and the duplicate
    scenario-map row of `test_uml_characterisation.py` is gone (L2 W1).

  PD-9's "on the line after the call" is delivered as one store per pass in `convert.py`: a
  tuple unpack for `parents` and `name_slots`, and the helpers `_store_classified` and
  `_store_abstract_roots` (L2 S6). `test_uml_pass_signatures.py` pins the older passes only, so
  stage 3 is bound by S7 and the goldens (L2 W3). Everything else under the floor is #590.

## Open Questions

None. DEC-1 to DEC-10 ([`inputs/qa.md`](inputs/qa.md#questions-decided-for-the-owner)) and the
`design.md` size gap were accepted by the owner on 2026-11-30
([`evidence/signoff.md`](evidence/signoff.md)).
