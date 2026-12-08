# Friction (what the builders had to look up, guess or work around)

One line each: page or step, what, where it was found (or that it could not be).

## Gathered (task 3.6)

The lines below, grouped by cause. Each group names its lines (by task and page) and what answers it.

- **Missing layer API: the typed client.** 3.3 ScanUpload.tsx (own `createRpClient`), 3.5
  Export.tsx (a second client and token reader), 3.4 Assignees.tsx (same). Answer: open issue "A
  hook that gives the provider's typed client".
- **Missing layer API: a file's content.** 3.3 Scan detail (no link to `GET .../content`;
  bespoke `ScanContent`), 3.3 ScanContent (a blob fetch, since a link cannot carry the token).
  Answer: open issue "A file's content in `ResourceDetail`" (DD-12).
- **Missing layer API: assignees.** 3.4 Assignees.tsx (no `assignments` or `assignees` key in
  `ResourceRoutes`; the current assignees read from the last assignment; a query key copied from
  `panels.tsx`; a principal IRI typed by hand). Answer: none in this change: assignee editing is
  page code by DEC-3 and a no-go; counted in the ledger (S4, 60 lines).
- **Missing layer API: other.** 3.3 ScanUpload.tsx (no reference picker outside a form; plain
  `<select>`), 3.5 Export.tsx (no export component, a no-go; the file name built by the page).
  Answer: none; page code by DEC-3, counted in the ledger.
- **Labels not served.** 3.2 ResourceDetail and the delete dialog, 3.3 Scan detail (a reference
  or referrer named by its id); 3.4 "Still showing" (the state as a CURIE). Answer: open issues "A
  reference's label ..." (DD-10) and "A workflow state's label in the detail".
- **Not documented.** 3.2 main.tsx (the provider's props, `baseUrl`, stable props), resources.ts
  (literal paths, sub-resource keys), pages.tsx (no heading or navigation, a class's URL segment,
  `onOpen`, a second `useResource`), Layout.tsx (where `useLiveRefresh` sits), ResourceForm (a
  field's accessible name); 3.3 ScanUpload.tsx (`ApiError.problem?.detail`); 3.5 Export.tsx (a
  download from a browser), Filter (the input's and button's names). Answer: task 3.7's
  `reference/react-layer.adoc` and `howto/react-layer.adoc`, written from this log (DD-11).
- **Defects fixed (DD-12).** 3.5 and 3.4 Moves panel (the CURIE state, A), 3.4 S3 (an
  assignee's comment refused, B), 3.5 Moves panel (no box for an optional comment, E), 3.5 History
  panel (no move comment, D). C (an edit form taking a refetched version) was seen in the TC-3.3-3
  runs, not logged here. Each fixed with a test failing first.
- **The app's address.** 3.2 `/app/` (no tenant picker). Answer: DD-10, the journeys open
  `/app/libraries/{t}/`.
- **Test craft, no layer cause.** 3.2 index.html; 3.3 Probes, the `<select>` name, `to_have_url`;
  3.4 tests and CHK-148; 3.5 Live refresh (no work needed). Answer: none needed.

## Task 3.2 (the app and S1)

- main.tsx: how to mount the provider and which props it takes: read `rp_react/resources.tsx` (`RpLayerProps`); no public doc page describes it yet.
- main.tsx: `baseUrl` is where `shapes.ttl`, `context.jsonld` and `workflows.json` are read; guessed `location.origin` (the toy serves them at the root) after reading `loadBehaviour` in `resources.tsx`.
- main.tsx: `params`, `renderers` and `resources` must be memoised or stable; found in the brief, not in a doc.
- resources.ts: `defineResources<paths>` needs literal path strings: a template literal (`${library}/books`) fails type checking; found by trying it.
- resources.ts: which sub-resource keys (`comments`, `transitions`) a class takes: read `ResourceRoutes`; the golden OpenAPI lists which classes have the routes.
- pages.tsx: the layer renders no page heading, no "New" link and no navigation; the app writes each `<h1>` (found by running the page under axe and by reading the components).
- pages.tsx: the URL segment of a class (`books`) is not a class name (`Book`); the app derives it from the collection path of the registry (guess; no doc).
- pages.tsx: `onOpen(className, id)` gives a class name; the app maps it back to a URL segment (same guess).
- pages.tsx: the heading of a detail needs the member's label, so the app calls `useResource` a second time (same query key, one request); not documented that this is safe.
- Layout.tsx: `useLiveRefresh()` must sit inside `RpLayerProvider` and a `QueryClientProvider`; found in `live.ts`.
- ResourceDetail: a reference (the sequel of a book) shows as a button named by the id of the target, not its label; the toy test asserts a button, not a name. Could not find a way to give a label through the public API.
- Delete dialog (in-use refusal): the referrers are named `Book <id>` because the service gives no label (design DD-5); the test counts buttons named `Book ...`.
- ResourceForm: the sequel field's accessible name is its title ("Sequel of"), from the `<label>`; guessed `Search Sequel of` first (aria-label in the multi-valued case only), found by dumping the form's HTML.
- `/app/`: the app has no way to know the tenant, so the journeys open `/app/libraries/{t}/`; the spec's "open `/app/`" is read as the library's root (open question for the lead).
- index.html: the 3.1 stub held an `<h1>`; test_lane.py asserted it, so it now asserts `id="root"`.

## 3.3 (S2)

- ScanUpload.tsx: how to upload a file: `howto/typescript-client.adoc#upload` and `upload()` in `rp_client.ts`; the layer has no upload hook, so the page makes its own `createRpClient` (main.tsx's `client` is not exported; no layer hook gives the provider's client).
- ScanUpload.tsx: `scan_of` takes the book's `id` (IRI), not the route id: the doc says so; `useResourceList("Book")` items carry `id`.
- ScanUpload.tsx: no layer component picks a reference outside a `ResourceForm`; wrote a plain `<select>` of books (workaround, a vibe-coder would too).
- ScanUpload.tsx: `ApiError.problem?.detail` for a refusal message: read `rp_client.ts`; `libraryPath` imported from `pages.tsx` (app file).
- Scan detail: the layer's detail offers no file content (`ResourceDetail` shows name and size, no link to `GET .../content`); worked around with a "Content" detail link in main.tsx and a bespoke `ScanContent` page (blob URL download, ~25 lines). Upstream finding, ours.
- ScanContent: `parseAs: "blob"` and the token middleware are in the docs; an `<a href>` to the content route cannot carry the bearer token, hence the blob fetch.
- Probes (CHK-148): editing `src/domain/generated/**` stops pytest at once ("generated code is not fresh"), so the element-removal probe for the layer's messages was done by rewriting the served bundle in a Playwright route instead.
- Scan detail: `scan_of` is a button named by the book's id, not its label (as in 3.2); the test counts the button.
- Test: the accessible name of a `<select>` inside a `<label>` includes its options once loaded, so `get_by_label("Scan of", exact=True)` found nothing; matched by regex prefix (found by failing).
- Test: `expect(page).to_have_url` takes a string or regex only, not a callable.

## 3.5 (S5, S6)

- Export.tsx: how to download the archive: found `GET /libraries/{t}/dump` in the golden OpenAPI (summary and `Content-Disposition` header); no how-to for a browser, so `parseAs: "blob"` and an `<a download>` were guessed.
- Export.tsx: the layer exports no hook for the typed client, so the page builds a second `createRpClient` with its own copy of the token reader (same code as `main.tsx`); could not find a way to reach the provider's client.
- Export.tsx: the file name is built as `<t>.tar.gz` by the page; the `Content-Disposition` header is not readable through the typed client without more code, so it was not used.
- Moves panel: the detail shows the state as `review:in_review` and the panel compares `lastSegment` (split on `/` and `#`) with the edge's `in_review`, so NO move is offered to anyone (librarian, assigned reviewer); found by an aria snapshot of the page. Worked around by making the moves through the API; upstream finding. Fixed by DD-12 A: the moves now go through the screens.
- Moves panel: an optional comment cannot be sent from the UI: the textarea shows only on an edge with `comment_required`, so "accepts with `fine`" is made through the API (`POST .../transitions`). Fixed by DD-12 E: every move offers "Comment for <state>".
- History panel: it shows `body_value`, but the served move carries `transition_comment` (a comment IRI) and no text, so "please review" and "fine" never show; found by reading the served answer. The test xfails at that point. Fixed by DD-12 D: the history shows the comments; the xfail is gone.
- Live refresh: worked with no work in the app (`Layout` calls `useLiveRefresh`); the retrying `expect` sufficed.
- Filter: the list's "Label contains" input and its Apply button were found from the aria names in `list.tsx`'s tests, not a doc.

## 3.4 (S3, S4)

- Assignees.tsx: no hook in `rp_react/index.ts` gives the typed client (`useLayer` is not exported), so the page builds a second `createRpClient<paths>` with the same token lines as `main.tsx`.
- Assignees.tsx: the registry takes no `assignments` or `assignees` key (`ResourceRoutes`), so the page calls both paths by hand and reads the current assignees from the last `assignments` entry (guess: the book's `assigned_to` is read-only, the history is the source the brief named).
- Assignees.tsx: the PUT needs the book's version for `If-Match`; taken from `useResource("Book", id).version`, found by reading `hooks.ts`; after the PUT the page invalidates `["rp", "Book", "member", id]`, a query key read from `panels.tsx` (not documented, not exported).
- Assignees.tsx: the form of an assignee is a principal IRI typed by hand (no list of principals is served); one per line, a guess.
- S4: the book's `workflow_status` is served as the CURIE `review:draft`; `Transitions` compares the edge's `from_state` (`draft`) to the part after the last `/` or `#`, so it keeps `review:draft` and offers no move to anyone (found by dumping the page). No way round it through the public API.
- S3: an assignee holding `annotate` on a book (`Allowed-Actions: read, annotate`, `Held-Roles: reader,reviewer`) is answered 403 by `POST .../comments`, the librarian 201; the Discussion panel shows "You may not comment here." (found by calling the API as reviewer-a).
- tests: `Run.page(who)` opens a page per person at the book's URL; the journeys wait on the "Workflow" region, since the moves render after the read.
- Fixed by DD-12 A: the CURIE `review:draft` no longer hides the moves; the moves panel offers them to the assigned reviewer.
- Fixed by DD-12 B: an assignee holding `annotate` may post a comment; the "You may not comment here." panel is gone for reviewer A.
- Still showing: the detail's "Workflow status" field displays the CURIE (`review:in_review`), so the journeys match the state with an optional prefix (`state()` in `test_s4_decide.py`).
- CHK-148 (3.4): each scenario fails when its first `Then` element is removed (bundle rewrite in a `page.route`: the comment text, the `Move to` labels, the "No move is open to you." line) and when every API fetch answers 500. The detail's state text has no string in the bundle to remove, so the first scenario was broken through the `Move to` label (its `When`).
