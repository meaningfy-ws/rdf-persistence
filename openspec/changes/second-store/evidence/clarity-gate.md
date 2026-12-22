# Clarity gate: second-store

run 1, 2026-12-22, 9.0/10, pass

Run by the named agent `gate-runner` over `design.md` + `tasks.md`, after two plan attacks
(F1..F13, G1..G12 in `decisions-log.md`). Weighted sum 8.97: a marginal pass.

Gaps listed by run 1:

1. No lane named for the moved or rewritten tests outside the Fuseki cases. Folded in.
2. No batch or chunk size named. Folded in.
3. Retired option text left in OQ-1, OQ-2 and D-9. Left as is.
4. Another change's risk number named in the Context and in S-7. Folded in.
5. The SPARQL forms and the moved-tests list are repeated between `design.md` and `tasks.md`.
   Left as is.
6. Stage 6 red between 6.1 and 6.2/6.3. Folded in.
7. Reasons written beside `none` in the invariant rows. Left as is: allowed.
8. Two weak anchors (an ADR path, a line number into a generated file). Folded in.

Open for the owner: OQ-5 (the signature of `Tenancy.restore`). The PLAN works under (a) and
states what changes under (b).
