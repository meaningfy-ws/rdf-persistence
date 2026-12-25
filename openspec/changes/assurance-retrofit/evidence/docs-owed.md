# Docs owed: assurance-retrofit

Written on 2026-12-25, after the owner's acceptance ([`acceptance.md`](acceptance.md)).

Searched for: `icontract`, `conformance`, `query_within`, `read_into`, `hypothesis`, `mutation` and
`INV-` in `docs/`, `README.md` and `CHANGELOG.md`.

| Page | Owed | Type | Check |
|---|---|---|---|
| `CHANGELOG.md`, Unreleased | The new runtime dependency `icontract` and what a broken contract does; the five new conformance cases, by name | Reference | Clarity check |
| `docs/modules/ROOT/pages/reference/upgrade-notes.adoc`, Unreleased | What an adopter with an adapter of their own, or their own pin of `icontract`, must do | Reference | Clarity check |
| `docs/modules/ROOT/pages/howto/test.adoc`, Check an adapter of your own | What the store and file-store suites ask of the scoped read and the streamed forms | How-to | Clarity check |
| `docs/modules/ROOT/pages/develop/testing.adoc` | The `tester` profile, where the contracts sit and how to add one, the test that every port implementation runs its suite | Reference | Clarity check |

Not owed:

- `develop/index.adoc`: stage 5 corrected the `make mutation` row.
- `partials/reference/python-api.adoc`: generated, and regenerated in stage 2.
- The architecture pages: no behaviour of a correct call changed; the architecture records are
  `architecture-records-adoption`'s.
