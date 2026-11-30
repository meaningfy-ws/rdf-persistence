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
| I-15 | `aggregates.py` (845) and `qea.py` (946) are large | open | dropped: DEC-2 |
| I-16 | four test files' scenario-map rows are requirement/high | open: 11 rows (`passes_pure` 4, `packages` 4, `connectors` 2, `definitions` 1) | [PD-5](../design.md#pd-5) |
| I-17 | no test of the four PD-9 return shapes | open, conditional in the issue ("if the shapes start to drift") | dropped: no drift since #589; S7 and the goldens bind them |
| I-18 | S7 knows a `Context` only by the name `ctx` | open: `test_uml_context_writes.py:19`; today 124 of 124 parameters are `ctx: Context` | [PD-5](../design.md#pd-5) |
| I-19 | no golden pins the first of two enumerations sharing a label | open | dropped: a shared label is always a `class_iri` problem (`classes._check_clashes`, `classes.py:167-177`), which suppresses every schema, so no golden can observe the choice; this change does not touch `_enumerations` |
| I-20 | `wrong_direction` has no row for a non-association | rejected in D-10 | dropped: as D-10 |
| I-21 | docstrings cite other changes' PD ids as this one's | open: `test_uml_definitions.py:1` (PD-11), `convert.py:216` (PD-19), `classes.py:280` (PD-30), `classes.py:319` (PD-19), `test_uml_pass_signatures.py:1` (PD-19a) | [PD-2](../design.md#pd-2) |
| I-22 | `layout._references` raises `KeyError` where it raised `StopIteration` | open | dropped: `convert` cannot reach it (`_leave_inside` drops a removed child from `parent_of`, `convert.py:170`); either exception is a caller's error on an inconsistent hand-built input, and no test or caller catches one |
| I-23 | `make reindex` failed while the GitNexus server held the graph DB | open, tooling | dropped from this change's code: [tasks.md](../tasks.md) 0.1 and each stage close run it; a failure is a delivery decision and goes to the owner |

## Round 1 (2026-12-01, answered by the planner's recommendation)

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
