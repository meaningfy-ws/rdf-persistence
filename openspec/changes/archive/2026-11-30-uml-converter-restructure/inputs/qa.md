# Q&A record: uml-converter-restructure

Secondary record. The planner worked without the owner (a delegated planning session), so every
question below was decided by the planner for the owner, with options and a recommendation, and
stays open to the owner at sign-off (`../design.md#open-questions`). The EPIC cites these as
evidence.

## What the code check found (item by item, `develop` 6d5187e5)

| #343 item | State | Evidence |
|---|---|---|
| Boundary geometry out of `qea.py` | **done** (`aggregate-composition` #448) | `qea._Reading._boundaries` reads name, package and first diagram only; its docstring: "no membership and no geometry is read" |
| Indexes (S-3): ancestors, part ids, connector rows | **done** (`session-and-converter-structure` #545) | `aggregates._Reach.__init__` (`_ancestors`, `_part_ids`), `qea._Reading.connector_rows` |
| Indexes (S-3): the rest | **open** | `_Reach.descendants` scans every element per call; `_Reach.applicable` scans the compositions per call; `_Screening.unmarked_parts_of` scans the compositions per whole and `fill_inside` uses `queue.pop(0)`; `check_reach` rebuilds `set(lost)` per loop pass; `convert._references` finds each child by `next(...)` over all elements; `Layout.members` scans all elements per module; `_write_module` scans `ctx.paths` per module for the note; `slots._enum_named` scans all elements per attribute; `qea._realisation` rebuilds the set of object ids per Realisation row; `qea` selects `t_diagramobjects` twice (`_boundaries`, `_placed`) |
| One pass returns a value (`Context.dependent_on`) | **done** (#545) | `links.link_usages` returns `LinkSlots(usages, pointers)` |
| New passes take arguments, return results | **done** (#448) | `aggregates.derive_aggregates`, `check_pointers`, `package_kinds`, `conventions.convention_lines`, `missing_notes`; bound by `test_uml_pass_signatures.py` |
| The other passes fill `Context` | **open** | writers of `Context` attributes outside `convert.py`: `classes.collect_elements` and helpers (`elements`, `left_out`, `left_out_enums`, `class_names`, `tags`, `tag_values`, `drawn_toolkit`), `classes.parents` (`drawn_parents`), `slots._alias` via `name_slots` (`slot_aliases`); in `convert.py`: `paths` (set once), `_leave_inside` (pops `elements`, adds to `left_out`, `left_out_enums`) |
| One owner for package paths and exclusion | **open** | the path chain is computed twice (`qea._package_paths`, strings; `modules._chain`, tuples); `_is_within` is written twice (`qea.py:244`, `modules.py:37`); exclusion is judged twice (`qea._Reading._is_converted` filters, `modules._is_excluded` marks outside packages); the subtree root is found twice (`qea._resolve_package`, `modules._subtree_root`) |
| One owner for admission | **open, small** | the reader admits object types (`CONVERTED_TYPES`, `_unexpected`); `classes._admit` re-checks the object type for a hand-built model; package admission is the exclusion above |
| One owner for the association-class test | **open** | `qea._Reading._association_class` (PDATA1, or `SubType` case-blind); `links._refusal` (`association_class or sub_type == "Class"`); `aggregates._accepted` (`association_class` only). The string has one home since #545 F-8 (`ea_terms.ASSOCIATION_CLASS`) |
| The association direction rule (D-17 floor) | **open** | `aggregates._accepted` and `links._wrong_direction` state the same rule twice |
| `Usage`, `Composed`: generate or justify | **open** | both plain slotted classes; `UsageOrder` was dropped (#545 D-14: the model guard refuses a hand-written `NamedTuple`) |
| Split `slots.py` | **open** | 783 lines, five concerns (multiplicity, shapes, XSD typing, shared-slot homes, toolkit-slot reuse) plus attribute reading |
| Import-graph code out of `convert.py` | **open** | `Layout`, `_references`, `_grown`, `_settle`, `Edges`, `_module_names`, `_lay_out` in `convert.py`; `generator-module-cycles` (archived 2026-11-25) already removed the merge, so nothing to coordinate |
| Shared helpers across peer passes | **open** | `annotation`, `description_of` live in `classes.py`; `slots.py`, `links.py`, `conventions.py`, `convert.py` import them from a peer pass |
| "No note" rule written three times | **partly done** | compositions have one home (#448); the rule is still spelt three ways: `classes.description_of`, inline in `convert._write_module`, `(each.note or "").strip()` in `aggregates._OwnedEnds.owned_ends` |
| Import contract: the passes are pure | **open** | no contract; today only `qea.py`, `write.py`, `cli.py` touch files (sqlite3, os, pathlib, tempfile); `toolkit.py` loads the metamodel once and is passed in |

## Questions decided for the owner

- **Q1. Scope.** Every open item, or a cut? *Decided:* every open item except the full
  dissolution of `Context` (Q3); MEDIUM, three stages. → DEC-1, DEC-9.
- **Q2. One owner for package paths: the reader emits them, or one shared module?** Options: (a)
  the reader writes `below` and `is_excluded` on each `UmlPackage` (a change to
  `rp_generation.yaml`; every hand-built `UmlModel` in the tests must then supply them); (b) one
  pure module `uml/packages.py` owns the chain, `is_within`, the exclusion and the subtree root, and
  the reader and the converter both call it; (c) leave it. *Recommended and decided:* (b). → DEC-2.
- **Q3. Passes return values: how far?** Options: (a) no pass takes a `Context` (it splits into
  inputs and findings; every pass signature changes); (b) every pass that writes `Context` returns
  what it wrote, and `convert.py` is the only writer, in an order its data flow enforces, bound by
  a test; readers still read `Context`; (c) defer. *Recommended and decided:* (b). → DEC-3.
- **Q4. `Usage` and `Composed`.** Options: (a) generate both; (b) generate `Composed`, justify
  `Usage`; (c) justify both. *Recommended and decided:* (b). → DEC-4.
- **Q5. Where `slots.py`'s parts go.** Options: (a) a sub-package `uml/slots/`; (b) sibling modules
  in `uml/`. *Decided:* (b), no re-export from `slots.py`. → DEC-5.
- **Q6. Where the import-graph code goes.** Options: (a) `modules.py`; (b) a new `uml/layout.py`.
  *Decided:* (b): `modules.py` is imported by the shared-slot code, which the layout calls, so (a)
  makes a cycle. → DEC-6.
- **Q7. The shared helpers' home and the purity contract.** *Decided:* `uml/definitions.py` holds
  `annotation`, `description_of` and `has_note`; an import-linter contract forbids the passes to
  import the reader, the writer and the command, and a unit test forbids file-system and database
  modules in them. → DEC-7, DEC-8.
- **Q8. How is "no behaviour change" proven?** *Decided:* characterisation goldens recorded before
  the first move (more drawings than #545's six), the existing goldens, and `make generate` leaving
  every generated output unchanged except the manifests' input lists and DEC-4's model class. →
  DEC-10.
- **Q9. Risks.** Asked of the code and the history, not the owner: rebase against another change
  touching `uml/` (none is open today); a hand-built model reaching a predicate that behaves
  differently once unified (association class); `make generate` racing in a shared worktree. →
  `design.md` RISK-1 to RISK-4.
