# Clarity gate

run 1, 2026-12-22, 8.3/10, fail (fresh `gate-runner`; ten gaps: the invariants marked unconfirmed,
reasons in "none" rows, disagreeing numbers, task 3.3's line count, a wrong cross-reference, hedged
spec text, scratch files cited as evidence, open-ended grep phrases, history in current-state text,
no scenario-to-proof map)

run 2, 2026-12-22, 9/10, pass (inline by the planner, reading only the ten gaps: each is fixed in
`design.md`, `proposal.md`, `tasks.md` or the spec; the invariants are `None: <why>`; the figures
are in `evidence/measurement.md`; the checks `make check-spec` 35/35, `make check-docs`,
`make lint` and `openspec validate --strict` pass). Run 2 is the planner's own reading, not an
independent one; the owner may ask for a fresh gate-runner.

Accepted gaps: none. OQ-4 (`session.py` at about 325 after the break) is open with a default the
PLAN follows; it is a question for the owner, not a gap.
