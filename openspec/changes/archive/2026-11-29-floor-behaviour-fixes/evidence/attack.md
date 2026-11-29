# Attack on the PLAN (step 7), 2026-11-28

The planner tried to break `design.md` + `tasks.md`: the input, state or order of events under
which each part fails, and the assumption which, if false, sinks it. Each finding is folded in.

| Id | Attack | Result | Folded into |
|---|---|---|---|
| A-1 | The absence guard matches `nests true` by literal; a holder stored with another lexical form escapes it | Same form `_skeleton` already relies on (`graphs_with(v.NESTS, Literal(True))`); a raw write is out of contract | error-matrix row |
| A-2 | A holder typed with a subclass of the collection class (`a $class` is exact) | Not guarded; is #235 o1, a no-go | error-matrix row |
| A-3 | The same transaction changes S's member class and adds a new nesting holder P2 of S | The overlay (`_holders` over `context.collected`) refuses it with `InvalidBody`; P2's own check reads S as collected | no change |
| A-4 | The same transaction drops S from P, then changes S's member class: the stored P still names S at request start | The guard excludes every graph the transaction writes (`$written`) | PD-12, spec scenario, task 2.3 test |
| A-5 | S changes between the member-class read and the commit | S's own version guard of the replace fails first | no change |
| A-6 | 192-a: a toolkit module passes today only because E-2 is weak (its named target does not import it) | The stronger check would block stage 1 | RISK-8, task 1.4 runs the hard check on the toolkit first |
| A-7 | W-1: class B is named `Status` and class A brings `Status` in `$defs` | A class's own name never passes a clash (DEC-5); raises | PD-7 algorithm |
| A-8 | W-1: bodies equal in meaning but not in key order | Compared as dicts, not text | anti-pattern row |
| A-9 | `backlog` counts the `CLOSED` sentinel of a closed queue | A closed queue is removed from the tenant's set first (`_close` → `_discard`) | rp-events scenario "a closed queue" |
| A-10 | #271: waiting on `followers >= before + 1` while a stale stream leaves as the new one joins stays at `before` for ever | Wait for 0, then for 1 | design.md investigation step 4 |
| A-11 | `_walk_from` breadth first on the 100 000-deep chain | Iterative with a deque; same `reached` set; memory linear | PD-15, task 2.1 acceptance |
| A-12 | `followers` on a tenant never seen inserts a key into the `defaultdict` | `.get`, never `[]` | PD-16, error-matrix row |
| A-13 | Builders cannot run the 50-run loop (they never run a full lane) | The loop is the lead's | design.md step 1, task 2.6 |
| A-14 | Parallel stage-1 builders all edit the CHANGELOG | The lead merges it | tasks.md Roadmap note |

The assumption which, if false, sinks the PLAN: that #271's cause lies in the test, not in the
product (RISK-7). If it does not, task 2.6 stops at a new PD and the developer decides; the rest of
stage 2 does not depend on it.
