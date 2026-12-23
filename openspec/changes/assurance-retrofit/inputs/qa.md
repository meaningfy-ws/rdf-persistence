# Q&A record

fit: 4 · development (part A), general (part B) · consulted: the ADR index, N-1..N-11, rp-aggregate-store, rp-access, rp-tenancy, rp-developer-checks

Read: the two seeds; `AGENTS.md`; `develop/agents.adoc`; `openspec/config.yaml`, `roadmap.yaml` and
the change index; the architecture overview, use cases and ADR index; `setup.cfg`; skillery 5.1.0's
upgrade guide, records guide, artefact overview, tier files and check templates.

The owner's decisions of 2026-12-23 are DEC-1 to DEC-5 (`seeds/owner-seeds.md`).

## Round 1, sent 2026-12-23, unanswered

## Q1: One EPIC or two?
- Recommendation: two. `assurance-retrofit` keeps part A; a second change takes part B. A goes
  first, because it guards the expensive failures.
- Answer: open

## Q2: How are architecture and specs managed?
- Options: (a) full move to skillery's layout, every architecture page moved and the specs rewritten
  as use cases; (b) records beside the Antora site: overview, ADRs and record tables move to the
  `architecture/` module, explanation pages and `rp-*` specs stay; (c) minimal: a table of homes,
  records switched off by an override.
- Recommendation: (b). (a) rewrites 494 requirements and 33 use cases for no new check; (c) spends
  the third override and leaves decisions unchecked.
- Answer: open

## Q3: Do contracts stay on in production?
- Recommendation: yes, `enabled=True`, on the few named methods. A broken invariant there is a data
  leak or a lost write, and a precondition costs about 1.5 µs (skillery's figure, not measured here).
- Answer: open

## Q4: How is mutmut or fermut chosen?
- Recommendation: after the trial on one change. fermut replaces mutmut only if it finds the same
  survivors on the changed lines and handles the themed layout; otherwise mutmut stays alone.
- Answer: open

## Q5: Are INV-1 to INV-4 the facts that must stay true?
- Recommendation: yes, and add none until these are proven. Candidate left out: a tenant is read and
  written only on its own store.
- Answer: open

## Q6: Is the port contract check off by a second override (DEC-6)?
- Recommendation: yes, replaced by the local suite-coverage test.
- Answer: open

## Q7: Who reads records back?
- Recommendation: the owner alone on `architecture/readers.txt`, and a small record set (drivers,
  stakeholders, decisions, components, a few risks).
- Answer: open
