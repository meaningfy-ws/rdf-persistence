# Seeds (secondary, never groomed)

Shaped 2026-12-04 by a planner subagent of the lead's shaping session, from the approved backlog of
the archived review `openspec/changes/archive/2026-12-04-toolkit-critical-review/` (`R/`).

## The seed

Backlog row B15 "Docs: restructure and first hour" (MEDIUM, MWBv2 cost none, depends on none):
"the adopter's first hour fails today and needs no code to fix". Scope as briefed by the lead: new
nav and start page with three doors (adopter, consumer developer, contributor); the user manual
dissolved into how-to pages; the 16 splits; the Archive section (34 background pages plus
`open-decisions`); quadrant and last-checked tags enforced by `check-docs`; `tutorials/first-api`
(G1) with its example tested against its pinned release; `reference/upgrade-notes`; ADRs from the
decision log (G11); the LinkML-first how-to (G6).

Findings answered: F-DOC-003, F-DOC-004 (same work as F-P4-018), F-DOC-006, F-DOC-008, F-DOC-009,
F-DOC-011 to F-DOC-014, F-P2-012, F-P0-010, F-P3-011.

Owner decisions of 2026-12-04, not reopened: D-Q1 to D-Q5 (see [qa.md](qa.md)).

## What was read

- `R/analysis/p8-synthesis.md`: § Backlog (row B15), § Docs restructure (problem, target tree,
  first-hour path, page map, gaps G1 to G12, the cut into three docs EPICs, D-Q1 to D-Q5), § Open
  questions (Q-08, Q-09), § Owner's decision, Appendix A rows of the findings.
- `R/analysis/docs-inventory.md` rows F-DOC-003 to F-DOC-015; `p0-baseline.md` F-P0-010;
  `p2-history.md` F-P2-003, F-P2-012; `p3-declared.md` F-P3-011.
- `R/tasks.md` § Open issues (the B15 todo for Q-09).
- On develop at `a6768f990`: `docs/modules/ROOT/` (`nav.adoc`, `index.adoc`, the 89 pages by path,
  `tutorials/getting-started.adoc`, `tutorials/toy-service.adoc`, `architecture/open-decisions.adoc`,
  `architecture/generation.adoc`, `develop/agents.adoc`, `develop/index.adoc`,
  `develop/testing.adoc`), `docs/tools/check_docs.py`, `docs/tools/check_example.py`,
  `docs/antora.yml`, `docs/antora-playbook.yml`, `examples/toy-library/`, the getting-started
  example and its test, `CHANGELOG.md`, `release-please-config.json`, `.github/workflows/`,
  `Makefile` (docs and example targets), `openspec/specs/rp-developer-checks/spec.md`,
  `rp-release/spec.md` (headings), the in-flight changes' page references, `AGENTS.md`,
  `README.md`.
- Model folder: `openspec/changes/archive/2026-12-03-toy-library-example/`.

The re-check of each finding is [recheck.md](recheck.md).
