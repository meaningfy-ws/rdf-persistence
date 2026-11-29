# Attack on the PLAN of generic-api-collection-routes (step 7), 2026-11-28

Run by the planner on `design.md` + `tasks.md` before the gate. Each counterexample: the input,
state or order of events under which the PLAN fails, and where it went.

| # | Attack | Outcome |
|---|---|---|
| A-1 | Two `PUT`s in one batch each pass the cycle guard alone and make a cycle together. | Checked against the code: the guards overlay the transaction's `collected` triples (`write_guards.py` `_check_no_cycle`, `_collected_or_stored`). Spec scenario "a cycle made across two operations", task 2.3; consumer rules that read stored data: RISK-4. |
| A-2 | A version changes between the plan-time `matched_version` and the commit. | The commit guard fails with `Conflict.iris`; PD-12 step 3 maps it to the lowest index. Error-matrix row; `write_all` test (task 2.2). |
| A-3 | A `Conflict` from the commit names an IRI no operation planned (e.g. a relied-on collection, a key holder). | PD-12: no index then, the header is left out (PD-11 step 4 clears it). Error-matrix rows (key clash, relied-on); test in 2.2. |
| A-4 | A caller with no rights in a tenant sends a malformed batch and reads 422 for an existing tenant, 404 for a missing one. | Fixed in the PLAN: the route needs `read` on the tenant before the body is read (DEC-8, Q-9); RISK-6 accepts the cost. |
| A-5 | The same aggregate named twice: `Session.transaction` raises `ValueError` (a 500). | Fixed: PD-11 step 3c refuses it with 422 before the transaction; spec scenario "one aggregate twice". |
| A-6 | A batch names the tenant root or a service-written class, bypassing `vet_root` or the session-only rule. | The root has no `rp_path`; a service-written class is refused at step 3a (422). Error-matrix rows; task 2.3. |
| A-7 | `operation_index` left in `request.state` from planning leaks onto an unrelated commit refusal. | Fixed: PD-11 step 4 deletes it before `write_all`. Test in 2.2 ("`at` not called"). |
| A-8 | The referrers route on a deleted aggregate answers its dangling referrers (no head check in `referrers`). | PD-4 `_require_stored` first: 404. Spec scenario "no aggregate of the route's class". |
| A-9 | `hidden_count` per page leaks which page boundary hides a referrer. | DEC-5: counts are the whole answer's; Outline in `aggregate_referrers.feature`. |
| A-10 | A cascade on a collection whose member is a file leaves its blob. | Accepted: DEC-7, RISK-5; the sweep removes it (rp-tenancy). |
| A-11 | `cascade=members` sent to a collection class that is service-written: no DELETE route. | 405, as today. Error-matrix row. |
| A-12 | `cascade=members` without `If-Match`: if the flag were parsed after `matched_version`, a bad flag would read as 428. | PD-7 parses first; Examples row in `collection_cascade.feature`. |
| A-13 | The 403 of a cascade names members through its message. | 403's detail is not sent (`problems.py` `_EXPLAINED` has no 403). Error-matrix row. |
| A-14 | Making `AggregateHead` slots required breaks a caller that builds one without them. | Grep: only `Session.heads` builds one, with all three (F-2); RISK-9; full suite at stage 1. |
| A-15 | A retry of a batch of creates after a lost answer creates twice. | Accepted as for a single `POST`; documented (PD-15); error-matrix row. |
| A-16 | 500 operations with large bodies exceed memory before the count check. | `read_model` bounds the body by `max_body_bytes` first (PD-11 step 1). |
| A-17 | Assumption that sinks it: `Session.transaction` is one update request on every wired store. | It is the toolkit's commit path for every write (session.py module docstring); task 2.6 proves it on Fuseki. If a store ever splits it, every multi-root commit breaks, not only this route. |
