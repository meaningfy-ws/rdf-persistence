# Retrospective: docs-client-side, stage 1 (2026-12-05)

Question asked: where did stage 1's time go, and what should stage 2 do differently? Source:
`session-retrospective` (`session_digest.py --days 1`, `epic_report.py`), counts only; the digest
stays outside the repository. Its parser warned of 7.2 % unknown transcript records, so the numbers
are lower bounds. Cost per session was not recorded (`cost_usd` 0); the epic's estimate across its
four sessions (shaping included, phase guessed there) is about USD 5.

## The numbers

| Measure | Value |
|---|---|
| Epic session wall time (to the digest run) | 9,946 s, about 2 h 46 min |
| Model time, lead / subagents | 337 s / 100 s |
| Subagents | 4: two builders (1.1; 1.2 with 1.3), one checker, one L2+L3 reviewer |
| Review rounds (result lines) | checker 1 (`pass`, 0 findings); reviewer 1 (5 Suggestions, 0 accepted) |
| Fix passes | 0 (no Critical, no Warning) |
| `make check-all` runs | 2 started: the first stopped by the lead for a stale base (#825 merged); the second stopped at the 30-min background limit while the feature lane queued |
| Feature lane | waited 5,437 s in the shared test queue, ran 140 s (382 passed) |
| Rebases | 2: onto #825 (one CHANGELOG conflict, both sides kept), onto #831 and #835 (clean) |
| Reindex | 2, each through the coordinating session's slot |

## What went well

- The SMALL review set held: one checker and one L2+L3 pass, no second round.
- 1.2 and 1.3 went to one builder in sequence instead of two in parallel: no shared-file risk, one
  spawn saved, about 2 min.
- After the gate run was cut, only the missing lane (`make test-feature`) ran again; the unit lane's
  11,454 passes were reused (P-0049).
- Relayed approvals from the coordinating session were not taken as the owner's yes; the owner gave
  it in this session.

## What cost time or slipped

1. **Waiting, not work.** The test queue took about 55 % of the wall time. The first `check-all`
   used the default 30-min background limit and was stopped before its feature lane ran.
   *Next time:* start `make check-all` with the longest background timeout (2 h).
2. **A gate on a base about to move.** `make check-all` started while #825 was about to merge, and
   was stopped when it did. *Next time:* when the coordinating session announces an imminent merge
   that the PLAN says to rebase on, rebase first, then run the full gates once.
3. **Red-first not seen** in 1.1, though the brief named the expected `AttributeError` (DD-2).
   Accepted on T1's exact asserts. *Next time:* the brief asks for the red run's one-line output in
   the report, so a missing red run shows as a missing field.
4. **The spec and D-2 disagreed** on what a failure names; the clarity gate and the sign-off did
   not catch it, the reviewer did (S1). Reconciled by DD-4.
5. **The scenario map's shape** (one row per test id) did not fit tasks.md's "one row per ADDED
   scenario". Settled by DD-3; stage 2's T2 follows it.

## For stage 2

Points 1 to 3 go into the stage-2 lead's start: long timeout for `check-all`, rebase before the
full gates, the red run's line as a report field. S2 and S5 are cheap to fold into task 2.1
(`handover.md`).
