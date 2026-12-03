# Attack on the PLAN of toy-library-example (planner, 2026-12-01)

Inline, by the planner (the brief: "attack the PLAN yourself"); the lead's fresh reviewer gates it.
Each counterexample: the input, state or order of events under which the PLAN fails, and where it
went.

| # | Counterexample | Outcome |
|---|---|---|
| A1 | The inherited script name `token.py` shadows the standard library: every script in the folder fails at import (P4) | PLAN fix: `sign_token.py` (DEC-11, anti-pattern row) |
| A2 | A release bump or a dependency change of the toolkit stales the example's lock, and `--locked` fails the next PR (P5) | PLAN fix: `make lock` locks both, release-please extra file (D-3); RISK-1; error row |
| A3 | `setup-uv`'s default cache key hashes every `uv.lock`; the example job, fastest and smallest, saves first and the five existing jobs restore its small cache, slowing the gate the EPIC must not slow | PLAN fix: `cache-suffix: example` (D-3); error row |
| A4 | The new include check meets the existing `include::partial$model/books.adoc` inside a listing of `user-manual/generate.adoc` and fails on day one (P7) | PLAN fix: escape it (DEC-12, task 2.1); the check still reads listings, as Asciidoctor does |
| A5 | Tags inside the converter's `models/` would make the byte comparison of D-4 fail | PLAN fix: those files are included whole (D-1, anti-pattern row) |
| A6 | `try_it.py` crashes after a changed route; a runner that reports only the exit code hides which page line broke | PLAN fix: the first difference is reported first, then the stderr tail (D-2 step 4, worked example) |
| A7 | Sign and verify in one process prove nothing about the key file | PLAN: steps 5 and 6 are separate processes, the key deleted before step 5 (D-2) |
| A8 | The drawing test converts with its own copy of the prefixes, so the page's `uml/prefixes.yaml` could drift | PLAN fix: the test reads the example's file (D-4) |
| A9 | `check_docs.py` scanning `examples/` walks `.venv` (thousands of files) | PLAN fix: skip `.venv` as `__pycache__` (D-3, task 1.4 test) |
| A10 | `os.environ` to pass the token or drop `VIRTUAL_ENV` trips TID251 | PLAN: the token goes as an argument; uv ignores a foreign `VIRTUAL_ENV` with a warning (D-2) |
| A11 | Example at `docs/modules/ROOT/examples/`: `ci.yaml` ignores `docs/**`, so an example-only PR runs no example job | PLAN: the example at the root, symlinked (DEC-6, P6); MODIFIED CI scenario |
| A12 | Two runs in one checkout delete each other's key file | error row, accepted: one run per worktree |
| A13 | A converter change alters `models/` and the PR gate does not run `test-generator` | RISK-2, accepted: nightly and `check-all` |
| A14 | `make build-docs` in a linked worktree fails (P8), so task 2.2's render check cannot run there | task 2.2 says "from a full clone"; an issue todo |
| A15 | The `[tool.uv.sources]` git line on the page is never run | RISK-6, accepted |

**The assumption which, if false, sinks the PLAN:** that the in-process run over `ASGITransport` and
an editable path dependency exercise what a reader's git-installed project does. Both use the same
`app` object and the same installed package code; what differs is the install source (one line,
RISK-6) and uvicorn (DEC-8's `@manual` run). If a reader's failure came from either, the CI job
would not see it; the manual run at delivery is the check.

Second assumption: the CI job stays within minutes on a cold runner. Not measured cold (P2 was
warm); task 1.6 measures it and RISK-4 says what follows.
