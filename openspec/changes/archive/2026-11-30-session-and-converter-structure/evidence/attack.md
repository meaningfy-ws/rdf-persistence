# Attack on the PLAN: session-and-converter-structure

The planner, 2026-11-28 (step 7 of `epic-planning`, in the planner's own session; the lead's
fresh gate follows). Each counterexample: the input, state or order of events under which the
PLAN fails, and where it went.

| # | Attack | Holds? | Where it went |
|---|---|---|---|
| A-1 | The three earlier EPICs change `_send_and_confirm` (a new absence guard), so PD-1's table no longer lists every step and a builder moves code around a step it does not know | Fails as written | Task 0.1 (lead reconciles the table on the rebased head); RISK-1; S1 recorded after the rebase |
| A-2 | The delivery order changes and this EPIC goes first: the three others then rebase over the rename and the move | Fails | RISK-1: stage 2 may go first, stage 1 waits |
| A-3 | An S1 golden depends on the hash order of a `frozenset` (`Transaction._refusing`, the refusing classes in the referrer guard), so the golden flips between runs | Plausible | Error-matrix row; task 1.1 records under two `PYTHONHASHSEED` values |
| A-4 | `check_wholes` gets `first` before `expand` collected the cascaded removals' guards, so the whole guards' indices shift | Fails if done wrong | Error-matrix row; PD-1 says `first = len(self._guards)` at the call, S1 catches it |
| A-5 | The merged late-part query returns roots in store order and the code names the first returned | Fails if done wrong | PD-2 chooses in Python in `sorted(unlated)` order; anti-pattern row; S2 |
| A-6 | The merged gone-whole query runs before the version check and turns a no-query refusal into a one-query refusal | Behaviour same, count differs | PD-2 runs the query lazily, only when a whole needs the class check; S2 asserts no query for a gone-by-version whole |
| A-7 | `cycle_through` with a `dead` set returns another first cycle than the exhaustive search | Argued not (PD-6), not proven formally | S7 property test against the oracle; DEC-5 fallback keeps today's function |
| A-8 | Iterative `walk` evaluates successors at push time while the recursion evaluated them at entry: same, because nothing mutates during the walk (`_Screened` is frozen) | Holds | PD-5 freezes the screening result |
| A-9 | Caching `ancestors` before `refuse_inside_generalisations` drops parent links would serve stale ancestors | Fails if cached early | PD-5 caches in `_Reach.__init__`, after `_Screened` is frozen |
| A-10 | Renaming `dependents` also renames the SPARQL placeholder, changing nothing but leaving a reviewer unsure | Holds | PD-3 keeps `$dependents`; S1 unchanged |
| A-11 | `is_whole` is used by a consumer | Holds (no) | grep of MWB2 and of `rdf_persistence/__init__.py`: not exported, one caller |
| A-12 | The two batch scenarios are red on today's code (the behaviour was never tested) | Possible | Task 1.2: red is a bug for the lead, not this refactor's to fix silently |
| A-13 | `generic-api-collection-routes` changes the batch message ("N of M batches committed before it") | Possible | Task 1.2 runs on the rebased head and follows the message then in force |
| A-14 | `_adopt`'s order test passes for another reason (no `rp_path` clash because the inside class has no path at all) | Possible | PD-9 gives both classes one `rp_path` and adds the negative case without the own graph |
| A-15 | Moving `MODULE_KIND`/`DOMAIN` changes `package_kinds`' default | Holds | Same values from the same generated enums; S6 |

**The assumption which, if false, sinks the PLAN:** that the existing suite plus S1 and S6 cover
every observable output of the moved code. Where they do not (A-3, A-7, A-12), the PLAN stops the
builder and sends the case to the lead instead of letting a golden or an oracle be adjusted.
