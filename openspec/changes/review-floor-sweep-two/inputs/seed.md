<!-- SECONDARY INPUT: preserved, never groomed. Not shaped yet: no proposal.md. -->

# Seed of review-floor-sweep-two

**Origin:** the portfolio review of 2026-12-18 (`../../README.md`, § The portfolio review). The
review floors of changes archived since `review-floor-sweep` (archived 2026-12-02) sit in five
issues that no open change owns. That change is the pattern: triage each item, fix what still
holds, close the issues.

**The need:** tests that can fail the way they should, and the small refactors the reviews left
under the floor. No behaviour changes.

**Issues it takes:**

- #1057: the floors of `robustness-at-run-time`.
- #949: the API kit's tests and tooling after its split.
- #692: the hidden-referrer tests and docs.
- #969: keep the garbage collector away from the depth-5000 parse test (a flaky test).
- #1050: fold the outbox's relay keyword sets into a term model (needs `make generate`).
- #698, item 2: the repeated `"with"` and `["label"]` in `openapi.py`.

**Not taken:** the generator's floors (#629, #695, #698 item 1) go with `generator-layers`.

**Appetite (the review's estimate):** SMALL to MEDIUM, by the count of items that survive triage.

**Waits for:** `split-the-themes` stage 3 for #1050 only (it adds a factory to
`schema/services/vocabulary.py`, which that stage moves). The test items wait for nothing; #969
can go first as a plain fix if it keeps failing gates.

**Questions for its shaping session:** which items a triage still finds true on `develop`; whether
#1050 is in or becomes its own small refactor.
