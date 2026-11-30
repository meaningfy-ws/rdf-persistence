# Design: toy-service-without-workarounds

> Derives from: EPIC `toy-service-without-workarounds` (`proposal.md`, issues #552, #553). Its DEC-1
> to DEC-10 are cited, not restated. Planning decisions are D-n, each a heading (`design.md#d-1`, …).

## Context

Code facts, read on `develop` at `6d5187e5` (v0.20.0). Line numbers move when
`generic-write-contract` stage 2 merges (it adds 9 lines to `router.py`); the builder re-reads them.

- `Collaboration.transition(iri, to, *, if_version, comment=None, command=None)`
  (`collaboration/services/collaboration.py` l.215) delegates to `Transitions.transition`
  (`collaboration/services/transitions.py` l.73-123): `read` required; `Forbidden` for a `modify`
  Prohibition, or an `annotate` one with a comment, or no role of the edge; `Conflict` for a stale
  `if_version` (checked before the workflow), no edge, or an unknown state; `InvalidBody` for an
  aggregate under no workflow or a missing required comment; a blank comment is none. It runs no
  consumer rule (l.167-211).
- `Collaboration.transitions(iri)` (`collaboration.py` l.234-239) delegates to
  `Transitions.transitions` (`transitions.py` l.125-141): `read` required (`NotFound` when nothing
  is visible, `Forbidden` when visible but not readable), `NotFound` when the aggregate is not
  stored, then the `Transition` activities of the tenant's provenance graph that used it, oldest
  first, ties by IRI (`activities_about`). `Transition` (`rp_workflow.yaml` l.79-108, generated in
  `rdf_persistence.collaboration.domain.generated.rp_workflow`) is an `Activity` (`id`,
  `was_associated_with`, `started_at_time`, `ended_at_time`, `generations`, `invalidations`) with
  `used_resource`, `from_state_iri`, `to_state_iri`, `transition_comment` (an IRI),
  `released_principals`; its payload slots are empty on a stored record.
- `DocumentApi.referrers` (`router.py` l.277-303) is the paging pattern: `page_request(params,
  REFERRERS_REFUSAL)` (`persistence/services/listing.py` l.155-165: `BadQuery` 400 for a filter or
  sort, else `list_request`'s limit and offset rules), `_require_stored`, the list from the
  collaboration, a slice, `model_response(ReferrerPage(...))`, JSON only. `ReferrerPage` is
  `rp_api_entrypoints.yaml` l.114-135; the schema already imports `rp_core`, `rp_access` and
  `rp_tenancy`.
- Since `replace-keeps-its-class` (v0.22.0, archived `2026-11-30-replace-keeps-its-class`) the
  parent's route serves a stored subclass fully, and `_require_stored` admits the route's class or
  one derived from it (PD-4). A subclass follows the first `workflow` annotation up its `is_a` chain
  (`workflow_name_of`, `schema/services/schema_structure.py` l.93-102): it inherits its parent's
  workflow or names its own. `Transitions.transition` takes the workflow from the **stored**
  aggregate's types (`workflow_of`, `workflows.py` l.114-128), not from the route's class, so a move
  on the parent's route follows the stored subclass's workflow with no route code of its own.
- `add_aggregate_routes` (`api/entrypoints/router.py` l.725-806) registers members and referrers
  under `{member}/…` with `may_read = Depends(gate.aggregate(rp_path, Action.READ))`, then returns
  early for a service-written root (l.802) before create, replace and delete.
- `DocumentApi.replace` (l.352-374): `accepted_media_type`, `matched_version(If-Match,
  self._version_of(...))` (`negotiation.py` l.200: 428 missing, 409 weak or stale), the body, then
  `self._response(read, media_type)`. `_require_stored` (l.305-313) answers `NotFound` for an IRI of
  another class. `read_model` (l.165-174) answers 415 for a non-JSON body; its `ValidationError` is
  `invalid-body` 422 (`problems.py` l.348).
- `kit.workflows` (`kit.py` l.271) is always a `Workflows`; `for_class(name)` (`workflows.py`
  l.226) answers the class's workflow or `None`.
- `TokenSigner(*, kid, audience, roles_claim, clock, key=None, algorithm=RS256)`
  (`testkit/tokens.py` l.70-94); `new_key(algorithm)` l.45-55; `shared_key()` l.58-67; testkit names
  load through `_LAZY_NAMES` (`testkit/__init__.py` l.45).
- `tests/toy_service.py` serves the toy library; `ToyService(schema=..., workflows=...)` (l.208-234)
  takes another schema and workflow files. Its `REVIEW_WORKFLOW` (`tests/fixtures/library/
  review.workflow.yaml`) gives every edge to `librarian`, and its roles file
  (`library.roles.yaml`) defines no `reviewer`. The route's scenarios need `in_review → accepted`
  and `in_review → draft` (comment required) for a `reviewer`, a tenant role with `read` only.
  **The tests of this change** (T1, T6) therefore write a review workflow into `tmp_path` with
  those two edges given to the fixture's `reader` (tenant level, `read` only), standing for
  `reviewer`; the step texts say "reviewer" and the step code grants `reader`. `ToyService` builds its signer
  as `TokenSigner(key=shared_key())` (l.235) and takes no key: task 1.5 adds a keyword
  `signing_key: SigningKey | None = None` (default `shared_key()`), so a feature step serves the
  toy with `file_key(tmp_path / "toy-key.pem")`. No other caller changes.

## Goals / Non-Goals

**Goals:** the three ADDED requirements of `specs/rp-service-api/spec.md` and
`specs/rp-testkit/spec.md` and the scenarios of `features/toy_service_without_workarounds.feature`,
in one stage.

**Non-Goals:** the EPIC's No-gos; any change to `Collaboration.transition`,
`Collaboration.transitions` or to what they refuse; the tutorial's rewrite (#597, the EPIC's
*Re-scope*).

## Decisions

### D-1

**The body** (DEC-1), in `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`: a class
`TransitionRequest` (`class_uri: rp:TransitionRequest`, description "The body of a move of an
aggregate along its workflow") with two new slots: `target_state` (required, `range: string`,
`pattern: "^[a-z][a-z0-9_-]*$"`, the pattern of `workflow_states`, description "The name of the
state the aggregate moves to") and `comment` (optional, `range: string`, description "A comment
posted with the move; blank is none").

**The history's page** (DEC-9, DEC-10), in the same file: the schema imports
`rdf_persistence/model/rp_workflow`; a class `TransitionPage` (`class_uri: rp:TransitionPage`,
description "One page of the recorded moves of an aggregate, oldest first") with a new slot
`transitions` (`range: Transition`, `multivalued: true`, `inlined_as_list: true`, required) and the
existing `total`, `limit`, `offset`, each required, as `ReferrerPage` uses them. If the generator
then emits `Transition` (or `Activity`) into the API package instead of importing it from
`rdf_persistence.collaboration.domain.generated`, the lead stops and asks: the import must not
duplicate a domain class (the same check applies to the classes of `rp_core` today).

The lead runs `make generate` once for both classes: the API module, its OpenAPI components and the
served TypeScript gain them; the toy fixture's goldens change with them.

### D-2

**The route** (DEC-1 to DEC-5), `DocumentApi.transition` in `router.py`, beside `replace`:

```python
async def transition(self, request: Request, caller: VerifiedCaller, checked: Authorised) -> Response:
    """Move the aggregate ``checked`` names to the body's state, if ``If-Match`` is current."""
    tenant, iri = checked.caller_access.tenant, checked.checked_target
    principal = Principal(id=caller.principal)
    media_type = accepted_media_type(request.headers.get(ACCEPT))               # 406
    expected = await matched_version(                                            # 428, 409
        request.headers.get(IF_MATCH), self._version_of(tenant, principal, iri)
    )
    body = await read_model(request, TransitionRequest, self._kit.max_body_bytes)  # 415, 413, 422
    async with self._kit.collaboration(checked) as collaboration:
        await self._require_stored(collaboration.session, iri)                   # 404, another class
        await collaboration.transition(
            iri, body.target_state, if_version=expected, comment=body.comment
        )
    read = await self._kit.aggregates.read(tenant, principal, iri, self._cls)
    return await self._response(read, media_type)                               # 200 + ETag
```

In `add_aggregate_routes`, after `referrers` and **before** the service-written early return (DEC-5):

```python
if kit.workflows.for_class(cls.name) is not None:
    docs.transition().add_to(router, f"{member}/transitions", HTTPMethod.POST, transition)
    docs.transitions().add_to(router, f"{member}/transitions", HTTPMethod.GET, transitions)  # D-6
```

with `transition` and `transitions` closures taking `checked: Authorised = may_read` (DEC-2, DEC-9). The order of checks is
the replace's: `Accept`, `If-Match`, the body, then the move. The answer's `ETag` is that of the
read after the move (RISK-5: a write landing in between shows its version).

**A stored subclass on its parent's route** (`replace-keeps-its-class`). The route reads the
stored class through `_require_stored` and moves through `Collaboration.transition`, which takes
the workflow from the stored aggregate's types: a `SpecialIssue` stored under `magazines` moves by
its own workflow (its parent's, or one it names itself), with no code in the route (T8). The answer
renders the stored class, as the parent's read does. Registration stays on the route's class
(`for_class(cls.name)` above): a route class under no workflow has no `…/transitions` path, even if
a subclass it serves names a workflow (decided by the owner on 2026-11-30: a No-go of the EPIC,
with its trigger).

### D-3

**The OpenAPI operation**, `AggregateOpenApi.transition()` in `openapi.py`, as `replace()` is
built: request body `TransitionRequest` (JSON only), response 200 with the class's document (JSON
and JSON-LD), the `If-Match` header required, and the problem responses 401, 403, 404, 406, 409,
413, 415, 422, 428. Summary "Move a {class} along its workflow". `AggregateOpenApi.transitions()`,
as `referrers()` is built: the `limit` and `offset` query parameters, response 200 `TransitionPage`
(JSON), problems 400, 401, 403, 404. Summary "The moves of a {class}". The toy OpenAPI golden
changes for `Book` only.

### D-4

**`file_key`** (DEC-6, DEC-7), in `rdf_persistence/testkit/tokens.py` beside `new_key`:

1. `path = Path(path)`. If `path` exists: read it; `serialization.load_pem_private_key(data,
   password=None)`; on `ValueError`/`TypeError` (not a PEM key, or encrypted) raise
   `ValueError(f"{path} holds no unencrypted PEM private key")`; if the key does not fit
   `algorithm` (the rule of `new_key`: RSA for RS*/PS*, the curve of ES256/384/512, Ed25519 for
   EdDSA) raise `ValueError` naming the path and the algorithm. Return the key. The file is never
   written.
2. Else: `key = new_key(algorithm)`; `pem = key.private_bytes(PEM, PKCS8, NoEncryption())`;
   `fd, tmp = tempfile.mkstemp(dir=path.parent)` (mode `0600`), write `pem`, close; then
   `os.link(tmp, path)`; on `FileExistsError` (another process won the race) go to step 1; always
   `os.unlink(tmp)`. A missing parent folder raises `FileNotFoundError`, unchanged.

Signature `def file_key(path: str | os.PathLike[str], algorithm: str = RS256) -> SigningKey`. The
docstring says: for tests and toy servers only; the file holds a private key in clear; keep it out
of version control. Exported lazily: `"file_key": ("rdf_persistence.testkit.tokens", "file_key")`
in `_LAZY_NAMES`, the name in `__all__` and in the `TYPE_CHECKING` block.

### D-5

**Docs.** `tutorials/toy-service.adoc` is not touched: its rewrite is #597's (the EPIC's
*Re-scope*).
- `howto/workflow.adoc`, *Make a transition*: first the HTTP route (body, `If-Match`, the answer,
  the refusals with their statuses), then the in-process call as today; *Read the history*: first
  `GET …/transitions` (paging, the page's fields, that a comment is named by IRI), then the call.
- `reference/http-api.adoc`, *The routes*: the rows `POST …/{id}/transitions` and
  `GET …/{id}/transitions`; *Bodies*: `TransitionRequest`; *Listings and paging*: `TransitionPage`.
- `user-manual/test.adoc`, *The fakes*: one sentence and an example of `file_key` for a server and
  a client in two processes.
- The public-API partial regenerated; `CHANGELOG.md` *Unreleased*: the What Changes of the EPIC,
  saying that the two routes are new on every class under a workflow (RISK-2). No new page:
  `questions.adoc` unchanged.

### D-6

**The history route** (DEC-9, DEC-10), `DocumentApi.transitions` in `router.py`, beside
`referrers`, built as it is:

```python
async def transitions(self, request: Request, checked: Authorised) -> Response:
    """One page of the recorded moves of the aggregate ``checked`` names, oldest first."""
    paging = page_request(request.query_params.multi_items(), TRANSITIONS_REFUSAL)  # 400
    iri = checked.checked_target
    async with self._kit.collaboration(checked) as collaboration:
        await self._require_stored(collaboration.session, iri)                     # 404
        moves = await collaboration.transitions(iri)                                # 403, 404
    page = TransitionPage(
        transitions=moves[paging.offset : paging.offset + paging.limit],
        total=len(moves), limit=paging.limit, offset=paging.offset,
    )
    return model_response(page)                                                     # 200, JSON
```

`TRANSITIONS_REFUSAL = "the moves of an aggregate are listed oldest first; only limit and offset
are taken"`, beside `REFERRERS_REFUSAL`. No `hidden_count`: every move of an aggregate the caller
may read is readable (`rp-workflow`). `Accept` is not negotiated, as for the referrers. The
records are served as stored, `transition_comment` an IRI (Rabbit-holes).

## Algorithm / approach

Worked example (D-2). Tenant L; Ada holds `librarian`, Rita `reviewer` (read only). Book B in
`draft` at version v1. Ada sends `POST /libraries/L/books/B/transitions`, `If-Match: "v1"`, body
`{"target_state": "in_review"}`: `may_read` passes, `matched_version` gives v1, the body parses,
`collaboration.transition(B, "in_review", if_version="v1")` stores v2; the read answers B with
`workflow_status` `…/review/in_review` and `ETag: "v2"`, status 200. Rita's `PUT` of B answers 403
(no `modify`). Ada's move to `accepted` at v2 answers 403 (`librarian` is not on that edge); Rita's
answers 200 with `ETag: "v3"`. A second move by Rita at v2 answers 409 (stale). A body
`{"target_state": "Accepted!"}` answers 422 before any read of the workflow.

Worked example (D-6). After those two moves, Rita sends `GET /libraries/L/books/B/transitions`:
200, `{"transitions": [{"id": …, "used_resource": B, "from_state_iri": …/draft, "to_state_iri":
…/in_review, "was_associated_with": [ada's IRI], …}, {… …/in_review → …/accepted, rita …}],
"total": 2, "limit": <the default>, "offset": 0}`. `?limit=1&offset=1` answers the second move
only, `total` 2. `?sort=id` answers 400. A caller who sees nothing of B answers 404; after B is
deleted, 404 (the records stay in the provenance graph).

Worked example (D-4). A toy server process calls `file_key("toy-key.pem")`: it finds no file,
writes a fresh RSA key and returns it. A client script in another process calls
`file_key("toy-key.pem")` and loads the same key; `TokenSigner(roles_claim="roles", key=key)` signs
with kid `test-key-1`; the server's verifier fetches its own signer's JWKS (the same public key
under the same kid) and accepts the token. After a restart the server loads the file: tokens
signed before the restart still verify until they expire.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Check `modify` on the move | `may_read`, then `Collaboration.transition` | A reviewer moves what it may not edit (DEC-2) |
| Re-check edges, roles or comments in the route | Call `Collaboration.transition` only | One check: the route and an in-process call agree |
| A hand-written pydantic model for the body | `TransitionRequest` generated from the schema | LinkML is the single source (PD-24) |
| Register the route after the service-written return | Before it | A service-written root under a workflow would lose it (DEC-5) |
| Read the provenance graph in the history route | `collaboration.transitions` | Its access check and its record filter stay the only ones |
| Answer the history as the generic `Page` with untyped items | `TransitionPage` of `Transition` | The contract says what a move holds (DEC-10) |
| Write the key file in place (`open(path, "w")`) | A temporary file, then `os.link` | A reader racing the writer could load half a key |
| Import `file_key` outside `testkit` or tests | Keep it in the testkit | Never a production path (No-gos) |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| No token, or a token the verifier refuses | `gate.caller` | 401, as every route |
| The caller sees nothing of the book | `gate.aggregate` | 404 `not-found` |
| The caller sees the book but may not read it | `gate.aggregate` | 403 `forbidden` |
| The IRI holds an aggregate of another class | `_require_stored` | 404 `not-found` |
| `Accept` neither JSON nor JSON-LD | `accepted_media_type` | 406 |
| `If-Match` missing, blank or malformed | `matched_version` | 428 `precondition-required` |
| `If-Match` weak or stale | `matched_version` / `Transitions` | 409 `conflict`, nothing stored |
| Body not JSON (`Content-Type`) | `read_model` | 415 |
| Body over `max_body_bytes` | `limited_body` | 413 |
| Body missing `target_state`, an unknown key, or a name off the pattern | `TransitionRequest` | 422 `invalid-body` |
| No edge from the current state, or no such state | `Transitions._edge` | 409 `conflict` |
| No role of the edge; a `modify` Prohibition; an `annotate` one with a comment | `Transitions` | 403 `forbidden` |
| The edge needs a comment and none or a blank one is sent | `Transitions` | 422 `invalid-body` |
| A write lands between the move and the read | not detected | the answer shows that write's version; the move stands |
| The book is deleted between the move and the read | `aggregates.read` | 404; the move and its record stand |
| A move or a history on a class under no workflow | routes not registered | 404 (no such path) |
| History: a filter, `sort` or `absent` in the query | `page_request` | 400 `bad-query` |
| History: `limit` or `offset` out of range | `list_request` | 400 `bad-query` |
| History: the caller sees nothing of the book, or it is not stored, or it is deleted | `gate.aggregate`, `_require_stored`, `Transitions.transitions` | 404 `not-found` |
| History: the caller sees the book but may not read it | `gate.aggregate` | 403 `forbidden` |
| History: an aggregate with no move yet | the empty list | 200, `transitions` `[]`, `total` 0 |
| History: a stored record that does not fit `Transition` | `activities_about` (the mapper) | `StoredDataInvalid`, 500, as for the in-process call |
| `file_key`: the file holds no PEM private key, or an encrypted one | `load_pem_private_key` | `ValueError` naming the path; file unchanged |
| `file_key`: the key does not fit `algorithm` | type check | `ValueError` naming path and algorithm |
| `file_key`: two processes create the file at once | `os.link` → `FileExistsError` | the loser loads the winner's key; both sign alike |
| `file_key`: the parent folder is missing | `mkstemp` | `FileNotFoundError`, propagated |

## Risks / Trade-offs

Each risk: what outside this work could change, who is hurt, what we do, what we accept.
**All accepted by the owner on 2026-11-30, as written** (RISK-6: readers see the full history;
a role-filtered history stays out of scope).

- **RISK-1** `generic-write-contract` stage 2 is not merged and edits `router.py`,
  `rp_api_entrypoints.yaml`, the generated API module and the goldens. Likelihood high if built in
  parallel; impact: conflicts in generated files, goldens regenerated twice. We do: build after it
  merges (tasks 0.1); if its route code moves (`DocumentApi` split, `_body` renamed), the builder
  follows the merged code, not D-2's line numbers.
- **RISK-2** A consumer that wrote its own transition route with extra checks now also has the
  generic route open for the same class (DEC-5, no opt-out): a principal with an edge's role can
  move without the consumer's checks. Likelihood medium, impact medium (a move the workflow file
  allows anyway). We do: the CHANGELOG entry names the new route and tells a consumer to state its
  rules as the edge's roles; we accept the rest. The trigger for an opt-out is in the No-gos.
- **RISK-3** A reader commits `toy-key.pem`, or copies the toy's `file_key` set-up to a
  deployment. Impact: a private key in a repository; a forgeable identity if a deployment trusted a
  `TokenSigner`'s JWKS. Likelihood low (the deployment uses `JwksTokenVerifier` against a real
  issuer, never the signer's transport). We do: the docstring and `user-manual/test.adoc` say
  "tests and toys only; keep it out of version control" (the tutorial says it in #597);
  `make check-architecture` keeps the library from importing the testkit.
- **RISK-4** The tutorial and the toolkit drift again (a route or a body renamed later).
  **Moved to #597 on 2026-11-30** (the EPIC's *Re-scope*, DEC-8 superseded): the tested
  `examples/toy-library/` the tutorial includes is that epic's answer. Until it lands the tutorial
  keeps its two workarounds, which still run against the toolkit (the generic route is added, not
  in place of the tutorial's own route).
- **RISK-5** A client trusts the answer's `ETag` as "the version my move made" while another write
  landed in between: its next write is refused 409 at worst. Low impact; accepted, as for the
  replace.
- **RISK-6** The history shows every reader of an aggregate who moved it and whom an edge released
  (`was_associated_with`, `released_principals`), over HTTP, to any client of the service. Who: the
  members of a tenant who expected moves to be seen only in the consumer's own screens. Likelihood
  medium, impact low: `rp-workflow` already gives a collaboration's reader the same records, and
  the read of the document shows its assignees. We do: `howto/workflow.adoc` says what the page
  holds; we accept the rest. A history filtered by role is a no-go of this change.

## Tests

Tier unit unless named. New tests, each written first and red:

| Id | Proves | File |
|---|---|---|
| T1 | the route: 200 with the moved document and the new `ETag`; a reviewer without `modify` moves; 403 for no edge role and for a `modify` Prohibition; 409 for a stale `If-Match` and for no edge; 428 without `If-Match`; 422 for a missing `target_state`, an off-pattern name, an unknown key and a missing required comment; 415 for a non-JSON body; 404 for an IRI of another class; the comment lands in the thread | `tests/unit/api/test_transition_route.py` (new; the `ToyService` fixture) |
| T2 | the route exists for `Book` (under `review`), a class under no workflow answers 404 on `…/transitions`; a service-written root under a workflow has it: `ToyService(schema=...)` (`tests/toy_service.py` l.213) over a copy of the toy schema in `tmp_path` with `Book` annotated `rp_writes: service` | `tests/unit/api/test_transition_route.py` |
| T3 | the OpenAPI document describes both operations (the move's body, `If-Match`, problems; the history's paging and `TransitionPage`) for `Book` only | `tests/unit/api/test_openapi.py` |
| T7 | the history: two moves answer two records oldest first with their states and agents and `total` 2; `limit=1&offset=1` the second only; no move: `[]`, `total` 0; a move with a comment names its comment's IRI; 400 for `sort`, a filter and a `limit` out of range; 404 for a caller who sees nothing, an IRI of another class and a deleted book; 403 for a caller who sees but may not read; a `reader` with no edge role reads it | `tests/unit/api/test_transitions_route.py` (new; the `ToyService` fixture) |
| T4 | `file_key` creates a file once and loads it after (same public numbers); mode `0600`; two loads in one test and a load from a fresh interpreter (`subprocess`, `sys.executable -c`) give one JWKS key; a non-PEM file and an encrypted PEM are `ValueError`, file untouched; an EC file for `RS256` is `ValueError`; a race of eight threads yields one key; a missing folder is `FileNotFoundError` | `tests/unit/testkit/test_file_key.py` (new) |
| T5 | `file_key` is a public, lazily loaded testkit name | `tests/unit/testkit/test_testkit_lazy_import.py` |
| T6 | the scenarios of `features/toy_service_without_workarounds.feature` on the test toy (`tests/toy_service.py`): the review story over the generic routes and its history, a move back needing its comment, a stale `ETag`, a client signing with the shared key file, a signer from another key refused. It replays no tutorial (DEC-8 superseded) | feature, `tests/feature/toy_service_without_workarounds.feature`, `tests/feature/test_toy_service_without_workarounds.py` |
| T8 | a stored subclass on its parent's route (`replace-keeps-its-class`), the stored class deciding the workflow: over a copy of the toy schema in `tmp_path` with `Magazine` annotated `workflow: review`, a `SpecialIssue` created through `magazines` moves `draft → in_review` on `POST /…/magazines/{id}/transitions` (200, the answer renders a `SpecialIssue`) and `GET` there lists the move; with `SpecialIssue` naming a second workflow written to `tmp_path` (states its parent's lacks), the move follows the subclass's edges (a state only it has: 200; an edge only the parent's workflow has: 409) | `tests/unit/api/test_transition_route.py` |

No test is moved or rewritten; the goldens (`tests/fixtures/library/golden/openapi/openapi.json`,
`served_typescript/rp_service.ts`, `web/src/domain/generated/rp_service.ts`) and
`tests/fixtures/public-surface.json` are regenerated, still run by the unit lane, and prove the
same contract with two more operations and classes. `tests/audit/scenario-map.csv`: one row per new
spec scenario.

## Open Questions

None. DEC-1 to DEC-9 were decided by the owner on 2026-11-30 (DEC-9 changed; DEC-8 later
superseded by the re-scope); DEC-10 (option a) and RISK-1 to RISK-6 were accepted the same day.
The case of a served parent under no workflow whose subclass names one, raised by the re-scope,
was decided by the owner the same day: kept as planned (D-2), a No-go of the EPIC with its trigger.

## Delivery decisions

Taken by the lead during delivery (R-0007), for the owner's validation at the end.

### D-7

**Frames of the imported activity classes in the API package.** Importing `rp_workflow` into
`rp_api_entrypoints.yaml` makes `make generate` write one JSON-LD frame per activity class the
schema now reaches (`Activity`, `Add`, `Assignment`, `PostComment`, `PostReply`, `Remove`,
`Replace`, `Transition`) into `rdf_persistence/api/entrypoints/generated/` and the toy's services
package, and their shapes into `shapes.ttl`. The Python module imports `Transition` from
`rdf_persistence.collaboration.domain.generated` and defines no copy, so D-1's stop condition does
not fire. The frames follow the generator's existing rule (one frame per activity class in every
package whose schema reaches it, as `core`, `collaboration`, `files` and `provenance` already
have); changing that rule is out of this change's scope.

### D-8

**The builders' gate is P-0049's, not `AGENTS.md`'s.** `AGENTS.md` names `make test-changed
check-quality` as the task gate with a lead seed; rule P-0049 has a builder run only the test files
it edits (red, then green) and `make lint check-quality` once, with no `make test-changed` and no
seed. The lead follows P-0049 and runs no `make test-seed` (P-0022: the seed only feeds
`make test-changed`); `make check-all` before the PR runs every test.

### D-9

**The route checks the stored class in the collaboration's session.** D-2's sketch calls
`_require_stored(collaboration.session, iri)`; on `develop` the referrers route opens a separate
`kit.session` for it. Either answers the same; the move uses the collaboration's own session
(`Collaboration.session`) so the check and the move share one session.

### D-10

**`ToyService`'s CRITICAL impact.** GitNexus rates `ToyService` (`tests/toy_service.py`) CRITICAL
upstream: 115 test call sites. Task 1.5 adds only the keyword `signing_key`, defaulting to
`shared_key()`, the key every caller gets today (design.md *Context*), so no call site changes
behaviour; `make check-all` runs all of them. The lead proceeds and shows this to the owner at the
end (AGENTS.md: a HIGH or CRITICAL impact goes to the developer).

### D-11

**The move's OpenAPI answer lists every representation the route serves.** D-3 says the 200
answer is "JSON and JSON-LD"; the route negotiates `Accept` as `replace` does
(`accepted_media_type`), so `AggregateOpenApi.transition()` documents the same representations as
`replace()` rather than fewer than it serves. The registration lives in a helper,
`add_workflow_routes`, which `add_aggregate_routes` calls before the service-written return (it
went over the complexity limit otherwise); task 1.3 adds the `GET` there. `TransitionRequest` is a
component of a service only when one of its classes follows a workflow.

### Process notes

- Task 1.3's builder wrote the history route before its tests (no red run). The reviewer checked
  that the tests fail without the route (a `GET` on the path answered 405 before it), so they were
  kept.
- `make check-all` ran once on the rebased head: one failure, the model-shape snapshot, refreshed
  with `make refresh-snapshot` (two classes added, nothing else) and that test file re-run alone
  (P-0049).

### Under the floor

The review (L2+L3, one pass, SMALL) found no Critical finding; these are rejected for this PR and
tracked in #607.

- W1 (L2) the full gate did not run on the final head: answered, the last commit only refreshes
  the model-shape snapshot and its test re-ran green (P-0049).
- W2 (L2) the "another class" tests ask an empty IRI, not one holding another class; their map
  row over-claims.
- W3 (L2) "a deleted book" deletes a book never moved.
- W4 (L2) no HTTP case for the move's Prohibition 403 or a caller who sees nothing: rejected, both
  proven a tier lower (P-0048).
- W5 (L2) "a role not on the edge" and "no If-Match" have no `scenario` map row.
- S1 (L2) the history's "reader with no edge role" claim is not proven.
- S2 (L2) the move's refusal table in `howto/workflow.adoc` omits the gate's 403, 406 and 413.
- S3 (L3) `DocumentApi.transitions` takes an unused `caller`.
