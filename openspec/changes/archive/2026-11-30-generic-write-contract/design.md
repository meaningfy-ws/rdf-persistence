<!-- PLAN (design half) of generic-write-contract. PLAN = this file + tasks.md.
     Read against develop at 77480736 (after generic-api-collection-routes and release 0.20.0). -->

# Design: generic-write-contract

> Derives from: EPIC `generic-write-contract` (proposal.md), DEC-1 to DEC-11; issues #538, #528.
> DEC-11 (JSON-LD batch operation bodies) was decided by the owner on 2026-11-30; PD-10, PD-11.
> Every DEC and PD here was proposed by the planner and accepted by the owner on 2026-11-29; DEC-7
> with the owner's change (a JSON-LD body is framed, not refused), which PD-5, PD-7 and PD-8 apply.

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
  `_bound`s it. `Documents.parse` refuses strays and settles part IRIs (`_settled`, which mints the
  parts that have none); `render` for JSON is `frame`, `@context` dropped, then
  `_without_languages`, which keeps value objects only in language-string slots, the form the
  JSON parse takes back (`_plain_language_strings`).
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
- G-4: a transformed class takes JSON and JSON-LD bodies, as every class does; its transformer
  always sees plain JSON.

**Non-Goals**: the EPIC's no-gos.

**How the work succeeds, fails and is checked (R-0003)**
- Succeeds when: every scenario of the spec delta passes on the fakes (unit and feature tiers);
  the transformer's create passes on Fuseki; every existing test passes unchanged (no class of the
  toy registers a transformer, so no write changes); the served OpenAPI and TypeScript goldens do
  not change; `public-surface.json` changes only by `WriteTransformer`.
- Fails when: a body a read gave is refused by the replace, the batch or its generated class; a
  generated class accepts a `type` naming another class; a transformer's slot is not stored, or a
  write runs the shapes before it; a transformer reads an aggregate the writer may not read; a
  JSON-LD write of a transformed class stores other triples than the same write in JSON, or a
  JSON-LD body the parse refuses reaches the transformer; a class without a transformer behaves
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
  of `_document`, for a plain JSON body (`_document` calls it). `async framed_body(data: bytes, cls,
  iri, *, creating: bool, tenant: str) -> dict` (DEC-7): the plain JSON body a JSON-LD body stands
  for. (1) `graph, _ = await self.parse(data, JSON_LD, cls, iri, creating=creating,
  tenant=tenant)`, so a JSON-LD body is refused exactly as today (not JSON, remote context, strays,
  wrong `type`, internal slot: 422); (2) `framed = self.frame(graph, cls)`, `@context` dropped,
  `self._without_languages(framed, cls.name)`, as `render` does for JSON; (3) remove every `id` the
  parse minted (each part IRI `_settled` minted, and on a create the root's, since the root IRI is
  minted for the route), so the plain JSON parse that follows mints them again and a create does not
  "name its parts". `_settled` reports the IRIs it minted through a private helper both use; no
  public signature changes. `body_class(body, cls) ->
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
  data, media_type, *, creating, may_read) -> tuple[bytes, str]` (the body and its media type):
  1. not `self.transforms(cls)` → `(data, media_type)` (nothing read, nothing changed).
  2. `body = documents.plain_body(data)` for JSON, `await documents.framed_body(data, cls, iri,
     creating=creating, tenant=tenant)` for JSON-LD (DEC-7); `named = documents.body_class(body,
     cls)`; `rules = transformers.select(named.name)`; none → `(data, media_type)` (the body as sent,
     unframed).
  4. `async with tenancy.tenant_session(tenant, principal, may_read=may_read) as session:` `old =
     None` when `creating`, else `stored = await session.get_graph(iri)`, `self._require_class(stored,
     iri, cls)`, `old = transformers.decode_stored(iri, stored)`; `body = await
     run_write_transformers(rules, old, body, principal, transformers.reader(session),
     fields=documents.field_names(named) - {"id", "type"})`.
  5. Answer `(json.dumps(body).encode(), JSON)`: whatever came in, the derived body is plain JSON.
  `create` calls it after minting the IRI and before `_triples`, and passes the answered body and
  media type to `_triples`; `replace` the same;
  `write_all`'s `_plan(tenant, write)` becomes `_plan(tenant, principal, write, may_read)` and calls
  it for a `POST` or `PUT` before `_triples`. Everything after is unchanged, so the shapes, the
  write guards and the aggregate validators judge the derived body.
- **PD-8 Router and OpenAPI unchanged (DEC-7, F-10).** `DocumentApi._body` keeps `(JSON, JSON_LD)`
  for every class and `AggregateOpenApi` keeps both media types in the create and replace bodies; a
  test proves both still hold for a transformed class. The batch's JSON-LD bodies are PD-10, PD-11.
- **PD-9 Docs, stage 2** (under `docs/modules/ROOT/pages/`). `user-manual/access.adoc`: a new
  `[#derive-slots]` `== Derive slots on the generic writes`, before `== Refuse the delete of an
  aggregate`: the keyword, the call, a worked example (PD-10), when it runs and when it does not,
  the snapshot (DEC-6), a JSON-LD body framed to the plain JSON the transformer sees (DEC-7),
  errors (DEC-8), start-up checks (DEC-9).
  `user-manual/serve.adoc` `== What install_service does`: one sentence and an xref;
  `[#transactions]`: an operation's `content_type` (DEC-11). `reference/http-api.adoc` `== Bodies`,
  the `WriteBatch` row: `content_type` and a JSON-LD example operation.
- **PD-10 Models (DEC-11).** The lead edits, then runs `make generate` in its own worktree (both
  files are model sources):
  - `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`: enum `BodyMediaType` with
    `JSON` (`text: application/json`, meaning `rp:BodyMediaTypeJson`) and `JSON_LD`
    (`application/ld+json`, `rp:BodyMediaTypeJsonLd`), values joining the `standard_naming`
    exclusions in `rdf_persistence_generation/lint.yaml` if the lint asks (as `WriteMethod`'s did,
    generic-api-collection-routes D-13; that file is a generator input: lead only); slot
    `operation_content_type`, `alias: content_type`, range `BodyMediaType`, optional, no `ifabsent`
    (absent reads as JSON, so a `DELETE` that names one can be told apart), description "The media type of `body`, as the `Content-Type` of its own route; plain
    JSON when absent"; added to `WriteOperation`'s slots.
  - `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml`: slot
    `planned_media_type` (string, optional) on `PlannedWrite`: the body's media type, `None` for a
    delete.
  Lead: `make refresh-snapshot`, `make refresh-surface`, `make refresh-served-golden`, reading each
  diff: only the new enum, slot and attribute.
- **PD-11 The batch (DEC-11, F-5).** `TenantApi._written_class` also refuses a `DELETE` with a
  `content_type` given (`InvalidBody("a DELETE carries no body")`, with its index). `TenantApi._plan`
  sets `planned_media_type` to the operation's `content_type` value (JSON or JSON-LD) for a `POST` or
  `PUT`, and still `planned_body=json.dumps(operation.body)`. `Aggregates._plan` reads it, `media =
  write.planned_media_type or JSON`, and passes `media` to `_transformed` and `_triples` in place of
  the fixed `JSON` (the single routes' path, PD-7: refused as the JSON-LD parse refuses, framed for
  a class with a transformer, parsed as JSON-LD otherwise). `write_all` calls `at(i)` before each
  `_plan`, so a refused JSON-LD operation answers its problem with `Operation-Index: i` and nothing
  is written. A `content_type` outside the enum is refused by `read_model` (422 `invalid-body`, no
  index: the batch body is not a valid `WriteBatch`).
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
- `POST …/books` with `Content-Type: application/ld+json`, `{"@context": {…}, "@type": "Book",
  "isbn": "0441013597", "written_by": {"@id": "…/a1"}, "chapters": [{"@type": "Chapter", …}]}` →
  parsed (part `c` minted), framed to `{"type": "Book", "isbn": …, "written_by": "…/a1",
  "chapters": [{"type": "Chapter", …}]}` (the minted root and part `id`s removed), the transformer
  gets that body, the result is parsed as JSON → 201, the same triples as the same book sent as
  JSON (part IRIs aside).
- The same JSON-LD body with a second, unrelated node → 422 from the parse; the transformer is not
  called, nothing stored.
- A JSON-LD `PUT` of `b1` naming its chapter `…/c1` → framed with `"id": "…/c1"` kept (named, not
  minted), so the chapter's stored internal values are kept as on a JSON replace.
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
| Hand a transformer the JSON-LD as sent, or refuse it | frame it to plain JSON first (`framed_body`) | one body shape for the consumer; one write contract for every class (DEC-7) |
| Frame before the parse's checks | `parse`, then `frame` | a stray or wrong-typed node is refused, not silently dropped by framing |
| Keep minted `id`s in the framed body | remove what the parse minted | a create would "name its parts"; the JSON parse mints again |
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
| JSON-LD body to a transformed class | `_transformed` step 2 | framed to plain JSON, transformed, parsed as JSON |
| JSON-LD body the parse refuses (strays, remote context, bad `type`, internal slot) | `framed_body` step 1 | 422 as today; the transformer is not called |
| JSON-LD body with a language tag on a slot that is no language string | `_without_languages` drops it | the JSON form a read gives; such a tag is no valid value of the slot |
| JSON-LD body to a class without a transformer | `transforms(cls)` false | parsed as today, not framed |
| Batch: a JSON-LD operation body | PD-11 | read as its single route reads it; 200 when all pass |
| Batch: a JSON-LD operation body the parse refuses | `Aggregates._plan` after `at(i)` | 422 `invalid-body` with `Operation-Index: i`, nothing written |
| Batch: `content_type` outside the enum | `read_model` | 422 `invalid-body`, no `Operation-Index` |
| Batch: a `DELETE` with a `content_type` | `_written_class` | 422 `invalid-body` with its index |
| Batch: `content_type` JSON-LD on a body that is plain JSON (no `@context`) | the JSON-LD parse | read with no context: its keys expand to nothing, so the root lacks its slots; 422 from the shapes with its index |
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
  introduced here and no toy class is served so; filed as #540, out of this change.
- **RISK-9 Framing changes a JSON-LD write** (outside: a client sending JSON-LD a frame does not
  render the same, such as a tag on a non-language-string slot or an unframed extra node; who: that
  client; low, low). Do: the parse's refusals run before framing (`framed_body` step 1); a test
  compares the triples of the same book written as JSON and as JSON-LD. Accept: a tag the slot
  cannot hold is dropped instead of refused by the shapes.
- **RISK-6 The consumer's need changes before stage 2** (outside: v2-06's own delivery; low, low).
  Stage 2 is its own PR; the consumer keeps its routes until it adopts the release.
- **RISK-7 Overlap with open changes** (outside: `fine-grained-access`, `second-store`,
  `graphql-read-api`, `ldes-view` may edit `aggregates.py`, `router.py`, `kit.py`; likely, low).
  Whoever merges second rebases; generated files and goldens are regenerated, never hand-merged.
- **RISK-8 Snapshots and goldens change** (certain, none if deliberate). Stage 2:
  `public-surface.json` by `WriteTransformer`; the served OpenAPI and TypeScript goldens,
  `openapi-components.json` and `tests/fixtures/model-shape.yaml` by `BodyMediaType`,
  `WriteOperation.content_type` and `PlannedWrite.planned_media_type` (PD-10) only; the lead
  refreshes and reads each diff; any other change is a finding.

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
| `plain_body`, `framed_body`, `body_class`, `field_names` | `tests/unit/api/test_documents.py` | unit |
| Start-up refusals through `ToyService` | `tests/unit/api/test_write_transformers_route.py` | unit |
| Every transformer scenario of the spec over HTTP (JSON and JSON-LD), the batch, hidden reader | `tests/unit/api/test_write_transformers_route.py` | unit |
| `write_all` derives per operation | `tests/unit/api/test_write_all.py` | unit |
| `WriteOperation.content_type`: values, absent, `PATCH`-like value refused | `tests/unit/api/test_write_batch.py` | unit |
| Batch JSON-LD: a create and a replace, a refused one with its index, a `DELETE` with a type, a transformer class | `tests/unit/api/test_transactions_route.py` | unit |
| Feature file of the batch JSON-LD | `tests/feature/test_batch_json_ld.py` | feature |
| OpenAPI: a transformed class keeps JSON and JSON-LD bodies | `tests/unit/api/test_openapi.py` | unit |
| A derived create on Fuseki, in JSON and in JSON-LD | `tests/integration/api/test_router.py` | integration |
| Feature file of stage 2 | `tests/feature/test_write_transformers.py` | feature |

**Tests moved or rewritten:** none. Every existing test of `Aggregates`, the router, the batch, the
validators and `RpModel` stays where it is and runs in its lane, proving nothing changes without a
transformer.

## Delivery decisions

- **D-1 (stage 1, owner, 2026-11-30)** GitNexus rates `RpModel` CRITICAL at stage start (219
  direct dependants, 378 in all, every one a generated class; RISK-4). Task 1.2 is built in its
  own worktree (`.worktrees/gwc-rpmodel`, branch `feat/gwc-rpmodel` from `b0a75b56`) and the lead
  runs `make check-all` there before merging it into the stage branch, so a break is pinned on 1.2
  alone.
- **D-2 (stage 1, lead)** Task 1.1 found no red class: F-1 and F-2 hold, `Documents._type_of` is
  unchanged (PD-1's fallback not needed). The round trip is two parametrized tests (single `PUT`,
  batch `PUT`) over the 12 client-written toy classes, plus the tenant root and one negative.
- **D-3 (stage 1, lead)** No `make test-seed` this stage: the shared machine's test queue held
  the seed for about 27 minutes behind another session and the run hit the 30-minute limit at 1 %.
  Task 1.3 adds only a feature test file, so its gate is that file (`uv run pytest`) plus
  `make check-quality`; `make check-all` before the PR runs every test (P-0022, P-0049).
- **D-4 (each stage, lead, per the owner's rule P-0005)** Each stage's review is one grouped pass
  of L2 and L3 together (`develop/agents.adoc#challenge`); the full review (L1, L2 and L3 as
  separate passes, L4 and L5 as one) runs once, at the end of stage 2.
- **D-5 (stage 1 review, L2+L3, 5 findings, 0 Critical as given)** The floor:
  - S1-1 (Warning → **Critical**, lead): the spec scenario "in a batch" says "200 with one
    result of status 200"; no test asserted the result. Re-labelled because a THEN clause of this
    change's own scenario was unproven. Lead-fixed: the feature step asserts one result of
    status 200 (`WriteBatchResult`).
  - S1-2 (Warning) under the floor: the unit and feature tiers overlap, and the unit batch test
    runs per class. Both files are the PLAN's Test design (PD-1, task 1.3), signed off; P-0048
    is weighed there, not re-planned here.
  - S1-3 (Suggestion) under the floor: `a-parent-class` repeats the refusal branch of
    `test_rp_model.py`'s table.
  - S1-4 (Suggestion) under the floor: `public-api.adoc` and `generated-classes.adoc` say
    `RpModel` refuses unknown fields with no mention of a read body's `type`; the new paragraph
    of `generated-classes.adoc` says it. Carried to the stage 2 docs (PD-9) for one line each.
  - S1-5 (Suggestion) under the floor: `tests/read_bodies.py` imports two bodies from
    `tests/unit/api/cascade_shelves.py`, as `tests/feature/test_write_transactions.py` already does.
- **D-6 (stage 1 merge, lead, under the owner's grant of 2026-11-30: "You merge always")** The
  lead merges each stage's PR on green CI. Stage 1 (#549) merges now, before value-class-mapping,
  member-reads-for-jobs and guard-hardening: it shares no file with any of them (checked against
  their branches), and the merge order exists for `kit.py` and `router.py`, which only stage 2
  touches. Stage 2's PR keeps the order: it merges after the three.
- **D-7 (stage 2, task 2.0, lead)** LinkML requires a permissible value's `text` to equal its
  key, so `BodyMediaType`'s keys are the media types themselves (`application/json`,
  `application/ld+json`), excluded from `standard_naming` in `lint.yaml` as `WriteMethod`'s are.
  The generated Python members read `APPLICATIONSOLIDUSJSON` and the like; code never names them:
  `RpModel` uses enum values, so `content_type` reads as the string and is compared with the
  `JSON` and `JSON_LD` constants of `core/domain/media.py`. The generated field is `content_type`
  (the generator names fields by alias, as `method`).
- **D-8 (stage 1 merge, lead: a slip)** #549 merged at 07:46 while CI on its head `f4ecc091` was
  still running: the lead ran `gh pr merge` by hand to read why the watch-and-merge command had
  stopped, and with no branch protection it merged at once. The previous head `00830f78` had
  every check green and `f4ecc091` changed only two files of this folder; the run on `f4ecc091`
  then finished green (CI and Docs). From here the lead runs `gh pr merge` only inside the
  watch-and-merge command, never alone.
- **D-9 (stage 2 challenge, lead, at the owner's ask to work in parallel)** The four reviewers
  and the adversarial tester started on the frozen stage head `4f86cd58` while the stage's
  `make check-all` and `make test-containers` ran; the reviewers were told the gate report would
  follow in the PR body. The tester worked in its own worktree (`.worktrees/gwc-rpmodel`), so its
  tests could not change the running gates.
- **D-10 (stage 2 review and tester, 35 findings: L1 4, L2 7, L3 8, L4+L5 15, tester 1)** The
  floor, grouped by `file:line`:
  - S2-T1 (tester, **Critical**): in a batch, a 500 from a transformer bug carried no
    `Operation-Index` (`api/entrypoints/problems.py` `server_error` skipped `marked`), against
    the error-matrix row "a batch operation of a transformed class: refusal carries
    `Operation-Index`". Two tests failed first. Lead-fixed: `server_error` marks its answer.
    The same now holds for a 500 from an aggregate validator in a batch.
  - S2-L2-W3 (Warning → **Critical**, lead): the spec says the aggregate validators SHALL judge
    the derived body; no test showed it (the tester's wrong-typed derived values cover the
    shapes). Re-labelled because a SHALL of this change's own requirement was unproven. One
    test, by a fixer.
  - S2-L2-W4 (Warning → **Critical**, lead): `serve.adoc` said a batch `body` is plain JSON,
    directly above the new `content_type` bullet that allows JSON-LD. Re-labelled because the
    reference contradicted the delivered behaviour. Lead-fixed.
  - Covered by the tester's kept tests, so closed: S2-L2-W1 (a batch `PUT` through a
    transformer), S2-L2-W2 (`ValidationError` → 422, `Conflict` → 409, a store error → 503, a
    non-mapping result → 500 over HTTP).
  - Under the floor, one line each:
    - S2-L2-W2 rest: a replace of an aggregate of another class → 404 is not tested with a
      transformer; `_require_class` is the replace route's existing, tested check.
    - S2-L2-S1, S2-L3-W1, S2-L3-W2: tier overlap (signed-off Test design) and the test helpers
      `shape_of`/`without_minted` duplicated, `write_transformer_scene.py` under `tests/unit/`.
    - S2-L2-S2: DEC-6's "not relied on at commit" has no dedicated test (the tester's
      same-batch probe shows the reader does not see earlier operations).
    - S2-L2-S3: the `shapes.ttl` churn is blank-node renumbering (19 triples added, none
      removed; checked at task 2.0).
    - S2-L3-W3, S2-L4L5-W1, -W2, -W3, S2-L3-W4, S2-L4L5-S5: duplication across the three
      registries, `decode_stored` vs `WriteGuards._decoded_stored`, the pass-through error
      list, the rule name expression.
    - S2-L3-W5: `transformers: WriteTransformers | None` instead of a null object.
    - S2-L4L5-W4: `{"id", "type"}` literals in `Aggregates`; S2-L4L5-W5: the module docstring
      of `aggregate_validators.py` does not name transformers; S2-L4L5-S4, -S9, -S10: naming
      and constants.
    - S2-L1-W1, S2-L1-W2, S2-L4L5-S1, -S2, -S3: performance (`expand_iri` per framed node on
      the event loop, double parse, a planning session per transformed batch operation, an
      extra deep copy), all bounded by `_bound` and accepted by PD-7.
    - S2-L1-S1: a key that is an ancestor of the tenant root would run on a tenant-root replace
      before its refusal; no such key can exist where the tenant root has no parent.
    - S2-L1-S2: `old` in a batch is read outside the commit, as DEC-6 accepts for the reader.
    - S2-L4L5-S6: `str(content_type)` relies on `use_enum_values` (D-7); `model_construct`
      bypasses it, which the toolkit never does.
    - S2-L4L5-S7, -S8, S2-L3 suggestions: the written-classes check in four places, a public
      `transforms`, a `Transforming` collaborator, dict versus model at `Documents`.
- **D-11 (stage 1 regression, lead)** The stage's first `make test-containers` errored in 30
  Zitadel and e2e tests: stage 1's `RpModel._read_type` (#549, already in develop) refused
  Zitadel's key file, which carries `"type": "serviceaccount"`. A class that allows extra fields
  models an outside answer, so it now keeps a foreign `type` as an extra (`_keeps_type`, one unit
  test, the Zitadel file on containers). Fixed on its own branch and merged as #565 so develop
  healed at once; this branch rebased on it. No unit test had a class with `extra="allow"`.
- **D-12 (owner, 2026-11-30: "skip cis, dont wait for them ever")** The lead merges on the local
  gates and does not wait for CI; this supersedes D-8's watch-and-merge command.
- **D-13 (owner, 2026-11-30: "merge both, consolidate proceed")** The lead merged
  guard-hardening's stage 1 (#566, its pushed head) and then this stage, without waiting for
  guard-hardening's stage 2; the merge order's "last of four" holds for every change but that one
  stage, which rebases on this change. The gates reran after rebasing on #566 (it shares
  `router.py`).

## Open Questions

None. The owner decided DEC-1 to DEC-10 on 2026-11-29 and DEC-11 on 2026-11-30, and signed off
the scenarios and the remaining risks on 2026-11-30 (`inputs/qa.md`, *Owner's answers*;
`evidence/signoff.md`).
