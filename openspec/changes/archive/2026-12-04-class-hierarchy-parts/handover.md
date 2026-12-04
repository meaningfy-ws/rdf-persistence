# Hand-over: class-hierarchy-parts, after the acceptance

## Done
Accepted on 2026-12-04 (`evidence/acceptance.md`):
- At the first demo the developer rejected S2 over HTTP and S10 through the API only.
- The fix stage (tasks 3.3 and 3.4, PR #791) fixed both, and the re-run passed.
- DD-1 to DD-20 are validated (DD-23).

The docs owed by the fix stage are written (`evidence/docs-owed.md`): `howto/migrate.adoc#abstract-part`
and `architecture/index.adoc`, with a cold reader on the how-to. The follow-up drafts are kept in
`evidence/followup-drafts.md`. 4.3 is #785 and 4.6 is #786.

## Open
- 4.1, 4.4 and 4.5 (issue drafts) and 4.2 (the consumer message, plus its point 7 after DD-21)
  await the developer's decision; nothing is filed or sent.
- `epic-delivery` and the `code-reviewer` contract list no L2+L3 group (DD-6): a skillery feedback
  item, not filed.
- The release is the developer's.

## Next
The archive, in its own PR: `openspec archive class-hierarchy-parts --yes`, then
`make fix-spec-links`; `openspec validate --all --strict` and `make check-docs` green.
