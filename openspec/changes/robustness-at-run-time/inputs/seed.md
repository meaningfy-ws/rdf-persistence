<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of robustness-at-run-time

- **Backlog row:** B14 "Run-time robustness", MEDIUM, row 12 of
  `openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md` § Backlog,
  approved by the owner on 2026-12-04. Need: in-process events, in-memory dumps, locks and extra
  round trips limit scale.
- **Findings (Appendix A of p8):** F-P1B-024, F-P1A-012, F-P1A-013, F-P1A-014, F-P1A-017,
  F-P1A-018, F-P1A-021, F-P1A-024, F-P1A-025, F-P1A-028, F-P1B-004, F-P1B-010, F-P2-015, F-P7-018,
  F-P4-017. Evidence in `analysis/p1-code-library.md` (F-P1A), `p1-code-api-generator.md` (F-P1B),
  `p2-history.md` (F-P2), `p4-landscape.md` (F-P4), `p7-maintainability-tests.md` (F-P7).
- **Open questions carried:** Q-18 (test-control tooling in the wheel or an optional extra; D4
  recommended (b)), Q-19 (same-id restore or store move; D4 recommended (a) only if the consumer
  holds tenant IRIs in links, else (d)). Q-18 was handed over by B3 (`faster-tests-and-ci-lanes`
  DEC-11).
- **Risk named in P8:** medium: a same-id restore or a store move changes tenant handling (Q-19).
- **Depends on:** none in P8; overlaps the in-flight `second-store` (stores) and `ldes-view`
  (events). In the backlog order B14 comes after B4 `split-the-session`, B5
  `enforcement-in-the-core` and B6 `split-the-api-kit`, which touch the same files.
- **Planner's brief:** the lead's common brief for B3 to B5 (applied to B14) and the B14 personal
  brief (2026-12-05), in the lead's session scratchpad: re-check every finding on develop
  `9e2de5aa6`, plan only what remains, measure first where a figure is unmeasured, the simplest fix
  first (R-0021), generic only.
