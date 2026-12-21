# Anchors on develop (2026-12-08, commit 42ae138eb)

Read by three read-only explorers for the shaping lead; the load-bearing claims were checked by
the lead. `T` = `rdf_persistence_generation/templates/typescript/rp_react/`; component tests (Vitest)
live in `tests/fixtures/library/web/src/layer-tests/`; generator tests in
`tests/generator/unit/test_react_layer_module.py` and `tests/integration/client/test_react_layer.py`.

## #1008 comment author, time, audience, references

- The panel shows `body_value` and Reply only (`T/panels.tsx:200-207`); the composer sends
  `body_value` and `replies_to` (`T/panels.tsx:188`).
- Already served on each comment, no server change: `creator` (an IRI), `created`,
  `comment_audience`, `comment_references` (golden `served_typescript/rp_discussion.ts:72-88`). The
  POST already accepts audience and references (`CommentRequest`, golden `rp_service.ts:786-798`;
  `thread_routes.py:122-123,133-134`).
- Needs `collaboration-for-clients` stage 2 (not started): `ThreadPage` gains `authors`
  (`PersonName` per creator), `audience_roles`, `caller_roles` (its design.md:57-71, tasks 2.1-2.2).
  Its task 2.4 says to open an issue for exactly this panel (`audience_roles ∩ caller_roles`):
  #1008 is that issue.
- The archived `react-layer` note "the service serves no author or time" is wrong: `creator` and
  `created` are served.
- The composer renders a fourth refusal of its own, without Reload (`T/panels.tsx:183,192,223`).

## #1009 labels for references and referrers

- The delete dialog already prefers `referrer_label` (`T/detail.tsx:120`, test
  `detail.test.tsx:251`), but `in_use_problem` never fills it (`rdf_persistence/api/entrypoints/problems.py:205-222`);
  `InUse` carries triples only (`rdf_persistence/core/domain/exceptions.py:123-136`).
- `GET …/referrers?with=label` exists and is tested (`reach_api.py:103-139`, `reach_queries.py:100-115`;
  `tests/feature/test_referrer_labels.py`, `tests/unit/api/test_referrers_route.py`).
- `ResourceRoutes` has `collection`, `member`, optional `comments`, `transitions`; no `referrers`,
  no `content` (`T/routes.ts:5-10`).
- The detail's reference button renders the id (`T/detail.tsx:61-80`, `T/common.ts:28-33`); the
  member body carries only `@id`; no read returns labels by IRI. Labels there mean one read per
  target (N+1) or a new server read.
- Overlap with `delete-with-referenced`: small (which referrers remain, not the 409 shape); a
  server-side label in `InUse` would touch the same guard.

## #1011 a file's content from the detail

- `ResourceDetail` has no file handling; `file_name` and `byte_size` render as ordinary fields
  (`T/detail.tsx:54-83`).
- `GET {member}/content` is served (`rdf_persistence/api/entrypoints/file_routes.py:104-124`;
  `Content-Disposition: attachment` at `:51`).
- The token is added by openapi-fetch middleware (`rp_client.ts.jinja:22-35`); the client is
  typed `JsonMedia` (`:6`), so a download needs `parseAs: "blob"`.
- The fixture app's `ScanContent` (`tests/fixtures/library/web/src/app/ScanUpload.tsx` ~L20)
  already fetches a blob and makes an object URL: the "every app writes its own" case.
- `file-routes-per-class`: `…/content` stays (its design.md:200); D-3 lets a deployment decline
  file routes per class, so the layer must not assume `content` on every file class.

## #1012 typed client and invalidate helper

- The provider keeps a narrowed client (`byTemplate`, `T/provider.tsx:67`, `T/layer.ts:24-41`);
  the typed `Client<P>` is dropped; the token sits in context (`T/layer.ts:48`).
- Query keys built in: `T/hooks.ts:69` (lists), `:101` (members), `:161` (threads, histories),
  `T/behaviour.ts:56`, the Reload buttons (`T/detail.tsx:177`, `T/form.tsx:211`,
  `T/panels.tsx:121`), live refresh (`T/live.ts:46`). `T/index.ts` exports none of them.
- The keys are documented as the app's way to refresh: `docs/modules/ROOT/pages/reference/react-layer.adoc:435`,
  `howto/react-layer.adoc:217-221` ("the provider does not hand its own out").
- The fixture app builds a second client (`Assignees.tsx:10`, `ScanUpload.tsx:10`, `Export.tsx:7`)
  and copies a key (`Assignees.tsx:53`).
- `client-for-servers` edits `rp_client.ts.jinja` and moves `rp_react/` (its DEC-1); no hook
  overlap, but rebase order matters.

## #1015 narrow what a write refreshes

- Every write goes through `useWrite`, which invalidates `["rp", className]` (`T/hooks.ts:189-199`):
  create, replace, delete, move, comment.
- A comment must refresh the member and its thread (`["rp", class, "comments", …]`); a move the
  member, its history and, since lists can filter by state, the lists. No test checks thread or
  history refresh today.
- A successful delete had no blocking referrers; what it can change in other classes is a
  reference-collection cascade (`reference_collections.py:207-239`); the client does not know
  those classes without the shapes. Reference pickers read the target's list
  (`T/fields.tsx:217`).
- Test pattern: `resources.test.tsx:313` ("invalidates the class's queries").

## #1017 live refresh with backoff

- `RETRY_MS = 2000`, one retry then `offline` (`T/live.ts:14,50-59`); a 401 goes offline at once
  (`:69-72`); `Last-Event-ID` is sent on resume (`:67`).
- Server: `{tenant}/{t}/rp-events` (`sse.py:53-115`), replay within `resume_window_seconds`
  (7 days); each stream ends after `max_lifetime_seconds`, 300 s by default, so the client
  reconnects with a fresh token (`sse.py:65`, `rp_api_settings.py:53-56`).
- So "refresh once on reconnect" must not fire after the routine 300 s close, only after a
  reconnect that followed a failure (or a lost replay window).
- Not checked: what a mid-stream access failure sends (401 or a plain close).
- Tests: `live.test.ts` (fake timers, `openStream`, spy on `invalidateQueries`; cases at 118,
  137, 159, 168).

## #1018 one refusal and Reload component

- Three renderings: form (`T/form.tsx:209-213,224-225,260-265`, its Reload also bumps `epoch`),
  moves panel (`T/panels.tsx:119-122,146-155`), delete dialog (`T/detail.tsx:145-153,175-192`, with
  an in-use branch and its own 403 text). Shared logic: `refusalOf`, `Refused` (`T/common.ts:85-115`).
- Tests that must pass unchanged: `form.test.tsx:251,289-318`, `detail.test.tsx:277-290`,
  `panels.test.tsx:219-228`.

## #1022 a workflow state's name

- The detail renders by field kind and falls back to `asText` (`T/detail.tsx:81-82`); the slot is
  `ADMS:status`, `range: uri`, compacted to a CURIE (`rp_workflow.yaml:223-227`).
- `stateName` (IRI, fragment, CURIE) exists but is private to `T/panels.tsx:23-24`; workflows
  come from `workflows.json` through `useBehaviour`.
- No state label exists: `workflow_states` is a list of names. "Its label" needs a model change.
- The detail names no key (`T/detail.tsx:16-18`): how it recognises the status field is open.
