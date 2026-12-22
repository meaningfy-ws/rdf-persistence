# Hand-over: listing-query-cost, during stage 1

## Done
Stage 1 tasks 1.1 to 1.8 built and committed on feat/listing-query-cost-1; no PR yet. Task 1.9 (figures, changelog, docs, full gates) not started.

## Decided since the PLAN
D-8 (evidence/decisions-log.md, Delivery decisions).

## Open
OQ-2, stage 1 waits for the owner (task 1.7, `tests/unit/api/test_listing_membership_equivalence.py`): an `import_quads` member whose IRI the policy does not mint is listed and counted by the join (`listing_query.py:62-66`) but dropped by the member list (`role_permissions.py:104`); test `test_an_imported_member_whose_iri_the_policy_does_not_mint` is red. Recommendation: accept the join's answer (it agrees with the unfiltered listing, which shows the same book), word INV-1 as "for every IRI the policy mints", and set that test to expect the join's answer. Also pre-existing, not this stage: the unfiltered listing shows a banned root with a second typed graph (`listing_query.py:35-38`); test `test_a_banned_root_with_a_second_graph_is_never_listed` is red; recommendation: file an issue and mark the test as a known gap.

## Next
Stage 1, task 1.9 after the owner answers (`answer listing-query-cost: <text>`). Read first: tasks.md §1, design.md D-4 and OQ-2.

## Prompt
On feat/listing-query-cost-1: Start on sonnet. Act as the roadmap lead. Resume stage 1 of openspec/changes/listing-query-cost from handover.md.
