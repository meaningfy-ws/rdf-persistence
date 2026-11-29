# EPIC: session-and-converter-structure

## Appetite

MEDIUM. A behaviour-preserving restructure in two stages, one PR each: stage 1 the persistence
transaction's dependence code and the one rule it shares with the generator; stage 2 the UML
converter (`rdf_persistence_generation/uml/`). Golden-thread parents: issue #453 (the floor of the
end-of-epic reviews of `aggregate-composition`, `design.md` D-13, D-15, D-17, and
`dependent-aggregates`, `design.md` D-7, D-11, D-13); issue #343 (the deferred restructure of #229,
`converter-hardening` DEC-1), in part (DEC-8). No consumer need: the consumer depends on none of
the moved code.

## Why

`aggregate-composition` and `dependent-aggregates` shipped working code whose reviews left
structure under the floor: the transaction's cascade, whole checks and late-part guards sit in a
2300-line `session.py`; one rule (the concrete descendants of a class and its pointer slot) is
written twice, in the library and in the generator; the converter's aggregate pass is one class of
about 40 methods with constants copied across five modules and a side channel in `Context`. None
of it is broken, and each makes the next change in that code harder. The batch-mode rows of the
cascade have no test. This EPIC is planned now and delivered last of the four planned on
2026-11-28 (Rabbit-holes), so it restructures the code as the other three leave it.

## Solution outline

- **Cascade.** The dependence state and steps of a transaction move into a `Cascade`
  collaborator in a new module beside `services/dependence.py`; `Transaction` keeps the order of
  the commit's steps and delegates. The diagnosis after a refused commit asks one query for the
  late parts and one for the gone wholes instead of one per root, and still names the same root.
- **Names.** The session keyword `dependents` (the records of #226 a remove drops) becomes
  `dependent_records`, so it no longer reads one letter from `dependence` (the links of dependent
  aggregates).
- **One rule, one home.** The library's `schema_structure.py` exposes the concrete-descendants walk
  and the pointer lookup; the generator's dependence check calls them. The OpenAPI document learns
  which classes are wholes once per kit, not once per class.
- **Converter.** The aggregate pass splits into its four phases (screening, reach, owned ends,
  root comparison) over a frozen screening result, with `part_ids` and the ancestors computed
  once; the EA and report constants get one home; dependence handling is gathered, and the
  pointer names are returned instead of written into `Context`; `walk` and `cycle_through` stop
  being able to recurse or loop without bound.
- **Tests.** Characterisation tests are written and committed before each move; the two batch
  rows of the cascade get their scenarios.

What the PLAN builds and how it is checked: [`design.md`](design.md), [`tasks.md`](tasks.md).

## Key decisions

Each decision was taken by the lead for the developer on 2026-11-28 (owner away); revisit at
sign-off. Evidence is in [`inputs/qa.md`](inputs/qa.md) under the question named.

- **DEC-1**: Every item of #453 is in. *Evidence:* Q1, each item checked at 8d3a0b1a.
  *Rejected:* the library items only.
- **DEC-2**: The collaborator is a class `Cascade` in a new module
  `rdf_persistence/persistence/services/cascade.py`, one instance per `Transaction`; it takes
  plain values and callables, never the `Session`. *Evidence:* Q4; `dependence.py` promises to
  read and write nothing. *Rejected:* inside `dependence.py`; a second class in `session.py`.
- **DEC-3**: The diagnosis asks one `SELECT DISTINCT` for the removed roots that have a late part
  and one for the wholes that still hold, and picks the root to name in Python, in today's order.
  The refusal's type, message and `iris` are unchanged; only the number of queries changes.
  *Evidence:* Q5. *Rejected:* an `ASK` (cannot name the root); leaving one query per root.
- **DEC-4**: `dependents` is renamed `dependent_records` (type `DependentRecords`, function
  `discussion.dependent_records`) in `Session`, `open_session`, `Tenancy` and
  `testkit.fake_session`; `dependence` keeps its name. **BREAKING** for an in-process caller
  passing the keyword; no known consumer does. *Evidence:* Q3. *Rejected:* a bundle (it couples two
  unrelated mechanisms); a deprecated alias.
- **DEC-5**: `walk` becomes iterative and `cycle_through` skips a class already shown not to lead
  back, each proven equal to today's function by a property test that keeps today's function as
  its oracle; a difference the builder cannot remove keeps that function as it is, recorded by the
  lead as a no-go. `checks/dependence._cycles` stays as it is. *Evidence:* Q9. *Rejected:* a depth
  or size cap (it would change what a large model reports).
- **DEC-6**: The converter's aggregate pass splits by phase, `link_usages` returns the pointer
  names beside the usages, `_dependence_end` splits into two pure predicates and one recorder,
  `Usage.order` becomes a named tuple (not delivered: D-14), `check_reach` calls `wholes_of`, the reader selects
  `t_connector` once, and a test pins `convert._adopt`'s order. *Evidence:* Q7, Q10.
- **DEC-7**: One module, `rdf_persistence_generation/uml/ea_terms.py`, holds the strings EA writes
  and the converter compares (`DIRECTED`, `BIDIRECTIONAL`, the object and diagram types) and the
  report's shared strings (`ARROW`, `NO_RULE_TAIL`); `MODULE_KIND` and `DOMAIN` are bound there
  once from the generated enums. `conventions.py` and `classes.py` import nothing from `qea.py`.
  *Evidence:* Q8.
- **DEC-8**: From #343 only the indexes (S-3: `part_ids`, ancestors, connector rows) and one
  "pass returns a value" (`Context.dependent_on`) are folded in; the rest stays open there, with
  this reason commented on the issue at delivery. *Evidence:* Q2.
- **DEC-9**: Two stages, one PR each, delivered after `generic-api-collection-routes`,
  `floor-behaviour-fixes` and `assignee-release-hardening`. *Evidence:* Q6, the lead's brief.
- **DEC-10**: `schema_structure.py` gains public `concrete_class_names`, `own_pointer`,
  `pointer_of` and `inherited_pointer`, used by `dependence_links` and by
  `checks/dependence.py`; `is_whole` is replaced by `whole_class_iris(links)`, which the kit
  computes once and the OpenAPI builder receives. *Evidence:* Q11, Q12.
- **DEC-11**: Behaviour is proven unchanged by characterisation tests committed before each move,
  plus the existing suite, which changes only for the rename and moved imports. *Evidence:* Q13.

## Rabbit-holes

- **Delivery order and rebase.** This EPIC is delivered last. `generic-api-collection-routes`
  stage 2 adds a batch write through the unit of work; `floor-behaviour-fixes` adds an absence
  guard to the commit's guard list in `_send_and_confirm`; `assignee-release-hardening` touches the
  transaction's write path. All three edit the code stage 1 moves. The stage starts from a fresh
  `develop`, and the characterisation goldens are recorded on that head, never before
  (`design.md#risk-1`).
- The merged diagnosis query must keep today's choice of the first root; its order lives in
  Python, not in `ORDER BY` (DEC-3).
- Splitting `_Pass` must not change the order of problems or report lines; both are sorted in
  `result()` today, and the split keeps that sort in one place.
- `check_reach` and `wholes_of` look alike but `refuse_disagreeing` uses the empty string to choose
  its words; the reuse keeps the joined string.

## No-gos

- No behaviour change: no new refusal, message, status or query result; the only visible changes
  are DEC-4's keyword and DEC-3's query count.
- No change to `checks/dependence._cycles` (it must list every cycle).
- The rest of #343: one owner for package paths and exclusion, splitting `slots.py`, generating
  `Usage` and `Composed`, the import contract for pure passes, moving the import-graph code.
- No schema or generated-model change. (`make generate` did run: the generator package is an
  input of the `rp-manifest.json` files, so they were regenerated; and develop's library fixture
  `loan_checks_response.py` was stale since #520 and was refreshed, see Delivered.)
- No other split of `session.py` beyond the cascade.

---

## What Changes

- `Transaction`'s dependence state and steps move to `persistence/services/cascade.py`.
- The diagnosis of a refused commit with dependent parts or wholes sends two queries at most for
  them, whatever the number of roots.
- **BREAKING** `Session`, `open_session`, `Tenancy` and `fake_session` take `dependent_records`
  in place of `dependents`.
- `schema_structure.is_whole` is removed; `whole_class_iris` replaces it.
- The converter's modules are reorganised; its output is byte-identical.
- New tests: the batch rows of the cascade; characterisation of the commit requests and of the
  converter; property tests of `walk` and `cycle_through`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-aggregate-store`: "Deleting a whole deletes its dependent parts" states the batch-mode
  behaviour it already has, with two scenarios.

## Impact

`rdf_persistence/persistence/services/{session,cascade,referrers}.py`,
`rdf_persistence/collaboration/services/discussion.py`, `rdf_persistence/tenancy/services/tenancy.py`,
`rdf_persistence/testkit/fakes.py`, `rdf_persistence/api/entrypoints/{kit,openapi,router}.py`,
`rdf_persistence/schema/services/schema_structure.py`,
`rdf_persistence_generation/checks/dependence.py`,
`rdf_persistence_generation/uml/{aggregates,conventions,convert,classes,links,context,qea,ea_terms}.py`
(`slots.py` unchanged, D-14), the tests that pass `dependents=`, `tests/unit/layout_table.py`,
`CHANGELOG.md`, `architecture/index.adoc`, `architecture/data-flows.adoc`, the regenerated
`rp-manifest.json` files and `tests/fixtures/library/services/generated/loan_checks_response.py`.
No schema, no migration. The converter's output is unchanged (six goldens); of the seven request
goldens, `late_part` and `veiled_in_use` change in their diagnosis query only, as DEC-3 intends
(D-11).

## Delivered

| Item | State | PR |
|---|---|---|
| Cascade collaborator (DEC-2, PD-1) | delivered; `max_roots` parameter is `root_limit` (D-8) | #539 |
| One query per diagnosis (DEC-3, PD-2) | delivered; `veiled_in_use` changes too, `gone_whole` does not (D-11) | #539 |
| BREAKING rename `dependent_records` (DEC-4, PD-3) | delivered | #539 |
| One rule, one home; `whole_class_iris` (DEC-10, PD-4) | delivered; `AggregateOpenApi` takes `wholes` beside #520's `cascades` (D-2) | #539 |
| Batch-mode scenarios S3, S4 | delivered; both passed on the code before the refactor | #539 |
| Converter pass split, iterative walks (DEC-5, DEC-6, PD-5, PD-6) | delivered; no DEC-5 no-go applied; `_Screened` is a slotted class (D-15) | stage 2 PR |
| EA terms in one module, connector rows read once (DEC-7, PD-8) | delivered | stage 2 PR |
| `Usage.order` as a named tuple (DEC-6, PD-8) | **not delivered**: the model guard refuses a hand-written `NamedTuple`; a LinkML class would not sort as a tuple (D-14). Left to #343's `Usage` decision | — |
| Pointers returned, not written into `Context` (DEC-6, DEC-8, PD-7) | delivered; `LinkSlots` is a slotted class (D-15, D-16) | stage 2 PR |
| `_adopt` order pinned (PD-9) | delivered | stage 2 PR |
| End-of-epic review fixes F-1 to F-9 | delivered; the rest listed under the floor (D-17) | stage 2 PR |
| #343, the rest (DEC-8) | stays open, with the reason commented on the issue | — |

Delivery decisions D-1 to D-17 in [`design.md`](design.md).
