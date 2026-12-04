<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of generator-boundary

- **Backlog row:** B10 "The generator boundary, option B", LARGE, wave 5, of
  `openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md` § Backlog
  (row 5, second), approved by the owner on 2026-12-04. Need: option B needs UI hints, derived roles
  and workflows, and a generator off library internals.
- **Findings (Appendix A of p8):** F-P1A-005 (with F-P0-006, F-P1B-017, F-P7-017), F-P1B-013,
  F-P1B-014, F-P1B-015, F-P1B-016, F-P1B-018, F-P1B-019, F-P6-003, F-P1A-022, F-P0-007. Evidence in
  `analysis/p0-baseline.md`, `p1-code-library.md` (F-P1A), `p1-code-api-generator.md` (F-P1B),
  `p6-generate-or-configure.md`, `p7-maintainability-tests.md`.
- **Open question carried:** Q-02 (on the EA-first path, which file is the master; the drift check).
- **Risk named in P8:** medium; the EA path gains a drift check; LinkML-first roles and workflows
  become derived.
- **Direction:** `analysis/p6-generate-or-configure.md` § Owner's decision, option B (2026-12-03):
  generate contracts (Pydantic, TypeScript types, a typed client), configure behaviour at run time in
  W3C forms (SHACL and SHACL UI hints, JSON-LD frames, an ODRL-vocabulary policy, workflow files),
  "workflow files (as today), generated from the model's state diagrams on both paths". Accepted
  risk: SHACL 1.2 UI is a Working Draft (F-P4-014).
- **Depends on:** B2 `record-rules-and-decisions` (writes option B into `AGENTS.md` principle 2:
  "That data is still generated from LinkML, never written by hand"; its design D-1); B5
  `enforcement-in-the-core` (the policy file, `PolicyDocument`, `load_policy`; its DEC-6, design
  D-2). Runs beside B6 (split the API kit; shaped in parallel, its change id set by its planner). Consumed by B7 (typed client), B11
  (generic React layer), B12 (model extension).
- **Planner's brief:** the lead's common brief for B3 to B5, read as B6 and B10, and the B10
  personal brief (2026-12-04), in the lead's session scratchpad: questions go to the developer in
  one round; each is assumed (recommended option) and marked ASSUMPTION in the text.
