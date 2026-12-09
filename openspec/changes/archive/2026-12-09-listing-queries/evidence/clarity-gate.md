# Clarity gate of listing-queries

PLAN = `design.md` + `tasks.md`, with the spec delta. Attacked and gated by an independent
reviewer (a subagent given the files, not the planner's conclusion), MEDIUM appetite.

Attack (reviewer, before run 1), each folded in: repeats in another order voided the cursor
(→ `any_of` sorted, `value = any_of[0]`); `-modified` put never-changed aggregates last (→
`COALESCE(modified, created)`, spec text); the listing route holds no `Authorised` (→
`Gate.authorised` then `kit.authorise`); `members` vs `visible_graphs` (→ RISK-5, TC-11);
import cycles (→ constants in `list_request.py`); an empty stamp `VALUES` (→ rendered only when
asked); `summary_stamps` and `deep` missing from the fingerprint (→ TC-8); `IN` compares values
(→ `VALUES` inside `EXISTS`); an AND reader given `any_of` (→ `condition_pairs` refuses);
naive and aware stamps (→ RISK-6, accepted).

- run 1, 2026-12-06, 7.5/10, fail
  Rubric: actionability 8, specificity 7, consistency 7, structure 9, disambiguation 7,
  reference clarity 7. Gaps: A the `Authorised` source; B `any_of` order and `value`; C the
  `modified` fallback; D the summary path (`catalogue_routes`, `summaries.item_of`); E
  `checked_sort` needs no edit; F where the constants live; G `summary_stamps` fingerprinted, the
  stamp branch only when asked; H `deep` normalised; I the worked example's `held_iris`; J error
  rows; K the stream and summary paths in Context; L Q-5 pending while the matrix fixed 404/403.
  Fixed: A to L (L: the rows marked "pending Q-5").
- run 2, 2026-12-06, 9.0/10, pass (the gaps of run 1 only)
  Rubric: 9 on each criterion. Nits M (TC-13 named `IN`), N (a never-changed item's `modified`
  in a summary), O (1.2 and 1.3 share three files) fixed after the run, not re-gated (R-0005).

Accepted gaps (`DEC-` ids): none.
Scenario sign-off and Q-5: see `evidence/signoff.md`.
