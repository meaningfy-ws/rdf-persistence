EPIC: frame-race-deadline (proposal.md, #703). Decisions: DEC-1, design.md PD-1, PD-2.

## 1. One stage — branch `fix/frame-thread-hang`, one PR

- [x] 1.1 **unit: the helper** — PD-1, PD-2, TC-1, TC-2. `tests/pyld_race.py`,
  `tests/unit/api/test_documents_threads.py`, `tests/unit/tooling/test_pyld_race.py` (new). Accept:
  TC-1 red first (no `timeout` parameter), then green; the frame race test green; `make lint` green.
- [x] 1.2 **lead** — the nightly on the branch (run 46866302132 green, the frame race 59.7 s; TC-3);
  `make check-all` green at `e106cc3c6`; one review pass (TINY, D-2); PR into `develop` naming #703;
  merge; #703 closed; archive.

## Roadmap

- [x] 1.1 · [x] 1.2

## Verification

The helper's tests and the frame race pass locally and on the branch's nightly; `make check-all`
green.
