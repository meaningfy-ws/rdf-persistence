# Acceptance: search-in-list-screens

Date: 2026-12-21. Verdict: **accepted**, every criterion passes.

The owner's standing accept (2026-12-20): "Merge whatever possible, accept all, and execute next
via bot"; "yes align both". Taken as `accept search-in-list-screens` for a report in which every
criterion reads pass.

Checked on `develop` after stage 1 (#1123, merge `9c9dd9253`, the only build stage). The unit files
of the filter (8 files, 1034 tests) passed in one run, and the 25 selected tests of
`tests/integration/api/test_listing.py` passed against a running Fuseki.

| Criterion | Evidence | Verdict |
|---|---|---|
| One box over two slots lists A and B, `total` 2 | `test_listing_routes.py::test_q_lists_the_books_matching_in_any_of_the_slots_and_counts_them`; Fuseki case in `test_listing.py` | pass |
| One slot only lists B, `total` 1 | `test_q_in_one_slot_leaves_out_the_book_that_matches_in_the_other`; Fuseki case | pass |
| `q_in` comma-separated or repeated | `test_list_parameters.py::test_q_in_is_read_as_a_list_or_repeated_and_neither_is_a_filter`; route test | pass |
| A match in both slots counts once | `test_a_book_matching_in_both_slots_is_listed_and_counted_once` and its Fuseki twin | pass |
| Sorted and paged: page holds B, `total` 2 | `test_the_page_of_a_text_match_is_sorted_and_the_total_stays`; Fuseki case | pass |
| A slot that cannot be searched: 400 `bad-query` naming it | `test_q_in_naming_a_slot_that_cannot_be_searched_is_a_bad_query_naming_it`; `test_listing.py` | pass |
| An unreadable `q` or `q_in`: 400 `bad-query` | `test_a_q_or_q_in_that_cannot_be_read_is_a_bad_query`; `test_list_parameters.py` | pass |
| A slot the caller may not read is refused as a filter on it is | `test_guarded_catalogue_slots.py::test_a_filter_or_sort_on_a_slot_the_caller_may_not_read_is_refused` (`match_any` case) | pass |
| A cursor pages only its own `q` and `q_in` | `test_cursor.py::test_the_fingerprint_of_a_text_match_holds_its_text_and_its_slot_set_not_their_order`, with `test_a_cursor_of_another_listing_is_refused_naming_it` (a fingerprint mismatch answers `bad-query`) | pass (by the two tests together; no single test sends `q=g` back) |
| OpenAPI shows `q` and `q_in` exactly where `<slot>~` exists | `test_openapi.py::test_a_listing_offers_q_and_q_in_exactly_when_it_has_a_contains_parameter` | pass |
| #992 done-when: the docs say which route serves a list screen | `howto/summaries-lookup-and-streams.adoc`, `[#list-screen]`, "Which route serves a list screen"; a table row links to it | pass |
| #880 acceptance: `q=f` over both slots lists A and B, total 2; over the name slot lists B | the route and Fuseki cases above | pass |
| No change to `rp-search` (proposal No-gos) | #1123 touches no search route or module | pass |

#992 is served by option 2 (DEC-1): the listing keeps the total and the column sort; `rp-search`
stays the relevance-ordered search. #880 is served in full.

## Not done

Answering #992 (link to `#list-screen`) and #880 (it is in the next release), closing both issues,
and any release wait on the owner. Nothing was sent. The Playwright and typed-client suites were not
run for this report (the generated client carries `match_text` and `match_slots` on `ListRequest`).
