<!-- Parents: issues #538, #528 (inputs/seed.md).
     openspec/specs/rp-service-api ("One generic router serves every aggregate type", "Plain JSON by
     default, RDF serialisations on request", "A consumer enforces its own rules on the writes of any
     root", "A consumer rule reads an aggregate its root references", "Several aggregates are written
     in one transaction"); openspec/specs/rp-generation (the generated classes and their base).
     Builds on: archive/2026-11-29-generic-api-collection-routes (the batch route, `write_all`),
     the aggregate validators (`AggregateValidators`, `AggregateReader`), `RpModel`.
     Serves (D-12): Mapping Workbench 2 changes v2-05-target-and-fragments (task 4.2: its web adapters
     strip `type` from a read before a replace) and v2-06-conceptual-mapping (task 2.5: its own create
     and replace routes derive a required label the client does not send).
     Seeds: inputs/seed.md. Answers: inputs/qa.md (Q-1 to Q-12), recommended by the planner on
     2026-11-29 with the owner away, decided by the owner on 2026-11-29 (DEC-7 changed).
     Out of scope, filed: #540 (a replace without `type` re-types a subclass under its parent's path). -->

# EPIC: One write contract for the generic create and replace

## Appetite

**MEDIUM**, two stages, one PR each. Stage 1 (#538): a read body goes back through the generic
replace, the batch and the generated classes, proven for every client-written class; one change to
the generated classes' base (`RpModel`), no route, schema or generator change. Stage 2 (#528): a
consumer registers, per class, a rule that derives slots on the generic create and replace and in
the batch, before the body is validated; one new registry beside the aggregate validators, one
keyword on `install_service`, one how-to section; a batch operation may carry a JSON-LD body (two
technical-schema slots and one enum, regenerated). No store, port, migration or generator change.

## Why

A client of the generic API reads an aggregate and gets a body with `type` (the class) and `id`.
The HTTP replace takes that body back (the parse reads `type`, and every class has a term in the
generated context, so a read names the class as the parse expects). But the generated Python
classes refuse the body (`RpModel` forbids unknown fields and no class has a `type` field), and no
requirement or test says the round trip holds. So consumers strip `type` by hand, in Python and in
TypeScript, each believing the toolkit refuses it (#538).

A consumer must also fill a slot the client does not send, derived from referenced aggregates (a
required label built from what the aggregate refers to). Aggregate validators can only refuse; they
run after the body is validated, so a body without the required slot never reaches them. The
consumer today writes its own create and replace routes on a separate path and calls
`kit.aggregates`, which is not public; the generic routes of the class stay open and bypass the
derivation (#528).

Both change what the generic create and replace accept and do before validation. Shaped together,
the write contract changes once: a body is what a read gave, a consumer's rule may add the slots
it derives, then the shapes and the validators judge the result, in the single routes and in the
batch alike.

## Solution outline

1. **A read body goes back (#538).** A requirement states it: a JSON body a read answered, sent
   unchanged with the read's `ETag`, is accepted by the generic replace and as a batch `PUT`, for
   every client-written aggregate class and the tenant root. Tests prove it class by class (expected
   green: the parse already takes `type`). The generated classes take a read body: `RpModel`
   accepts a top-level `type` that names the class itself and drops it, and refuses one that names
   another class, so a body validated as the wrong class is not silently re-typed.
2. **Write transformers (#528).** `install_service(..., write_transformers={"Class": [fn]})`: per
   class, rules called as `(old, body, principal, reader)`, plain or async. On the generic create
   and replace and on a batch create or replace of that class or a class derived from it, they run
   after the version and permission checks and before the body is parsed and validated; each
   returns the slots it derives (JSON names and values), which are set on the body, overwriting what
   the client sent. The reader is the aggregate validators' reader. A JSON-LD body is framed into
   the plain JSON body first, so a transformer always sees plain JSON. Start-up refuses a key no
   generic route writes.

Done means: a client sends back what it read, through HTTP and through the generated classes, and a
consumer derives a slot on the generic writes of its class, so it drops its own routes and its
strip-`type` code after the release.

## Key decisions

Every decision below was proposed by the planner (owner away) and **accepted by the owner on
2026-11-29**, DEC-7 with the owner's change (`inputs/qa.md`, *Owner's answers*); each names the
alternatives and why they were rejected.

- **DEC-1 One EPIC, two stages (Q-1).** Stage 1: #538; stage 2: #528. Evidence: #538 needs no
  route change and unblocks the consumer's adapters at once; #528 is a new hook with its own risks.
  Rejected: one stage (a PR mixing a characterisation with a new hook); two EPICs (the issue asks
  that the contract change once, and the transformer sees the body #538 defines).
- **DEC-2 `type` stays writable; the round trip is stated and tested (Q-2).** The parse already
  takes `type` (the class or a subclass, by name or IRI) and a read names the class by its context
  term. Recommended: a requirement and one test per client-written class, the tenant root and a
  batch `PUT`; a class found red is fixed in `Documents._type_of`. Rejected: `readOnly` in the
  OpenAPI document (a create may name a subclass with `type`; generated clients would drop it);
  docs only (no guarantee, no test).
- **DEC-3 The generated classes take a read body (Q-3).** `RpModel` drops a top-level `type` equal
  to the class's own name when the class has no field named or aliased `type`, and refuses any
  other value. As built (D-11): a class that allows extra fields (an outside service's answer,
  such as Zitadel's key file) keeps any `type` as an extra. Rejected: a `type` field on every generated class (a generator change, the model-
  shape check and the mapper would each need an exception); dropping any `type` value (a body
  validated as the wrong class would silently lose its class).
- **DEC-4 A per-class write transformer, not a public `kit.aggregates` (Q-4).** Rejected:
  documenting `kit.aggregates`/`kit.documents` as public (the generic routes of the class stay open
  and bypass the derivation, gap 1 of #528); a hook replacing a class's generic handler (a larger
  public surface; the consumer re-implements parsing, versions and problems).
- **DEC-5 A transformer returns derived slots of the plain JSON body (Q-5).** Called as
  `(old, body, principal, reader)`: `old` the stored aggregate as its generated class (`None` on a
  create), `body` a copy of the plain JSON body as sent (earlier transformers' slots set), `reader`
  an `AggregateReader`; it returns `None` or a mapping of JSON slot names to JSON values, which the
  toolkit sets on the body. Why the body, not a model: a body without a required derived slot
  cannot be a generated class (it refuses a missing required field), and it is the client's wire
  JSON, which the toolkit reads as JSON before the parse. Rejected: a model with every slot optional
  (a second model per class); a rule on triples (the consumer would write RDF).
- **DEC-6 A transformer's reads are a snapshot (Q-6).** It reads through its own read session, as
  the writer, before the write's transaction: the derived value is computed from what is stored
  then, not relied on at the commit, and in a batch it does not see the batch's earlier operations.
  Rejected: running it inside the transaction (the shapes would then have to run after the guards,
  reordering every write).
- **DEC-7 A JSON-LD body is framed to the model first (Q-7; owner's choice, 2026-11-29).** A class
  with a transformer takes JSON and JSON-LD on its generic create and replace, as every class does.
  A JSON-LD body is parsed as today (the same refusals), framed with the class's frame into the
  plain JSON body a JSON read of it would answer, and the transformer runs on that; the result is
  then parsed as plain JSON. So a transformer always sees one body shape. Nothing a valid write
  holds is lost: plain JSON keeps the language tags of language-string slots, and a tag on any other
  slot is refused by the shapes anyway. In a batch the same holds per operation (DEC-11). Rejected:
  415 for JSON-LD (the planner's first proposal): it would make one class's write contract differ
  from every other class's by a consumer's registration, and a JSON-LD client would break when a
  transformer is added.
- **DEC-8 Refusals and bugs (Q-8).** A transformer refuses as a validator does: `InvalidBody` 422,
  `RuleRefusal` the consumer's problem, `Conflict` and store errors as they are. Anything else it
  raises, a result that is neither `None` nor a mapping, or a key that is not a slot of the class
  the client may write (an unknown, `internal`, `id` or `type` key) is a 500 naming the transformer:
  a consumer bug is not the client's fault.
- **DEC-9 Keys are checked at start-up (Q-9).** As the aggregate validators' keys, and also: a key
  that is the tenant root, or that no client-written served class is or derives from, stops the
  start (`ValueError`, naming it): such a transformer would never run.
- **DEC-10 Neither the served TypeScript nor `kit.aggregates` changes (Q-10, Q-11).** The OpenAPI
  component already lists `type`; the TypeScript interfaces describe the model (they carry slots
  the wire hides) and a runtime body is not checked against them. Kept as owner todos (tasks.md).

- **DEC-11 A batch operation may carry a JSON-LD body, for every class (owner, 2026-11-30).** A
  `WriteOperation` gains an optional `content_type` (`application/json`, the default, or
  `application/ld+json`); a JSON-LD operation body is read as the single route of its class reads
  one: refused as the JSON-LD parse refuses it, framed to plain JSON for a class with a transformer
  (DEC-7), then the transformer, the shapes and the validators run. A refused operation refuses the
  whole batch with its `Operation-Index`. This lifts generic-api-collection-routes' no-go "no JSON-LD
  operation bodies". Rejected: telling JSON-LD by an `@context` key (the plain JSON parse drops an
  `@context` key today, so a body that works now would change meaning); JSON-LD only for transformer
  classes (a batch would take less than the single routes).

## Rabbit-holes

- **Transformers inside the transaction.** Tempting for a consistent read; it needs the shapes to
  run after the write guards and touches every write. DEC-6 keeps it out.
- **A `type` that changes the class.** A replace whose body has no `type`, sent for a subclass
  aggregate under its parent's path, is typed as the parent today. No toy class has a subclass
  served under its parent's path; filed as #540, not fixed here.
- **One test per class.** The round-trip test enumerates client-written classes from the kit, not a
  hand list, so a class added later is covered; bodies come from the toy builders.
- **Order of work.** The consumer drops its own routes and its strip code in its own changes after
  each release (D-12), not here.

## No-gos

- No change to the stored data, the store, the ports, the session or the migrations.
- No transformer on a unit of work, a message handler, a transition or the tenant routes: only the
  generic create, replace and batch create and replace.
- No `type` field on generated classes; no `readOnly` on `type`; no TypeScript change.
- No public `kit.aggregates` or `kit.documents`; no hook that replaces a generic route.
- No transformer on a delete; no RDF serialisation other than JSON-LD as a batch operation body.
- No consumer terms in the toolkit, its tests or its docs.

---

## What Changes

- `rdf_persistence/core/domain/base.py`: `RpModel` takes a read body's `type` (stage 1); a class
  that allows extra fields keeps a foreign `type` (D-11, #565).
- Tests: the round trip for every client-written class, the tenant root and the batch (stage 1).
- `collaboration/services/aggregate_validators.py`: `WriteTransformer`, `WriteTransformers`,
  `run_write_transformers` (stage 2).
- `api/services/documents.py`: `plain_body`, `framed_body`, `body_class`, `field_names`.
- `api/services/aggregates.py`: create, replace and `write_all` run the transformers before the
  parse, on a JSON-LD body after framing it.
- `ServiceKit`, `install_service`: `write_transformers`.
- `rp_api_entrypoints.yaml`: `WriteOperation.content_type` and a `BodyMediaType` enum;
  `rp_persistence_services.yaml`: `PlannedWrite.planned_media_type`; `make generate` regenerates
  the models, components and served TypeScript (stage 2).
- `rdf_persistence` exports `WriteTransformer`.
- `api/entrypoints/problems.py`: a 500 in a batch carries its `Operation-Index` (the stage-2
  tester's finding, D-10).
- Docs: `reference/http-api.adoc` (bodies), `user-manual/generated-classes.adoc` (a read body),
  `user-manual/access.adoc` (derive slots), `user-manual/serve.adoc` (the keyword),
  `questions.adoc` (one question).

## Capabilities

### New Capabilities

### Modified Capabilities

- `rp-service-api`: a read body goes back unchanged; a consumer derives slots on the generic writes,
  from a JSON or a JSON-LD body; a batch operation may carry a JSON-LD body.

## Impact

`RpModel` (every generated class), `Aggregates` and `Documents` (`rdf_persistence/api/services/`),
the aggregate validators module, `ServiceKit`/`install_service`, the toy
service builder, the public surface, the two technical schemas, docs. The served goldens change
only by `WriteOperation.content_type` and `BodyMediaType` (stage 2; the toy registers no
transformer). Consumer: v2-05-target-and-fragments drops its strip-`type` code after stage 1's
release; v2-06-conceptual-mapping registers a transformer and drops its own routes after stage 2's.

## Reconciliation with the shape (2026-11-30)

Both stages merged: stage 1 as #549 (with #565), stage 2 as #568; archived in #570. Each row is a
recorded decision in [design.md](design.md) (*Delivery decisions*); the text above "What Changes"
is left as shaped, apart from the DEC-3 note "As built (D-11)". Everything not listed was built as
shaped: the appetite (no store, port, migration or generator change), DEC-1, DEC-2, DEC-4 to
DEC-11, the no-gos, and every spec scenario, each traced to a test by the stage checker.

| The shape said | What was built | Why | Decision | State |
|---|---|---|---|---|
| DEC-3: `RpModel` refuses a `type` that names another class | A class that allows extra fields (an outside service's answer) keeps any `type` as an extra; every other class refuses as shaped | Zitadel's key file carries `"type": "serviceaccount"`: the shaped rule broke machine-user provisioning on develop (30 container tests) | D-11 | built (#565) |
| DEC-2: "a class found red is fixed in `Documents._type_of`" | No class was red; `_type_of` unchanged | The parse already took every read body | D-2 | held (#549) |
| What Changes: a `BodyMediaType` enum | Its permissible values are named by the media types themselves (`application/json`, `application/ld+json`); the wire is as shaped | LinkML refused a value whose text differs from its key | D-7 | built (#568) |
| DEC-11: "a refused operation refuses the whole batch with its `Operation-Index`" | Also a 500 (a transformer's or a validator's bug) in a batch carries `Operation-Index` | The adversarial tester found the 500 unmarked, against the error matrix | D-10 (S2-T1) | built (#568) |
| Not in the shape: the quality floor | Duplication across the three registries, `transformers \| None` instead of a null object, a framing cost per JSON-LD body bounded by the body limit, test-tier overlap | Below the Critical bar of the stage review | D-5, D-10 | accepted |
