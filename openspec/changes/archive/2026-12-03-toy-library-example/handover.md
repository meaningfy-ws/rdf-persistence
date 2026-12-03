# Hand-over: toy-library-example, after stage 1

**Done (PR #743, `feat/toy-library-example`):** tasks 0.1 and 1.1–1.6. The example under
`examples/toy-library/`, its runner `docs/tools/check_example.py`, the drawing test, `make
check-example` (in `check-all`), CI job "example" (38 s cold, 35 s warm), the scenario-map rows and
the CHANGELOG. `make check-all` green on `126b0f913`; review L2+L3 found no Critical finding
(five under the floor, `design.md` *Delivery decisions*); checker pass.

**Next: stage 2** (tasks 2.1–2.4), after #743 merges: rebase on `develop`, then 2.1 ∥ 2.2, 2.3,
the full review (P-0005: L1, L2, L3 apart, L4+L5 as one) ∥ checker, a cold reader for
`tutorials/toy-service.adoc`, 2.4. Task 2.2 also carries the stage-1 review's W1
(`develop/index.adoc` l.77–80, `develop/testing.adoc` l.101–103). The site build needs a fresh
`git clone` under `temp/` (P8).

**Open:** the issue todos at the end of `tasks.md` (#597 closed by the stage-2 PR; #344 comment;
issues for the `v0.7.0` pin and for `make build-docs` in a linked worktree), drafted in the lead's
report, not filed.
