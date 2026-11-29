# Q&A record of generic-write-contract (secondary; never deleted or groomed)

The planner ran as a subagent with the owner away and could ask no one. Each question is the one it
would have put to the developer, with its options, the option it recommends and the evidence. Every
answer is **status: proposed — owner to confirm**; a different answer re-opens the PLAN, not the
EPIC, unless marked as a re-shape. One round, written 2026-11-29.

## Round 1 (2026-11-29)

**Q-1 How is the work cut?**
- A. One EPIC, two stages, one PR each: stage 1 #538, stage 2 #528. *(recommended)*
- B. One stage, one PR.
- C. Two EPICs.

A: #538 changes no route and unblocks the consumer's adapters with the first release; #528 adds a
hook. The transformer sees the body #538 defines, so one EPIC. → **DEC-1**.

**Q-2 What does the replace do with `type`?**
- A. Keep it writable; state and test the round trip; fix `Documents._type_of` for any class a
  test finds red. *(recommended)*
- B. Mark it `readOnly` in the OpenAPI document.
- C. Say in the docs that clients drop it.

A. Evidence: `Documents._typed` reads `type` (`TYPE_KEYS`) and `_type_of` takes the class or a
descendant by name or IRI; the served context gives every class a term (toy
`tests/fixtures/library/domain/generated/context.jsonld`: `"Book": {"@id": "bibo:Book"}`), and
pyld compaction with it answers `"type": "Book"` and `"type": "Library"` for the tenant root
(`schema:Library`), probe run 2026-11-29; `tests/unit/api/test_dependent_routes.py` (`Audits.replace`)
and `tests/unit/api/test_open_event_stream.py` already PUT a GET body and get 200. B would drop
`type` from generated clients although a create may name a subclass with it. C keeps a refusal
that does not exist on the HTTP route. → **DEC-2**.

**Q-3 Where is the read body actually refused?**
- A. In the generated classes: `RpModel` (`core/domain/base.py`) sets `extra="forbid"` and no
  generated class has a `type` field, so `Model.model_validate(read)` fails. Make `RpModel` take a
  `type` equal to its own class name and refuse any other. *(recommended)*
- B. Add a `type` field to every generated class.
- C. Leave the generated classes as they are.

A. Evidence: the consumer strips `type` before `model_validate` (`tests/feature/test_collections.py`
lines 212, 237). B needs the generator, the model-shape check (`testkit/model_shape.py`) and the
mapper to know a field no slot defines. C leaves the workaround. → **DEC-3**.

**Q-4 How does a consumer own derived slots on the generic writes?**
- A. A per-class write transformer registered on `install_service`. *(recommended)*
- B. Document `kit.aggregates` and `kit.documents` as public, the consumer keeps its own routes.
- C. A hook that replaces the generic handler of a class.

A: the generic routes then apply the derivation, the batch included; B leaves the generic routes of
the class open (gap 1 of #528); C widens the public surface and makes the consumer re-implement
parsing, versions and problems. → **DEC-4**.

**Q-5 What does a transformer receive and return?**
- A. `(old, body, principal, reader)`; it returns `None` or the derived slots as JSON names and
  values, set on the body. *(recommended)*
- B. The new aggregate as its generated class, returning a changed model.
- C. The triples.

A. A body that lacks a required derived slot cannot validate as a generated class (B fails exactly
when the transformer is needed); C makes the consumer write RDF. Returning only the derived slots
keeps a transformer from dropping what the client sent. → **DEC-5**.

**Q-6 Are a transformer's reads relied on at the commit?**
- A. No: a snapshot through its own read session; in a batch it sees stored state. *(recommended)*
- B. Yes: run it inside the transaction with the guards' context.

A: B needs the shapes to run after the write guards (`Aggregates._triples` validates before the
session today), reordering every write. A derived value is a snapshot at write time either way: a
later change of the referenced aggregate does not re-derive it. → **DEC-6**.

**Q-7 Which body media types does a transformed class take?**
- A. Plain JSON only (415 for JSON-LD), and the OpenAPI document says so. *(recommended)*
- B. Both, framing a JSON-LD body to JSON first.

A: a transformer names JSON slots; framing to JSON drops language tags (`Documents.render`). → **DEC-7**.

**Q-8 How are a transformer's errors answered?**
- A. As a validator's (`run_aggregate_validators`): 422, the rule's problem, conflicts and store
  errors as they are; any other error, a wrong result or a key the client may not write is a 500
  naming the transformer. *(recommended)*
- B. A bad key is a 422 from the parse.

A: a key the class has no slot for is the consumer's bug, not the client's. → **DEC-8**.

**Q-9 Which keys are accepted?**
- A. As the aggregate validators' (`_checked_roots`), minus the tenant root, and only where a
  client-written served class is or derives from the key. *(recommended)*
- B. As the aggregate validators' exactly.

A: B would accept a transformer that never runs (a service-written class has no generic write;
the tenant root is created through the tenant route). → **DEC-9**.

**Q-10 Do the served TypeScript interfaces gain `type`?**
- A. No; owner todo. *(recommended)*
- B. Yes, `type?: string` on each interface whose component lists `type`.

A: the interfaces describe the model, with slots the wire hides (`created`, `creator`); a runtime
body is not checked against them, so a TypeScript client can send a read back unchanged. → **DEC-10**.

**Q-11 Is `kit.aggregates`/`kit.documents` made public as well?**
- A. No; owner todo with the trigger "a consumer need a transformer cannot serve". *(recommended)*
- B. Yes, documented beside the transformer.

→ **DEC-10**.

**Q-12 Risks (R-0002): what outside this work could change, who is hurt, what we do, what we
accept?** Answered in design.md *Risks* (RISK-1 to RISK-8), from the evidence above.

## Owner's answers (2026-11-29, relayed by the coordinator)

- Accepted as recommended: Q-1 (DEC-1), Q-2 (DEC-2), Q-3 (DEC-3), Q-4 (DEC-4), Q-5 (DEC-5),
  Q-6 (DEC-6), Q-8 (DEC-8), Q-9 (DEC-9), Q-10 and Q-11 (DEC-10).
- **Q-7 changed:** B, adapted. A class with a transformer also takes JSON-LD bodies: the body is
  framed to the model first, then the transformer runs, on create, replace and in batches. The 415
  option was rejected. → **DEC-7** rewritten. Note: batch operation bodies are plain JSON for every
  class (generic-api-collection-routes DEC-9), so "in batches" is met by the transformer running on
  them; a JSON-LD operation body stays out of scope. *(Superseded on 2026-11-30, below.)*
- The subclass-replace hazard (RISK-5, todo 0.11) was filed by the lead as #540. Framing adds
  RISK-9 (design.md).

## Owner's answers (2026-11-30, relayed by the coordinator)

- JSON-LD extends to batches: a batch operation may carry a JSON-LD body, read per operation for
  its class before the transformer and the validators run, for every class. → **DEC-11**. The
  planner chose an explicit `content_type` on the operation over telling JSON-LD by `@context`
  (the plain JSON parse drops an `@context` key today), and reads a JSON-LD operation body as the
  single route of its class reads one (framed for a class with a transformer, parsed as JSON-LD
  otherwise), so a batch and a single route store the same triples.
- The scenarios, the spec deltas and the remaining risks (RISK-9 included) are signed off.
