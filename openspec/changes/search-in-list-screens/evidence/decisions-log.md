# Decisions log: search-in-list-screens

## Delivery decisions

- **D-1 (stage 1 start, 2026-12-20): three anchors moved, none breaks the bet.** On `develop` at
  the merge of `listing-queries` stage 2: `listing.py` has 256 lines and no ceiling entry in
  `test_module_size.py` (limit 300), so 1.3 has 44 lines of headroom and no ceiling to lower;
  `_root_patterns` and `condition_patterns` live in `listing_conditions.py`; `warning_problems`
  is in `rdf_persistence_generation/checks/hard/check.py`, so 1.2's reserved-name warning goes
  there. Briefs name the real places. Undo: none needed.
- **D-2 (stage 1 start): the two HIGH impact lines are accepted by recommendation.** GitNexus
  rates `_condition_parts` (8 impacted) and `AggregateOpenApi._query_parameters` (3) HIGH. Both
  edits are additive (a pattern joined into `MATCHING`; two parameters declared), and the
  term-models golden and the served goldens guard them (tasks 1.3 and 1.4). Not split: no task
  holds more than one of them. Undo: revert the task's commit.
