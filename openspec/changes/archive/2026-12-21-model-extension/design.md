# Design: model-extension

> Derives from: EPIC `model-extension` ([proposal.md](proposal.md)), backlog B12. Decisions DEC-1 to
> DEC-12 (proposal.md) are cited, not restated; D-1 to D-11 below are the planning decisions.
> Questions Q-23, Q-24, Q-B12-1 to Q-B12-3 answered by the developer, 2026-12-05, each (a)
> ([inputs/qa.md](inputs/qa.md)); evidence in
> [inputs/recheck.md](inputs/recheck.md). Line numbers are at `develop` `9e2de5aa6`; task 0.2
> re-reads them after B4, B5, B6 and B10 merge. D-6 to D-10 (stages 2 and 3) were re-read on
> `develop` `43228c953` (2026-12-09, after #1045) and give its paths and lines; each keeps one
> "Was" line for what it said before. [D-19](#d-19) records the order.

## Context

The toolkit's comment is already a Web Annotation (`Comment`, `class_uri: oa:Annotation`,
`rp_discussion.yaml:67-95`) and its activities already PROV-O (`rp_provenance.yaml:29-63`). What a
W3C client misses is narrower than the backlog row suggests: an anchor inside the target, a read of
one aggregate's history, and the statement of what the file metadata means in DCAT and LDP terms.
The CURIE half of F-P1A-015 is a mapper gap: the HTTP JSON-LD write and the listing expand compact
IRIs with the generated context, the Python write path does not (`mapper.py:24-25`).

F-P5-010 is narrower too: a consumer class can subclass a toolkit class today, but the toolkit never
builds or reads that subclass, the toolkit's closed shape refuses the subclass's extra properties,
and the converter drops a drawn toolkit link silently. Of the target's 15 links from a toolkit
class, 12 exist, the workflow's states are B10's and relation constraints are B5's; the anchor is
this EPIC's. The extension mechanism (stage 3) serves the links no target names yet.

## Goals / Non-Goals

**Goals:** the five outline items of the proposal, each with its scenarios in `specs/`.

**Non-goals:** the no-gos of the proposal; in particular no migration, no change of a stored IRI,
no route family beyond the history.

## Decisions

### D-1

**The anchor model** (DEC-1, DEC-2; stage 1). In `rdf_persistence/model/rp_discussion.yaml`
(prefixes unchanged: `oa`, `dcterms`, `rp`):

```yaml
classes:
  Comment:            # existing; gains one slot and one annotation
    slots: [..., anchor]
    annotations: {rp_path: rp-comments, rp_iri_type: rp-comment, rp_writes: toolkit,
                  rp_extensible: true}          # the annotation is stage 3's (D-7)
  Anchor:
    title: Anchor
    description: The part of the target a comment is about, and the text it selects there.
    class_uri: oa:SpecificResource
    slots: [has_source, anchored_property, has_selector]
    slot_usage: {has_source: {required: true}}
  Selector:
    class_uri: oa:Selector
    abstract: true
  TextQuoteSelector:
    class_uri: oa:TextQuoteSelector
    is_a: Selector
    slots: [exact_text, prefix_text, suffix_text]
    slot_usage: {exact_text: {required: true}}
  TextPositionSelector:
    class_uri: oa:TextPositionSelector
    is_a: Selector
    slots: [start_position, end_position]
    slot_usage: {start_position: {required: true}, end_position: {required: true}}
slots:
  anchor:            {slot_uri: rp:anchor, range: Anchor, inlined: true, annotations: {owned: true}}
  has_source:        {slot_uri: oa:hasSource, range: uri}
  anchored_property: {slot_uri: rp:anchoredProperty, range: uri}
  has_selector:      {slot_uri: oa:hasSelector, range: Selector, inlined: true, annotations: {owned: true}}
  exact_text:        {slot_uri: oa:exact, range: string}
  prefix_text:       {slot_uri: oa:prefix, range: string}
  suffix_text:       {slot_uri: oa:suffix, range: string}
  start_position:    {slot_uri: oa:start, range: integer, minimum_value: 0}
  end_position:      {slot_uri: oa:end, range: integer, minimum_value: 0}
```

Each class and slot carries a title and a description (the lint asks for them). The owned parts
follow `generations` (`rp_provenance.yaml`, `owned: true`): they live in the comment's graph and go
with it. `has_selector` ranges over the abstract `Selector`, so the generated type is the union of
the two concrete selectors and the mapper reads a stored selector as its most specific class
(`class-hierarchy-parts` DEC-1, DEC-3). The slot names avoid bare `prefix`, `start`, `exact`, which
a consumer module may already define. An added optional slot and added classes ask for no version
(`rp-schema-migrations` "an added optional slot"); the metamodel stays at version 3 and the lock
records the additions.

### D-2

**Posting an anchored comment** (DEC-3; stage 1). `Discussion.comment` and `Collaboration.comment`
gain the keyword `anchor: Anchor | None = None`. After today's checks (`discussion.py:197-207`) and
before `_store`, `_require_anchor(iri, anchor, reply_to)` runs, in this order, each refusal an
`InvalidBody` naming the field:

1. `reply_to` given with an anchor: "a reply is anchored by the comment it answers".
2. the target's graph is read once: `_require_commentable` (`discussion.py:262-267`) already calls
   `self._session.get_graph(iri)` and now returns that graph for this check; `has_source` is `iri` or an IRI subject (`URIRef`, never a blank node) of that graph, else
   "anchor source <s> is not <iri> or one of its parts".
3. `has_selector` given without `anchored_property`: "a selector needs the anchored property".
4. `anchored_property` given: the graph holds at least one triple `(has_source, anchored_property,
   literal)`, else "<p> holds no text on <s>".
5. `TextPositionSelector` with `start_position > end_position`: "start after end"; a blank
   `exact_text` (after stripping): "the quoted text is blank". (Negative values are refused by the
   model's `minimum_value` when the `Anchor` is built.)

`_store` passes `anchor=anchor` to the `Comment` it builds (`discussion.py:303`). `thread` returns
it as stored. No check compares the quote or the positions with the current text (DEC-3).

**At 0.2 (2026-12-07, `develop` `031cae35b`).** Since `fine-grained-access` stage 1 (#930) there
are two reads: `Session.get_graph` is the caller's view (protected slots the caller may not read,
and the parts only they reach, left out) and `Session.stored_graph` is the toolkit's whole read.
`_require_commentable` (`discussion.py:245-250`) now reads `stored_graph` and returns nothing; it
keeps that read for its own check. Step 2 to 4 read **`get_graph(iri)`**, once, and only when an
anchor is given: an anchor is accepted only on what the caller can read, so the answer (accepted,
or "holds no text") never tells whether a hidden slot holds text. `_require_commentable` therefore
does not return its graph. `_store` builds the `Comment` at `discussion.py:286-294`.

### D-3

**The comment route** (stage 1, after B6's stage 4). B6 generates the comment body in
`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` (`split-the-api-kit` D-8). This EPIC
adds to that body an optional `anchor` slot ranging over the metamodel's `Anchor` (the module
imports `rp_discussion`), passed through to `collaboration.comment(..., anchor=)`. The answer is
the `Comment` as B6 returns it, now with its `anchor`. Task 0.2 reads B6's merged body name and
route module and fixes the paths of task 1.3; if B6 is not merged, stage 1 ships 1.1, 1.2, 1.4 and
1.5 and task 1.3 moves to stage 2 (RISK-1).

**At 0.2 (2026-12-07).** B6 is merged through stage 4 (#936). The body is `CommentRequest`
(`rp_api_entrypoints.yaml:294-307`: `body_value`, `comment_audience`, `comment_references`,
`replies_to`); the route module is `rdf_persistence/api/entrypoints/thread_routes.py`
(`ThreadApi.comment`, `:101-135`), whose answer is the comment from the caller's thread or, when
the audience hides it from its author, a `Comment` rebuilt from the body (`:124-132`): that rebuilt
answer carries the anchor too. The body is read with `read_model` (plain JSON, Pydantic), not the
JSON-LD document parse, so #785's refusal of a node's foreign slot and #741's refusal of a
toolkit-filled slot (both on create and replace bodies) do not reach it; the abstract `Selector` is
refused by the generated union, as TC-1.3-2 states. B6 stage 5 edits the same schema file
(`TenantCreate.store`), not this body; it merges first and this stage rebases on it.

### D-4

**File mappings** (DEC-4; stage 1). `rdf_persistence/model/rp_files.yaml` gains the prefixes
`ldp: http://www.w3.org/ns/ldp#`, `dcat: http://www.w3.org/ns/dcat#`,
`spdx: http://spdx.org/rdf/terms#`, `prov: http://www.w3.org/ns/prov#` and the mappings of DEC-4.
No `slot_uri` or `class_uri` changes, so no generated Python, TypeScript, context or shape changes
(the stage rule of task 1.4 checks it). `rdf_persistence_generation/extensions/asciidoc.py` renders,
for each class and each slot that has any, one row "W3C mappings" listing each mapping as
`<kind>: <CURIE>` in the order exact, close, broad, narrow, related; a class or slot without
mappings gets no row. `rp_core.yaml`'s existing mappings appear too: `Principal`
`exact_mappings: ODRL:Party` (`:52-53`) and the mixin above it, `broad_mappings: prov:Entity`
(`:45-47`).

### D-5

**Compact IRIs on write** (DEC-5; stage 1). The expansion runs once, where a model enters a write,
so every check after it (the IRI policy's `not_aggregates`, `session.py:896-898`; the collection
write guard, `write_guards.py:344`; the validators' `_visible`, `aggregate_validators.py:364`) sees
the full IRI.

- `Mapper.__init__` (`mapper.py:162`) gains `expand_iri: Callable[[str], str] | None = None`.
- New `Mapper.expanded(obj: BaseModel) -> BaseModel`: `obj` itself when there is no `expand_iri`;
  else a copy (`replaced`) in which every value of a slot where `holds_iri_value(view, slot)` is
  true (`schema_structure.py:191`, the listing's rule: it holds an IRI and its range is no enum),
  on the root and on its owned parts, single or multivalued, is passed through `expand_iri`. The
  `id` of the root and of its parts is never changed.
- `UnitOfWork.commit` (`mapper.py:560`), first statement after its argument check (before `order`
  is taken, `:591`), replaces each dirty root by `self._mapper.expanded(...)` in `self._objects`.
  `add` (`:503`) only stores the root, so a caller's edit after `add` and before `commit` is kept,
  and every guard, validator and `to_triples` (`:640`) inside the commit reads the expanded copy; a
  read of that root after the commit in the same unit of work returns the expanded copy.
- The service kit builds its mapper with `expand_iri=documents.expand_iri`; `Documents` is built at
  `kit.py:265`, before the mapper at `:280` (B6's `kit_wiring.py` keeps that order, task 0.2).
- Not expanded: the string arguments of the toolkit's verbs (a comment's `references`, `reply_to`,
  an anchor's `has_source`), which `not_aggregates` keeps refusing as today, and anything written
  through `add_graph` (the toolkit's own records). The module docstring line `mapper.py:24-25`
  says so. A mapper built without `expand_iri` (the access store's, `access.py:131`; a library
  user's own) keeps today's behaviour; the user manual says so.

**At 0.2 (2026-12-07).** `UnitOfWork` has moved to
`rdf_persistence/persistence/services/unit_of_work.py` (`commit` at `:123`, the single and the
batched paths both start there; the expansion runs before either takes its order).
`holds_iri_value` is in `rdf_persistence/schema/services/served_structure.py:60`. The kit is
wired in `api/entrypoints/kit_wiring.py`: `Documents` at `:192`, the `Mapper` at `:205`, so
`documents.expand_iri` (`api/services/documents.py:301`) is there to pass. Neither module is in
`library_interface.READING`, so task 1.5 needs no `make generate`.

### D-6

**The history** (DEC-6; stage 2). Paths and lines at `develop` `43228c953` (2026-12-09).

- **Store.** New `Outbox.history` in `rdf_persistence/persistence/services/outbox.py`, beside
  `Outbox.activities` (`:97`), with its own SPARQL template `READ_HISTORY` beside
  `READ_ACTIVITIES` (`:23`). `Session.history` is a delegate to it, beside `Session.activities`
  (`session.py:308`, itself a delegate to `Outbox.activities`). `READ_HISTORY`, in one statement:
  an inner `SELECT DISTINCT ?activity ?start` over the provenance graph with the pattern
  `?activity ($generation|$invalidation) ?of_part . ?of_part $p_entity $entity` and
  `OPTIONAL { ?activity $started ?start }`, `ORDER BY ?start ?activity LIMIT $limit OFFSET
  $offset` (SPARQL orders typed `xsd:dateTime` by value; an unbound `?start` sorts first); the
  outer query takes each selected activity's own statements and those of its generations and
  invalidations, minus the relay plumbing, as `READ_ACTIVITIES` does. `READ_HISTORY` writes that
  pattern itself: `_OF_ENTITY` (`outbox.py:66`), the fragment `READ_ACTIVITIES` uses, is not
  changed. The terms are `v.HAS_GENERATION`, `v.HAS_INVALIDATION`, `v.ENTITY`, `v.RELAY_PLUMBING`
  (`vocabulary.py:133`, `:134`, `:144`, `:163`) and the predicate of `started_at_time`
  (`prov:startedAtTime`), filled by `fill`/`term`/`term_list`, never concatenated
  (`rp-aggregate-store` "SPARQL is never built by concatenating input"). The outer query does not
  keep the inner order, so the session returns the graphs unordered with the count the inner query
  selected, and the caller orders them. `outbox.py` decodes nothing (the
  `session-and-provenance-without-mapper` contract holds).
- **Signature, fixed:** `Session.history(iri, *, limit, offset) -> tuple[dict[str, Graph], int]`
  (the graphs by activity IRI; the number the inner query selected).
- **Library.** New `Collaboration.history(iri, *, limit=50, offset=0) -> History`: the READ check
  `self._policy.decide(self._caller, self._access, iri, Action.READ)`, as `Discussion.thread`
  makes it (`discussion.py:292`); `NotFound` when `iri` has no graph; `limit` 1 to 200 (B6's page
  cap, `PAGE`, `persistence/services/list_request.py:38`, from `ListRequest.limit`
  `maximum_value: 200`, `rp_persistence_services.yaml:347`) and `offset` ≥ 0 else `InvalidBody`
  (422 to a library caller); each graph decoded as `most_specific(view, <the schema class
  names whose IRI is among the activity's stored types and that descend from Activity>)`,
  `Activity` itself when none; a graph the class refuses is skipped (as
  `aggregate_activities._decode` skips, `aggregate_activities.py:43-52`) and, new here, logged at
  `WARNING` on the collaboration logger with the activity IRI; each activity narrowed by `_about`
  (`:55`); the list sorted by `(moment_of(started_at_time), id)`, the key of `:39` (`moment_of`,
  `discussion.py:146`; `moment_of(None)` sorts first). It returns a `History`:
  `history_activities` the sorted list, `history_next_offset` `offset + limit` when the inner
  query selected `limit` activities, else `None`, so a page shortened by a skipped activity is not
  mistaken for the last. `History` is a generated model in
  `model/technical/collaboration/rp_collaboration_services.yaml` (P-0007), which gains the import
  `rdf_persistence/model/rp_provenance` and two slots: `history_activities` (`range: Activity`,
  `multivalued`, `inlined_as_list`, required) and `history_next_offset` (`range: integer`,
  `minimum_value: 1`, optional). The names carry the `history_` prefix because
  `rp_api_entrypoints.yaml`, which imports this module, already declares `next_offset` (`:856`).
  Each item stays its own Python class: the list holds the decoded instances (`ApproveBook`,
  `ShelveBooks`), and pydantic keeps a subclass instance given to a field of its base. The
  history's graphs are records, not the aggregate's slots, so the caller's view (`get_graph`,
  #930) does not apply.
- **Where the library body lives** (depends on O-1). Under O-1 (a), the working assumption until
  the owner answers: `aggregate_activities.py` (90 lines) **gains** a function
  `aggregate_history(session, mapper, view, iri, *, limit, offset, log) -> History` that holds the
  decoding, skipping, logging, narrowing, sorting and `history_next_offset`; `Collaboration.history` holds
  the READ check, `NotFound`, the `limit` and `offset` checks and the call. Under (b) or (c): the
  whole body is in `Collaboration.history`, and `aggregate_activities.py` is only imported
  (`_decode`, `_about`). Either way the `collaboration-layers` contract (`.importlinter:296-305`)
  holds: `collaboration` sits above `aggregate_activities`.
- **Route.** `GET {member}/history` on every served root class, gate `aggregate(READ)`. The query
  is parsed as the thread's is (`ThreadApi.thread`, `thread_routes.py:89`): `page_request(params,
  HISTORY_REFUSAL)` (`api/services/paging.py`, re-exporting `list_request.py:105`), so `limit`
  1 to 200, default 50, `offset` 0 to `MAX_OFFSET`, and a bad value, a filter or `sort` is
  `BadQuery`, **400** (`api/entrypoints/problems.py:59`); `HISTORY_REFUSAL` reads "the history of
  an aggregate is listed oldest first; only limit and offset are taken". Then, as
  `ThreadApi.thread` does (`:90-91`): `async with self._kit.collaboration(checked) as
  collaboration`, `self._documents._require_stored(collaboration.session, iri)` (404,
  `document_api.py:186`), `collaboration.history(iri, limit=…, offset=…)`. 200 `HistoryPage`,
  generated in `rp_api_entrypoints.yaml` beside `ThreadPage` (`:323`) from slots that module
  already has: `items` (`range: Any`, multivalued, `rp_persistence_services.yaml:329-334`),
  required; `limit`, `offset`, required; `next_offset` (`:856`), absent on the last page.
- **How an item dumps as its own class.** `model_response` dumps the declared type
  (`model.model_dump_json(exclude_none=True)`, `responses.py:38`), and pydantic 2 dumps a field
  by its declared type, so a typed `items: list[Activity]` would drop `ShelveBooks`'s
  `shelf_note`. The route therefore fills `items` with `[a.model_dump(mode="json",
  exclude_none=True) for a in history.history_activities]`: each item is dumped by its own class
  before it enters the `Any` list, as the listings' `items` are filled with plain values. No new
  serialisation mechanism. TC-2.3-6 proves a subclass's own slot appears.
- **Where the route lives.** The route and its `RouteDocs` are a new
  `api/entrypoints/history_routes.py` (`add_history_routes`), as `thread_routes.py` holds the
  comment route and its docs, since `aggregate_openapi.py` (295 lines) and `document_api.py`
  (298) have no room under 300; `add_aggregate_routes` (`aggregate_routes.py`, beside `referrers`
  at `:154`) mounts it. `.importlinter`: `history_routes` joins the `route-parts` layer of
  `thread_routes` (`:564`) with an `ignore_imports` line `rdf_persistence.api.entrypoints.history_routes
  -> rdf_persistence.api.entrypoints.document_api`, as `:570` has for `thread_routes` (the import
  is under `TYPE_CHECKING`, as `thread_routes.py:41`); and it joins the `source_modules` of
  `toolkit-route-modules` (`:611-619`): it imports no library service, it reaches
  `Collaboration.history` through `kit.collaboration(checked)` and `page_request` through
  `api/services/paging.py`. `HistoryPage` joins `TOOLKIT_BODIES` (`route_doc_constants.py:44`),
  since every served class has the route. Keys are the slots' field names (`started_at_time`,
  `was_associated_with`, `generations`), which the generated context maps to PROV-O
  (`started_at_time` to `prov:startedAtTime`, `core/domain/generated/context.jsonld:405-407`).
  Whether a consumer may decline the route: O-2.
- **Sizes.** `session.py` is 680 lines and `collaboration.py` 367, each at its ceiling
  (`tests/unit/tooling/test_module_size.py`); for `collaboration.py`, D-17 said a split is the
  next change's when it grows again; `session.py`'s size is the open issue #914's. O-1.
- **Moves to come.** `split-the-themes` stage 4b removes `aggregate_activities.py` (its reads and
  `moment_of` go to `provenance/services/activity_reads.py`) and splits `collaboration.py` and
  `discussion.py` into faces (its D-6, D-8). Whichever merges second rebases and imports the names
  from where they then are (its D-14 treats this change as a wait only while it is in delivery).

Was (the full text is in git): `Session.activities` at `session.py:961` at the gate and `:280` at
stage 1's task 0.2; the READ check first written as `self._rules.require`; the route first placed
in "B6's route module for the member families"; `limit` 1 to 500 with 422 on the route;
`History(items, next_offset)` without slot ranges.

### D-7

**The extension check** (DEC-7 to DEC-9; stage 3). Paths and lines at `develop` `43228c953`.
`RpAnnotation` (the enum at `rp_core.yaml:312`, generated `core/domain/generated/rp_core.py:48`)
gains `rp_extensible` ("the toolkit builds a declared extension of this class where it would the
class") and `rp_extends` ("this class is the declared extension of the toolkit class named"). New
`rdf_persistence_generation/checks/extension.py`, `extension_problems(view) ->
Iterator[CheckProblem]`, called in `_class_problems` (`checks/hard.py:539`) beside
`toolkit_filled_problems` (`:545`); `hard_problems` (`:618`) reaches it through `_class_problems`
(`:631`). `hard.py` is 678 lines, at its ceiling: the import and the call raise it by about two
lines (O-1). `split-the-themes` task 3.3 edits `hard.py` too (its `AGGREGATE_ROOT` import moves to
`schema`); task 3.2 here starts on that merged file (D-19). Each problem fails the run with one
line naming the class and the rule (`extension <Class>: E<n> <reason>`):

| Rule | Refused when |
|---|---|
| E1 | `rp_extends` names a class that is not in the toolkit's metamodel (`METAMODEL_DIR`, `rdf_persistence_generation/technical_checks.py:23`) |
| E2 | the named class has no `rp_extensible: true` |
| E3 | the extension's `is_a` is not the named class |
| E4 | the extension's `class_uri`, expanded, differs from the named class's |
| E5 | an own slot (not induced from the named class) is required, or the extension has `slot_usage` on an inherited slot, mixins, `rp_path` or `abstract: true` |
| E6 | an own slot's `slot_uri`, expanded, equals the IRI of a slot of the named class |
| E7 | two classes of the closure extend the same toolkit class |
| E8 | a class that shares an extensible toolkit class's IRI and `is_a` it, without `rp_extends` (an undeclared extension the toolkit would not build) |

**The project IRI check.** `checks/project_iris.py` (126 lines) refuses two classes on one IRI
(`_is_clash`, `:88-97`, over every non-technical module of the closure, `_own_schemas`, `:70-75`;
`project_iri_problems`, `:100`), so a valid extension would fail
there. `_is_clash` gains one exemption: an IRI whose class entries are exactly a toolkit class and
its declared extension is no clash. `project_iri_problems` works out the pairs from its views
(for each view, each class `c` with `extension_of(view, c) != c` and E1 to E4 holding, by the same
helpers `checks/extension.py` uses) and passes them to `_is_clash` as a new keyword argument
`allowed_pairs`. Any third class on that IRI still clashes. `extension_of` is created in task 3.2,
before its three readers.

Was (the full text is in git): the call placed in `hard_problems` at `hard.py:533`; `_is_clash` at
`:94-97`.

### D-8

**The extension's shape** (stage 3). In `rdf_persistence_generation/extensions/shacl.py`, for a
schema whose closure holds an extension, the toolkit class it extends gets no node shape in that
schema's `shapes.ttl`; the extension's shape (closed, with the inherited and own properties,
`sh:targetClass` the shared IRI) stands in its place, so one closed shape targets `oa:Annotation`.
A schema without an extension produces byte-identical shapes (task 3.3's stage rule). On
`43228c953`, `extensions/shacl.py` is 157 lines; the closed rule is `_build_ignored_properties`
(`:79-81`: closed unless mixin or abstract), and `as_graph` (`:142`) adds the form hints of
`extensions/form_hints.py`; the extension's shape takes them as any class's shape does.

### D-9

**The extension at run time** (stage 3, after `split-the-themes` stage 3, D-19). Paths and lines
at `develop` `43228c953`.

- **`extension_of(view, name) -> str`**: the name of the class with `rp_extends: <name>` in the
  view, else `name`. It is a shared name (the generator's check and SHACL step and the library read
  it), so it lives in a `library_interface.READING` module (DEC-12). `split-the-themes` stage 3
  (its D-4, task 3.3) splits `schema/services/schema_structure.py` (686 lines today) into
  `schema_annotations.py`, `schema_slots.py`, `schema_roots.py`, `schema_families.py` and a face;
  every part the generator imports joins `READING` (its D-13). `extension_of` goes into
  `schema_families.py`, beside `family`, which `specificity.py:30` imports; task 3.2's builder
  confirms the part's name on the merged `develop`.
- **`specificity.most_specific`** (`:43`): when two candidate names share a class IRI and one is
  the declared extension of the other, the extension is the leaf (today neither is, the docstring
  at `:55-57`). Any reader that picks a class for an `oa:Annotation` node then gets the extension.
  On `43228c953` it has 8 direct calls in 8 modules outside `specificity.py`:
  `collaboration/services/aggregate_validators.py:273`, `persistence/services/part_class.py:48`,
  `api/entrypoints/reach_queries.py:58`, `api/services/part_types.py:40`,
  `api/services/part_settling.py:155`, `collaboration/services/reference_collections.py:77`,
  `api/services/document_classes.py:129` (whose `_most_specific` is called at `:84` and `:107`),
  `collaboration/services/referrer_naming.py:67`; and one inside, `specificity.py:80`
  (`family_root`). That is task 3.4's fixed list for RISK-4. GitNexus at the stage 1 index rated it
  **CRITICAL** (52 dependents, 14 flows: the document read, create and replace, framing, listings,
  the relay): task 3.4's stage start re-runs the impact, and the change goes to the developer
  before its brief.
- **The class built and read.** `Discussion.__init__` takes `models` (`GeneratedModels`, which
  `Collaboration.__init__` takes at `collaboration.py:57` and today passes to
  `ReferenceCollections` only) and resolves `self._comment =
  models.named(extension_of(view, COMMENT))` (`GeneratedModels.named`, `mapper.py:93`).
  `Discussion._model` (`discussion.py:407-426`) builds `self._comment(...)`; `_decode`
  (`:459-462`) reads with it through `decode_typed`, the call `judged` (`:298`) and `_referring`
  (`:321`) go through. The IRI is still minted from `Comment` (`mint_iri(self._view.get_class(
  COMMENT), …)`, `:418`, unchanged), so extended comments keep the `rp-comment` IRI type and path.
- **The other places that build a `Comment`.** `ThreadApi.comment` (`thread_routes.py:101`)
  rebuilds the answer when the audience hides it from its author (`:128-137`): it builds the
  extension's class from the sent body, `fields` included. `Transitions` builds a transition's
  comment as `Comment(...)` (`collaboration/services/transitions.py:220`): it stays `Comment` (a
  transition takes no `fields`) and reads back as the extension with its own slots empty, as DEC-8
  reads a comment stored before the extension (TC-3.4-8).
- **Values in.** `comment(..., fields: Mapping[str, object] | None = None)`. With `fields` and no
  extension: `InvalidBody` "the schema declares no extension of Comment". A key that is not an own
  slot of the extension (a toolkit slot included): `InvalidBody` naming the key. The values are
  validated by building the extension model in the same call (`self._comment(id=..., ...,
  **fields)`); a Pydantic `ValidationError` becomes `InvalidBody` with its first error's location
  and message. The mapping never travels beyond that call (PD-24; a leader's choice, D-11). #741
  refuses a toolkit-filled value in a create or replace body and #785 a slot the node's class
  lacks; neither reads `CommentRequest`, but E5 and the `fields` check agree with #785's rule when
  an extension's slot reaches a JSON-LD body.
- **Where the `fields` code lives** (depends on O-1). Under O-1 (a), the working assumption until
  the owner answers: a new `collaboration/services/comment_fields.py` holds `comment_class(view,
  models)` (the `models.named(extension_of(...))` lookup) and `with_fields(comment_class, fields,
  **slots)` (the key checks, the build, the `ValidationError` to `InvalidBody`); `discussion.py`
  calls it. Its place in the `.importlinter` `collaboration-layers` contract
  (`.importlinter:296-305`): a new layer directly below the `discussion | reference_collections |
  workflows | referrer_naming` layer and above `access.services.access` (it imports neither).
  Under (b) or (c): the same code is private to `discussion.py`, and no module is added.
- **Route.** `CommentRequest` (`rp_api_entrypoints.yaml:306`) gains `fields` (a JSON object);
  `ThreadApi.comment` passes it; the OpenAPI operation (`comment_docs`, `thread_routes.py:60`)
  describes `fields` with a `$ref` to the extension's component when the schema has one, else no
  `fields` property is documented and a sent one is refused as above. `GET {member}/comments`
  dumps each comment as its own class (the extension's keys included). `ThreadPage.comments`
  ranges `Comment` (`rp_api_entrypoints.yaml:323-341`, a toolkit module that cannot name a
  consumer's class), and `model_response` dumps the declared type (`responses.py:38`), so as it
  stands `severity` would be dropped. The mechanism: `model_response` gains a keyword
  `as_any: bool = False`, passed as `serialize_as_any=as_any` to `model_dump_json` (pydantic
  2.14, `uv.lock`), and `ThreadApi.thread` and `ThreadApi.comment` call it with `as_any=True`,
  so each comment dumps by its own class; every other caller is unchanged. (The history route
  needs no such keyword: its `items` are `Any`, filled with dicts, D-6.) TC-3.5-2 proves
  `severity` appears. `collaboration-for-clients`
  stage 2 (not merged) adds a comment route by the target's IRI through the same `ThreadApi.comment`
  and `CommentRequest` (its task 2.3): once merged, `fields` reaches it with no other code.
  Whichever merges second rebases.
- **Sizes.** `discussion.py` is 462 lines and `collaboration.py` 367, each at its ceiling, the
  `discussion.py` split an open issue (D-17, D-18). O-1.

Was (the full text is in git): `extension_of` placed in `schema_structure.py`; `models[...]` by
subscript; the build placed in `_store` (`discussion.py:303`, then `:286`); the mint at `:292`,
then `:275`; "9 direct callers" of `most_specific`.

### D-10

**The converter's report** (DEC-10; stage 3). Paths and lines at `develop` `43228c953`.
`rdf_persistence_generation/model/rp_generation.yaml` gains `ReportKind` (`:2933`)
`toolkit-link-not-generated` (not in the failing set). In `uml/services/links/link_slots.py`
(210 lines), `_end_usage` (`:111`) reads the end's holder at `:119` and returns `None` at
`:121-122` when it is not a generated element. Before that return, when the end's holder is a
drawn toolkit class (`end.holder_id in ctx.classified.drawn_toolkit`, filled at
`classes/classification.py:56`, in `_use_drawn_toolkit_class`, and at `:103`, a toolkit class
found at a link's far end), the converter adds one report line `toolkit-link-not-generated
<toolkit class>.<role> matches <slot>|none`:

- `<toolkit class>` is the name `drawn_toolkit` holds (`Comment` for a drawn `oa:Annotation`).
- `<role>` is read from `end.end_role` with `resolve_name(end.end_role, name_of(ctx,
  end.holder_id), ctx.prefixes, ctx.metamodel_prefixes, PREFIXES_FILE)`
  (`uml/models/naming.py:97`; `name_of` in `links/dependent_parts.py:15` reads the drawn class's
  name from `ctx.classified.class_names`): its `UmlName.name`, the local part for a prefixed role
  (`hasTarget` for `oa:hasTarget`). `_end_name` (`:95-99`) is not used: it returns `None` for a
  holder that is not generated (`:96-97`), which a drawn toolkit class never is. `ctx.resolve`
  (`uml/services/context.py:200`) is not used either: it records an unknown prefix as a problem,
  and this report must not change the run's exit.
- **An unknown prefix in the role** (`resolve_name` returns a `CheckProblem`): the problem is
  dropped, `<role>` is the text after the prefix, and the line reads `matches none`. No problem is
  recorded, so the exit is as before (TC-3.6-5).
- `<slot>` is the name of `ctx.toolkit.slot_by_uri(iri)` (the lookup `toolkit_slots.split_toolkit`
  uses), `iri` being the resolved name's `iri`, or `none` for an unprefixed role, an unknown
  prefix or no match. An end with no role gives no line.

`_end_usage` then returns `None` as today. Output files do not change; only the report gains
lines.

Was (the full text is in git): `_end_usage` at `:118-121`; the role "as `_end_name` gives it".

### D-11

**Leader's choices** (made without the developer; each can be reversed at the gate):

- the history route's path `history` and its page size 50, at most 200, parsed by B6's
  `page_request` (D-6; the gate's run 4, G-1, corrected "at most 500");
- the extension values as a `fields` mapping validated at once (D-9), not a command subclass
  (two consumer classes per extension) and not a generated values model (a new generator output);
- the anchor's slot names (D-1) and `rp:anchor`, `rp:anchoredProperty` in the toolkit namespace
  (no W3C term links an annotation to a specific resource other than `oa:hasTarget`);
- the history skips an activity its class refuses, as `aggregate_activities._decode` does, and
  logs it (new);
- the compact-IRI expansion at the start of `UnitOfWork.commit`, not at `_term`, so the checks before the mapper
  see the full IRI (D-5, after the gate's run 1).

## Algorithm / approach

### Worked example 1: a reviewer comments on one sentence

The toy `Book` `b1` has `description` "A tale of two shelves. Later, a third." A reviewer posts
`POST /tenants/t1/books/b1/comments` with `{"body_value": "Which third?", "anchor": {"has_source":
"<b1>", "anchored_property": "http://purl.org/dc/terms/description", "has_selector": {"type":
"TextQuoteSelector", "exact_text": "a third", "prefix_text": "Later, "}}}`. B6's gate admits
`ANNOTATE`; `Discussion.comment` runs today's checks, then D-2: no reply, source is `b1`, the
property holds a literal on `b1`, a quote that is not blank. The comment's graph holds `<c1> a
oa:Annotation; oa:hasTarget <b1>; rp:anchor _:a . _:a a oa:SpecificResource; oa:hasSource <b1>;
rp:anchoredProperty dcterms:description; oa:hasSelector _:s . _:s a oa:TextQuoteSelector; oa:exact
"a third"; oa:prefix "Later, "` (the parts' subjects as the mapper mints owned parts). `GET
…/b1/comments` returns it with its anchor. The book's description is then edited; the comment
stays, its quote unchanged.

### Worked example 2: who changed this book

`GET /tenants/t1/books/b1/history?limit=2` → the `Add` that created `b1` and the `ApproveBook`
transition (the toy's subclass of `Transition`), oldest first, each with only `b1`'s generations
and invalidations, `was_associated_with` the principals. The `PostComment` of example 1 is absent
(it generated `c1`, not `b1`).

### Worked example 3: a consumer adds a severity to comments

The consumer's schema declares `ReviewComment` (`is_a: Comment`, `class_uri: oa:Annotation`,
`rp_extends: Comment`, slot `severity` with `slot_uri: ex:severity`, range an enum, optional).
`rp-generate` passes E1 to E8, writes `ReviewComment(Comment)` in the consumer's package and one
closed shape for `oa:Annotation` with `ex:severity` allowed. `POST …/comments` with
`{"text": "…", "fields": {"severity": "major"}}` stores `ex:severity` on the comment; comments
stored before read as `ReviewComment` with no severity. `{"fields": {"body_value": "x"}}` is
refused naming `body_value`.

### Anti-patterns

- Putting the selector on the annotation, or making `oa:hasTarget` a blank node: breaks the
  thread query and the Web Annotation model (DEC-1).
- Checking a quote against today's text (DEC-3).
- Giving an extension its own class IRI: stored comments stop being `oa:Annotation` (DEC-8).
- Reading `apply_to`: `SchemaView` ignores it, so the library and the generator would disagree.
- A second CURIE parser from the schema's prefixes (DEC-5).
- Loading every activity of an aggregate and paging in memory: the query pages (D-6).

## Error matrix

| Case | Where decided | Result |
|---|---|---|
| Anchor on a reply | `_require_anchor` step 1 | 422 `InvalidBody` |
| Anchor source outside the target's graph | step 2 | 422 |
| Selector without anchored property | step 3 | 422 |
| Anchored property with no literal on the source | step 4 | 422 |
| Position start after end; blank quote | step 5 | 422 |
| Negative position; selector `type` unknown or abstract | `Anchor` model, mapper / body parse (`class-hierarchy-parts` DEC-3) | 422 |
| Anchor with source only, the target itself | accepted (a comment on the whole target, as without anchor) | 201 |
| The target removed between the read and the write | today's `Conflict` (`discussion.py` `_store`) | 409, nothing stored |
| The anchored part removed by a replace between the read and the write | not re-checked (`_require_present` checks the root only) | stored; the anchor names a part that is gone, as a quote may name text that is gone (DEC-3). Accepted |
| Anchor source a blank-node label of the target's graph | D-2 step 2 (`URIRef` only) | 422 |
| `ex:a` in an IRI slot, `ex` declared, kit mapper | D-5, at the start of `UnitOfWork.commit` | stored as the full IRI; guards and validators see the full IRI |
| `ex:b1` as a collection member through the kit | D-5 before the write guard | accepted as `b1`'s full IRI |
| `ex:b1` as a comment reference (a verb's string argument) | not expanded (D-5); `not_aggregates` | `InvalidIri` as today |
| A root `id` given as `ex:b1` | not expanded (D-5) | as today: the IRI policy decides |
| `zz:a`, `zz` undeclared; `urn:x:1`; a full IRI | `expand_id` returns the text | stored as given |
| A mapper without `expand_iri` | D-5 | today's behaviour |
| History: caller may not read | READ rule | 403 or 404 as the gate answers today |
| History: aggregate absent or removed | `_require_stored` / `NotFound` | 404 |
| History route: `limit` 0 or 201, `offset` −1, a filter or `sort` | `page_request` (D-6) | 400 `BadQuery` |
| History, library: `limit` 0 or 201, `offset` −1 | `Collaboration.history` | `InvalidBody` (422 where an HTTP surface maps it) |
| History: an activity typed with a class the schema lacks | D-6 decode | read as its nearest schema class, else `Activity` |
| History: an activity the class refuses (a generation missing its required `at_time`) | D-6 | skipped, `WARNING` logged; `history_next_offset` still set when the page was full |
| Extension rules E1 to E8 broken | `checks/extension.py` | `rp-generate` fails naming the class and rule |
| A valid extension in a project run | `project_iris._is_clash` exemption (D-7) | no clash; a third class on `oa:Annotation` still clashes |
| A drawn class left out by a stereotype holds a link | D-10 (`drawn_toolkit` only) | no new report line, as today |
| `fields` without an extension; unknown or toolkit key; bad value | D-9 | 422 naming it |
| A schema with an extension and an application class of its own typed `oa:Annotation` (not `is_a Comment`) | E8 does not apply; `_decode` refuses what the extension refuses (PD-29, as today) | the application's annotations are not comments |
| A drawn link from a toolkit class in EA | D-10 | report line, no output change, exit as before |

## Risks / Trade-offs

- **RISK-1** B6 is not merged when stage 1 starts, or its comment body differs from its design.
  Likelihood medium (B6 is LARGE, five stages); impact: task 1.3 and 3.5 have no body to widen.
  Mitigation: task 0.2 reads B6 on `develop`; 1.3 moves to stage 2 and 3.5 waits, as D-3 says;
  the library half ships regardless.
- **RISK-2** A Python writer relied on `ex:a` stored as `<ex:a>` and reads it back compact. Likelihood
  low (the HTTP write already expands); impact: a read value changes form for new writes.
  Mitigation: the release note and the user manual name it; the change is limited to the kit's
  mapper. Accepted.
- **RISK-3** Data written before stage 1 holds `<ex:a>` beside new full IRIs. Likelihood certain
  where a Python writer used CURIEs; impact: a filter on the full IRI misses old values.
  Mitigation: the user manual gives the SPARQL update per prefix (as `class-hierarchy-parts` DEC-3
  does for its data); no migration (no-go). Accepted.
- **RISK-4** A reader other than those named picks a class for an `oa:Annotation` node by its own
  rule and gets `Comment`, dropping the extension's keys. Likelihood medium; impact: a missing field
  in one answer. Mitigation: D-9 puts the rule in `most_specific`, which `class-hierarchy-parts`
  made the one rule; task 3.4 lists every caller of `most_specific` and of `get_class("Comment")`
  (`ast-grep`) and tests the referrers listing.
- **RISK-5** An aggregate with a long history. Likelihood medium (every replace is an activity);
  impact: memory and time per read. Mitigation: the query pages (D-6); a page is at most 200 (B6's `PAGE`).
- **RISK-6** The history shows every reader who changed the aggregate. Likelihood certain; impact:
  low, the graph's `dcterms:creator` and `dcterms:contributor` and the transition history show it
  today. Accepted; a per-property restriction is `fine-grained-access`'s.
- **RISK-7** B4, B5 or B10 move a named symbol (`Session.activities`, the access check in
  `Discussion`, `schema_structure`). Likelihood high (all three move code there); impact: wrong
  paths in tasks. Mitigation: task 0.2 re-reads and folds the drift into D-2, D-6, D-9.
- **RISK-8** A consumer's closed shape for `oa:Annotation` differs from the toolkit's after a
  toolkit upgrade adds a slot to `Comment`. Likelihood low; impact: the extension's shape lags until
  the consumer regenerates. Mitigation: the extension's shape is generated from the induced slots,
  so `rp-generate` after the upgrade (which the stale manifest asks for) fixes it.
- **RISK-9** `split-the-themes` moves the modules stages 2 and 3 edit: stage 3 the
  `schema_structure.py` split, `hard.py`, `READING`; stage 4b `aggregate_activities.py`,
  `discussion.py`, `collaboration.py` (D-6, D-9). Likelihood certain for stage
  3 (D-19 orders it after); medium for stage 4b, whose order against this change is not fixed.
  Impact: wrong paths in a brief. Mitigation: each stage's start re-reads the paths of its tasks
  on the `develop` of the day, as task 0.2 did, and folds the drift into the decision's text.

## Open Questions

Q-23, Q-24, Q-B12-1 to Q-B12-3 answered by the developer, each (a) ([inputs/qa.md](inputs/qa.md)).
Open since the re-read of 2026-12-09, for the owner; both answered (a) the same day, recorded in
[D-20](#d-20):

**O-1. Module size ceilings for stages 2 and 3.** Stage 2 adds to `session.py` (680, at its
ceiling) and `collaboration.py` (367, at its ceiling); stage 3 adds to `discussion.py` (462, at its
ceiling, its split an open issue), `collaboration.py` and `checks/hard.py` (678, at its ceiling).
D-17 raised such ceilings with a reason and said a split is the next change's when
`collaboration.py` grows again; `collaboration-for-clients` since raised it by 14 without a split.
- (a) Raise each ceiling by the lines the stage adds, with its reason, as D-17 did; keep the
  bodies out of the full modules where a neighbour has room (the history's decoding and sorting in
  `aggregate_activities.py`, `Collaboration.history` a checked delegate, D-6; the `fields` check in
  a new `collaboration/services/comment_fields.py`, D-9), so each face grows by its delegate only.
  The PLAN's tasks are written under (a) as the working assumption, with the (b)/(c) variant beside
  each; the owner still decides. The
  splits stay with #914 (`session.py`), the open issue (`discussion.py`) and `split-the-themes`
  stage 4b (`collaboration.py`, `discussion.py`).
- (b) Split `collaboration.py` (and `discussion.py` before stage 3) inside this change first, as
  D-17's sentence asks.
- (c) Wait for `split-the-themes` stage 4b, which splits both, before stage 2.

Recommended: (a). The splits are already planned elsewhere, by concern and with their own review;
doing them here duplicates `split-the-themes` stage 4b's design and delays stage 2, whose additions
are a few delegate lines.

**O-2. May a consumer decline the history route?** Since B6 stage 5 a consumer can decline a
route family (`declined_routes`, `route_assembly.py` `_FAMILY_SEGMENTS`); D-6 says nothing on it.
- (a) Not declinable, as `GET {member}/referrers` is not: a read of what is stored, guarded by
  `aggregate(READ)`, with no consumer-specific behaviour to replace.
- (b) Declinable as a family `history`, as `comments` and `assignees` are.

Recommended: (a). Nothing a consumer would serve differently, and (b) adds a family, its decline
test and its docs for no named need; (b) can be added later without a break.

## Delivery decisions

### D-12

**Stages 2 and 3 go to the deferred pool** (the owner, 2026-12-06, on the coordinator's
recommendation, relayed verbatim (P-0061): "move s2 to the pool, keep s1" and "yes move s3 to the
pool"). Stage 1 is the only stage delivered now; the EPIC stays open after its merge, its stage 2
(the history, D-6) and stage 3 (the declared extension, D-7 to D-10) unbuilt, their tasks, specs
and decisions kept as they are, each with the 0.2 notes above for whoever takes it up. The
appetite of what is built now is stage 1 of a MEDIUM EPIC; the review set stays MEDIUM's.
(Superseded for stages 2 and 3 by [D-19](#d-19), 2026-12-09.)

### D-13

**#762 joins stage 1** (the owner, 2026-12-06, relayed verbatim: "I agree with your
recommendations"): a comment can be committed with the aggregate it comments on, in one commit,
since stage 1 reworks the comment write. One task, 1.7, with its own tests and one scenario in the
`rp-discussion` delta. Its shape is D-14.

### D-14

**A comment joins the caller's transaction** (#762; the lead's choice, D-11's kind: the developer
may overrule it). `Discussion.comment` and `Collaboration.comment` gain the keyword
`transaction: Transaction | None = None`. Without it nothing changes. With it:

1. `transaction` is a transaction of the collaboration's own session, open, else `ValueError`
   (a programming error, never a client's); `command` given as well is a `ValueError` too: the
   activity is the transaction's own served command, under which the comment's generation is
   recorded with the caller's other writes.
2. The checks run as today and in the same order (the tenant, `ANNOTATE`, the commentable target,
   text, audience, references, `reply_to` among the stored thread, then the anchor of D-2). The
   target is either stored or **collected in that transaction** (added or replaced there, not
   removed): for a collected target, `_require_commentable` and D-2's anchor check read the
   triples the transaction collected for it, through one new read-only method of `Transaction`
   (no private field read from `collaboration/`); `_require_present` is not set for a target added
   in the same transaction (the request writes it). A target neither stored nor collected:
   `NotFound`, as today. A target the same transaction removes: `NotFound` (D-15: otherwise the
   comment commits beside the removal and escapes its cascade).
3. The comment's graph is collected with `transaction.add_graph` inside the verb's trusted block
   (`trusted(session, "comment")`), as the own transaction does; nothing is written until the
   caller's block ends, and a failure there writes neither the aggregate nor the comment.
4. **At commit the caller's guard judges the comment as any root the caller creates**
   (`require_commit`: a created root is judged as `MODIFY` on the tenant, `access/services/guard.py`
   `_ACTIONS`): the commit is the caller's, outside the verb's trusted block. A caller joining a
   comment to its own write therefore needs `ANNOTATE` on the target and the right to create in the
   tenant (`MODIFY` on it); one without it is refused `Forbidden` and nothing is
   stored. Accepted: stricter than a comment of its own, never looser; the docstring and the user
   manual say so.
5. **A unit of work reaches it** (the issue's consumer commits through `UnitOfWork`, which opens
   its transaction only inside `commit`): `UnitOfWork.commit` gains the keyword
   `also: Callable[[Transaction], Awaitable[None]] | None = None`, awaited once inside the commit's
   transaction after its roots are collected, so whatever it collects (here, comments through
   `Collaboration.comment(..., transaction=)`) commits with them, all or nothing. `also` with
   `batches=True` is a `ValueError` (batches are not atomic). The hook is generic: `persistence`
   imports nothing of `collaboration`.

Rejected: a comment write on `Session` (the audience, reference and anchor checks are
`Discussion`'s; a second path would split them); a `UnitOfWork.comment` (persistence would import
collaboration, against the layers); exempting the joined comment from `require_commit` (a new trusted root kind in the ledger, for a
need that `CREATE` already meets in the issue's case, an import that creates what it comments).

### D-15

**Lead's choices during the build** (each can be overruled by the developer):

- TC-1.1-4 reads "an abstract selector is refused **in `has_selector`**": the generated `Selector`
  is a plain model that builds on its own; `class-hierarchy-parts` DEC-1 types the slot as the
  union of the concrete selectors, so the slot is where the refusal is (task 1.1's builder).
- The four anchor classes are exported from the `rdf_persistence` facade, since the generated
  modules import them from there; the public-surface baseline gains those four names only.
- The mappings' prefixes (`ldp`, `dcat`, `spdx`, `prov`) appear as prefix declarations in the
  generated core, files and toy contexts: LinkML writes every declared prefix. No term, shape or
  Python changes, so the stage rule holds in substance and TC-1.4-5 says so (task 1.4's builder).
  The reference renders through a new `doc_mappings` slot of the generator's own `DocClass` and
  `DocSlot`; a first `make generate` after such a change fails until `rp_generation.py` is
  regenerated (a known bootstrap order, noted for the next generator change).
- TC-1.5-6's collection-guard half is proven by the order, not a kit test: the toy schema declares
  no prefix that covers a tenant's aggregate IRIs, and adding one is a schema change for one row;
  `UnitOfWork.commit` expands every dirty root before any guard runs (TC-1.5-7 shows the copy is
  what is written). The kit test covers a compact reference written through the kit's mapper.
- `_require_anchor`'s source check (task 1.2) accepts any IRI subject of the stored graph, which
  also holds the tracking statements about the aggregate's graph IRI: that IRI is no part, so
  task 1.7, which edits the same file next, refuses it (a lead finding at the diff reading).
- Task 1.7: a comment on a target the same transaction removes is refused `NotFound` (a lead
  finding at the diff reading; D-14 point 2). `Transaction` gains one public read
  (`collected_triples`) and one private check (`_require_open_of`, the session and the open block)
  that `collaboration/` calls, as it already calls `_require_present` and `_allow_state`.
- Task 1.7's builder wrote its tests after its code (no red run for TC-1.7-*; L-1's test was red
  first). The tests stand; the L1+L2 review checks that each would fail without its code.
- Task 1.3 refreshed the served `rp_discussion.ts` golden that task 1.1 had left behind.
- Builders do not use Serena in this stage: the session's Serena project is the main checkout,
  so builders read and edit with absolute paths in their worktrees (`develop/agents.adoc`
  #serena-worktree).

### D-16

**The stage 1 review floor** (2026-12-07; L1 alone, L2+L3, L4+L5 on `d6f2f7461`; no blocker).
Accepted, fixed in one pass:

- F-1 (L2 M1, L1): TC-1.7-3 asserts the comment's activity is the transaction's served command
  (`POST`), that nothing is stored before the block ends, and that the stored graph holds one
  `PostComment`; as written it passed with `transaction=` ignored.
- F-2 (L2 M2, L1): two tests on the joined path: a stored target another session removes before
  the caller's block ends is a `Conflict` and nothing is stored (the `_require_present` guard); a
  target the same transaction replaces takes the comment.
- F-3 (L2 m1): TC-1.7-5 matches each case's own message.
- F-4 (L2 m2): one negative case on a collected target: an anchor whose source is absent from the
  collected triples is refused.
- F-5 (L2 m4): the docstrings of `Discussion.comment` and `Collaboration.comment` say the commit
  judges the comment as `MODIFY` on the tenant (`guard.py` `_ACTIONS`), not `CREATE`; the user
  manual too where it says so.
- F-6 (L2 m6): `Discussion.comment`'s `Raises` names `NotFound` once.
- F-7 (L4 W1): `UnitOfWork.commit`'s docstring says that after a `Conflict` the unit of work holds
  the expanded copy, so a retry edits the root it gets back from `get`, not a reference held from
  before (D-5's replacement stands).
- F-8 (L4 S5, L1 m3): `_require_anchor` says that with a transaction it reads the triples the
  caller collected, not the caller's view.
- F-9 (L1 unexpected): the user manual says `anchored_property` takes a full IRI: compact IRIs are
  expanded only in a unit of work's commit (D-5's scope).
- F-10 (L2): task 1.7's table gains the TC-1.7-4b row (the lead).

Not accepted: a length cap on selector text (L1 m1: the library trusts its caller's size, as for a
comment's text; the route is bounded by `max_body_bytes`; an open issue); re-validating
`Mapper.expanded`'s copy (L1 m2: the kit's `expand_iri` only expands declared prefixes); public
names for `Transaction._require_open_of` and `_require_present` (L4 W2, L3-a: D-15's precedent; an
open issue); the flag argument, the graph built twice and the type-checker guard (L4 S3, S4, S6:
refactors outside the stage's scope); a comment draft value object and a shared mapping-kinds
constant (L5: at the next change that needs them); a refused commit in the feature's failure
scenario (L2 m3: all-or-nothing is proven); the doubled TC-1.7-9 (L2 m5: each tests its layer);
TC-1.7-4's strength (L1: the `NotFound` is today's behaviour, unchanged by 1.7).

### D-17

**The full gate's findings after the rebase** (2026-12-07, `make check-all` on `develop`
`b613ccd0f`: 5 failed of 12 309; the lead's choices, the developer may overrule them). None comes
from the rebase; the session-ending run of the build had not reached them.

- The reviewed shape snapshot gains the four anchor classes and `Comment.anchor`,
  `CommentRequest.anchor` (D-1): `make refresh-snapshot`, its diff read against D-1.
- The recorded faces gain what D-5 and D-14 add on purpose: `Transaction.collected_triples` and
  `removes`, `UnitOfWork.commit(also=)`, `Mapper.expanded` and `Mapper(expand_iri=)`.
- The size guard: `collaboration/services/collaboration.py` grows 337 → 353 (the `anchor=` and
  `transaction=` keywords and their documentation, D-2, D-14) and `persistence/services/
  transaction.py` 297 → 320 (D-14's two reads and one check): both get a ceiling with its reason,
  as `session.py` and `access.py` did. A split by concern of one class for 20 lines of
  delegation costs more than it reads; a split is the next change's when either grows again.
  The guard then named two more (the first run's list was cut): `persistence/services/mapper.py`
  444 → 490 (`expanded` and `expand_iri`, D-5) and `collaboration/services/discussion.py`
  304 → 444 (the anchor checks, D-2, about 55 lines; the joined transaction, D-14, about 40;
  their documentation). Both get a ceiling with its reason. Moving the anchor checks and the
  joined-transaction helpers out would still leave `discussion.py` above 340, so reaching 300 is
  a restructuring of `Discussion`, outside this stage: an open issue in `tasks.md`.

### D-18

**The owner's answers on the stage 1 open points** (2026-12-07, "I accept your
recommendations"): TC-1.5-6 needs no toy prefix (D-15 stands); the size ceilings of D-17 stand,
and `discussion.py` is split later (the open issue); a full check of `howto/store-and-read.adoc`
is a follow-up outside this stage (an open issue). The next release carries an upgrade note for
RISK-2 and RISK-3 in `reference/upgrade-notes.adoc` (the owner: "fine", to the lead's
recommendation), with the SPARQL `UPDATE` that rewrites values stored as `<ex:a>`.

### D-19

**Stages 2 and 3 back from the deferred pool, and their order** (the owner, 2026-12-09, relayed
by the lead in the re-check brief of that day; not the owner's words verbatim). D-12 stands as the
record of 2026-12-06; for stages 2 and 3 this decision supersedes it.

- **Stage 2** (the history, D-6) is back on the owner's priority. Every wait it had is merged
  (`tasks.md` § 2, "Waits").
- **Stage 3** (the declared extension, D-7 to D-10) is back on the owner's priority and runs
  **after `split-the-themes` stage 3**, which itself starts only once the refactor issues #914,
  #920, #921, #922, #923 and #924 are closed by their PRs (all six issues open on 2026-12-09, no PR
  yet). Of the modules `split-the-themes` stage 3 moves (its D-4, tasks 3.3, 3.4),
  stage 3 here touches `schema/services/schema_structure.py` (split into `schema_annotations.py`,
  `schema_slots.py`, `schema_roots.py`, `schema_families.py` and a face; `extension_of` goes into
  `schema_families.py`, D-9), `rdf_persistence_generation/checks/hard.py` (its
  `AGGREGATE_ROOT` import), `rdf_persistence_generation/library_interface.py` (`READING` gains
  the parts) and `specificity.py`'s import of `family`. It moves no LinkML schema file: the YAML
  files stage 3 edits (`rp_core.yaml`, `rp_discussion.yaml`, `rp_api_entrypoints.yaml`,
  `rp_generation.yaml`) stay where they are. Stage 3 does not touch `iris.py`, `schema.py`,
  `vocabulary.py`, `sparql.py` or `access.py`, which that stage also splits; stage 2's
  `READ_HISTORY` uses `fill`, `term` and `term_list`, which stay on the `sparql.py` face.
- The stages keep their order: stage 2, then stage 3. Neither waits for the other in code (they
  share `collaboration.py` and `rp_api_entrypoints.yaml`, so the second rebases).
- The appetite and the review set stay MEDIUM's (D-12).

### D-20

**O-1 and O-2 answered, each (a)** (the owner, 2026-12-09, about 20:30, relayed by the
coordinator).

- **O-1 (a):** each module size ceiling stages 2 and 3 meet (`session.py`, `collaboration.py`,
  `discussion.py`, `checks/hard.py`) is raised by the lines the stage adds, with its reason, as
  D-17 did; new code goes into neighbouring files where one has room (the history's body in
  `aggregate_activities.py`, D-6; the `fields` check in a new
  `collaboration/services/comment_fields.py`, D-9). The "(a)" branches of D-6, D-9 and tasks 2.2
  and 3.4 are now the plan; their "(b) or (c)" branches are dropped. The splits stay with #914,
  the open `discussion.py` issue and `split-the-themes` stage 4b.
- **O-2 (a):** the history route cannot be switched off: it is not a family in
  `declined_routes`, like `GET {member}/referrers`. Task 2.3 adds no decline test and no docs for
  declining it.

### D-21

**The history's body, as built** (stage 2, 2026-12-21; the review of PR 1132, F3). D-6 names
`aggregate_activities.py` as an existing file; on `develop` its code had moved to
`provenance/services/activity_reads.py`. Stage 2 therefore created
`collaboration/services/aggregate_activities.py` (`activity_decoder` and `aggregate_history`),
made `_about` public as `about` in `activity_reads.py`, and listed the new module in the
`collaboration-layers` contract of `.importlinter`. `aggregate_history(graphs, iri, decode)`
returns the sorted list, not a `History`: ruff PLR0913 forbids the eight arguments the `History`
needed, so `Collaboration.history` builds the `History` (the page's `history_next_offset` included).
The skipped-activity `WARNING` carries its IRIs in `extra`, as the package's log style demands.
