<!-- Parent EPIC: react-layer-follow-ups (proposal.md). Derived 2026-12-09 on develop 30af2515d. -->

# Design: the React layer's follow-ups

## Context

`rdf_persistence_generation/templates/typescript/rp_react/` (`T/`) on develop `30af2515d` equals the anchors' `42ae138eb`; the anchors of
[inputs/anchors.md](inputs/anchors.md) into `T/` hold. Lines below are as on `30af2515d`. Drift and findings:

- The how-to's key text moved: `howto/react-layer.adoc:241-246` (§ 7, `#own-page`), not 217-222.

- Loose anchors: `ScanContent` is `ScanUpload.tsx:13-35`; `T/layer.ts:24-41` is `RpClient` (24-29)
  and `byTemplate` (37-41).
- W10-1 (`fix/react-layer-small`, unmerged) shifts `T/detail.tsx` `Value` by 4 lines and edits
  `T/panels.tsx:127`, `T/routes.ts` `itemId`, `T/common.ts`, `T/fields.tsx` `RefSearch`,
  `ScanContent` and the reference's detail and panels text.
- A mid-stream access loss ends the stream cleanly (`event_stream.py:85-86`; the 200 is already
  sent); the reconnect meets the gate (401, 403 or 404). A lost replay window sends `RESET` as an
  event (`sse.py:42-44`), which already refreshes.
- `live.test.ts:118,137` assert one retry, then `offline`: DEC-4 replaces that (§ Tests moved).
- The layer's delete is a plain `DELETE`; `delete_cascade` runs on the cascade route only
  (`reference_collections.py:207-218`). DEC-3's cascade reason does not arise; Q-5 (a) stands.
- Keys: lists `["rp", c, "list", …]` (`T/hooks.ts:69`), member `["rp", c, "member", id, …]` (`:101`),
  sub-lists `["rp", c, "comments"|"transitions", id, …]` (`:161`), `["rp", "behaviour"]`.
- `useSubList` keeps items only (`T/hooks.ts:163-171`): a `ThreadPage`'s other fields are lost.
- A move with a comment posts it to the thread (`from_state_iri`,
  `tests/fixtures/library/golden/served_typescript/rp_discussion.ts:77-80`);
  the history reads its text there (`T/panels.tsx:76-80`).
- UI lane (`tests/integration/ui/`): s1 names referrers `^Book ` (`test_s1_screens.py:168-177`);
  s3 counts the Discussion's `listitem`s (`test_s3_discuss.py:76-77`); s4's `state()` takes the bare name.

## Decisions

### D-1 One client, one refresh, keys in one module (DEC-2)

- `Layer` gains `typed: unknown`, the client as given; `useRpClient<P extends object>():
  Client<P, JsonMedia>` (`T/layer.ts`) returns it, cast (documented: `P` is the app's `paths`).
- `T/hooks.ts` alone builds keys: `listKey(c)`, `memberKey(c, id)`, `subKey(c, name, id)`,
  `classKey(c)`, and `butBehaviour`, the predicate of `T/live.ts:46`. `T/behaviour.ts`, `T/live.ts`
  and the three Reload buttons import them; no other file writes `"rp"`.
- `useRefresh()` gives `refresh(className, id?): Promise<void>`: no `id`, `classKey`; an `id`, the
  member and its sub-lists (`key[1] = c`, `key[3] = id`, `key[2] ≠ "list"`). An unknown class: nothing.
- `T/index.ts` exports both. The fixture's `Assignees`, `ScanContent`, `ScanUpload` and `Export`
  use `useRpClient<paths>()`; `Assignees` calls `refresh("Book", id)`; its `client` and `save` tags stay.

### D-2 What each write refreshes (DEC-3)

`useWrite` takes `refreshes(input)`, the filters it invalidates on success, awaited together.

| Write | Refreshes |
|---|---|
| create | the class's lists |
| replace | the class's lists; the member |
| move | the member, its `transitions` and `comments`; the class's lists |
| comment | the member and its `comments` |
| delete | every read but the behaviour files (`["rp"]`, `butBehaviour`) |

The move's `comments`: the thread holds the move's comment (Context), a change DEC-3 covers. Live
refresh is unchanged (Q-6).

### D-3 Reconnect with a growing delay (DEC-4)

`failures` counts attempts failed in a row; `delay = min(2000 · 2^(failures−1), 60000)` ms: 2, 4,
8, 16, 32, 60, 60 s. Every attempt sends `Last-Event-ID` once an id was seen.

| Event | Then | Status | Refresh |
|---|---|---|---|
| answer 401 | stop | `offline` | no |
| answer OK | read | `live` | no |
| open 1 s, or an event read | `failures = 0` | `live` | once if `failures` was > 0 |
| fetch or read throws; non-OK (not 401) or no body | `failures += 1`; wait `delay` | `connecting` | no |
| clean end, stream open ≥ 1 s | connect at once | `connecting` | no |
| clean end under 1 s | as a failure | `connecting` | no |
| unmount | abort, clear both timers | none | no |

The refresh is `butBehaviour`, debounced as an event's. The 1 s rule refines DEC-4: a proxy that
answers 200 and closes would else loop with no delay; resetting only after 1 s keeps its delay
growing and its reads unrefreshed (owner, 2026-12-09, (a)).

### D-4 One `Refusal` component (DEC-5)

New `T/refusal.tsx`: `Refusal({ text, conflict, onReload? })` renders `<p role="alert">` (`text`,
else `SILENT`) and Reload when `conflict` and `onReload`. Not in `T/index.ts`. Form: its `reload`
(refetch, `epoch`). Moves: refetch the member. Delete dialog: a text refusal (its 403 text kept)
is `<Refusal … onReload={reload}>`, an in-use one `InUseList`, unchanged; its type becomes `DeleteRefusal`; `T/common.ts`'s private `Refusal` becomes `RefusalRule`. Composer:
its 403 text, no `onReload`.

### D-5 The state's name in the detail (DEC-6)

`stateName` moves to `T/common.ts`. `Value` shows `stateName(value)` for `field.key ===
"workflow_status"` when no app viewer applies; an empty name falls back to `asText`. The comment at
`T/detail.tsx:16-18` says `workflow_status` is the one key named. The form is unchanged.

### D-6 Labels from reads that exist (DEC-7)

- `ResourceRoutes.referrers?`. After an in-use 409 naming referrers, when the class has
  `referrers`: one `GET {referrers}?with=label&limit=n`, `n` the problem's referrer items, at most
  200 (both lists hold one item per referrer and slot, sorted by IRI, so the page covers the named
  ones), guarded, kept in the dialog's state. Row text: `referrer_label`, else the read's label by
  IRI, else `<class> <id>`, else the IRI.
- `ReferenceButton({ target, id })` reads `useResource(target, id)` when the behaviour files give
  `target` a shape (else `useRoutes` throws): `body.label` when a string, else the id (loading,
  error, no shape). Only in `ResourceDetail`.

### D-7 Download through the provider's client (DEC-8)

`ResourceRoutes.content?`; `Call` gains `parseAs?: "blob"`. With `content`, the detail shows
Download, disabled while fetching: guarded `GET … { parseAs: "blob" }`, `orThrow`, an object URL,
an `a` whose `download` is `body.file_name` (a string) else the id, appended, clicked, removed;
`URL.revokeObjectURL` in `finally` (`Export.tsx:24-27` makes, clicks and revokes the same way,
the revoke inline). A refusal: `<p role="alert">` with the
problem's title, else `SILENT`. The toy's `Scan` gains `content`.

### D-8 Who said what, when, to whom (DEC-9)

- `useSubList` returns `pages` beside `items`. `Thread`: `authors` merged over pages (principal to
  name); `audience_roles` and `caller_roles` from the first; each absent is `[]`.
- Each comment's one `li`, inline text only: author (name, else `creator`, else nothing), time
  (`whenOf(created)`), text, `to: <roles>` when it has an audience, `refers to: <ids>` (`itemId`, no
  label read), Reply.
- Composer: a checkbox per role of `audience_roles ∩ caller_roles`, sorted; none checked sends no
  `comment_audience`. "Refer to": a select of the registered classes and `RefSearch` (exported from
  `T/fields.tsx`, not the index) given the `Field` `{ key: "comment_references", path:
  "comment_references", title: "Refer to", order: 0, kind: "reference", target: <class>, required:
  false, multiple: true, minCount: 0, readOnly: false }`; its picked IRIs are
  `comment_references`, kept across a change of class. Post clears both.
  `useComment`'s input gains both keys.

## Algorithm / approach

### Worked example: a lost stream

Live at 0 s. At 100 s the read throws: `connecting`; tries at 102 (fails), 106 (fails), 114 s
(OK): `live`; at 115 s, open 1 s: one refresh, `failures = 0`. At 414 s the service ends it cleanly (300 s lifetime):
reconnect at once with `Last-Event-ID`, no refresh.

### Worked example: a thread page

c1 by p1 to `reviewer`; c2 by p2 refers to `…/books/b2`. `authors = [{p1, "Ada"}]`,
`audience_roles = [librarian, owner, reviewer]`, `caller_roles = [reviewer]`. Items: "Ada · <time>
· Looks good · to: reviewer"; "<p2's IRI> · <time> · See this · refers to: b2". One checkbox,
`reviewer`.

### Anti-patterns

- A `"rp"` key outside `T/hooks.ts`, or in an app page: use `useRefresh` (D-1).
- A write, reconnect or refresh helper that rereads the behaviour files: an open form closes.
- A label read in a list, picker or comment (DEC-7 bound): one read per target, detail only.
- A nested list in a comment's `li`: s3 counts `listitem`s. Use inline text.
- An import of `rp_service` or `rp_client` not written `from "../rp_service"` or
  `"../rp_client"`: `client-for-servers` rewrites that exact text.
- An existing conflict test edited to pass: only the tests of § Tests moved change.

## Error matrix

| # | Where | Condition | Response |
|---|---|---|---|
| E1 | `refresh` | class not registered, or no read cached | nothing refreshed; resolves |
| E2 | a write | its refetch fails | the read shows its error, as today; the write resolves |
| E3 | delete | the deleted member's detail still mounted | its read answers 404 until `onDeleted`, as today |
| E4 | stream | 401 on any attempt | `offline`; no retry |
| E5 | stream | 403, 404, 5xx or network | back off, no cap (RISK-6) |
| E6 | stream | 200, then a clean end under 1 s | a failure: back off |
| E7 | stream | `RESET` (replay window lost) | refresh, as any event |
| E8 | delete dialog | no `referrers` route, or its read fails | fallback text; no alert |
| E9 | reference button | target loading, 403, 404, or no shape | the id; no alert |
| E10 | Download | 403, 404, 5xx, network | alert with the title or `SILENT`; no URL made |
| E11 | Download | the click throws after the URL is made | revoked in `finally` |
| E12 | thread | page without `authors` or roles (old service) | `creator` IRI; no audience control |
| E13 | composer | `audience_roles ∩ caller_roles` empty | no audience control; none sent |
| E14 | composer | post refused | 403: "You may not comment here."; else `refusalOf`; no Reload |

## Risks / Trade-offs

- **RISK-1 W10-1 edits the same templates.** High. Stage 1 waits for its merge; task 1.0 re-reads.
- **RISK-2 `client-for-servers` moves `rp_react/`.** Medium. Rebase (DEC-1); imports as the anti-pattern.
- **RISK-3 Thread field names change in `collaboration-for-clients` s2.** Low. Task 2.0 re-reads.
- **RISK-4 A narrowed refresh leaves a read stale.** One test per write kind (task 1.2).
- **RISK-5 One read per reference target.** Accepted (Q-2 a); Q-2 (b) if a detail proves slow.
- **RISK-6 A 403 on reconnect retries each minute for ever.** Accepted: DEC-4 ends on 401 only.
- **RISK-7 Template edits are generator inputs:** manifests and the toy's copy conflict on merge;
  the lead runs `make generate` after each wave.

## Tests moved or rewritten

| Test | Lane | Change | Still proves |
|---|---|---|---|
| `live.test.ts:118` (TC-2.6-6) | client | to D-3's delays | `Last-Event-ID` on resume |
| `live.test.ts:137` | client | to D-3's delays | no `Last-Event-ID` before an event |
| `test_s1_screens.py` `_dialog`, its `s1_screens.feature` step | ui | names by label | two referrers, each opens its detail |

For the two `live.test.ts` rows, DEC-4 supersedes the EPIC's "live tests unchanged" success line
(owner, 2026-12-09). The rest runs unchanged, the conflict tests (`form.test.tsx:251,289-318`, `detail.test.tsx:277-290`,
`panels.test.tsx:219-228`) and `resources.test.tsx:313` among them.

## Open Questions

None. Q-1 to Q-6 answered (a), 2026-12-08 ([proposal.md#open-questions-for-the-owner-one-round](proposal.md#open-questions-for-the-owner-one-round)).
