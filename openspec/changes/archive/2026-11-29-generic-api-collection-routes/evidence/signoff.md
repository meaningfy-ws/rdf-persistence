# Scenario sign-off of generic-api-collection-routes

Scenarios provisionally signed off by the lead for the developer (owner away), 2026-11-28.

**Confirmed by the developer, 2026-11-29**, at the start of the epic session: the scenarios below,
and the lead's decisions DEC-1 to DEC-13 (proposal.md) as recorded. Delivery is authorised (commit,
push, PR and merge into `develop` for this change once `make check-all`, and `make test-containers`
when adapters changed, is green locally).

**Re-signed by the developer, 2026-11-29 (D-8):** two cascade scenarios reworded so a shelf holds
members of one class only (the toy's `member_class` rule): the spec scenario "a member the service
writes" and the feature scenario "A member held only by another member". Intent and behaviour
unchanged.

Covered: the spec delta `specs/rp-service-api/spec.md` (three requirements, twenty scenarios, three added on 2026-11-29 with DEC-12 and DEC-13)
and `features/aggregate_referrers.feature`, `features/collection_cascade.feature`,
`features/write_transactions.feature`.
