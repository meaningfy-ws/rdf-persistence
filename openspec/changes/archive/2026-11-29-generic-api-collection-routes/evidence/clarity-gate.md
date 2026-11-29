# Clarity gate of generic-api-collection-routes

PLAN = `design.md` + `tasks.md`, with the spec delta and the three feature files.

- run 0 (planner self-check), 2026-11-28, 8.9/10

Rubric (weighted): actionability 9 (every task names files, the failing test and acceptance);
specificity 9 (routes, parameters, texts, statuses, models and slots named; PD-11/PD-12 step
orders); consistency 9 (DEC ↔ PD ↔ spec ↔ features cross-checked; the roadmap fixed for 1.5's
dependency on 1.6); structure 9; disambiguation 8.5; reference clarity 9 (F-1 to F-13 name file
and symbol).

Gaps the planner sees, left for the fresh reviewer:
- PD-9 and PD-15 name the how-to page to extend by a grep, not by path (the pages were not read).
- PD-10's JSON aliases follow "`Problem`'s pattern"; the exact LinkML `aliases` form is the lead's
  to copy from `rp_api_entrypoints.yaml`.
- Every decision is the lead's for the owner (owner away); DEC-4, DEC-7, DEC-8 are flagged for
  sign-off.

Accepted gaps (`DEC-` ids): none.

- run 1 (fresh reviewer), 2026-11-29, 8.45/10, fail

Rubric (weighted): actionability 8.5; specificity 8.5; consistency 8.5; structure 9;
disambiguation 8; reference clarity 8. Checked against the code at 2908a505: one
`Session.transaction` already holds adds, replaces and removes of several roots, each guarded by
its version (`session.py` `Transaction.add_graph`/`replace_graph`/`remove`; the single writes
delegate to it); the per-operation permissions match `add_aggregate_routes`; `Gate.tenant(READ)`
answers 404 for a missing and an invisible tenant alike, before the body; the referrers route and
the 409 share `named`, `readable_referrers`, `located` and the hidden count
(`referenced_removals.py` `in_use`, `Collaboration._listed`).

1. Stale `Operation-Index` (fold-in). PD-12 step 2 calls `at(i)` per write, so a commit `Conflict`
   naming no planned IRI keeps the last index in `request.state` and the header names the last
   operation. Fix: `at: Callable[[int | None], None]`; call `at(None)` after the step-2 loop, before
   the block exits; the 2.2 test asserts the header is absent (not only "`at` not called").
2. Unlink and delete in one batch is refused (fold-in, needs a DEC). `referrer_guards` exclude only
   removed graphs and run on stored state, so `PUT A` (dropping B) + `DELETE B` of a refusing class
   answers 409 `in-use` naming A. The consumer's `OntologyCollection` refuses
   (`mwb2_resources.yaml`), so "remove from holders and delete" cannot be one batch. Fix: a DEC
   accepting it (unlinks in one batch, then the DELETE), an error-matrix row, a spec scenario and a
   how-to line; changing the guard is outside the Non-Goals.
3. Goldens and snapshots change beyond the new routes (fold-in). #494 adds `required: [limit,
   offset]` to the `ListRequest` component (`openapi.json`, `TOOLKIT_BODIES`) and makes
   `ListRequest.limit/offset` and `AggregateHead.head_*` non-optional in the served TypeScript and
   `openapi-components.json`; `tests/fixtures/model-shape.yaml` changes. Fix: tasks 1.1 and 2.1 add
   lead `make refresh-snapshot` and `make refresh-surface`; 1.1 adds `make refresh-served-golden`;
   RISK-10 and "Succeeds when" name these diffs (no consumer TypeScript uses either model).
4. PD-5 misses casts (fold-in): `cast(str, member.head_iri)` (`router.py` `members`) and
   `h.head_iri and` (`session.py` `_refusing_among`). Fix: add both to PD-5 and
   `cast\(str, member` to the 1.2 grep.
5. The cascade deletes members of `rp_writes: service` classes, which no generic route deletes
   and the batch refuses (step 3a) (fold-in). Fix: a DEC (refuse with `400 bad-query`, or accept
   as for stored files under DEC-7) and an error-matrix row.
6. PD-8 duplicates problems (fold-in): `remove()` already adds `PAYLOAD_TOO_LARGE` for a whole and
   `IN_USE` for a refusing class. Fix: add each only when not already in `cascading`/`refused`.
7. Doc paths for PD-9 and PD-15 (resolved; the PD-15 grep finds only `howto/workflow.adoc`, the
   wrong page). PD-9: `howto/reverse-references.adoc`, new `[#over-http] == Read the referrers over
   HTTP` before `== Errors`, and its *No paging yet* limit reworded; `howto/reference-collections.adoc`
   `== Delete a collection` gains `[#cascade-over-http] === Delete with its members over HTTP`;
   rows in `reference/http-api.adoc` `== The routes` and in `user-manual/serve.adoc` `== The routes`.
   PD-15: `user-manual/serve.adoc`, new `[#transactions] === Write several aggregates at once`
   before `[#etag-proxy]`; `reference/http-api.adoc` a route row, an `Operation-Index` row in
   `== The headers` and a body row in `== Bodies`; an xref from `user-manual/store-and-read.adoc`
   `== Save several aggregates at once`.
8. Alias form for PD-10 (resolved): slot-level `alias:` in the `slots:` block of
   `rp_api_entrypoints.yaml`, as `problem_type` (`alias: type`). The generated Python attribute is
   the alias (`Problem.type`), so code reads `op.method`, `op.rp_path`, `op.id`, `op.if_match`,
   `op.body` and builds `WriteResult(status=…, iri=…, rp_path=…, id=…, version=…)`.
9. No operation can name another's new IRI (it is minted in `write_all`) (fold-in): state it in the
   spec requirement and the PD-15 section.
10. `DocumentApi(kit, cls)` is also built by `TenantApi` for the tenant root (fold-in): PD-7's
    `cascades` takes a default `False`.

gaps 1-10 folded in by the planner, 2026-11-29; accepted by the lead under R-0005 (no re-run).
Gap 2 → DEC-12 (accepted: unlinks, then the DELETE; RISK-11); gap 5 → DEC-13 (refused with 400).
