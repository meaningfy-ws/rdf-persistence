# Decisions log of listing-query-cost

- 2026-12-22 · PLAN derived · spec deltas by a subagent: `rp-service-api` (two requirements),
  `rp-reverse-references` (one); the proposal's "Modified Capabilities" now names them. No delta
  for the stream: `rp-catalogue` already pins the walk and allows the budget and a re-baseline.
- 2026-12-22 · re-shape, outline only · the solution outline and "What Changes" said the
  referrers route "reads and judges only the referrers of the page" and that the diagnosis asks
  "a yes-or-no question for the rest". DEC-3 (every answer stays the same) forbids the first:
  `total` and `hidden_count` are the whole answer's. Both sentences now say what D-5 and D-6
  do. No DEC changed.
- 2026-12-22 · plan attack (`plan-attacker`), 12 findings · folded in:
  - a root with two typed graphs, its own hidden, was listed by the join and hidden by the
    member list: D-1 gains the own-graph filter; the case is in D-4 and tasks 1.3 and 1.8;
  - D-7's first step was already in the code: D-7 now measures the parts (task 3.1), takes two
    reads per page only on that result, else the re-baseline; the old task 3.2 is dropped;
  - D-5 is built only when task 2.1 shows item building as the largest share (RISK-4);
  - the stages share `collaboration.py` and the close files; profile runs go one at a time and
    stage 3 closes last;
  - the race of two reads per page, the start set and order of D-6, the extra read of a ruled
    shelf: each stated, two as error-matrix rows;
  - the model rule of RISK-2 is dropped for a test on `held_plan`, the only producer;
  - RISK-5 (a re-baseline with no gain) and RISK-6 (the cascade's self-set budget) are named;
  - INV-1 and INV-4 name their cases per write path; task 1.7 is split in two.
  Kept against the attack: the two unbudgeted runs of task 1.8 (they are the figures of OQ-1).
- 2026-12-22 · open for the closing round · OQ-1: D-2 narrows DEC-2 (`deep` requests and
  collections with a rule keep the member list).
