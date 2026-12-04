# Docs owed: safe-defaults-and-green-nightly

**No docs owed after the stage.** The change altered a use case and user-facing behaviour, and every
page it touches was written in stage 1 (task 1.7, review findings F-1 and F-2), checked by
`make check-docs`, the stage checker and a cold reader of both tutorials:

- `develop/testing.adoc`: the PR generator workflow, slow tests in the generator lane, the explicit
  timeout rule.
- `user-manual/tenants.adoc`, `access.adoc`, `serve.adoc`, `test.adoc`, `store-and-read.adoc` (since
  moved to `howto/` by docs-first-hour stage 2, PR #790): who may create a tenant,
  `tenant_creator_roles`, `require_tenant_creator`, `open_schema_session`.
- `howto/dump-restore.adoc`: a restore route calls `kit.require_tenant_creator`.
- `tutorials/toy-service.adoc`, `tutorials/first-api.adoc` and both examples: the `founder` creator
  role.
- The CHANGELOG comes from release-please, from the `feat!` commit.
