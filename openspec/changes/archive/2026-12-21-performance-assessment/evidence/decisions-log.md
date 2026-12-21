# Decisions log: performance-assessment

## 2026-12-19, owner ("as you recommend")

- DEC-11 to DEC-14 accepted.
- Still open: Q-7, the Fuseki heap the profile runs at.

## Delivery decisions

- 2026-12-21 · D-9 · D-1 said import timed, serve and book_of from the two perf test modules; the repo rules forbid a test file importing a test module, so profile_support.py holds copies; the budget files stay unchanged.
- 2026-12-21 · D-10 · review (correctness and design, one pass) on `3b4a5a48a`: `critical=0 warning=4 note=3`; all rejected under the floor. Warnings: the resume test's first event may be the tenant-creation activity; the cascade test does not assert every author is referenced; `serve` is dead and `toy` is repeated in `profile_support.py`; the copies can drift from the originals. Checker: `pass`. The profile figures were taken on `e3e43e30c`, before the helper move of D-9 (a refactor of where the helpers live, not of what is timed). Q-7 ran on its recommendation (a), the 512 MB Fuseki heap. Owner, 2026-12-21: "Measure anyway, figures marked loaded".
