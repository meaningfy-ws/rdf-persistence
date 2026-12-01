# Cold read: howto/reference-collections.adoc (task 1.5)

Scenario: `features/cascade_refusals_docs.feature` (@manual). Readers: fresh subagents given the
page's source alone (a copy outside the repository), no other file, no web. Answer key: design.md
D-1 to D-4, with D-7 and D-9. Checked by the lead, 2026-12-01.

## First read (Q0 to Q6), on commit 55c5c3ed3

| Q | Reader's answer, in short | Against the key | Verdict |
|---|---|---|---|
| Q0 | The 15 steps in order with their errors (tenant root, schema, IRI, right on the collection, read, member class, rule, size, right on the members, member class of each, service-written, nested, plan, remove, commit); nothing deleted on a refusal; the route's own checks first | D-1 (steps 10 and 16 as skips), D-2 | pass |
| Q1 | `Forbidden`: the version is checked only at the commit (step 15), after step 9 | D-1, error matrix | pass |
| Q2 | Every status right (404, none/422, 403, 500, 413, 400, 409, 409 `in-use` with its fields, none/400, 404); `detail` known for 413, 403 step 9, 400 step 11, 409; "not on the page" for the bodies of 404, 500, `InUse`'s `detail` | D-1 HTTP column | **hedged**: the page did not say which answers carry no `detail` |
| Q3 | `max_roots` of `limits`, 500 by default, at least 1, the commit's limit; counts the collection, every named IRI, readable rule members; not unreadable ones; before any version is read | D-3 | pass |
| Q4 | Before the read: skipped; after: `Conflict` naming it, nothing deleted; but noted the page's skip note contradicts this | DEC-1 | **contradiction** on the page (l.390 against l.421) |
| Q5 | No names: the 403 carries no `detail`; noted two 403s (route gate, step 9) | DEC-2 | pass |
| Q6 | All seven right from the page except `rp_writes: service` (where it is declared: guessed) and a stored file (not defined on the page) | D-4 | **gap** for two terms |

Fixes (D-9): *What is deleted* now names the deciding moment, when the cascade adds a member's
removal to its commit, and defines the head; the skip note agrees; one paragraph says which
answers carry a `detail`; step 11 defines `rp_writes: service` (linked) and a stored file at first
use. The spec delta's wording follows (D-9).

## Re-read of the failed questions only (Q2, Q4, Q6), a fresh reader

| Q | Reader's answer, in short | Verdict |
|---|---|---|
| Q2 | Every status as the key; `detail` only on 400 and 413, none on 404, 403, 409, 500; `in-use` with `referrers`, `more_count`, `hidden_count` | pass |
| Q4 | Removed before the heads: skipped; after the heads, before its turn: skipped; after its turn, before the commit is applied: `Conflict` naming it, nothing deleted, retry | pass (DEC-1's three moments) |
| Q6 | All seven as the key, each cited from the page | pass |

The re-reader found one contradiction outside the three answers: step 11 refuses a stored file,
while two older bullets said the cascade removes a stored file's graph and leaves its blob. The
code is step 11's (`is_service_written` holds for every stored file, `schema_structure.py`
l.307-308); the two bullets were removed. No further read (one re-read only).

## Verdict

**Pass.** Every answer equals the key after the one fix round; none is drawn from outside the
page. Remaining reader remarks, not gaps of the issue's questions, are listed under the floor in
the PR (the step-3 "would be 422" phrasing, step 5's 400/404 that the route answers first,
`Conflict.iris`, "no version explains the refusal").
