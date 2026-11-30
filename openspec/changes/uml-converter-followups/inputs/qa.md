# Q&A record of uml-converter-followups (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question holds the options read
from the code, the recommended answer and its evidence; every answer is a `DEC-` of
[`proposal.md`](../proposal.md#key-decisions). A different answer from the owner re-opens the PLAN,
not the EPIC. Code read on `origin/develop` at `f3f2819b3`; line numbers are of that commit.

## Triage

Each item of #590, checked against the code. "Open" means the code still has it. `I-n` ids are
this change's; the plan column names the design decision that builds it.

| Id | #590 item | State at `f3f2819b3` | Plan |
|---|---|---|---|
| I-1 | `shared_edges` scans every usage for each shared name | open: `shared_slots.py:69-72`, a `min` over all usages per name | [PD-4](../design.md#pd-4) |
| I-2 | `_used_in` rebuilt on every `_settle` loop, and again in `share` | open: called by `choose_homes` (`:49`) and `shared_edges` (`:63`) on each loop (`layout.py:87-92`); `share` builds its own `by_name` (`:146-148`) | [PD-4](../design.md#pd-4) |
| I-3 | `split_toolkit`: `each not in known` on a list; `slot_by_uri` twice per usage | open: `toolkit_slots.py:23-24`; `Usage` has no `__eq__`, so `in` compares by identity | [PD-4](../design.md#pd-4) |
| I-4 | the label index built three times | open: `layout.py:49` (`_references`), `:116` (`lay_out`), `:121` (lineage's label to id) | [PD-4](../design.md#pd-4) |
| I-5 | `Classified` repeats seven declarations of `Context` | open: `context.py:98-113` and `:130-152`; the `tag_values` comments already differ | [PD-3](../design.md#pd-3) |
| I-6 | `PATH_SEPARATOR` in `modules.py`; `rsplit(PATH_SEPARATOR, 1)[-1]` twice | open: `modules.py:12` (unused there), `qea.py:389`, `convert.py:290` | [PD-2](../design.md#pd-2) |
| I-7 | the EA aggregation value `2` in two homes | open: `shapes.py:23` `COMPOSITE` (read by `links.py:241,248`), `qea.py:140` `COMPOSITE_MARK` | [PD-2](../design.md#pd-2) |
| I-8 | `SHAPE_FIELDS` writes the cardinality names as literals; `MANY` lacks `Final` | open: `shapes.py:31-32`; `multiplicity.py:17` (the issue says `MULTIPLICITY.MANY`; the name is `multiplicity.MANY`) | [PD-2](../design.md#pd-2) |
| I-9 | `Layout.elements` no longer read | open: set at `layout.py:30`, read nowhere | [PD-2](../design.md#pd-2) |
| I-10 | `_slot_names` takes an unused `ctx` | open: `convert.py:246` | [PD-2](../design.md#pd-2) |
| I-11 | "the generated enumerations" should say "every enumeration" | open: `convert.py:93`, `xsd_types.py:58` | [PD-2](../design.md#pd-2) |
| I-12 | `_Reach.descendants` and `.applicable` return the cached lists | open: `aggregates.py:451-465`; `ancestors` (`:447`) does the same; every caller only iterates | [PD-2](../design.md#pd-2) |
| I-13 | `_write_module`'s `# noqa: PLR0913` | open: `convert.py:281`, six parameters | [PD-2](../design.md#pd-2) |
| I-14 | `convert()` is 44 lines; slot checks to `_check_slots` | open: `convert.py:375-418`, the checks at `:388-394` | [PD-2](../design.md#pd-2) |
| I-15 | `aggregates.py` (845) and `qea.py` (946) are large | open | round 1: dropped (DEC-2 (a)); round 2: in, by the owner's DEC-2, [PD-6 to PD-8](../design.md#pd-6) |
| I-16 | four test files' scenario-map rows are requirement/high | open: 11 rows (`passes_pure` 4, `packages` 4, `connectors` 2, `definitions` 1) | [PD-5](../design.md#pd-5) |
| I-17 | no test of the four PD-9 return shapes | open, conditional in the issue ("if the shapes start to drift") | dropped: no drift since #589; S7 and the goldens bind them |
| I-18 | S7 knows a `Context` only by the name `ctx` | open: `test_uml_context_writes.py:19`; today 124 of 124 parameters are `ctx: Context` | [PD-5](../design.md#pd-5) |
| I-19 | no golden pins the first of two enumerations sharing a label | open | dropped: a shared label is always a `class_iri` problem (`classes._check_clashes`, `classes.py:167-177`), which suppresses every schema, so no golden can observe the choice; this change does not touch `_enumerations` |
| I-20 | `wrong_direction` has no row for a non-association | rejected in D-10 | dropped: as D-10 |
| I-21 | docstrings cite other changes' PD ids as this one's | open: `test_uml_definitions.py:1` (PD-11), `convert.py:216` (PD-19), `classes.py:280` (PD-30), `classes.py:319` (PD-19), `test_uml_pass_signatures.py:1` (PD-19a) | [PD-2](../design.md#pd-2) |
| I-22 | `layout._references` raises `KeyError` where it raised `StopIteration` | open | dropped: `convert` cannot reach it (`_leave_inside` drops a removed child from `parent_of`, `convert.py:170`); either exception is a caller's error on an inconsistent hand-built input, and no test or caller catches one |
| I-23 | `make reindex` failed while the GitNexus server held the graph DB | open, tooling | dropped from this change's code: [tasks.md](../tasks.md) 0.1 and each stage close run it; a failure is a delivery decision and goes to the owner |

## Round 1 (2026-12-01, answered by the planner's recommendation)

Superseded in part: the owner's answers are below it.

**Q-1 Which items are in?** → DEC-1. Options: (a) every item; (b) the triage above; (c) the
efficiency items only. **Recommended: (b).** The dropped items are either conditional (I-17),
unobservable (I-19), already rejected (I-20), unreachable (I-22), tooling (I-23) or a split DEC-2
defers (I-15).

**Q-2 Split `aggregates.py` and `qea.py` now?** → DEC-2. Read, not asked: no gate refuses a long
module (`make clean-code` is Xenon `--max-modules A` by complexity; ruff has no line limit). The
seams if split: `aggregates.py` → `_Pointers` and `check_pointers` (`:676-775`, about 100 lines)
to a new `pointers.py`, `_End`, `_ends`, `_OwnedEnds` (`:63-97`, `:550-606`) to `owned_ends.py`;
`qea.py` → `_StateMachines` (`:762-946`, about 185 lines) to `qea_states.py`. A new `qea_*`
module must be added to the forbidden list of `uml-passes-are-pure` and to the exclusions of
`test_uml_passes_pure.py` (a), a new pass module to both lists. Options: (a) leave both; (b) split
both along these seams; (c) split `qea.py`'s state machines only. **Recommended: (a).**

**Q-3 How does `Context` stop repeating `Classified`?** → DEC-3. Options: (a) `Context` holds
`classified: Classified` and the 56 reads become `ctx.classified.<attr>` (8 modules, one test);
(b) `Context` subclasses `Classified` (no read changes); (c) leave. **Recommended: (a).**

**Q-4 Measure the efficiency items?** → DEC-4. Read, not asked: no large-model fixture exists in
the repository (no `.qea` file; the drawings in `tests/generator/unit/test_uml_characterisation.py`
and `tests/generator/uml_model.py` hold a handful of classes each). Options: (a) skip the timing,
state the scan counts before and after; (b) a one-off timing on a synthetic model, numbers in
`evidence/`; (c) a committed perf test. **Recommended: (a).**

**Q-5 Stages and order?** → DEC-5. Options: (a) one stage; (b) two, structure then efficiency;
(c) two, efficiency then structure. **Recommended: (b).**

**Q-6 What level do the 11 map rows take?** → DEC-6. Options: (a) `none`, the evidence citing
`uml-converter-restructure` design S3 to S5; (b) requirement/medium. **Recommended: (a)**:
`rp-uml-import` has no requirement on internal predicates or purity, and the restructure's S7 rows
are already `none`.

No test-scenario or risk question went to the owner: the scenarios are the existing goldens
(behaviour unchanged) and the risks come from this change's own context
([`design.md#risks--trade-offs`](../design.md#risks--trade-offs)).

## The owner's answers to round 1 (2026-12-01, through the coordinator)

- **DEC-1: (b) accepted**, 17 in and 6 out; DEC-2's change below brings I-15 in (18 in, 5 out).
- **DEC-3: (a) accepted.** `Context` holds one `classified`.
- **DEC-4: (a) accepted.** Count the passes, no timing.
- **DEC-6: kept as recommended.**
- **DEC-2: changed.** The owner's words: "split, as they and other modules must follow the best
  practices of clean code; at that size they deserve modules of their own, with submodules and
  logic, and a proper clean Cosmic-Python architecture refactoring." The coordinator's brief adds:
  sub-packages with cohesive submodules, one concern each, designed per `cosmic-python`, not a
  mechanical move; the same standard for every module of `uml/` (a table of each with its lines,
  statements and concerns, and a decomposition for each that mixes concerns or is too large); a
  size and cohesion threshold as a new DEC; the rest of the generator and the library out of scope
  (a no-go with a todo); behaviour unchanged; the purity and import-linter contracts updated and
  still enforced; GitNexus impact before each move, a CRITICAL rating to the owner; the appetite
  re-sized and the change re-staged, the index items still reviewed alone; DEC-6 kept.

## Round 2 (2026-12-01, answered by the planner's recommendation)

Read for this round: the statistics of every `uml/` module (lines, statements by `ast`, top-level
definitions and their docstrings; [`design.md#module-map`](../design.md#module-map)); the
`cosmic-python` skill (layer contract, `PR-COMPONENT-FIRST`, `CC-SRP`, `AP-OVER-FRAGMENTATION`,
`BP-DOMAIN-REVEALING-NAMES`); `pyproject.toml` (`rp-uml2linkml = "rdf_persistence_generation.uml.cli:main"`);
`docs/modules/ROOT/pages/howto/uml-to-linkml.adoc` (it names the public reader
`rdf_persistence_generation.uml.qea.read_qea`); the three AST guards (`test_uml_context_writes.py`,
`test_uml_ea_terms.py`, `test_uml_passes_pure.py`), which read only `uml/*.py`, not sub-packages.

**Q-7 What threshold makes a module too large or mixed?** → DEC-7. Options: (a) cohesion only,
no number; (b) one concern per module and at most 300 lines, enforced by a guard test with an
allow-list that empties as the splits land; (c) the same at 400 lines. **Recommended: (b).**
At 300, seven modules are over (`qea`, `aggregates`, `convert`, `workflows`, `classes`,
`conventions`, `links`), and each of them mixes concerns; every module under 300 but
`toolkit_slots` holds one. At 400, `links` (361) would stay with three concerns. A number without
a test drifts back; cohesion without a number is a judgement each review repeats.

**Q-8 Does `uml/` take the four cosmic-python layers?** → DEC-8. Options: (a) `uml/` becomes a
component with `models/`, `adapters/`, `services/`, `entrypoints/`, enforced by an import-linter
`layers` contract beside the purity contract; (b) concern sub-packages in the flat `uml/`, the
purity contract as the only layer rule; (c) the splits now, the layers in a later change.
**Recommended: (a).** The skill says a component holds the four layers and the owner asked for a
cosmic-python refactoring; the purity contract already draws the line (passes import neither the
reader, the writer nor the command line), so the layers name what is enforced. (b) keeps a flat
package of 30 modules; (c) moves every module twice.

**Q-9 What do a sub-package's `__init__.py` and its cross-module names look like?** → DEC-9.
Options: (a) every `__init__.py` empty, callers import from the submodule that defines the name,
a helper one sibling uses loses its underscore; (b) each `__init__.py` re-exports its package's
public names. **Recommended: (a)**, with one exception, DEC-10: one import path per name (the
restructure's no-shim rule), and GitNexus and `ast-grep` find each name in its home.

**Q-10 What becomes of the documented public reader path?** → DEC-10. Options: (a) it becomes
`rdf_persistence_generation.uml.adapters.qea.read_qea`, exported by `adapters/qea/__init__.py`, with
the how-to page and a `CHANGELOG.md` *Changed* entry; (b) `qea/` stays at `uml/qea/`, outside the
layers, so the path holds; (c) an alias at the old path. **Recommended: (a).** The version is
0.22.0, a changed import path is announced in the changelog, and the reader is an adapter; (b)
leaves one adapter outside its layer; (c) is a shim, which DEC-9 refuses.

**Q-11 In which order?** → DEC-5 (revised). Options: (a) structure; layers (the modules that do
not split move); `qea`; `aggregates`; `classes` and `links`; `conventions`, `workflows`, `convert`
and `toolkit_slots`; indexes; (b) indexes before the splits; (c) the splits in flat packages
first, the layers last. **Recommended: (a).** Each module moves once, into its final home; the
reader goes first because its two goldens pin it alone; the index edits stay last and alone (DEC-5's
reason); (c) moves the split modules twice.

## The owner's answers to round 2 (2026-12-01, through the coordinator)

All accepted as recommended: DEC-5 (a), DEC-7 (b), DEC-8 (a), DEC-9 (a), DEC-10 (a); DEC-1's 18
items in and 5 dropped; the LARGE appetite. No gate re-run: the PLAN already defaulted to these
answers (run 2, 8.83/10, `evidence/clarity-gate.md`).
