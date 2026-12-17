<!-- Parents: openspec/specs/rp-workflow (assignees), openspec/specs/rp-discussion (threads),
     openspec/specs/rp-service-api (the route families). Seeds: inputs/seed.md and inputs/issues/. -->

# EPIC: Collaboration a client can use without its own routes

> **Status 2026-12-18 (portfolio review):** stage 1 (assignees) is delivered (#1038). Stage 2
> (threads: #978, #979) is next and waits for nothing. `react-layer-follow-ups` starts after it.

> Shaped 2026-12-08 by the coordinator from the consumer's issues #976, #978, #979 and the rest of
> #950, on the owner's instruction "work on work shaping and planning for these issues" and "continue
> without questions". Every DEC below is the coordinator's choice; the owner may overrule any of them
> at the PLAN's sign-off. Not planned: the PLAN is derived in its own session (`epic-planning` step 6).

**Golden-thread parent:** `rp-workflow` (assignees) and `rp-discussion` (threads), served by the
`assignees` and `comments` families of `rp-service-api`.

## Appetite

**MEDIUM** (2 stages). One capability made complete for clients: the collaboration routes answer
what a screen needs in one request. It adds routes and fields and changes no answer (no break).

## Why

At v0.40.0 a consumer still serves its own routes beside the toolkit's collaboration families.
- **Taking or dropping work** means reading the assignee set, computing the new set and retrying on
  409, because `PUT {member}/assignees` replaces the whole set under `If-Match` (#976).
- **Rendering a thread and its composer** needs the authors' display names and the roles a comment
  may address. The thread answer carries neither (#978).
- **Commenting on a referenced aggregate** that a client knows only by its IRI means mapping the IRI
  to a path first (#979).

Each consumer writes this again, and each copy bypasses the toolkit's gates.

## Solution outline

- **Stage 1: assignees.** A caller can take or drop an aggregate with one idempotent request. A
  screen can list the people it may assign.
- **Stage 2: threads.** One read gives a screen everything it needs to render a thread and its
  composer. A client posts and reads a thread knowing only the target's IRI.

Both stages answer through the families that exist today, so `declined_routes` still declines them.

## Key decisions

- **DEC-1 (#976.1): caller-relative routes.** `POST {member}/assignees/self` and
  `DELETE {member}/assignees/self` are added. They need no `If-Match` and are idempotent: nothing is
  written when nothing changes. `Collaboration.assign` decides them exactly as it decides the `PUT`,
  and they answer like the `PUT`.
  - Reason: the race is the toolkit's to settle, inside one transaction.
  - Rejected: a `PATCH` with add and remove operations. It is wider than the story.
- **DEC-2 (#976.2): an "assignable" read.** A tenant route in the `assignees` family,
  `GET {t}/rp-assignable`, open to any reader of the tenant, lists the principals who hold a
  tenant grant there (re-shaped 2026-12-08, owner Q-1 a and Q-2 a).
  - Each principal carries the display name from the identity port and the tenant roles it holds,
    never an email.
  - When the identity port is unwired or unavailable, the names are empty. The read does not fail.
  - Reason: the grants say who may be assigned. The provider only adds names.
  - Rejected: serving `Identity.list_accounts`. It names people of every tenant.
- **DEC-3 (#978): enrich the thread page.** `ThreadPage` gains three fields:
  - `authors`: principal and display name, for the page's comments only. It is empty when the
    provider is unavailable.
  - `audience_roles`: the roles a comment may address, defined at tenant or aggregate level
    (re-shaped 2026-12-08, owner Q-4 a; was "tenant-level").
  - `caller_roles`: from `Collaboration.roles_held`.

  The fields are additive, so this is not breaking.
  - Reason: one request per render.
  - Rejected: a sibling read. It costs two requests and a second gate.
- **DEC-4 (#979): thread routes by IRI.** Two tenant-level routes are added in the `comments` family:
  `GET {t}/rp-comments?target=<iri>` and `POST {t}/rp-comments?target=<iri>`.
  - They resolve the IRI to its aggregate and its class, then apply the same gates and answers as
    the member routes.
  - A target that is missing, outside the tenant or that the caller can see nothing of answers
    the same 404 (no existence oracle). A caller who sees it but may not read it gets 403, as on
    the member route.
  - Re-shaped 2026-12-08 (owner Q-1 a, Q-3 a): was `{t}/comments` with the target in the body of
    the `POST`, and 404 for every unreadable target. The `rp-` prefix keeps a consumer class at
    `comments` from clashing; the query keeps the `annotate` check before the body is read.
  - Rejected: a general IRI-to-path lookup route. It is useful, but it is a new family with its own
    gate, and no story asks for it beyond comments.
- **DEC-5: #950 is split, not absorbed whole.**
  - Item 1 (anchored comments) is done by `model-extension` stage 1 (#972, in 0.41.0). It is closed
    with that note.
  - Item 3 (the service agent's provenance on a comment or upload) goes to `mcp-surface` stage 3,
    the one that needs it.
  - Item 2 (sweep and application-data routes) stays trigger-gated in #950.
- **DEC-6: #977 is not here.** The comment audience must refuse a system-level role. That is a
  correctness fix for 0.41.0, done in the fix session (`README.md`, ninth wave).

## Rabbit-holes

- **One identity call per thread page.** Look the authors up in one batch, never one call per
  comment. Test the case where the provider is down. Do not cache names across requests in this
  epic.
- **Fine-grained access (`fine-grained-access` s2, PR #994)** may hide slots of the target. A thread
  by IRI must not reveal a hidden target's class in its 404.
- **The React layer's discussion panel** (`react-layer` s3) may have worked around #978. Read its
  `evidence/friction.md` at PLAN time and adopt the new fields there in a follow-up, not in this
  epic.

## No-gos

- No email address in any answer.
- No change to `PUT {member}/assignees` or to any existing answer.
- No notifications, mentions or unread counts.
- No writes to the identity provider.
- No route outside the `assignees` and `comments` families.

---

## What Changes

- `assignees` family: `POST` and `DELETE {member}/assignees/self`; a tenant read of the assignable
  principals.
- `comments` family: `ThreadPage` gains `authors`, `audience_roles` and `caller_roles`; tenant-level
  thread routes by target IRI.
- The OpenAPI document, the typed client (regenerated) and the how-to
  `howto/serve-collaboration-routes.adoc`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-workflow`: caller-relative assignment and the assignable read.
- `rp-discussion`: the enriched thread page and threads by target IRI.
- `rp-service-api`: the new routes of both families.

## Impact

Code: `api/entrypoints/assignee_routes.py`, `thread_routes.py` and `route_assembly.py`;
`collaboration/services/collaboration.py` and `discussion.py`; the API schema and the typed client.
For the consumer, its own take, drop, assignable-people and thread-names routes can be retired.
Position: after `fine-grained-access` s2 (#994) merges, because both touch the collaboration
services.
