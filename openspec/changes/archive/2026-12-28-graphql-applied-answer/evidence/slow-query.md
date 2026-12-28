# The slow query with many `in` values

A GraphQL query with 4000 `in` values took 41 s on the in-memory store of the tests. Measured on
2026-12-28, in seconds, on a tenant of 5 books (and of 200 on Fuseki). The nested conditions follow a
reference; "slots" are the conditions of one page, each with 50 values.

| Query | In memory, 5 books | Fuseki, 5 books | Fuseki, 200 books |
|---|---|---|---|
| 10 pages of 8 slots, 4000 values | 92.00 | 0.48 | 2.92 |
| 1 page of 8 slots, 400 values | 9.67 | 0.04 | 0.27 |
| 1 page of 8 slots, each value 10 times | 9.77 | 0.08 | 0.32 |
| 10 pages of 2 slots, each value 4 times, no reference followed | 0.77 | 0.42 | 2.23 |

**Cause.** The time is spent inside one query of rdflib, on which the in-memory store runs: it joins
each list of values again for every row of the nested conditions. Fuseki does not.

**The bound of 50 values.** GraphQL lets no more through than the HTTP API. Each page is one listing
and passes the same check: at most 50 distinct values per condition, repeats dropped. The 4000 are
80 conditions of 50, over 10 pages, which the HTTP API takes as 10 listings.

**So nothing changes in the toolkit.** The in-memory store serves tests only.
