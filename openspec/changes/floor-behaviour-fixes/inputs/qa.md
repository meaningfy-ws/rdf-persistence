# Q&A record: floor-behaviour-fixes (secondary; never groomed)

Planned on 2026-11-28 by a planner subagent for the lead. The owner is away and delegated every
decision to the lead, who delegated it to the planner: each question below is the one the planner
would have asked the owner, with its options, the answer taken and the evidence. Every answer is
"decided by the lead for the developer on 2026-11-28 (owner away); revisit at sign-off". Three
rounds (the cap for MEDIUM). Paths are relative to the repository root, read at `8d3a0b1a`.

## Round 1: what each stage-1 item becomes

**Q1.1 Is any item already done on `develop`?**
Options: (a) re-check every item against the code before planning it; (b) trust the 2026-11-25 triage.
Answer: (a). None is done. `_types_of` still returns `[""]`
(`rdf_persistence/persistence/services/referrers.py:151`); `Aggregates.remove` still takes `readable`
positionally (`rdf_persistence/api/services/aggregates.py:148`); the `InUse` text is still
`"... is still referred to"` for several roots (`collaboration/services/referenced_removals.py:54`,
and the veiled one at `persistence/services/session.py:1801`); the theme failure still names no kind
(`rdf_persistence_generation/checks/boundary.py:337-340`); `mixed_kind_problems` still joins with
`,` (`boundary.py:284`); E-2 still accepts any toolkit package (`checks/python_package.py:50-61`);
`_refusal_components` still raises on any repeated name (`api/entrypoints/openapi.py:650-652`); the
three nesting xfails are still strict (`tests/unit/collaboration/test_collaboration_nesting_adversarial.py:114,185,363`);
the follow helpers still read `hub._queues` (`tests/events_follow.py:35,45`). Nothing to drop.

**Q1.2 252-a: what does an untyped root's link count as?**
Options: (a) no referrer, in the same-commit check as in the store guard (`[]`); (b) a referrer of
class `""` (today); (c) refuse an untyped root on add.
Answer: (a) (DEC-2). The store guard's pattern needs `?referrer a ?class`
(`referrers.py:39`), so today the same commit refuses what a later commit would accept; (c) is a
new rule on every add, out of appetite.

**Q1.3 252-d: make `readable` (and `may_read`) of `Aggregates.remove` keyword-only?**
Options: (a) both keyword-only, a breaking change in the CHANGELOG; (b) `readable` only; (c) leave it.
Answer: (a) (DEC-3). Its siblings `create` and `replace` take `may_read` after `*`
(`aggregates.py:74,107`); the one caller in the package passes both by keyword
(`api/entrypoints/router.py:324-332`); one test calls with neither
(`tests/unit/api/test_iri_policy_adversarial.py:257`); the consumer repository has no call of
`aggregates.remove` (searched `mapping-workbench-v2/**/*.py`). Breaking only for a positional caller.

**Q1.4 252-g3: which messages agree in number?**
Options: (a) both `InUse` texts (the diagnosis and the veiled one); (b) the diagnosis only.
Answer: (a): one helper, "is" for one root, "are" for several; the veiled text says "a dependent
part of each" for several. Same defect, same fix, two lines.

**Q1.5 189-n: add the derived kind to the theme failure, or narrow the requirement?**
Options: (a) add it; (b) narrow the spec.
Answer: (a). The requirement already says every failure SHALL name the derived kind
(`openspec/specs/rp-generation/spec.md:337-338`); the code falls short. The text becomes
`is not in a theme: a technical target's layer folder is ...` (the kind is the target's).

**Q1.6 189-o: the separator.**
Answer: `, ` (PD-2 of `target-kind-from-the-model` writes `m1, m2`), with a test of two technical
modules (none today: `tests/generator/unit/test_boundary_check.py:443-452` has one).

**Q1.7 192-a: what does "the target generates the module" mean, and what does it cost?**
Options: (a) the module is among `generated_schemas` of the target whose `package` it names (that
target's own closure, read from its root schema); (b) the module's file sits beside that target's root;
(c) leave the check at "some toolkit package".
Answer: (a) (DEC-4): the same predicate the target itself uses to decide what it writes
(`rdf_persistence/schema/services/schema_structure.py:335-345`), so the check and the generation
cannot disagree. The other target's schema is loaded only for a package a module names, once per
package per run (RISK-3).

**Q1.8 #459 W-1: when is a repeated `$defs` name a clash?**
Options: (a) never when its body is equal to the one already there, whoever brought it; a different
body raises naming the class that brought it; (b) equal only between refusal classes; (c) today.
Answer: (a) (DEC-5). The rule holds for a `$defs` entry, never for a refusal class's own name: two
distinct classes sharing a name stay a clash (W-2's case). Evidence that it will bite: the consumer
registers `PackageRefusedProblem`, whose `findings` brings `GateFinding` in `$defs`
(`mapping-workbench-v2/mwb2/services/generated/problems/problems.py:123-125`, registered at
`mwb2/bootstrap.py:89-93`): a second refusal class using `GateFinding` would stop its start-up.

**Q1.9 #459 W-1: FastAPI's own component names.**
Options: (a) check the two names FastAPI always adds (`HTTPValidationError`, `ValidationError`) at
start-up, and narrow the docs for the rest (models of the application's own routes, known only when
FastAPI builds the document); (b) build the document at start-up and check every name; (c) narrow
the docs only.
Answer: (a) (DEC-6). (b) moves the document's build to start-up, before a consumer adds its own
routes (an application may add them after `install_service` returns); today a refusal class named
`HTTPValidationError` silently replaces FastAPI's in the document (`openapi.py:705`, ours win the
merge), which (a) refuses.

**Q1.10 #459 S-4 (group the three helpers): do it?**
Options: (a) no-go "not needed now", as the issue says; (b) do it.
Answer: (a). The issue's own trigger ("if more document post-processing arrives") has not fired.

**Q1.11 #459 W-3: evidence or a test?**
Options: (a) a test: a refused body validated against the document built without refusal classes
fails (so the widening is what makes TC-4 pass); (b) run TC-4 once on the parent commit and keep
the log.
Answer: (a): it keeps proving it; (b) proves it once.

**Q1.12 #459 S-6: a refusal on a replace of another aggregate class.**
Answer: in scope, one test: a rule that always refuses on a second toy class, replaced through the
generic route, answers the widened problem and conforms to the document.

## Round 2: the guards and the test infrastructure (stage 2)

**Q2.1 235-k: how does a member-class change state "no holder"?**
Options: (a) an absence guard in the commit's request: a `FILTER NOT EXISTS` fragment that holds
while no aggregate graph, other than those the transaction writes, holds a root of the collection's
exact class with `nests true` and `dct:hasPart <S>`, offered to write guards through
`GuardContext`; (b) rely on the version of every nesting collection of the class (cannot name a
holder that does not exist yet: the defect itself); (c) a lock.
Answer: (a) (DEC-7), as the unique-key guards (`persistence/services/unique_keys.py:39-44`) and the
referrer guard (`referrers.py:47-54`) state absence. Placed only when the replace changes the
member class (a holder that exists with the same member class is legitimate). A failed guard is a
`Conflict` that names no one (as `_require_match`, `session.py:1675-1689`): the holder may be hidden.

**Q2.2 235-l: T-4, T-5, T-6: fix or keep as strict xfails?**
Options per item: fix; keep the xfail with its reason.
Answer: fix all three (DEC-8). T-4: drop the transaction's removed roots from the walk's skeleton
and from the holders (`write_guards.py:391-409, 279-287`); T-5: the cascade refuses a nested
collection of another member class with `StoredDataInvalid`, as the deep read does
(`reference_collections.py:282-291`); T-6: the walk goes breadth first, so `(k more)` counts the
shortest way back (`write_guards.py:47-68`). Each is a few lines; keeping them leaves three
known-wrong outcomes in the spec's domain for no saving.

**Q2.3 214-f: a public read on the hub, or a testkit helper?**
Options: (a) `EventHub.followers(tenant) -> int`, used with the testkit's existing
`wait_until_async`; (b) a new testkit `until_following(hub, tenant, n=1, timeout=...)`; (c) both.
Answer: (a) (DEC-9), plus `EventHub.backlog(tenant) -> int` (the activities offered to the
tenant's followers and not yet taken), which `drained` needs and (b) would not give. A consumer
reaches the hub as `kit.hub` (`api/entrypoints/kit.py:298`; `install_service` returns the kit). The
existing `wait_until_async` already bounds a probe (`testkit/bootstrap.py:67-92`); a second waiter
would be a second contract.

**Q2.4 #271: what is the acceptance, and is the cause known?**
Options: (a) plan it as systematic debugging: reproduce under load, name which of the two streams
times out, test the hypotheses one at a time, then fix the cause; (b) raise the timeout; (c) mark
the test flaky.
Answer: (a) (DEC-10). The cause is not known: the message `0 of 3 events within 30.0 s` fits both
`bob` and `again` (same URL, `tests/unit/api/test_events_route.py:177,186`). Acceptance: 50 runs
of the test under load with xdist on and random order on pass; no test reads `hub._queues` or
writes `hub._max_queue`.

## Round 3: risks (R-0002) and the test-scenario interview

**Q3.1 What outside this work could change and break it?**
Options derived from this work's context: (a) another planned change touching the write guards, the
hub or `openapi.py` in the same weeks; (b) a consumer calling `Aggregates.remove` positionally;
(c) a consumer that relies on the old message texts; (d) the store's `FILTER NOT EXISTS` cost.
Answer: (a) four planners run in parallel on 2026-11-28 (`fine-grained-access`, `graphql-read-api`,
`ldes-view`, `second-store`, `test-time-cuts` are open in `openspec/changes/`); the PLAN re-checks
its rows at each stage start (RISK-6). (b) none found (Q1.3), accepted with a CHANGELOG BREAKING
line (RISK-1). (c) text only, the CHANGELOG says so (RISK-2). (d) RISK-4: the guard is added only on
a member-class change, a rare write.

**Q3.2 Who is hurt, and how badly, if this goes wrong?**
Answer: a consumer whose start-up now refuses a refusal class named `HTTPValidationError` or
`ValidationError` (it was silently replacing FastAPI's schema: the refusal is the fix, RISK-5); a
toolkit maintainer whose `make generate` slows down by the extra schema loads (RISK-3); a writer
whose member-class change now conflicts when a holder appeared meanwhile (intended).

**Q3.3 What do we do, and what do we accept?**
Answer: mitigations and acceptances are RISK-1 to RISK-7 in `design.md`.

**Q3.4 Test-scenario interview: what must the EPIC prove?**
Answer, one line per item (each becomes a test, a spec scenario or a feature scenario):
- An untyped root added in the commit that removes a refusing root it links to is not refused by
  the same-commit check; a typed one still is.
- `aggregates.remove(t, p, iri, v, cls, readable)` raises `TypeError`; by keyword it works.
- One refused root: "is still referred to"; two: "are still referred to".
- The theme failure names the derived kind; two technical modules are named `m1, m2`.
- E-2: a module naming another toolkit target's package that target does not generate fails,
  naming the module, the package and the target's root; the existing passing case still passes.
- Two refusal classes sharing an equal `$defs` entry start and list it once; with different bodies
  start-up fails naming the second class; a `$defs` name equal to a component name with another
  body fails; two distinct classes with one name fail; a class named `HTTPValidationError` fails.
- The document widening holds for every aggregate (W-5); a refused body does not validate against
  the unwidened document (W-3); a refused replace of a second class conforms (S-6).
- A member-class change that loses the race to a new holder is a `Conflict` and nothing is stored;
  without a holder it commits; with a holder replaced in the same transaction to drop it, it commits.
- T-4, T-5, T-6 pass as plain tests.
- `followers` and `backlog` count per tenant and drop to 0 when the stream leaves.
- TC-36 passes 50 runs under load.
