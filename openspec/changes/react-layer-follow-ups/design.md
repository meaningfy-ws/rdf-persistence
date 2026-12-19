> Derives from: EPIC `react-layer-follow-ups` (proposal.md), DEC-1 to DEC-13; #1008, #1009,
> #1011, #1012, #1015, #1017, #1018, #1022. Capability `rp-react-layer`. MEDIUM, two stages.

## Context

"The layer" is the React layer's templates, `T` = `rdf_persistence_generation/templates/typescript/rp_react/`.
Each template is copied as is into a target's `rp_react/` (`extensions/typescript.py:react_files`,
every file of `T`). The component tests (Vitest) run over the toy's copy,
`tests/fixtures/library/web/src/domain/generated/rp_react/`, from
`tests/fixtures/library/web/src/layer-tests/`; `tests/integration/client/test_react_layer.py` runs
them (`make test-client`, CI's `client` job). The app pages are `tests/fixtures/library/web/src/app/`,
which the how-to includes through `docs/modules/ROOT/examples/react-app`.

### The layout after `client-for-servers`

`client-for-servers` D-3 moves the *generated* `rp_client.ts` and `rp_react/` only when an entry's
`typescript-client` names a folder; with `true` every byte is as today. It does not move `T`.

| Template | Path today, and after `client-for-servers` | Toy copy (toy keeps `typescript-client = true`) |
|---|---|---|
| hooks, live, layer, provider, routes, common, index | `T/hooks.ts`, `T/live.ts`, `T/layer.ts`, `T/provider.tsx`, `T/routes.ts`, `T/common.ts`, `T/index.ts` | same names under the toy copy |
| detail, panels, form | `T/detail.tsx`, `T/panels.tsx`, `T/form.tsx` | same |
| refusal (new, D-6) | `T/refusal.tsx` | `refusal.tsx` |

Assumed: `client-for-servers` lands as its PLAN says (template paths unchanged, the toy on `true`,
`react_files` rewriting the exact text `from "../rp_service"`). Task 1.0 confirms it on the merge
commit; drift goes back to the planner.

### Issues against `develop` d5188e9dd

All eight are open. The fixes #1065, #1066, #1074 touched these templates but closed none of them.

| Issue | Verdict | Evidence |
|---|---|---|
| #1008 | still true | `Thread` in `T/panels.tsx` shows `body_value` and Reply only |
| #1009 | partly done | `ReferrerRow` in `T/detail.tsx` already prefers `referrer_label`; the 409 never fills it; the reference button shows the id |
| #1011 | still true | `ResourceDetail` has no file handling; the toy's `ScanContent` fetches its own blob |
| #1012 | still true | `byTemplate` drops the typed client; `Assignees.tsx`, `ScanUpload.tsx`, `Export.tsx` build a second client; `Assignees.tsx` copies `["rp", "Book", "member", id]` |
| #1015 | still true | `useWrite` invalidates `["rp", className]` for every write |
| #1017 | still true | `live.ts`: `RETRY_MS = 2000`, one retry, then `offline` |
| #1018 | still true | form, moves panel and delete dialog each render a refusal; the composer a fourth |
| #1022 | still true | `stateName` is private to `T/panels.tsx`; the detail renders `asText` |

The server side needs nothing: `GET …/referrers?with=label` and `GET …/content` are served (toy
`paths.ts`), and a stream whose access is gone ends cleanly (`event_stream`, `except (Forbidden,
NotFound): return`), the same as the 300 s close.

## Goals / Non-Goals

**Goals:** the spec delta's seven requirements (`specs/rp-react-layer/spec.md`).
**Non-Goals:** the proposal's no-gos; a Playwright journey per issue (the success lines are Vitest
tests); removing the toy's `ScanContent` page (the `ui` lane's S2 journey uses it).

## Decisions

### D-1 Sides and files

The layer is generic code copied from `T`, read by a type checker: the contract side of principle
2, as today. A new file in `T` needs no generator change and the generator tests stay unchanged
(`test_react_layer_module.py` compares the copy with `T`'s listing). A template imports the service
only as `from "../rp_service"` (`client-for-servers` D-3 rewrites that text). Every template edit
is a generator input: the builder works in its own worktree and runs `make generate` before any
pytest session.

### D-2 The client hook (DEC-2)

`Layer` gains `app: Client<object, JsonMedia>`, set by the provider from `props.client`.
`layer.ts` exports `useRpClient<P extends object>(): Client<P, JsonMedia>`, a cast of `app`
(documented: the paths were checked where the app built the client). `index.ts` exports it.

### D-3 The reads' keys and the refresh helper (DEC-2)

The keys stay as they are (no-go): list `["rp", c, "list", …]`, member `["rp", c, "member", id, …]`,
thread `["rp", c, "comments", id, …]`, history `["rp", c, "transitions", id, …]`, referrers
(stage 2) `["rp", c, "referrers", id, …]`, behaviour `["rp", "behaviour"]`. One internal
`refreshReads(queries, c, kinds, id?)` in `hooks.ts` invalidates by predicate: `key[0] === "rp"`,
`key[1] === c`, `key[2]` in `kinds`, and `key[3] === id` for every kind but `list` when `id` is
given; it never matches `key[1] === "behaviour"`. `useRefresh()` returns `refresh(c, id?)`: without
`id` every kind of `c`; with `id` that member's member, comments, transitions and referrers reads,
not the lists. Exported from `index.ts`; the keys are not.

### D-4 What each write refreshes (DEC-3, DEC-11)

`useWrite` takes a `refreshes(input, result)` and calls `refreshReads` on success, awaited as today.

| Write | Refreshes |
|---|---|
| `useComment` | member, comments of `id` |
| `useMove` | member, transitions of `id`; lists; comments of `id` when the input has `comment` |
| `useCreate` | lists (no read of the new id exists yet; this narrows DEC-3 on purpose) |
| `useReplace` | member of `id`; lists |
| `useRemove` | every `["rp", …]` read but behaviour (the live-refresh predicate) |

### D-5 The live stream (DEC-4, DEC-12)

State per mount: `delay` (2000 ms), `failedBefore` (false), `got` (per stream).

1. `connect()`: status `connecting`; fetch with the token and, after any event, `Last-Event-ID`.
2. 401: status `offline`; stop.
3. Not OK, no body, or a rejected fetch (not aborted): `failure()`.
4. OK: status `live`; if `failedBefore`, call the debounced `refresh()` once and clear it.
5. First chunk of the stream: `got = true`, `delay = 2000`.
6. Clean end: `got` → `connect()` at once, no refresh; not `got` → `failure()`.
7. `failure()`: `failedBefore = true`; status `connecting`; `retry = setTimeout(connect, delay)`;
   `delay = min(delay × 2, 60000)`.

Unmount aborts the request and clears `retry` and `debounce`, as today. The replayed events after
a resume and the reconnect refresh share one debounce, so they make one invalidation.

### D-6 One refusal component (DEC-5)

New `T/refusal.tsx`: `Refusal({ refused, onReload }: { refused: Refused; onReload?: () => void })`
renders `<p role="alert">{refused.text || SILENT}</p>` and, when `refused.conflict` and `onReload`,
a button "Reload". Internal, not in `index.ts`. Callers: the form (`reload`, which bumps `epoch`),
the moves panel and the delete dialog's text branch (their own member refetch), the composer and
the Download (no `onReload`). The delete dialog's in-use branch stays `InUseList`. Name clashes go:
`common.ts`'s row type becomes `RefusalRow`, `detail.tsx`'s union `DeleteRefusal`.

### D-7 The state's name (DEC-6)

`stateName` moves to `common.ts` and `panels.tsx` imports it. In the detail's `Value`, after an
app viewer (which still wins), a field with `key === "workflow_status"` renders
`stateName(value)`. The header comment of `detail.tsx` names that one toolkit key.

### D-8 Referrers' labels (DEC-7)

`ResourceRoutes` gains optional `referrers` and `content`. After a 409 in-use whose problem lists at
least one referrer, when the class has `referrers`, `useReferrerLabels(c, id, n)` in `hooks.ts`
reads `GET {referrers}?with=label&limit=n` (`n` = referrers listed), key `["rp", c, "referrers",
id, n, params]`. A 409's referrer entry is matched to the read's item on `referrer` (the IRI).
`ReferrerRow`'s text: the matched item's `referrer_label`, else the 409 entry's own
`referrer_label` (never filled today), else class and id, else the IRI.

### D-9 A reference's label (DEC-7)

Each reference in the detail renders a `ReferenceButton` that, when the target is registered and
`useBehaviour().forms` has it, calls `useResource(target, id)` (the cache shared with the target's
detail) and shows `body.label` when it is a string, else the id. Lists and pickers are unchanged.

### D-10 Download (DEC-8)

`Call` in `T/layer.ts` gains `parseAs?: "blob"`. When the class's routes have `content`, the detail shows
"Download". Pressing it, disabled while pending: `guard(GET content, parseAs "blob")`, `orThrow`,
`URL.createObjectURL`, an `<a download={file_name, else id}>` clicked, `revokeObjectURL` in
`finally`. A failure renders `Refusal` with no Reload.

### D-11 Comment metadata and the composer (DEC-9, DEC-13)

`useSubList` also returns `pages`, the page bodies read. `Thread` maps `principal` to
`display_name` over every page's `authors`. Each comment shows the author (the name, else
`creator`), `whenOf(created)`, the audience (`comment_audience` joined by ", ") and the references
(`referenceId` of each). The composer offers one checkbox per role of
`audience_roles ∩ caller_roles` (the first page's), labelled by the role, and a text area
"References (one IRI per line)"; `useComment`'s input gains `comment_audience?` and
`comment_references?`, each sent only when non-empty. Assumed: the field names and `PersonName`
(`principal`, `display_name`) are those of `collaboration-for-clients` D-3; task 2.0 confirms them.

### D-12 Docs

`reference/react-layer.adoc`: `#hooks` (`useRpClient`, `useRefresh`, the keys internal), `#registry`
(`referrers`, `content`), `#live` (the status table), `#detail`, `#panels` (drop "no author and no
time"), `#app-owns`. `howto/react-layer.adoc` `#own-page`: the hook and the helper, no key, no
second client. `:page-checked:` moved on each.

## Algorithm examples

1. (D-5) The service is down for 50 s: tries at 0, 2, 6, 14, 30, 62 s; the last opens, one
   refresh; the next failure waits 2 s again only after that stream received a chunk.
2. (D-5) At 300 s the service closes a stream that sent keep-alives: reconnect at once with
   `Last-Event-ID: <last id>`, no refresh; status `connecting`, then `live`.
3. (D-4) On a page without live refresh, a detail and a list of books are open; a comment on b1
   rereads `["rp","Book","member","b1",…]` and the thread, not the list.
4. (D-7) `review:in_review`, `https://ex.org/wf/review#in_review` and `…/review/in_review` all
   read `in_review`.

## Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Export a query key or document one | `useRefresh` | DEC-2: the shape stays the layer's |
| Invalidate `["rp"]` from a write but delete | D-4's table | #1015 |
| Import `stateName` or `Refusal` from another component | `common.ts`, `refusal.tsx` | the layer's rule in `common.ts`'s header |
| Write a service import other than `from "../rp_service"` | that exact text | `client-for-servers` D-3 rewrites only it |
| Read a reference label in a list or a picker | the detail only | DEC-7 bound |
| Run pytest after a template edit before `make generate` | generate in the worktree first | the freshness plugin stops the run |

## Invariants

| Id | Invariant | Example | Write paths that can break it | Test |
|---|---|---|---|---|
| INV-1 | A successful write refetches every mounted read D-4 names for it | holds: a comment rereads member and thread; breaks: a move with a comment leaves the history's text unread | create: `useCreate`; update: `useMove`, `useComment`; replace: `useReplace`; delete: `useRemove`; bulk or import: none; internal: `useLiveRefresh` | `resources.test.tsx`, one example per write (task 1.3); internal: the existing live case "rereads the layer's data on an event but not the behaviour files" |
| INV-2 | No write, refresh or event rereads the behaviour files | holds: a delete refetches lists, not `shapes.ttl`; breaks: `refresh("behaviour")` matches `["rp","behaviour"]` | create, update, replace, delete: the five writes; bulk or import: `refresh(c, id?)`; internal: a live event | one property over the five writes and `refresh` (task 1.3); internal: the existing live case above |
| INV-3 | At most one stream request is open per mount, none after unmount | holds: a clean end opens one new request; breaks: a pending retry fires beside an immediate reconnect | create: mount; update: reconnect after a clean end; replace: a new `events` URL (the effect aborts the old); delete: unmount; bulk or import: none; internal: the backoff timer | `live.test.ts`, one example per path (task 1.4); delete: the existing "aborts the request when the component unmounts" |
| INV-4 | Each object URL the detail makes is revoked once | holds: saved, then revoked; breaks: the click throws and the URL stays | create: Download; update: none; replace: none; delete: none; bulk or import: none; internal: none | `detail.test.tsx`, a saved and a failing click (task 2.4) |

INV-4: a second click cannot replace a live URL, because the button is disabled while pending.

## Error matrix

| Failure | Detected by | Response | Fallback |
|---|---|---|---|
| stream fetch rejects, or answers non-OK but 401 (503, 403, 404) | `catch`, `!response.ok` | `connecting`, retry after `delay` (D-5) | none: retries while the page is open (RISK-4) |
| 401 on connect | status | `offline`, no retry | the app's sign-in |
| clean end after a chunk (300 s close, access gone mid-stream) | `done`, `got` | reconnect at once, no refresh | the reconnect's answer decides |
| clean end with nothing received | `done`, not `got` | a failure (DEC-12) | backoff |
| replay window lost | the service's `reset` event | refreshes as any event does | none |
| `refresh("behaviour")` | predicate | matches nothing | none |
| a deleted member's read refetched before `onDeleted` | 404 | as today (the page navigates) | none |
| reference target forbidden, missing or without a shape | `useResource` error; `forms` | the id, no alert | none |
| referrers read refused (400 over the page limit, 403) or no `referrers` route | query error; route absent | class and id | the IRI |
| download 403, 404, network | `ApiError` | `Refusal`, no Reload; no URL made | none |
| thread page without `authors` or roles (port down, older service) | absent or empty | creator IRI; no audience picker, no `comment_audience` | none |
| an app viewer for `workflow_status` | `renderers.byViewer` | the app's viewer | none |
| a refetch (event or `refresh`) while a form is open | the form's `epoch` | the form keeps its opened body (DD-12 C), unchanged | Reload |

## Risks / Trade-offs

- **RISK-1, a narrowed write leaves a read stale** (medium, a wrong screen). A read D-4 does not name
  changes, such as a cascade on replace. Mitigation: a test per write first (task 1.3); live pages
  still refetch everything on the event (DEC-3, Q-6).
- **RISK-2, `client-for-servers` lands otherwise.** Task 1.0 re-grounds D-1's table; drift goes to
  the planner.
- **RISK-3, stage 2's fields differ from `collaboration-for-clients` D-3.** Task 2.0 re-grounds D-11.
- **RISK-4, no attempt cap.** A page whose access is gone retries once a minute (403). Accepted
  (Q-3).
- **RISK-5, N reads for N references** on one detail. Bounded by DEC-7; Q-2 (b) stays open.
- **RISK-6, the `ui` lane reads the CURIE.** `tests/integration/ui/steps.py` `status()` matches
  `:{state}$`; task 1.7 changes it.

## Tests moved or rewritten

| Test | Change | Lane that runs it | What it still proves |
|---|---|---|---|
| `live.test.ts` "retries once after 2 seconds with the last event id, then goes offline" | rewritten (DEC-10): a clean end after a chunk reconnects at once | `client` (`test_react_layer.py`) | `Last-Event-ID` is sent on resume |
| `live.test.ts` "goes offline after a second failure of a stream that never opened, with no Last-Event-ID" | rewritten: backs off 2, 4, 8 s and stays `connecting` | `client` | no `Last-Event-ID` before an event |
| `tests/integration/ui/steps.py` `status()` | matches the name exactly | `ui` (`make test-ui`) | each move shows the new state in `test_review_story.py` |

## Open Questions

None for delivery. Stage 2's wait is the owner's decision of 2026-12-19 (proposal).
