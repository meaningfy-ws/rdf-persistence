# Q&A record of guard-hardening (secondary; never deleted or groomed)

The planner ran as a subagent with the owner away and could not ask. Each question holds the
options, the answer the planner took, and its evidence. Q-4 waits for the owner. A different answer
re-opens the PLAN, not the EPIC, unless marked as a re-shape. Code read on `develop` at `9eed2ea1`.

## Round 1 (2026-11-29)

**Q-1 What is in scope?** a. the three issues whole; b. #533, #517, #516's first item (brief).
Taken: b (DEC-1). The rest of #516 is listed in the No-gos with its trigger.

**Q-2 Where is #517's race?** The issue names `_require_nested_alike` (the cascade,
`reference_collections.py` l.293). Read: the cascade removes every head it read at that head's
version (l.272-279, `remove_parts` guards `if_version`), so a member-class change after the heads
refuses the commit already. The issue's test, though, is a save of the nesting collection: that
is `WriteGuards._unlike_nested` (`write_guards.py` l.433), which reads the member's graph and drops
its version (`_collected_or_stored`, l.459); the walk relies later on a version read again
(`_skeleton` l.407, `_rely_on_walked` l.378-383). A change between the two reads is relied on at
its new version and stored. The issue's two-transaction scenario (change committed after the walk)
is already refused by the walk's guard. Options: a. `rely_on` in the cascade only (closes nothing);
b. `rely_on` in `_unlike_nested`, pin the cascade and the two-transaction scenario with tests.
Proposed: b. **Owner, 2026-11-29: c, both** — `rely_on` in `_unlike_nested` (the real gap, with
the test that fails today) and in `_require_nested_alike` as well, belt and braces, though no race
is proven there; the issue's two-transaction shape stays as the cascade's pin, and no test pretends
a race there (DEC-2, D-1, D-2).

**Q-3 How does the cascade's check move?** a. into `ReferenceCollections.delete_cascade` after
`_require_room` and `_require_deletable`, over every member it deletes; b. keep the router's and add
one in the service; c. a Python opt-out flag. Taken: a (DEC-3): the brief's placement; one check,
no reading before `max_roots` (closes L4+L5-1 too). `BadQuery` keeps the route's 400. Naming the
class leaks nothing after `_require_deletable` (`access.py` l.8). Evidence of reach: the only
callers of `delete_cascade` are `Collaboration.delete_cascade` and the router (GitNexus, plus
grep).

**Q-4 Which option for #533?** (owner to confirm; DEC-4). Construction sites: one in the package
(`Transaction._context`, `session.py` l.1457), four in tests (design.md#context); `rely_on` has no
default, so only `rely_on_absent` is silent. Options:
- 1 fail closed at call: the default raises `RuntimeError`. No constructor changes; a context
  that cannot check refuses exactly when asked to. **Recommended.**
- 1b required field (`kw_only`): fails at construction; four test sites and any consumer
  construction change, even ones that never use it.
- 2 warn once and pass: still a guard that holds nothing.
- 3 keep, documented: the finding stays open in effect.
**Owner, 2026-11-29: option 1** (fail closed). Stage 2 is unblocked (DEC-5).

Q-3 was accepted by the owner the same day as proposed (the check after `max_roots`).

**Q-5 Order?** Stage 1 (#517, #516) is independent of Q-4 and starts at once; stage 2 follows the
owner's answer (DEC-5).

**Q-6 Risks** (R-0002: what outside could change, who is hurt and how badly, what we do, what we
accept). Answered in `design.md` RISK-1 to RISK-5, from this change's context: a consumer's
hand-built context, a consumer's Python cascade, a version-form mismatch, parallel changes, a slow
answer to Q-4.
