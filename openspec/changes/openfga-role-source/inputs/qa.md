<!-- SECONDARY INPUT: preserved, never groomed. The EPIC (proposal.md) is the primary truth. -->

# Question round of openfga-role-source

## Intake

Read: `seed.md`; the archived `fine-grained-access` (DEC-1, DEC-10, DEC-11, D-7, § 3 of its tasks,
`inputs/qa-2026-12-05.md`); PRs #830 and #1086; the access and tenancy code on `develop` at
`92a191876`; `rp-access`; ADR-009; `issue-triage.md`.

Owner's order (2026-12-23): "shape openfga-role-source and themes follow up topics in subagents.
Shape and plan. Consider the including the related open issues". This change covers
`openfga-role-source` only.

## Round 1, sent and answered 2026-12-23

The owner's answer, on the item: "Accept all six, plan only". Every recommendation below is
accepted: Q1 no delivery until a consumer asks (DEC-6); Q2 DEC-2; Q3 DEC-7; Q4 DEC-4; Q5 the three
invariants and the six spec scenarios are confirmed; Q6 RISK-1 to RISK-7 are accepted.

| # | Question | Recommendation (accepted) |
|---|---|---|
| Q1 | The seed's trigger (a consumer needs relation roles or runs OpenFGA) has not fired as far as the repository shows. With roles fed from the records, OpenFGA changes no decision. Deliver now? | Keep the plan, deliver when a consumer asks |
| Q2 | May a role source only confirm grants of the access record (effective = record ∩ source)? This replaces the seed's "revoke in OpenFGA before the record changes" | Yes: "never more" then holds under races and crashes |
| Q3 | Are roles derived from relationships part of this EPIC? | No: an EPIC of its own, with a story |
| Q4 | A sync fails after the record is stored: succeed and log, or answer 503? | Succeed and log |
| Q5 | Are INV-1 to INV-3 (`design.md`) the facts that must stay true, and are the scenarios of `specs/rp-access/spec.md` the proof wanted? | Yes |
| Q6 | Risks to accept: RISK-1 to RISK-7 of `design.md` | Accept |
