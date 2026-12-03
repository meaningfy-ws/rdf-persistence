# Design: toy-library-example

> Derives from: EPIC `toy-library-example` (`proposal.md`, issue #597). Its DEC-1 to DEC-13 are
> decided by the owner on 2026-12-01, as recommended, and cited, not restated. Facts and probes P1 to P8:
> [inputs/code-facts.md](inputs/code-facts.md). Planning decisions are D-n headings.

## Context

The routes and `file_key` exist; the page still teaches `/moves` and printed tokens (P2: 15 s run).

## Goals / Non-Goals

**Goals:** an example CI runs on every PR as a reader would; a page that includes it; a broken
include fails the docs check.
**Non-Goals:** the EPIC's No-goes; mypy on the example; the getting-started example.

## Decisions

### D-1

**The example's files** (DEC-1, DEC-2, DEC-4, DEC-6, DEC-11, DEC-13), in `examples/toy-library/`:

| File | Content | Shown on the page |
|---|---|---|
| `pyproject.toml` | the tutorial's `[project]`, `[dependency-groups]`, `[tool.rp-generate]`; `[tool.uv.sources] rdf-persistence = { path = "../..", editable = true }` | tags `project` (project + groups), `generate`; the sources line is not shown |
| `uv.lock` | `uv lock` of it, committed | no |
| `.gitignore` | `.venv/`, `generated/`, `migrations/`, `toy-key.pem`, `__pycache__/` | no |
| `uml/prefixes.yaml` | the page's five lines | whole |
| `models/*` | the converter's output of D-4's drawing, never edited | the report whole; the others by name in prose |
| `app.py` | P2's: settings, `TokenSigner(roles_claim=…, key=file_key(KEY_FILE))`, verifier, `install_service`, `__main__` = `uvicorn.run(app, port=8000)`; no route, no `print` | tags `setup`, `service`, `main` |
| `try_it.py` | the page's story over `…/transitions` with `{"target_state": …}`, then `GET …/transitions`, then the final read | `tags=**` (whole, markers dropped) |
| `try_it.expected` | the ten lines it prints (P2) | whole |
| `sign_token.py` | prints `TokenSigner(roles_claim="roles", key=file_key("toy-key.pem")).issue(sub=sys.argv[1], roles=[], expires_in=3600)` | `tags=**` |

Symlink `docs/modules/ROOT/examples/toy-library -> ../../../../examples/toy-library` (P6). The
example is ruff-formatted and lint-clean (`PYTHON_PATHS`); the page shows it as formatted.

### D-2

**The runner** `docs/tools/check_example.py`, stdlib only, run as `python3 -I
docs/tools/check_example.py examples/toy-library` (as `check_docs.py`). Pure functions, unit-tested:
`masked(text)` replaces each `[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}` with
`<uuid>`; `first_difference(expected, actual) -> str | None` compares masked lines and answers
`"line 3: expected 'ada: in_review 200', got 'ada: in_review 404'"` (a missing line is `got
nothing`, an extra one `expected nothing`). Steps, each a `subprocess.run(…, cwd=example)`; the
first that fails prints `check-example: <step>: <reason>` and the last 20 lines of its stderr, and
exits 1:

| # | Step | Fails when |
|---|---|---|
| 1 | `uv sync --locked` | exit ≠ 0; reason adds "run make lock" |
| 2 | delete `toy-key.pem` if present | never |
| 3 | `uv run --locked rp-generate`, then `--check` | exit ≠ 0 |
| 4 | `uv run --locked python try_it.py` | `first_difference` with `try_it.expected` (reported first, also when it crashed), or exit ≠ 0 |
| 5 | delete `toy-key.pem`; `uv run --locked python sign_token.py ada` → token | exit ≠ 0 or empty output |
| 6 | `uv run --locked python - <token>` with `ACCEPTS_TOKEN` on stdin: imports `app`, enters its lifespan, `POST /libraries` over `ASGITransport` with the token, prints the status | printed status ≠ `201` |

Step 5 makes the key in the signing process; step 6 reads it in another. No `os.environ`
(TID251): the token goes as an argument. Success prints `check-example: passed`.

### D-3

**Wiring.** `Makefile`: `check-example` (`## The toy-library example generates and runs as its
tutorial shows (CI job "example")`), `check-all: check-quality check-example check-map test`,
`lock` also runs `uv lock --directory examples/toy-library`, `PYTHON_PATHS` gains
`$(REPO_ROOT)/examples`. `ci.yaml`: job `example` ("Example (the toy-library tutorial)"),
`timeout-minutes: 10`, steps checkout, `actions/setup-python@v5` 3.12, `astral-sh/setup-uv@v6`
with `enable-cache: true` and `cache-suffix: example` (the default key hashes every `uv.lock`, so
without a suffix this job's smaller cache could be the one the other five jobs restore),
`make check-example`; no `make install`. `docs.yaml`: `examples/**` in both `paths`. `release-please-config.json`: an extra file
`examples/toy-library/uv.lock` with the root lock's JSONPath. `check_docs.py`: `CODE_DIRS` gains
`examples`; `code_files` skips `.venv` as it skips `__pycache__`. `tests/changed.py`: a path under
`examples/` gives the hint `make check-example covers it` and selects nothing.

### D-4

**The drawing test** (DEC-1), `tests/generator/integration/test_toy_library_example.py`, the
drawing in `tests/generator/uml_toy_library.py` (a helper, as `uml_library.py`), ported from
[inputs/draw_tutorial.py](inputs/draw_tutorial.py) (P1). Test: draw in `tmp_path`, run `--check` (exit 0, no output) and
`--out <tmp>/models --root-name library` through the converter's `main`, both with `--package
MODEL/library --prefixes examples/toy-library/uml/prefixes.yaml` (the page's file, not a copy), then the set of written
file names equals that of `examples/toy-library/models/` and each file is byte-equal. With
`RP_REFRESH_GOLDEN=1` it writes `models/` instead (how task 1.2 creates it). Lane:
`test-generator` (nightly, `check-all`).

### D-5

**The include check**, `check_includes()` in `check_docs.py`, added to `main`. For each line of
every page and partial (verbatim blocks included: Asciidoctor resolves includes there, P7) matching
`^include::(example|partial)\$([^\[]+)\[([^\]]*)\]`; a line starting `\include::` does not match.
A target holding `:` or `{` is skipped. The file is `MODULE/<family>s/<target>` (symlinks
followed). Tags: the values of `tag=` and of `tags=` split on `;`, without `*`, `**` and names
starting `!`; each must have a `tag::<name>[]` and an `end::<name>[]` line in the file. Errors:
`<page>: includes a file that does not exist: <family>$<target>` and `<page>: includes tag
<name> that <family>$<target> does not open and close`.

### D-6

**The page** (DEC-5, DEC-13), `tutorials/toy-service.adoc`, includes per D-1's last column. Step
1: the git sources line as its own block; the tree gains `sign_token.py`, `toy-key.pem`. Step 5:
the `/moves` route and its prose go, two sentences on `…/transitions` link
`reference/http-api.adoc`. Step 6: `moves` lists the two moves. Step 7: the token from `uv run
python sign_token.py ada`; *Why the tokens come from the server process* becomes *Why a key file*
(any process signs; a restart keeps the key, loses the data; tests and toys only); the *Tokens*
row reads `sign_token.py`. Step 2 unchanged. `develop/testing.adoc` names `make check-example`.

### D-7

**The build fails on a warning** (DEC-12): `build-docs` runs `npx antora --fetch
--log-failure-level=warn antora-playbook.local.yml`; `user-manual/generate.adoc` l.260 becomes
`\include::partial$model/books.adoc[leveloffset=+2]`.

## Algorithm / approach

Worked example (D-2), a green run: sync, key deleted, generate and check (6 s), `try_it.py`
prints `library 201 /libraries/87cdd271-…` … `book lib:review/accepted`; masked, it equals
`try_it.expected` (another UUID on line 1); `sign_token.py ada` writes
the key and prints a JWT; the stdin script imports `app` (loads that key), creates a library: 201.

Worked example (D-2), a breaking PR: the route becomes `…/moves-to`. `try_it.py` gets 404 on
`ada: in_review` and prints it, and later stops on the history's missing `total` (exit 1): the
runner says `check-example: try_it.py: line 3: expected 'ada: in_review 200', got 'ada: in_review
404'`, then the stderr tail; the job "example" is red.

Worked example (D-5): `app.py` loses `# tag::service[]`; `check-docs` prints `FAIL
tutorials/toy-service.adoc: includes tag service that example$toy-library/app.py does not open
and close`.

Re-runs are safe: the key is deleted, `rp-generate` rewrites whole files.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Name the token script `token.py` | `sign_token.py` | it shadows the stdlib module (P4) |
| Tag the converter's `models/` files | include them whole | D-4 compares them byte for byte |
| Mask more than UUIDs (status codes, roles) | mask UUIDs only | a loose comparison passes a broken page |
| Run the example in the root environment | every step with `cwd` the example, in its own `.venv` | only its own environment proves its `pyproject.toml` |
| Skip includes inside listings | escape the one meant literally | Asciidoctor resolves them there (P7) |
| Sign and verify in one process | step 5 and step 6 apart | proves nothing about the key file |

## Error matrix

| Failure | Detected by | Handling | Test |
|---|---|---|---|
| A toolkit PR changes a route, body or `file_key` | step 4 or 6 | job red, names the line or status | T1, T2 |
| Output differs only in UUIDs | `masked` | passes | T1 |
| `try_it.py` crashes mid-story | exit ≠ 0 | stderr tail shown | T2 |
| Example lock stale (dependency or release bump, P5) | step 1 | red, "run make lock" | T3 |
| Generated code stale | step 3 `--check` | red | T3 |
| Token refused (401) | step 6 | red, names the status | T3 |
| Converter output drifts from `models/` | D-4 test | nightly / `check-all` red | T4 |
| Missing include file or tag | D-5 | `check-docs` red | T5 |
| Escaped or another module's include | D-5 | skipped | T5 |
| Asciidoctor warning on the site | D-7 | `docs.yaml` red | T7 |
| Cold runner, no uv cache | job time | budget 3 min, timeout 10; over budget → RISK-4 | T6 |
| The example job's cache restored by the other jobs | their install time | `cache-suffix: example` (D-3) | 1.6 |
| Two runs in one checkout delete each other's key | a flaky step 6 | one run per worktree; accepted | none |

## Risks / Trade-offs

- **RISK-1** A toolkit dependency change stales the example's lock (P5). Likely, low: step 1 names
  `make lock`, which locks both; release-please bumps it (D-3).
- **RISK-2** The converter changes `models/` and only nightly sees it. Medium, low: `check-all`
  runs `test-generator` before every PR; accepted.
- **RISK-3** The symlink breaks on a checkout without symlinks (Windows). Low, low: accepted; the
  docs are built on Linux.
- **RISK-4** The job exceeds 3 min cold. Low, low: measured on the first run (task 1.6); above it,
  cache tuning before cutting a step.
- **RISK-5** A reader copies the key file into production (EPIC RISK-3). Low, high: page and
  `file_key` docstring say tests and toys only; key git-ignored.
- **RISK-6** The git sources line the page shows is not run. Certain, low: accepted (DEC-2).

## Tests

| Id | What | Tier, file |
|---|---|---|
| T1 | `masked`, `first_difference`: equal but for a UUID → None; a status changed → the line message; a missing and an extra line | unit, `tests/unit/tooling/test_check_example.py` |
| T2 | the steps with `subprocess.run` replaced: a failing `try_it.py` shows its stderr tail and exits 1 | unit, same |
| T3 | step 1 failing names `make lock`; step 6 printing 401 fails naming it; all green prints `passed` | unit, same |
| T4 | D-4 drawing test | integration, `tests/generator/integration/test_toy_library_example.py` |
| T5 | include check: missing file, missing tag, `tags=**`, `tags=a;!b`, escaped, `ROOT:` target, symlinked folder | unit, `tests/unit/tooling/test_check_docs.py` |
| T6 | `make check-example` itself | CI job `example`, `check-all` |
| T7 | `build-docs` carries `--log-failure-level=warn` | unit, `tests/unit/tooling/test_lanes.py` |
| T8 | ci.yaml's jobs are the six; job `example` uses no setup action, has `cache-suffix: example`, runs `make check-example`; `examples/` is not path-ignored | unit, same |
| M1 | live server, `curl`, restart | `@manual`, `features/toy_library_live.feature` |

Rewritten: `test_the_pr_gate_runs_the_static_checks_and_the_feature_tests_only` (`test_lanes.py`
l.507) lists six jobs; it stays in the unit lane and still proves no unit or generator lane on a PR.

## Open Questions

None; DECs and RISKs decided (`evidence/signoff.md`).

## Delivery decisions

Stage 1, taken by the lead (R-0007), for the owner's validation at the end.

- **Task 0.1, drift.** Re-read on `develop` at `e7ef4e2bf` (VERSION 0.27.0): every fact of
  `inputs/code-facts.md` holds; the only drift is the PR-gate test's line in `test_lanes.py`
  (l.503, not l.507). Nothing to fold into the PLAN. `make reindex` was skipped: the lead of the run
  had re-indexed `develop` just before.
- **Review set of stage 1.** One reviewer pass of L2 and L3 (rule P-0005) and the checker, in place
  of the MEDIUM default of two grouped runs; the full review comes once, at the end of stage 2.
- **`tests/changed.py`.** Adding the `examples/` rule pushed `classify` over the complexity limit;
  the manifest and examples rules moved into one helper, `_own_check`, with no change of behaviour.
- **Scenario map.** `test_all_steps_green_prints_passed` is mapped to *a token from another
  process* and `test_a_failing_step_is_named_and_exits_1` to *a stale example lock* (it also covers
  the refused-token negative); *a toolkit change breaks the tutorial* is mapped to the
  failing-`try_it.py` test.
- **Stage-1 review (L2+L3), no Critical finding; all five under the floor:**
  - W1 (L2) `develop/index.adoc` l.77–80 and `develop/testing.adoc` l.101–103 still describe the
    old `check-all` and the five PR jobs: carried into task 2.2 (a todo there), where those pages
    change anyway.
  - W2 (L2) `test_all_steps_green_prints_passed` does not prove the key is deleted before signing
    nor the step order: under the floor; the real cross-process proof is T6 (`make check-example`
    deletes the key and signs in its own process).
  - W3 (L2) the stale-lock test does not assert that nothing is generated after a failed sync:
    under the floor; the code raises before any generate call.
  - S1 (L2) the `examples/` scan row maps to *The toolkit depends on no consumer*, whose text names
    the package and tests only: under the floor.
  - S2 (L2) the green-run row's confidence `high` overstates a faked run: under the floor.

Stage 2, taken by the lead (R-0007), for the owner's validation at the end.

- **Review set of stage 2.** The run's lead asked for one pass; a single L1–L5 run was refused by
  the reviewer (`meaningfy-code-review` allows at most one lens group per run), so stage 2 took the
  MEDIUM default: two grouped runs, L1+L2 and L3+L4+L5, which also serve as the epic's full review
  (P-0005). A cold reader read the rewritten tutorial (a tutorial changed).
- **Relabelled Critical, fixed by the lead** (`lead-fixed`, one commit): the tutorial said the key
  file is made in step 7 by `app.py`'s first start (it is made in step 6, when `try_it.py` imports
  `app`); it explained the import order by a ruff setting the example does not have; it never told
  the reader to create `sign_token.py`; the CHANGELOG said every block is included. Reason: the
  EPIC's success measure is a page that states what the code does (proposal, *How it succeeds*
  row 2); a false or missing instruction on it defeats the EPIC. Raised by L1+L2 W1, W2, S7 and the
  cold reader.
- **Under the floor** (L1+L2, L3+L4+L5, cold reader):
  - L2 W3: the `:` skip of `check_includes` is unreachable (the regex rejects such targets) and
    the `{` skip has no test.
  - L2 W4: no test of a `partial$` target, an include inside a partial, or a missing second tag of
    a `tags=` list.
  - L2 S5: the T7 row's confidence `high` (it proves the flag; the behaviour is shown by the
    clone build and the scratch run, `evidence/acceptance.md`, PR body).
  - L2 S6: the tag check matches `tag::x[]` as a substring, not per line.
  - L4 W: a `../` target that leaves the module passes `check_includes` (`is_file`, not the
    existing `is_present`); `make build-docs` now fails on Antora's warning for it.
  - L3 W: `app.py`'s `ISSUER = "https://idp.test"` copies the testkit's private constant; the
    testkit exports no issuer (as the getting-started example and `user-manual/test.adoc` already
    do). No toolkit change in this EPIC (No-gos): an upstream issue is drafted in the lead's report.
  - L4 S: `kit = install_service(...)` is unused in the example; L4 S: `execute`/`require` in
    `check_example.py` lack type annotations.
  - Cold reader: 17 further Confusing or Minor items, most about prose that predates this EPIC
    (the `level` column, the mixins, `signer.audience`, the curl round-trips): none blocks a reader.
- **GitNexus `detect_changes` rated stage 2 "high"** against `develop`: the eight flows it names
  all start at `docs/tools/check_docs.py` `main`, which now also runs `check_includes`; no library or
  generator symbol is touched. Taken as safe: `make check-docs` and its unit tests are green on the
  tree, and the docs workflow ran it (scratch PR #746 red as designed). Shown to the owner in the
  report rather than held.
- **Gates after the fix.** The fix changes only prose in `toy-service.adoc` and `CHANGELOG.md`;
  per P-0049 the lead re-ran `make check-docs` (the only check those files feed), not a second
  `make check-all`.
