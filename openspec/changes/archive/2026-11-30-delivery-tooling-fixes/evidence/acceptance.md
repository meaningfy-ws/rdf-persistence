# Acceptance: delivery-tooling-fixes

**Skipped, 2026-11-30, by the lead** in an unattended session; the owner may ask for the demo.

The EPIC changes no use case of the toolkit's consumers: it adds developer checks (`make
check-map`, the spec-link check, `make fix-spec-links`), maps the suite, tightens tests and
refactors a private read path with no behaviour change. Its success measure is mechanical and was
shown by the gates on `develop`'s head before each merge:

- #560: `make refresh-map` exits 0 and changes no row; `make check-map` is strict and green (T9,
  PR #581).
- #558: `make fix-spec-links` exists; `make check-docs` fails on a broken spec link, including one
  that resolves outside the repository (PR #578, F-1 in PR #581).
- #557: the seven findings closed (PR #578; W1-W3, S4 tests, S5 snippet, S6 read state, C1 wrap).
