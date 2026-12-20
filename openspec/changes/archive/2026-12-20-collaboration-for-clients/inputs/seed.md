# Seeds (secondary; never groomed)

Captured 2026-12-08 by the coordinator. The issues' bodies at that date are in `issues/`: #976,
#978 and #979 come from the first consumer and were checked against v0.40.0. #950 holds the
collaboration items `split-the-api-kit` deferred.

Facts checked on `develop` 150b9dc04:
- `api/entrypoints/assignee_routes.py` serves only `PUT {member}/assignees`.
- `Collaboration.roles_held` exists (`collaboration/services/collaboration.py`).
- The `Identity` port (`access/services/identity.py`) lists and finds accounts. It has no lookup of
  display names by principal yet.
- Anchored comments shipped with `model-extension` stage 1 (#972, CHANGELOG [Unreleased]).

No question round was held. The owner said "continue without questions", so the coordinator took
each decision as a DEC, open to the owner's overrule at the PLAN's sign-off.
