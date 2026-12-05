# Hand-over: docs-first-hour, after stage 4

## Done
Stage 1 (the first hour), PR #779. Stage 2 (the structure), PR #790. Stage 3 (the splits), PR
#801. Stage 4 (freshness and decision history), this note's PR: `check-docs` fails a page without
`:page-quadrant:` or, but for archive pages, a `:page-checked:` date (D-11, in force on every
page); every product page checked against the code and dated 2026-12-05, its wrong facts fixed
(`evidence/page-check.md`, one row per page); ADR-006 to ADR-018 from the decision log of
2026-11-05, the log an archive page with a "Now" column (D-13); `howto/linkml-from-diagrams.adoc`
with its M2 cold read (stuck 0); upgrade notes for every breaking release from 0.16.0 to 0.29.0;
`develop/agents.adoc#revised` and `AGENTS.md` state the rule; three in-flight plans' open tasks
name the `howto/` paths. Tasks 0.x to 4.6 ticked; 4.7 is done but for the acceptance and the
archive.

## Decided since the PLAN
D-16 to D-33, F-1 to F-26 (design.md, Delivery decisions and the four "Stage N review" sections).
Stage 4's: 4.1 beside Wave B, seven page-check groups, quadrants, in-flight paths in open tasks
only (D-32); ten review findings re-labelled Critical and fixed, the rest under the floor (Stage 4
review); the checker's unmet item fixed with the owner's yes and one more full-gates run (D-33).

## Open
- **Acceptance (the owner's):** M1 to M4 of `features/docs_first_hour_manual.feature`. M2 is
  recorded (`evidence/cold-read.md`, stage 4). M3: the stage 4 `make build-docs` showed the three
  example redirects (`user-manual/install` → `howto/install`, `user-manual/index` →
  `howto/index`, `tutorials/getting-started` → `tutorials/first-api`); the owner opens them. M4:
  `make check-example-release` against the pinned `v0.29.0` (the nightly of 2026-12-05 02:05 UTC
  passed it). The verdict goes in `evidence/acceptance.md`.
- **Archive** (`openspec archive docs-first-hour --yes`, own PR) after the acceptance: first the
  two hand-offs of tasks.md "Open issues" (B16: the generated reference pages and rewrites; B17:
  first-react-app), each a todo in its backlog row or change; 4.7's archive box last.
- **Todos the page check left** (`evidence/page-check.md`, "Todo" column; none is a wrong fact):
  B16 candidates (`reference/index.adoc` shape, the hand-written reference pages, a log-message
  map), `generation.adoc`'s module diagram without `rp_prefixes`, dated measurements (`questions.adoc`
  0.21.0 sizes, 24 targets), a `run one rp-generate target` option (a toolkit feature), the
  nav's how-to groups against `howto/index.adoc`'s, upgrade notes before 0.15.0 and the older ones'
  form, the C4 and start-up diagrams' missing parts, `rp-catalogue` and `rp-prefix-registry` use
  cases, `Seeded`'s three optional fields on `howto/test.adoc`.
- **D-25:** lift the `opentelemetry-api<1.46` cap when a FastAPI release calls `get_logger` by
  keyword; develop's cap has no CHANGELOG "Fixed" entry (not this change's).
- Carried from stage 1: toolkit issues #781 and #782 (revisit `tutorials/first-api.adoc` steps 2
  and 4 when they land); B3 notes stand (the `check-example` paragraph of `develop/testing.adoc`,
  `nightly.yaml` job `example-release`, `test_lanes.py` T4; the MODIFIED CI requirement, rebased on
  B1's archived text by the second to archive).
- **Session hygiene met this stage:** `make reindex` failed twice on another session's index lock;
  `gitnexus clean --force` then `analyze --force` in the worktree's own `.gitnexus` fixed it. A
  builder's new scenario-map row must name a scenario the spec has: `make check-quality` does not
  run `make check-map`, only `make check-all` does.

## Next
The acceptance demo of M1 to M4 with the owner, then the archive PR. Read first: this note's Open,
`features/docs_first_hour_manual.feature`, tasks.md "Open issues" and §4.7.

## Prompt
Act as the team lead (meaningfy-building:team-lead) and close the OpenSpec change `docs-first-hour`
in rdf-persistence (backlog B15 of toolkit-critical-review), following epic-delivery and
spec-stewardship. Start from openspec/changes/docs-first-hour/handover.md (stage 4 merged).

Where: create /home/lps/work/workspace-charm/rdf-persistence/.worktrees/docs-first-hour on a new
branch `docs/docs-first-hour-archive` from origin/develop, and work only there. Never edit the
main checkout or another worktree: other sessions run in parallel.

Steps: run the acceptance demo of M1 to M4 with me (features/docs_first_hour_manual.feature; M2 is
recorded, M3 needs a `make build-docs` in a clone under temp/ after `make install-antora`, M4 is
`make check-example-release`), one scenario at a time, and record my verdict in
`evidence/acceptance.md`. Then the B16 and B17 hand-offs of tasks.md "Open issues" as todos where
those backlog rows live, every task box ticked or struck with its reason (P-0057), `openspec
archive docs-first-hour --yes`, `make check-docs`, `openspec validate --all --strict`, and one PR.

Authority: commit, push, open the PR into develop and merge it with `gh pr merge <n> --merge
--admin` only on green CI, for this change only. Filing GitHub issues needs my yes. No release.
Questions to me in one round (R-0014). Close: remove the worktree and the merged branch. Report:
what was done, how it was checked, what was not done.
