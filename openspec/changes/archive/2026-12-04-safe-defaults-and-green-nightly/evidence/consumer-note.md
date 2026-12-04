# Note for MWBv2's owner (task 2.2)

Handed to the owner on 2026-12-04 to pass on; nothing was sent by the lead.

---

**rdf-persistence: tenant creation is now closed by default (breaking, in the next release)**

From the release after 0.28.0, `POST /{tenant_segment}` answers **403** unless the caller's token
carries a global role named in the new service setting `tenant_creator_roles`. Its default is empty,
so after upgrading nobody can create a tenant until you set it.

What to change in MWBv2:

1. Set the roles allowed to create a tenant, in code
   (`ServiceSettings(..., tenant_creator_roles=["<your role>"])`) or in the environment
   (`RP_TENANT_CREATOR_ROLES='["<your role>"]'`). `["*"]` lets any verified caller create, as before.
2. Tests that create tenants need that role in their tokens, or `["*"]` in their settings.
3. A route of yours that restores or otherwise creates a tenant should call
   `kit.require_tenant_creator(caller)` first; the toolkit does not check it there for you.
4. Optional but recommended: code that opens sessions itself with `open_session` should move to
   `open_schema_session(store, view, ...)`, which enforces the schema's unique keys, the refusal of
   referenced removals and dependence; `open_session` enforces none of them unless given.

Also in that release: `opentelemetry-api` is capped below 1.46 (1.46.0 breaks FastAPI 0.162.0 on
every request; fastapi/fastapi discussion #16870).

Please name the toolkit change `safe-defaults-and-green-nightly` in MWBv2's own change (D-12).
