# Clarity gate of batch-class-reads

PLAN = `design.md` + `tasks.md`; no spec delta (`skip_specs`, design PD-5).

- run 1 (planner, full 13-item checklist), 2026-11-30, 8.93/10, pass (R-0005: from 8.8 accepted)
  Rubric: actionability 9 (every task names its files, its TC and its acceptance; PD-4 gives the
  query, the IRIs it takes and where the check runs); specificity 9 (N values, rounds, the ratio's
  definition, 1.25 and the 1.35 band explicit; 2.3's docs line names the page, not the sentence);
  consistency 8.5 (the threshold is stated in DEC-2 and again in PD-3, which refines it with the
  band); structure 9 (tables for anti-patterns, errors and tests; `design.md` under the SMALL
  budget of 8 192 bytes); disambiguation 9 (PD-3's three outcomes are exclusive and complete; the
  IRIs of (b) exclude transformed families, DEC-3); reference clarity 9 (code facts with line
  numbers at `b69e6a228`; every task links `design.md#pd-n`; DECs link to the proposal section,
  not to each DEC).
  Minimums for SMALL met: 5 anti-pattern rows (3), 5 error rows (3), 1 worked example (1).
  Checklist: all 13 ticked; items 2 and 6 hold with D-1 and D-2 left to fill by delivery, as the
  schema's delivery-decisions section expects.
  Attack (planner, inline: SMALL appetite): a missing aggregate refused from the up-front read
  would break the refusal order (→ PD-4 step 3, error row 3, anti-pattern row 3); a transformed
  family in the up-front read would add a query (→ DEC-3); a transformer applying only to a
  descendant (→ `transforms(cls)` covers class, ancestors and descendants, so it is left out);
  timing noise flipping the decision (→ PD-3's band, RISK-1); the toy's two routes differing in
  validation cost (→ RISK-2); a `RATIO_BUDGET` failing the kept test after the owner keeps (a)
  in the band (→ PD-3 raises it to 1.35).
