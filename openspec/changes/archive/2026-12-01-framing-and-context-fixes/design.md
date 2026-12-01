# Design: framing-and-context-fixes

> Derives from: EPIC `framing-and-context-fixes` ([proposal.md](proposal.md)), #640, #612.
> Decisions DEC-1 to DEC-12 (proposal; DEC-3 and DEC-9 withdrawn by the re-plan of 2026-12-01);
> code anchors: [inputs/code-facts.md](inputs/code-facts.md).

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
import jsonld` instead of pyld, its `from_rdf` and `frame` call lines unchanged. A `Lock`: no
mirror calls another. A fifth locked entry, `term_map` (D-8), is internal: not part of DEC-10's
supported path.

### D-2
`tests/pyld_race.py`: `tiny_pyld_caches(monkeypatch)` asserts `pyld.jsonld` has
`_inverse_context_cache` and `_resolved_context_cache`, then sets both to `LRUCache(maxsize=2)`;
`race(work, threads=8, calls=50) -> list[BaseException]` (50 as the recorded probe, re-plan
Q-16; an async work runs on one event loop per thread, never one per call) starts on `threading.Barrier(8,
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
staying `"@id"`; and the input hashes of the `rp-manifest.json` files. Nothing else from D-3.
D-9 adds its own: `rp_persistence_rows.yaml` and the rows package it generates
(`rp_persistence_rows.py`, `context.jsonld`, `shapes.ttl`, `rp-manifest.json`).

### D-5
*Withdrawn (DEC-9 withdrawn).*

### D-8
`persistence/services/jsonld.py`: `TermMap`, a frozen dataclass of `terms` (term → IRI, `None`
for a term mapped to null), `prefixes` (each term pyld marks usable as a prefix → its IRI) and
`vocab` (`@vocab` or `None`), indexes read from pyld (P-0007). `term_map(context) -> TermMap`:
under `_PYLD`, `processor = JsonLdProcessor()`, then
`processor.process_context(processor._get_initial_context(LOADER), context, LOADER)` (`LOADER`,
the module's loader that refuses remote contexts), then reads `mappings` (`@id`, `_prefix`) and
`@vocab` (RISK-7). Two pure methods restate pyld 3.3.0's `_expand_iri` for the toolkit's two
cases (DEC-11, DEC-12):
- `expand_id(text) -> str` (an `@id` value, no base): `prefix:suffix` (colon after the first
  character) whose prefix is in `prefixes`, prefix not `_`, suffix not starting `//` → the
  prefix's IRI + suffix; anything else (a keyword included) → `text` as written.
- `expand_key(key) -> str | None` (a property key): a JSON-LD keyword → itself; any other
  `@` + letters → `None`; a term → its IRI (a keyword such as `@id` for `id`, or `None`);
  `prefix:suffix` → `key` when the prefix is `_` or the suffix starts `//`, the expansion when
  the prefix is in `prefixes`, `key` when it is an absolute IRI; else `vocab` + key when there
  is a vocab; else `None`. `_unknown` takes a result that is `None` or a keyword as no predicate.
`Documents` builds its `TermMap` once in its constructor; `expand_iri(text)` returns
`self._terms.expand_id(text)`, with no `try` (no pyld, nothing to swallow); `_unknown` reads
`self._terms.expand_key(key)` and keeps its two refusal messages. Neither calls pyld, so nothing
waits on the loop and a race can no longer turn into a silent wrong answer.

### D-9
*Delivery decision (the lead, 2026-12-01; `make check-all` finding F-1).* The model guard
(`test_model_guard.py`, Principle 2, P-0007, P-0011) refuses D-8's hand-written `TermMap`
dataclass: it holds plain data, so it is declared in LinkML. `rp_persistence_rows.yaml` (the
persistence services' models that are not served) gains `TermDefinition` (`term`, the identifier;
`iri`, optional; `usable_as_prefix`, boolean) and `TermMap` (`term_definitions`, multivalued,
inlined as a dict keyed by term; `vocab`, optional). `expand_id(terms, text)` and
`expand_key(terms, key)` become functions of `jsonld.py`, their rules unchanged; T3 and T10 keep
their cases, renamed calls only.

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
| Two threads call pyld at once | the lock | the second waits | T2, T3, T5 |
| A module imports `pyld` | `make check-architecture` | fails | T4 |
| A mirror calls a mirror (deadlock) | review, T3 | forbidden by D-1 | T3 |
| pyld raises in a mirror | `with` releases | error reaches the caller as today | `test_jsonld_adversarial.py` |
| A race thread never ends | `join(timeout=60)` | `TimeoutError`: red, no hang | T2 |
| pyld renames its caches | D-2's assert | fails naming it | T2 |
| A slot aliased like an identifier's term | D-3 | term = slot name | T6 |
| Its slot_usage copy | D-3 | writes no term | T6 |
| A non-identifier slot named like it | D-3 | `SchemaGenerationError` | T7 |
| No identifier, alias `id` | D-3 | `id` stays that slot's | T8 |
| `_term_name` disagrees with `visit_slot` | one `_slot_term` | scoped term follows | T6 |
| `TermMap` disagrees with pyld (a rule restated wrong, or pyld upgraded) | T10, against the locked `expand` on the domain contexts | fails naming the value | T10 |
| A context pyld cannot process (today the API and toy services contexts: `invalid scoped context` on `content_type`) | `term_map` raises | `Documents` fails at build instead of at its first frame (RISK-8) | none: no `Documents` loads them |
| pyld's processed context changes shape (`mappings`, `_prefix`) | `term_map` raises on a missing key | `Documents` fails at build, not per request | T10 |
| A value no prefix expands (`zz:x`, `_:b0`, `http://x`, a bare word) | `expand_id` | returned as written, as pyld does | T10 |
| `expand_iri` or `_unknown` reaches pyld on a request | spy | forbidden by D-8 | T3 |

## Risks / Trade-offs

| Id | Risk | Likelihood | Impact | Response |
|---|---|---|---|---|
| RISK-1 | Reads queue on the lock | high | low: +25 % wall in the probe | accept |
| RISK-2 | *Retired (D-8).* | — | — | — |
| RISK-7 | `term_map` reads pyld internals (`_get_initial_context`, `mappings`, `_prefix`) that a pyld release may change | low (pinned `pyld==3.3.0`) | an upgrade breaks `Documents` at build, or the restated rule drifts | mitigated: T10 compares with pyld's own `expand` on the domain contexts; the pin makes an upgrade deliberate |
| RISK-8 | A consumer's `Documents` context pyld cannot process: the service now fails at start, not at its first frame | low (a `Documents` loads a domain context; unverified for consumers) | a service that never frames stops starting | accept: failing at start is the earlier, clearer failure; CHANGELOG names it |
| RISK-3 | pyld renames the caches the test shrinks | low (pinned) | race test errs | mitigated: D-2 |
| RISK-4 | Free-threaded Python | low | no real parallelism | accept |
| RISK-5 | A consumer relied on `id` = `resultId` | very low | its JSON-LD reads change | accept; CHANGELOG |
| RISK-6 | Consumer code calls pyld itself in the same process | low: the first consumer imports none | races the toolkit's calls | mitigated: D-7 documents the module (DEC-10) |

## Tests

| Id | Tier, file | Proves |
|---|---|---|
| T1 | *Dropped (owner, 2026-12-01): red 1 run in 10; T3 proves `triples_of`'s calls take the lock.* | — |
| T2 | unit, `tests/unit/api/test_documents_threads.py` | `race(Documents.frame(book))` is `[]` with tiny caches, a fresh `Documents` (red today, 10 runs in 10). The `framed_body` case is dropped (owner): its pyld call is this frame; T5 covers it end to end |
| T3 | unit, `tests/unit/persistence/test_jsonld_threads.py` | a spy wraps `pyld.jsonld.expand`, `to_rdf`, `from_rdf`, `frame` and `JsonLdProcessor.process_context` and records `_PYLD.locked()` per call: each of the four mirrors and `term_map` runs its pyld call locked (five cases), and `triples_of` makes locked calls only; `Documents.expand_iri` and `Documents._unknown` on a built `Documents` make zero calls across all five (two cases) |
| T10 | unit, `tests/unit/persistence/test_jsonld_terms.py` | on `tests/fixtures/library/domain/generated/context.jsonld` and `rdf_persistence/core/domain/generated/context.jsonld` (domain contexts, the kind a `Documents` loads), for every term, `<prefix>:x` for every prefix, and `zz:x`, `_:b0`, `<prefix>://x`, `http://x.org/a`, `plain`: `expand_id(v)` equals `expand({"@context": c, "@id": v, PROBE: "x"})[0]["@id"]` and `expand_key(k)` equals the one key of `expand({"@context": c, k: 0})`'s node, or `None` when the node is empty; the keywords and terms mapped to a keyword (`@id`, `@type`, `id`, `type`) and `@foo` assert D-8's rule directly (pyld raises or drops them). One parametrised table |
| T4 | unit, `tests/unit/tooling/test_import_contracts.py` | D-6 refuses `pyld` in a scratch `api.services` module, accepts it in `persistence.services.jsonld` |
| T5 | feature, `tests/feature/test_concurrent_reads.py` | [features/concurrent_reads.feature](features/concurrent_reads.feature) |
| T6 | feature, `tests/generator/feature/test_context_identifier_term.py` (pytest-bdd `scenarios(...)`) | `id` stays `"@id"`, the slot's term is its name: both orders, multivalued in one class, a class narrowing it by slot_usage |
| T7 | same | identifier `iri` aliased `id`, slot named `id`: `SchemaGenerationError` naming `id` |
| T8 | same | no identifier, alias `id`: `id` is that slot's term |
| T9 | integration, `tests/generator/integration/test_generated_artefacts.py` | committed API, toy services, core and toy contexts map `id` to `"@id"`; the first two map `result_id`, `operation_id` |

No existing test moves or is rewritten. T6 to T8 are the scenarios of
[features/context_identifier_term.feature](features/context_identifier_term.feature).

## Open Questions

None ([tasks.md](tasks.md) l.12-15, and its Open issues).

## Delivery decisions

The lead's, 2026-12-01, for the owner to validate (R-0007).

- **F-1** (first `make check-all`, Critical: one test red): the model guard refused a hand-written
  `TermMap`. Fixed by D-9.
- **Light chores** (lead-fixed): C-1 (checker) = W5 (review), D-4 and the Verification line did not
  name D-9's rows files; S6 (review), the `.importlinter` comment said the module keeps pyld off
  the event loop: it serialises it.
- **Under the floor** (review, no Critical; not fixed, one-line follow-ups):
  - W1: `_KEYWORDS` in `jsonld.py` differs from pyld 3.3.0's list (has `@prefix`; lacks `@default`,
    `@embed`, `@explicit`, `@first`, `@omitDefault`, `@preserve`, `@requireAll`); `_unknown`
    treats either answer as no predicate, so no behaviour differs.
  - W2: `_ABSOLUTE` leaves out `,` in a scheme, which pyld's pattern allows (`a,b:x`).
  - W3: `expand_key` treats `@vocab: ""` as no vocab; pyld prepends the empty string. No
    generated context has an empty vocab.
  - W4: the "class that narrows the field" scenario does not assert that the slot_usage copy adds
    no term of its own (covered indirectly: `id` stays `@id`).
  - S7: T10 asserts several values in one test; a failure names the value.
- **T2 at 50 calls**: red 19 runs in 20, accepted by the owner (evidence/reproduction-640.md).
