# Docs owed: assignee-release-hardening

> Derives from: EPIC `assignee-release-hardening`; evidence/acceptance.md (accepted 2026-11-29).

Decided at accept (2026-11-29): **no docs are owed.** The change altered one use case, releasing
an assignee who loses read access, and its user-facing behaviour. Task 1.7 (D-7) and the fix pass
(D-15 F-5) brought every page that describes it up to date in the same PR, and the checker's
`make check-docs` passed:

| Page | What it now says |
|---|---|
| `user-manual/access.adoc` | The caller of `ServiceKit.set_grants` or `release_assignees` authorises first; a token-role reader is released by the next change of grants |
| `howto/workflow.adoc` | The release paragraph, its paths and limits, the assign/grants race, and the re-add limit of `assignments` |
| `howto/observability.adoc` | The `rp.assignees.release` span among the internal spans |
| `CHANGELOG.md` `[Unreleased]` | The BREAKING removal of `Collaboration.release_unreadable`, and the consumer's switch to `ServiceKit.set_grants` |
