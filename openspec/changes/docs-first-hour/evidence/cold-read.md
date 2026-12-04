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
