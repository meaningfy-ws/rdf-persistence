# Clarity gate: fine-grained-access PLAN (design.md + tasks.md)

Attack before the gate (step 7): one fresh adversarial reviewer, 2026-12-05. Ten counterexamples;
all folded in: membership-rule leak and every `Session` read listed (D-4); write transformers and
the validation order (D-5); re-minted parts (D-5 step 3, D-6 union); aggregate decision first
(D-5 step 1, DEC-4); direct-action grants and the creator's grant (D-7); concurrent `set_grants`
(D-7 rebuild from the stored record, one store per tenant, DEC-11 revised); required and `ifabsent`
slots (D-1, D-2, RISK-10); subclass filters (D-4); validation detail (D-5); OpenFGA limits (RISK-6,
spike 3.1).

- run 1, 2026-12-05, 8.6/10, fail (fresh reviewer; 12 gaps listed, all folded in with the attack's
  findings)
- run 2, 2026-12-05, 9.2/10, pass (the same reviewer, run 1's gaps only; two wording leftovers
  folded in).

Accepted by the owner (2026-12-05): `design.md` at about 33 KB against the 16 KB budget for LARGE
(the error matrix, the table of every session read and the OpenFGA sync are what a builder needs).
