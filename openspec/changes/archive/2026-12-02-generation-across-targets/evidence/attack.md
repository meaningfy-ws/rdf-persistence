# Attack on the PLAN of generation-across-targets (planner, 2026-12-01)

Inline (MEDIUM appetite; the lead's fresh reviewer gates afterwards). Each counterexample, then
where it went.

## Inputs and states that break it

1. **The toolkit's own project is refused by the IRI check.** Probe (`probes/probe_iris_toolkit.txt`,
   25 targets): 15 clashing IRIs when every module counts and a missing range is compared as
   `None` (13 slot ranges, `rp:refused` slot vs `ProblemSlug.refused`, `linkml:Any` ×3). All lie in
   `technical` modules or vanish once `default_range` is resolved (`probe_iris_toolkit_filtered.txt`:
   none). → DEC-3 (technical modules left out, ranges resolved), D-6 (LinkML namespace), anti-pattern row.
2. **The first consumer is refused by the IRI check.** Probe (`probe_iris_consumer_filtered.txt`,
   5 targets): one IRI under two slot names (`release_tag`, `tag`), both strings. → DEC-3 lets one
   range under two names pass; spec scenario "one property under two names"; No-go on the #206 rule
   across targets.
3. **A module imported by two targets is counted twice.** → keyed by resolved file and name
   (D-3), scenario "a module shared by two targets", E-5.
4. **The converter's key differs from the domain target's package.** The domain target then skips
   the modules (`is_generated_with`) or another target imports from the wrong package. → E-3: the
   existing import check after generation names the module (Q-17); T2 covers it.
5. **A step of the value target other than Python chokes on a converted domain module in its
   closure** (shapes, context, TypeScript). The shapes, context, lock and diagrams read
   `own_schemas`, which holds only modules beside the root. → RISK-5; task 1.3 runs every step.
6. **A draft migration is written straight into the migrations folder by one target, then the new
   project check refuses the run.** The draft stays (today too when a later target fails). → E-17.
7. **A reset line is printed, then another target fails.** → E-16: exit 1, nothing written; the
   problem lines follow the reset lines.
8. **The next plain run drops the reset record and a regenerate-and-diff gate fails.** → DEC-7,
   D-5 (carried at the same version), scenario "the next run keeps the record".
9. **A reset on a project that keeps data.** Only a migration file shows it; a project with data
   and no migration yet passes. → DEC-6 guard, RISK-3 accepted, No-go (runtime check).
10. **A lock written with `reset_changes` read by an older library.** → RISK-6.
11. **A run from flags alone (one target).** The project check sees one view; it still catches a
    clash inside that target, as the spec says "the targets of a run". No change.
12. **`--check` without the `generate` extra.** No views: the project check is skipped as the
    steps are (D-4).
13. **Two targets narrow one slot's range differently with `slot_usage`.** Only declared ranges
    are compared; narrowing is not a new property. Accepted, not a row: narrowing keeps one IRI's
    datatype family by LinkML's own rules.
14. **A parallel change grows a module this change edits past 300 lines.** → RISK-1, task 0.1
    re-counts.

## The assumption which, if false, sinks it

`pydantic_split.generate_module_import` imports any module that names its `python_package` from
`<package>.<module>`, whatever folder it sits in (PD-3, `pydantic_split.py:300-301`), so #648 needs
no generator change. If a value target cannot load a converted module through `../` imports, or
another check refuses a value class holding a domain part, stage 1 grows past the converter.
Checked: the import branch is read in code (`:289-305`); the boundary rule for `value` refuses
only technical and access imports (`checks/boundary.py:41-44`); the hard check's stored-class
rules read only the target's own folder (`hard.py:424-429`). Proven at delivery by task 1.3
(RISK-5).
