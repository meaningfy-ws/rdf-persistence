# Documentation owed: comment-activity-graph

For the docs stage. The two CHANGELOG entries are proposals: check each statement against the code first.

## CHANGELOG.md, Unreleased

First entry under `### Changed`:

```
- **BREAKING: the statements about comments in activity records are kept in a graph of their own**
  (`comment-activity-graph`). The layout version is 4, and the service migrates each database at its
  first start. Stop every old instance before you start a new one, and do not upgrade by a rolling
  deployment: an earlier version must not write to a migrated database. An earlier version refuses a
  dump made at 4. A custom IRI policy under which the new graph's IRI can meet another graph is refused
  at start-up. Before you upgrade, count the parts that have no class, dump every tenant and copy the
  store. The upgrade notes have the count, the order of the steps and the two ways back.
```

Last entry under `### Added`:

```
- **A migration step can insert into a sibling graph** (`comment-activity-graph`), with the optional
  field `insert_into_sibling`. `migration_request`, `migrate_database` and `migrate_dataset` take an
  optional `registry`, the IRI of the database's registry graph, which `Tenancy.registry_of` gives. An
  application that calls them itself on a tenant database should pass it. See
  `reference/migration-files.adoc`.
```

## Upgrade notes

- Delete the later sentence "An earlier service refuses a dump made at 4, by its stamp."; the *Dumps*
  bullet says it already.
- The lead's tracking item has one more sentence to reword.

## Not owed here

The two module names in the architecture overview: a change of kind architecture adds them (D-63).
