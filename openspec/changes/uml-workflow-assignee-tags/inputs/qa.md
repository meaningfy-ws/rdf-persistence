# Q&A record: uml-workflow-assignee-tags (#471)

Secondary input. Shaped on 2026-11-28 by a planner in subagent mode, which cannot ask the
developer: each question carries the recommendation the PLAN goes ahead on, marked provisional in
`proposal.md`. The developer answered all four on 2026-11-28, through the coordinator, each as
recommended, and signed off the scenarios.

## Q-1: Where the workflow-level tag `assignable` is drawn
- Asked because: EA has no tagged values on a diagram, and MWB2's Statechart has no owner.
- Options: (a) a `StateMachine` element that owns the Statechart diagram, tagged `assignable`;
  (b) a tag on the diagram's Initial node; (c) a line in the diagram's notes.
- Recommended: (a), the place the issue names and the UML home of a machine's properties; MWB2
  adds one element and moves its diagram under it. (b) is cheaper but puts a workflow property on
  a pseudostate; (c) is free text, not a tag.
- Answer (2026-11-28): recommendation accepted, (a). → DEC-1

## Q-2: How a clearing transition on a workflow that is not assignable is caught
- Asked because: the library refuses it only when it loads the file, which `--check` never does.
- Options: (a) the converter calls the library's own file rule, made public; (b) the converter
  copies the rule; (c) leave it to the staged load at write time.
- Recommended: (a), one source for the rule and `--check` sees it.
- Answer (2026-11-28): recommendation accepted, (a). → DEC-4

## Q-3: What is refused around a `StateMachine` element
- Asked because: the converter refuses, never ignores, what it has no rule for (DEC-6 of
  `2026-11-21-uml-roles-and-workflows`).
- Options: (a) refuse a machine owning no read Statechart, owning two, or nested in another
  element; (b) ignore such a machine.
- Recommended: (a); a misdrawn machine would otherwise leave a workflow silently not assignable.
- Answer (2026-11-28): recommendation accepted, (a). → DEC-5

## Q-4: The probe
- Asked because: no `.qea` in reach holds a `StateMachine`, so its storage is assumed.
- Options: (a) the developer draws the machine in MWB2's model first and the lead reads the rows
  before any code; (b) build on the assumption and fix after.
- Recommended: (a); it is the change MWB2 makes anyway, and it costs minutes.
- Answer (2026-11-28): recommendation accepted, (a); the developer draws the machine in MWB2's
  model. → DEC-6

## Test-scenario interview (answered by the planner from the issue, for sign-off)
What the EPIC must prove: a tagged machine gives `assignable: true` in the file; a tagged flow
gives `clears_assignees: true`; defaults are left out; a bad value or name fails `--check` and the
run naming the element; a clearing flow on a workflow that is not assignable fails `--check`; a
model with no machine converts byte for byte as before; MWB2's shape (states left at the package
level or moved under the machine) both convert.

## Risk question (answered by the planner, for sign-off)
RISK-1 to RISK-4 in `design.md#risks`.
