# Design: cascade-refusals-docs

> Derives from: EPIC `cascade-refusals-docs` (`proposal.md`; issue #572). DEC-1 to DEC-7 are
> cited, not restated. Planning decisions are D-n, each a heading (`design.md#d-1`, …).

## Context

Code facts read on `develop` at `b69e6a22` (v0.22.0). `RC` is
`rdf_persistence/collaboration/services/reference_collections.py`; `S` is
`persistence/services/session.py`; `P` is `api/entrypoints/problems.py`; `R` is
`api/entrypoints/router.py`. A line moved by the time of building is re-read; the behaviour below
is what the page states.

- `Collaboration.delete_cascade` (`collaboration/services/collaboration.py` l.278-291) hands over
  to `ReferenceCollections.delete_cascade` (RC l.225-289) with `readable=readable_referrers`.
- The problem mapping: `ERROR_KINDS` (P l.93-138); a `detail` is sent only for 400, 406, 413, 415,
  422, 428 and a rule's own refusal (P l.146-156, l.168-176); `InUse` is answered with
  `referrers`, `more_count`, `hidden_count` and no `detail` (P l.179-212, l.328-329); a 500 is
  logged as an error (P l.313-327); an exception that is not a toolkit error is a 500 (P l.342-344).
- `T` = `Transaction` (S): `remove` reads the graph's state and raises `NotFound` when it has none
  (S l.1663-1674); the commit is one guarded request (S l.1749-1764); a refused commit is diagnosed
  (S l.2071-2086): a root whose version no longer fits is named, removed ones as "was removed by
  someone else since it was read" (S l.2023-2029, l.2089-2092); a refusal no version explains is
  then a `KeyConflict`, an `InUse` or another `Conflict` (S l.2060-2069, l.2079-2081).
- `_rely_on` (S l.1504-1521): a second call at the same version changes nothing; at another
  version, `Conflict`. The cascade relies on each nested collection at the version
  `_require_nested_alike` read (RC l.280-282), then removes each head at `head_version`
  (RC l.284-287), whose guard already fails for any newer version. So the loop changes no outcome:
  no behaviour test can fail when it is deleted (DEC-3).

## Decisions

### D-1

**The refusal order, the answer key of the page's table** (DEC-6). Python, in the order
`ReferenceCollections.delete_cascade` runs; HTTP as answered when the route reaches that step.

| # | Step (RC line) | Error | When | HTTP |
|---|---|---|---|---|
| 1 | tenant root, l.259-260 | `InvalidIri` | the collection is the tenant root | not reachable: the route's IRI is minted under `{rp_path}` from `{id}` (`auth.py` l.68-69) |
| 2 | `_require_collections`, l.261, l.380-382 | `LookupError` | the schema does not import `rp_collections` | not reachable: with no collection class, `cascade` is 400 `bad-query` first (R l.401-403) |
| 3 | `_require_aggregate`, l.262, l.376-378 | `InvalidIri` | not an aggregate IRI the policy mints for the tenant | not reachable (as 1); the mapping is 422 `invalid-body` (P l.108) |
| 4 | `rules.require(…, DELETE)`, l.263 (`access.py` l.264-273) | `NotFound`, `Forbidden` | `NotFound`: the tenant is not active or the caller sees nothing of the collection; `Forbidden`: it may see it but not delete it | 404, 403, answered by the route's gate before (`kit.py` l.545-546) |
| 5 | `_collection`, l.264, l.494-503 | `NotFound`, `BadQuery`, `StoredDataInvalid`; `DatabaseGone` | no graph; not a collection; cannot be decoded. The first store read: a missing tenant database is `DatabaseGone` here (and at any later read) | 404 (the route's `_require_stored` first, R l.431); 400 (the route first, R l.402); 500; `DatabaseGone` 404 (P l.97) |
| 6 | `_require_served`, l.265 | `StoredDataInvalid` | the member class is not a served root | 500 |
| 7 | `_direct`, l.266, l.480-492 | `StoredDataInvalid` | the stored rule is no longer accepted | 500 |
| 8 | `_require_room`, l.271, l.350-361 | `CommitTooLarge` | over `max_roots` (D-3); the message gives the limit | 413 `payload-too-large`, with that message |
| 9 | `_require_deletable`, l.272, l.363-371 | `Forbidden` | the caller may not delete a member; names the refused members it may read, counts the others | 403 `forbidden`, no `detail` (DEC-2) |
| 10 | `heads`, l.273 | — | a member gone by now has no head: skipped | — |
| 11 | `_require_of_member_class`, l.274 | `StoredDataInvalid` | a stored member not of the member class; names the collection | 500 |
| 12 | `_require_not_service_written`, l.275 | `BadQuery` | a member of a service-written class; names the first in IRI order | 400 `bad-query`, `detail` names the class |
| 13 | `_require_nested_alike`, l.276, l.320-348 | `StoredDataInvalid` | a nested collection of another member class; one gone now is skipped | 500 |
| 14 | `_plan`, l.278 | `StoredDataInvalid` | the rule cannot be planned | 500 |
| 15 | remove the collection, l.283 (S l.1663-1674) | `NotFound` | the collection went since step 5 | 404 |
| 16 | remove each member, l.284-287 | — | a member gone since step 10: skipped | — |
| 17 | the commit, end of l.279's block (S l.1749-1764, l.2071-2086) | `Conflict`, `InUse` | `Conflict`: the collection is not at `if_version`; a member changed or was removed after its read (named); a nested collection changed after step 13 (named); a rule member stopped meeting the rule (`iris` empty). `InUse`: a member of a class with `rp_on_referenced_delete: refuse` is referred to from outside the cascade; only when no version explains the refusal | 409 `conflict`, no `detail`; 409 `in-use` with `referrers`, `more_count`, `hidden_count` |

Nothing is deleted on any refusal (one request, step 17). A stale `if_version` from Python is
found only at step 17, after every other check; over HTTP `If-Match` is checked before (D-2).

### D-2

**The route's own order** (`DocumentApi.remove`, R l.387-409; `auth.py` l.64-71): 401 for a
missing or refused token; the gate: 404 (nothing of the collection visible, or the id not one),
403 (may see, may not delete); `cascade` not `members` given once, or a class that is no
collection: 400 `bad-query`; no `If-Match`: 428; a stale one: 409 `conflict`; nothing of the
route's class at the IRI: 404 (R l.431); then D-1 from step 5.

### D-3

**`max_roots`** is `LimitSettings.max_roots`, 500 by default, at least 1
(`persistence/services/generated/settings/rp_persistence_settings.py` l.44). The kit builds its
mapper with the toolkit's `limits` (`kit.py` l.276) and gives it to `kit.collaboration`
(`kit.py` l.778); `_require_room` reads `self._mapper.max_roots` (RC l.357), the limit a
`UnitOfWork` commit enforces (`mapper.py` l.578). So: one limit, configurable
(`howto/settings.adoc` l.63, l.98). It counts, before any member's version is read, the collection,
every IRI it names, stored or not, and the rule members the caller may read (found at step 7); not
the rule members it may not read. The page's "500, the limit of one commit" and "before any member
is read" (l.413, l.436) become this.

### D-4

**Each term explained or linked at its first use** (gap 6), the targets read:
`checked_target` (l.143): the IRI the route's check was made on, `user-manual/serve.adoc#the-service-kit`;
`StoredDataInvalid` (l.167): a stored collection the schema no longer accepts, `<<Errors of the reads>>`;
`rp_writes: service` (l.411): a class only the service writes, `user-manual/serve.adoc#routes`;
stored file (l.399): a root that includes the `StoredFile` mixin, whose bytes are kept in the
tenant's bucket (`user-manual/files.adoc` l.15-17);
`max_roots` (l.436): D-3, `howto/settings.adoc`;
a class that refuses deletion while referenced (l.433): `rp_on_referenced_delete: refuse`,
`user-manual/store-and-read.adoc#refuse-referenced`; tenant root (l.393): the aggregate root that
stands for the tenant, `user-manual/tenants.adoc`.

### D-5

**The code items.** DEC-4: Serena `rename_symbol` of `_require_nested_alike` to
`_alike_nested_versions` (one caller, RC l.276); its docstring opens "The `(iri, version)` of each
nested collection checked alike" and keeps `Raises: StoredDataInvalid`. D-5b: the text of
`_unwired_absence_guard` (S l.555-558) ends "…use the context the transaction hands the guard, or
pass `rely_on_absent=` in a test"; the prefix `data-flows.adoc` l.701 quotes is unchanged. DEC-5:
the #533 entry (`CHANGELOG.md` l.124-127) moves to `### Changed` of *Unreleased*; one `Changed`
line for the page (#572).

### D-6

**The page's layout.** *Delete a collection* keeps its example, then: what is deleted (the three
moments of DEC-1, stated once); the ordered table of D-1 (steps 10 and 16 as notes under it); the
stale-version note. *Delete with its members over HTTP* states D-2 and points at the table for the
rest; its bullets that restate the table go. *Limits*: "A cascade skips it" gains "when it was
gone before the cascade read it (see <<Delete a collection>>)".

## Algorithm / approach

Worked example (DEC-1): shelf s1 names b1 and b2. Another writer removes b2 before the cascade:
`heads` has no b2, s1 and b1 are deleted. It removes b2 after step 16 and before the send: the
commit's guard on b2 fails, `Conflict` with `iris == (b2,)`, "b2 was removed by someone else since
it was read"; s1 and b1 stay. A retry deletes s1 and b1.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Write a status from memory | Take it from `ERROR_KINDS` (P l.93-138) | The mapping is the truth |
| Say "500 roots" | Say `max_roots`, 500 by default | It is a setting |
| Restate the table in the HTTP bullets | Point at the table | Two lists drift (gap 4 came from that) |
| Test the loop by behaviour alone | Record `_rely_on`'s calls too (DEC-3) | The loop is unobservable otherwise |
| Edit `router.py`, `problems.py`, `reference/http-api.adoc` | Stay in this change's files | `toy-service-without-workarounds` edits them |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A nested collection rewritten alike between `heads` and step 13 | step 17's version guard; T1's record of `_rely_on` | `Conflict` naming it, nothing deleted; `_rely_on` got the newer version |
| T1's hook fires at another read of the nested graph | T1's record holds the head version, not the newer | T1 fails: the hook's `when` is fixed |
| A member removed after step 16 | step 17 | `Conflict` naming it, "removed", nothing deleted (T2) |
| A member removed before step 10 or between 10 and 16 | no head; `NotFound` suppressed | skipped (TC-40, `test_a_member_that_goes_after_the_heads_is_skipped_too`) |
| The collection removed after step 5 | step 15 | `NotFound`, nothing deleted |
| A stale `if_version` and a refused member (Python) | step 9 before step 17 | `Forbidden` |
| A stale version and an outside referrer | S l.2079-2081 | `Conflict`, not `InUse` |
| A hand-built `GuardContext` meets an absence guard | `_unwired_absence_guard` | `RuntimeError` naming both ways out (T3) |
| The cold reader answers from outside the page | the lead's check against D-1 to D-4 | the answer is a gap |

## Risks / Trade-offs

Planner's answers; accepted by the owner as written on 2026-11-30, with DEC-1 to DEC-7
(`inputs/qa.md`, *The owner's answers*).

- **RISK-1** `toy-service-without-workarounds`, built in parallel, edits `CHANGELOG.md` and
  `tests/audit/scenario-map.csv`. Likelihood medium; impact a rebase conflict in appended lines.
  Mitigation: the second PR to merge rebases; no other file is shared (No-gos).
- **RISK-2** A cold reader passes on a misreading. Likelihood low; impact the gap stays.
  Mitigation: the lead checks every answer against D-1 to D-4, not the reader's confidence.
- **RISK-3** Lines move before building. Mitigation: the builder re-reads the named symbols; the
  behaviour, pinned by T1, T2 and the existing tests, is what the page states.

## Tests

Tier unit. T1 and T2 are pins of behaviour the code has: each is green on arrival, and its
failure is proved by a mutation (below), never by a red claimed on unchanged code.

| Id | Proves | File |
|---|---|---|
| T1 | DEC-3: nesting L1 holds L2 (both `Book`); `before(store, "query", rewrite, when=GRAPH <L2> { ?s ?p ?o })` (as l.275-280) rewrites L2 alike (another label) by another session; `Conflict` with `iris == (L2,)`; L1 and L2 stored; a wrapper on `Transaction._rely_on` recorded `(L2, v2)`, v2 the rewritten version, not the head's (the wrapper set with `monkeypatch.setattr(Transaction, "_rely_on", …)`, recording then calling the original). Mutation: with RC l.280-282 deleted, T1 fails on the record; restored, green | `tests/unit/collaboration/test_collaboration_cascade.py` |
| T2 | DEC-1: s1 names b1, b2; `before(store, "update", gone(b2))`; `Conflict` with `iris == (B2,)` and "removed" in the text; s1 and b1 stored. Failure: a code that skipped b2 would raise nothing | same |
| T3 | D-5b: `test_a_context_built_outside_a_transaction_fails_closed_on_an_absence_guard` matches the new ending `pass rely_on_absent= in a test`; red before the text changes | `tests/unit/persistence/test_session_absence_guard.py` |

The rename is covered by the existing cascade tests (green after). No test is moved; T1 and T2 run
in the unit lane and get rows in `tests/audit/scenario-map.csv` against the two new scenarios.

## Open Questions

None. DEC-1 to DEC-7 and RISK-1 to RISK-3 were accepted by the owner on 2026-11-30.

## Delivery decisions

The lead's, taken during delivery (R-0007); the owner may overrule them.

- **D-7** D-2's "a stale one: 409 `conflict`" holds only for a list of tags or only weak tags.
  `matched_version` (`api/entrypoints/negotiation.py` l.215-216) takes one strong tag as the
  version with no read, so a stale single tag is found at the commit, as from Python (a stale tag
  and a member the caller may not delete give 403). The page states what the code does; no
  behaviour change (No-gos).
- **D-8** The builders' task gate is P-0049's (the edited test files, `make lint check-quality`),
  not `AGENTS.md`'s `make test-changed check-quality`; so no `make test-seed` (P-0022). The newer
  owner rule is narrower; `make check-all` runs every test before the PR.
- **D-9** The cold read (task 1.5) found the page's "removed before/after the cascade read its
  version" ambiguous: a member removed between the heads and its removal in the commit is skipped
  too (`suppress(NotFound)`, RC l.286; `test_a_member_that_goes_after_the_heads_is_skipped_too`).
  The deciding moment is when the cascade adds the member's removal to the commit (DEC-1's three
  moments). The page and the spec delta's requirement and scenario text say so (DEC-7's wording,
  no behaviour change); the scenario's name is kept. The page also states which answers carry a
  `detail` (Q2) and defines `rp_writes: service` and a stored file at first use (Q6, D-4).
- **D-10** Review finding L2-1, re-labelled Critical: T2 repeats
  `test_a_named_member_removed_after_the_heads_is_a_conflict_not_a_skip`
  (`test_collaboration_collections_adversarial.py`), which breaks the hard rule P-0048, and that
  test's name ("after the heads … not a skip") contradicts D-9's moments. The error-matrix row was
  tested after all. The older test and its map row go; T2 stays (its name states the moment, it
  also checks the "removed" text, it maps to the new scenario) and carries its TC-36 tag.

### Under the floor

Review findings below Critical, not fixed in this change (P-0005's one pass, the floor):

- L2-2 (Warning) `delete_cascade`'s docstring says "a member that is already gone is skipped" with
  no moment, and its `Conflict` entry omits "was removed"; the page and the spec state D-9.
- L2-3 (Warning) `tasks.md` boxes unticked: ticked in the PR's last commits (bookkeeping).
- L2-4 (Suggestion) the page's "only 400 and 413 add a `detail`" is false for the unreachable 422
  of step 3 (cold-read remark too).
- L2-5 (Suggestion) `If-Match: *` reads the current version, so a missing collection is 404 before
  step 5; the page does not say so.
- L2-6 (Suggestion) the skip moment has no scenario of its own (its tests map to the requirement);
  a stray line break in the delta's requirement text.
- L3-1 (Suggestion) `_alike_nested_versions`'s docstring summary spans two lines.
- L3-2 (Suggestion) D-1 row 13 still names `_require_nested_alike` (history, kept).
- Cold-read remarks outside Q0-Q6: step 5's 400/404 are answered by the route first; `Conflict.iris`
  and "no version explains the refusal" are not introduced; the `checked_target` sentence sits
  inside the `members` paragraph.
