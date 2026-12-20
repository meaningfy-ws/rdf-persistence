# Questions for the owner (secondary; never groomed)

Raised 2026-12-08 by the planner while deriving the PLAN. One round. Until answered, the PLAN
applies each recommendation; an answer other than it is folded in before stage 1 (tasks 0.2).

## Q-1 Where the tenant-level routes live, and where the target of a post goes

The EPIC's DEC-4 names `GET {t}/comments?target=<iri>` and `POST {t}/comments` with the target in
the body. Two problems found in the code:

- Every tenant-level toolkit route starts with `rp-` (`rp-search`, `rp-lookup`, `rp-events`,
  `rp-transactions`), because a consumer class served at `{t}/comments` would clash with
  `{t}/comments`.
- Every comment `POST` today refuses a caller without `annotate` before reading the body. With the
  target in the body, the body must be read first, from any signed-in caller.

Options:

- **(a) `{t}/rp-comments` and `{t}/rp-assignable` (the latter also in place of DEC-2's unnamed
  tenant route); the `POST` takes `?target=` like the `GET`.**
  Recommended: no clash with a consumer's class, and the refusal stays before the body is read.
- (b) DEC-4 as written: `{t}/comments`, the target in the body.
- (c) `rp-` paths, but the target in the body.

## Q-2 Who may list the people a tenant can assign

`rp-assignable` lists each principal granted on the tenant, with their roles and display name (no
email). Anyone who sees it learns who else works in the tenant.

- **(a) Anyone who may read the tenant.** Recommended: the screen that assigns work is used by
  reviewers and editors, who read but do not administer; the grants route stays for
  administrators.
- (b) Only who may modify the tenant.
- (c) Only who may administer the tenant (as the grants route).

## Q-3 A reader who may see an aggregate but not read it, asking for its thread by IRI

DEC-4 says an "unreadable" target answers the same 404 as a missing one. The thread on the
aggregate's own path answers 403 in that case (the caller sees the aggregate but lacks `read`).
That 403 depends only on the caller's grants, never on whether the aggregate is stored, so it
reveals nothing.

- **(a) Answer as the aggregate's own thread: 403 there, 404 for missing, foreign and unseen
  targets.** Recommended: one behaviour for both routes, which DEC-4 also asks ("the same gates
  and answers"), and no existence oracle.
- (b) 404 for every refusal of the by-IRI route, 403 included.

## Q-4 Which roles the composer offers as a comment's audience

DEC-3 says `audience_roles` lists the roles defined at tenant level. But a comment may today
address a role defined at any level, and after the fix #977 still a tenant-level or an
aggregate-level role (an `owner` of one aggregate, say). With tenant-level only, a screen that
offers `audience_roles ∩ caller_roles` hides `owner` from its holder, though the server accepts it.

- **(a) Tenant and aggregate level: every role the server accepts as an audience.** Recommended:
  the list matches what a post accepts, so a screen never hides a valid audience.
- (b) Tenant level only, as DEC-3 says; aggregate-level audiences are left to the client.

## Sign-off

The scenarios in `specs/` (rp-workflow, rp-discussion, rp-identity, rp-service-api) are what
delivery will prove. The owner signs them off with the answers.

## Answers

2026-12-08, the owner, as written: "a for all four, scenarios signed off". Q-1 (a), Q-2 (a),
Q-3 (a), Q-4 (a): each the PLAN's recommendation, so the PLAN stands as gated. DEC-2, DEC-3 and
DEC-4 of the proposal are re-shaped to match, each marked with the date and the question.
