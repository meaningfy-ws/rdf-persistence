# Q&A record of generic-api-collection-routes (secondary; never deleted or groomed)

The planner ran as a subagent with the owner away. Each question is the one the planner would have
put to the developer, with its options, the answer taken and the evidence. Every answer was
decided by the lead for the developer on 2026-11-28 (owner away) and is revisited at sign-off. A
different answer from the developer re-opens the PLAN, not the EPIC, unless it is marked as a
re-shape. Three rounds (MEDIUM's cap).

## Round 1: scope and the read and delete routes (2026-11-28)

**Q-1 Is #497 (typed items in a members page) in this EPIC?**
- A. Out, left open with its trigger "when a consumer needs typed members in its client". *(taken)*
- B. In, in stage 1, beside the other OpenAPI work.

Answer A. Evidence: the consumer's only planned call of the members route is its stage 4
(`v2-03-collection-management` design.md P-11: `port.members(kind, id, { deep })`), which counts
rule members in the list's filters and tags, i.e. reads `items[].id`; its listing of a kind's files
is already typed (P-1, P-3), and its waiting test reads `items[].id` (collection-members-route F-9).
Stage 4 is itself conditional (its DEC-7). Nothing reads a typed member now. → **DEC-10**.

**Q-2 How is the work cut?**
- A. One EPIC, two stages, two PRs: stage 1 the typing clean-up (#494), the referrers read (#486)
  and the cascade delete (#488); stage 2 the batch write (#487). *(taken)*
- B. One stage, one PR.
- C. Two EPICs.

Answer A. Evidence: #486 and #488 reuse services that exist (`Collaboration.referrers`,
`Collaboration.delete_cascade`) and the head check and paging parse #494 cleans up; #487 is a new
write path over `Session.transaction` with its own model, problem reporting and attack surface.
The lead's proposed shape. → **DEC-1**.

**Q-3 What does a referrer item carry? (#486 asks for "class, IRI, label, slot")**
- A. The `Referrer` the 409 `in-use` body already carries: IRI, class, slot, and `rp_path` and `id`
  where it is served. No label. *(taken)*
- B. Add a `referrer_label`, read from a label slot of each referrer.

Answer A. Evidence: the toolkit has no notion of "the label slot" of a class (no `label`
annotation in `schema_structure.py`; `Referrer` in `rp_collaboration_services.yaml` has five
slots); a label would need a new schema convention and one more read per referrer. The item
locates the referrer (`referrer_rp_path`, `referrer_id`, spec "A referrer says where to read it"),
and the consumer already loads the full packages listing on the page (P-6, P-7), so it has the
labels. → **DEC-4**; a label is a no-go with a trigger.

**Q-4 Does the referrers route narrow by class or slot, as `Collaboration.referrers` can?**
- A. No: `limit` and `offset` only; any other parameter is `400 bad-query`. *(taken)*
- B. `class` and `slot` query parameters.

Answer A. Evidence: the consumer splits critical and non-critical holders by class on the client
(P-6 table); the counts a narrowed read gives are those of the whole set anyway (the hidden count
ignores narrowing, `collaboration.py` `referrers`); fewer parameters, one parse (#494's). A
follow-up if a consumer needs it. → **DEC-4**, no-go.

**Q-5 How are the referrers paged, and what do `total` and `hidden_count` count?**
- A. Paging after the visibility filter: `total` = readable items (one per referrer and slot) over
  all pages; `hidden_count` = `Collaboration.referrers`'s own (unreadable referrer aggregates, each
  once); both the same on every page. *(taken)*
- B. `hidden_count` per page.

Answer A. Evidence: the members route chose the same (collection-members-route DEC-3); a per-page
count would leak through `limit`. → **DEC-5**.

**Q-6 How is the cascade asked for, and on which classes?**
- A. `DELETE …/{id}?cascade=members` on every collection class that has the generic `DELETE`;
  any other value of `cascade`, or `cascade` on a class that is no collection, is `400 bad-query`;
  other query parameters are ignored as today. *(taken)*
- B. A separate route `DELETE …/{id}/members`.

Answer A. Evidence: #488's form; the consumer's UC-215 extension *a ("delete the collection with its
members") is the same act as a delete. A sub-resource DELETE would read as "empty the collection".
→ **DEC-6**.

## Round 2: the batch write (2026-11-28)

**Q-7 Where does the batch live?**
- A. `POST /{tenant_segment}/{t}/rp-transactions`, under the toolkit's reserved prefix. *(taken)*
- B. `POST /{tenant_segment}/{t}/transactions`, as #487 suggests.

Answer A. Evidence: an application's `rp_path` may be `transactions` and would collide; the
generator reserves `rp-` for the toolkit's own segments (`rdf_persistence_generation/checks/hard.py`
`RESERVED_PREFIX`) and the events route uses it (`sse.py` `EVENTS_ROUTE = "rp-events"`, D-15).
→ **DEC-8**.

**Q-8 What may an operation be?**
- A. `POST` (create), `PUT` (replace), `DELETE` (plain delete) on a served, client-written aggregate
  class, with a plain JSON body; one change per aggregate per batch; never the tenant root.
  *(taken)*
- B. Also JSON-LD bodies, cascades, the tenant root.

Answer A. Evidence: the consumer's two needs (a move between two collections, "remove from holders"
before a delete; design.md P-5, RISK-1) are `PUT`s; `Session.transaction` refuses two changes of one
aggregate (`ValueError`, session.py `transaction`); the tenant root has its own label check
(`Aggregates.replace`, `vet_root`). → **DEC-8**, **DEC-9**, no-gos.

**Q-9 Which permission does the batch need?**
- A. `read` on the tenant to call it (as a listing), then each operation's own: `modify` on the
  tenant for a create, `modify` on the aggregate for a replace, `delete` on it for a delete.
  *(taken)*
- B. Only each operation's own.

Answer A. Evidence: the route's dependency runs before the body is read; with no tenant-level check,
a caller with no rights could tell an existing tenant (422 on a bad body) from a missing one (404).
`read` on the tenant is what a listing needs (router.py module docstring). A caller with rights on
single aggregates only still writes them one by one. → **DEC-8**, RISK-6.

**Q-10 How does a refusal say which operation failed?**
- A. The problem is the one the operation's own route would answer, unchanged, and the response
  carries an `Operation-Index` header with the operation's position (0-based); absent when the
  refusal is of the whole batch. *(taken)*
- B. An `operation_index` member in the problem body.
- C. A per-operation result list on a refusal too.

Answer A. Evidence: a rule's refusal is answered "as built" with the consumer's own problem class
(`problems.py` `refusal_response`), which the toolkit cannot extend; a header leaves every problem
as it is and joins `Allowed-Actions` and `Held-Roles` (negotiation.py). C contradicts "one refusal"
in #487. → **DEC-8**.

**Q-11 What is answered on success?**
- A. 200 with one result per operation, in order: status (201, 200, 204), IRI, `rp_path`, `id`, and
  the new version (none for a delete). No documents. *(taken)*
- B. The documents, as each single route answers.

Answer A. Evidence: the consumer re-reads its listings after each write (P-7); the version lets a
client chain the next write; documents would multiply the answer's size by the batch length.
→ **DEC-8**.

**Q-12 How large may a batch be?**
- A. At most the mapper's `max_roots` operations (500 by default; `413 payload-too-large`), within
  the service's `max_body_bytes`; at least one. *(taken)*
- B. A new setting.

Answer A. Evidence: one transaction is one request; `max_roots` already bounds a commit
(`UnitOfWork`, `delete_cascade._require_room`, rp_persistence_settings.yaml). → **DEC-9**.

## Round 3: risks and what the EPIC must prove (2026-11-28)

**Q-13 (risk) What outside this work could change, and break it?**
- A store that does not apply a multi-graph update atomically would break the batch's all-or-nothing.
  Taken: the batch rides `Session.transaction`, already one SPARQL update with guards and confirmed
  by an `ASK` (session.py module docstring); a Fuseki integration test proves a refused batch
  leaves both aggregates as they were (RISK-1).
- The consumer's needs could change before stage 2 (e.g. it no longer needs atomic moves). Taken:
  stage 2 is its own PR; it can be cut at the stage boundary without touching stage 1 (RISK-7).
- `listing-curie-filter` or another open change edits `router.py`, `openapi.py` and the goldens at
  the same time. Taken: whoever merges second rebases and regenerates (RISK-8).

**Q-14 (risk) Who is hurt, how badly, if it goes wrong?**
- A referrer the caller may not read named in the referrers page: a leak to every reader. High
  impact. Mitigation: the route reuses `Collaboration.referrers` (one visibility rule); tests with
  a hidden referrer and with a comment referrer (RISK-2).
- A cascade that deletes a member the caller may not delete: data loss. Mitigation:
  `delete_cascade` checks `delete` on each member (403, nothing deleted); a test (RISK-3).
- A batch that writes half: the exact state #487 exists to remove. Mitigation: one transaction;
  every check that can refuse runs before the transaction opens or inside it (RISK-1).
- A batch whose two writes each pass a guard that would refuse them together (a cycle made by two
  `PUT`s). Mitigation: the write guards see the transaction's collected changes
  (`GuardContext.collected`, session.py `_context`); a test makes the cycle in one batch and
  expects 422 (RISK-4).
- A cascade over file members leaves their blobs until the live-tenant sweep. Low impact
  (storage only). Accepted (RISK-5, DEC-7).

**Q-15 (risk) What do we accept?** The blobs of RISK-5; callers with only aggregate-level rights
cannot batch (RISK-6); no label on referrers (DEC-4); a rule's own guard reads stored data, not the
batch's, where it does not use `collected` (RISK-4, stated in the how-to).

**Q-16 (test-scenario interview) What must the EPIC prove?**
- Referrers: a readable referrer listed with class, slot and address; a hidden referrer counted,
  never named; paging keeps the counts; a missing or wrong-class `id` is 404; unknown parameter 400;
  the contract shows the route on every aggregate class.
- Cascade: the collection and its members go, 204; a member referred to from outside refuses all
  with 409 `in-use` naming the readable referrer; a member the caller may not delete refuses all
  with 403; a stale `If-Match` is 409; no `If-Match` is 428; `cascade=all` is 400; `cascade` on a
  book is 400; a plain delete still keeps the members.
- Batch: a move of a book between two shelves in one call; one stale version refuses all and
  names the operation; one forbidden operation refuses all; a bad body in the third operation is
  422 naming index 2; a cycle across two operations is 422; the same aggregate twice is 422; too many
  operations is 413; a service-written class is 422; Fuseki proves atomicity on a real store.
- Typing (#494): no behaviour change; the existing tests pass; the casts are gone (a grep in the
  task's acceptance).
