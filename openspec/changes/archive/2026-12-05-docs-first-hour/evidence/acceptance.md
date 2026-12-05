# Acceptance of docs-first-hour

The owner's verdict on the `@manual` scenarios M1 to M4 of
[features/docs_first_hour_manual.feature](../features/docs_first_hour_manual.feature), given on
2026-12-05 after stage 4 merged (PR #811, develop at `9ab466576`). The lead ran each scenario and
showed the evidence; the owner gave the verdict.

| Scenario | Run | Evidence | Verdict |
|---|---|---|---|
| M1: a cold reader reaches the API over HTTP from the start page | 2026-12-05, a fresh agent with only the built `index.html` and `tutorials/first-api.html`, an empty folder, toolkit `v0.29.0` from GitHub as the page pins it | from the start page's door "Build an app from a model": `POST /libraries` and the book 201, the book read back 200 ("Dune", `["Frank Herbert"]`), no token 401, `/docs` 200 (Swagger UI), `/openapi.json` lists the routes; step 7 printed the page's three lines. Stuck 0, 3 hesitations (below). Stage 1's two reads at `v0.28.0`: `cold-read.md` | **accepted**, with the marker fix below |
| M2: a cold reader follows the LinkML-first how-to | 2026-12-05, `cold-read.md` stage 4 | every step matched; after the model edit and a regeneration `docs/model/library.mmd` showed `+string isbn` under `Book`; `--check` printed the stale and hand-edited messages the page shows. Stuck 0 | **accepted** |
| M3: an old URL redirects on the built site | 2026-12-05, `make build-docs` (clean) in a clone of develop at `9ab466576` | `user-manual/install.html` → `../howto/install.html`; `user-manual/index.html` → `../howto/index.html`; `tutorials/getting-started.html` → `first-api.html` | **accepted** |
| M4: the first release after stage 1 runs the tutorial | 2026-12-05, `make check-example-release` | the first-api example against `v0.29.0` fetched from GitHub: `check-example: passed`, 19 s; the nightly of 2026-12-05 02:05 UTC passed it too | **accepted** |

M1's hesitations: (1) the "whole file, in order" model block showed the example's `# tag::…[]`
marker lines; fixed by the owner's choice in the archive PR (`tags=**` on that include of
`tutorials/first-api.adoc`); (2) where in `pyproject.toml` the `[tool.rp-generate]` table goes
(any place is valid TOML); (3) "Stop the server with Ctrl+C" assumes a foreground server. (2) and
(3) left as they are: the page is right as written.
