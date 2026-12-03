# Code facts and probes of toy-library-example (secondary; never deleted or groomed)

Read by the planner on 2026-12-01 on `develop` at `6561fd18a` (VERSION 0.23.0), after
`toy-service-without-workarounds` was archived (`archive/2026-12-01-toy-service-without-workarounds/`).
The probes ran under `temp/probe/` of the planning worktree with the main checkout's virtualenv
(same commit) and are not committed.

## What the toolkit offers now

| Fact | Where |
|---|---|
| `file_key(path, algorithm=RS256) -> SigningKey`: loads the PEM key at `path`, or writes a fresh one (mode 0600, race-safe link) and returns it | `rdf_persistence/testkit/tokens.py` l.95; exported from `rdf_persistence.testkit` |
| `TokenSigner(roles_claim=..., key=...)` signs with kid `test-key-1` | `tokens.py` l.129-158 |
| `POST …/{id}/transitions`, body `TransitionRequest {target_state, comment?}`, `If-Match` required, 200 with the read and its `ETag`; `GET …/{id}/transitions` answers a `TransitionPage` (`transitions`, `total`, `limit`, `offset`) | `rdf_persistence/api/entrypoints/router.py` (`add_workflow_routes`), archived design D-1, D-2, D-6, D-11 |
| The routes exist for every class under a workflow; checked with `may_read` | archived design D-2 |

## Repository facts the PLAN builds on

| Fact | Where |
|---|---|
| `ci.yaml` runs on PRs into `develop`, `paths-ignore: docs/**, *.md, LICENSE, .claude/**, .mcp.json`; five jobs, each `./.github/actions/setup` (Python 3.12, `setup-uv` with cache, `make install`) then one make group | `.github/workflows/ci.yaml` |
| `docs.yaml` runs on `docs/**` only: `check-docs`, `check-diagrams`, `install-antora`, `build-docs` | `.github/workflows/docs.yaml` |
| `build-docs` runs `npx antora --fetch antora-playbook.local.yml` with no `--log-failure-level` | `Makefile` l.450-453 |
| `check-docs` = `python3 -I docs/tools/check_docs.py` (stdlib only) + `reference.py --check`; checks: consumer terms over `CODE_DIRS = rdf_persistence, rdf_persistence_generation, tests`, nav, testkit names, mermaid pin, xrefs and anchors, spec links, changelog. **No include check.** | `docs/tools/check_docs.py` |
| Its tests load the script with `importlib.util.spec_from_file_location` and `monkeypatch` `ROOT`/`MODULE` | `tests/unit/tooling/test_check_docs.py` |
| `PYTHON_PATHS` (lint, format) = the two packages, `tests`, `docs/tools` | `Makefile` l.19 |
| `check-generated` fails on any untracked, not-ignored `**/generated/**` file | `Makefile` l.137-141 |
| `check-all` = `check-quality check-map test` | `Makefile` l.378 |
| `lock` = `uv lock` (root only) | `Makefile` l.118 |
| Ruff bans `os.environ`/`os.getenv` (TID251) in linted code; `**/generated/**` excluded | `ruff.toml` |
| release-please bumps `VERSION`, `pyproject.toml` and the root `uv.lock` (`extra-files`) | `release-please-config.json` |
| `tests/changed.py`: a path under `docs/` selects `test_check_docs.py`; a root folder no rule knows falls back to `make test-fast` | `tests/changed.py` l.115-138 |
| The getting-started example lives in `docs/modules/ROOT/examples/getting-started/`, pins `v0.7.0`, is tested in the root environment by `tests/generator/integration/test_getting_started_example.py` (nightly lane) | that folder and test |
| `QeaBuilder` draws packages, classes, tags, Objects with a `RunState`, StateMachines, statecharts, state flows with tags | `tests/generator/uml_qea.py` l.360-746 |
| Converter entry point `rdf_persistence_generation.uml.entrypoints.cli:main` | `pyproject.toml` l.53 |

## Probes (2026-12-01)

**P1. The tutorial's drawing converts to what the page shows.** `temp/probe/draw_tutorial.py` drew
step 2 of `toy-service.adoc` with `QeaBuilder` (MODEL/library; catalogue, access tagged
`module_kind=access`, review; `rp:RoleDefinition` Objects with RunState; StateMachine `Review`,
statechart `lib:review`, Initial + three states, four flows) and ran step 3's two commands through
the converter's `main`: `--check` exit 0, `--out models --root-name library` exit 0. Files written:
`library.yaml`, `library_catalogue.yaml`, `library_access.yaml`, `library.roles.yaml`,
`library.uml-report.txt`, `workflows/review.workflow.yaml` (124 YAML lines). The report equals the
page's five lines byte for byte. No date or version stamp in any file: a byte comparison is stable.

**P2. The example runs over the generic routes.** In `temp/probe/toy/` (P1's `models/`, a
`pyproject.toml` with `rdf-persistence = { path = …, editable = true }`, `app.py` with
`TokenSigner(roles_claim=…, key=file_key("toy-key.pem"))` and no route of its own, `try_it.py` moving
with `POST …/transitions {"target_state": …}`): `rp-generate` 3.25 s, `rp-generate --check` 3.07 s,
`try_it.py` 2.14 s; output equals the page's nine lines with `/moves` replaced, plus
`moves 200 2` from `GET …/transitions`. The key file is written with mode 0600.

**P3. Tokens across processes.** `sign_token.py ada` in one process, its token used as Ada's in a
second process importing `app`: library 201. With the key file deleted between signing and
verifying (another key): the create is refused and `try_it.py` stops (`KeyError: 'location'`).

**P4. A script named `token.py` breaks the project.** With `token.py` in the project folder,
`python try_it.py` (and `python -m …` run there) fails at import: the folder is first on `sys.path`,
`token.py` shadows the standard library's `token`, and `inspect` fails in a circular import inside
`typing_extensions`. Renamed `sign_token.py`, everything runs.

**P5. The example's lock records the toolkit's version.** `uv lock` of P2's project: the
`rdf-persistence` entry is `version = "0.23.0"`, `source = { editable = "../../../" }`. With that
version edited to `0.22.0`, `uv lock --check` exits 1 ("needs to be updated"): every release bump
and every change of the toolkit's dependencies stales the example's lock.

**P6. Antora follows a symlinked examples folder.** A throw-away git repository with
`examples/toy/app.py` and `docs/modules/ROOT/examples/toy -> ../../../../examples/toy`, built with
Antora 3.1.14 (the repository's): `include::example$toy/app.py[tag=a]` rendered the tagged line
both with `worktrees: true` (files) and `worktrees: false` (git tree).

**P7. What Antora does with a broken include today.** A build of `develop` (main checkout, same
commit) at `--log-level=warn` logged one problem only: `ERROR (asciidoctor): target of include not
found: partial$model/books.adoc`, `user-manual/generate.adoc:260`. That line sits in a `----`
listing meant to show the syntax; Asciidoctor resolves includes inside listings too, so the site
shows "Unresolved directive". An Asciidoctor probe confirmed: a missing file logs an ERROR and
renders "Unresolved directive"; a missing tag logs a WARNING and renders nothing; `\include::`
renders the line literally. The build exits 0 in both cases.

**P8. Antora cannot read a linked git worktree.** With the content source at a `.worktrees/<name>`
path, Antora 3.1.14 stops: "Local content source must be a git repository" (the worktree's `.git`
is a file). `make build-docs` therefore fails in a linked worktree; CI's checkout is unaffected.
