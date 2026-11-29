# Q&A record: session-and-converter-structure

Secondary, preserved, never groomed. The owner was away on 2026-11-28; the lead delegated every
decision to the planner. Each question below is one the planner would have asked the developer,
with the options, the answer taken and its evidence. Three rounds (MEDIUM cap). Seeds:
`inputs/seed.md` (#453, #343, the lead's brief); code at `develop` 8d3a0b1a.

## What the code check found (2026-11-28, the planner)

- The cascade state and methods named by #453 live on `Transaction`, not on `Session`
  (`rdf_persistence/persistence/services/session.py`: `_parts`, `_wholes`, `_unlated`,
  `_cascaded` at lines 1380-1388; `_cascade` to `_note_unlated` at 1756-1916; `_refuse_gone_wholes`
  and `_refuse_late_parts` at 2161-2181). The file has 2300 lines.
- `services/dependence.py` is pure ("Nothing here reads or writes a store", its docstring); the
  collaborator holds state and queries, so it cannot live in that module without breaking its
  stated contract.
- `dependents` (the #226 pairs of a dependent record and its link, `referrers.Dependents`) and
  `dependence` (the `DependenceLink`s of dependent aggregates) are keywords of `Session`,
  `open_session`, `Tenancy.__init__` and `testkit.fake_session`, forwarded at `kit.py:289-290`,
  `tenancy.py:226,233`, `fakes.py:572,576`. 14 test files pass `dependents=`. The consumer
  (`mapping-workbench-v2`) passes neither keyword (grep, 2026-11-28): it builds its service through
  the kit.
- `is_whole` (`schema_structure.py:714`) calls `dependence_links(view)` once per class; its one
  caller is `AggregateOpenApi.remove` (`openapi.py:572`), built once per served class in
  `router.py:566`.
- The generator's `checks/dependence.py` re-implements `_concrete_iris`/`_names_pointer` of
  `schema_structure.py` by name (`_concrete`, `_own_pointer`, `_pointer_of`, `_inherited_pointer`).
  The generator may import the library (it already imports `annotation_text`, `served_roots`).
- Converter: `DIRECTED` and `BIDIRECTIONAL` are written in `aggregates.py:39-40` and
  `links.py:43-44`; `ARROW` in `aggregates.py:41` and `conventions.py:56`; `MODULE_KIND` and
  `DOMAIN` in `aggregates.py:37-38` and `convert.py:82-83`; `NO_RULE_TAIL` in `aggregates.py:42`
  and `context.py:27`. `conventions.py:28` imports `ENUMERATION_TYPE`, `STATECHART_TYPE` from
  `qea.py`; `classes.py:41` imports `CLASS_TYPE`, `ENUMERATION_TYPE` from it.
- `qea.py` selects `t_connector` three times (lines 578, 726, 828); `_hidden` is the second.
- `Usage.order` is a bare `tuple[int, int, str]`; `conventions.py:76` reads `usage.order[0]`.
- `Context.dependent_on` is written by `links._dependence_end` (`links.py:158-180`) and read by
  `classes.py:254` and `links.py:345`; `_dependence_end` returns the strings `"whole"`/`"part"`.
- `_Pass.walk` recurses once per level of the composition tree (`aggregates.py:370-382`), so a
  chain of about 1000 part classes exceeds Python's default recursion limit; `cycle_through`
  (`aggregates.py:391-404`) enumerates simple paths. `checks/dependence._cycles` enumerates every
  elementary cycle, which its problem messages require (one problem per cycle).
- The three goldens of the converter (`tests/generator/fixtures/uml/golden/stage1`, `stage2`) hold
  no composition with a dependent part; `test_uml_aggregates.py` (28 tests) and
  `test_uml_own_graph_generated.py` cover the pass by rows.
- The batch rows of `dependent-aggregates` design.md (error matrix rows "Unit of work in batch mode
  removing a whole" and "Batch mode: a part of a whole removed in an earlier batch") have no test
  (D-11 W3).
- `FakeStore` records every query and update text in `sent` (`fakes.py:215`), so a test can pin
  the requests a commit sends.

## Round 1: scope and shape

### Q1. Which items of #453 are in?
- Options: (a) all; (b) the Session and library items only, the converter later; (c) all but the
  exponential-path items.
- Answer: (a) all, in two stages (DEC-1, DEC-9).
- Evidence: every item still holds at 8d3a0b1a (above); the lead's brief expects two stages.

### Q2. How much of #343 is folded in?
- Options: (a) all of it; (b) the items that this restructure touches anyway; (c) none.
- Answer: (b): the index item (S-3) for `part_ids`, ancestors and connector rows, and one instance
  of "passes return values" (`Context.dependent_on` becomes a returned mapping). The rest stays in
  #343 with the reason recorded (DEC-8).
- Evidence: one owner for package paths touches `qea.py`, `modules.py`, `classes.py`, `links.py`
  at once; splitting `slots.py` is 783 lines on its own; generating `Usage`/`Composed` is a model
  change (D-24); an import contract that the passes are pure fails today because
  `aggregates.py` imports `slots.py`, which imports `classes.py`, which imports `context.py`.
  Each is a restructure of its own, beyond MEDIUM.

### Q3. `dependents` and `dependence`: bundle, rename or leave?
- Options: (a) bundle both into one value object; (b) rename `dependents` to
  `dependent_records` (type `DependentRecords`), keep `dependence`; (c) rename and keep the old
  keyword as a deprecated alias; (d) leave.
- Answer: (b), BREAKING in the CHANGELOG (DEC-4).
- Evidence: the two serve unrelated mechanisms (#226 comment drops vs dependent-aggregate
  cascade), so a bundle couples them; the manual and the docstrings already call the #226 records
  "dependent records" (`_refuse_dependents_of_removed`); no consumer passes the keyword (grep of
  MWB2); 0.x, so an alias is ceremony nobody needs.

### Q4. Where does the collaborator live?
- Options: (a) inside `dependence.py`; (b) a new `persistence/services/cascade.py`; (c) a class
  inside `session.py`.
- Answer: (b) (DEC-2).
- Evidence: `dependence.py` promises purity; (c) leaves the file as large as before.

### Q5. One query instead of one per root in the diagnosis?
- Options: (a) yes, `SELECT` of the roots/wholes that fail, then the same first-in-order choice in
  Python; (b) an `ASK` that only says whether any fails, then the per-root loop; (c) no.
- Answer: (a) (DEC-3).
- Evidence: the refusal names the first root in sorted order (`_refuse_late_parts`) or the first
  whole by name (`_refuse_gone_wholes`); an `ASK` cannot name one, so (b) still asks per root on
  the refusal path. A `SELECT DISTINCT` with the order chosen in Python does not depend on how a
  store orders IRIs.

### Q6. How many stages?
- Options: one PR; two (library, converter); three (library, generator check, converter).
- Answer: two (DEC-9); the generator check and `is_whole` go with stage 1 (they are one rule of the
  library and its one reader).
- Evidence: the two halves share no file; each fits one review set.

## Round 2: the converter and the one rule

### Q7. How is `_Pass` split?
- Options: (a) by phase, each class a pass over a frozen result of the previous one; (b) mixins of
  one class; (c) module functions.
- Answer: (a): screening, reach, owned ends, root comparison, with one shared findings collector
  (DEC-6).
- Evidence: #453 names these four; `_Pass.result` already runs them in that order
  (`aggregates.py:537-548`); a frozen screening result is what makes caching `part_ids` and the
  ancestors safe (`refuse_inside_generalisations` changes `parent` during screening).

### Q8. One home for the converter constants?
- Options: (a) a new `uml/ea_terms.py`; (b) `naming.py`; (c) the generated enums directly at each
  use.
- Answer: (a) for the EA strings and the report strings (`DIRECTED`, `BIDIRECTIONAL`, `ARROW`,
  `NO_RULE_TAIL`, the object and diagram types); `MODULE_KIND` and `DOMAIN` are defined there once
  from the generated `RpAnnotation` and `ModuleKind` (DEC-7).
- Evidence: `naming.py` is about names, not EA vocabulary; the generated enums give no EA strings.

### Q9. `cycle_through` and `walk`: fix or no-go?
- Options: (a) fix both; (b) fix `walk` only; (c) no-go both.
- Answer: (a), each proven equal to the current function by a property test that keeps the
  current one as the oracle; if the property test finds a difference the builder cannot remove,
  that function stays as it is and the lead records a no-go (DEC-5).
  `checks/dependence._cycles` is a no-go: it must list every elementary cycle.
- Evidence: `walk`'s order is the depth-first preorder, which an explicit stack reproduces;
  `cycle_through` asks for one cycle, and a depth-first search that skips a class already shown
  not to lead back finds the same first cycle in the same sorted order (argued in `design.md`,
  pinned by the property test).

### Q10. `Context.dependent_on`?
- Options: (a) `link_usages` returns it beside the usages and `convert` passes it to the class
  builder; (b) leave the side channel.
- Answer: (a); `_dependence_end` splits into two pure predicates and one recorder (DEC-6).

### Q11. `is_whole` once per view?
- Options: (a) a `functools.cache` keyed on the view; (b) the kit computes the links once and the
  OpenAPI builder takes the set of whole classes.
- Answer: (b) (DEC-10).
- Evidence: a `SchemaView` is mutable and hashed by identity, so a cache could serve a stale
  answer; `kit.py:290` already computes `dependence_links(view)` once.

### Q12. One home for the descendants walk and the pointer lookup?
- Answer: public functions in `schema_structure.py` (`concrete_class_names`, `own_pointer`,
  `pointer_of`, `inherited_pointer`); `dependence_links` and `checks/dependence.py` both call them
  (DEC-10). `library-never-imports-the-generator` holds: only the generator imports.

## Round 3: tests, scenarios and risks

### Q13. How is "behaviour unchanged" proven?
- Answer: characterisation tests written and committed before any move (DEC-11): the SPARQL
  texts a set of commits sends (`FakeStore.sent`, UUIDs normalised) for stage 1; the full output
  of a set of converter drawings for stage 2; property tests for `walk` and `cycle_through`. The
  existing suite stays green and unedited except for the keyword rename and moved imports.

### Q14. What must the EPIC prove (test-scenario interview)?
- Answer: S1 to S9 of `design.md#test-design`; the two batch rows as Gherkin
  (`features/dependent_cascade_batches.feature`); signed off provisionally by the lead
  (`evidence/signoff.md`).

### Q15. Risks: what outside this work could change, who is hurt, how badly, what we do?
- What could change: the three EPICs delivered before this one edit `_send_and_confirm`, the unit
  of work's batch path and the session's tests (the lead's brief). Answer: deliver last, rebase
  onto `develop` at stage start, record the characterisation goldens only after the rebase
  (RISK-1).
- Who is hurt by the rename: an in-process caller passing `dependents=`; low likelihood (no
  known consumer), a `TypeError` at start-up. Answer: BREAKING line with the new name (RISK-2).
- What if the merged diagnosis query behaves differently on Fuseki than on the fake: medium
  impact (a wrong refusal type). Answer: run the dependent-aggregates integration tests
  (`make test-containers`) in stage 1 (RISK-3).
- What if the converter split changes an output order: report lines or problem order differ.
  Answer: the stage-2 characterisation goldens catch it (RISK-4).
- Accepted: the exponential `_cycles` of the generator check (RISK-5).

### Q16. Spec deltas?
- Answer: one MODIFIED requirement of `rp-aggregate-store` ("Deleting a whole deletes its
  dependent parts"): one sentence and two scenarios that state today's batch behaviour. No other
  spec names the moved code (grep of `openspec/specs`, 2026-11-28).
