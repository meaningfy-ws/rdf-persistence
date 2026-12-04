# Hand-over: module-size-and-layers, after stage 2

## Done
Stage 2 "the library's direction, declared" (tasks 2.1 to 2.3), PR #795 (merged by the
watch-and-merge command after this note). Stage 1: PR #757.

## Decided since the PLAN
DD-1 to DD-13; the stage-1 findings K-1, K-2, R-1 to R-4; the stage-2 findings R-1 to R-8, K-1
to K-3 and the cold read (design.md, Delivery decisions).

## Open
- Stage-2 findings under the floor that stage 3 meets in the files it edits: R-2 (the "service
  may import an adapter" plants are cross-theme, where `themes-ordered` would refuse them; the
  spec's same-theme case is not planted), R-4 (planted adapter cases assert only the contract
  key), R-5 (only `themes-layered`'s 9 pairs are pinned; L6 settles it), R-6 (the pages state the
  two entrypoint exceptions in the present tense: true once 3.1 and 3.2 land), R-7, R-8. Fix one
  in stage 3 only where its task already edits that line; otherwise leave it.
- The five scenarios of "Layers import downward only" that need L4 (an entrypoint imports an
  adapter, imports a technical model of an adapters layer, reaches an adapter through a service,
  logs through telemetry; a technical model used by a service and an adapter) and the
  `rp-generation` delta get their `scenario-map.csv` rows in stage 3 (DD-12).
- #629: the stage-1 comment (which items stage 1 closed) still needs the owner's yes, if it has
  not been posted.
- `test_contract.py` POST reviews (#729 / #736, DD-8) did not fail in stage 2's `make check-all`;
  expect it again until fixed.
- `make check-docs` does not build the site, and `make build-docs` cannot run in a worktree
  (Antora needs the content source to be a repository): only CI's "Check and build the docs"
  catches an AsciiDoc build error. Escape a `|` inside a table cell as `\|` (DD-14).
- `make reindex` took 24 min here; give it a 90-min background limit.
- The reviewer accepts the L2+L3 grouping when briefed with DD-7 cited (P-0005).
- A new worktree needs `make install`. Shell heredocs that write files are denied by the
  `no-shell-edits` hook: write a PR body with the Write tool into the scratchpad.
- Parallel changes: `safe-defaults-and-green-nightly` (B1) stages 1 and 2 and `docs-first-hour`
  (B15) stage 2 merged before this PR; the contracts hold with B1's collaboration services.

## Next
Stage 3 "the library's direction, held": 3.1 (lead, alone: the schema moves, then
`make generate`, `make refresh-surface`, `make refresh-snapshot`, committed before any builder),
then 3.2, 3.3, 3.4. Read first: tasks.md preamble and §3; design.md D-8, D-11 to D-13, Error
matrix, RISK-2, RISK-5 to RISK-7, Delivery decisions; inputs/plan-detail.md (D-11, D-12, the
tests the PLAN rewrites); inputs/ceilings.md (the waiting list, the `JwksTokenVerifier`
constructions); specs/rp-package-boundaries and specs/rp-generation.

## Prompt
Act as the team lead (`epic-delivery`) for the OpenSpec change `module-size-and-layers`
(issues #630, #629), stage 3 "the library's direction, held", from step 1 Prepare to step 6
Merge.

mark: change=module-size-and-layers phase=deliver stage=3 risk=recorded

Start only if stage 2 (PR #795) has merged into `develop`; if not, stop and tell me. Stage 1
merged as PR #757. The PLAN is gated (8.8, accepted); DEC-1 to DEC-15 and the scenarios are
signed off (evidence/signoff.md); GitNexus HIGH or CRITICAL is pre-approved when every importer
sits inside `rdf_persistence/`, `rdf_persistence_generation/` or `tests/`. Appetite: LARGE
(3 stages); this prompt covers stage 3, the last build stage. RISK-2, RISK-5, RISK-6 and RISK-7
name this stage, so the mark carries `risk=recorded`.

Where you work: create the worktree first, then use only it (P-0015, P-0017):
  git -C /home/lps/work/workspace-charm/rdf-persistence fetch origin
  git -C /home/lps/work/workspace-charm/rdf-persistence worktree add \
    .worktrees/module-size-and-layers-3 -b refactor/module-size-and-layers-stage-3 origin/develop
Work only in /home/lps/work/workspace-charm/rdf-persistence/.worktrees/module-size-and-layers-3.
Run `make install` there first. Activate Serena on that absolute path before any brief (check one
`get_symbols_overview` reads the worktree), or tell builders not to use Serena and record it as a
DD-n.

Read first: openspec/changes/module-size-and-layers/handover.md (this note); AGENTS.md;
docs/modules/ROOT/pages/develop/agents.adoc; tasks.md (preamble, §3), design.md (D-8, D-11 to
D-13, Error matrix, Risks, Delivery decisions DD-1 to DD-13 and the stage-2 findings),
inputs/plan-detail.md, inputs/ceilings.md; `epic-delivery` references stage-loop.md and
team-and-briefs.md. Load the rules with `rulebook load --activity coding` and paste
`load --brief` into every brief.

Steps:
1. Prepare: `make reindex` in the background with a 90-min limit, then GitNexus impact on what
   stage 3 moves (the five technical schemas' generated modules, `core/services/telemetry.py`,
   `events/adapters/ports.py`, `JwksTokenVerifier`, `ACCESS_SCHEMA`, `EVENTS_SCHEMA`). At most ten
   lines per brief. Before any move, grep the adapters again: the waiting list must still be the
   20 pairs of inputs/ceilings.md (a new pair is a PLAN question, P-0019).
2. Wave A: you do 3.1 alone (it edits `rp-manifest.json` inputs: `schema.py` and the technical
   schemas), run `make generate`, `make refresh-surface`, `make refresh-snapshot`, and
   `make check-generated` after the commit; stop at RISK-7 (a served output changes) and ask me.
   Commit (`Refs: module-size-and-layers 3.1 D-11 D-13`, no AI attribution).
3. Wave B: one `implementer` for 3.2; wave C: one for 3.3 (it shares `redis_events.py` with 3.2);
   wave D: 3.4 (lead or one tooling builder). Each brief carries the task text and the builder
   guards of tasks.md word for word, the brief checklist of agents.adoc#brief, the scratch folder,
   and the report with the implementing fields, Upstream findings, and new and removed test ids.
   Read each diff and report, spot-check, commit per task. 3.4 also adds the scenario-map rows
   that DD-12 defers to stage 3 and the CHANGELOG entry (DEC-15).
4. Challenge: rebase onto `origin/develop` (P-0002); run `make check-architecture` after any
   rebase; `make check-all` and `make test-containers` once each in the background (adapters
   change). Show me the PR title and body (Why, What, how it was tested with the result, Trace
   `Refs: module-size-and-layers 3.1-3.4`). Push and open the PR only after my yes.
5. In one message: the full LARGE review set (the five single lenses, since the mark carries
   `risk=recorded`; L4 and L5 as one pass per agents.adoc#challenge, so L1, L2, L3, L4+L5) and
   one `checker` run. Fix Critical findings only, in one fix pass; every other finding gets one
   line "under the floor" in design.md. Then `make check-all` once (T3) if anything was fixed.
6. Commit handover.md last. Ask me before merging, then run the watch-and-merge command from
   stage-loop.md in the background. After the merge: the acceptance demo or its skip
   (evidence/acceptance.md), the docs-owed decision (evidence/docs-owed.md), P-0004's
   reconciliation of proposal.md, the issue todos of tasks.md (#630 comment, follow-ups F1 to F7,
   the consumer trace) for my yes, then archive.

Not in scope: the splits of the listed modules (follow-ups F1 to F7), the release. Ask me only
for what is mine: the PR, the merge, a HIGH or CRITICAL impact outside the pre-approval, a change
to the PLAN (P-0019), anything sent outside the repository. Decide everything else yourself and
record it as DD-n (R-0007).
