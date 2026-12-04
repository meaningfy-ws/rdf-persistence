# Hand-over: docs-first-hour, after stage 2

## Done
Stage 1 (the first hour), PR #779. Stage 2 (the structure), PR #790: 14 pages moved with
`:page-aliases:`, the user manual merged into `howto/index.adoc` as *Build an application*, the
navigation ordered by kind with the background study under Archive, the start page with three doors.
The built site redirects all 19 old paths (tasks.md 2.4). An OpenTelemetry release broke the
first-api example mid-stage; develop's cap (`77a8f6fe8`, #789) fixed it, and the lead's duplicate
PR #792 was closed (D-25).

## Decided since the PLAN
D-16 to D-26, F-1 to F-6 (design.md, Delivery decisions, "Stage 1 review", "Stage 2 review").

## Open
- **Other changes' PLANs name old paths (D-23).** Each re-points its own text when it next edits
  these pages; an edit at an old path creates a page that collides with an alias, and only
  `make build-docs` (CI job "Check and build the docs") fails on it:
  `user-manual/<page>.adoc` → `howto/<page>.adoc` for access, change-model, files, generate,
  generated-classes, install, iri-policy, model, serve, store-and-read, tenants, test;
  `user-manual/index.adoc` → `howto/index.adoc#build-an-application`;
  `requirements/capabilities.adoc` → `reference/capabilities.adoc`;
  `architecture/models.adoc` → `reference/models.adoc`. Named today in the PLANs of
  `enforcement-in-the-core`, `generator-boundary`, `module-size-and-layers`,
  `safe-defaults-and-green-nightly`.
- **For stage 3:** the redirects drop a `#fragment` (Antora's static redirect): an old link to
  `user-manual/serve.html#the-routes` lands at the top of `howto/serve.html`, and after the split
  the section is on another page. Stage 3 adds an error-matrix row and decides whether each split
  point keeps a short "moved to" stub anchor (design.md, Stage 2 review, under the floor).
- **For stage 3:** the start page's *Work on an application team* door gains
  `reference/upgrade-notes` when 3.1 creates it (docs-owed.md stage 2, `index.adoc` row); the nav's
  Reference section gains the split pages.
- **For stage 4's page check:** "step N" is cited as text on about 50 lines (the numbers live only
  in the list on `howto/index.adoc`); the guide groups on `howto/index.adoc` differ from the nav's;
  "Developer manual" labels and `questions.adoc:4-6`'s list of sections; for 4.1, `check_docs.py`
  lets an alias overwrite a page silently.
- **D-25:** lift the `opentelemetry-api<1.46` cap (`pyproject.toml`) when a FastAPI release calls
  `get_logger` by keyword (fastapi discussion 16870).
- Carried from stage 1: toolkit issues #781 and #782 (revisit `tutorials/first-api.adoc` steps 2
  and 4 when they land); M1 to M4 are the owner's at acceptance (after stage 4); stage 1's
  under-the-floor findings are B16 candidates; B1 and B3 notes stand (the `check-example`
  paragraph of `develop/testing.adoc`, `nightly.yaml` job `example-release`, `test_lanes.py` T4;
  the MODIFIED CI requirement, rebased by the second to archive).
- **Session hygiene met this stage:** a fresh worktree needs `make install` before the gates, and
  a clone under `temp/` needs `make install-antora` before `make build-docs`. `make check-all`
  can exceed the 30-minute background default while queued behind other sessions: start it with
  the 2-hour timeout. Builder briefs that move pages must name every code path that reads a page
  by path (the 2.1 brief named only docstrings; two tests read the pages, found by
  `make check-all`).

## Next
Stage 3 (the splits): stage start, task 0.4 (re-read the inputs/recheck.md rows for the splits,
RISK-1, and fold drift in first; rebase on develop for RISK-2, since `module-size-and-layers` and
`class-hierarchy-parts` edit `architecture/` pages 3.5 splits), `make reindex`, then Wave A:
3.1 ∥ 3.2 ∥ 3.4. Read first: tasks.md §3, design.md D-9, D-10, D-15 and D-16 (review set),
page-map.md (Splits), this note's Open.

## Prompt
Act as the team lead (meaningfy-building:team-lead) and deliver stage 3 (the splits) of the
OpenSpec change `docs-first-hour` in rdf-persistence (backlog B15 of toolkit-critical-review),
following epic-delivery, meaningfy-core:technical-writing and
docs/modules/ROOT/pages/develop/agents.adoc (read it first). Start from
openspec/changes/docs-first-hour/handover.md (stage 2 merged as PR #790).

Where: remove the stage-2 worktree (`git worktree remove .worktrees/docs-first-hour`), then create
/home/lps/work/workspace-charm/rdf-persistence/.worktrees/docs-first-hour on a new branch
`docs/docs-first-hour-3` from origin/develop, and work only there. Never edit the main checkout or
another worktree: other sessions run in parallel.

The PLAN: openspec/changes/docs-first-hour/ (tasks.md §3, design.md D-9, D-10, D-15, page-map.md
Splits). Stage 3: 16 splits moved verbatim (no rewriting), the upgrade page
`reference/upgrade-notes.adoc` (D-10, with the `test_old_paths_gone.py` constant), every xref to a
moved anchor re-pointed, each new page's question in `questions.adoc`, then the DEC-11 cut decision
against the days spent. The hand-over's Open list adds: the fragment-redirect decision and its
error-matrix row, the upgrade-notes door and the nav's Reference entries.

Stage start: task 0.4 for stage 3 (re-read the inputs/recheck.md rows for the splits, RISK-1;
fold drift in first; rebase for RISK-2), then `make reindex` (background; if it cannot take the
index lock, wait). In the fresh worktree run `make install` before any `make lint check-quality`;
builders run their test files with `uv run --all-extras pytest <file>`. Start every
`make check-all` with the 2-hour background timeout.

Review set: design.md D-16, kept by me: two grouped runs per stage (L1+L2; L3+L4+L5), the checker
after the fix pass, and a cold reader per technical-writing for each split how-to page whose
remaining text changed shape. Docs gate `make check-docs`; `make build-docs` in a clone under
temp/ (`make install-antora` first; linked worktrees cannot build); full gates `make check-all`
once before the PR and once after the fix pass.

Overlaps: `module-size-and-layers` and `class-hierarchy-parts` edit `architecture/` pages that 3.5
splits; rebase on develop before 3.5 and before the PR, and keep their text. B1
(safe-defaults-and-green-nightly) and B3 (faster-tests-and-ci-lanes): see the hand-over's Open.

Authority: commit, push, open the stage PR into develop and merge it with `gh pr merge <n>
--merge --admin` only on green CI, for this change only. Filing GitHub issues needs my yes. No
release. Questions to me in one round (R-0014). Close: the hand-over note as the PR's last commit,
with the prompt for stage 4. Report: what was done, how it was checked, what was not done.
