<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of model-extension

- **Backlog row:** B12 "Model extension and W3C vocabularies", MEDIUM, order 10, of
  `openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md` § Backlog
  (line 103), approved by the owner on 2026-12-04. Why: "consumers cannot extend toolkit classes;
  comments, files and provenance lack their W3C forms". Risk: "low: additive".
- **Findings (Appendix A of p8):** F-P5-010, F-P5-007 (F-P4-008), F-P5-012 (F-P4-009), F-P4-007,
  F-P4-010, F-P4-014, F-P4-021, F-P1A-015 (the CURIE half; the subclass half was fixed by the
  archived `class-hierarchy-parts`). Evidence in `analysis/p5-target.md` (§ Target concepts, § The
  model's read-back, the findings table), `analysis/p4-landscape.md` (rows F-P4-007 to -010, -014,
  -021), `analysis/p1-code-library.md:408` (F-P1A-015), `analysis/model/target_concepts.yaml` (the
  51 associations; the 15 that start at a toolkit class are lines 77-80, 94-103, 117-118) and
  `analysis/model/target.uml-report.txt` (the ten `not-generated` lines).
- **Open questions carried:** Q-23 (how a consumer extends a toolkit class: (a) a declared mixin or
  slot set, the toolkit stays generic; (b) move such links into the toolkit; D4 recommends (a)),
  Q-24 (the tenant as a first-class concept: (a) yes, as modelled; (b) policy only; D4 recommends
  (a)).
- **Depends on:** B10 `generator-boundary` (its annotations `rp_policy`, `rp_workflows`, and its
  reading interface, DEC-1); B6 `split-the-api-kit` (the comment and file routes, D-7, and the
  generated bodies, D-8); B5 `enforcement-in-the-core` (relation constraints, F-P5-011); the
  archived `class-hierarchy-parts` (owned part hierarchies, `most_specific`).
- **Planner's brief:** the lead's common brief for B3 to B5, applied to B12, and the B12 personal
  brief (2026-12-05), in the lead's session scratchpad: questions go to the developer in one round;
  each is assumed (recommended option) and marked ASSUMPTION in the text; read P5, P4, the toolkit's
  LinkML schemas under `rdf_persistence/model/` and the archived `class-hierarchy-parts`; plan the
  extension mechanism (mechanism, generator handling, IRIs) and the W3C mapping of comments, files
  and provenance, additive and without data migration where possible; say what B10's annotations
  already cover; generic only.
