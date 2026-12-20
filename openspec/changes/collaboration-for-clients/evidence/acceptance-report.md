# Acceptance report: collaboration-for-clients

Written by the lead, 2026-12-20, for the change `openspec/changes/collaboration-for-clients`.

## 1. In short

A client application that lets people take work, comment on it and see who said what used to need
routes of its own beside the toolkit's. It had to read the assignee list, compute the new list and
retry on a conflict; it had no author names or addressable roles on a thread; and it could not
comment on an aggregate (a book, say) it knew only by its IRI (its web identifier). The toolkit now
answers each of these in one request, and through the toolkit's own access checks.

## 2. What was done

- **Stage 1, assignees** ([#1038](https://github.com/meaningfy-ws/rdf-persistence/pull/1038)):
  `POST` and `DELETE .../assignees/self` take or drop an aggregate in one idempotent request;
  `GET .../rp-assignable` lists the people a tenant may assign, with display names and roles, never
  an email.
- **Stage 2, threads** ([#1116](https://github.com/meaningfy-ws/rdf-persistence/pull/1116)): a
  thread page also carries `authors`, `audience_roles` (the roles a comment may address) and
  `caller_roles`; `GET` and `POST .../rp-comments?target=<iri>` read and post a thread by the
  target's IRI. How-to, reference page, CHANGELOG and scenario map were updated with each stage.

## 3. How it was done

The set of assignees is now computed inside one transaction, so the race is the toolkit's to settle.
Display names come from the identity provider in one batch call per page, and the page still
answers, without names, when the provider is missing or down. A thread by IRI resolves the target to
its aggregate and then runs the same code and gates as the member route. No existing answer changed.

## 4. Decisions to vet

- **DD-9 and DD-16, findings left under the floor** (not fixed, tracked as F-U1 to F-U8 in
  `tasks.md`). Consequence: an agent whose ceiling lacks `read` is still listed as assignable, and
  a read-prohibited target answers 403 where an unknown IRI answers 404. Recommendation: accept; fix
  F-U3 with the next access change.
- **DD-14**: the container-lane failure (DD-13) was already fixed on `develop`; no edit was made.
  Recommendation: accept.
- **DD-15**: a thread by IRI also answers 404 for the tenant root and an access-record IRI.
  Recommendation: accept; neither is a thread target.

## 5. Demo and assessment

The change defines no success measure of its own; this report takes the requirements of its four
specs as the criteria. Appetite is MEDIUM, so the demo is offered, not required. On 2026-12-20, on
`develop` at `6a7f3047d` (stage 2 merged), the lead ran the four feature files that drive the routes
through the HTTP router with a fake identity provider, and the unit tests of the same services:
`uv run pytest` of `tests/feature/test_assignee_routes.py`, `test_assignable_route.py`,
`test_thread_feature.py`, `test_target_thread_routes.py`, and the unit files for assignments,
assignable principals, roles and named principals: **134 passed**. `make check-map
CHANGE=collaboration-for-clients` passed (every scenario of the specs is named by a test row).

| Requirement | Result |
|---|---|
| Take or drop an aggregate in one request (`rp-workflow`, `rp-service-api`) | pass |
| Taking twice writes once; a refused caller writes nothing; a lost race is retried | pass |
| The tenant lists who may be assigned, with names; a provider outage gives no names, not a failure | pass |
| The thread page carries authors, audience roles and caller roles; one provider call per page | pass |
| A thread is read and posted by IRI; an unknown and a hidden target answer the same 404; no `annotate`, no body read | pass |
| Accounts' display names come in one port call (`rp-identity`) | pass |
| Declining a family also removes its new routes | pass |

## 6. Measurements

No measure defined by the PLAN. Gate evidence from the stage PRs: `make check-all` passed on both;
`make test-containers` passed (478) on stage 2.

## 7. Left open

- Follow-ups F-U1 to F-U8 (`tasks.md`) block nothing.
- The React discussion panel should show the new fields: tracked on
  [#1008](https://github.com/meaningfy-ws/rdf-persistence/issues/1008).
- Not re-run in this session: the container lane and the TypeScript client lane; their evidence is
  the stage PRs' recorded gates.
- The consumer can now retire its own take, drop, assignable-people and thread-name routes; that work
  is the consumer's.

## 8. Your answer

Reply `accept collaboration-for-clients` or `reject collaboration-for-clients: <what is wrong>`.
