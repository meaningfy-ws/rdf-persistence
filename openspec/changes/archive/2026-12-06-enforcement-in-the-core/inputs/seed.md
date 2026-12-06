<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of enforcement-in-the-core

- **Backlog row:** B5 "Enforcement in the core, one policy", LARGE, wave 4, of
  `openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md` § Backlog
  (row 4), approved by the owner on 2026-12-04. Need: every surface after REST needs one
  enforcement point (the review's DEC-13).
- **Findings (Appendix A of p8):** F-P5-005 (critical, with F-P4-004), F-P1A-003, F-P5-006,
  F-P5-011, F-P1A-008, F-P4-005, F-P4-015, F-P3-012, F-P1A-004, F-P1A-016, F-P1A-030, F-P1B-022,
  F-P1B-023, F-P3-004. Evidence in `analysis/p1-code-library.md` (F-P1A), `p1-code-api-generator.md`
  (F-P1B), `p3-declared.md`, `p4-landscape.md`, `p5-target.md`.
- **Open questions carried:** Q-20 (SHACL in the core), Q-21 (what a delete event discloses),
  Q-27 (order with `fine-grained-access`).
- **Risk named in P8:** access set-up moves from the API kit to the core; one policy file replaces
  the YAML roles.
- **Direction:** `analysis/p6-generate-or-configure.md` § Owner's decision, option B: behaviour is
  configured at run time in W3C forms, access as one policy file in the ODRL vocabulary, compiled
  into the enforcement point (F-P5-005); `analysis/p5-target.md` concepts `EnforcementPoint`,
  `ServiceAgent`, `odrl:Constraint`, stories S4, S5, S7.
- **Depends on:** B4 `split-the-session` (merged as a plan, #769; its design § "The seam for B5"
  names `SessionScope`), B1 `safe-defaults-and-green-nightly` (tenant creation closed by default,
  `open_schema_session`), B3 `faster-tests-and-ci-lanes` (#770).
- **Planner's brief:** the lead's common brief for B3 to B5 and the B5 personal brief (2026-12-04),
  in the lead's session scratchpad; the lead's resume message of 2026-12-04 ("go ahead, finish":
  no question round, the recommended options taken).
