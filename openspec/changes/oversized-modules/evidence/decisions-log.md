# Decisions log: oversized-modules

## Shaping and planning

- 2026-12-21 · DEC-1 to DEC-7 · shaped from the owner's request of 2026-12-20 · the pattern is `split-the-themes`; the maps are read from `14f0666a7`
- 2026-12-21 · DEC-4 · the layer move of #818 stays out · different package and mechanism, no shared file; `generator-layers` was cut by the economy pass and archived 2026-12-20
- 2026-12-21 · DEC-8 · HIGH or CRITICAL `impact` on a move PR pre-approved · GitNexus: `Session` CRITICAL (130), `ServiceKit` CRITICAL (42), `Aggregates` MEDIUM (13), `problem_of` LOW (4), on an index 258 commits behind
- 2026-12-21 · cross-check 2026-12-21: 1 clash (`public-faces` and `service.py`, `kit_arguments.py`, `api/__init__.py`); fixed in proposal.md Impact and design.md RISK-2 (second to land rebases; task 1.4 drops)
- 2026-12-22 · DEC-9 (was OQ-1) · `Session` takes the outbox break: `session.outbox` public, seven delegates dropped, a `feat!` · owner took the planner's recommendation B; also the owner's pre-approval of this `feat!`
- 2026-12-22 · DEC-10 (was OQ-2) · `ServiceKit` stays listed at its measured count, no break; a later EPIC · owner took the recommendation A
- 2026-12-22 · DEC-11 (was OQ-3) · appetite MEDIUM · owner took the planner's reading
- 2026-12-22 · D-9, tasks 0.1, 3.4, 3.5, 4.3 · PLAN follows the answers: stage 3 is two PRs (move, then break); task 4.4 removed; RISK-5 now the outbox break · DEC-9, DEC-10
- 2026-12-22 · closing round · answered · the owner answered every open question (DEC-9 to DEC-11); no scenario or risk is held open
