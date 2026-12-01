# Hand-over: generic-api-client-types, after stage 1

## Done
Stage 1 (#633, `with=label` on the referrers route), PR #659 (merged by the watch-and-merge command
after this note).

## Decided since the PLAN
D-10 to D-16 (design.md, Delivery decisions).

## Open
- The full review (L1, L2, L3 as separate passes, L4 and L5 as one; P-0005) runs once, after
  stage 2, over both stages. It decides D-15 W1 (unit T3 repeats feature T11).
- D-15 W2: `docs/modules/ROOT/pages/architecture/index.adoc` (the session's generic reads) does not
  list `Session.root_texts`; task 2.7 adds it.
- `develop` now has the `rp-generation` requirement "An annotation the toolkit reads takes only its
  allowed values" (archived with spec grooming): task 2.2's `rp_derived` hard check must agree
  with it; re-read it with the stage 2 anchors.
- After PR 2: comment #613 (`rp_derived`, the write forms, the start refusal; the PR closes it),
  comment the DEC-9 evidence on #497 and leave it open, archive the change, sync the specs, set row
  31 of `openspec/changes/README.md` to "delivered", and draft (not post) the consumer note (D-12
  of the planning, tasks.md Open issues).
- D-12: the stage 1 session started in the main checkout, so Serena read the main checkout; start
  the stage 2 session inside its worktree so builders can use Serena.

## Next
Stage 2, task 2.0 (branch `feat/write-forms` from `develop`), then 2.1 (the lead, alone). Read
first: tasks.md §2 and its guards on `rp-manifest.json` inputs, design.md D-5 to D-9 and the
Delivery decisions, `specs/rp-generation/spec.md`, `specs/rp-service-api/spec.md` (the write
bodies requirement), `features/write_bodies.feature`, `inputs/code-facts.md` (the #613 rows).

## Prompt
Act as the team lead (meaningfy-building:team-lead) and deliver stage 2 of the OpenSpec change
`generic-api-client-types` in rdf-persistence from
`openspec/changes/generic-api-client-types/handover.md`, following epic-delivery and
docs/modules/ROOT/pages/develop/agents.adoc (read it first; paste its #brief checklist and the
AGENTS.md builder guards, word for word, into every builder brief).

Where: create the worktree
/home/lps/work/workspace-charm/rdf-persistence/.worktrees/generic-api-client-types-2 on a new
branch `feat/write-forms` from origin/develop (PR #659 is merged), and start this session inside it
so Serena reads it. Never edit the main checkout or another worktree: other sessions run in
parallel.

The PLAN: openspec/changes/generic-api-client-types/ (MEDIUM; stage 2 = #613): an `rp_derived`
model annotation, a `<Class>Write` form for create and replace bodies (OpenAPI and TypeScript),
start-up refuses a derived slot with no transformer, `jsonschema` into the dev group (task 2.1).
BREAKING: 0.x minor bump with a migration note, no aliases (DEC-13); the commit of 2.7 carries
`BREAKING CHANGE:`. #497 stays out. Task 2.1 edits rp-manifest.json inputs: do it alone in the
stage worktree, run `uv sync`, `make generate` and the refresh targets, and commit before any
builder starts. Tasks 2.2 to 2.4 edit the generator package: one builder, in its own worktree, one
after another, running `make generate` there after each edit; you merge that branch, then
regenerate and refresh in the stage worktree (tasks.md). The owner decided DEC-1 to DEC-14 and
RISK-1 to RISK-7 and signed off the scenarios on 2026-12-01 (evidence/signoff.md).

At stage start: `make reindex`, re-read the #613 anchors of inputs/code-facts.md against the code
(record moves as a delivery decision in design.md; if the bet no longer holds, stop and bring it to
me), then the GitNexus impact tool on `AggregateOpenApi.create`, `component_roots`,
`ServiceKit._write_transformers`, `components.render` and
`ToolkitTypescriptGenerator._interface`. A HIGH or CRITICAL result goes to me with a recommendation.

Gates: builders run only their edited test files and `make lint check-quality` (P-0049), never
`make test-changed`, `make test-seed`, `make test`, `make check-all`. You run `make check-all`
(plus `make check-types`) once before the PR and once after the fix pass. Review: one L2+L3 pass
for the stage, then the full review once over both stages (L1, L2, L3 separately, L4+L5 as one;
P-0005), then the checker. I grant commit, push, PR and merge into develop for this change once
`make check-all` is green locally; do not wait for GitHub CI. Before the PR: `git fetch` and rebase
on origin/develop (P-0002); a conflict in a generated file takes develop's side and is regenerated
(P-0003), and after any rebase check that every hand-written change (scenario-map rows, CHANGELOG,
docs) survived it (D-16).

After PR 2 merges: comment on #613 as tasks.md Open issues says and let the PR close it; comment
the DEC-9 evidence on #497 and leave it open; archive the change, sync the specs, update row 31 of
openspec/changes/README.md to "delivered". Draft, do not post, the consumer note (D-12) for me.
