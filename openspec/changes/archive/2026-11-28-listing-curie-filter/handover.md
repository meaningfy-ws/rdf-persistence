# Hand-over: listing-curie-filter, after stage 1

## Done
Stage 1 (the only stage), PR #498, merged by the lead under the developer's grant for this
epic (admin merge, CI not awaited; the local `make check-all` and `make test-containers` green).

## Decided since the PLAN
D-1 to D-7 (design.md, Delivery decisions); the review's accepted findings, if any, follow them.

## Open
- MWB2 follow-up (D-12): `mwb2-toolkit-v0-17` task 2.6 can now filter by the status it reads, in
  compact form (`mwb:conceptual-mapping/in_development`); its full-IRI filters keep working.
- Merge order: this change merged before `collection-members-route`, which rebases onto it
  (text-only overlap in `router.py`, `documents.py`, `test_documents.py`,
  `tests/integration/api/test_router.py`).

## Next
None: the epic is closed and archived.

## Prompt
None.
