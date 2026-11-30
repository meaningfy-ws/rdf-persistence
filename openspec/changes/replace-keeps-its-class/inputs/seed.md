# Seeds of replace-keeps-its-class (secondary; never deleted or groomed)

## Issue #540 (as filed, 2026-11-29)

**Generic replace without `type` may re-type a subclass served under its parent's path** (bug)

> ## Suspected behaviour
>
> When a subclass is served under its parent class's generic path, a PUT (replace) whose body
> carries no `type` may store the aggregate as the parent class, silently dropping the subclass and
> its slots.
>
> Not reproduced yet: found while planning `generic-write-contract` (#538, #528), RISK-5 in its
> `design.md`. No toy class is served this way today, so no test covers it.
>
> ## Expected
>
> A replace keeps the stored class when the body names none, or refuses a body whose class cannot
> be decided; it never changes the class silently.
>
> ## Acceptance
>
> GIVEN a subclass aggregate served under its parent's path, WHEN it is replaced with a body without
> `type`, THEN it is still the subclass (or the request is refused with a problem naming the
> ambiguity).
>
> ## First step
>
> A failing test on the toy service that serves a subclass under its parent's path, to confirm or
> close this.

## The owner's brief to the planner (2026-11-30)

- Appetite: TINY. Stage 1's first task is the failing test (a toy class served under its parent's
  path) that confirms or refutes the issue; if refuted, the change closes the issue with the test
  kept as a guard.
- Constraint: `generic-write-contract` stage 2 (branch `feat/generic-write-contract-stage-2`, not
  merged at planning time) is being delivered by another session; #540 came out of its RISK-5. Its
  stage 1 (#549) made `RpModel` drop a `type` naming its own class and refuse others. This change
  is built after stage 2 merges.
- Open decisions go in `design.md` as DEC-n with context, explicit options and one recommended,
  the plan defaulting to the recommendation; the owner could not be asked.
- Rules named: R-0005 (gate ≥ 8.8 accepted), R-0003 (test first), R-0002 (risks from the task's
  own context), R-0012 (a todo per open issue in tasks.md), R-0014 (decisions with context,
  options, one recommended with its reason). Generic only.

## Parent risk (generic-write-contract `design.md`, RISK-5, on `develop` at `6d5187e5`)

> **RISK-5 A subclass under its parent's path changes class on a replace without `type`**
> (outside: a consumer serving subclasses under one path; who: that consumer's data; low, medium).
> Not introduced here and no toy class is served so; filed as #540, out of this change.
