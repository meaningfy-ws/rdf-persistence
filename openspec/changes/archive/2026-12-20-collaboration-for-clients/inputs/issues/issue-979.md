# #979 Comments: post and read a thread by the target's IRI
The comment routes sit under `{tenant_segment}/{t}/{rp_path}/{aggregate_id}/comments`
(`rdf_persistence/api/entrypoints/route_assembly.py:195-211` at v0.40.0). A client that holds only
the target's IRI (a reference read from another aggregate, a member of a collection) must first map
it to a path. `rp-lookup` and the new `rp-search` (0.40.0) find aggregates by text, not by IRI.

**Ask:** tenant-level routes in the `comments` family that take the target IRI (for example
`POST {t}/comments` with the target in the body and `GET {t}/comments?target=<iri>`), with the same
gates and answers as the member routes; or a documented IRI-to-path lookup the client may call first.

**Done when** a client posts and reads a thread knowing only the target's IRI.

Requested for 0.41.0. Re-checked against v0.40.0: not addressed.

