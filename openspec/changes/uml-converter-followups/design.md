# Design: uml-converter-followups

> Derives from: EPIC `uml-converter-followups` ([proposal.md](proposal.md#key-decisions), DEC-1
> to DEC-6); issue #590. Code at `f3f2819b3`; items `I-n` and lines in
> [`inputs/qa.md#triage`](inputs/qa.md#triage).

## Context

The restructure's proof stands: 16 characterisation goldens
(`tests/generator/fixtures/uml/characterisation/*.txt`), `test_uml_golden.py`, S7 and the purity
contract. Every generator module is an input of the 28 `rp-manifest.json` files.

## Goals / Non-Goals

**Goals:** the 17 items DEC-1 keeps, with [S1 to S4](#test-design) green. **Non-Goals:**
[proposal.md#no-gos](proposal.md#no-gos).

## Decisions

- <a id="pd-1"></a>**PD-1 Proof.** No golden is refreshed. A task is done when S1 and its own test
  pass and `make check-generated` changes only the manifests' `inputs` entries (`sha256`).
- <a id="pd-2"></a>**PD-2 Stage-1 edits** (bodies otherwise unchanged):

  | Item | Edit |
  |---|---|
  | I-6 | `PATH_SEPARATOR: Final = "/"` moves to `packages.py`; `packages.leaf_of(path: str) -> str` returns `path.rsplit(PATH_SEPARATOR, 1)[-1]`; `qea.py:389` and `convert.py:290` call it |
  | I-7 | `ea_terms.py` defines `NOT_MARKED`, `SHARED_MARK`, `COMPOSITE_MARK` (0, 1, 2), one per line; `qea.py:140` and `shapes.COMPOSITE` go; `links.py` compares with `COMPOSITE_MARK` |
  | I-8 | `SHAPE_FIELDS` names `MINIMUM`, `MAXIMUM`; `MANY: Final` |
  | I-9, I-10 | `Layout.__init__` reads `elements` into `_members` and no longer stores `self.elements`; `_slot_names(usages)` |
  | I-11 | both docstrings say "every enumeration" |
  | I-12 | `_ancestors`, `_descendants`, `_applicable` hold tuples; the three accessors return them, default `()` |
  | I-13 | `Built` gains `notes` (`_module_notes(ctx)`, built in `convert`); `_write_module` reads `built.notes`, drops its `notes` parameter (five left) and the `noqa` |
  | I-14 | `_check_slots(ctx, model, elements, aggregates, usages)` holds `convert.py:388-394` and returns `(usages, toolkit_usages)` |
  | I-21 | each cited id names its change, checked against the archived designs: "PD-19 of `session-and-converter-structure`" |
- <a id="pd-3"></a>**PD-3 `ctx.classified` (DEC-3).** `Context.__init__` sets
  `self.classified = Classified()` and drops the seven attributes; `_store_classified` becomes
  `ctx.classified = found`; each read `ctx.<attr>` becomes `ctx.classified.<attr>`;
  `_leave_inside` writes through `ctx.classified`. S7 still sees these writes: its chain walk
  stops at `ctx.classified`; S7 gains the case `ctx.classified.elements[k] = v` (one offence).
- <a id="pd-4"></a>**PD-4 Indexes (stage 2, DEC-4).** `lay_out` builds once, in usage order:
  `by_name: dict[str, list[Usage]]`, `used_in: dict[str, set[ModulePath]]` (from `by_name`, as
  `_used_in` did) and `by_label` (a dict comprehension, last wins, as today). `choose_homes(used_in,
  reach)`, `shared_edges(by_name, used_in, homes, by_label)` (its `min` over `by_name[name]`),
  `share(ctx, by_name, module_of, homes, lineage)`, `_references(elements, usages, parent_of,
  by_label)`; lineage's label to id is `{label: e.uml_class.object_id for label, e in
  by_label.items()}`. `_used_in` goes. `split_toolkit` calls `slot_by_uri` once per usage and
  appends to one of two lists, in usage order; `name_slots`' own lookup stays (a cache is new
  state).
- <a id="pd-5"></a>**PD-5 Tests and map (DEC-6).** The 11 rows of I-16 become
  `none,,,,none,design S3|S4|S5 (uml-converter-restructure)`. New rows for S2 and S3 at `none`,
  evidence `design S2|S3 (uml-converter-followups)`. `make refresh-map` lists no unmapped test.

## Algorithm / approach

**Example (PD-4).** Usages `title@Book`, `title@Shelf`, `size@Shelf` in modules `a`, `b`; `_settle`
loops twice. Today: `_used_in` runs four times (two per loop), `shared_edges` scans all three usages
for `title` on each loop, `share` groups again, `_references` reads them: 8 passes. After: one grouping, then
dict reads; `title`'s first usage is `min` over its own two. Same homes, edges and slots. Scan
count per `lay_out`, `k` loops and `S` shared names: today `2k + kS + 2` passes and three label
indexes; after, two passes (the index and `_references`) and one label index.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Build `by_label` with `setdefault` | a dict comprehension | today the last element of a label wins (rabbit-hole) |
| Iterate `used_in` sorted or regrouped | keep first-appearance order of `usages` | `homes` and `min` ties follow it |
| Copy a tuple in each `_Reach` accessor | store tuples once | I-12 must not add a copy per call |
| Write `qea`'s marks as a tuple target | one assignment per line | S9's `_defined_at_module_level` reads `ast.Name` targets only |
| Keep `PATH_SEPARATOR` re-exported by `modules` | update every importer | no re-export shims |

## Error matrix

| Failure | Detected by | Response | Fallback |
|---|---|---|---|
| An output byte changes | S1 | the task stops, reports to the lead | revert that edit, record a D- |
| An index changes an order or match | S1, `test_uml_aggregates*.py` | rebuild as the anti-patterns say | drop that index, record a D- |
| A diff under `**/generated/**` beyond manifest hashes | `make check-generated` | stop; not a refactor | revert |
| A rebase conflict in a manifest | `git rebase` | take `develop`'s file, run `make generate`, commit | none: never merge hashes by hand |
| A changed function drops to Xenon rank B | `make clean-code` | give statements to a private helper beside it (restructure D-5) | the owner |
| A `Context` parameter named other than `ctx` | S3 | rename it | none |

## Risks / Trade-offs

- <a id="risk-1"></a>**RISK-1** (medium, low) `toy-service-without-workarounds` regenerates the
  manifests: [tasks.md](tasks.md#parallel-work) rebase rule.
- <a id="risk-2"></a>**RISK-2** (low, medium) another change edits `uml/` first: task 0.1 checks
  `git log f3f2819b3..origin/develop -- rdf_persistence_generation/uml/`.
- <a id="risk-3"></a>**RISK-3** (low, low) a builder's `make generate` in the lead's worktree stops
  other pytest sessions: own worktree per task.

## Test design

| Id | Proves | Where (lane `make test-generator`) |
|---|---|---|
| S1 | output unchanged: 16 characterisation goldens, the golden schemas | `test_uml_characterisation.py`, `test_uml_qea_characterisation.py`, `test_uml_golden.py` |
| S2 | `leaf_of`: `"a/b/c"` gives `"c"`, `"c"` gives `"c"`, `""` gives `""` | `test_uml_packages.py::test_leaf_of` |
| S3 | every parameter annotated `Context` under `uml/` is named `ctx`; a case `def f(c: Context)` is flagged | `test_uml_context_writes.py::test_every_context_parameter_is_named_ctx` |
| S4 | S9 names the three marks; `_defined_at_module_level` reads tuple targets | `test_uml_ea_terms.py` |

No test moves; `test_uml_context_writes.py` and `test_uml_ea_terms.py` gain cases in the same lane.

## Delivery decisions

(none yet)

## Open Questions

None: DEC-1 to DEC-6 default to the recommendation until the owner answers.
