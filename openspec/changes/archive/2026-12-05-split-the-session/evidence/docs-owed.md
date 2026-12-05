# Docs owed: split-the-session

Decided by the lead at accept, 2026-12-05.

No docs stage. No use case, installation step or user-facing behaviour changed. The
architecture changed inside one package, and every page that names it was rewritten in stage 4
(task 4.4), checked by `make check-docs` and the stage's checker:

- `architecture/index.adoc` (the `Session` row names its parts and `SessionScope` as the one
  store point);
- `architecture/data-flows.adoc` and `architecture/api.adoc` (the module that now holds each
  named symbol).

The moved deep paths are listed in `CHANGELOG.md` (0.32.0, 0.33.0 and *Unreleased*); the
optional `catalogue` keyword is in 0.32.0's *Added*. Owed later, not here: none. No row of
`docs/pages-owed.toml` names this change.
