# Design: toy-service-without-workarounds

> Derives from: EPIC `toy-service-without-workarounds` (`proposal.md`, issues #552, #553). Its DEC-1
> to DEC-9 are cited, not restated. Planning decisions are D-n, each a heading (`design.md#d-1`, …).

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
  (`library.roles.yaml`) defines no `reviewer`; the tutorial gives `in_review → accepted` and
  `in_review → draft` (comment required) to `reviewer`, a tenant role with `read` only.
  **The tests of this change** (T1, T6) therefore write the tutorial's workflow into `tmp_path`
  with the fixture's `reader` (tenant level, `read` only) standing for the tutorial's `reviewer`;
  the step texts say "reviewer" and the step code grants `reader`. `ToyService` builds its signer
  as `TokenSigner(key=shared_key())` (l.235) and takes no key: task 1.4 adds a keyword
  `signing_key: SigningKey | None = None` (default `shared_key()`), so a feature step serves the
  toy with `file_key(tmp_path / "toy-key.pem")`. No other caller changes.

## Goals / Non-Goals

**Goals:** the two ADDED requirements of `specs/rp-service-api/spec.md` and
`specs/rp-testkit/spec.md`, the scenarios of `features/toy_service_without_workarounds.feature`,
and the tutorial without its two workarounds, in one stage.

**Non-Goals:** the EPIC's No-gos; any change to `Collaboration.transition` or to what it refuses.

## Decisions

### D-1

**The body** (DEC-1), in `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`: a class
`TransitionRequest` (`class_uri: rp:TransitionRequest`, description "The body of a move of an
aggregate along its workflow") with two new slots: `target_state` (required, `range: string`,
`pattern: "^[a-z][a-z0-9_-]*$"`, the pattern of `workflow_states`, description "The name of the
state the aggregate moves to") and `comment` (optional, `range: string`, description "A comment
posted with the move; blank is none"). The lead runs `make generate`: the API module, its OpenAPI
components and the served TypeScript gain the class; the toy fixture's goldens change with it.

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
```

with `transition` a closure taking `checked: Authorised = may_read` (DEC-2). The order of checks is
the replace's: `Accept`, `If-Match`, the body, then the move. The answer's `ETag` is that of the
read after the move (RISK-5: a write landing in between shows its version).

### D-3

**The OpenAPI operation**, `AggregateOpenApi.transition()` in `openapi.py`, as `replace()` is
built: request body `TransitionRequest` (JSON only), response 200 with the class's document (JSON
and JSON-LD), the `If-Match` header required, and the problem responses 401, 403, 404, 406, 409,
413, 415, 422, 428. Summary "Move a {class} along its workflow". `make check-docs`'s OpenAPI
golden changes for `Book` only.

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

**Docs.**
- `tutorials/toy-service.adoc`: step 5 builds the signer as `TokenSigner(roles_claim=...,
  key=file_key("toy-key.pem"))` and says why (one key across processes and restarts; keep the file
  out of version control); the third part (the `Move` model and the `/moves` route) is removed and
  the text says the service serves `POST .../{id}/transitions`; step 6's `try_it.py` posts
  `{"target_state": ...}` to `f"{path}/transitions"`, its printed output unchanged except
  `ada: in_review 200`; step 7 drops the token printing from `__main__` and adds `token.py`, which
  builds the same signer from `toy-key.pem` and prints a token for the user named on its command
  line; the paragraph *Why the tokens come from the server process* and the table row *Tokens*
  are rewritten (a key file both processes read; the data still goes on restart).
- `howto/workflow.adoc`, *Make a transition*: first the HTTP route (body, `If-Match`, the answer,
  the refusals with their statuses), then the in-process call as today.
- `reference/http-api.adoc`, *The routes*: the row `POST …/{id}/transitions`; *Bodies*: the
  `TransitionRequest` body.
- `user-manual/test.adoc`, *The fakes*: one sentence and an example of `file_key` for a server and
  a client in two processes.
- The public-API partial regenerated; `CHANGELOG.md` *Unreleased*: the What Changes of the EPIC,
  saying that the route is new on every class under a workflow (RISK-2). No new page:
  `questions.adoc` unchanged.

## Algorithm / approach

Worked example (D-2). Tenant L; Ada holds `librarian`, Rita `reviewer` (read only). Book B in
`draft` at version v1. Ada sends `POST /libraries/L/books/B/transitions`, `If-Match: "v1"`, body
`{"target_state": "in_review"}`: `may_read` passes, `matched_version` gives v1, the body parses,
`collaboration.transition(B, "in_review", if_version="v1")` stores v2; the read answers B with
`workflow_status` `…/review/in_review` and `ETag: "v2"`, status 200. Rita's `PUT` of B answers 403
(no `modify`). Ada's move to `accepted` at v2 answers 403 (`librarian` is not on that edge); Rita's
answers 200 with `ETag: "v3"`. A second move by Rita at v2 answers 409 (stale). A body
`{"target_state": "Accepted!"}` answers 422 before any read of the workflow.

Worked example (D-4). The server process imports `app.py`: `file_key("toy-key.pem")` finds no
file, writes a fresh RSA key and returns it. The reader runs `uv run python token.py ada`:
`file_key("toy-key.pem")` loads the same key; `TokenSigner(roles_claim="roles", key=key)` signs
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
| A move on a class under no workflow | route not registered | 404 (no such path) |
| `file_key`: the file holds no PEM private key, or an encrypted one | `load_pem_private_key` | `ValueError` naming the path; file unchanged |
| `file_key`: the key does not fit `algorithm` | type check | `ValueError` naming path and algorithm |
| `file_key`: two processes create the file at once | `os.link` → `FileExistsError` | the loser loads the winner's key; both sign alike |
| `file_key`: the parent folder is missing | `mkstemp` | `FileNotFoundError`, propagated |

## Risks / Trade-offs

Each risk: what outside this work could change, who is hurt, what we do, what we accept.
**Status: proposed, owner to confirm.**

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
  issuer, never the signer's transport). We do: the docstring and the tutorial say "tests and toys
  only; keep it out of version control"; `make check-architecture` keeps the library from
  importing the testkit.
- **RISK-4** The tutorial and the toolkit drift again (a route or a body renamed later). We do:
  the feature test (DEC-8) replays the tutorial's story with its paths and bodies; we accept that
  the page's code is not executed as written (DEC-8, option b rejected).
- **RISK-5** A client trusts the answer's `ETag` as "the version my move made" while another write
  landed in between: its next write is refused 409 at worst. Low impact; accepted, as for the
  replace.

## Tests

Tier unit unless named. New tests, each written first and red:

| Id | Proves | File |
|---|---|---|
| T1 | the route: 200 with the moved document and the new `ETag`; a reviewer without `modify` moves; 403 for no edge role and for a `modify` Prohibition; 409 for a stale `If-Match` and for no edge; 428 without `If-Match`; 422 for a missing `target_state`, an off-pattern name, an unknown key and a missing required comment; 415 for a non-JSON body; 404 for an IRI of another class; the comment lands in the thread | `tests/unit/api/test_transition_route.py` (new; the `ToyService` fixture) |
| T2 | the route exists for `Book` (under `review`), a class under no workflow answers 404 on `…/transitions`; a service-written root under a workflow has it: `ToyService(schema=...)` (`tests/toy_service.py` l.213) over a copy of the toy schema in `tmp_path` with `Book` annotated `rp_writes: service` | `tests/unit/api/test_transition_route.py` |
| T3 | the OpenAPI document describes the operation (body, `If-Match`, problems) for `Book` only | `tests/unit/api/test_openapi.py` |
| T4 | `file_key` creates a file once and loads it after (same public numbers); mode `0600`; two loads in one test and a load from a fresh interpreter (`subprocess`, `sys.executable -c`) give one JWKS key; a non-PEM file and an encrypted PEM are `ValueError`, file untouched; an EC file for `RS256` is `ValueError`; a race of eight threads yields one key; a missing folder is `FileNotFoundError` | `tests/unit/testkit/test_file_key.py` (new) |
| T5 | `file_key` is a public, lazily loaded testkit name | `tests/unit/testkit/test_testkit_lazy_import.py` |
| T6 | the scenarios of `features/toy_service_without_workarounds.feature` (the tutorial's story; the shared key) | feature, `tests/feature/toy_service_without_workarounds.feature`, `tests/feature/test_toy_service_without_workarounds.py` |

No test is moved or rewritten; the goldens (`tests/fixtures/library/golden/openapi/openapi.json`,
`served_typescript/rp_service.ts`, `web/src/domain/generated/rp_service.ts`) and
`tests/fixtures/public-surface.json` are regenerated, still run by the unit lane, and prove the
same contract with one more operation and class. `tests/audit/scenario-map.csv`: one row per new
spec scenario.

## Open Questions

None blocking. DEC-1 to DEC-9 and RISK-1 to RISK-5 await the owner's confirmation
(`tasks.md`, *Open issues*); the PLAN follows the recommended options.
