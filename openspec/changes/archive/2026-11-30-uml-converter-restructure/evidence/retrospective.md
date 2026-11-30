# Retrospective: uml-converter-restructure

**Question:** where did the epic's time, cost and review rounds go, stage by stage, and what
should the next restructure plan for?

**Source:** the transcripts of 30 November 2026, read with `session-retrospective`
(`session_digest.py --days 1`, then `epic_report.py`). This page holds counts only. The digest
stays outside the repository.

## Counts

| | Value |
|---|---|
| Epic session (delivery) | 1 session, 14:44–21:37 UTC (about 6 h 50 min); no compaction |
| Sessions filed under the epic | 3: the delivery session, part of the shaping session, and one stub |
| Estimated cost of the epic | about $41: lead $17, subagents $23 |
| Subagents | 22: 11 builds (the lead re-briefed the same builder twice: for 1.3 under D-5, and from 3.1 to 3.2), 10 reviewers and checkers, 1 explorer |
| Pull requests | 4 (#580, #585, #589, #591), each merged on green CI after a green `make check-all` |
| Full gates (`make check-all`) | 6: two per stage, one before the PR and one after the fix pass, plus `make check-generated` each time |

**Estimated cost by stage:**

| Stage | Cost | Breakdown |
|---|---|---|
| 1 | about $11 | build $5, lead $5, review $1 |
| 2 | about $10 | build $4, lead $5, review $1 |
| 3 | about $7 | build $1, lead $4, review $2 (the full review: four passes) |
| Guessed or unstaged | about $10 | |

**Review rounds and findings** (from the result lines):

| Stage | Review set | Findings | Fixed | Checker |
|---|---|---|---|---|
| 1 | L2+L3, one pass | 9 (0 Critical) | 2 by the lead; 4 moved to stage 2 | pass, 2 |
| 2 | L2+L3, one pass | 4 (0 Critical) | 3 docstrings in stage 3 | pass, 0 |
| 3 | L1, L2, L3, L4+L5 (full) | 22 (0 Critical) | 6 by the lead; the rest #590 | pass, 0 |

**Caveats:**
- The costs are estimates, shared out by tokens.
- About 20 % of the epic's cost sits in rows filed by a guess rather than by a mark line.
- The digest skipped 7.2 % of transcript lines as an unknown record type, so the costs are a lower bound.
- `make install` was the slowest command by total time: 4 runs, about 8 min.

## What the numbers and the record show

1. **Characterisation first paid off.** The error-matrix fallback fired once (D-8): a shared
   association-class test would have dropped a problem from the output, and S2 caught it before
   any commit. No golden changed in a commit that moved code.
2. **The stage-1 goldens were too weak for stage 2's moves.** The stage-1 review found this (D-7),
   and task 2.0 sharpened them on unchanged code. For the next restructure: plan a
   characterisation task per stage, against that stage's moves, not only one at the start.
3. **"Bodies unchanged" met the Xenon module-rank gate twice** (D-5, D-9). A pure split leaves a
   small module whose average complexity is rank B. A restructure PLAN should budget for
   statement-preserving extractions up front.
4. **Builders' task gates rarely selected tests.** A fresh builder worktree has no selection seed,
   and copying the stage seed in did not help. So `make test-changed` fell back to the full fast
   lane (about 12,600 tests, 6–8 min, up to 20 min waiting in the queue behind a parallel epic) on
   every task. `make test-changed check-quality` also runs the cheap checks last, so one Xenon
   failure surfaced after 26 minutes. Running `make check-quality` first would show it in under a
   minute.
5. **The re-index failed twice** while the session's GitNexus server held the graph database, so
   `detect_changes` was skipped at stages 2 and 3 (#590).
6. **Report hygiene:** two builder reports needed a lead check (T1): one had no test count, and
   one had not finished its gate. A repo-wide `ruff check --fix` touched archived files once; the
   standing brief now asks for paths.
