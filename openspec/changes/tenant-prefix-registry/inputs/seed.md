# Seeds of tenant-prefix-registry (secondary; never deleted or groomed)

Copied verbatim on 2026-12-01 from `temp/issues/653.md` (the issue body as fetched by the lead; the
issue had no comments then). The consumer evidence the planner read follows the issue, quoted with
its path.

---

# #653 A per-tenant prefix registry: stored, validated and served prefix declarations
Source: github.com/meaningfy-ws/rdf-persistence/issues/653, opened 2026-12-01


## Need

A consumer lets people write compact IRIs (CURIEs) in their own text. In Mapping Workbench 2 these
are ontology fragments (`epo:Lot / epo:ContractTerm / dct:Location`), and later its mappings. Each
CURIE must be resolved against prefixes the project chooses, not only against the declarations in
the RDF files it loaded:

- MWB2 v2-05's acceptance found 9 of 20 sampled `invalid` fragments to be false `unknown_prefix`
  findings: the people's sheet writes `epo:`, `dct:`, `epo-not:`, `cpov:`, `cv:`, `cccev:`, … while
  the ontology files bind ePO to `:` and Dublin Core to `dcterms`, and some prefixes are declared in
  no file (meaningfy-ws/mapping-workbench-v2#187).
- A file of declarations cannot carry the aliases: rdflib keeps one prefix per namespace per graph,
  and the aliases share namespaces (`epo`, `epo-not`, `epo-con` → the ePO namespace; `cpov`, `cv`,
  `cccev` → `http://data.europa.eu/m8g/`).

## What is asked

1. **Per-tenant storage.** A tenant holds a set of prefix declarations, each a prefix and a
   namespace IRI. Identity follows the toolkit's IRI policy (the toolkit mints; the consumer mints
   nothing).
2. **Validation, refused on write with a problem naming the field:**
   - the prefix is a non-empty Turtle `PN_PREFIX` (the empty prefix is refused);
   - the namespace is an absolute IRI ending in `#` or `/`;
   - one declaration per prefix in a tenant;
   - several prefixes may share one namespace (aliases are allowed, never merged).
3. **Served routes**: list, create, replace and delete, with the toolkit's version tokens on
   replace and delete, as for other tenant data.
4. **Access**: every reader of the tenant reads the declarations; any role holding `modify` in the
   consumer's role definitions edits them (in MWB2: owner, member, technical reviewer). No
   consumer-written access rule.
5. **A public read for services**: from a `Collaboration` (or its `Session`), the tenant's
   declarations as prefix → namespace, in one call. It must also work for a background job acting
   as a member (as `Collaboration` does since rdf-persistence#527).
6. **Generated client types**: the TypeScript types of the declaration and of its problems, among
   the toolkit's TypeScript modules, so a consumer's Web App needs no hand-typed shape.
7. **Testkit support**: the testkit's fakes hold and serve declarations, so a consumer's service
   tests can set a tenant's prefixes without a store.

## Input from MWB2's developer (preferences, not demands)

- **Where it lives:** the developer's modelling preference is that the declarations are held by the
  project, that is the tenant (MWB2's Q-2 (b)): part of the tenant's own data rather than a
  free-standing class each consumer draws. The toolkit decides how.
- **If a consumer must draw anything in its UML model** for the registry, MWB2 would draw it in its
  next EA round (round 35, after round 34, MWB2's Q-9 (a)). The preference is that it need not.

## Out of scope (for this issue)

- Using the registry to compact IRIs in served JSON-LD or Turtle.
- Discovering prefixes from prefix.cc or from loaded files.
- Any change to how a loaded graph's own declarations are read.

## Acceptance (what MWB2 will test from its side)

- A declaration created through the routes is returned by the service read (5) in the same tenant
  and is absent from another tenant.
- Each rule of 2 refuses a write with a problem naming the field; two prefixes on one namespace are
  both stored.
- A reader without `modify` reads the list and is refused a write.

Refs: meaningfy-ws/mapping-workbench-v2#187 (change `v2-05-prefix-map`).

---

## Consumer evidence read by the planner (mapping-workbench-v2, read only, 2026-12-01)

- `mwb2/domain/fragment_check.py:189-202`: the consumer resolves a CURIE itself, against a
  `prefixes: dict[str, str]` it is handed; an unknown prefix is the `unknown_prefix` finding.
- `mwb2/services/target_versions.py:105-145` (`_build`): that dictionary is built from the
  `@prefix` declarations of the loaded files (the first file that binds a prefix keeps it), then
  rdflib's default bindings for prefixes still free. The registry is a third source the consumer
  merges in, by its own precedence.
- `openspec/changes/archive/2026-12-01-v2-05-target-and-fragments/evidence/acceptance.md` §"The
  `unknown_prefix` investigation": every false finding is a prefix declared nowhere in the files
  (its namespace under another name, or not at all).
- `openspec/changes/v2-06-coverage-and-checks/design.md` OQ-3 and RISK-6: the consumer's
  coverage gate waits on #187 (false `unknown_prefix` until then).
- `models/technical/api.yaml` imports `rdf_persistence/model/rp_discussion` in a hand-written
  technical schema: a consumer adds a toolkit module by one import line, with no UML drawing.
- `models/mwb2_prefixes.yaml` is the prefix map of the consumer's EA model for the UML converter
  (one prefix per namespace); it is unrelated to a tenant's declarations.
