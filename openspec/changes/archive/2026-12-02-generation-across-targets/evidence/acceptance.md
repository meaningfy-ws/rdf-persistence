# Acceptance: generation-across-targets

**Status: accepted by the owner, 2026-12-02.** The change delivers three use cases (a converted
model reused by a value target; a lock reset on a project that re-seeds; one IRI per element across
a project), so the acceptance demo was offered to the owner after the archive (#686).

What the owner can run to accept (no new code):

- `uv run pytest tests/generator/feature/test_generation_across_targets.py`: every signed-off
  scenario of the three Rules, through `rp-uml2linkml` and `rp-generate`.
- The how-tos `howto/uml-to-linkml.adoc#python-package` and `howto/migrate.adoc#reset` (cold-read
  after stage 3, revised), and `user-manual/generate.adoc#project-iri`.

To validate with it: the delivery decisions DD-1 to DD-10 (`design.md`), among them DD-5 (the
scenario's module is `app_records`, the name the converter writes) and DD-9 (the scenario quotes
`ex:item`, the check prints the expanded IRI); the fix pass and the floor of the full review; and
the owner's call on R1-W2 and R2-W3 (E-rows proven at unit and feature tier).

Verdict: the owner, 2026-12-02: "I accept, complete". Accepted, with the delivery decisions as
taken. R1-W2 and R2-W3 stay open as the owner's call in #695, with the other follow-ups.
