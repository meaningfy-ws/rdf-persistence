# Acceptance: write-rule-hidden-matches

**Skipped** by the owner on 2026-12-02 (SMALL: the demo is offered and may be skipped).

**Offered:** #652's reproduction against the toy service over HTTP. Bob renames or deletes a shelf
that a book hidden from him stands on, and is refused with no hidden IRI in the answer.

**Why skipped:** the feature test T4 (`tests/feature/test_write_rule_hidden_referrers.py`) runs that
reproduction in the suite. It is green on the merged head of PR #679 (`make check-all` on
`aec2dcf2b`), and it was seen red with the call replaced by `return False`.
