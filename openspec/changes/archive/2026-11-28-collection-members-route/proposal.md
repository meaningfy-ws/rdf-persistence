<!-- Parents: issue #419 (inputs/seed.md); openspec/specs/rp-service-api ("One generic router serves
     every aggregate type", "Listings are filtered and paged"); openspec/specs/rp-reference-collections
     ("A collection may nest collections of its own kind", "Collections can contain collections").
     Builds on: archive/2026-11-21-nested-collections (PD-2, PD-6: the deep walk),
     archive/2026-11-14-collaboration-and-reference-collections (members, hidden_count),
     archive/2026-11-20-collection-has-part (dct:hasPart).
     Serves: MWB2 change v2-03-collection-nesting, DEC-5 and P-6, the strict xfail
     "reading deeply lists the files of both" (D-12).
     Seeds: inputs/seed.md; the developer's answers of 2026-11-28: inputs/qa.md (Q-1 to Q-5). -->

# EPIC: Serve a collection's members on the generic routes

## Appetite

**MEDIUM.** One new read route on the generic router, its response model, its OpenAPI entry and
its docs. The collection services are reused as they are; the store and the walk do not change.

## Why

`Collaboration.members(collection, deep=True)` reads a collection's members, through nested
collections, with the caller's visibility and a cycle stop. It is reachable from Python only. A
client of the generic HTTP API sees `has_part` and must walk the sub-collections itself, which
copies the toolkit's walk and its visibility rules. MWB2 serves only the generic routes, so its
requirement "reading it deeply lists the files of both" waits on this (strict xfail, MWB2
`v2-03-collection-nesting` DEC-5).

## Solution outline

Every collection class gets `GET /{tenant_segment}/{t}/{rp_path}/{id}/members`, with `deep`
(`true` or `false`, default `false`), `limit` and `offset`. It needs `read` on the collection, as
`GET …/{id}` does. It answers a page of the member documents the caller may read, as a listing
answers, plus `hidden_count`: the members `members(collection, deep=…)` returns, sorted by IRI,
paged after the walk. JSON by default, JSON-LD on request, as listings. The OpenAPI document
shows the route for each collection class, and the generated TypeScript gains the page model. A
client then reads a folder tree's files in one call per page, with the same answer the Python
API gives.

## Key decisions

- **DEC-1:** the route is `GET …/{rp_path}/{id}/members`, a sub-resource of the collection, with a
  `deep` query flag — the issue's form, which MWB2's waiting step already calls; rejected: a
  `?members` view on `GET …/{id}` (two answers on one route) and a route under the tenant taking
  the collection IRI (it would bypass the per-aggregate gate).
- **DEC-2 (developer, Q-1):** the answer is a page of member **documents**: `items`, `total`,
  `limit`, `offset` as a listing, and `hidden_count` — the issue's "same paging as the listings",
  and what MWB2 reads (`items[].id`); rejected: a paged or unpaged `MemberList` of IRIs, which
  makes a client read each member again to show it.
- **DEC-3 (developer, Q-2):** paging applies after the walk. `total` and `hidden_count` are of
  the whole walk and the same on every page; rejected: a per-page `hidden_count` (it changes with
  `limit`) and paging inside the walk (no `total`).
- **DEC-4 (developer, Q-3):** every class that mixes in `ReferenceCollection` gets the route,
  nesting or not, service-written ones included — `nests` is per instance, so the router cannot
  tell nesting classes apart; rejected: only collections that may nest.
- **DEC-5:** the meaning of a member, of `deep` and of `hidden_count` is that of
  `Collaboration.members` as specified today; the route adds no rule of its own beyond DEC-6 —
  one walk, one visibility rule; rejected: a second walk in the router.
- **DEC-6 (developer, Q-4):** a member named in `has_part` whose aggregate no longer exists is
  left out of the page and of `total`, and is not counted as hidden — a page holds documents and
  there is none; rejected: a stub item, and refusing the read. One exception, from the gate
  (2026-11-28): a deleted member the caller may not read stays in `hidden_count`, as
  `members()` counts it (DEC-5; design.md error matrix).
- **DEC-7:** JSON or JSON-LD by `Accept`, as listings; any other type is 406 — listings already
  decided this (rp-service-api, "Plain JSON by default"); rejected: RDF serialisations of a page.

## Rabbit-holes

- **Typing the items in the OpenAPI document.** A deep read of a collection of collections mixes
  classes. The PLAN keeps one item schema (an object with `id`); a typed item per member class is
  a follow-up, not this EPIC.
- **Cost of a page.** Each page walks the whole tree again (DEC-3). The consumer's collections
  hold tens to hundreds of members. A cached or paged walk is out of the appetite; the PLAN states
  the bound and its risk.
- **Rendering each item with its own class.** Members may be of descendants of the member class,
  or, deep in a collection of collections, of another class. The PLAN says how an item's class is
  found; no new rule on what may be a member.
- **Order of work.** The MWB2 xfail goes only after this ships in a toolkit release; MWB2 lifts it
  in its own change (D-12), not here.

## No-gos

- No filters and no `sort` on this route: `400 bad-query` for any. Filters on listings are
  `listing-curie-filter`'s.
- No change to `Collaboration.members`, `collections_of` or `delete_cascade`, nor to the walk.
- No write on members (add, remove, move) through this route.
- No route for `collections_of` (the collections of a resource): a follow-up issue if a consumer
  needs it.
- No Turtle or other RDF serialisation of the page.
- No consumer terms in the toolkit, its tests or its docs.

---

## What Changes

- `rp_api_entrypoints.yaml`: a served model `MemberPage` (a `Page` with `hidden_count`);
  `make generate` regenerates its Python, its component schema and the served TypeScript.
- The generic router: `GET …/{rp_path}/{id}/members` for every collection class.
- The OpenAPI document: the route, its `deep`, `limit` and `offset` parameters, its answers.
- `rdf_persistence` exports `MemberPage`.
- Docs: `howto/reference-collections.adoc`.

## Capabilities

### New Capabilities

### Modified Capabilities

- `rp-service-api`: the generic router serves a collection's members, shallow or deep, paged.

## Impact

Generic router and OpenAPI builder (`rdf_persistence/api/entrypoints/`), one technical model and
its generated artefacts, the public surface (one export), the toy service's golden OpenAPI and
served TypeScript, one how-to page. No store, port or migration change. Consumer: MWB2
`v2-03-collection-nesting` lifts its strict xfail after the release that carries this.

## Reconciliation (as delivered, PR #490)

| Shaped | Delivered | PR |
|---|---|---|
| The members route on every collection class (DEC-1, DEC-4) | As shaped; service-written collection classes included | #490 |
| A page of member documents plus `hidden_count`, paged after the walk (DEC-2, DEC-3, DEC-5) | As shaped; each item in its own served class (PD-5) | #490 |
| A deleted member left out (DEC-6, with the gate's exception) | As shaped; the how-to states both | #490 |
| JSON or JSON-LD only (DEC-7); no filters, no `sort` | As shaped | #490 |
| OpenAPI and served TypeScript (`MemberPage`) | As shaped; item schema an object with `id` (Q-5) | #490 |
| Export of `MemberPage` | As shaped | #490 |
| Docs: `howto/reference-collections.adoc` | As shaped, plus the route row in `reference/http-api.adoc` and D-9 (a rendered sub-collection shows its own `has_part`) | #490 |
| MWB2's waiting step | Its strict xfail turns XPASS on a build of the branch (`evidence/mwb2-xfail.md`); MWB2 lifts it after the release, with a `make generate` | — |

What Changes, Capabilities and Impact above hold as delivered; the reference page is the one
addition. The spec delta is true of the code. Not delivered, by the shape: a typed item per member
class (rabbit-hole, RISK-5: #497); a faster page (RISK-1: #493). Found in review and filed:
required paging and head slots, one paging-only parse (#494). Delivery decisions D-1 to D-12 are
in `design.md`.
