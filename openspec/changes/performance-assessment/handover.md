# Hand-over: performance-assessment, stage 1 part way

Written 2026-12-21 by the lead. The PLAN is accepted by the owner at 8.9/10
(`evidence/clarity-gate.md`, *Owner acceptance*).

## Done

- Tasks 1.1 to 1.6 on `feat/performance-assessment-1`: the four profile files
  `tests/perf/store/test_profile_{write,listing,referrers,events}.py`, each green at its smallest
  node id; `make lint check-quality` exit 0. No production file changed.
- Builder smoke figures (load average 18 to 21 on 20 cores) are not figures and are discarded.

## Open

The idle runs (tasks 1.8 and 1.9) and the figures that rank the findings (1.10) need a quiet
machine (D-2, DEC-12, RISK-1). At 2026-12-21 07:20 the load average was 22 on 20 cores, with 38
test or build processes and 5 containers of other sessions running, so no run would count.
Owner: schedule a window in which no other gate runs (or say "measure anyway, noted as loaded").
Until then stage 1 is not finished and is not merged.

## Next

Stage 1, tasks 1.7 (probes h4 and h5, can run on a loaded machine), then 1.8 to 1.11 in the
quiet window. Record `uptime` beside each measurement. Q-7 runs on its recommendation (a), the
512 MB Fuseki heap.
