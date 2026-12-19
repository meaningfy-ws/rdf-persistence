<!-- Parents: openspec/specs/rp-react-layer; the routes it reads in openspec/specs/rp-service-api,
     rp-discussion (threads) and rp-workflow (states).
     Seeds: inputs/seed.md, inputs/issues/, inputs/anchors.md. -->

# EPIC: The React layer's follow-ups, so app pages stop working around it

> **Status 2026-12-18 (portfolio review):** EPIC only then; the PLAN was derived on 2026-12-19. It still waits for
> `collaboration-for-clients` stage 2 (#1008 needs the thread's authors and roles). The fix sessions
> beside it are merged (#1065, #1066, #1074).

> **Order 2026-12-19 by owner decision** ("apply the recommended cuts and order changes"): the
> EPIC starts after `client-for-servers`, which moves `rp_react/` (DEC-1), so it lands on the moved
> templates and does not rebase. Only stage 2 waits for `collaboration-for-clients` stage 2; stage 1
> does not. This revises the order of 2026-12-08 in DEC-1.

> Shaped 2026-12-08 by the shaping lead from #1008, #1009, #1011, #1012, #1015, #1017, #1018 and
> #1022 (`README.md` W10-5). Every DEC was the lead's choice, open to the owner's overrule; the
> owner confirmed all nine and answered Q-1 to Q-6 on their recommendations (2026-12-08). Not
> planned: the PLAN is derived in its own session.

**Golden-thread parent:** `rp-react-layer` (the layer at v0.40.0, from the archived `react-layer`
change), reading the routes of `rp-service-api`, `rp-discussion` and `rp-workflow`.

## Appetite

**MEDIUM** (2 stages). One capability, the generated React layer, made complete for app pages: a
public hook and helper, narrower refreshes, a sturdier live stream, one shared component and three
panels finished. Neighbours are touched lightly: two optional `ResourceRoutes` templates, the
layer's reference and how-to. No server change, no new concept beyond the helper. Not SMALL: eight
issues across six templates, and #1008 waits on another change's stage. Not LARGE: no boundary
moves and nothing migrates but the fixture app's own pages.

## Why

At v0.40.0 an app page that does anything the layer does not must work around it.
- **A second client and copied keys (#1012).** The provider keeps its typed client to itself, so
  pages build their own client with their own token reader, and copy the internal `["rp", …]` keys
  to refresh the layer's reads. A change to either breaks them.
- **Every write refreshes the whole class (#1015).** A comment or a move refetches every list and
  member; a delete may leave another class's reads stale.
- **Live refresh dies quietly (#1017).** One retry after 2 s, then offline until reload.
- **Refusals are rendered three ways (#1018),** so a change to conflict handling lands three times.
- **Raw identifiers where a user needs words.** A state shows as `review:in_review` (#1022); a
  reference and a referrer as an id (#1009); a file as a name with no way to fetch it (#1011); a
  comment as text with no author, time, audience or references (#1008).

## Solution outline

- **Stage 1: refresh and client plumbing** (#1012, #1015, #1017, #1018, #1022). The layer exports
  its client hook and a refresh helper; each write refreshes what it can change; the stream
  reconnects with backoff; one refusal component; the state's name in the detail.
  It succeeds when each issue's "Done when" passes as a Vitest component test and the existing
  conflict and live tests (`form`, `detail`, `panels`, `live`) stay green unchanged; it fails if any
  of them is edited to pass.
- **Stage 2: the panels** (#1008, #1009, #1011). Comment metadata and the composer's audience;
  labels for references and referrers; a file download from the detail. Starts after
  `collaboration-for-clients` stage 2 merges. It succeeds when each issue's "Done when" passes as a
  Vitest component test, including the fallbacks (no label, no author name, no `content` route).

The whole change is the templates under `rp_react/`, their Vitest component tests, the generator
tests that pin the templates, and `reference/react-layer.adoc` and `howto/react-layer.adoc`.

## Key decisions

- **DEC-1: scope and order.** All eight issues in one change, delivered after
  `collaboration-for-clients` (owner, 2026-12-08). No server change. Rebased after
  `client-for-servers` if it merges first: its DEC-1 moves `rp_react/` and edits
  `rp_client.ts.jinja`.
- **DEC-2 (#1012): a client hook and a refresh helper; the keys become internal.**
  `useRpClient<P>()` returns the provider's client, typed by the caller's paths (a documented
  cast). A helper (`useRefresh()` returning `refresh(className, id?)`, named in the PLAN) refreshes
  the layer's reads of a class or one member. The reference and how-to stop documenting `["rp", …]`
  and point to the helper, and the reference states that the keys are internal; the key shape does not change here, so no consumer breaks now; the
  CHANGELOG says so. The fixture app's second clients and copied key move to the hook and helper.
  - Reason: one client and one token; the key shape becomes the layer's to change.
  - Rejected: keys public beside the helper (two ways to refresh, and the shape frozen).
  - Owner, 2026-12-08, Q-1 (a).
- **DEC-3 (#1015): each write refreshes what it can change,** built on DEC-2's helper.
  - Comment: the member and its thread. Move: the member, its history and the class's lists (lists
    filter by state). Create and replace: the class's lists and the member.
  - Delete: every read of the layer but the behaviour files (the shapes and workflows `useBehaviour`
    reads once, key `["rp", "behaviour"]`), the set live refresh uses. A reference-collection
    cascade can change classes the client cannot name without the shapes.
  - Rejected for delete: refreshing only the referrers' classes (#1015's wording). After a
    successful delete no blocking referrer is known, so there is no list to read.
  - Where it holds: for the write itself, and on pages without live refresh. On a page that runs
    `useLiveRefresh`, the write's own event still refetches every read but the behaviour files
    (`live.ts:42-48`); live refresh is unchanged here (Q-6).
  - Owner, 2026-12-08, Q-5 (a) and Q-6 (a): narrowing live refresh is a later EPIC.
- **DEC-4 (#1017): reconnect with a growing delay.** Start 2 s, doubling, ceiling 60 s, no attempt
  cap while the page is open; status `connecting` between tries; a 401 still ends it. The reads are
  refreshed once only after a reconnect that followed a failure, never after the routine close at
  `max_lifetime_seconds` (300 s), which already resumes by `Last-Event-ID`. Owner, 2026-12-08,
  Q-3 (a).
- **DEC-5 (#1018): one `Refusal` component** (the refusal, an optional `onReload`). Each caller
  keeps its own reload: the form keeps its `epoch` reset. The Discussion composer's refusal joins
  it without Reload. The existing conflict tests pass unchanged.
- **DEC-6 (#1022): the state's name.** The detail shows `stateName(…)` (today private to
  `panels.tsx`, made shared) for the CURIE and IRI forms. It recognises the field by the toolkit
  slot `workflow_status` (`ADMS:status`), a toolkit slot, not a consumer term.
  - Considered: the classes that have a workflow in the behaviour files. It needs no slot name, but
    a class with a workflow may still show other IRI fields, and the field is still to be found.
  - Owner, 2026-12-08, Q-4 (a).
- **DEC-7 (#1009): labels from reads that exist.** After an in-use refusal the delete dialog reads
  `GET …/referrers?with=label` (served and tested), falling back to class and id; `ResourceRoutes`
  gains an optional `referrers` template. The 409 stays as it is. The detail's reference button
  shows the target's label by reading the target through the layer's member hook (cache shared),
  falling back to the id. Owner, 2026-12-08, Q-2 (a).
- **DEC-8 (#1011): download a file through the provider's client.** `ResourceRoutes` gains an
  optional `content` template; the app, which writes `ResourceRoutes` through `defineResources`,
  leaves `content` out for a class whose file routes the deployment declines
  (`file-routes-per-class` D-3). The detail offers Download: the blob is fetched with the token,
  saved under `file_name`, and the object URL revoked after use. Download, not open: the server
  sends `Content-Disposition: attachment`.
- **DEC-9 (#1008): comment metadata and the composer's audience,** after
  `collaboration-for-clients` stage 2, whose `ThreadPage` gains `authors` (a display name per
  creator on the page), `audience_roles` (the roles a comment may address) and `caller_roles` (the
  roles the caller holds on the target) (its design.md D-3). Each comment shows its author (the `authors` name, falling
  back to the creator's IRI), time, audience and references. The composer sends
  `comment_audience`, picked among `audience_roles ∩ caller_roles`, and `comment_references`.
  #1008 is the issue that change's task 2.4 asks to open: no duplicate is filed.

Planner's choices of 2026-12-19, each open to the owner's overrule:

- **DEC-10: which existing tests change.** Two `live.test.ts` cases assert what DEC-4 replaces
  ("retries once after 2 seconds …, then goes offline" and "goes offline after a second failure
  …"); they are rewritten to DEC-4. Every other test of `form`, `detail`, `panels` and `live` stays
  unchanged, and the stage-1 success line reads so. Because: DEC-4 and "unchanged" cannot both hold
  for those two.
- **DEC-11: a move with a comment also refreshes the member's thread.** Because: the transition
  posts that comment to the thread, and the history reads its text from there; DEC-3's move row
  alone would leave it unread. So: a move sent without a comment refreshes as DEC-3 says.
- **DEC-12: a clean end that delivered nothing is a failure.** Because: a service or proxy that
  closes every stream at once would otherwise be reconnected in a tight loop. So: only a clean end
  after at least one received chunk (an event or the keep-alive comment, every 15 s by default)
  reconnects at once.
- **DEC-13: the composer's references are typed, one IRI per line,** and a comment shows its
  references by id and its audience by role name. Because: a comment may point to any aggregate,
  and the layer's pickers need one target class. Not: a picker per registered class (a larger UI).

## Rabbit-holes

- **Reference labels cost one read per target (DEC-7).** Bound it: only in the detail, never in
  lists or pickers; reads shared through the member cache; a missing or forbidden target falls back
  to the id without an error.
- **The download needs a blob response.** The client is typed `JsonMedia`, so the fetch uses
  `parseAs: "blob"`; revoke the URL even when the save fails.
- **Telling a failure from the routine close (DEC-4).** Today a clean end of stream (the 300 s
  close) goes through `failed()` (`live.ts:91`), the same path as an error. Split them: a clean end
  reconnects at once with `Last-Event-ID` and no refresh; a failed fetch or a non-OK answer backs
  off and refreshes once after it recovers. What a mid-stream access failure sends (a 401 or a
  plain close) was not checked; the PLAN reads `sse.py` and tests both.
- **Live refresh undoes narrowing (DEC-3).** Any event refetches every read but the behaviour
  files, debounced. An event carries only the activity's type and the Activity JSON (`sse.py:41-50`),
  not the layer class, so narrowing it would mean mapping the object's IRI to a class (Q-6).
- **Narrower refresh can leave a read stale.** No test checks thread or history refresh today; each
  write kind gets its own test before the refresh is narrowed.
- **The archived `react-layer` note "no author is served" is wrong:** `creator` and `created` are
  served. Do not build a server read for them.

## No-gos

- No server change: no label in the 409, no read of labels by IRI, no new route.
- No state label: the workflow model has none; that is another EPIC.
- No change to the query key shape in this change.
- No caching of labels or names beyond the layer's query cache.
- The layer's bugs (#1019, #1023, #1016), the tutorial (#1020) and #1006 are placed elsewhere.

## Open questions (for the owner, one round)

All answered by the owner, 2026-12-08: (a) for each, as recommended. DEC-5, DEC-8 and DEC-9 were
confirmed with them.

- **Q-1: the query keys' status (DEC-2).** (a) internal behind the helper; (b) public beside it.
  Recommended (a): one supported way to refresh, and the layer stays free to change the shape.
- **Q-2: reference labels in the detail (DEC-7).** (a) one member read per target, detail only;
  (b) keep the id now and defer labels to a server read of labels by IRI (another EPIC).
  Recommended (a): no server change, bounded to one screen, cache shared; (b) stays open if a
  detail with many references proves slow.
- **Q-3: the backoff (DEC-4).** (a) ceiling 60 s, no cap; (b) a lower ceiling (30 s); (c) a cap
  after N tries, then `offline`. Recommended (a): an open page should recover without a reload; at
  one attempt a minute the load on the service is negligible.
- **Q-4: how the detail finds the status field (DEC-6).** (a) by the toolkit slot
  `workflow_status`; (b) by the classes with a workflow. Recommended (a): exact and cheap, and
  already done in a template: `panels.tsx:96` reads `resource.body?.workflow_status`. Only the
  comment at `detail.tsx:16-18` says no key is written there; the PLAN amends it.
- **Q-5: the delete's refresh (DEC-3).** (a) every read but the behaviour files; (b) the class
  only, and accept a stale cascade. Recommended (a): a delete is rare, and a stale list after a
  cascade is a wrong screen.
- **Q-6: live refresh and narrowing (DEC-3).** (a) accept that on a live page the write's event
  refetches every read, and narrow live refresh by the event's object in a later EPIC; (b) narrow it
  here by mapping the object's type to a layer class. Recommended (a): simplest (R-0021), keeps the
  appetite, and pages without live refresh still gain.

---

## What Changes

- `rp_react/`: `useRpClient` and the refresh helper exported; per-write refresh; backoff in
  `live.ts`; a shared `Refusal`; `stateName` shared; `referrers` and `content` in
  `ResourceRoutes`; the delete dialog's labels; the reference label; the Download button; the
  Discussion panel's metadata and composer.
- Tests: Vitest component tests per issue.
- Docs: `reference/react-layer.adoc`, `howto/react-layer.adoc`, CHANGELOG. The fixture app's pages.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-react-layer`: the client hook and refresh helper, per-write refresh, live-refresh backoff,
  labels, file download and comment metadata (a first delta in `specs/rp-react-layer/`, one
  requirement per issue group at the EPIC's level; the PLAN refines it). No server capability changes.

## Impact

Code: `rdf_persistence_generation/templates/typescript/rp_react/` and its tests;
`tests/fixtures/library/web/src/`. Additive for app pages; the documented keys become internal
(CHANGELOG). Position: after `collaboration-for-clients` (stage 2 of this change after its stage
2); rebase after `client-for-servers` if it merges first.
