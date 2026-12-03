<!-- Parents: rdf-persistence #647 (summary listings, the any-of-IRIs filter, `graphs_with`);
     rdf-persistence #493 (a members page's graphs in one query; amendment 2026-12-01, inputs/qa.md
     round 8);
     consumer need (D-12): mapping-workbench-v2 #224 (a search over all entities) and #220
     (slow browsing, measured), whose changes `mwb2-browsing-speed`, `v2-04-business-terms` and
     `v2-04-document-classes` are to name this change. Requirements: `rp-service-api` "Listings are
     filtered and paged", "Listings filter by a case-insensitive substring", "Plain JSON by
     default, RDF serialisations on request"; `rp-aggregate-store` "A session finds aggregates by
     slot values"; `rp-access` "Access is decided per tenant and per aggregate". Architecture:
     `architecture/access-control.adoc` (listings, counts without names). Builds on the generated
     `ListPlan` (`persistence/services/listing.py`). Seeds: inputs/seeds/ (the three issues
     verbatim, the exploration). Questions: inputs/qa.md (Q-1 to Q-12). -->

# EPIC: catalogue-port

## Appetite

LARGE. Several related capabilities on the read side: a port that every listing goes through,
summary listings, reading many aggregates by IRI, a lookup across types, and cursor paging with a
stream. The listing contract and the LinkML metamodel both grow; no store, write path, event or
access rule changes. Delivered in stages, released together (DEC-11).

## Why

A consumer that shows a list, a tree or a picker gets every item as its whole aggregate, framed
one by one, and has no way to find an entity across types. In MWB2 on the eForms demo, listing all
1,226 fields takes 8.14 s and all 1,064 fragments 4.37 s on an idle machine, about 4–6.6 ms per
item, most of it framing bodies the screen never shows (#220, #647). Mappers know a code or a word
(`BT-21-Lot`, "Buyer") and not which page holds it (#224). Linked-data platforms (EntryScape,
semantic.works, Wikibase) answer both needs with a search path into entities; the toolkit has the
pieces (a store-independent `ListPlan` that already carries access) but no read-side port, no
summaries and no lookup. The developer wants it "super responsive", with no lag after a write.

## Solution outline

- **The Catalogue: one read-side port.** Every listing, summary, lookup and stream runs a
  `ListPlan` through the Catalogue port. Its first and only adapter in this EPIC is SPARQL
  (today's `Session.page`). The port is where a search index can come later (EPIC B) without any
  client changing. One aggregate read by IRI stays on the store: the index finds, the store
  answers.
- **Summary listings.** The same listing routes, filters, sort and paging, returning per item its
  IRI, type, label and a chosen set of slots (scalars and IRIs, no nested parts), with no body
  framed. The model marks each class's summary slots; `fields=` narrows or extends them within
  the listable slots.
- **Many by IRI.** A listing takes "any of these IRIs" and answers those the caller may read, in
  IRI order. The same read is the public, stable form of what `Session.graphs_with` gives the
  toolkit's services today.
  A collection's members page reads its page's aggregates through it, one query instead of one per item (#493).
- **Lookup across types.** Text in, `(IRI, type, label)` out, over the slots the model marks for
  lookup (by default identifier and label slots), case-insensitive contains, exact and prefix
  matches first. For pickers and jump-to.
- **All of type X.** Listings gain a keyset cursor next to `limit`/`offset`, and a streamed
  answer (one JSON summary per line) returns every match with the same filters.
- **Access, unchanged in kind.** Every new read is filtered by the caller's tenant and the
  graphs a `read` Prohibition hides, before counting and paging, as listings are today.
- **Measured.** A timing spike on the eForms demo separates query time from framing time before
  the summary code is written; a perf guard and a manual demo check the targets (DEC-9).

**Proved by** (Q-10): access holds everywhere (no other tenant's aggregate, nothing hidden, in
summaries, many-by-IRI, lookup and the stream); each summary value equals the same slot of the
full body (language tags, compact IRIs, multivalued slots); walking the cursor while aggregates
are created or deleted never repeats an item and never skips one present throughout; every
existing listing scenario passes unchanged through the port.

## Key decisions

Taken by the developer on 2026-12-01; options and evidence in `inputs/qa.md`.

- **DEC-1** (Q-1) LARGE: the port, summaries, many-by-IRI, lookup, cursor and stream in one EPIC.
  *Rejected:* MEDIUM (port and #647 only, lookup and bulk later); SMALL (#647 without a port).
- **DEC-2** (exploration) Reads that find many aggregates go through one Catalogue port that runs
  a `ListPlan`; SPARQL is its only adapter here. One aggregate read by IRI stays on the store,
  whatever adapters come later (the index finds, the store answers, as in EntryScape).
  *Rejected:* a search engine now (no lag allowed and small data: SPARQL cannot lag); serving
  reads by IRI from an index (a client's next `If-Match` would meet a stale version).
- **DEC-3** (Q-2) A summary's slots: a LinkML annotation gives each class's default; `fields=`
  narrows or extends it within the slots the class's listing takes; a slot outside them is refused
  as a filter is. *Rejected:* `fields=` only (every client repeats its choice); annotation only.
- **DEC-4** (#647) A listing filter "any of these IRIs" (repeated, ORed), answered in IRI order and
  filtered by access. *Rejected:* one read per IRI (MWB2 reads up to 25 one by one today).
- **DEC-5** (Q-5) Lookup matches the slots a LinkML annotation marks (default: identifier and
  label slots), case-insensitive contains, ordered exact, then prefix, then the rest, each
  alphabetically. *Rejected:* label slots only (misses codes); every string slot (slowest); typo
  tolerance and relevance scores (an engine's job, EPIC B).
- **DEC-6** (Q-6) "All of type X, filtered" is a keyset cursor on listings plus a streamed NDJSON
  answer with the listing's filters. *Rejected:* cursor only (round trips); stream only (deep
  `offset` stays O(offset)).
- **DEC-7** (Q-7) Reading every aggregate whose slot holds a value, as `Session.graphs_with` does,
  is public and stable as a Catalogue read; `Session.graphs_with` stays for the toolkit's own
  services. *Rejected:* `Session.graphs_with` public as is (a second public read path); not
  public.
- **DEC-8** (Q-9) Lookup, summaries, many-by-IRI and the stream neither list nor count what the
  caller may not read: no `hidden_count`. *Rejected:* a hidden count (text probing would reveal
  hidden content word by word, the leak already avoided for rule-based members).
- **DEC-9** (Q-3, Q-11) Targets, on the eForms demo with local Fuseki: a summary page of 100 at
  p95 ≤ 300 ms; all 1,226 field summaries of a version, read through the stream, in ≤ 1 s,
  measured from the request to the last line. Checked by a guard in the `test-perf` lane on
  a generated fixture of the same size, and by an `@manual` acceptance check on the demo with
  MWB2. *Rejected:* tighter targets (≤ 100 ms / ≤ 500 ms); no number.
- **DEC-10** (Q-8) If the SPARQL adapter misses DEC-9, the EPIC still ships the port and the
  contract, records the measured numbers against the targets, and opens EPIC B (`search-index`)
  with them as its trigger, a store-native text index first. The spike also times lookup through
  Fuseki's jena-text, for comparison only, so EPIC B starts from numbers for both (Q-23).
  *Rejected:* re-shaping to add a text index here; cutting lookup and the stream; a jena-text
  Catalogue now (Q-23).
- **DEC-11** (Q-12) One release with everything; MWB2 waits for it, naming this change (D-12).
  *Rejected:* releasing the #647 parts first; MWB2 building its own workaround meanwhile.

## Rabbit-holes

- **The query, not the framing, may be the cost.** Nobody has timed them apart (#220). The spike
  comes first; if it shows the query dominates, DEC-10 applies, not a redesign.
- **Lookup across every type is a union of per-class queries.** On Fuseki without a text index a
  contains over many classes is a scan; keep it to the marked slots and measure it in the spike.
- **Cursor and sort.** A keyset cursor needs a total order: the sort key, then the IRI. A sort on a
  multivalued or language-tagged slot needs a rule for which value orders; the PLAN states it.
- **Summaries of language-tagged and multivalued slots** must give the same values as the framed
  body (Q-10); reuse the body's value mapping, never a second one.
- **The stream and the single API process.** A long stream must not hold the process: it is paged
  internally and stops when the client goes away.

## No-gos

- No search engine, no text index, no store-native full-text query (EPIC B, if DEC-10 triggers it).
- No change to what an aggregate-only grantee can list (a listing needs `read` on the tenant);
  recorded as a follow-up issue (Q-4).
- No `hidden_count` on the new reads (DEC-8).
- No typo tolerance, relevance ranking, facets or highlighting.
- No search across tenants.
- No change to the full-body listing, its JSON-LD form or its framing (#647, "Not asked").
- No index of file contents.
- No semantic.works compatibility (background study, DEC-18).

---

## What Changes

- A Catalogue port in the persistence services, run by a SPARQL adapter; listings go through it.
- Listings: summary items (`fields=`), an any-of-IRIs filter, a keyset cursor; a streamed NDJSON
  answer for all matches.
- A lookup read across the served types, as a service call and a generic route.
- The public read of aggregates by slot value (DEC-7).
- LinkML metamodel: annotations for a class's summary slots and its lookup slots; the generator
  carries them into the generated listing metadata.
- The OpenAPI document describes the new parameters, the lookup route and the stream.
- A perf guard in `test-perf`; the timing spike's numbers recorded in `evidence/`.

## Capabilities

### New Capabilities

- `rp-catalogue`: the read-side port and its reads: summaries, many by IRI, by slot value,
  lookup across types, cursor and stream; their access rules (DEC-8) and their targets (DEC-9).

### Modified Capabilities

- `rp-service-api`: listings take `fields=`, the any-of-IRIs filter and a cursor; the stream and
  lookup routes; the OpenAPI document.
- `rp-metamodel`: the summary and lookup annotations.
- `rp-aggregate-store`: `find` and listings run through the Catalogue port (no visible change).

## Impact

- Code: `persistence/services/listing.py`, `session.py` (`page`, `graphs_with`), the router and
  OpenAPI entrypoints, `api/services/documents.py` (summaries skip `frame`), the metamodel
  `rp_annotations.yaml`, the generator's listing metadata.
- API: additive only; no existing parameter or answer changes.
- Consumers: MWB2 replaces `readAll` with summaries or the stream, its per-item parent reads with
  many-by-IRI, and its own search plans with lookup, after the release (DEC-11).
- Docs: `architecture/api.adoc`, `architecture/access-control.adoc` (the new reads in the
  hidden-things table), a how-to for summaries, lookup and the stream; `questions.adoc`.
- Background study: a mu-search paragraph in `background/soa/libraries/semantic-works.adoc`.

## Reconciliation with the shape (2026-12-03)

Five stages merged: stage 0 (the timing spike) as #675, stage 1 (the port, many by IRI, the public
read, #493's members page) as #707, stage 2 (annotations, summaries) as #718, stage 3 (cursor,
stream) as #720, stage 4 (lookup, the perf guard, docs) as #731; archived in the close PR. Each row
is a recorded decision in [design.md](design.md) (*Delivery decisions*, D-22 to D-50); the text
above "What Changes" is left as shaped. Everything not listed was built as shaped: the appetite,
DEC-1 to DEC-8, the no-gos, the access proofs of "Proved by", and every spec scenario, each traced
to a test by the stage checkers (the manual one aside, below).

| The shape said | What was built | Why | Decision | State |
|---|---|---|---|---|
| DEC-11: one release with everything | Releases 0.26.0 (stages 1 and 2) and 0.27.0 (stage 3) were cut from `develop` before stage 4 merged | Releases were cut from `develop` meanwhile; task 0.3's hold did not reach whoever cut them | DEC-11, task 0.3 | not held; the developer is told |
| DEC-9: a summary page of 100 at p95 ≤ 300 ms, the stream of 1,226 in ≤ 1 s | The page meets it (spike 156 ms p95; guard median 73 to 78 ms); the stream misses at p95 (spike 1,030 ms; guard 1,135 to 1,299 ms), its median 746 to 871 ms | SPARQL without a text index, on a shared machine | DEC-10, D-22, D-48 | page met; stream missed: EPIC B `search-index` drafted (7.3) |
| DEC-9: an `@manual` check on the demo with MWB2 | Not made: the demo runs 0.22.0; archived on the guard's numbers, the demo measurement owed | The consumer takes the release after this change | D-24, D-50 | owed (7.12) |
| DEC-10: the spike times lookup through jena-text too | Skipped | Fuseki 5.6.0's admin refuses an uploaded service configuration | D-23 | not done; EPIC B starts from mounting the assembler |
| DEC-5: lookup matches the identifier by contains | The identifier (the IRI) is matched exactly, full, compact or path id, case-sensitive; labels and marked slots by contains | Q-13: a fragment of an IRI must not match | D-14 | built (#731) |
| Lookup answers `(IRI, type, label)` | Items carry `iri`, `type`, `rp_path`, `id`, `label`; `label` follows the summary's label rule, a language-string label slot first | One item shape for summaries and lookup | D-7, D-17, D-36 | built (#718, #731) |
| Impact: "API: additive only" | The tenant listing answers 406 when `Accept` admits neither JSON nor JSON-LD (it ignored `Accept` before) | HTTP's rule, as every other route | D-42 (the lead's; kept by the developer, D-50) | built (#720) |
| Modified capability `rp-aggregate-store` (`find` through the port) | `find` and listings run through the Catalogue; no spec delta | No visible change: the existing scenarios pass unchanged (port parity) | D-2 | built (#707) |
| Impact: the metamodel's `rp_annotations.yaml` | The annotations live in `rp_core.yaml` (`RpAnnotation`) | That is where the metamodel's annotations are | D-5 | built (#718) |
| A stream "paged internally" through the walk | It pages by keyset through `catalogue.page`, each page also counting the listing | Reuse of the summary page's query | D-42, D-48 | built (#720); count-free query owed (7.11) |
| Not in the shape: the lookup's plan models | `LookupPlan` carries the served classes in scope; `LookupItem` reuses the slots that carry its wire keys | The scope and the JSON-LD contexts (no existing term may change) | D-47 | built (#731) |
| Not in the shape: the quality floor | Findings below Critical of five reviews and four checks | Below the Critical bar | D-33, D-39, D-43, D-44, D-49 | accepted; follow-ups 7.7 to 7.11 |
