<!-- PLAN (design half) of generic-write-contract. PLAN = this file + tasks.md.
     Read against develop at 77480736 (after generic-api-collection-routes and release 0.20.0). -->

# Design: generic-write-contract

> Derives from: EPIC `generic-write-contract` (proposal.md), DEC-1 to DEC-10; issues #538, #528.
> Every DEC and PD here is **status: proposed — owner to confirm** (planner, 2026-11-29, owner
> away); tasks.md carries one todo per decision to confirm.

## Context

Facts that shape this PLAN (file and symbol named so a builder can check each):

- **F-1** `Documents._typed` (`api/services/documents.py`) reads the keys `type` and `@type`
  (`TYPE_KEYS`) through `_type_of`, which takes the name (camel case) or the full IRI of the
  route's class or one of its descendants (`view.class_descendants`); any other value is
  `InvalidBody("a {class} cannot be typed {value!r}")`. Parts are typed the same way
  (`_typed_parts`). An `id` naming the root on a replace is accepted.
- **F-2** A JSON read is framed and compacted with the served context (`Documents.frame`,
  `render`), which holds a term per class (toy `tests/fixtures/library/domain/generated/context.jsonld`
  `"Book": {"@id": "bibo:Book"}`; the consumer's has one too). pyld compaction with it answers
  `"type": "Book"` and, for the tenant root `Library` (`class_uri: schema:Library`), `"type":
  "Library"` (probe, 2026-11-29). So F-1 takes a read's `type`: `tests/unit/api/test_dependent_routes.py`
  `Audits.replace` and `tests/unit/api/test_open_event_stream.py` already PUT a GET body and get 200.
  No test covers every class, the parts, the tenant root or the batch.
- **F-3** Every generated class extends `RpModel` (`core/domain/base.py`, imported as
  `ConfiguredBaseModel`), `extra="forbid"`; no generated class has a `type` field (toy
  `domain/generated/books.py` `Author`), so `Author.model_validate(read)` raises on `type`. The
  `Problem` class has a slot aliased `type` (`problem_type`). Tests: `tests/unit/core/test_rp_model.py`.
- **F-4** The OpenAPI component of each class lists `type` as a writable string
  (`rdf_persistence_generation/components.py` `TYPE_PROPERTY`, `TYPE_SCHEMA`, `kept.setdefault`);
  `id` is `readOnly`. The served TypeScript interfaces have no `type` and carry bookkeeping slots
  the OpenAPI hides (`tests/fixtures/library/golden/served_typescript/books.ts` `Author`).
- **F-5** A batch operation's body is `json.dumps(operation.body)` (`router.py` `TenantApi._plan`),
  parsed by `Aggregates._plan` → `_triples` → `Documents.parse`, as a single route's body.
- **F-6** `Aggregates.create` mints the IRI, then `_triples` (parse, then `Documents.validate`,
  the SHACL shapes), then opens `tenant_session(tenant, principal, may_read=…)` and `add_graph`.
  `replace` runs `_triples`, `vet_root` for the tenant root, then in a session `get_graph`,
  `_require_class`, `_require_own_parts`, `internal_values`, `replace_graph`. `write_all` plans
  every write (`_plan`: mint, `_triples`) before it opens its session and transaction. So the
  shapes refuse a body missing a required slot (422) before any session or guard.
- **F-7** Aggregate validators: `install_service`/`ServiceKit` `aggregate_validators`;
  `AggregateValidators(view, mapping, folder)` checks keys with `_checked_roots` (own root classes or
  their parents; `{"Library": …}` is accepted, `tests/unit/api/test_aggregate_validators_api.py`
  line 241); `_chain`, `_gather`, `_select` pick a class's rules, most general first. They run in
  `WriteGuards.prepare` (`write_guards.py`) on the decoded new model, after the shapes.
  `run_aggregate_validators` passes `InvalidBody`, `ValidationError`, `StoreUnavailable`,
  `DatabaseGone`, `Conflict`, `RuleRefusal` and turns anything else into `RuntimeError` naming the
  rule, and a non-`None` result into `TypeError`. `_Reader(session, context, names, decode,
  model_class)` is the `AggregateReader`; `GuardContext` (`persistence/services/session.py`) gives
  it `collected`, `rely_on`, `removed`, `read_cache`.
- **F-8** `WriteGuards._decode` is `mapper.from_graph(models.named(name), iri, graph, tracked_in)`;
  `ServiceKit.__init__` (`api/entrypoints/kit.py`) builds the mapper and models (line 266), the
  guards (line 280) and `Aggregates(self.documents, self.tenancy, self.iris)` (line 298).
- **F-9** `add_aggregate_routes` (`router.py`) adds POST, PUT and DELETE for every class that is
  not `is_service_written(view, cls, stored_file=stored_file_class(view))`
  (`schema/services/schema_structure.py`); a consumer route on the same path is shadowed.
- **F-10** `DocumentApi._body` takes `(JSON, JSON_LD)` through `request_media_type`
  (`negotiation.py`), which raises `UnsupportedMediaType` (415). `AggregateOpenApi.create`/`replace`
  (`openapi.py`) build their bodies with `_body(schema, documents=True)` (JSON and JSON-LD);
  `_BODY` lists 413, 415, 422.
- **F-11** `Documents._slots[class]` maps JSON names to induced slots; `is_internal(slot)`
  (`schema_structure.py`) marks the slots a body may not set; `_document` checks a JSON object and
  `_bound`s it.
- **F-12** Toy (`tests/fixtures/library/books.yaml`): `Book` (`books`, `bibo:Book`, `Described` so
  `label` required, `written_by` → `Author`, parts `chapters` with `notes`), `Author` (`authors`),
  `Shelf`, `BookCollection`, `Magazine`/`Pamphlet` `is_a: LendingItem`; tenant root `Library`
  (`schema:Library`). `ToyService(aggregate_validators=…)` in `tests/toy_service.py`.
- **F-13** Consumer (read-only): its web adapters strip `type` before a replace
  (`collections.ts` lines 28-29, and `fragments.ts` from v2-05 task 4.2); v2-06 task 2.5 writes its
  own POST/PUT on another path, deriving a required `label` from two referenced aggregates.

## Goals / Non-Goals

**Goals**
- G-1 (#538): a read body goes back unchanged through the generic replace and a batch `PUT`, for
  every client-written class and the tenant root, stated and tested.
- G-2 (#538): a read body validates as its own generated class.
- G-3 (#528): a consumer derives slots on the generic create and replace and the batch, before the
  shapes and the validators.
- G-4: the OpenAPI document says which bodies a transformed class takes.

**Non-Goals**: the EPIC's no-gos.

**How the work succeeds, fails and is checked (R-0003)**
- Succeeds when: every scenario of the spec delta passes on the fakes (unit and feature tiers);
  the transformer's create passes on Fuseki; every existing test passes unchanged (no class of the
  toy registers a transformer, so no write changes); the served OpenAPI and TypeScript goldens do
  not change; `public-surface.json` changes only by `WriteTransformer`.
- Fails when: a body a read gave is refused by the replace, the batch or its generated class; a
  generated class accepts a `type` naming another class; a transformer's slot is not stored, or a
  write runs the shapes before it; a transformer reads an aggregate the writer may not read; a
  JSON-LD write of a transformed class stores anything; a class without a transformer behaves
  differently.
- Checked by: the tests named in tasks.md, `make check-all`, `make test-containers` (stage 2),
  `openspec validate generic-write-contract --strict`.

## Decisions

### Stage 1 (#538)

- **PD-1 The round trip, class by class (DEC-2).** A test module enumerates the client-written
  classes from the kit: `[(rp_path, cls) for rp_path, cls in kit.documents.aggregates.items() if
  not is_service_written(kit.view, cls, stored_file=stored_file_class(kit.view))]`, and fails if a
  listed class has no body builder (so a class added to the toy is covered or named). Per class: one
  aggregate created from its toy builder (`tests/toy.py`; `Book` with a chapter and a note, so
  parts carry `type`), `read = GET` (JSON), then `PUT` with `content=read.content` and `If-Match:
  read.headers["etag"]` → 200; a second `GET` describes the same triples as the first (graphs
  compared). Also the tenant root (`GET`/`PUT /libraries/{t}`), and the same body as the only
  operation of a batch (`{"method": "PUT", "rp_path", "id", "if_match", "body": read.json()}`) →
  200. Expected green (F-1, F-2). A class found red is fixed in `Documents._type_of`, by reading a
  value the context expands (`self.expand_iri(value)`) as its full IRI, as listing filters do
  (rp-service-api "A listing filter reads a compact IRI as a body does"); the lead records it as a
  delivery decision.
- **PD-2 `RpModel` takes a read body (DEC-3).** In `core/domain/base.py`, a
  `@model_validator(mode="before")` classmethod `_read_type(cls, data)`: when `data` is a `dict`
  holding the key `type`, and no field of `cls` is named or aliased `type`
  (`cls.model_fields`, each `alias`), then: `data["type"] == cls.__name__` → answer a copy of
  `data` without `type` (the caller's dict is not changed); any other value →
  `ValueError(f"a {cls.__name__} cannot be typed {data['type']!r}")` (pydantic answers a
  `ValidationError`). Anything else passes as it is. Parts are generated classes too, so a part's
  `type` is checked by its own class. `extra="forbid"` stays; `model_dump` gives no `type`.
- **PD-3 Docs, stage 1** (under `docs/modules/ROOT/pages/`). `reference/http-api.adoc` `== Bodies`:
  a paragraph *A read goes back as it is*: a replace (single or in a batch) takes the JSON a read
  answered, `id` and `type` included; `type` names the class or a subclass; send it unchanged.
  `user-manual/generated-classes.adoc` `[#use-the-classes]`: a read body validates as its class
  (`Book.model_validate(response.json())`), its `type` checked and dropped; a `type` naming another
  class is refused. No new page.

### Stage 2 (#528)

- **PD-4 The registry (DEC-5, DEC-8, DEC-9)**, in `collaboration/services/aggregate_validators.py`
  beside the two registries there (it reuses their private helpers; no import-linter change):
  - `WriteTransformer = Callable[[BaseModel | None, dict[str, Any], Principal, AggregateReader],
    Mapping[str, Any] | None | Awaitable[Mapping[str, Any] | None]]`.
  - `class WriteTransformers(view, mapping, folder, *, decode: Decode, written: Iterable[str],
    tenant_root: str)`: keys checked by `_checked_roots(view, mapping, folder, kind="write
    transformer")`; then a key equal to `tenant_root` → `ValueError(f"{key}: the tenant root is
    not written through the generic aggregate routes")`; a key that no name of `written` (the
    client-written served classes) is or derives from (`view.class_ancestors`) →
    `ValueError(f"{key}: no class written through the generic routes is or derives from it")`.
    `applies_to(cls_name) -> bool`: a key is among the class's ancestors or descendants.
    `select(cls_name) -> tuple[WriteTransformer, ...]`: `_gather(_chain(view, name), mapping)`, most
    general first, empty when none. `reader(session) -> AggregateReader`: `_Reader(session,
    GuardContext(collected={}, rely_on=_ignore), names, decode, model_class)` (DEC-6: nothing is
    relied on). `decode_stored(iri, stored: Stored) -> BaseModel`: the stored root as its class,
    `RuntimeError` when it does not decode (as `WriteGuards._decoded_stored`).
  - `async def run_write_transformers(rules, old, body, principal, reader, *, fields:
    frozenset[str]) -> dict[str, Any]`: for each rule, `result = rule(old copy, deepcopy(body),
    principal, reader)`, awaited if awaitable; the errors `run_aggregate_validators` passes pass
    (F-7); any other exception → `RuntimeError(f"write transformer {name} raised …")` chained;
    `None` → next rule; not a `Mapping` → `TypeError(f"write transformer {name} returns a mapping
    or None, not {result!r}")`; a key not in `fields` → `RuntimeError(f"write transformer {name}
    sets {key!r}, which is not a field a client writes")`; else `body.update(result)`. Answers the
    body.
- **PD-5 `Documents` (F-11).** `plain_body(data: bytes) -> dict`: the JSON-object check and `_bound`
  of `_document`, for a plain JSON body (`_document` calls it). `body_class(body, cls) ->
  ClassDefinition`: the class the body's `type` names, read as `_type_of` reads it (so a wrong
  `type` is the same 422), else `cls`. `field_names(cls) -> frozenset[str]`: the JSON names in
  `_slots[cls.name]` whose slot is not `is_internal`.
- **PD-6 Wiring (F-8).** `ServiceKit(…, write_transformers: Mapping[str, Sequence[WriteTransformer]]
  = {})` builds `WriteTransformers(view, write_transformers, schema.parent, decode=<as
  WriteGuards._decode>, written=<names of the client-written served classes>,
  tenant_root=self.documents.tenant_root.name)` and passes it as `Aggregates(…, transformers=…)`;
  `install_service` takes and passes the keyword and documents it (docstring paragraph after
  `aggregate_validators`, and `ValueError` in *Raises*). `ToyService` (`tests/toy_service.py`) takes
  it. `rdf_persistence/__init__.py` exports `WriteTransformer` beside `AggregateValidator`.
- **PD-7 `Aggregates` (DEC-5, DEC-6, DEC-7).** `Aggregates(documents, tenancy, iris, *,
  transformers: WriteTransformers | None = None)`; `transforms(cls) -> bool` is `transformers is not
  None and transformers.applies_to(cls.name)`. A private `_transformed(tenant, principal, cls, iri,
  data, media_type, *, creating, may_read) -> bytes`:
  1. not `self.transforms(cls)` → `data` (nothing read, nothing changed).
  2. `media_type != JSON` → `UnsupportedMediaType(f"a {cls.name} is written as application/json")`.
  3. `body = documents.plain_body(data)`; `named = documents.body_class(body, cls)`;
     `rules = transformers.select(named.name)`; none → `data`.
  4. `async with tenancy.tenant_session(tenant, principal, may_read=may_read) as session:` `old =
     None` when `creating`, else `stored = await session.get_graph(iri)`, `self._require_class(stored,
     iri, cls)`, `old = transformers.decode_stored(iri, stored)`; `body = await
     run_write_transformers(rules, old, body, principal, transformers.reader(session),
     fields=documents.field_names(named) - {"id", "type"})`.
  5. Answer `json.dumps(body).encode()`.
  `create` calls it after minting the IRI and before `_triples`; `replace` before `_triples`;
  `write_all`'s `_plan(tenant, write)` becomes `_plan(tenant, principal, write, may_read)` and calls
  it for a `POST` or `PUT` before `_triples`. Everything after is unchanged, so the shapes, the
  write guards and the aggregate validators judge the derived body.
- **PD-8 Router and OpenAPI (DEC-7, F-10).** `DocumentApi._body` takes `(JSON,)` when
  `kit.aggregates.transforms(self._cls)`, else `(JSON, JSON_LD)`. `AggregateOpenApi(…, json_only:
  bool = False)`; `create()` and `replace()` build their bodies with `_body(schema,
  documents=not self._json_only)`; `add_aggregate_routes` passes `json_only=kit.aggregates.
  transforms(cls)`. Answers keep every representation.
- **PD-9 Docs, stage 2** (under `docs/modules/ROOT/pages/`). `user-manual/access.adoc`: a new
  `[#derive-slots]` `== Derive slots on the generic writes`, before `== Refuse the delete of an
  aggregate`: the keyword, the call, a worked example (PD-10), when it runs and when it does not,
  the snapshot (DEC-6), JSON only (DEC-7), errors (DEC-8), start-up checks (DEC-9).
  `user-manual/serve.adoc` `== What install_service does`: one sentence and an xref.
  `reference/http-api.adoc` `== Bodies`: a transformed class takes plain JSON only.
  `questions.adoc`: "How do I fill a slot the client does not send?" → `access.adoc#derive-slots`.

## Algorithm / approach

Worked examples on the toy schema, tenant `t`; Ada may do everything, Bob is as stated.

**Round trip (stage 1).** Book `b1` with chapter `c1` and note `n1`.
- `GET /libraries/t/books/b1` → `{"id": "…/b1", "type": "Book", "label": "Dune", "chapters":
  [{"id": "…/c1", "type": "Chapter", …}], …}`, `ETag: "v1"`. `PUT` of those bytes with `If-Match:
  "v1"` → 200, `ETag: "v2"`, the same triples. As a batch `PUT` operation → 200.
- `GET /libraries/t` (the root) → `"type": "Library"`; `PUT` back → 200.
- `Book.model_validate(read)` → a `Book` (no `type`); `Author.model_validate(read)` →
  `ValidationError` "a Author cannot be typed 'Book'"; `Book.model_validate({**read, "type":
  "Magazine"})` → `ValidationError`.

**Transformer (stage 2).** A transformer registered for `Book` derives `label` from the author:
```python
async def label_from_author(old, body, principal, reader):
    author = await reader.aggregate(body["written_by"]) if body.get("written_by") else None
    return {"label": f"{body['isbn']} by {author.label}"} if author else None
```
- `POST /libraries/t/books` `{"isbn": "0441013597", "written_by": "…/a1", …}` (no `label`), `a1`
  labelled "Frank Herbert" → 201, `label` "0441013597 by Frank Herbert". Without the transformer
  the same body is 422 (the shapes: `label` required).
- The client sends `"label": "x"` → stored label is the derived one (the transformer overwrites).
- `PUT` of `b1` → the transformer gets `old` (the stored `Book`) and the body; the label is
  derived again.
- Bob may not read `a1` → `reader.aggregate` answers `None` → nothing derived → 422 (no label).
- A batch creating two books → each derived; neither sees the other (DEC-6).
- `Content-Type: application/ld+json` on `POST …/books` → 415, nothing stored.
- A transformer returning `{"nope": 1}` → 500 `internal-error` naming it and `nope`; nothing stored.
- A transformer raising `InvalidBody("no author")` → 422 "no author".
- `write_transformers={"Library": [...]}` or `{"Scan": [...]}` (service-written) → start-up
  `ValueError` naming the key.

**Idempotency.** Unchanged: a transformer runs on each attempt; a retried replace after success is
409 (stale version), so it derives nothing twice.

### Anti-patterns
| Don't | Do instead | Why |
|---|---|---|
| Strip `type` in a client | send the read back; validate it as its own class | the contract takes it (DEC-2, DEC-3) |
| Accept any `type` in `RpModel` | only the class's own name | a body validated as the wrong class keeps no wrong class |
| Run transformers after `_triples` | before the parse, on the JSON body | the shapes refuse a missing derived slot (F-6) |
| Let a transformer return the whole body | return only derived slots | it cannot drop what the client sent |
| Build a second reader | `_Reader` with an own `GuardContext` | one visibility rule with the validators |
| Open a session for a class without a transformer | `transforms(cls)` first | no cost, no change (G-4 of the validators) |
| Edit a generated file or golden by hand | `make generate`, `make refresh-*` (lead) | AGENTS.md principle 2 |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A read body's `type` names the class or a subclass | `_type_of` | accepted (as today) |
| A body's `type` names an unrelated class | `_type_of` | 422 `invalid-body` (as today) |
| A class whose read `type` the parse refuses | PD-1 test red | fixed in `_type_of` via `expand_iri`; delivery decision |
| `Model.model_validate(read)` of its own class | `RpModel._read_type` | the model, `type` dropped |
| `type` naming another class in `model_validate` | `RpModel._read_type` | `ValidationError` |
| A class with its own `type` field (`Problem`) | `_read_type` skips it | as today |
| Transformer key: not a root or parent, tenant root, no client-written class | `WriteTransformers` | start-up `ValueError` naming it |
| A rule that is not callable | `_check_callable` | start-up `TypeError` naming the key |
| JSON-LD body to a transformed class | `DocumentApi._body`; `_transformed` step 2 | 415, nothing read or stored |
| Body not a JSON object / too many nodes | `plain_body` | 422 / 413, as today |
| Replace of a missing aggregate or another class | `_transformed` step 4 | 404 before the body is parsed |
| Transformer raises `InvalidBody` / `ValidationError` | `run_write_transformers` | 422 with its message |
| Transformer raises `RuleRefusal` | passes | the consumer's problem, as built |
| Transformer raises `Conflict`, store errors | pass | 409 / 503 / 404 as today |
| Transformer raises anything else | `run_write_transformers` | 500 `internal-error` naming it |
| Result neither `None` nor a mapping | `run_write_transformers` | 500 naming it |
| A key that is unknown, `internal`, `id` or `type` | `fields` check | 500 naming the transformer and key |
| A derived value the shapes refuse | `_triples` | 422, nothing stored |
| A validator refuses the derived body | write guards | 422 / the rule's problem, as today |
| The reader asked for an aggregate the writer may not read | `_Reader._visible` | `None`, as for a validator |
| A referenced aggregate changes after the transformer read it | not detected | the derived value is a snapshot (DEC-6, RISK-2) |
| A batch operation of a transformed class | `_plan` | derived; refusal carries `Operation-Index` (the index is set before `_plan`) |
| A stored root that does not decode as its class | `decode_stored` | 500, as for a validator |

## Risks / Trade-offs

General risk questions (R-0002): what outside this work could change, who is hurt and how badly,
what we do, what we accept. Options derived from F-1 to F-13.

- **RISK-1 A transformer leaks what the writer may not read** (outside: a consumer's rule copies a
  referenced value into the body; who: readers of the written aggregate; likelihood low, impact
  high). Do: the reader is the validators' reader over a session with the writer's `may_read`
  (PD-7 step 4); a test where Bob's read is hidden (task 2.4). Accept: what a transformer does with
  what it may read is the consumer's.
- **RISK-2 A derived value goes stale** (outside: the referenced aggregate changes after the write
  or between the read and the commit; who: users seeing an old label; likely over time, impact
  low). Accept (DEC-6); the how-to says the value is derived at write time, and the consumer
  re-saves when it matters.
- **RISK-3 A consumer bug answers 500** (outside: the consumer's transformer code; who: every client
  of that class; medium, medium). Do: the message names the transformer and the key; `FakeAggregateReader`
  lets the consumer unit-test it (docs). Accept: a 500 instead of a 422 for its own bugs (DEC-8).
- **RISK-4 `RpModel` breaks a caller that passes `type`** (outside: a consumer or our code building a
  model from a dict with a `type` key; who: that caller; low, medium). Today such a dict is refused
  (`extra="forbid"`), so only bodies that were refused change; a `type` naming another class stays
  refused. Do: the full suite at stage 1.
- **RISK-5 A subclass under its parent's path changes class on a replace without `type`** (outside:
  a consumer serving subclasses under one path; who: that consumer's data; low, medium). Not
  introduced here and no toy class is served so; owner todo in tasks.md.
- **RISK-6 The consumer's need changes before stage 2** (outside: v2-06's own delivery; low, low).
  Stage 2 is its own PR; the consumer keeps its routes until it adopts the release.
- **RISK-7 Overlap with open changes** (outside: `fine-grained-access`, `second-store`,
  `graphql-read-api`, `ldes-view` may edit `aggregates.py`, `router.py`, `kit.py`; likely, low).
  Whoever merges second rebases; generated files and goldens are regenerated, never hand-merged.
- **RISK-8 The surface snapshot changes** (certain, none if deliberate). Stage 2:
  `public-surface.json` by `WriteTransformer`; the lead runs `make refresh-surface` and reads the
  diff; the served goldens must not change (the toy registers no transformer).

## Test design

One test per spec scenario and per error-matrix row, tier by folder; bodies through the toy
builders (`tests/toy.py`), never hand dicts where a builder exists; RDF compared as graphs; a
positive and a negative case per guard; no real sleeps.

| Scenario or row | Test | Tier |
|---|---|---|
| Round trip per client-written class, the tenant root, a batch `PUT`, parts | `tests/unit/api/test_read_body_round_trip.py` | unit |
| `RpModel` own type, another type, a `type` field class, no `type`, input untouched | `tests/unit/core/test_rp_model.py` | unit |
| Feature file of stage 1 | `tests/feature/test_read_body_round_trip.py` | feature |
| Registry: keys, select order, `run_write_transformers` result and error table | `tests/unit/collaboration/test_write_transformers.py` | unit |
| `plain_body`, `body_class`, `field_names` | `tests/unit/api/test_documents.py` | unit |
| Start-up refusals through `ToyService` | `tests/unit/api/test_write_transformers_route.py` | unit |
| Every transformer scenario of the spec over HTTP, the batch, 415, hidden reader | `tests/unit/api/test_write_transformers_route.py` | unit |
| `write_all` derives per operation | `tests/unit/api/test_write_all.py` | unit |
| OpenAPI: JSON-only bodies for a transformed class; both for others | `tests/unit/api/test_openapi.py` | unit |
| A derived create on Fuseki | `tests/integration/api/test_router.py` | integration |
| Feature file of stage 2 | `tests/feature/test_write_transformers.py` | feature |

**Tests moved or rewritten:** none. Every existing test of `Aggregates`, the router, the batch, the
validators and `RpModel` stays where it is and runs in its lane, proving nothing changes without a
transformer.

## Open Questions

None blocking: every question has a recommended answer recorded as a DEC with `status: proposed —
owner to confirm` (`inputs/qa.md`); tasks.md *Open decisions* carries one todo per DEC.
