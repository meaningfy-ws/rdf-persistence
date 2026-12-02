# Acceptance: tenant-prefix-registry

**Status: accepted by the owner on 2026-12-02.** The change delivers a use case (a tenant keeps its
prefix declarations; a service and a job read the mapping), so the acceptance demo was offered. The
owner's session prompt (2026-12-01) asked the lead to archive the change once stage 2 merged; the
lead did so with acceptance pending, and the owner then accepted.

What the owner can run to accept (no new code):

- `uv run pytest tests/feature/test_prefix_registry.py`: every signed-off scenario (F1 to F8) over
  the toy service, the routes and the service.
- `make test-containers`: T7, two concurrent creates of one prefix on Fuseki (one 201, one 409).
- The how-to `docs/modules/ROOT/pages/howto/prefix-registry.adoc`, cold-read and revised.

To validate with it: DD-11 (an unreadable body answers 422 `invalid-body`, not 400 as DEC-3's
wording said) and the delivery decisions DD-1 to DD-14 (`design.md`).

Verdict: **accepted**, by the owner, 2026-12-02, in the epic session ("I accept, as you
recommend"), on the lead's summary of what shipped and the evidence above, without a live demo run.
DD-11 validated as recommended: 422 `invalid-body` stands (`design.md`).
