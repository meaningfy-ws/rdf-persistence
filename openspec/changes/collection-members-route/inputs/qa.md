# Q&A record of collection-members-route (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask. Each question below has the planner's
recommended answer, taken as a provisional decision (`(provisional: Q-n)` in `proposal.md` and
`design.md`). The developer's answers go under each question; a different answer re-opens the
PLAN, not the EPIC, unless it is marked as a re-shape.

## Round 1 (2026-11-28, provisional)

**Q-1 What does the route answer?**
- A. A page of the member documents, as a listing answers: `items` (each the framed member, with
  `id`), `total`, `limit`, `offset`, plus `hidden_count`. *(recommended)*
- B. A paged `MemberList`: `member_iris`, `hidden_count`, `total`, `limit`, `offset`.
- C. The unpaged `MemberList` that `members()` returns.

Recommendation A: the issue asks for "the same paging as the listings"; MWB2's waiting step already
reads `items[].id`; a client showing a deep file list needs labels, and B or C would make it read
each member again. Provisional: **DEC-2**.

**Q-2 How do paging, `total` and `hidden_count` meet the deep walk?**
- A. The walk runs whole, then the readable stored members are sorted by IRI and paged; `total`
  and `hidden_count` are of the whole walk, the same on every page. *(recommended)*
- B. `hidden_count` per page.
- C. Page the walk itself (stop after `offset + limit`).

Recommendation A: stable counts across pages, one meaning of `hidden_count` (that of `members()`),
no leak through page boundaries; C cannot give a `total`. Provisional: **DEC-3**.

**Q-3 Which classes get the route?**
- A. Every class that mixes in `ReferenceCollection`, nesting or not, service-written ones
  included (it is a read). *(recommended)*
- B. Only collections that may nest.

Recommendation A: `nests` is per instance, not per class, so B cannot be decided when the routes
are built; the issue asks for every class. Provisional: **DEC-4**.

**Q-4 A member named in `has_part` whose aggregate was deleted (no referential integrity).**
- A. Left out of `items` and of `total`; not counted in `hidden_count`. *(recommended)*
- B. Listed as a stub `{ "id": … }`.
- C. Refuse the read.

Recommendation A: a page holds documents and there is none; `members()` is unchanged (it still
lists it), so Python callers see no change. Provisional: **DEC-6**.

**Q-5 How does the OpenAPI document type an item of the page?**
- A. A JSON object with `id`, the same for every collection class. *(recommended)*
- B. The member class's schema where the class fixes it (`equals_string`), else an object.

Recommendation A: a deep read of a collection of collections mixes classes (shelves and books), so
one item schema is only right in some cases; B is a follow-up. Provisional: **PD-7** of
`design.md`.

## Answers

2026-11-28, the developer's answers as relayed by the lead: Q-1 to Q-5 all accepted as
recommended.

- Q-1: A, a page of member documents (DEC-2).
- Q-2: A, page after the whole walk; `total` and `hidden_count` of the whole walk (DEC-3).
- Q-3: A, every `ReferenceCollection` class (DEC-4).
- Q-4: A, a deleted member is left out (DEC-6).
- Q-5: A, the OpenAPI item is an object with `id` (PD-7).

The developer signed off the scenarios the same day (`evidence/clarity-gate.md`).
