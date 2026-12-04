# Hand-over: docs-first-hour, after stage 3

## Done
Stage 1 (the first hour), PR #779. Stage 2 (the structure), PR #790. Stage 3 (the splits), this
note's PR: ten reference pages split verbatim out of how-to and architecture pages
(`reference/{upgrade-notes,schema-rules,rp-generate,rp-uml2linkml,migration-files,settings,access-rules,tenant-archive,telemetry,rules-and-checks}`),
every xref to a moved anchor re-pointed, each new page in the nav, `questions.adoc` and
`reference/index.adoc`'s look-up table, the start page's team door linking the upgrade notes,
`id_source`, the catalogue's time targets and the escaping rule documented (D-15). DEC-11: no cut
(D-30); stage 4 keeps the ADRs and the LinkML-first how-to.

## Decided since the PLAN
D-16 to D-31, F-1 to F-16 (design.md, Delivery decisions and the three "Stage N review" sections).
Stage 3's: no stub anchors at split points, one pointer sentence instead (D-27, error-matrix
row); serve's routes table deleted, not moved, as `reference/http-api.adoc` holds every row
(D-28); every upgrade section moved, with the 0.5.0 callout of `observability.adoc` kept as a
signpost (D-28, F-16); row 15 moved nothing and row 16 moved one superseded row (D-29); the
checker's unmet item fixed with the owner's yes (D-31).

## Open
- **Other changes cite moved text by path or line** (stage 3 review, L4 W9): `module-size-and-layers`
  (`tasks.md` edits `architecture/index.adoc` "around line 523", now `[#themes]`, 58 lines higher;
  `inputs/ceilings.md` cites `howto/settings.adoc:246`, now `reference/upgrade-notes.adoc#removed`);
  `class-hierarchy-parts` (`design.md:453` names `howto/migrate.adoc` for wording now in
  `reference/migration-files.adoc`). And from stage 2 (D-23): four PLANs name `user-manual/`
  paths (`enforcement-in-the-core`, `generator-boundary`, `module-size-and-layers`;
  `safe-defaults-and-green-nightly` is archived now); an edit at an old path collides with an
  alias and only `make build-docs` catches it.
- **For stage 4's page check** (design.md "Stage 3 review", under the floor, and
  `evidence/cold-read.md` stage 3): `reference/index.adoc`'s shape (the import map beside the
  Python API; the usage partial on two pages); the Reference nav's order and the look-up table's
  order; pointer-sentence wording; `howto/iri-policy.adoc` "The fields" prose and
  `howto/generate.adoc`'s keys table (B16 generates the reference); `reference/access-rules.adoc`'s
  `tenant_creator_roles` upgrade instruction outside the upgrade notes; the cold reads' older gaps
  (no option to run one `rp-generate` target, the tenant on a write span, the log-message map,
  `StoreNotWired` on `migrate.adoc`, "Six recipes" lists seven, the roles recipe's file name,
  "step N" links to pages without numbered steps). Carried from stage 2: "step N" as text on about
  50 lines; the guide groups of `howto/index.adoc` against the nav; "Developer manual" labels and
  `questions.adoc:4-6`; for 4.1, `check_docs.py` lets an alias overwrite a page silently.
- **4.7 says "full review once (the epic's end)"**: D-16 dropped it, since every stage gets all
  five lenses; stage 4 runs its own two grouped runs.
- **D-25:** lift the `opentelemetry-api<1.46` cap when a FastAPI release calls `get_logger` by
  keyword (fastapi discussion 16870). Develop's cap has no CHANGELOG "Fixed" entry yet (not this
  change's).
- Carried from stage 1: toolkit issues #781 and #782 (revisit `tutorials/first-api.adoc` steps 2
  and 4 when they land); M1 to M4 are the owner's at acceptance (after stage 4); stage 1's
  under-the-floor findings are B16 candidates; B3 notes stand (the `check-example` paragraph of
  `develop/testing.adoc`, `nightly.yaml` job `example-release`, `test_lanes.py` T4; the MODIFIED CI
  requirement, rebased by the second to archive). B1 (`safe-defaults-and-green-nightly`) is
  archived: rebase the CI requirement on its archived text.
- **Session hygiene met this stage:** a `make reindex` started with `&` inside a Bash call dies
  with the call; start it as a background command. Builders working in one worktree at once own
  disjoint files and list xrefs elsewhere for one writer (D-27 (b)); it held with four builders at once.
  Asciidoctor reads `__` and `[[...]]` inside code as markup: use `+...+`, except beside another
  code span on the same line, where `\[[` is the safe escape (F-12).

## Next
Stage 4 (freshness and decision history): stage start, task 0.4 (re-read the inputs/recheck.md
rows for the page check, the decision log and the tags, RISK-1; rebase for RISK-2), `make reindex`,
then Wave A: 4.1. Read first: tasks.md §4, design.md D-11 to D-14 and D-16, page-map.md, this
note's Open. Stage 4 is the last: after it, the acceptance (M1 to M4 with the owner), the B16 and
B17 hand-offs of tasks.md "Open issues", and the archive.

## Prompt
Act as the team lead (meaningfy-building:team-lead) and deliver stage 4 (freshness and decision
history) of the OpenSpec change `docs-first-hour` in rdf-persistence (backlog B15 of
toolkit-critical-review), following epic-delivery, meaningfy-core:technical-writing and
docs/modules/ROOT/pages/develop/agents.adoc (read it first). Start from
openspec/changes/docs-first-hour/handover.md (stage 3 merged).

Where: create /home/lps/work/workspace-charm/rdf-persistence/.worktrees/docs-first-hour on a new
branch `docs/docs-first-hour-4` from origin/develop, and work only there. Never edit the main
checkout or another worktree: other sessions run in parallel.

The PLAN: openspec/changes/docs-first-hour/ (tasks.md §4, design.md D-11 to D-14, page-map.md).
Stage 4: the tag rule (4.1, test first, T2), the page check of every product page with its date
(4.2, 4.3, `evidence/page-check.md`), ADRs from the decision log (4.4), the LinkML-first how-to
(4.5), the rule in force (4.6), then 4.7: M2, the scenario-map rows, CHANGELOG, `make build-docs`,
`make check-all`, the PR. The hand-over's Open list adds the page-check items stages 2 and 3 left
under the floor, and the in-flight changes' cited paths.

Stage start: task 0.4 for stage 4 (re-read the inputs/recheck.md rows, RISK-1; fold drift in
first; rebase for RISK-2), then `make reindex` as a background command (if it cannot take the
index lock, wait). In the fresh worktree run `make install` before any `make lint check-quality`;
builders run their test files with `uv run --all-extras pytest <file>`. Start every
`make check-all` with the 2-hour background timeout. Builder briefs that move or edit text name
every code path that reads a page or an anchor by path (tests included). Builders sharing the
worktree own disjoint files and list edits needed elsewhere (D-27 (b)).

Review set: design.md D-16, kept by me: two grouped runs (L1+L2; L3+L4+L5), the checker after the
fix pass, and a cold reader per technical-writing for the new how-to page (4.5). An unmet checker
item comes to me; a fix I approve gets one full-gates run (D-26). Docs gate `make check-docs`;
`make build-docs` in a clone under temp/ (`make install-antora` first; linked worktrees cannot
build); full gates `make check-all` once before the PR and once after the fix pass.

Authority: commit, push, open the stage PR into develop and merge it with `gh pr merge <n>
--merge --admin` only on green CI, for this change only. Filing GitHub issues needs my yes. No
release. Questions to me in one round (R-0014). After the merge: the acceptance demo of M1 to M4
is mine (ask me), then the archive (`openspec archive docs-first-hour --yes`) in its own PR under
the same authority. Close: the hand-over note as the stage PR's last commit; remove the stage
worktree and the merged branch. Report: what was done, how it was checked, what was not done.
