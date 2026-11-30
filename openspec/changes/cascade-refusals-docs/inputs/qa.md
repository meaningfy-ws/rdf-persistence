# Q&A record of cascade-refusals-docs (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question holds the options read
from the code, the answer the planner recommends, and its evidence; every answer is a `DEC-` of
`proposal.md`, and the PLAN defaults to the recommendation (R-0014). A different answer re-opens
the PLAN, not the EPIC. Code facts read on `develop` at `b69e6a22` (v0.22.0).

## Round 1 (2026-11-30), for the owner

**Q-1 A member another writer removes during a cascade: skipped or `Conflict`?** (gap 4)
- a. The code is right; the docs and the spec state the three moments (skipped when gone before
  the cascade read it, `Conflict` naming it when gone after).
- b. Change the code so a member removed after its version was read is skipped too.
**Recommended: a.** The commit is one guarded request (`session.py` l.1749-1764): a member removed
after its read fails its version guard like any other change (`_diagnose`, l.2071-2086, "was
removed by someone else since it was read", l.2089-2092). Skipping it would mean retrying the
request without that guard, a second request the all-or-nothing rule forbids. Nothing is deleted
on the `Conflict`; a retry then skips it. → DEC-1.

**Q-2 Should the 403 of a cascade over HTTP name the refused members?** (gap 5)
- a. No: the docs say the 403 carries no `detail`; the names are in the Python message only.
- b. Yes: send the `Forbidden` text as the 403's `detail` for the cascade.
**Recommended: a.** `problems.py` sends a `detail` only for the statuses that tell the caller what
to fix (l.146-156, l.168-176); a 403 is not one, for every route. Option b changes that policy in
`problems.py`, a file outside this change, for one route. → DEC-2.

**Q-3 How should the untested error-matrix row be tested?** (gap 7)
- a. A behaviour test: a nested collection rewritten with the same member class between the heads
  and `_require_nested_alike`'s read is a `Conflict` naming it, nothing deleted.
- b. The same test, and it also records the `(iri, version)` pairs `Transaction._rely_on` receives
  and asserts the nested collection is relied on at the version read.
- c. Delete the cascade's `_rely_on` loop as redundant.
**Recommended: b.** The planner's attack found the loop unobservable by behaviour: the remove of
each head guards `head_version` already (`reference_collections.py` l.284-287), so any version the
read sees that differs from the head fails the commit with or without the loop. Only b fails when
the loop is deleted, which is what the issue asks. Option c reverses guard-hardening's DEC-2, the
owner's belt-and-braces choice. → DEC-3.

**Q-4 What becomes of `_require_nested_alike`'s name?** (gap 8, L3-W1)
- a. Rename it `_alike_nested_versions` ("the versions of the nested collections, checked alike"),
  docstring stating the `StoredDataInvalid` it raises.
- b. Split it: `_require_nested_alike` returns `None`, a second method reads the versions.
- c. Keep the name; a comment explains the return.
**Recommended: a.** One caller (l.276), private, no test names it; b reads each nested graph twice
or passes state between two methods, against D-2's single read. → DEC-4.

**Q-5 Where does the #533 CHANGELOG entry go?** (gap 8, L4+L5-S1)
- a. `### Changed` of *Unreleased*.
- b. `### ⚠ BREAKING`.
- c. Leave it under `### Fixed`.
**Recommended: a.** It changes what a hand-built `GuardContext` does (passes → raises); it fixes
no defect a consumer met. Not BREAKING: no signature changes, and `GuardContext` is hand-written
toolkit plumbing a consumer builds only in its own tests (guard-hardening RISK-1, accepted). → DEC-5.

**Q-6 Where do the HTTP statuses of the cascade live?** (gap 2)
- a. A column of the how-to's ordered refusal table (`howto/reference-collections.adoc`).
- b. A section of `reference/http-api.adoc`, linked from the how-to.
**Recommended: a.** The issue's reader reads the how-to; one table answers order, error and status
together. `reference/http-api.adoc` is edited by `toy-service-without-workarounds` (its task 1.6),
which may be built in parallel. → DEC-6.

**Q-7 Does the spec change?** (gap 4)
- a. Yes: `rp-reference-collections` *Deleting a collection keeps its members unless a cascade is
  asked for* states the moments in place of "is skipped or refuses the cascade", with two
  scenarios (a member removed after the read; a nested collection rewritten alike).
- b. No: the docs alone.
**Recommended: a.** The spec carries the same vague wording as the docs; the docs must not say
more than the truth they derive from. No behaviour changes. → DEC-7.

## The owner's answers (2026-11-30)

DEC-1 to DEC-7 accepted, each as recommended (Q-1 a, Q-2 a, Q-3 b, Q-4 a, Q-5 a, Q-6 a, Q-7 a).
RISK-1 to RISK-3 of `design.md` accepted as written. The stale *Unreleased* section of
`CHANGELOG.md` stays out of scope and will get its own issue. No gate re-run: the PLAN already
defaulted to these answers.
