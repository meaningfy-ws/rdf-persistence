# Acceptance report: performance-assessment

Change: `openspec/changes/performance-assessment`. Appetite: SMALL, one stage. Written 2026-12-21.

## 1. In short

Five open issues each held a suspected slowness, and none had a measurement. This change measured
all five against a real triple store (Fuseki) at growing sizes, ranked the costs, and posted the
figures on the five issues. For the people who use the toolkit nothing changed: no production code
and no performance budget was touched. What changed is that the owner can now pick fixes from a
ranked list. Three costs are findings, the worst being the "not held by" listing page (4.6 s at
10,000 held items against a 300 ms budget).

## 2. What was done

- **Stage 1** ([PR #1142](https://github.com/meaningfy-ws/rdf-persistence/pull/1142)): four new
  performance test files and one helper file under `tests/perf/store/`, then the measured profile
  (`evidence/profile.md`) and the issue drafts.
- **Issue comments** ([PR #1151](https://github.com/meaningfy-ws/rdf-persistence/pull/1151) records
  the links), posted after the owner approved all drafts on 2026-12-21:
  - #963: <https://github.com/meaningfy-ws/rdf-persistence/issues/963#issuecomment-7910482315>
  - #971: <https://github.com/meaningfy-ws/rdf-persistence/issues/971#issuecomment-7910482739>
  - #125: <https://github.com/meaningfy-ws/rdf-persistence/issues/125#issuecomment-7910483185>
  - #1052: <https://github.com/meaningfy-ws/rdf-persistence/issues/1052#issuecomment-7910483535>
  - #252: <https://github.com/meaningfy-ws/rdf-persistence/issues/252#issuecomment-7910483932>

## 3. How it was done

Each suspect ran through the example service in one process, against Fuseki with the test heap of
512 MB, at the sizes the PLAN set. Each file ran three times, and a figure is the median of the
three run medians. A cost counts as a finding when it is over its budget in every run, or when the
smallest run at a size is slower than the largest run at the size before it by more than the size
ratio (faster than linear growth). Tests print times and assert only correctness. The slow
stream test was bisected to one commit.

## 4. Decisions to vet

- **Measured on a loaded machine** (owner, 2026-12-21: "measure anyway, figures marked loaded"):
  the machine never went idle (load 14 to 29 on 20 cores), so all times are inflated and the
  ranking is indicative. A finding rests on the range ends, so load can hide one, not invent one.
  Recommendation: accept; re-run a fix's figure on a quiet machine before closing its issue.
- **Fuseki heap kept at 512 MB (Q-7 a)**: the 100,000-size runs for #963 and #252 failed in setup
  (quad import timed out), so those sizes are "not measured". Recommendation: accept; raise the
  heap only if the owner wants the 100,000 figures.
- **D-9**: the helper functions are copied into `profile_support.py`, because rules forbid a test
  file importing another test module. Risk: the copies can drift. Recommendation: accept.
- **D-10**: the review (`critical=0 warning=4 note=3`) was answered by leaving all findings under
  the floor; the checker passed. Recommendation: accept.
- **DEC-11 to DEC-14** (sizes, "idle", no new budget, no re-baseline of #971): accepted by the
  owner on 2026-12-19.

## 5. Demo and assessment

No demo. The change adds or alters no use case: it adds measurements, and the demo applies to an
EPIC that delivers a use case (`verification-validation.md`). Checked instead against the success
measure ("a ranked list with a figure and method per row in `evidence/profile.md`, and no budget
raised or deleted"): **pass**. The profile holds the ranked list with figures, ranges and method;
PR #1142 changes no production file, and the two budget constants (`PAGE_MEDIAN_MS` 300,
`STREAM_MEDIAN_MS` 1,045) are unchanged. Full local gates passed (`make check-all`, 13,600 tests).

## 6. Measurements

The PLAN's targets are the budgets of design D-4 and the superlinear rule of D-5. Times in ms.

| Suspect | Target | Measured (range) | Result |
|---|---|---|---|
| #963 `not_held_by` page, 10,000 held | under 300 | 4,596 (4,052 to 5,481) | finding 1, also superlinear |
| #963 `held_by` page, 10,000 held | under 300 | 1,663 (1,518 to 2,000) | finding 2 |
| #971 stream of 1,226 | under 1,045 | 1,880 (1,537 to 2,073) | finding 3; first bad commit `25291d760` |
| #125 down bus, open stream (h4) | commit reaches stream | no event in 3 s | probe fails, unranked |
| #125 shutdown, open stream (h5) | stream ends | still open after 3 s | probe fails, unranked |
| #1052 write of 1,000 chapters, Fuseki | growth not above linear | 3,631; growth 0.75 | not a finding |
| #252 referrers page, 10,000 books | no budget | 1,407; ratio 8.7 against 10 | near the line |
| #125 relay, resume, fan-out at 1,000 | no budget | 1,302, 1,382, 4,148 | not findings |
| #252 delete, refused cascade (499) | no budget | 220 (10,000 books), 10,657 | not findings |

Unmeasured: 100,000 items for #963 and #252 (setup timed out at the 512 MB heap).

## 7. Left open

- Fixes are outside this change: the owner picks from the ranked list, and each pick is its own
  small change or EPIC.
- The 100,000-size figures are missing; the referrers page and the event resume sit near the
  superlinear line and could be findings on a quiet machine.
- The profile test files stay in the performance lane without a budget (DEC-13), so
  `make test-perf` runs longer. The owner may drop them.
- #1052 may be closable (no finding on Fuseki); that is the owner's call.

## 8. Your answer

Reply `accept performance-assessment` or `reject performance-assessment: <what is wrong>`.
