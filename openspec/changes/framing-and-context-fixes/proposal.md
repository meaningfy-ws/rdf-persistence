<!-- Parents: issues #640 (concurrent listings answer 500 when pyld's shared cache races in the
     framing threads) and #612 (the batch result's `id` alias remaps `id` away from `@id` in every
     consumer JSON-LD context). Requirements: `rp-service-api` "Plain JSON by default, RDF
     serialisations on request" (the framing this change makes safe under concurrency);
     `rp-generation` "The identifier slot is never a property" (this change extends it to the
     JSON-LD context). Builds on: archive/2026-11-30-generic-write-contract (the batch models that
     brought the alias), listing-curie-filter D-55 (the `field_name: slot` term rule). Consumer need
     (D-12): the first consumer's toolkit upgrade (`mwb2-toolkit-v0-22`, inputs/seed.md) hit both.
     Seeds: inputs/seed.md. Questions: inputs/qa.md (Q-1 to Q-13). Evidence:
     evidence/reproduction-640.md, evidence/root-cause-612.md. -->

# EPIC: framing-and-context-fixes

## Appetite

SMALL. One stage, one PR, before release 0.23.1. Two bug fixes in two existing places: the
toolkit's one JSON-LD module (`rdf_persistence/persistence/services/jsonld.py`) gains a lock and
becomes the only importer of pyld; the context generator
(`rdf_persistence_generation/extensions/jsonld_context.py`) gains one term rule. No schema, store,
port, route, OpenAPI, TypeScript or public Python name changes; the only regenerated artefacts
that change are the API's `context.jsonld` and the toy services' (which imports the API schema),
two terms added to each.

## Why

- **#640.** A consumer page that reads one listing as twelve parallel pages got two 500s: pyld
  keeps its processed contexts in module-level `cachetools` caches that are not thread-safe, and
  the toolkit frames every item, and parses every JSON-LD body, in worker threads. Two threads
  evicting from a full cache at once raise `KeyError`. Every release since 0.20.0 has it; a schema
  with more than 20 scoped contexts (enum slots, type-scoped terms) hits it under load.
- **#612.** The context generator lets the last slot that claims a term win. Since 0.21.0 two batch
  slots aliased `id` (`operation_id`, `result_id`) claim the term `id`, so a context generated from
  a schema that imports the API schema can map `id` to `resultId` instead of `@id`, depending on
  the import order: 0.21.0 and 0.22.0 did, 0.23.0 does not by accident. A client that expands or
  frames JSON-LD with such a context reads the node's `id` as a property.

## Solution outline

- **pyld is called by one module, one call at a time.** `persistence/services/jsonld.py` holds a
  process-wide lock and the toolkit's only `import pyld`; it offers locked mirrors of the pyld calls
  the toolkit makes, and every caller (`Documents`, `triples_of`, the loading path) goes through
  them. Concurrent reads and writes then never share pyld's caches mid-update. Under the GIL pyld
  gains nothing from threads, so the cost is the hand-over between threads (measured: 400 frames
  on 8 threads 0.18 s locked, 0.15 s unlocked, 0.16 s on one thread).
- **No pyld call on the event loop.** The two calls that ran on it (`expand_iri`, `_unknown`)
  become lookups in the context processed once, under the lock, when `Documents` is built
  (re-plan, DEC-11, DEC-12).
- **An import contract keeps it that way.** No other library module may import pyld.
- **The identifier keeps its term.** In a generated context, a slot that is not the identifier
  never takes the identifier's term: such a slot's term is its slot name (as D-55 does for
  `field_name: slot`), whatever the import order. The JSON field names, the Python classes and
  the OpenAPI stay as they are.
- **Tests that go red reliably.** The race test shrinks pyld's caches to two entries, so every
  insert evicts: the toolkit's own seams go red 20 times in 20 today (evidence/reproduction-640.md).
- **Not here:** term collisions between two non-identifier slots; the `type` alias of problems; a
  faster or parallel JSON-LD processor (No-gos).

The PLAN: [`design.md`](design.md) (D-1 to D-8, the error matrix, the risks) and
[`tasks.md`](tasks.md).

## Key decisions

Each decision was **decided by the owner on 2026-12-01, as recommended**, unless it says
otherwise. Options and evidence: `inputs/qa.md`, the question named.

**Re-plan (logged, 2026-12-01, epic session).** At stage start GitNexus rated
`Documents.expand_iri` HIGH; the owner stopped task 1.2 and re-planned the event-loop part
(`inputs/qa.md`, Q-14 to Q-18). The bet holds (a PLAN-level revision): DEC-3 and DEC-9 are
withdrawn, DEC-11 and DEC-12 added, DEC-4 amended.

- **DEC-1** (Q-1) One process-wide `threading.Lock` serialises every pyld call the library makes.
  Evidence: reproduction-640.md, the options table. *Rejected:* a locked cache patched into pyld
  (0/20 red but 5 to 7 times slower in the probe, and it patches three private pyld names); a cache
  per thread (patches the same private names, one cache set per anyio worker); framing on the event
  loop (blocks every request while one frames); waiting for pyld (3.3.0 is the latest release and
  has no option).
- **DEC-2** (Q-2) The lock and the only `pyld` import live in
  `rdf_persistence/persistence/services/jsonld.py`, the one JSON-LD path (PD-6), as locked mirrors
  of `expand`, `to_rdf`, `from_rdf` and `frame`; an import-linter contract forbids `pyld` to every
  other module of `rdf_persistence`. Evidence: the call sites in inputs/code-facts.md.
  *Rejected:* a lock around `Documents.frame` only (`triples_of` races too: 20/20 red); a lock in
  each caller (a new caller forgets it).
- **DEC-3** (Q-3) *Withdrawn by the re-plan (DEC-11, DEC-12): no pyld call is left on the
  event loop.* Was: the pyld calls left on the event loop (`expand_iri` once per listing filter
  value, `_unknown` once on a refused key) take the same lock. Evidence: an extra thread waited a
  median 2.1 ms, at most 19 ms, behind 8 framing workers (probe frames of 0.24 ms). *Rejected:*
  moving them to worker threads (makes the listing filter path async for a wait of
  milliseconds); leaving them unlocked (they share the same caches).
- **DEC-11** (Q-15) `Documents` processes its context once, under the lock, when it is built,
  into a map of terms (each term's IRI, and whether it may be used as a prefix) and `@vocab`;
  `expand_iri` is then a lookup in that map, applying pyld 3.3.0's rule for an `@id` value with no
  base: `prefix:suffix` with a prefix term becomes its IRI plus the suffix; anything else stays as
  written. No pyld call, no lock and no wait on the event loop; the silent fallback on a pyld
  failure goes. Evidence: `inputs/qa.md` Q-14 (all three risks), the HIGH impact.
  *Rejected:* pyld under the lock with the filter calls moved to a worker (a thread hop per filter
  value); the lock on the loop (RISK-2 waits).
- **DEC-12** (Q-18, the owner's choice against the recommendation) `_unknown` resolves a refused
  key in the same map, applying pyld's rule for a property key: a term gives its IRI, a
  `prefix:suffix` with a prefix term its expansion, an absolute IRI itself, anything else
  `@vocab` + key. *Rejected:* its one pyld call under the lock on the loop (an error path only).
- **DEC-9** (Q-12) *Withdrawn by the re-plan (Q-17): with DEC-11 the id strip calls no pyld;
  `framed_body` stays as today.* Was: `framed_body` frames, strips languages and strips minted ids in one worker-thread
  call, so its `expand_iri` per node (`_without_ids`, `documents.py` l.342-354) never waits on the
  event loop. Evidence: today `_without_ids` runs on the loop after the frame (l.337-340).
  *Rejected:* keep it on the loop and accept a wait per node with an `id` (bounded by one frame
  each, but a body with many parts multiplies it).
- **DEC-10** (Q-13) A consumer's own code that calls pyld in the same process goes through the
  toolkit's locked `expand`, `to_rdf`, `from_rdf` and `frame` in
  `rdf_persistence.persistence.services.jsonld`; importing that module for those four calls
  becomes a **supported path** (kept stable, its breaking changes in the CHANGELOG), and the
  architecture page says so; no new export from the public package. Reason: a consumer told to
  use the module needs it to stay put, and the four signatures are pyld's own. Evidence: the
  first consumer imports no pyld (`grep -rln pyld` in its repository: nothing). *Rejected:*
  documentation only, with no support promise (the page would name a module that may change
  without notice); exporting the mirrors from `rdf_persistence` (grows the public surface for no
  known caller); saying nothing (a consumer calling pyld in a thread races the toolkit unseen).
- **DEC-4** (Q-4) The race test shrinks pyld's caches to two entries in the test, starts 8 threads
  on a barrier and makes 50 calls each (amended from 100 by the re-plan, Q-16, to match the
  recorded probe) through the toolkit's seam; it asserts no call failed.
  Evidence: 20/20 red at the toolkit's seams today, 0/20 with the lock. *Rejected:* a small
  switch interval alone (4/10 red); an HTTP-only test (slower, less red).
- **DEC-5** (Q-5) The context generator gives a non-identifier slot whose term equals an
  identifier slot's term its slot name as its term, so the identifier keeps `"@id"`. Evidence:
  root-cause-612.md. *Rejected:* `field_name: slot` on the two batch slots (renames the public
  Python attributes `WriteOperation.id` and `WriteResult.id` in a patch release); renaming the
  alias (breaks the batch route's JSON); a type-scoped context for the batch classes (more
  generator work, and the global term stays order-dependent); forcing `"id": "@id"` in `end_schema`
  as `type` is (drops the two slots' terms altogether).
- **DEC-6** (Q-6) No new hard rule. Generation refuses (`SchemaGenerationError`) only the case the
  rule cannot resolve: a non-identifier slot whose slot *name* is also the identifier's term.
  *Rejected:* a hard rule refusing every alias `id` (forces DEC-5's rejected rename on the toolkit
  and on any consumer with such an alias).
- **DEC-7** (Q-7) `CHANGELOG.md` gets two *Fixed* entries under *Unreleased* (0.23.1), each naming
  the releases affected (#640: 0.20.0 to 0.23.0; #612: 0.21.0 and 0.22.0, 0.23.0 by luck); the
  released sections stay as published. *Rejected:* editing the 0.21.0 and 0.22.0 sections.
- **DEC-8** (Q-10) Released as the patch 0.23.1: nothing breaks; a consumer's regenerated context
  gains the terms `operation_id` and `result_id` and keeps `"id": "@id"`.

## Rabbit-holes

- **Patching pyld.** Its caches are private module globals; any fix that replaces them binds the
  toolkit to pyld's internals. The lock wraps pyld's public functions only. Only the race *test*
  touches the private cache names, and it asserts they exist first (RISK-3). The term map
  (DEC-11) reads pyld's processed context, in `jsonld.py` only, without changing pyld (RISK-7).
- **All term collisions.** `rp_path`, for one, is the alias of two batch slots on two IRIs; one
  loses its term. Those slots are never read as JSON-LD; a general collision rule would touch many
  technical schemas. Only the identifier's term is protected here.
- **Throughput tuning.** No pool, no process, no per-request cache: the probe shows the lock costs
  little; a measured need re-opens it.

## No-gos

- No change to pyld, no fork, no monkey-patching of pyld in the library.
- No change of a JSON field name, a Python attribute, an OpenAPI schema or a TypeScript type.
- No rule for collisions between two non-identifier slots, and no change to `type` (`@type`, the
  problem's `type`).
- No move to worker threads of the listing-filter and refused-key paths: they stop calling pyld
  instead (DEC-11, DEC-12); `framed_body` does not move (DEC-9 withdrawn).
- No general JSON-LD expansion in our code: the map covers only an `@id` value with no base and a
  property key, the two rules pyld 3.3.0 applies there.
- No edit of a released CHANGELOG section.

---

## What Changes

- `rdf_persistence/persistence/services/jsonld.py`: a process-wide lock; locked `expand`,
  `to_rdf`, `from_rdf`, `frame`; the toolkit's only `pyld` import; a locked processing of a
  context into its term map, with the two lookups (DEC-11, DEC-12).
- `rdf_persistence/api/services/documents.py`: calls those mirrors; no `pyld` import;
  `expand_iri` and `_unknown` look up the term map built once.
- `rdf_persistence/model/technical/persistence/rp_persistence_rows.yaml`: `TermDefinition` and
  `TermMap`, not served, and the rows package regenerated (D-9, added in delivery: the model guard
  refuses a hand-written dataclass).
- `.importlinter`: contract `pyld-only-through-the-jsonld-module`.
- `rdf_persistence_generation/extensions/jsonld_context.py`: the identifier's term is never
  another slot's; a slot named like it is refused.
- Regenerated: `rdf_persistence/api/entrypoints/generated/context.jsonld` and
  `tests/fixtures/library/services/generated/context.jsonld` (each adds `operation_id` and
  `result_id`), and the input hashes of every `rp-manifest.json`.
- `CHANGELOG.md`, `docs/modules/ROOT/pages/architecture/api.adoc`,
  `docs/modules/ROOT/pages/architecture/generation.adoc`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: representations and JSON-LD bodies stay correct under concurrent requests.
- `rp-generation`: the identifier's context term is never taken by another slot.

## Impact

Library: one services module, one API services module, one import contract. Generator: one
extension; every `rp-manifest.json` records its new hash. A consumer: regenerates (`make
generate`) to get the fixed context; no code change. No migration.
