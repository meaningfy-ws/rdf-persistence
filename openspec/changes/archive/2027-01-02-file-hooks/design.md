> Derives from: [`proposal.md`](proposal.md) (EPIC `file-hooks`), DEC-1 to DEC-7.

# Design: file hooks

## Context

Read at `develop` `1090b104f` on 2026-12-29 and again, every fact and line number, at `86202132d`
(release 0.44.0) on 2026-12-30; nothing was run. Short names used here and in `tasks.md`:

- `S/` is `rdf_persistence/api/services/`, `E/` is `rdf_persistence/api/entrypoints/`, `T/` is
  `tests/unit/api/`, `G/` is `rdf_persistence_generation/`.
- *File class*: a class that is or derives from `StoredFile` (`is_stored_file`,
  `rdf_persistence/schema/services/schema_roots.py`). *Served file class*: a file class that is a
  served root, so it has file routes (`E/file_routes.py:235`).
- *Route's class*: the `cls` a caller passes to `ServiceKit.upload` or `change_document`; for the
  toolkit's own routes, the served file class of the path.
- *Stored*: `tuple[Graph, URIRef, str]` (triples, graph IRI, version;
  `rdf_persistence/persistence/services/aggregate_reads.py:44`).
- *Earlier aggregate*: the *Stored* a replacement, a document change or a removal read inside its
  write session before it wrote.
- *Filled slot*: a slot a file class names in `rp_derived`. *Fill hook*: the application's callable
  that answers the filled slots' values from a file's bytes.
- *Service slots*: `SERVICE_SLOTS` of `S/multipart_upload.py` (`file_name`, `media_type`,
  `byte_size`, `sha256`, `uploaded`, `uploaded_by`).

What the code does today:

- **C-1** `KitFiles` (`E/kit_files.py`) is the one place every file write of the kit passes:
  `upload` (new and replacement), `change_document`, `remove_with_files`. The REST routes
  (`E/file_routes.py`) and GraphQL (`E/surface_files.py`) call the kit. After a commit it builds a
  `FileCommit` and calls `tell_committed(hooks, cls, commit, log)` (`E/file_commit.py`), which gives
  each callback `commit.model_copy()`. A removal builds no record and calls nothing.
- **C-2** `FileWrite.replace` (`S/file_write.py`) reads `found = await session.stored_graph(iri)`
  and answers `(stored, orphans)`; `found` is dropped. `FileWrite.add` answers `(stored, set())`.
  `file_removal.remove_with_files` (`S/file_removal.py`) reads `graph, _, _ = await
  session.stored_graph(iri)` and answers `None`.
- **C-3** `FileUpload._store` (`S/file_upload.py:121-182`) decides the media type, reads the file
  whole only when the class loads a graph or has validators, runs the validators, refuses a
  document that names a service slot (`refuse_service_slots`), then builds the write. The document
  is plain JSON bytes, parsed later by `Documents.parse` inside `FileWrite._parsed`. The service
  slots are added as triples after that parse.
- **C-4** A document change keeps, of the stored root, only the service slots and the file key
  (`FileWrite._kept_values`). Any other slot the document leaves out is gone.
- **C-5** A class that loads a graph has its bytes parsed inside the write session
  (`Session.load_graph`, which calls `parse_graph` of
  `rdf_persistence/persistence/services/loading.py`).
- **C-6** `FileHooks` (`S/file_hooks.py`) checks each key of `file_validators` and `after_commit`
  at `install_service` (`E/service.py:262`). `ServiceKit` first builds `FileHooks(view)` with no
  hook and no served class (`E/kit.py:197`).
- **C-7, the assumption of the shaping session, settled.** The generated write form does **not**
  follow `rp_derived` for a file class, and a file class may not carry it today:
  - The generator's hard check refuses it: `_derived_problems` (`G/checks/hard/classes.py:195-210`)
    yields "is on a class that is neither a client-written served root nor an ancestor of one",
    pinned by the `Derived("scans.yaml", …, "neither")` row of
    `tests/generator/unit/test_hard_check.py:1026`.
  - A file class has no write form: `write_set` starts at `client_written_roots`, which leaves out
    a service-written root. The OpenAPI `document` schema of a file route is the read component
    (`#/components/schemas/Scan`), in which only `id` is `readOnly`; the service slots are not.
  - The SHACL form hints do follow it, for any class: `G/extensions/form_hints.py:99` adds
    `shui:readOnly` for `derived_slots(sv, cls.name)` with no condition.
  - GraphQL's file update (`_file_patch`, `E/graphql_mutations.py:118`) and its document change
    (`_NOT_SENT`, `E/surface_files.py:31`) leave out, of the slots, the service slots only.
  - The typed client's `upload(file, fileName, document?: object)` takes an untyped document.
  - The start-up check for a write transformer (`E/kit_arguments.py:112-130`) loops over the
    client-written roots only, so it asks nothing of a file class.
- **C-8** The tests pin: `after_commit`'s three changes, version, principal and own copy
  (`T/test_after_commit.py`), "a delete calls no callback" (`test_tc_2_5d`, same file), the faces
  of `install_service`, `upload`, `change_document` and `remove_with_files`
  (`T/test_api_faces.py`), the slots of `FileCommit` (`tests/fixtures/model-shape.yaml`, the served
  TypeScript golden), the public names (`tests/unit/package/test_public_surface.py`, `NAMES = 182`).
  `tests/toy_service.py` passes `file_validators` and `after_commit` on to `install_service`.
- **C-9, what 0.44.0 changed around the hooks.**
  - An update request the store does not confirm is checked once more; when that fails too the
    commit raises `CommitUnconfirmed`, a `StoreUnavailable`, and the change may be stored. It leaves
    `KitFiles` before `_committed` (row 23).
  - A log record carries no stored value: `tell_committed` passes `exc_info=traceable(error)`
    (`rdf_persistence/persistence/services/decoding.py`), which drops the traceback of an error of a
    type that quotes one, and `error_type=error_type(error)`. An error of the application's own
    type keeps its text (D-3, D-6).
  - GraphQL refuses an update larger than the HTTP API accepts: `change_file_document` builds the
    document with `changed_document(seen, body, not_sent)` (`S/document_size.py`) and measures it
    with `require_sendable` (D-9). MCP writes no file.
  - A SPARQL file of a class with `rp_media_type_from_extension` has its own media type
    (`application/sparql-query`, `application/sparql-update`): a fill hook gets that one. It is no
    RDF format, so a class that loads a graph refuses the file with 415, before the hook, as before.
  - The storage layout (version 4) and the graph of comment activities touch none of the hooks:
    they read the file's own graph.

## Options compared

| Question | Chosen | Not chosen, and why |
|---|---|---|
| How the earlier aggregate leaves the write | `FileWrite.replace` answers it as a third value | A second read after the commit: the proposal's Success measure forbids it, and the state is gone |
| How the fill hook's values are stored | Merged into the JSON document before `Documents.parse` | Triples built from the answer: new value-to-triple code beside the parser's |
| How the hook gets the parsed graph | The upload parses once more before the write, for a class with both a fill hook and `rp_load_as_graph` | Passing the parsed graph into `Session.load_graph`: a change to the persistence session's public call for a saving no application has measured (RISK-3) |
| Which class a fill hook is registered for | The served file class, by its own name | The ancestor chain the validators use: a fill hook is one function per class, and "the nearest ancestor's" needs a rule nobody asked for |
| Where the filled slots are checked beyond their placement | At start-up, in `FileHooks` | In the generator's hard check: the start-up check needs the same facts anyway |

## Decisions

### D-1 The record gains `previous` and the change `remove` (DEC-5, DEC-6, DEC-7)

In `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`:

```yaml
  FileCommit:
    attributes:
      previous:
        title: Previous
        description: >-
          The file aggregate as it was before the change, as the model of its stored class; absent
          after an upload, and when the earlier aggregate does not decode.
        range: Any
enums:
  FileChange:
    permissible_values:
      remove:
        title: Remove
        description: The file aggregate was removed. Given to ``after_removal`` callbacks only.
        meaning: rp:FileChangeRemove
```

`range: Any` is used in this schema already (`label`, line 277). `previous` is not required. The
descriptions of the class, of `version` ("for a removal, the version the aggregate was removed at")
and of `principal` ("stored or removed") and of `FileChange` are reworded to cover a removal; no
slot changes its range or whether it is required. For a removal `version` is the `if_version` the
removal passed: the removal succeeded at it, so it is the last version the aggregate had.

Trap: the generated Pydantic field is `Any | None`; nothing validates that it holds a model. The
only writer is `KitFiles` (D-3).

### D-2 The write hands the earlier aggregate out (DEC-5)

- `FileWrite.replace` answers `tuple[Stored, set[str], Stored]`: its last line becomes
  `return await session.get_graph(iri), old - await session.named_file_keys(old), found`.
- `FileWrite.add` is unchanged (it is called by `tests/unit/provenance/test_service_agent.py` too).
- `FileWrite.change_document` answers `tuple[Stored, Stored]` (what was stored, the earlier
  aggregate).
- In `FileUpload`: `_put_and_write` takes a `write` that answers three values and answers
  `tuple[Stored, Stored | None]`; the closure of a new upload is
  `return (*await self._write.add(…), None)`; `upload` and `_store` answer
  `tuple[str, Stored, Stored | None]`; `change_document` answers `tuple[Stored, Stored]`.
- `file_removal.remove_with_files` answers the `Stored` it read before the removal instead of
  `None`. It is exported as `rdf_persistence.api.remove_with_files`; a caller that ignores the
  answer is not affected.
- `ServiceKit.upload`, `change_document` and `remove_with_files` and the three methods of
  `KitFiles` keep their signatures and answers.

The only callers of `FileUpload.upload` and `FileUpload.change_document` are `E/kit_files.py:103`
and `:144` (grep of `rdf_persistence/` and `tests/`: no test builds a `FileUpload`). Two tests
replace `FileWrite.add` and `FileWrite.replace` by a function that never answers or answers
nothing (`T/test_file_upload.py`, `test_tc_3_4a`, `test_tc_3_4f`); neither reads the answer.

### D-3 `KitFiles` decodes the earlier aggregate, only for a class that has callbacks (DEC-5)

```python
def _previous(self, tenant: str, iri: str, kind: ClassDefinition, earlier: Stored) -> BaseModel | None:
    """The earlier aggregate as the model of its stored class; None when it does not decode (logged)."""
    graph, tracked_in, _ = earlier
    kit = self._kit
    try:
        types = [str(t) for t in graph.objects(URIRef(iri), RDF.type)]
        name = str(kit.documents.stored_class(kind, types).name)
        return kit.mapper.from_graph(kit.models.named(name), iri, graph, tracked_in)
    except Exception as error:  # noqa: BLE001 -- the write is committed; a callback still runs (RISK-5)
        self._log.warning("the earlier aggregate does not decode", exc_info=traceable(error),
            extra=log_extra(LogContext(step="previous-undecoded", tenant_id=tenant, resource=iri,
                error_type=error_type(error))))
        return None
```

Trap: `exc_info=True` would log a `ValidationError`, whose text quotes the stored values;
`traceable` and `error_type` are used as `E/file_commit.py` uses them (C-9).

It is the decoding `WriteTransformers.decode_stored` does
(`rdf_persistence/collaboration/services/write_transformers.py:79`), with the class found through
`Documents.stored_class` because the kit holds no rule registry for a file class. `_committed`
takes the callbacks and the earlier aggregate, returns at once when there is no callback (so an
application without callbacks pays no decoding, INV-4), and otherwise builds the record with
`previous=self._previous(…)` (`None` for an upload).

`tell_committed` becomes `tell_committed(callbacks, commit, log)`: `KitFiles` passes
`file_hooks.callbacks_of(cls)` or, for a removal, `file_hooks.removal_callbacks_of(cls)`. Each
callback gets `commit.model_copy(deep=True)`, so no callback sees another's change to `previous`
either. The log step of a failing callback stays `after-commit-failed` for both kinds, and its
`exc_info=traceable(error)` stays too. An error of the application's own type is logged with its
text, and `previous` now puts the earlier values in a callback's hands: the how-to says that the
text of a callback's error quotes no value.

Trap: `model_copy()` without `deep=True` shares `previous` between the callbacks.

### D-4 Removal callbacks: `after_removal` (DEC-6, the owner's answers 1 and 5)

- `install_service(…, after_removal: Mapping[str, Sequence[AfterCommit]] = {})`, placed after
  `after_commit`. Keys and errors as `after_commit` (the loop of `FileHooks.__init__` gains the
  pair `("after_removal", after_removal)`). No new public name: the callable's type is
  `AfterCommit`.
- `FileHooks.removal_callbacks_of(cls)`: as `callbacks_of`, over `after_removal`.
- `KitFiles.remove_with_files`, after `file_removal.remove_with_files` has answered (the commit is
  done and the orphan blobs are deleted):
  1. `types` are the `rdf:type` values of the root in the removed graph;
     `served = kit.documents.served_class(types)`. A `StoredDataInvalid` (nothing served is of
     these types) ends here: no callback, no log.
  2. `callbacks = kit.file_hooks.removal_callbacks_of(str(served.name))`; none ends here. A class
     that is no file class has none, because `FileHooks` refuses such a key.
  3. `_committed` with `FileChange.REMOVE`, `version=if_version`, the caller's principal and
     `previous` decoded with `kind=served`.
- An `after_commit` callback is never called for a removal, and an `after_removal` callback never
  for another change.
- Not called: a removal that is refused (`NotFound`, `Conflict`, `InUse`: the exception leaves
  before step 1); a file removed by a cascade (`rp_delete_with_referenced`), with its tenant, or
  through a session used directly (No-gos).

`remove_with_files` checks no class today and still checks none; steps 1 and 2 only decide whether
to call.

Two differences from `after_commit`, both stated on the how-to page:

- A removal has no route's class (`remove_with_files` takes none), so its callbacks are those of
  the most specific served class of the stored types, while `after_commit` uses the route's class.
  They differ only for a served file class that derives from another served file class, written
  through the parent's route: its own `after_removal` callbacks run, its own `after_commit` ones do
  not (as today).
- Both routes call `kit.remove_with_files` inside their `async with kit.collaboration(…)`
  (`E/file_routes.py:201-210`, `E/surface_files.py:116-125`), so a removal callback runs while the
  caller's session is still open, after the removal's own commit. A slow callback holds that
  session (RISK-11).

### D-5 `rp_derived` may sit on a file class (DEC-2, the owner's answer 3)

- `rdf_persistence/model/rp_core.yaml`, `rp_derived`: the description gains "On a file class (a
  served root that is or derives from `StoredFile`, or an `is_a` ancestor of one) it names the
  filled slots: the slots a fill hook answers on an upload and a replacement of the bytes; a
  document may not name them."
- `G/checks/hard/classes.py`, `_derived_problems`: the placement problem is yielded only when the
  class is neither in `written` nor a served file class, a member of its family or an `is_a`
  ancestor of one. The set is built beside `_client_written`, from `served_roots(view)` filtered by
  `is_stored_file`, with `_family_names` and `_ancestor_names`. The message becomes
  `"{tag}: {text!r} is on a class that is neither a client-written served root, a file class nor
  an ancestor of one"`. `_bad_derived_slot` is unchanged:
  an unknown slot, the identifier, an `internal` slot (so `file_key`) and a bookkeeping slot stay
  refused.
- `G/components/properties.py`, `shown_properties`: for a file class, `read_only` also holds the
  JSON names of `derived_slots(view, name)`. In OpenAPI a `readOnly` property that is `required`
  is required in an answer only, so a required filled slot needs no other change. A class that is
  no file class keeps today's component.
- The SHACL hints need no change (C-7). The TypeScript generator and the typed client template are
  **not** changed: the upload's document is an untyped `object`, and the generic form already
  drops the keys whose hint is read-only (`rp_react/form.tsx:136`).

### D-6 What a fill hook is and what start-up checks (DEC-3)

```python
FileFill = Callable[
    [str | None, str, bytes, Graph | None],
    Mapping[str, Any] | Awaitable[Mapping[str, Any]],
]
"""A fill hook: called with (file name, stored media type, bytes, the parsed graph of a class that
loads one, else None); it answers the values of the class's filled slots by JSON name."""
```

- `install_service(…, file_fills: Mapping[str, FileFill] = {})`, placed after `after_removal`.
  `FileFill` is exported from `rdf_persistence` beside `FileValidator` (one new public name).
- `FileHooks.__init__` gains `fills: Mapping[str, FileFill] = {}` and first makes `served` a tuple
  (trap: `install_service` passes a generator, which the existing `reachable` set would exhaust).
  **Names.** `derived_slots` (`rdf_persistence/schema/services/schema_families.py:117`) answers
  the slots' model names, own and inherited through `is_a`. Everything outside `FileHooks` works
  with JSON names (`json_name(slot)`, `schema_annotations.py:75`: the alias, else the name, in
  snake case): the document's keys, the hook's answer, `Documents.slot_predicates`, GraphQL's
  `out_name`. So `FileHooks` turns them once: `slots` below, and `filled(cls)`, are
  `tuple(json_name(view.induced_slot(s, R)) for s in derived_slots(view, R))`, and no other module
  calls `derived_slots` for a file class.

  For each served file class `R` with those `slots`, it raises `ValueError`:
  1. `slots` and no `fills[R]`: `"{R}: no fill hook fills {slots}"`;
  2. a slot of `slots` is a service slot, or carries `toolkit_filled`
     (`flag(slot, RpAnnotation.TOOLKIT_FILLED)`, the test of `toolkit_filled_predicates`,
     `rdf_persistence/schema/services/served_structure.py:117`; the parser would refuse the hook's
     value as the client's): `"{R}: {slot} is set by the service and cannot be a filled slot"`;
  3. a slot of `slots` holds its values (`is_held`, `schema_families.py`): `"{R}: the filled slot
     {slot} holds its values; a filled slot holds plain values or references"` (a document change
     keeps a filled slot as the root's own statements, D-8);
  4. a concrete class `K` of `family(view, R, concrete=True)` has other filled slots than `R`:
     `"{K}: its filled slots differ from those of {R}, the class it is served as"` (the hook and
     the refusal follow the route's class, a stored member may be of `K`);

  and for each key of `fills`: `ValueError` `"file_fills names {key}, which is no served file
  class that names filled slots (rp_derived)"` when it is no served file class or `slots` is empty;
  `TypeError` `"file_fills of {key} is not callable"`. The order is: every key of `fills` first
  (so a wrong key is reported whatever else is missing), then checks 1 to 4 per served file class
  in the order of `served`, each class's checks in the order 2, 3, 4, 1.
- **A served file class that derives from another served file class** (`Scan` under
  `CatalogueFile`, the shape of `T/test_graphql_files.py:459`) is a served file class of its own
  and a concrete member of its parent's family. It inherits the parent's filled slots and, by
  check 4, can name no other; by check 1 it needs a hook under its own key (the same function may
  be given twice). The hook of a write is the hook of the route's class: a replacement of a stored
  child through the parent's route runs the parent's hook. Not handled further (RISK-10).
- `FileHooks.filled(cls) -> tuple[str, ...]`: the JSON names above when `cls` is a file class,
  else `()`. `FileHooks.has_fill(cls)`: whether `fills` has `cls`.
- `async FileHooks.fill(cls, name, media_type, content, graph) -> dict[str, Any]` calls the hook as
  `_run` calls a validator (a plain function in a worker thread, an awaitable awaited;
  `InvalidBody` and `RuleRefusal` pass; any other exception is
  `RuntimeError("file fill hook {label} raised {type}")`, chained). An answer that is no
  `Mapping`, that has a key outside `filled(cls)`, or that `json.dumps` cannot write (a `date`, a
  `Decimal`, a `set`: `fill` calls `json.dumps(answer)` and catches its `TypeError` and
  `ValueError`), is
  `TypeError("file fill hook {label} answers the filled slots {slots} as JSON values; its answer
  {fault}")`, where `fault` is "is no mapping", "names another slot" or "holds a value JSON cannot
  hold". Neither text quotes the answer or the hook's error, which come from the file's content and
  may reach the server's log with the 500. The chained error keeps its own text there, as a
  validator's does: the how-to says that it quotes no content.
  `fill` returns the answer without the keys whose value is `None`. The hook answers JSON values: a
  date as its ISO text, as a client's document would hold it.
- The answer is the whole set: a filled slot the answer leaves out, or answers `None` for, is
  empty after the write.
- A kit built without `install_service` has no fill hook and runs none, as it runs no validator
  today; `filled(cls)` still answers, so a document naming a filled slot is refused there too.
  For such a kit a class's optional filled slot therefore stays empty, and an upload to a class
  with a required filled slot is 422. That is the stated behaviour: an application that names
  filled slots calls `install_service`, which checks the hook is there. INV-2 is worded for a
  service installed with `install_service`.

### D-7 The upload calls the hook and stores its answer in the document (DEC-3, DEC-4)

In `FileUpload._store`, with `kind = str(cls.name)` and `filled = self._file_hooks.filled(kind)`:

1. The file is read whole when the class loads a graph, has validators **or has a fill hook**.
2. Validators, as today.
3. `refuse_service_slots(document, filled)`: the function gains a second argument
   `filled: Iterable[str] = ()` and raises `InvalidBody(f"{slot} is filled from the file's bytes
   and may not be in the document")` for a filled slot, after the service slots.
4. When the class has a fill hook:
   ```python
   body = self._documents.plain_body(document)  # InvalidBody: the document is no JSON object
   parsed = await parse_graph(content, rdf_format) if rdf_format else None  # InvalidGraph, as the write raises it
   answer = await self._file_hooks.fill(kind, name, media_type, content, parsed)
   document = json.dumps({**body, **answer}).encode()
   ```
5. The rest is unchanged: the aggregate is parsed and validated from `document` (a new upload
   before the bytes are put, a replacement inside the write session), so the filled values are in
   the one commit of the upload.

Nothing is put before step 4 ends, so a refusal or a failure of the hook leaves neither a blob nor
an aggregate, and a replacement leaves the earlier bytes and values (INV-3). A replacement writes
the new document whole (`replace_graph`), so the earlier filled values are gone.

Traps:

- A value the hook answers is read as a client's would be. A value the shapes refuse, or a
  required filled slot the answer leaves out, is `InvalidBody` (422) naming the slot, though the
  fault is the hook's. Accepted: telling the two apart needs a second validation (RISK-6). The
  same holds for an answer so large that the merged document passes the parser's node limit
  (`S/plain_bodies.py:84-102`): 413, as for a client's oversized document.
- `parse_graph` runs a second time inside the write session (C-5). The hook's graph is its own
  copy: its blank nodes are not the stored graph's.

### D-8 A document change keeps the filled slots (DEC-2)

- `FileUpload.change_document`: `refuse_service_slots(document, filled)` and
  `keeping=self._documents.slot_predicates(cls, filled)` passed to `FileWrite.change_document`.
- `FileWrite.change_document(…, keeping: Sequence[URIRef] = ())` passes it to
  `_kept_values(found, iri, keeping)`, which keeps the root's statements of those predicates beside
  the service slots and the file key. `cls` gives the right predicates for a stored member of a
  derived class because of start-up check 4 of D-6.
- No fill hook runs: the bytes did not change (No-gos).

### D-9 GraphQL leaves the filled slots out (RISK-2)

- `E/graphql_mutations.py`: `_file_patch(inputs, cls, filled)` drops the fields whose `out_name`
  is a service slot **or in `filled`**; `_file_writes_of` gains the parameter `filled` and its
  caller at line 97 passes `kit.file_hooks.filled(str(cls.name))` (JSON names, D-6).
- `E/surface_files.py`, `change_file_document`: the third argument of `changed_document`
  (`not_sent`) becomes `_NOT_SENT | frozenset(kit.file_hooks.filled(str(cls.name)))`, so the stored
  document is sent back without the filled slots, and `require_sendable` measures it without them,
  as the body a REST client would send. A filled slot named in `set` cannot occur: the patch type
  has no such field.

### D-10 Tests use a copy of the toy schema

No committed fixture schema gains a filled slot: every test of `tests/` that starts the toy would
then need a fill hook, and the goldens would move. The stage-2 tests build a copy of the toy
library whose `CatalogueFile` carries `rp_derived: label description` (two filled slots, one of
them required, on the class that loads a graph), with `scans_with` of
`T/graphql_files.py` (the pattern of `derived_schema`, `T/test_write_forms.py:20`), and start
`ToyService(schema=<copy>, file_fills=…)`. The models are the committed generated ones: the copy
adds no slot.

## Invariants

Drawn by the planning session from the issues and the spec (`inputs/qa.md`, I-1 to I-5) and
confirmed by the owner on 2026-12-29, shown in plain words: "Yes, all five".

Write paths of a file: *create* is an upload; *update* is a document change (REST `PUT`, GraphQL
`update<T>`); *replace* is a replacement of the bytes; *delete* is a removal through the kit;
*bulk or import* is a restore, a migration and the transaction routes (which refuse a file class,
`E/transaction_routes.py:140`); *internal* is a session used directly, a cascade and a tenant's
deletion. "none" means the path cannot break the row.

| Id | Invariant | Kind | Example (holds; breaks) | Create | Update | Replace | Delete | Bulk or import | Internal | Home | Test per path |
|---|---|---|---|---|---|---|---|---|---|---|---|
| INV-1 | The answer of a file write names the stored version: nothing writes the aggregate between the write's commit and its answer | history | one commit fills the slots; a callback writes them in a second commit | D-7 | none (no fill) | D-7 | none | none (no kit file call) | none | service (`FileUpload._store`) | create, replace: task 2.4 a) and d) |
| INV-2 | A filled slot of a file written through the kit of a service installed with `install_service`, since its class named the slot, holds what the fill hook answered for the bytes stored now | state | an upload sets it and a document change keeps it; a document sets or clears it | D-7 | D-8, D-9 | D-7 | none | not guarded: the No-go on writes outside the kit's file calls, RISK-1 | not guarded: the No-go on writes outside the kit's file calls | service (`FileUpload`, `FileWrite._kept_values`) | create: 2.4 a); update: 2.5 a) to c), 2.6 a) and b); replace: 2.4 d) |
| INV-3 | A refused or failed fill leaves neither a new blob nor a changed aggregate | history | the hook raises and the store is as before; the bytes are put and the write fails later | D-7 | none | D-7 | none | none | none | service (`FileUpload._store`) | create: 2.4 e) to g); replace: 2.4 h) |
| INV-4 | An application that registers no `after_removal` and no `file_fills` and whose file classes have no `rp_derived`, own or inherited, gets the calls it got, with the same values in the slots that existed, in the same order | history | `after_commit` runs once per upload, replacement and document change and never for a removal; it runs for a removal | D-3 | D-3 | D-3 | D-4 | none | none | service (`KitFiles`) | create, update, replace: the unchanged tests of `T/test_after_commit.py`; delete: `test_tc_2_5d`, unchanged |
| INV-5 | A callback never changes the answer of the write it follows | history | a callback raises and the answer is 204; the answer is 500 | existing | existing | existing | D-4 | none | none | service (`tell_committed`) | create: `test_tc_2_5c`, unchanged; update, replace: 1.2 d); delete: 1.4 d) |

## Error matrix

| # | Case | Outcome | Decision |
|---|---|---|---|
| 1 | A replacement or a document change commits, the class has an `after_commit` callback | The callback's record has `previous`, the model of the earlier aggregate | D-2, D-3 |
| 2 | An upload commits | `previous` is `None` | D-3 |
| 3 | The earlier aggregate does not decode | `previous` is `None`, a warning with step `previous-undecoded`, the callback runs, the answer is unchanged | D-3, RISK-5 |
| 4 | A removal commits, the class has `after_removal` callbacks | Each is called once with `change=remove`, `version` the removed version, `previous` the removed aggregate; no `after_commit` callback | D-4 |
| 5 | A removal is refused (404, 409, in use) | No callback | D-4 |
| 6 | A removal of an aggregate that is no served class, or no file class, through `remove_with_files` | Removed as today, no callback | D-4 |
| 7 | A callback of either kind raises | Warning `after-commit-failed`, the next callback runs, the answer is unchanged | D-3, INV-5 |
| 8 | `after_removal` names a class that is no file class of a served root, or holds a non-callable | `install_service` raises `ValueError` or `TypeError` naming it | D-4 |
| 9 | A served file class names filled slots and has no fill hook; a fill hook's key names none; a filled slot is a service slot, is `toolkit_filled` or holds its values; a family member's filled slots differ | `install_service` raises `ValueError` with the message of D-6 | D-6 |
| 10 | A `document` names a filled slot: upload, replacement, document change over REST | 422, "… is filled from the file's bytes and may not be in the document"; nothing stored or changed | D-7, D-8 |
| 11 | The fill hook raises `InvalidBody` or `RuleRefusal` | 422, or the refusal's own problem; neither blob nor aggregate | D-7, DEC-4 |
| 12 | The fill hook raises anything else, answers no mapping, answers a slot that is not filled, or answers a value JSON cannot hold | 500 (`RuntimeError` or `TypeError` naming the hook); neither blob nor aggregate | D-6, D-7 |
| 13 | The hook answers a value the shapes refuse, or leaves out a required filled slot | 422 naming the slot; neither blob nor aggregate (a replacement: the earlier ones stay) | D-7, RISK-6 |
| 14 | The bytes of a graph class with a fill hook do not parse | 422 (`InvalidGraph`), as today, raised before the hook | D-7 |
| 15 | The document of an upload to a class with a fill hook is no JSON object | 422 (`InvalidBody` of `plain_body`), before the hook | D-7 |
| 16 | A document change of a file with filled slots | The stored values stay; no hook runs | D-8 |
| 17 | GraphQL `update<T>` of such a file | The patch type has no field for a filled slot; the change keeps the stored values | D-9 |
| 18 | A kit used without `install_service` | No hook and no callback, as today; a document naming a filled slot is still 422; an optional filled slot stays empty, an upload to a class with a required one is 422 | D-6 |
| 19 | The hook's answer makes the merged document pass the parser's node limit | 413, as a client's oversized document; neither blob nor aggregate | D-7, RISK-6 |
| 20 | A file class inherits `rp_derived` from an `is_a` ancestor it shares with a client-written root (legal before this change) | The slots are its filled slots: `install_service` raises row 9's "no fill hook" until a hook is registered | D-6, RISK-12 |
| 22 | A filled slot is one the access policy freezes for the uploader (`rdf_persistence/access/services/commit_slots.py:55-65`, `guard_slots.py:135-146`) | The hook's value is written as the caller's: the commit check answers 403 as it does for a client's value; neither blob nor aggregate stays (the owner, 2026-12-29; test: task 2.6 d)) | D-7, RISK-13 |
| 21 | A served file class derives from another served file class | It needs a hook under its own key and names no other filled slot; a write through the parent's route runs the parent's hook | D-6, RISK-10 |
| 23 | The commit of an upload, a replacement, a document change or a removal stays unconfirmed (`CommitUnconfirmed`, 503) | No callback of either kind, though the change may be stored. The filled values are in the same commit, so they are stored with the file or not at all. The new blob is kept when a stored aggregate names it or that cannot be read; after a removal the blob is left to the sweep. When the second check confirms the commit, the callbacks run as usual. No new branch, so no test of its own: the error leaves before `_committed`, as in row 5 | D-3, D-4, RISK-4 |

## Risks

- **RISK-1** Files stored before a class names its filled slots keep what those slots held until
  their bytes are replaced. Accepted (No-gos).
- **RISK-2** A client that sends back a whole document it read is refused once the class names
  filled slots. The application chooses it; D-9 and the form hints cover GraphQL and the generic
  form. The typed client is **not** covered: its upload takes an untyped document, so nothing
  tells its user at compile time (C-7; the shaping session's reason for the owner's answer 3
  assumed it would, `evidence/decisions-log.md`). Accepted by the owner (2026-12-29), with the how-to's warning.
- **RISK-3** A class with a fill hook and `rp_load_as_graph` parses its bytes twice per upload, at
  most the class's file limit each. Accepted until an application measures it; the upgrade is a
  parsed graph passed into `Session.load_graph`.
- **RISK-4** A callback is lost when the process stops between the commit and the call, or when the
  commit stays unconfirmed (row 23), and a file that goes by a cascade or with its tenant calls no
  removal callback (No-gos).
- **RISK-5** An earlier aggregate that does not decode gives `previous = None` with a warning; the
  callback cannot tell it from an upload except by `change`.
- **RISK-6** A wrong value from a fill hook is answered as the client's fault (422). The message
  names the slot, which the client did not send.
- **RISK-7** Stage 1 edits `rp_api_entrypoints.yaml` and stage 2 edits `rp_core.yaml` and two
  generator modules: all are inputs of generated manifests, so each such task regenerates, and the
  manifests are shared with every change that regenerates (`tasks.md`, Shared files).
- **RISK-8** A file class that is also a concrete descendant of a client-written served root is in
  both families: it needs a write transformer (today's check) and a fill hook. Not handled; no
  schema of the tests has one.
- **RISK-9** The GitNexus index was not refreshed by the planning session (the reindex is the
  lead's). The `Impact` lines of `tasks.md` come from grep at `86202132d`; the lead runs `impact`
  at each stage's start.

- **RISK-10** A served file class under another served file class can name no filled slot of its
  own, and a write of a stored child through the parent's route runs the parent's hook (D-6). No
  application has asked for more; the start-up message names the class.
- **RISK-11** A removal callback runs inside the route's open session (D-4); a slow one holds it.
  The how-to says a callback hands long work on.
- **RISK-12** The one case where an application that changes nothing stops starting: a file class
  that already inherits `rp_derived` from an ancestor it shares with a client-written root (row
  20). Today that annotation only sets the form hint for the file class. The start-up error names
  the class and the slots; the changelog entry of task 2.7 says it. Accepted by the owner (2026-12-29): "the error says
  what to do".
- **RISK-13** The hook's values are written with the uploader's rights (row 22): a filled slot
  that a slot policy freezes for the uploader refuses the upload with 403. The owner's decision
  (2026-12-29): that is the answer, and the how-to says it. It was read from the commit check, not
  run, so task 2.6 d) proves it. A document change by such a caller is expected to pass, because
  the kept value equals the stored one (D-8; read, not run, not tested).

## Open Questions

None. The owner answered the four questions of the PLAN on 2026-12-29 (`inputs/qa.md`, second
round):

- **Q-1** INV-1 to INV-5 are right: "Yes, all five".
- **Q-2** The typed client gives no compile-time sign that a filled slot may not be sent: accepted,
  with a warning in the documentation (RISK-2).
- **Q-3** An inherited `rp_derived` stops the start-up until a hook is registered: accepted, "the
  error says what to do" (row 20, RISK-12).
- **Q-4** A filled slot the uploader may not write: the upload is refused with 403, the
  documentation says so, and one test proves it (row 22, RISK-13, task 2.6 d)).
