# Acceptance: toy-library-example

## M1, the live server (`features/toy_library_live.feature`, `@manual`, DEC-8)

Run once by the lane lead on 2026-12-03T19:27:59Z, on Linux 7.0.0-44-generic x86_64, in a fresh
`git clone` of `feat/toy-library-example-2` at `cefb7f819` (under `temp/clone/`), from
`examples/toy-library/` with its dependencies installed (`uv sync`, `uv run rp-generate`) and no key
file. The server is `uv run python app.py` (uvicorn on 127.0.0.1:8000); the token comes from
`uv run python sign_token.py ada`, run in another process; the calls are the page's `curl` lines.

| Scenario | Observed | Result |
|---|---|---|
| A token from the signing script is accepted by the live server | `POST /libraries` with Ada's token: `201 Created`, `location: /libraries/4b0d788f-…`; `GET /libraries` lists Ghent (`total` 1); the server log holds no token (no `eyJ`) | pass |
| The key outlives a restart, the data does not | server stopped and started again; `GET /libraries` with the same token: `200`, `{"items":[],"total":0,…}` | pass |
| A call without a token | `POST /libraries` with no `Authorization`: `401` | pass |

## The site build (task 2.2)

In the same clone: `make install-antora`, then `npx antora --fetch --log-failure-level=warn
antora-playbook.local.yml` exited 0. The rendered `tutorials/toy-service.html` shows 18 code
blocks, every include rendered (none empty), no "Unresolved directive", no `tag::`/`end::` marker
and no `/moves`.

## Developer verdict

Pending: the owner accepts or rejects at the stage-2 PR.
