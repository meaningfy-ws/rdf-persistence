# Hand-over: generator-layers, after stage 2

## Done
Stage 2 (tasks 2.1 to 2.7), PR #1104 (merged by the merge command after this note).
Merged PRs of this EPIC: #1095 (stage 1).

## Decided since the PLAN
Four delivery decisions of stage 2 (evidence/decisions-log.md, Delivery decisions): a
`typescript/presence` part; cross-part names public and Xenon helpers kept inside their part;
manifests regenerated once; the model-guard entry for `ToolkitTypescriptGenerator`.
Under the floor, not fixed: four findings of stage 1 and nine of stage 2 (no Critical), listed in
issue #1105. Gates: `make check-all` green on 72dd7fb08; `make check-architecture` 58 kept, 0 broken;
`make check-docs` green; reviews correctness and design, checker pass. CI test lanes were still
pending at the merge (merge-on: local-gates, ci-lanes: partial).

## Open
none

## Next
Acceptance of the EPIC (no build stage is left): the close, starting with the acceptance report.
Read first: `proposal.md` (success measures), `design.md` (RISK-5, RISK-6), the decisions log, the
CHANGELOG *Unreleased* entries of both stages. The scenario "a split is regenerated" rests on the
manifest diffs of both stages, not on a test (RISK-6). Owed at the close: comments on #818, #629 and
#695 with what is done and what remains (the constant of DEC-17 back on #695), and the close of #698
item 1.

## Prompt
On `feature/generator-layers`: start on sonnet (guardrails §5). Act as the team lead. Run the close of
openspec/changes/generator-layers from handover.md: the acceptance report, then the close PR.
