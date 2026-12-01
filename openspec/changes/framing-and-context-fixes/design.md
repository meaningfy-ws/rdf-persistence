# Design: framing-and-context-fixes

> Derives from: EPIC `framing-and-context-fixes` ([proposal.md](proposal.md)), #640, #612.
> Decisions DEC-1 to DEC-10 (proposal); code anchors: [inputs/code-facts.md](inputs/code-facts.md).

## Context

#640: pyld's module caches race in worker threads ([evidence/reproduction-640.md](evidence/reproduction-640.md)).
#612: the last slot claiming `id` wins the term ([evidence/root-cause-612.md](evidence/root-cause-612.md)).

## Goals / Non-Goals

**Goals:** no library pyld call runs while another does; an identifier's term is `"@id"` in every
generated context, whatever the order. **Non-Goals:** the proposal's No-gos.

## Decisions

### D-1
`persistence/services/jsonld.py`: `_PYLD = threading.Lock()` and `expand(document, options)`,
`to_rdf(document, options)`, `from_rdf(dataset, options)`, `frame(document, frame, options)`, each
`with _PYLD: return jsonld.<name>(...)` (`from pyld import jsonld`, looked up at call time for T3's
spy). `triples_of` calls them; `documents.py` imports `from rdf_persistence.persistence.services
import jsonld` instead of pyld, its call lines unchanged. A `Lock`: no mirror calls another.

### D-2
`tests/pyld_race.py`: `tiny_pyld_caches(monkeypatch)` asserts `pyld.jsonld` has
`_inverse_context_cache` and `_resolved_context_cache`, then sets both to `LRUCache(maxsize=2)`;
`race(work, threads=8, calls=100) -> list[BaseException]` starts on `threading.Barrier(8,
timeout=30)`, joins with `timeout=60`, returns each raised exception and a live thread as
`TimeoutError` (DEC-4). No sleep.

### D-3
`ToolkitContextGenerator._identifier_terms` (`cached_property`): the terms of every slot in
`self.schema.slots` with `identifier: true`, slot_usage copies included (`CommitMarker_id`, a copy
of `id`, has the term `id`). One `_slot_term(slot)`, used by `visit_slot` and `_term_name`:
`t = underscore(_term_of(alias or name, slot))`; `t` when `slot.identifier`, when `t` is not an
identifier term, or when the slot is a slot_usage copy (`usage_slot_name` set: the stock writes no
term for a non-identifier copy, for example `WriteResult_result_id`); else, when
`underscore(slot.name)` is an identifier term, `SchemaGenerationError("slot <name>: its name is
the identifier's JSON-LD term '<t>'; rename it")`; else `underscore(slot.name)` (DEC-5, DEC-6).

### D-4
Regenerated, against develop: the API `context.jsonld` and the toy services
`tests/fixtures/library/services/generated/context.jsonld` (its schema imports the API schema)
each add `"operation_id": {"@id": "operationId"}` and `"result_id": {"@id": "resultId"}`, `"id"`
staying `"@id"`; and the input hashes of the `rp-manifest.json` files. Nothing else.

### D-5
`framed_body` calls one sync `_plain_framed(graph, kind, minted)` through `anyio.to_thread`:
`frame`, drop `@context`, `_without_languages`, `_without_ids`. `_without_ids`' per-node
`expand_iri` then waits in a worker, never on the loop (DEC-9). The loop keeps two pyld calls:
`expand_iri` per listing filter value and `_unknown` on a refused key (DEC-3).

### D-6
`.importlinter` `pyld-only-through-the-jsonld-module`: source `rdf_persistence`, forbidden `pyld`,
`allow_indirect_imports = True`, ignore `rdf_persistence.persistence.services.jsonld -> pyld`, as
`sparql-parser-only-through-the-wrappers` (DEC-2).

### D-7
`CHANGELOG.md` *Unreleased* → *Fixed*, two entries (DEC-7). `architecture/api.adoc`: pyld only
through `persistence/services/jsonld.py`, one call at a time, and a consumer calling pyld in the
same process uses that module's functions (DEC-10). `architecture/generation.adoc`, the
`jsonld_context.py` row: the identifier's term rule.

## Algorithm / approach

Worked example, #612. The API schema visits `operation_id` (alias `id`), `result_id` (alias
`id`), `WriteResult_result_id` (copy), `id` (identifier). Today the last writer of `id` wins.
After D-3: `operation_id` → `operationId`, `result_id` → `resultId`, the copy writes nothing,
`id` → `"@id"`, in any order.

Worked example, #640. Two threads insert into a full inverse cache, both evict the same key, the
second gets `KeyError`. After D-1 the second call starts when the first returns.

Idempotency: nothing is written; a retried request is unaffected.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Replace pyld's private caches in the library | Lock around its public functions | Private names move; locked caches were 5 to 7 times slower |
| Hold the lock across `triples_of` or `frame` as a whole | Per pyld call | rdflib work needs no lock |
| `"id": "@id"` in `end_schema` | D-3 | The batch slots would lose their terms |
| A `sleep` or retry in the race test | Barrier, shrunk caches | Slow and still flaky |

## Error matrix

| Failure | Detected by | Response | Test |
|---|---|---|---|
| Two threads call pyld at once | the lock | the second waits | T1, T2, T5 |
| A module imports `pyld` | `make check-architecture` | fails | T4 |
| A mirror calls a mirror (deadlock) | review, T3 | forbidden by D-1 | T3 |
| pyld raises in a mirror | `with` releases | error reaches the caller as today | `test_jsonld_adversarial.py` |
| A race thread never ends | `join(timeout=60)` | `TimeoutError`: red, no hang | T1 |
| pyld renames its caches | D-2's assert | fails naming it | T1 |
| A slot aliased like an identifier's term | D-3 | term = slot name | T6 |
| Its slot_usage copy | D-3 | writes no term | T6 |
| A non-identifier slot named like it | D-3 | `SchemaGenerationError` | T7 |
| No identifier, alias `id` | D-3 | `id` stays that slot's | T8 |
| `_term_name` disagrees with `visit_slot` | one `_slot_term` | scoped term follows | T6 |

## Risks / Trade-offs

| Id | Risk | Likelihood | Impact | Response |
|---|---|---|---|---|
| RISK-1 | Reads queue on the lock | high | low: +25 % wall in the probe | accept |
| RISK-2 | The loop waits for one pyld call per filter value or refused key (D-5) | medium | low: median 2.1 ms, max 19 ms, measured with 0.24 ms frames | accept; re-open on a measured stall |
| RISK-3 | pyld renames the caches the test shrinks | low (pinned) | race test errs | mitigated: D-2 |
| RISK-4 | Free-threaded Python | low | no real parallelism | accept |
| RISK-5 | A consumer relied on `id` = `resultId` | very low | its JSON-LD reads change | accept; CHANGELOG |
| RISK-6 | Consumer code calls pyld itself in the same process | low: the first consumer imports none | races the toolkit's calls | mitigated: D-7 documents the module (DEC-10) |

## Tests

| Id | Tier, file | Proves |
|---|---|---|
| T1 | unit, `tests/unit/persistence/test_jsonld_threads.py` | `race(triples_of(book body))` is `[]` with tiny caches (red today) |
| T2 | unit, `tests/unit/api/test_documents_threads.py` | `race(Documents.frame(book))` and `race(framed_body(book JSON-LD))` are `[]` (red today) |
| T3 | unit, T1's file | each mirror runs pyld with `_PYLD.locked()` (spy), four cases; `_plain_framed` runs off the loop |
| T4 | unit, `tests/unit/tooling/test_import_contracts.py` | D-6 refuses `pyld` in a scratch `api.services` module, accepts it in `persistence.services.jsonld` |
| T5 | feature, `tests/feature/test_concurrent_reads.py` | [features/concurrent_reads.feature](features/concurrent_reads.feature) |
| T6 | feature, `tests/generator/feature/test_context_identifier_term.py` (pytest-bdd `scenarios(...)`) | `id` stays `"@id"`, the slot's term is its name: both orders, multivalued in one class, a class narrowing it by slot_usage |
| T7 | same | identifier `iri` aliased `id`, slot named `id`: `SchemaGenerationError` naming `id` |
| T8 | same | no identifier, alias `id`: `id` is that slot's term |
| T9 | integration, `tests/generator/integration/test_generated_artefacts.py` | committed API, toy services, core and toy contexts map `id` to `"@id"`; the first two map `result_id`, `operation_id` |

No existing test moves or is rewritten. T6 to T8 are the scenarios of
[features/context_identifier_term.feature](features/context_identifier_term.feature).

## Open Questions

None: DEC-1 to DEC-10 and RISK-1 to RISK-6 decided by the owner on 2026-12-01, as recommended ([tasks.md](tasks.md#open-issues)).
