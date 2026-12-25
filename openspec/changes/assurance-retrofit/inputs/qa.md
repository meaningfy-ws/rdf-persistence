# Q&A record

fit: 4 · development · consulted: the ADR index, N-1..N-11, rp-aggregate-store, rp-access, rp-tenancy, rp-developer-checks

Read: the two seeds; `AGENTS.md`; `develop/agents.adoc`; `openspec/config.yaml`, `roadmap.yaml` and
the change index; the architecture overview, use cases and ADR index; `setup.cfg`; skillery 5.1.0's
upgrade guide, records guide, artefact overview, tier files and check templates.

The owner's decisions before the round are DEC-1 to DEC-5 (`seeds/owner-seeds.md`).

## Round 1, sent 2026-12-23

The owner answered the same day: "Accept all seven". Each recommendation below is the owner's
decision.

## Q1: One EPIC or two?
- Recommendation, accepted: two. `assurance-retrofit` keeps the assurance part;
  `architecture-records-adoption` takes the rest and is delivered after it.
- → DEC-6

## Q2: How are architecture and specs managed?
- Options: (a) full move to skillery's layout; (b) records beside the Antora site; (c) minimal, with
  records off by an override.
- Recommendation, accepted: (b).
- → `architecture-records-adoption` DEC-2

## Q3: Do contracts stay on in production?
- Recommendation, accepted: yes, `enabled=True`, on the few named methods. A precondition costs about
  1.5 µs (skillery's figure, not measured here).
- → DEC-7

## Q4: How is mutmut or fermut chosen?
- Recommendation, accepted: after the trial on one change. fermut replaces mutmut only if it finds
  the same survivors on the changed lines and handles the themed layout.
- → DEC-8

## Q5: Are INV-1 to INV-4 the facts that must stay true?
- Recommendation, accepted: yes, and add none until these are proven. Left out: a tenant is read and
  written only on its own store.
- → DEC-9

## Q6: Is the port contract check off by a second override?
- Recommendation, accepted: yes, replaced by the local suite-coverage test.
- → DEC-10

## Q7: Who reads records back?
- Recommendation, accepted: the owner alone, with a small record set.
- → `architecture-records-adoption` DEC-3
