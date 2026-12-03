# Clarity gate of toy-library-example

PLAN = `design.md` + `tasks.md`, with the spec delta and `features/*.feature`. The real gate is run
by the lead with a fresh reviewer, given the files and not this conclusion.

Attack (planner, inline): [attack.md](attack.md), A1 to A15, before the self-check.

- run 0 (planner self-check), 2026-12-01, 8.85/10
  Rubric: actionability 9.0, specificity 9.0, consistency 8.0, structure 9.0, disambiguation 9.0,
  reference clarity 9.0.
  Minimums for MEDIUM met: 6 anti-pattern rows (4), 13 error rows (4), 3 worked examples (2).
  `design.md` 12 279 bytes, within the MEDIUM budget of 12 288.
  Gaps the planner sees:
  - A (consistency) the EPIC's own text still recommends Q-6 (a) and names `token.py`, and its
    banner says "Shaped, not planned"; DEC-6 and DEC-11 supersede them provisionally. Left for the
    lead (tasks.md *Open issues*), as the brief allows only DEC entries in `proposal.md`.
  - B (specificity) the CI budget (3 min) is a cold-run estimate, not a measurement (task 1.6).
  - C (consistency) the features file holds scenarios bound by unit tests, not step definitions;
    the map rows carry the trace, as stated in its header.
  Fixed during the self-check: lead tasks 1.5, 1.6 and 2.4 lacked a design anchor.

Accepted gaps (`DEC-` ids): none yet. DEC-1 to DEC-13 and RISK-1 to RISK-6 await the owner.
Scenario sign-off: not yet.

- run 1, 2026-12-01, 8.65/10, fail (independent reviewer; brief threshold 8.8, R-0005)
  Rubric: actionability 8.5, specificity 9.0, consistency 7.5, structure 9.5, disambiguation 8.5,
  reference clarity 9.0. Minimums for MEDIUM met (6 anti-pattern rows, 13 error rows, 3 worked
  examples); `design.md` 12 279 of 12 288 bytes. `openspec validate toy-library-example --strict`:
  valid. Task gate in `tasks.md` (`make lint check-quality`, P-0049) matches `AGENTS.md`.
  Gaps:
  - A `tasks.md` 1.4, `design.md#tests`: `tests/unit/tooling/test_lanes.py:507` asserts ci.yaml has
    exactly the five jobs `style … feature`; adding job `example` turns it red, and "No existing
    test moves or is rewritten" is false. Fix: add `test_lanes.py` to 1.4 (update the job list,
    add a test of the `example` job: no setup action, `cache-suffix: example`, `make
    check-example`) and drop the claim.
  - B `specs/…/spec.md` MODIFIED scenario *a change to the example only*, `tasks.md` 1.5: no test
    proves or maps it, so 1.5 cannot name it in the map. Fix: A's new test, listed as T8 in
    `design.md#tests`, mapped in 1.5.
  - C `tasks.md` 1.1 ∥ 1.2: 1.1's test reads `examples/toy-library/uml/prefixes.yaml`
    (`design.md#d-4`), which 1.3 creates. Fix: move `uml/prefixes.yaml` into 1.1's files.
  - D `design.md#d-3`, `tasks.md` 1.3: `PYTHON_PATHS` gains `examples`, so `check-style` runs
    `ruff format --check` and ruff lint (PLR2004, C90…) over the example; the page's code (e.g.
    the one-line calls with a magic trailing comma in step 6) will be reformatted, against 1.3's
    accept "the code is the page's except D-6's changes". Fix: D-1/1.3 say the example is
    ruff-formatted and lint-clean and the page shows it as formatted; accept on behaviour and
    names, not on the page's literal text.
  - E `proposal.md` vs PLAN: the contradictions go beyond the three in `tasks.md` *Open issues*
    *EPIC text to align* (banner, Q-6, `token.py`): also *What Changes* and *Impact* (missing
    `release-please-config.json`, `tests/changed.py`, `check_example.py`, `generate.adoc`, the
    `build-docs` flag, the symlink, the example lock), the rabbit-hole "spike before relying on
    symlinks", the open todo "derive the PLAN", and the EPIC's RISK ids. Fix: list them all in
    that todo, or align the EPIC in 0.1.
  - F `tasks.md` 0.1: "RISK-1 to RISK-6 (`inputs/qa.md`)" is ambiguous: EPIC RISK-3/RISK-5 (key,
    budget) are design RISK-5/RISK-4. Fix: cite `design.md#risks--trade-offs` and state the
    EPIC's RISK ids are superseded.
  - G EPIC *How it succeeds* row 1 ("rename a route in a scratch branch turns it red") has no task;
    1.3 substitutes an edited expected line. Fix: add the scratch-branch break to 1.6, or record
    the substitution as a DEC.
  - H `specs/…/spec.md` *Every docs include resolves*: "`make build-docs` SHALL fail on any
    Asciidoctor warning" has no scenario and no mapped test (T7 is a CI run). Fix: a scenario and
    a unit test that `build-docs` carries `--log-failure-level=warn`, mapped in 2.4.
  - I `tasks.md` 2.2: "`make build-docs` (from a full clone, P8)" names no actor or place;
    builders work in linked worktrees, which P8 says cannot build. Fix: the lead runs it in the
    main checkout or a `git clone` under `temp/`, command named.
  - J `tasks.md` 1.6: "record the job's time, cold or warm" against a cold budget. Fix: the first
    run under the new `cache-suffix` key is cold by construction; record that run, say so.
  - K `design.md#d-4` "P1's drawing": the probe `temp/probe/draw_tutorial.py` is uncommitted and
    exists only in this worktree. Fix: name its path in D-4, or state the builder draws from step
    2's tables.
  Note: `design.md` has 9 bytes of budget left; fixing A to K needs bytes moved out (the owner
  decides whether to exceed the budget).
  Accepted gaps: none (owner decides).
- fix pass after run 1 (planner, 2026-12-01, not re-scored): A to K fixed; `proposal.md` aligned
  with the PLAN (E); `design.md` 12 283 bytes, within budget (D-6 shortened, its includes read from
  D-1); the drawing probe kept as `inputs/draw_tutorial.py` (K).

- run 2, 2026-12-01, 9.1/10, pass (the gaps of run 1 only)
  Independent reviewer. `openspec validate toy-library-example --strict`: valid. `design.md`
  12 283 bytes (MEDIUM 12 288).
  Rubric: actionability 9.0, specificity 9.0, consistency 9.0, structure 9.5, disambiguation 9.0,
  reference clarity 9.0 (weighted 9.08).
  Run-1 gaps:
  - A closed: task 1.4 edits `tests/unit/tooling/test_lanes.py` (the five-job assert at l.507,
    `test_the_pr_gate_runs_the_static_checks_and_the_feature_tests_only`, checked); T8 added;
    `design.md#tests` lists it as rewritten.
  - B closed: T8 proves *a change to the example only* (`ci.yaml` `paths-ignore` holds no
    `examples/`, checked); 1.5 maps it.
  - C closed: `uml/prefixes.yaml` is in 1.1's files.
  - D closed: D-1 and 1.3 accept the ruff-formatted code on behaviour and names.
  - E closed: `proposal.md` uses `sign_token.py`, no "Shaped, not planned", no spike left
    (l.219); the todo is ticked.
  - F closed: 0.1 cites `design.md#risks--trade-offs` as the one numbering.
  - G closed: 1.6 adds the scratch-branch rename of `…/transitions`.
  - H closed: scenario *a warning in the docs build* in the spec, T7 in `test_lanes.py`, mapped in
    2.4 (`Makefile` l.452 has no `--log-failure-level` today, checked).
  - I closed: 2.2 names the lead, the main checkout and `make install-antora build-docs`.
  - J closed: 1.6 records the cold first run and a warm one.
  - K closed: D-4 and 1.1 port from `inputs/draw_tutorial.py`.
  New gaps:
  - L `tasks.md` *Verification* "T1 to T5 green" omits T7 and T8. Fix: "T1 to T8".
  - M `tasks.md` 2.2: the lead checks out the stage-2 branch in the main checkout, which other
    sessions share (it is on `develop`). Fix: say the main checkout is idle then, or build from a
    `git clone` under `temp/`.
  Accepted gaps: none; score accepted by the owner on 2026-12-01 (8.8 passes, R-0005).
