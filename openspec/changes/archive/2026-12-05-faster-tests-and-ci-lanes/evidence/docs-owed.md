# Docs owed: faster-tests-and-ci-lanes

**No docs owed** beyond the durations row that task 1.9 fills. The change altered no use case, no
architecture, no installation and no user-facing behaviour. The developer pages it touches were
written in stage 1 and checked by `make check-docs`:

- `develop/index.adoc`: the targets `test-feature-ci`, `coverage-combine-feature`,
  `test-durations`, `durations-combine`, and the PR gate's feature shards. Task 1.9 filled the
  durations row of `make test-feature-ci GROUP=n` from the second hand-run nightly.
- `develop/testing.adoc`: the durations and how they stay fresh.
