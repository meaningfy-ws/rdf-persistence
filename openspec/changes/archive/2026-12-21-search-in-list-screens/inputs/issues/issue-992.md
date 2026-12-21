# #992 Search: offer a total and a sort, so a paged list screen can use it
`GET {t}/rp-search` (0.40.0) answers a `SearchPage` with `next_offset` and **no total**, best first:
aggregates whose label alone holds every word, then the others, each group by label, then by IRI.
It takes no `sort` (`howto/summaries-lookup-and-streams.adoc` at v0.40.0, § "Search by words in text":
"There is no `total`"; the parameter table lists `text`, `type`, `lang`, `limit`, `offset`).

A list screen that shows "N items", pages by number, and sorts by its columns (say a name and a
file name) cannot switch its search box to `rp-search` without losing its count and order while a
search is active. A consumer can neither count the matches (paging stops at 1,000, and the answer
leaves out what the caller may not read before cutting the page) nor re-sort a page (each page would
disagree with the next). When many aggregates share one label, the order falls back to IRI order,
which means nothing to a reader. A listing's `~` filter keeps the count and the sort but reads one
slot, which is what #880 asks to lift.

**Ask**, either:

1. On `rp-search` (and `ServiceKit.search`):
   - `total`, counted as a listing counts it (after access), at least when `type` names one path;
   - `sort` by a named slot of that path, ascending or descending with a leading `-`, as a listing
     takes it (at least one listable slot, and `created`/`modified`), replacing the relevance order.
2. Or say why not, and document the intended pattern for a list screen that needs a count and a
   column sort with a multi-slot word search (for example #880's listing filter instead).

**Done when** a list screen that searches one path with `rp-search` shows how many match and keeps
its column sort, or the docs say which route serves that screen.

Requested for 0.41.0.


