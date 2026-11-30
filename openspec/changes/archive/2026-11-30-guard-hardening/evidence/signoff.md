# Sign-off of guard-hardening

Signed off by the owner on 2026-11-30, from the PLAN at `fd4d4601`. No gate re-run.

- **Scenarios:** every scenario of `features/guard_hardening.feature` accepted.
- **Spec deltas:** `specs/rp-reference-collections`, `specs/rp-service-api` and
  `specs/rp-aggregate-store` accepted.
- **Risks:** RISK-1 to RISK-6 of `design.md` accepted (RISK-5 closed).
- **Decisions:** DEC-2 (as changed by the owner, 2026-11-29), DEC-3 and DEC-4 (2026-11-29), and
  the cascade as the second allowed caller of `Transaction._rely_on` (D-2 step 3), which stays
  private (2026-11-30).
