# Docs owed: file-hooks

No docs owed. Decided at the close, 2027-01-02. The build
([#1420](https://github.com/meaningfy-ws/rdf-persistence/pull/1420)) shipped the five pages the proposal
names: `howto/serve-collaboration-routes.adoc`, `howto/files.adoc`, `howto/model.adoc`,
`architecture/generation.adoc` and `reference/upgrade-notes.adoc`. It also shipped the changelog entries and
regenerated the Python reference.

Known and left under the floor, not owed by this change: the page points of D-16, D-19 and D-25 in the
[decisions log](decisions-log.md). Among them, two how-to samples name a slot `edition` that their class does
not have, and the page linked for removals does not cover removals. The one that matters to an adopter is that the earlier aggregate given to
a callback holds also the slots the caller may not read.
