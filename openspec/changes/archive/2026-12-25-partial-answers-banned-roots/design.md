# Design: partial-answers-banned-roots

> Derives from: EPIC `partial-answers-banned-roots` (proposal.md, DEC-1, DEC-2). Issues #1193,
> #1198, #1199.

## Decisions

- **PD-1 The own-graph filter.** `IRI(CONCAT(STR(?root), "/graph")) NOT IN (hidden)` beside the
  filter on `?graph`: in `_condition_parts` for every listing-type query, and in the query texts of
  lookup, search and the gated dataset.
- **PD-2 The cut answer.** The body's last line starts and ends with `##` and holds "Incomplete
  results": `QueryRefused`. Read on the last line only, so data holding the same words passes.
- **PD-3 The compressed answer.** The response rebuilt for the status check leaves out
  `content-encoding`: its body is already decoded.

## Delivery decisions

- **D-1 One helper.** The listing's filter and the join's were the same text and took
  `listing_query.py` over 300 lines: both call `own_graph_shown` (`listing_conditions.py`).
- **D-2 Review** (one pass, correctness and design, TINY; no Critical). Done: TC-4 run on a real
  Fuseki without the check, where it fails. Not done: the join's own filter is now redundant and
  stays, being harmless; the mocked Turtle case stays beside the other mocked case of its file.

## Test plan

| TC | Case | Proof | Tier |
|---|---|---|---|
| TC-1 | #1193, listing | `test_a_banned_root_with_a_second_graph_is_never_listed`, no longer an xfail; `shows_nothing_banned` checks every banned book on every listing | unit |
| TC-2 | #1193, lookup and search | `test_a_banned_root_with_a_second_graph_is_never_found` | unit |
| TC-3 | #1193, gated SPARQL | `test_dataset_leaves_out_the_second_graph_of_a_hidden_book` | unit |
| TC-4 | #1198 | `test_an_answer_cut_by_the_timeout_is_refused` (a real Fuseki), `test_only_the_stores_own_last_line_marks_a_cut_turtle_answer` | integration |
| TC-5 | #1199 | `test_a_compressed_answer_is_passed_on_decoded` | unit |
