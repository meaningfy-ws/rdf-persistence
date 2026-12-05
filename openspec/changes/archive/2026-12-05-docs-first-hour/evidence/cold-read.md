# Cold reads

A fresh agent given only the built pages, an empty folder, Python, uv, git, curl and the network,
carrying the page out as written (`technical-writing` cold reader). These are the stage's review
reads; the owner's M1 to M4 of `features/docs_first_hour_manual.feature` are run at acceptance.

## Stage 1: `tutorials/first-api.adoc`

Pages given: the built `index.html` and `tutorials/first-api.html`. The toolkit came from GitHub at
tag `v0.28.0`, as the page pins it.

### Read 1 (2026-12-04, site built from `308265f1e`)

Reached create and read over HTTP and the OpenAPI page. Stuck points, each fixed in `504b1c3f6`:

| # | Where | What the reader met | Fix |
|---|---|---|---|
| 1 | step 6 log, step 7 | `a pending activity cannot be decoded; marked failed` and a `LookupError` traceback on every write | the model imports `rp_provenance` (D-19); toolkit gap logged as an open issue |
| 2 | 2. Write the model | the model shown only in pieces; order and the place of `slots:` guessed | the whole file shown once after the pieces |
| 3 | 5. Write the service | "starts with a one-line docstring, not repeated here": a line to invent | the docstring inside the `setup` tag |
| 4 | 3. Generate the code | `__init__.py` rendered as "init.py" | escaped as `+__init__.py+` |

Also: the reader's uv picked Python 3.13; the page now says "3.12 or later".

### Read 2 (2026-12-04, site built from `504b1c3f6`, a fresh agent)

Result: yes. Every step ran as written and nothing was guessed: `POST /libraries` 201,
`POST …/books` 201, `GET` the book 200 with `label` and `authors`, no token 401, `/docs` 200;
step 7 printed exactly the three lines the page shows, stderr empty; the server log holds INFO lines
only. No stuck point left.

Minor confusions noted, not changed (the page is right as written): where in `pyproject.toml` the
`[tool.rp-generate]` table goes (any order is valid TOML); the 401 body's shape is not described.

## Stage 2: `index.adoc` and `howto/index.adoc`

Two fresh agents, each given one built page (site built from `84cde3f98` in a clone under `temp/`)
and allowed to follow its links to the first screen of the target. Each carried out reader tasks
taken from what the page promises. Navigation pages, so "carry out" means reaching the right page.

### `index.adoc` (2026-12-04)

Four tasks (build an app over HTTP today; call the API from a front end and find a Python name; fix
the toolkit and find why a choice was made; the kinds of page and the old study): **stuck 0**, 7
hesitations. Fixed in the fix pass (D-24): the HTTP API link first in the team door; the four-kinds
sentence names Explanation and Contribute. Not changed: door names by role, not by goal (D-7 sets
them); the Reference page opens on `rp-generate` (stage 3 splits that page); the decision log is
not named on the start page (it joins the Archive in stage 4); `user-manual/`, `user-guide/` in the
built folder are the redirect stubs.

### `howto/index.adoc` (2026-12-04)

Five tasks (plan the build; find "step 8"; the decision before first start; back up a tenant and
comment on a resource; what is missing): **stuck 0**, 8 hesitations. Fixed (D-24): step 14's
"before steps 9 and 12" said once, in the note. Not changed: the list in the manual's order, not
time order (D-8, the step numbers other pages cite); two steps per page for 1–2 and 5–6 (the
manual's); step 7 and the capability column (the manual's and the guides' text, moved not
rewritten); the toy-library paths (the stage 4 page check); the "stray links" at the foot are
Antora's previous and next links.

## Stage 3: the split how-to pages

Four fresh agents, each given one built page (site built from `1c9b483c3` in a clone under
`temp/`), the split how-tos whose remaining text changed shape most, with leave to follow links to
the reference pages. Three reader tasks each, taken from what the page promises.

### `howto/settings.adoc` (2026-12-04)

Raise a timeout and lower the root limit; read the values from the environment; replace an old
`retention=`: **stuck 0**, 2 hesitations. Fixed (F-12): `RP_HTTP__READ_TIMEOUT_SECONDS` rendered
with its `__` as italics, so the validation example contradicted the group rule. Not changed:
`ServiceKit(settings=...)` beside the table's `toolkit=` is right (`ServiceSettings` and
`ToolkitSettings` are two parameters); the "step 12" link text and "A kit without identity" are
stage 4's page check.

### `howto/generate.adoc` (2026-12-04)

Configure, run and check freshness in CI; include the model reference; limit a run to one target:
**stuck 1** (no such option exists, and no page says so: stage 4), 1 hesitation (the check section
sends the reader to the reference page for exit 1). Fixed: F-10 ("Where the other files are found"
lost its antecedent to the split) and F-12 (`[[tool.rp-generate]]` rendered as an empty anchor,
`__init__.py` as italics).

### `howto/observability.adoc` (2026-12-04)

Send traces and find the tenant of a write; migrate log queries after 0.5.0; keep the span volume
down: **stuck 0**, 3 hesitations, none caused by the split; every link landed on what it promised.
Not changed (stage 4's page check): the tenant shows on a write's spans only as `db.namespace`; no
old-to-new list of message texts; the composition-root order sits under step 4.

### `howto/migrate.adoc` (2026-12-04)

Rename a slot's IRI with data stored; the service stops naming a tenant; roll back: **stuck 0**, 3
hesitations (the second task nearly stuck: a start-up stop naming a tenant, `StoreNotWired`, is
only on `architecture/data-flows.adoc`). Fixed: F-12 (`<from>__<to>.yaml` rendered as
`<from><to>.yaml` here and on `reference/migration-files.adoc`). Not changed (older than this
stage, stage 4's page check): "Six recipes" lists seven; the roles recipe's file name, quoting and
`schema_id`; the unnumbered "Accept a change at the same version"; "step 4" and "step 7" link
pages without numbered steps.

No second read: the fixes add a link, an anchor and passthrough marks, on pages where only the
generate task was stuck, on a gap older than the split.

## Stage 4: M2, the LinkML-first how-to

### `howto/linkml-from-diagrams.adoc` (2026-12-05)

The reader read the page's AsciiDoc source with its includes expanded by hand, not the built site.
A fresh agent with only the page and a copy of the first-api project (set up and generated once,
as the tutorial leaves it) carried out every step: **stuck 0**, 4 hesitations. M2 holds: after the
model edit and a regeneration, `docs/model/library.mmd` showed `+string isbn` under `Book`. Every
printed message matched the page (`stale input: models/library.yaml (changed)`, `edited by hand:
docs/model/library.mmd`, exit codes 1 then 0). Fixed (lead): step 1 says the `diagrams` line goes
anywhere in the table. Not changed: where `slots:` sits in the model ("beside `authors`" placed
it), the class order of the shown diagram (it matched), the tutorial as a prerequisite (the page
says so). No second read: one clause added, on a page with no stuck point.
