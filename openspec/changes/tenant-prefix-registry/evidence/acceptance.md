# Acceptance: tenant-prefix-registry

**Status: offered, not yet given.** The change delivers a use case (a tenant keeps its prefix
declarations; a service and a job read the mapping), so the acceptance demo is offered to the owner.
The owner's session prompt (2026-12-01) asked the lead to archive the change once stage 2 merges; the
lead did so and records here that acceptance is the owner's and still to be given.

What the owner can run to accept (no new code):

- `uv run pytest tests/feature/test_prefix_registry.py`: every signed-off scenario (F1 to F8) over
  the toy service, the routes and the service.
- `make test-containers`: T7, two concurrent creates of one prefix on Fuseki (one 201, one 409).
- The how-to `docs/modules/ROOT/pages/howto/prefix-registry.adoc`, cold-read and revised.

To validate with it: DD-11 (an unreadable body answers 422 `invalid-body`, not 400 as DEC-3's
wording said) and the delivery decisions DD-1 to DD-14 (`design.md`).

Verdict: _pending the owner_ (who, date, accepted or what is wrong).
