# Code facts of collections-of-route (secondary; never deleted or groomed)

Read on `develop` at `f3f2819b` (v0.22.0) by the planner, 2026-12-01. Line numbers in `router.py`,
`openapi.py` and `rp_api_entrypoints.yaml` move when `toy-service-without-workarounds` merges; the
builder re-reads them (task 0.1).

- `ReferenceCollections.collections_of` (`collaboration/services/reference_collections.py`
  l.199-223): `_require_collections` (`LookupError` without `rp_collections`), `_require_aggregate`
  (`InvalidIri`), `rules.require(… READ)`, then `referrer_rows(iri)` filtered to `dcterms:hasPart`
  links from a collection class (*named*), `_rule_holders(iri)` (*ruled*), `_listed(named | ruled)`.
- `_rule_holders` (l.519-534): `heads([iri])` for its types; `graphs_with(MEMBERSHIP_RULE)` returns
  the graph of every aggregate with a rule (every ruled collection of every class), each decoded,
  `_require_served` (`StoredDataInvalid` for a member class the schema lost); one `matches` `ASK`
  (`_meets`, l.536-539; `session.py` l.1094) per collection whose member class is **exactly** one
  of the aggregate's types. Every read goes through the store port's `query` (`_asked`,
  `session.py` l.775-778).
- `_listed` (l.393-397): readable = those of `named | ruled` the caller may read; `hidden_count =
  len(named - readable)`. `collections_of` passes everything as `named`, so a hidden ruled holder
  is counted; `members` passes `ruled` apart (`_gather` l.399-421 already removes the named and the
  structure from it), so a hidden rule-only member is not.
- `collection_classes(view)` (l.57-66) keeps every class with `ReferenceCollection` among its
  ancestors; `class_ancestors` is reflexive by default, so the mixin itself is among them whenever
  the schema imports `rp_collections`.
- `MemberList` (`model/technical/collaboration/rp_collaboration_services.yaml` l.56-67):
  `member_iris`, `hidden_count`. The file is an input of the API's and the collaboration services'
  `rp-manifest.json`, as is `model/technical/api/rp_api_entrypoints.yaml`, which holds `MemberPage`
  and `ReferrerPage` (l.97-133).
- `DocumentApi.referrers` (`api/entrypoints/router.py` l.284-310): `page_request(…,
  REFERRERS_REFUSAL)` (`persistence/services/listing.py` l.159-169), `_require_stored` (l.312: 404
  for nothing stored or another class) in a session that it closes, then one collaboration call, a
  slice, `model_response`. `DocumentApi.members` (l.242-282) keeps the session open around the
  collaboration and reads `session.heads` after it. `add_aggregate_routes` (l.732-813) registers
  `referrers` on every root with `may_read = gate.aggregate(rp_path, READ)`, before the
  service-written return; `collection_classes` is imported (l.63, l.745).
- `located(view, iris, class_name, iri)` (`collaboration/services/referrer_naming.py`): the
  `(rp_path, id)` a referrer is served at, or `None`; tested in
  `tests/unit/collaboration/test_referrer_location.py`.
- `AggregateOpenApi.referrers` (`api/entrypoints/openapi.py` l.640-649): `_success(_media(_ref(
  ReferrerPage.__name__), JSON))`, `(*_READS, problems.BAD_QUERY)`, `_PAGING`.
- `StoredDataInvalid` answers `500 internal-error` (`problems.py` l.114); `TenantBehind`
  `503 tenant-behind` (l.60, l.134). The default page `limit` is 50
  (`rp_persistence_services.yaml` l.91).
- IT-05 (`tests/integration/store/test_collaboration.py` l.459) times `collections_of` over 50
  ruled shelves at ≈ 0.6 s (`docs/modules/ROOT/pages/develop/index.adoc` l.158). The unit test
  `test_a_bad_rule_of_one_collection_of_the_class_fails_collections_of_for_everyone`
  (`tests/unit/collaboration/test_collaboration_collections_adversarial.py` l.1160) stores a bad
  rule collection past the guard.
