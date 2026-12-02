# Clarity gate of generic-api-client-types

PLAN = `design.md` + `tasks.md`, with the spec deltas and `features/*.feature`. The real gate is
run by the lead with a fresh reviewer; this line is the planner's own check.

Attack before the check: [attack.md](attack.md) (A1 to A16; A1, A2, A5, A8 changed the PLAN).

- run 0 (planner self-check), 2026-12-01, 8.9/10
  Rubric: actionability 9.0, specificity 9.0, consistency 8.5, structure 9.0, disambiguation 8.5,
  reference clarity 9.0.
  Minimums for MEDIUM met: 5 anti-pattern rows (4), 13 error rows (4), 2 worked examples (2).
  `design.md` 12 288 bytes or less, within the MEDIUM budget of 12 288.
  Gaps the reviewer should probe:
  - G1 D-7 names the TypeScript change in prose; whether `TsInterface` and the module template
    carry a write union without a change to `rp_generation.yaml` is not checked (task 2.4 allows a
    template edit only).
  - G2 T11 maps two features to one id; the scenario map will need one row per scenario.
  - G3 (fixed in the check) worked example 2 now shows two levels (`ChapterWrite.notes` →
    `NoteWrite`), the fixed point of D-6.
  - G4 The decisions are all provisional (owner away); a changed Q-2 (registry, not model) would
    re-cut stage 2.

Accepted gaps (`DEC-` ids): none yet; the owner decides at review.

- run 1, 2026-12-01, 8.5/10, fail
  Independent reviewer, scored before reading run 0 and attack.md.
  Rubric: actionability 9.0, specificity 8.5, consistency 7.5, structure 9.0, disambiguation 8.0,
  reference clarity 9.0 (weighted 8.53).
  Checked: `openspec validate generic-api-client-types --strict` valid; task gate
  `make lint check-quality` and the builder guards match AGENTS.md (P-0049); `design.md`
  12 285 bytes (MEDIUM 12 288); code-facts anchors re-read (openapi.py l.559-563, 604-618,
  664-680, 725-752; kit.py l.330-352; typescript.py l.126-194; documents.py l.684-698;
  router.py l.289-315; session.py l.850-905; tags.py l.82-89) and correct.
  No duplication of or contradiction with `collections-of-route` (it adds `…/collections`,
  `CollectionPage`, `MemberList.by_rule_iris`; this adds `Referrer.referrer_label` and `with`).
  G1 of run 0 answered: `TsInterface`/`TsField`/`TsUnion`/`TsModule` and `module.ts.jinja`
  carry write interfaces and `<Root>WriteFamily` with no change to `rp_generation.yaml` or the
  template; the change is code only (`module_of_type`, `module`, `_unions`, a folder for W).
  Gaps:
  - A specs/rp-service-api/spec.md: the living requirement "A route serves its class's
    subclasses as themselves" (openspec/specs/rp-service-api/spec.md l.1361-1378, scenario
    "the OpenAPI lists the family" l.1405-1407) says the create body is `anyOf` `Magazine` and
    `SpecialIssue`; the delta contradicts it without modifying it. Fix: add it under MODIFIED
    with the request bodies as `anyOf` the write forms and the scenario updated.
  - B specs/rp-service-api/spec.md scenario "the create body of a class with a derived label",
    features/write_bodies.feature "A derived label is not asked" and "A body valid against the
    write form…": a served copy reads the toy's generated components (kit.py l.260,
    tests/toy_service.py l.214-215), so its `BookWrite` still requires `label`; no task
    generates components for the copy (attack A12 moved the proof to the generator tier, the
    spec and features did not follow). Fix: in tasks 2.5/2.6 generate the copy with a `Run`
    into `tmp_path` and serve it with that package, or move these scenarios to the generator
    tier and say so in the spec.
  - C design.md#d-8 and #d-6: `self._write` is `write_form(kind)` for every kind, but W keeps
    only the target's own classes; a served root from another folder's schema has no write
    component (KeyError at start, or a dangling `$ref`); `component_roots(kit)` has no folder
    (ServiceKit keeps none, kit.py l.297-314 pass `schema.parent` on). Fix: `write_form(kind)`
    only for kinds in `write_set`, else the class; name the folder source (keep `schema.parent`
    on the kit); add an error-matrix row.
  - D design.md#tests: `test_a_route_without_subclasses_names_its_class_alone`
    (tests/unit/api/test_openapi.py l.564-569) asserts the books body is `Book` and is not in
    the rewritten list. Fix: list it as rewritten in T10 and task 2.5.
  - E design.md#d-7: "`families` gains, per family, a `TsUnion`" would emit `<Root>WriteFamily`
    for a service-written root with a family, whose write forms do not exist (tsc fails). Fix:
    "per family of a root in W".
  - F design.md#d-5: `WRITE_FORM` checks the closure's classes only; a consumer root `Planned`
    gives `PlannedWrite`, already a served type (rp_service.ts; the components merge refuses a
    name twice, PD-10). Fix: also refuse a write form or `<Root>WriteFamily` named like a
    reserved served type (as `_clashes` in typescript.py l.250-264).
  - G design.md#d-5: `SLOT_NAME_PATTERN( SLOT_NAME_PATTERN)*` composes an anchored pattern
    (`^…$`, hard.py l.85-86). Fix: write it out, `^[a-z][a-z0-9_]*( [a-z][a-z0-9_]*)*$`.
  - H design.md#d-6: W uses `family_kinds` (persistence/services/listing.py l.191), which
    `schema_structure.py` should not import across themes. Fix: `family(view, root,
    concrete=True)` (schema_structure.py l.676).
  - I design.md#d-7: no `doc` for the write interface (`TsInterface.doc` is required). Fix:
    state the text, as D-6 states the component's "(write)" title.
  Accepted gaps: none (owner decides).

- run 2, 2026-12-01, 8.9/10, pass (the gaps of run 1 only)
  Independent reviewer. `openspec validate generic-api-client-types --strict`: valid. `design.md`
  12 273 bytes (MEDIUM 12 288). DEC-13 (breaking minor release) and DEC-14 (no alias) each carry
  their rejected options; neither hides a choice.
  Rubric: actionability 9.0, specificity 8.5 (K), consistency 9.0, structure 9.0, disambiguation
  9.0, reference clarity 9.0 (weighted 8.9). Within the brief's 8.8; under the skill's 9 the owner
  records whether 8.9 is enough.
  Run-1 gaps:
  - A closed: `specs/rp-service-api/spec.md` MODIFIES "A route serves its class's subclasses as
    themselves": bodies `anyOf` the write forms, scenario "the OpenAPI lists the family" updated.
  - B closed: the ADDED requirement proves derived slots on the generated forms (`rp-generation`
    "a derived label"); task 2.6 and T7 generate a copy with a `Run` into `tmp_path`
    (`run_toy`, `tests/generator/unit/golden.py:109`).
  - C closed: D-8 keeps `schema_folder = schema.parent` (as `kit.py:297-314` passes it) and
    `write_set`; a kind outside W keeps its class; error-matrix row and T10 added.
  - D closed: l.564 test listed as rewritten in `design.md#tests` and task 2.5.
  - E closed: D-7 "each family of a root in W"; the spec says no other family.
  - F closed: `WRITE_FORM` also refuses a reserved served type; `PlannedWrite` is a served class
    (`rp_persistence_services.yaml:161`), which `_clashes` (`typescript.py:250-264`) reserves.
  - G closed: the pattern is written out.
  - H closed: `family(view, root, concrete=True)` (`schema_structure.py:676`).
  - I closed: D-7 states the doc text.
  New gaps:
  - J `specs/rp-generation/spec.md` "…through an owned or inlined slot, each of the target's own
    schemas (a toolkit class keeps its own form)" does not parse. Fix: "…, when it is a class of
    the target's own schemas (a toolkit class keeps its own component)".
  - K T7 and task 2.6 use `jsonschema`, which no test imports today and `pyproject.toml` does not
    declare (it arrives through LinkML, `uv.lock` l.1210). Fix: add it to the dev group in 2.1
    (lead, `uv sync`) or state it is used as a transitive dependency.
  - L `tasks.md` *Verification* "T1 to T11 green" omits T12. Fix: "T1 to T12 (T12 in
    `make test-containers`)".
  Accepted gaps: none; score accepted by the owner on 2026-12-01 (8.8 passes, R-0005).
