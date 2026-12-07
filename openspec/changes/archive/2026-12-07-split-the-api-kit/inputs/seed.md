<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of split-the-api-kit (backlog B6)

The seed is backlog row 5, **B6 Split the API kit, serve every library feature**, of the toolkit
critical review, approved by the owner on 2026-12-04:
`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog.

| Field | Value (as P8 states it) |
|---|---|
| Wave | 5, beside B10 |
| Appetite | LARGE |
| Why | half the collaboration has no route; the API is the second hotspot |
| Findings | F-P5-001 (critical), F-P0-002 (with F-P1B-001, -002, -027, F-P7-016), F-P7-012, F-P1B-003, F-P1B-006 to -009, F-P1B-011, -012, -025, -026, F-P2-018, F-P4-011, -012, -016, F-P1A-027 |
| Risk | medium: the first consumer's routes for comments, files and dump may be replaced (unverified, Q-25) |
| Depends on | B5 (`enforcement-in-the-core`), B3 (`faster-tests-and-ci-lanes`) |
| Open questions | Q-04, Q-25 |

The lead's brief added, for this change (2026-12-04):

- The API kit is split behaviour-preserving, as B4 splits the session: a face and its parts, test
  edits allowed per stage within a stated list, the size guard lowered each stage
  (`openspec/changes/split-the-session/design.md`). Measure again on `develop`.
- New routes sit on B5's decision point, not on the REST gate alone (`enforcement-in-the-core`
  DEC-1, D-6 `checked_session`, `caller_of`, DEC-12 the contract for later surfaces). B5 rewires
  many `kit.py` lines: state the order (B6 after B5's stage 2) and keep the split compatible with
  B5's named functions.
- A route that serves a library feature is made where the toolkit makes routes today; follow the
  option B rule (contracts generated, behaviour configured at run time), recorded by
  `record-rules-and-decisions` DEC-1.
- Generic only: what a consumer's existing routes may be replaced by is said in generic terms;
  Q-25 goes to the developer.
- The questions go to the developer in one round; each is marked as an ASSUMPTION in the text.

The finding texts are in the stage reports of the same folder (`p0-baseline.md`,
`p1-code-api-generator.md`, `p2-history.md`, `p4-landscape.md`, `p5-target.md`,
`p7-maintainability-tests.md`); their state on today's `develop` is in [recheck.md](recheck.md).
