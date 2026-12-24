# Decisions log

2026-12-23 · assurance-retrofit · shaping split into two EPICs · owner: "Accept all seven"
2026-12-23 · assurance-retrofit · PLAN gated 9/10 on run 2 · DEC-11 to DEC-15 added by the planner
2026-12-23 · assurance-retrofit · DEC-16, first in the roadmap · owner: "prioritise this upgrade"
2026-12-23 · assurance-retrofit · GitNexus impact read from an index 606 commits behind · a reindex needs the coordinator's slot
2026-12-23 · architecture-records-adoption · planned and delivered after this change · owner: "plan and deliver the second epic too"
2026-12-23 · assurance-retrofit · closing round · answered · taken by the lead on the owner's standing order: "accept all your recommendations"; "when the plan is gated, start delivering it stage by stage, use the bot to lead the process"
2026-12-23 · assurance-retrofit · Q1 gate gaps · none, nothing to decide
2026-12-23 · assurance-retrofit · Q2 RISK-1 · accepted, mitigated by the suites
2026-12-23 · assurance-retrofit · Q3 RISK-2 and RISK-3 · accepted; the lead splits a theme if needed
2026-12-23 · assurance-retrofit · Q4 RISK-4 · accepted; behaviour unchanged
2026-12-23 · assurance-retrofit · Q5 RISK-5 · accepted as a known limit; changing the commit protocol is out of scope and would need the owner
2026-12-23 · assurance-retrofit · Q6 merge policy · yes: the lead merges each stage PR into develop after review and green CI
2026-12-23 · assurance-retrofit · Q7 libraries · yes: icontract==2.7.3 at runtime, fermut==0.10.0 for the trial only

## Delivery decisions

2026-12-24 · D-1 · stage 1 · review skipped as a small stage (44 added lines outside tests, docs and locks, no security surface, no recorded risk); no tester (no INV row of the PLAN asks for one); the verifier runs.
2026-12-24 · D-2 · stage 1 · task 1.2 also refreshes `examples/toy-library/uv.lock` (`make lock`), which `check-example` requires once `icontract` is a dependency.
2026-12-24 · D-3 · stage 2 · review skipped as a small stage (125 added lines outside tests and docs, under 150, no security surface in the sense of a new trust boundary, no recorded risk); no tester (no INV row asks for one); the verifier runs. Tasks 2.1 and 2.2 share two files and went in one commit.
