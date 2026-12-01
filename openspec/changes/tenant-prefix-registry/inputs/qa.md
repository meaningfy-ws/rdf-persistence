# Q&A record of tenant-prefix-registry (secondary; never deleted or groomed)

The planner ran as a subagent on 2026-12-01 and could not ask the owner. Each question gives the
context, the options read from the code, the recommended one with its reason, and the evidence.
Every answer below is **proposed by the planner, provisional; the owner decides at review**. A
different answer re-opens the PLAN, not the EPIC, unless marked as a re-shape. Code facts:
[`code-facts.md`](code-facts.md), read on `develop` at `b57109fbb`.

## Round 1 (2026-12-01): shape

**Q-1 Where do the declarations live?** The consumer prefers "held by the tenant", not a class it
draws. The toolkit already has one precedent of toolkit-owned tenant data: comments, a class of a
toolkit module (`rp_discussion`) that a consumer schema imports, stored as aggregates in the
tenant's database and written only by the toolkit.
- a. **Recommended.** A new toolkit module `rp_prefixes` with one class `PrefixDeclaration`, one
  aggregate per declaration in the tenant's database, `rp_writes: toolkit`. A consumer imports the
  module by one line in any of its schemas; it draws nothing. Reason: it reuses the session, the
  version tokens, the tenant-scoped unique keys, the IRI policy, the events and the tenant dump as
  they are; it is the comments precedent.
- b. On the tenant's access record (system database), as the label: no import, but a dump of the
  tenant leaves it out (the dump reads the tenant database only) and one record version guards
  every declaration.
- c. On the consumer's tenant root class: the consumer draws a slot (what it prefers not to).
- d. One registry aggregate per tenant holding every declaration: one version token for all, so
  two people editing two prefixes conflict.
- e. Always present, without an import (the toolkit adds the class to every view): the consumer's
  generated artefacts would not show a class the service stores; the IRI policy's root types come
  from the view.
Evidence: `rp_discussion.yaml` `Comment`; `schema_structure.py:311` (`is_toolkit_written`);
`tenant_dump.py:3-4` (the dump is the tenant database's graphs); MWB2 `models/technical/api.yaml`
(imports `rp_discussion`). → DEC-1.

**Q-2 How is a declaration identified?**
- a. **Recommended.** An opaque id minted by the IRI policy (`Iris.mint_aggregate`, path
  `rp-prefixes`); the prefix is a value and may change on replace. Reason: the issue's "the
  toolkit mints"; a prefix (Unicode, dots) is a poor path segment and a rename would change the IRI.
- b. The prefix as the id: no unique key needed, but renaming is delete plus create, and the
  policy's object-id pattern refuses most `PN_PREFIX` characters.
Evidence: `iris.py:594-606`. → DEC-2.

**Q-3 Served by the generic routes, or by routes of their own?**
- a. **Recommended.** Own routes under the reserved prefix: `GET` and `POST
  /{tenant_segment}/{t}/rp-prefixes`, `PUT` and `DELETE …/rp-prefixes/{id}`. Reason: the generic
  routes serve no toolkit-written class (PD-11); their `DELETE` needs `delete`, not `modify`
  (issue item 4); their bodies are JSON-LD documents with sub-routes (referrers, collections) that
  mean nothing here; `rp-transactions` already sits under the reserved prefix.
- b. "Just another aggregate" on the generic routes: no new route code, but the access rule
  differs from the issue's and every generic sub-route appears.
Evidence: `router.py:924-1008` (`add_aggregate_routes`), `:784-839` (tenant routes),
`schema_structure.py:412-424`. → DEC-4.

**Q-4 Which permissions?**
- a. **Recommended.** Listing needs `read` on the tenant; creating, replacing and deleting need
  `modify` on the tenant, checked by the existing tenant gate; a grant or prohibition on one
  declaration's graph is not consulted. Reason: exactly the issue's rule, no consumer rule, the same
  gate `/label` uses.
- b. Per-aggregate checks as for other aggregates: a delete would need `delete`.
Evidence: `auth.py:83-91` (`Gate.tenant`), `router.py:820-822` (`set_label` on `may_modify`). → DEC-5.

**Q-5 How does a refused write name its field?** Today a refused body is `400 invalid-body` with
the slot only in `detail` text, and a unique-key clash is `409 key-conflict` naming the key.
- a. **Recommended.** A `PrefixProblem` (a `Problem` whose slot `problem_field` is sent under the
  JSON key `field`, aliased as `problem_type` is `type`; value `prefix_name` or `namespace_iri`;
  the detail kept for both statuses): `422 invalid-prefix-declaration` for a rule of the form, `409 prefix-taken`
  for a prefix the tenant holds. A body that is not JSON or lacks a key stays `400 invalid-body`.
  Reason: a client places the message by the field without parsing text; typed in TypeScript.
- b. The generic answers (`400`/`409`) with the field in `detail` only.
Evidence: `problems.py:94-137`, `rp_api_entrypoints.yaml:67-95` (`Problem`, `InUseProblem`). → DEC-3.

**Q-6 What does the service read offer, and to whom?**
- a. **Recommended.** `collaboration.prefixes`, a sub-service: `mapping()` (prefix → namespace,
  one call), `entries()` (each with id and version), `declare`, `replace`, `remove`; each checks
  the tenant permission of Q-4. A job gets it through `kit.require_principal` then
  `kit.collaboration`, as for members. No `Session` read. Reason: a session checks no access; the
  job path exists since #527.
- b. Also `Session.prefixes()`: unchecked, a second path.
Evidence: `kit.py:509`, `kit.py:733`, archived `member-reads-for-jobs` DEC-1. → DEC-6.

**Q-7 Does the toolkit expand or compact CURIEs for the consumer?**
- a. **Recommended.** No. The toolkit serves the mapping; the consumer merges it with its other
  sources by its own precedence and resolves. Reason: the consumer already resolves against a
  dictionary (`fragment_check.py:189`) and merges file declarations
  (`target_versions.py:105-145`); precedence between sources is the consumer's.
- b. A `expand(curie)` helper: one more public name, and still no answer on precedence.
→ DEC-9.

**Q-8 What happens when a consumer does not import the module?**
- a. **Recommended.** No prefix routes; `collaboration.prefixes` raises `LookupError` naming the
  module (as `collections_of` without `rp_collections`). Reason: a silent empty mapping would bring
  back the false findings unseen.
- b. An empty mapping.
Evidence: `discussion.py:53-58`. → DEC-10.

**Q-9 What are the JSON field names?**
- a. **Recommended.** `prefix_name` and `namespace_iri`. Reason: `prefix` is already a slot of
  `rp_iris_services.yaml:126`, and the served TypeScript merges the served schemas into one module.
- b. `prefix` and `namespace`, the issue's words: a name clash to resolve in the generator.
→ design.md D-1.

**Q-10 Order and release.**
- a. **Recommended.** Two stages, two PRs, one release; no dependency on the sixth wave; rebase on
  whichever of `module-size-and-layers` and `catalogue-port` merges first (DEC-11).
- b. Wait for `module-size-and-layers` to merge first: the consumer's coverage gate waits longer
  (MWB2 `v2-06-coverage-and-checks` RISK-6).

**Q-15 (gate run 1, G) Four new names reserved for every consumer.** A served class's name may not
be declared by a consumer schema (`_clashes`, `rdf_persistence_generation/extensions/typescript.py:250-264`):
`PrefixDeclarationBody`, `PrefixProblem`, `PrefixEntry`, `PrefixList` become reserved for every
consumer, importer or not. The planner already dropped the `PrefixField` enum (the field is a
string) to keep it to four; the first consumer declares no `Prefix*` class (grep of its `models/`).
- a. **Recommended.** Accept the four names, listed in the release note. Reason: the toolkit's other
  served types work the same way; four is the least that types a body, an entry, a list and a problem.
- b. `Rp`-prefixed names (`RpPrefixEntry`, …): no likely clash, but unlike every other served name.
- c. Serve the list as an untyped JSON array: one name fewer, the client types it by hand (issue item 6).

**Q-16 (gate run 1, G) `rp_prefixes.ts` reaches every consumer.** Because `rp_api_entrypoints.yaml`
and `rp_collaboration_services.yaml` import `rp_prefixes` to reuse its two slots, the module becomes a
shared toolkit module (`_shared`, `typescript.py:337`) and its TypeScript is written for every
consumer, including one that does not import it.
- a. **Recommended.** Accept: one small file, no runtime effect; the release note says so.
- b. Give the served models slots of their own (no import): no shared module, but two pairs of slots
  with one meaning, and the served TypeScript merges schemas, so the names must differ again (Q-9).

## Round 1: general risks (R-0002)

**Q-11 What outside this work could change under it?**
- a. **Recommended: accept and watch.** `module-size-and-layers` lists `router.py`,
  `collaboration.py` and `kit.py` with ceilings; if it merges first, this change raises two
  ceilings by a few lines in its own diff (its DEC-3). `catalogue-port` moves listings behind a
  port; this change lists through `Session.graphs_with`, which that EPIC keeps for the toolkit's own
  services (its DEC-7). → RISK-1, RISK-2.
- b. Block on both: weeks of delay for the consumer.

**Q-12 Who is hurt, and how badly, if it goes wrong?**
- a wrong refusal (a valid `PN_PREFIX` refused): a person cannot declare a prefix; low.
- a wrong acceptance (an invalid namespace stored): a consumer resolves to a broken IRI; medium.
- a leak across tenants: high; prevented by the tenant database and tested (scenario "another
  tenant").
**Recommended:** test the pattern with a table of both kinds (RISK-3); accept the rest.

**Q-13 What do we accept?** No cap on the number of declarations, beyond the body limit and the
store; no paging of the list. **Recommended: accept** (people write tens to hundreds; the consumer's
sheet uses about 20). → RISK-4. Rejected: a cap of 1 000 (a rule nobody asked for).

## Round 1: what the EPIC must prove (test-scenario interview)

**Q-14 Which scenarios?** Recommended set, each in `features/prefix_registry.feature`:
- create then read back by the service in the same tenant; absent from another tenant;
- each rule of the form refused with its field (outline: empty, starts with a digit, ends with a
  dot, has a space, relative namespace, namespace without `#` or `/`);
- a taken prefix refused with `prefix_name`; two prefixes on one namespace both stored;
- replace and delete need the version (428 without, 409 stale);
- a reader without `modify` lists and is refused each write;
- a job acting as a member reads the mapping;
- a test sets a tenant's prefixes on the in-memory store;
- without the module, no route.
**Recommended: this set**, the consumer's acceptance being its first three lines.
