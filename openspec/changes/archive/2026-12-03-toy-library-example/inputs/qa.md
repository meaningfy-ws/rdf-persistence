# Q&A record of toy-library-example (secondary; never deleted or groomed)

The planner ran as a subagent on 2026-12-01 and could not ask the owner. Each question gives the
context, the options, one recommendation with its reason, and the evidence; each answer is a
`DEC-` of `proposal.md` (*Key decisions*), decided by the owner on 2026-12-01, as recommended. Facts and probes:
[code-facts.md](code-facts.md) (P1 to P8).

## Round 1 (shaping, 2026-11-30): Q-1 to Q-10

The questions, options and reasons are in `proposal.md` (*Open questions*), not repeated here. The
planner's answers on 2026-12-01, with what the probes added:

| Q | Answer | What changed since shaping |
|---|---|---|
| Q-1 model source | (c) commit `models/`, a generator test draws step 2 and compares → DEC-1 | P1: the drawing converts to the page's report byte for byte |
| Q-2 dependency | (a) editable path dependency, the example's own `uv.lock`, `--locked` → DEC-2 | P5: the lock records the toolkit's version, so release-please and `make lock` must refresh it (Q-12) |
| Q-3 target, job | (a) `make check-example`, a ci.yaml job "Example" → DEC-3 | P2: warm run about 15 s; the job needs only Python and uv, not `make install` |
| Q-4 generated code | (a) generated at test time, git-ignored → DEC-4 | none |
| Q-5 includes | (a) tagged regions; whole files for the converter's output → DEC-5 | P1: converter files are compared byte for byte, so they cannot carry tags; P7: one broken include exists today (Q-13) |
| Q-6 location | **(b)**, changed from (a) → DEC-6 | P6: Antora follows the symlink; (b) also removes the CI trigger problem of (a) |
| Q-7 in `check-all` | (a) yes → DEC-7 | none |
| Q-8 automated vs manual | (a) live server stays `@manual` → DEC-8 | P3: the cross-process token is proved without a server |
| Q-9 scenario map | (a) the run is a make target; its runner's unit tests and the generator test are mapped → DEC-9 | none |
| Q-10 getting-started | (a) untouched → DEC-10 | none |

Owner's answer (2026-12-01): as recommended, Q-1 (c), Q-2 (a), Q-3 (a), Q-4 (a), Q-5 (a),
Q-6 (b), Q-7 (a), Q-8 (a), Q-9 (a), Q-10 (a); the other options rejected.

## Round 2 (planning, 2026-12-01)

**Q-6 (again). Where the example lives, now that the symlink is proved.** The shaping recommended
`docs/modules/ROOT/examples/toy-library/` because a symlink was unverified. P6 shows Antora 3.1.14
follows a symlinked folder from the worktree and from the git tree.
- (a) `docs/modules/ROOT/examples/toy-library/`. `ci.yaml` ignores `docs/**`, so a PR that changes
  only the example runs no example job unless `ci.yaml` swaps `paths-ignore` for a `paths` list
  with negations, or the job is copied into `docs.yaml`. The path dependency is `../../../../..`.
- (b) `examples/toy-library/` at the root, the issue's place, and a symlink
  `docs/modules/ROOT/examples/toy-library -> ../../../../examples/toy-library`. `ci.yaml` runs on it
  as it is; `docs.yaml` adds `examples/**`; the path dependency is `../..`, what a reader's
  sibling checkout would write.
- (c) a copy before the docs build: a second copy to drift.
- *Recommended: (b).* Proved by P6, the issue asks for it, and it needs no workflow trick. Cost: a
  symlink in the tree (Windows clones without symlink support see a text file; nobody builds the
  docs there). → DEC-6.
- Owner's answer (2026-12-01): as recommended, (b).

**Q-11. What the token script is called.** The archived design and the EPIC name it `token.py`.
- (a) `token.py`: P4, it shadows the standard library's `token` and every script in the folder
  fails at import.
- (b) `sign_token.py`.
- (c) a `tokens/` package or a console script: more files for a toy.
- *Recommended: (b).* The only option that runs; the name says what it does. → DEC-11.
- Owner's answer (2026-12-01): as recommended, (b).

**Q-12. How the example's lock stays current** (P5).
- (a) Commit `examples/toy-library/uv.lock`; `make check-example` syncs `--locked`; `make lock`
  locks the root and the example; release-please's `extra-files` gains the example's lock with the
  root lock's JSONPath.
- (b) Commit no lock: the example resolves fresh on every run, so a third-party release can break
  it while the toolkit's own tests pass (EPIC RISK-2).
- (c) Commit the lock without `--locked`: uv rewrites it silently in CI and nobody sees the drift.
- *Recommended: (a).* Reproducible, and a stale lock fails with the command that fixes it. Cost:
  a PR that changes the toolkit's dependencies also runs `make lock` (one command). → DEC-2.
- Owner's answer (2026-12-01): as recommended, (a).

**Q-13. The broken include of `user-manual/generate.adoc`** (P7). Line 260 shows the include
syntax inside a listing; Asciidoctor resolves it, logs an ERROR and prints "Unresolved directive"
on the site. The new include check fails on it.
- (a) Escape it (`\include::…`), which renders the line literally; fixed in the task that adds the check.
- (b) Make the check skip listings: it would then miss real includes in listings, which Asciidoctor
  does resolve (the tutorial's code blocks are exactly that).
- *Recommended: (a).* The page shows what it meant to show; the check stays faithful. → DEC-12.
- Owner's answer (2026-12-01): as recommended, (a).

**Q-14. Should the docs build itself fail on an Asciidoctor warning?** P7: today's build logs that
one ERROR and nothing else.
- (a) Yes: `build-docs` adds `--log-failure-level=warn`. A backstop for what the stdlib check
  skips (a target built from an attribute, another module), in `docs.yaml` only (`check-all` does
  not build the site).
- (b) No: the include check alone.
- *Recommended: (a).* One flag; with Q-13's fix the build has no warning to trip on. If a warning
  appears that is not ours to fix (the UI bundle), the flag goes and an issue records why. → DEC-12.
- Owner's answer (2026-12-01): as recommended, (a).

**Q-15. Does `try_it.py` end by listing the moves?** The archived design (its D-4 worked example
and the re-scope) says `try_it.py` ends with `GET …/transitions`.
- (a) Yes: one line `moves 200 2` before the final read, and step 6 says what it lists.
- (b) No: the tutorial stays at nine lines; the history is in `howto/workflow.adoc`.
- *Recommended: (a).* It shows the second new route once, at the cost of one line. → DEC-13.
- Owner's answer (2026-12-01): as recommended, (a).

**Q-16. Who may run `make check-example` during the stage.** It syncs the example's own
environment (`examples/toy-library/.venv`), never the root's.
- (a) The builder of an example task, in its own worktree; the lead in `check-all`.
- (b) The lead only.
- *Recommended: (a).* The builder needs the run as its narrow check; the root environment and
  other sessions' pytest are not touched. → tasks.md preamble.
- Owner's answer (2026-12-01): as recommended, (a).

### Risk questions (R-0002)

**R-Q1. What outside this work could change and break it?** (a) a toolkit PR changes a route, a
body or `file_key` (the example's purpose: it fails that PR); (b) a toolkit dependency or version
change stales the example's lock (P5); (c) a converter change alters `models/` (nightly and
`check-all` see it, not the PR gate); (d) uv or `setup-uv` changes cache behaviour and the job
slows. *Recommended: accept (a) as intended, mitigate (b) with Q-12, accept (c) (the converter's own
tests run nightly; `check-all` runs them before every PR), measure (d) on the first run* → RISK-1 to
RISK-4 of `design.md`. Owner's answer (2026-12-01): as recommended, as stated.

**R-Q2. Who is hurt, and how badly, if it fails?** (a) a toolkit contributor whose PR turns red for
an example reason (a stale lock after a dependency bump): minutes, the message names `make lock`;
(b) a reader who copies a page block that no longer runs: the reason for this work; (c) a reader
who copies `toy-key.pem` handling into production. *Recommended: (a) accept with the named
command; (b) is what the CI job prevents; (c) the page and the docstring say "tests and toys
only", the key file is git-ignored* → RISK-5. Owner's answer (2026-12-01): as recommended, as stated.

**R-Q3. What do we accept?** (a) the `[tool.uv.sources]` line the page shows (git) differs from the
example's (path) and is not run; (b) the live server is run by hand once per delivery, not per PR.
*Recommended: accept both*, recorded as RISK-6 and DEC-8. Owner's answer (2026-12-01): as
recommended, accept both.

### Test-scenario interview: what the EPIC must prove

| What | Recommended proof | Where |
|---|---|---|
| The page's code runs against the PR's toolkit | `make check-example` in CI on every PR | spec, features S1 |
| A status line that changes fails, naming the line | a unit test of the comparison with a changed status | S2 |
| Only UUIDs are masked | a unit test: two outputs differing in a tenant id pass, differing in `200`/`404` fail | S2, S3 |
| A token from another process is accepted | the runner's step with `sign_token.py` in its own process | S4 |
| A stale lock fails with the fixing command | a unit test of the runner's failure message | S5 |
| The drawing yields `models/` and the report | the generator test, byte for byte | S6 |
| A missing include file or tag fails `check-docs`, an escaped include does not | unit tests of the include check | S7 to S10 |
| The live server works with a token from `sign_token.py`, across a restart | `@manual`, once at delivery | `features/toy_library_live.feature` |
| The test toy is untouched | `git diff --stat develop -- tests/fixtures tests/toy_service.py` empty | tasks.md *Verification* |

Owner's answer (2026-12-01): as recommended, these proofs; the scenarios signed off.
