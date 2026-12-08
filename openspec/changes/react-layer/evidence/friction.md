# Friction (what the builders had to look up, guess or work around)

One line each: page or step, what, where it was found (or that it could not be).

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
