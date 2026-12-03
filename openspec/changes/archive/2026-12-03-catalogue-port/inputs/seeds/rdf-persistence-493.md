<!-- Source: github.com/meaningfy-ws/rdf-persistence/issues/493, copied verbatim on 2026-12-01
     from temp/issues/493.md for the catalogue-port amendment (inputs/qa.md round 8). -->

# #493 Read the graphs of a members page in one query
Source: github.com/meaningfy-ws/rdf-persistence/issues/493, opened 2026-11-28

Follow-up of `collection-members-route` (#419, PR #490), RISK-1, accepted on 2026-11-28.

`GET …/{rp_path}/{id}/members` reads each item of a page with its own `Session.get_graph`, one
after the other: a page costs 2 + `limit` store queries beyond the walk (one `heads` for the route
class, one `heads` for all members, then up to `limit` graph reads, 50 by default and 200 at most),
where a listing reads its page in one `session.page` query.

Proposal: a `Session` read of several graphs in one query (by IRI list), used by
`DocumentApi.members` for the page slice, so a page costs 3 queries plus the walk. If the walk itself
turns out slow for large trees, a cached walk or paging the walk by IRI are the next steps (design.md
of collection-members-route, RISK-1).

When: if a consumer measures members pages as slow; the consumer collections hold tens to hundreds
of members today. The how-to (`howto/reference-collections.adoc`, *The cost of a page*) states the
bound.
