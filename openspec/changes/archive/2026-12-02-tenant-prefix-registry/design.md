# Design: tenant-prefix-registry

> Derives from: EPIC `tenant-prefix-registry` (`proposal.md`, issue #653); DEC-n cited, not
> restated. Code: [`inputs/code-facts.md`](inputs/code-facts.md); patterns, sketches, tables:
> [`inputs/plan-detail.md`](inputs/plan-detail.md).

## Goals / Non-Goals

**Goals:** the requirements of `specs/rp-prefix-registry/spec.md` and `specs/rp-service-api/spec.md`,
and every scenario of `features/prefix_registry.feature`, in two stages. **Non-Goals:** the EPIC's
No-gos.

## Decisions

### D-1

**The module** (DEC-1 to DEC-3). `rdf_persistence/model/rp_prefixes.yaml`, `python_package`
`rdf_persistence.collaboration.domain.generated`, imported by `rp.yaml` and `rp_collaboration.yaml`.
Global slots `prefix_name` (`rp:prefixName`, string) and `namespace_iri` (`rp:namespaceIri`,
`range: uri`), **with no pattern**. Class `PrefixDeclaration` (`class_uri: rp:PrefixDeclaration`,
`mixins: [AggregateRoot]`), slots `id`, `prefix_name`, `namespace_iri`; its `slot_usage` makes both
required and carries the patterns (`PN_PREFIX`, namespace; plan-detail §1); annotations `rp_path:
rp-prefixes`, `rp_iri_type: rp-prefix`, `rp_writes: toolkit`; `unique_keys.prefix_key` on
`prefix_name` with `rp_unique_scope: tenant`. Names: `prefix` is a slot of `rp_iris_services.yaml`
and the served TypeScript merges the served schemas (Q-9). BMP only (RISK-3). The lock reads the
module as "class added", rule SAFE (`rdf_persistence_generation/lock.py:266`).

### D-2

**Technical models** (DEC-3, DEC-4, DEC-7); both schemas import `rdf_persistence/model/rp_prefixes`
and reuse its two slots. `rp_collaboration_services.yaml`: `PrefixEntry` (`id` uri, `prefix_id`
string "the id of the declaration in its path", `prefix_name`, `namespace_iri`, `version`, all
required) and `PrefixList` (`entries`, multivalued, inlined as list, required). A client replaces
or deletes at `…/rp-prefixes/{prefix_id}`. `rp_api_entrypoints.yaml`: `PrefixDeclarationBody`
(`prefix_name`, `namespace_iri` required, no pattern: a rule of form is the service's 422, never
the parser's 400); `PrefixProblem` (`is_a: Problem`, slot `problem_field`, string, required,
`alias: field` as `problem_type` is `type`: **the JSON key is `field`**, its value `prefix_name` or
`namespace_iri`); `ProblemSlug` gains `invalid_prefix_declaration`, `prefix_taken` (served
`invalid-prefix-declaration`, `prefix-taken`). No enum: four new served names, all reserved for
consumer schemas (D-7, Q-15).

### D-3

**The service** (DEC-6, DEC-8, DEC-10), `rdf_persistence/collaboration/services/prefixes.py` (new,
< 300 lines). `PrefixDeclarations(session, *, view, iris, mapper)` is the core, with no access check:

| Call | Steps |
|---|---|
| `entries()` | heads **first** (`find(PrefixDeclaration)`, `heads`), then `graphs_with(RDF.type, rp:PrefixDeclaration)`; join by IRI, drop the unjoined (E11); decode; sort by `prefix_name`; undecodable → `StoredDataInvalid` naming the IRI |
| `mapping()` | `{e.prefix_name: e.namespace_iri for e in entries()}` |
| `declare(prefix, ns)` | build `PrefixDeclaration` (id from `discussion.mint_iri`): a `ValidationError` becomes `InvalidPrefixDeclaration(field=loc[0])`; `session.add_graph`; a `KeyConflict` whose `keys` hold `prefix_key` becomes `PrefixTaken`; returns the `PrefixEntry` |
| `replace(id, prefix, ns, if_version)` | resolve (below); build as `declare`; `session.replace_graph(iri, triples, if_version)`; same two mappings |
| `remove(id, if_version)` | resolve; `session.remove(iri, if_version)` |

When both fields fail, `prefix_name` is named. The key holds only on a session built with the
schema's keys (`aggregate_keys(view)`), as every kit session is; `entries()` meeting one prefix
twice (a keyless session) raises `StoredDataInvalid` naming both IRIs (E10, RISK-6).
Resolve: `iris.aggregate(tenant, "rp-prefix", "rp-prefixes", id)` (`NotFound` for an id the policy
cannot mint); `session.heads([iri])` must name `rp:PrefixDeclaration`, else `NotFound`.
`PrefixRegistry(core, rules, caller, access)` is the face: `entries`/`mapping` call
`rules.require(caller, access, tenant, READ)`, the writes `MODIFY`, then delegate.
`Collaboration.__init__` receives `mapper` but does not keep it (`collaboration.py:57-62`): it
gains `self._mapper = mapper`. `Collaboration.prefixes` (property) builds it on first use and raises `LookupError("the schema does
not import rdf_persistence/model/rp_prefixes")` when `view.get_class("PrefixDeclaration")` is None.

### D-4

**Errors** (DEC-3), `core/domain/exceptions.py`: `InvalidPrefixDeclaration(InvalidBody)` with
`field`; `PrefixTaken(KeyConflict)` with `field = "prefix_name"`. `problems.py`: two `_ROWS`
entries, `ProblemSlug.INVALID_PREFIX_DECLARATION: ("Invalid prefix declaration", 422)` and
`ProblemSlug.PREFIX_TAKEN: ("Prefix taken", 409)` (`_kind` at `:68` reads `_ROWS` for every slug at
import), constants `INVALID_PREFIX_DECLARATION`, `PREFIX_TAKEN`; two `ERROR_KINDS` rows above their
bases. In `install_problem_handlers.mapped_error` (`:308-334`), beside the `InUse` branch: `if
isinstance(error, (InvalidPrefixDeclaration, PrefixTaken)): return
problem_response(prefix_problem(base, error))`. `prefix_problem` builds the `PrefixProblem` with
`problem_field` and **keeps the detail for both** (the 409 too, though 409 is not in `_EXPLAINED`,
`:147`): it names only the prefix the caller sent. Texts: plan-detail §2.

### D-5

**Routes** (DEC-4, DEC-5), `rdf_persistence/api/entrypoints/prefix_routes.py` (new, < 300 lines),
`add_prefix_routes(router, kit, gate)`, called by `build_router` after `add_tenant_routes` only when
`kit.view.get_class("PrefixDeclaration")` exists. Each closure takes `gate.tenant(Action.READ)` or
`gate.tenant(Action.MODIFY)`, builds `Gate.authorised(caller, access, access.tenant)` and opens
`kit.collaboration`:

| Route | Gate | Answer |
|---|---|---|
| `GET /{seg}/{t}/rp-prefixes` | read | 200 `PrefixList` |
| `POST /{seg}/{t}/rp-prefixes` | modify | 201 `PrefixEntry`, `ETag`, `Location` |
| `PUT /{seg}/{t}/rp-prefixes/{id}` | modify | 200 `PrefixEntry`, `ETag`; `If-Match` via `matched_version` |
| `DELETE /{seg}/{t}/rp-prefixes/{id}` | modify | 204; `If-Match` via `matched_version` |

Bodies are read with `read_model(request, PrefixDeclarationBody, kit.max_body_bytes)`; JSON only.
`Location` is the `PUT` path of the new entry. `matched_version(if_match, current)`'s `current` (for
`*` or a tag list) is the version of `session.heads([iri])` after the resolve, `NotFound` if absent.
`PrefixOpenApi` (same module) documents each operation with its problems.

### D-6

**Testkit** (DEC-8), `rdf_persistence/testkit/prefixes.py`: `async def declare_prefixes(session,
prefixes: Mapping[str, str], *, view, iris, mapper) -> list[PrefixEntry]`, one `declare` per item in
key order, through `PrefixDeclarations`; exported from `rdf_persistence.testkit`. Its docstring says the
session must carry `aggregate_keys(view)` (RISK-6).

### D-7

**Docs.** `howto/prefix-registry.adoc`, its question in `questions.adoc`, four rows in
`reference/http-api.adoc`, and the release note: contents in
[plan-detail §6](inputs/plan-detail.md#6-docs-and-release-note-design-d-7) (Q-15, Q-16).

## Delivery decisions

Taken by the lead during delivery (rule R-0007), shown to the owner at the end.

- **DD-1 (0.1).** Stage 1 branches from `1cf729401` (PR #672, the owner's decisions and
  `evidence/signoff.md`), not from `develop`, so builders read the decided PLAN; the branch is rebased
  once #672 merges. Serena runs on the worktree through `activate_project`.
- **DD-2 (1.1).** `PrefixDeclaration`, `PrefixEntry` and `PrefixList` are exported from
  `rdf_persistence` in 1.1, not 1.6: the toy library's generated code imports toolkit classes from the
  package root, so `make generate` fails without them. 1.6 keeps the two errors.
- **DD-3 (1.1).** The toy's `tests/fixtures/library/migrations/schema.lock.json` does not change: a
  consumer's lock holds its own classes only (it holds no toolkit `Comment` either). Only the toolkit
  lock gains `PrefixDeclaration`, as a class added, with no migration drafted.
- **DD-4 (1.2, 1.3).** 1.2 runs before 1.3, not beside it: `PrefixDeclarations.declare` maps to
  1.2's `InvalidPrefixDeclaration` and `PrefixTaken`, so 1.3 cannot go red then green without them.
  The lead fixed their constructors in 1.2's brief: `InvalidPrefixDeclaration(detail, *, field)`,
  `PrefixTaken(prefix_name, *, iris=(), keys=())`.
- **DD-5 (1.3).** `entries()` reads `graphs_with(RDF.type, rp:PrefixDeclaration)` for the IRIs, then
  `heads(iris)`, then `graphs_with` again for the content, joined by IRI. D-3's first step,
  `find(PrefixDeclaration)`, cannot work: `served_roots` leaves out a toolkit-written root (PD-11),
  as it does `Comment`, so `Session.find` refuses it. The guarantee of D-3 and E11 holds (no listed
  version newer than its content; unjoined dropped) at the cost of one more query. No library change.
- **DD-6 (0.1, 1.4).** The stage-start GitNexus index was not ready (`make reindex` queued behind
  other sessions' runs for over 30 minutes; the old index was 753 commits behind). Impact on
  `Collaboration.__init__` was read with Serena and Grep instead: its signature does not change and
  its ten constructors keep working (LOW). `ERROR_KINDS` is read in `problems.py` only (LOW).
  GitNexus impact runs before the stage's last commit, as the gate table asks.
- **DD-7 (1.4).** `Collaboration.prefixes` builds the registry on each access, not once: both
  objects hold only references, and the core's constructor raises E8's `LookupError`
  (`MODULE_MISSING`, stated once in `prefixes.py`). W3 sits in `tests/unit/api/` beside the kit it
  needs.
- **DD-8 (1.7).** F4, F5 and F8 are tagged `@stage2` and skipped by a `pytest_bdd_apply_tag` hook in
  `tests/feature/conftest.py`, removed in 2.7. F8 is skipped whole: pytest-bdd runs no half
  scenario and its first step is a route; its service half is proven by the unit E8 test.
- **DD-9 (1.8).** Four inventory guards the PLAN's "Tests moved or rewritten" missed failed the
  first `make check-all`: the collaboration root's imports, the model files, the toy's scoped keys
  (TC-01 now names the toolkit's `prefix_key` as its one exception) and the frames. Their expected
  values gain the module; two were renamed for the count in their names and re-keyed in the map.
  A fifth, the generator's root frames (`test_ext_jsonld_context.py`), failed the T3 run (the first
  run stopped before the generator lane); the lead fixed its expected list.
- **DD-10 (1.8, 2.7).** Each stage is reviewed by one grouped pass of **L2 and L3 together**, and
  the full review (L1, L2 and L3 as separate passes, L4 and L5 as one) runs once after stage 2: the
  owner's rule P-0005 and `develop/agents.adoc#challenge`, which override `epic-delivery`'s MEDIUM set
  (L1+L2; L3+L4+L5) in this repository.
- **DD-11 (2.3).** A body that does not parse, lacks a key or has another answers **422**
  `invalid-body`, not 400 as the `rp-service-api` delta and E4 said: the toolkit maps `invalid-body`
  to 422 everywhere (living `rp-service-api`, `problems.py`). The delta's sentence and E4 are
  corrected; no scenario changed. **Validated by the owner on 2026-12-02** ("I accept, as you
  recommend"): 422 stands, and DEC-3's wording ("a malformed body stays `400 invalid-body`",
  `proposal.md`) reads as the toolkit's existing answer, 422; its text is left as decided.
- **DD-12 (2.3).** `PrefixRegistry.version_of(object_id)` (access `modify`) gives `matched_version`
  its current version for `If-Match: *` and tag lists. `prefix_routes.py` imports `read_model` inside
  `add_prefix_routes`: `router.py` holds it and imports this module (moving the body readers out of
  `router.py` is a follow-up for `module-size-and-layers`).
- **DD-13 (2.4).** On `POST` and `PUT`, 422 is shared by `invalid-prefix-declaration` and
  `invalid-body`, and 409 by `prefix-taken` and `conflict`; only the prefix kinds carry `field`, which
  `PrefixProblem` requires (D-2). Those answers are documented `anyOf` `Problem` and `PrefixProblem`,
  not `PrefixProblem` alone (unlike `InUseProblem`, whose extras are optional). `openapi.py` adds the
  four prefix models to the components when the schema has `PrefixDeclaration` (`prefix_routes.py`
  imports `openapi.py`, so the list cannot live there).
- **DD-14 (2.7).** F4, F5 and F8 run; the `@stage2` hook is gone. F5's "declares … refused as
  forbidden" reuses the service step of the same wording, so it is refused `Forbidden` by the
  registry, not 403 by the route: the route's 403 is proven in `test_prefix_routes.py` (E7), and a
  route-only wording would change signed-off text.

### Full review (L1, L2, L3; L4+L5; PR #680): accepted findings

Re-labelled Critical by the lead, with the reason; fixed in the one fix pass.

- **F-4** (L2) `rp-service-api` says a refusal carries "a detail naming the value sent"; the 422
  detail is a fixed rule text (`prefixes.py` `DETAILS`) and the how-to says the detail never repeats
  the value. Critical: the code breaks a signed-off SHALL (plan-detail §2's texts contradicted it).
  Fix: the 422 detail names the value sent with its rule; the how-to says so; a test asserts it.
- **F-5** (L2) `howto/prefix-registry.adoc` awaits `fake_session(...)`, an async context manager.
  Critical: the published example fails when run. Fix: `async with fake_session(...) as session:`.
- **F-6** (L5) `PrefixDeclarations._resolve` builds the IRI from hard-coded `IRI_TYPE` and `RP_PATH`
  while `declare` mints from the schema's `rp_iri_type` and `rp_path`. Critical: it breaks principle
  2 (LinkML is the single source); a changed annotation would stop minted ids resolving. Fix:
  resolve with the class's annotations, read once in `__init__`.

Under the floor (not fixed):

- L1 S no cap on declarations: decided, RISK-4 and Q-13.
- L3 W `read_model` imported locally (a hidden cycle) and L3 W / L5 W `prefix_routes.py` imports nine
  private helpers of `openapi.py`: structure debt in `router.py`/`openapi.py`, the files
  `module-size-and-layers` splits; follow-up there (DD-12).
- L3 S, L5 S the module-imported test in three places (`declares_prefixes(view)`): follow-up with the
  above.
- L5 W `field = "prefix_name"` restated in the domain error and the service: two constants of one
  name; no behaviour risk.
- L5 S `prefix_problem` keeps the detail beside `problem_for`'s `_EXPLAINED`; L5 S `route_options`
  patched after the fact; L5 S `version_of` reads heads twice: local tidy-ups.
- L4 S repeated `current()` closure; L4 S `replace` reads the body after the resolve (it needs the
  version first only for `*`; harmless); L4 S field names as strings.
- L2 S the feature module's docstring says "stage 1"; L2 S `test_if_match_decides_a_replace`'s map
  row (DELETE is covered by F4 and the worked examples).
- Checker: no route-level test sends a listed entry's `prefix_id` to `PUT`/`DELETE`; the round trip
  is proven at service level (F-1, `test_rename_and_remove_follow_the_versions`).

### Stage 1 review (L2+L3, PR #674): accepted findings

Re-labelled Critical by the lead, with the reason; fixed in the one fix pass.

- **F-1** `prefixes.py` `_entry` builds `prefix_id` by `rsplit("/")`. Critical: under an IRI policy
  whose id is not the last segment, the id a client gets cannot address its own declaration; and it
  bypasses our `Iris.aggregate_id_of`. Fix: `prefix_id` from `self._iris.aggregate_id_of`; the test
  asserts the round trip through `replace`/`remove` instead of the split.
- **F-2** No test proves `rp-prefix-registry` "Prefixes SHALL be compared as sent, case included".
  Critical: a requirement with no test. Fix: in `test_prefixes.py`, `epo` and `EPO` in one tenant are
  both kept.
- **F-3** F7's steps read through `PrefixDeclarations`, not the collaboration's mapping the scenario
  names, and its Given sets state nothing reads. Critical: a signed-off scenario not exercised as
  written. Fix: the Given opens the in-memory tenant; the Then reads `collaboration.prefixes.mapping()`
  (or the face over that session).

Under the floor (not fixed):

- L2 W "no green full gate on the head": met by the full gates after the fix pass (T3).
- L2 S W3 repeats F6, T8 repeats F7: kept; each is the one check of its tier the PLAN names (T4, T8).
- L2 S branch inside `test_a_write_needs_modify`: style; the cases stay one per row.
- L2 S `tasks.md` 1.2 says 400: corrected in the text by the lead (the code answers 422).
- L3 S `entries()` reads content twice (DD-5): accepted cost; a `Session` IRI listing is a follow-up
  only if another toolkit-written root needs it.
- L3 S a `ValidationError` on `id` is reported as `namespace_iri`: the id is minted or resolved by the
  service, never sent; unreachable from a caller.
- Lead LF-2 `_taken` returns the same `KeyConflict`, raised `from` itself: harmless self-cause, no
  behaviour change.

## Worked examples

**W1 (aliases, tenants).** Tenant t1: `POST …/t1/rp-prefixes` `{"prefix_name": "epo",
"namespace_iri": "http://data.europa.eu/a4g/ontology#"}` → 201, `ETag: "v1"`; the same with
`"epo-not"` → 201. `collaboration.prefixes.mapping()` in t1 → both, same namespace; in t2 → `{}`.

**W2 (rename, versions).** `PUT …/rp-prefixes/{id of epo-not}`, `If-Match: "v1"`, prefix `epo` → 409
`prefix-taken`, `"field": "prefix_name"`; prefix `epo-con` → 200, `ETag: "v2"`; `DELETE` with
`If-Match: "v1"` → 409 `conflict`; with `"v2"` → 204.

**W3 (a job).** `kit.require_principal(t1, member, Action.READ)` → `kit.collaboration(…)` →
`prefixes.mapping()` gives W1's mapping (plan-detail §4).

## Anti-patterns

| Don't | Do | Why |
|---|---|---|
| Check the prefix in Python beside the schema | The slot pattern, raised by the generated model | One source (LinkML) |
| Pre-read "is this prefix used?" before `add_graph` | The tenant-scoped key in the commit | A pre-read races |
| Put patterns on `PrefixDeclarationBody` | Plain strings; rules on the domain model | Else 400, not the 422 with its field |
| A job reads through `Session` | `require_principal` + `collaboration.prefixes` | A session checks no access |
| Grow `router.py`, `collaboration.py` | New modules `prefix_routes.py`, `prefixes.py` | 300-line rule |

## Error matrix

| # | Failure | Detected by | Answer | Test |
|---|---|---|---|---|
| E1 | Prefix not `PN_PREFIX` (empty, `1a`, `a.`, `_a`, `a b`) | model pattern | 422, `field` `prefix_name` | T1, F2 |
| E2 | Namespace relative, or not ending `#`/`/` | model pattern | 422, `namespace_iri` | T1, F2 |
| E3 | Prefix held by another declaration (create, rename, concurrent) | key guard at commit | 409 `prefix-taken` | T2, T7, F3 |
| E4 | Media type not JSON / body not parsing, key missing or extra | `read_model` | 415 / 422 `invalid-body` (DD-11) | T5 |
| E5 | No `If-Match` / stale version | `matched_version`, `replace_graph` | 428 / 409 `conflict` | T5, F4 |
| E6 | Id not mintable, no aggregate, or not a declaration | `iris.aggregate`, `heads` | 404 | T3, T5 |
| E7 | Caller lacks `modify` (sees tenant) / sees nothing | tenant gate, `rules.require` | 403 / 404 | T4, F5 |
| E8 | Module not imported | `view.get_class` | no routes; `LookupError` | T3, T6 |
| E9 | A stored declaration does not decode | mapper | 500 `internal-error`, IRI logged | T3 |
| E10 | One prefix stored twice (keyless session) | `entries()` | 500 `internal-error`, both IRIs logged | T3 |
| E11 | A write between `entries()`' reads | heads first, join by IRI (plan-detail §4) | stale `If-Match` → 409; unjoined: dropped | T3 |

## Risks

| Id | Risk | Likelihood | Impact | Response |
|---|---|---|---|---|
| RISK-1 | `module-size-and-layers` merges first: ceilings on `router.py`, `collaboration.py`, `problems.py`; `rp_access_services.yaml` renamed `rp_access_callers.yaml`; `VerifiedCaller`, `CallerAccess` moved to `access.adapters.generated.callers`; `rp_api_entrypoints.yaml:24` (beside 2.1's import) edited | high | low | Accept: 0.1 records what landed; tasks import the moved names, raise ceilings in their diff (its DEC-3) |
| RISK-2 | `catalogue-port` changes `Session.graphs_with` | low | low | Accept: it keeps it for the toolkit's services (its DEC-7) |
| RISK-3 | The pattern refuses a valid prefix (or one beyond the BMP) | low | low | Mitigate: T1's table; accept BMP-only (plan-detail §1) |
| RISK-4 | No cap on declarations; unpaged list | low | low | Accept (Q-13) |
| RISK-5 | A consumer forgets the import; its job's read fails | medium | medium | Mitigate: `LookupError` names the module (E8); the how-to says it |
| RISK-6 | A hand-built session without keys stores a prefix twice | low | medium | Mitigate: E10 fails loud; `declare_prefixes` and T2 pass `keys=aggregate_keys(view)` |

## Test design

| T | Tier, file | Proves |
|---|---|---|
| T1 | unit `tests/unit/collaboration/test_prefix_rules.py` | plan-detail §3's table: each prefix and namespace accepted or refused, with its field |
| T2 | unit `tests/unit/collaboration/test_prefixes.py` | declare, aliases, taken (create, rename), replace, remove, sort, mapping, on `fake_session` |
| T3 | unit, same file | E6, E8, E9; another tenant sees nothing |
| T4 | unit `tests/unit/collaboration/test_prefix_registry_access.py` | read for readers; writes refused without `modify`; job via `require_principal` |
| T5 | unit `tests/unit/api/test_prefix_routes.py` | each route, status, headers, E4, E5, E6, E7; `PrefixProblem` body |
| T6 | unit `tests/unit/api/test_prefix_routes.py` | no route without the module; OpenAPI lists the four operations |
| T7 | integration `tests/integration/api/test_prefix_routes_fuseki.py` | two concurrent creates of one prefix: one 201, one 409 on Fuseki |
| T8 | unit `tests/unit/testkit/test_declare_prefixes.py` | `declare_prefixes` then `mapping()` |
| F1–F8 | feature `tests/feature/prefix_registry.feature` | the change's feature file, verbatim |

Tests moved or rewritten: [tasks.md](tasks.md#tests-moved-or-rewritten).
