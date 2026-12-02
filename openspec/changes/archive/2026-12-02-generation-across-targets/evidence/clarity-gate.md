# Clarity gate of generation-across-targets

PLAN = `design.md` + `tasks.md`, with the spec deltas and
`features/generation_across_targets.feature`. Attack before the run: `attack.md` (14
counterexamples, each folded into a DEC, a D-n, an error row or a RISK).

- run 0 (planner self-check), 2026-12-01, 8.9/10
  Rubric: actionability 9.0, specificity 9.0, consistency 9.0, structure 8.5, disambiguation 9.0,
  reference clarity 8.5.
  Minimums for MEDIUM met: 7 anti-pattern rows, 17 error rows, 3 worked examples, a test per
  error row.
  Gaps the fresh reviewer should look at:
  - G1 The #649 message in the worked example elides the fix text ("…"); D-3 gives it in full.
  - G2 T2 builds a two-target project "as `test_uml_import.py` converts": the builder must read
    that file to learn how a `.qea` fixture is made; no fixture is named.
  - G3 `architecture/generation.adoc` gets the new rule "if it lists the hard rules": not checked
    by the planner.
  - G4 The reset's printed line and the project-check message are fixed in D-3/D-5, but the
    how-to's wording (task 2.4) is left to the docs builder.
  `design.md` 11 865 bytes, within the MEDIUM budget (12 288). `openspec validate
  generation-across-targets --strict`: valid.

Accepted gaps (`DEC-` ids): none yet. The lead runs the gate with a fresh reviewer.

- run 1, 2026-12-01, 8.9/10, pass
  Independent reviewer; scored before reading `attack.md` and run 0. `openspec validate
  generation-across-targets --strict`: valid. `design.md` 11 865 bytes (MEDIUM budget 12 288).
  Rubric: actionability 9.5, specificity 8.5, consistency 8.5, structure 9.5, disambiguation 8.0,
  reference clarity 9.0 (weighted 8.875).
  Checked and consistent: `lock_step.py:77-129,155-166` (`_change_problems`, `_refusals`,
  `lock_problems`, `write_lock`, `NOT_STEPPED`); `pipeline.py:132-153,224-253` (`_run_target`
  returns problems only; `generate` publishes only when no problem); `cli.py:_run` (import check
  after publish); `pydantic_split.py:289-305` (`generate_module_import`, PD-3 branch);
  `schema_structure.py:342-356` (`root_package` is the root's annotation, so DEC-2 writing it on
  the root keeps the converted target's own modules "generated here"); `typescript.py:304-317`;
  `checks/python_package.py` (toolkit-only, unaffected); `hard.py:451-476` (#206 index);
  `schema.py:214` (`slot_iri`); the `rp-manifest.json` inputs note and the task gate `make lint
  check-quality` (P-0049) are in `tasks.md`.
  Gaps:
  - A `design.md#d-3`: the message gives each entry's "file relative to base", but every
    consumer closure holds toolkit modules with no `module_kind` (`rdf_persistence/model/rp_core.yaml`,
    `rp_files.yaml`, …), counted and outside `base`: `relative_to` raises on a clash naming one.
    Fix: relative when under `base`, else the module's `id`; T4 gets a case with a module outside
    `base`.
  - B `design.md#d-3`, `specs/rp-generation/spec.md`: the index refuses pairs inside one target or
    one module too (two classes on one `class_uri`, same-named attributes of two ranges, an enum
    value meaning a class IRI), which `hard.py` passes today; the requirement and BREAKING note say
    "across a project's targets" only (the decision sits in `attack.md` #11). Fix: state in D-3 and
    the requirement that it also applies within one target and to a one-target run, add an E-row
    and a T4 case, and name it in the CHANGELOG line of task 3.4.
  - C `design.md#d-5`, `specs/rp-schema-migrations/spec.md`: `--reset-lock` applies to every
    target with `migrations` in the run; a project with two such targets resets both. Fix: say so
    (and that `--schema-file` narrows it), or refuse the flag over more than one migrating target;
    one E-row, one T7 case.
  - D `specs/rp-generation/spec.md` vs `design.md#error-matrix` E-17: the requirement says "nothing
    SHALL be written" on a `project_iri` refusal, but a draft migration of a raised version is
    already in the migrations folder (`lock_step.py:142-152`, not staged). Fix: the requirement
    excepts the drafted migration, as E-17 says.
  - E `design.md#d-3`: "a missing range read as the module's `default_range`" differs from what
    the generated code uses: LinkML's `induced_slot` takes the root view's `default_range`
    (`linkml_runtime/utils/schemaview.py:1949`), so one shared module can be typed differently in
    two targets yet count once. Fix: one sentence saying the defining module's default is meant,
    and why (a property's meaning is its module's), or the false negative recorded as a RISK.
  - F `design.md#d-5`: unstated (1) whether both the migration-file and the changed-version
    refusals are reported when both hold, (2) what counts as "a migration file" (`*.yaml` in the
    folder, loadable or not, a not-yet-committed draft included), (3) `--reset-lock` with no lock
    (a plain run). Fix: one line each; E-14/E-15 cover (3) if extended.
  - G `design.md#d-2`: "a string of dot-separated identifiers" should name the same test as
    `pydantic_split.py:_dotted_package` (`str.isidentifier()` per part), so the converter and the
    generator agree on every value. Fix: name it; D-3 likewise names `module_kind` read case-blind
    as `checks/boundary.py:_kind_of`.
  - H `tasks.md` 1.4: `architecture/generation.adoc#value-modules` (line 527) says a module
    converted from UML gets no `python_package` from the converter, to be added by hand; only
    `uml-conventions.adoc` is listed for update. Fix: add it to task 1.4's files; in task 3.4
    replace "if it lists them" with the section to edit.
  Owner decisions the PLAN presents with one option only: the reset's guard (a migration file) is
  weakest for the likeliest case, a project with stored data still at its first version (no
  migration file yet), RISK-3; a per-target declaration that a target re-seeds was not offered as
  a guard (Q-10 has only (a) and (b)).
  Accepted gaps: none (owner decides).
  Gaps A–H folded in by the planner, 2026-12-01 (R-0005).
