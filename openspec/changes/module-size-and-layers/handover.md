# Hand-over: module-size-and-layers, after stage 1

## Done
Stage 1 "the guards" (tasks 1.1 to 1.5), PR #757 (merged by the watch-and-merge command after this
note).

## Decided since the PLAN
DD-1 to DD-8, and the stage-1 findings K-1, K-2, R-1 to R-4 (design.md, Delivery decisions).

## Open
- #629: on merge, comment which items stage 1 closed (the six sibling contracts, the signature
  test, the packaging test), that the `uml-layers` pin already existed
  (`test_uml_passes_pure.py::test_only_services_import_adapters_never_the_reverse`), and that the
  rest goes to the review-floor sweep (tasks.md, Open issues). Needs the owner's yes.
- `test_contract.py` POST reviews fails on some generated examples: the open defect #729 / #736
  (DD-8). Expect it in any `make check-all` until fixed; it is not this change's.
- R-1 (the docstring of `tests/import_contracts.py` names two users of the helpers): stage 2
  task 2.1 edits that file, so fix it there.
- `make reindex` took over 30 min in this worktree and was killed at the background limit; the
  clean re-index (`gitnexus clean --force`, then `analyze --embeddings --force`) took 23 min. Give
  it a 90-min background limit.
- The reviewer refuses the L2+L3 grouping without a `D-n`: brief it with DD-7 cited (skill and
  rule P-0005 disagree; a skillery-feedback candidate).
- A new worktree needs `make install` (not bare `uv sync`), or `make check-map` cannot collect.

## Next
Stage 2 "the library's direction, declared", task 2.1, then 2.2 ∥ 2.3. It starts only after
`class-hierarchy-parts` has merged its last stage (owner's merge order). Read first: tasks.md
preamble and §2; design.md D-8, D-9, D-10, Test design L1–L3, L5; inputs/ceilings.md (the waiting
list of stage 2); inputs/plan-detail.md (tests the PLAN rewrites); specs/rp-package-boundaries.

## Prompt
Act as the team lead (`epic-delivery`) for the OpenSpec change `module-size-and-layers`
(issues #630, #629), stage 2 "the library's direction, declared", from step 1 Prepare to step 6
Merge.

mark: change=module-size-and-layers phase=deliver stage=2

Start only if `class-hierarchy-parts` has merged its last stage into `develop`; if not, stop and
tell me. Stage 1 merged as PR #757. The PLAN is gated (8.8, accepted); DEC-1 to DEC-15 and the
scenarios are signed off (evidence/signoff.md); GitNexus HIGH or CRITICAL is pre-approved when
every importer sits inside `rdf_persistence/`, `rdf_persistence_generation/` or `tests/`.
Appetite: LARGE (3 stages); this prompt covers stage 2 only.

Where you work: create the worktree first, then use only it (P-0015, P-0017):
  git -C /home/lps/work/workspace-charm/rdf-persistence fetch origin
  git -C /home/lps/work/workspace-charm/rdf-persistence worktree add \
    .worktrees/module-size-and-layers-2 -b refactor/module-size-and-layers-stage-2 origin/develop
Work only in /home/lps/work/workspace-charm/rdf-persistence/.worktrees/module-size-and-layers-2.
Run `make install` there first. Activate Serena on that absolute path before any brief, or tell
builders not to use Serena and record it as a DD-n.

Read first: openspec/changes/module-size-and-layers/handover.md (this note); AGENTS.md;
docs/modules/ROOT/pages/develop/agents.adoc; tasks.md (preamble, §2), design.md (D-8 to D-10,
Test design, Delivery decisions DD-1 to DD-8), inputs/ceilings.md (the waiting list);
`epic-delivery` references stage-loop.md and team-and-briefs.md. Load the rules with
`rulebook load --activity coding` and paste `load --brief` into every brief.

Steps:
1. Prepare: `make reindex` in the background with a 90-min limit, then GitNexus impact on what
   stage 2 touches (`.importlinter`, `tests/import_contracts.py` constants and `scratch_config`,
   `test_theme_contracts.py`, `test_technical_split.py`). At most ten lines per brief.
2. Build, wave A: one `implementer` for 2.1 (its own task gate, alone in the worktree). Its brief
   carries the task text and the builder guards of tasks.md word for word, the brief checklist of
   agents.adoc#brief, the scratch folder, and the report with the implementing fields, Upstream
   findings, and new and removed test ids; it also fixes stage-1 finding R-1 (the docstring of
   `tests/import_contracts.py`). Read the diff and report, spot-check, commit
   (`Refs: module-size-and-layers 2.1 D-8 D-9`, no AI attribution).
3. Wave B: one `implementer` for 2.2 (docs) while you do 2.3 (the scenario map), disjoint files;
   then `make check-map`, `make check-docs`, `make check-bindings`.
4. Challenge: rebase onto `origin/develop` (P-0002); `make check-all` once in the background
   (#729 / #736 may fail one generated contract case; see handover Open). Show me the PR title
   and body (Why, What, how it was tested with the result, Trace
   `Refs: module-size-and-layers 2.1-2.3`). Push and open the PR only after my yes.
5. In one message: one `code-reviewer` L2+L3 pass, briefed with DD-7 cited (P-0005), and one
   `checker` run. Fix Critical findings only, in one fix pass; every other finding gets one line
   "under the floor" in design.md. Then `make check-all` once (T3) if anything was fixed.
6. Commit handover.md last, ending with a ready-to-paste prompt for stage 3. Ask me before
   merging, then run the watch-and-merge command from stage-loop.md in the background.

Not in scope: stage 3 (the moves, task 3.1's schema renames, `JwksTokenVerifier`), the release.
Ask me only for what is mine: the PR, the merge, a HIGH or CRITICAL impact outside the
pre-approval, a change to the PLAN (P-0019). Decide everything else yourself and record it as
DD-n (R-0007).
