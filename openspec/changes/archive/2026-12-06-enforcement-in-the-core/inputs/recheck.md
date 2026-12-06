<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of B5's findings on develop at `78694b38b` (2026-12-04)

The review was pinned at `1431881bb`; 67 commits later none changes how access is enforced. The
only related commit, `658a087ec`, adds `StoredDataInvalid` to `except` clauses (`access.py:168`,
`write_guards.py`, `discussion.py`, `aggregate_activities.py`, `relay.py`). Paths are under
`rdf_persistence/` unless they start with `tests/` or `openspec/`. Read by a read-only helper and
the planner; the planner verified each row marked *(read)*.

| Finding | Result | Evidence today |
|---|---|---|
| F-P5-005 | still open *(read)* | `api/entrypoints/auth.py:26-103` `Gate` is the only caller of `AccessRules.require` for a request (`check` `:43-57`); `ServiceKit.require`, `require_principal`, `require_aggregate`, `authorise` `kit.py:502-594`. No policy port anywhere. |
| F-P4-004 | partly there | Read Prohibitions are filtered before paging: `AccessRules.hidden_graphs` `access.py:350-363` → `ListPlan.hidden_graphs` (`listing.py:336-340`, `:575-581`, `sparql_catalogue.py:256`); only api code passes it (`router.py:342`, `:385`, `kit.py:799`, `lookup.py:127`). |
| F-P1A-003 | still open *(read)* | `collaboration.py:3-6`, `:107-112` ("the session checks no access: a caller of `session` holds the session's full reach"); `messagebus.py:56-78` `Work.session`, `Work.unit_of_work` unchecked; `session.py:646` keeps `may_read` and checks nothing with it (PD-4); `session.py:1152` `find` ignores Prohibitions. |
| F-P5-006 | still open *(read)* | No acting-for concept. Closest: `ServiceKit.require_principal` `kit.py:520-540`, the principal's full grants with no global role, no intersection. |
| F-P5-011 | still open | `AccessRules` (`access.py:178-425`) has no condition on the caller's relation to the aggregate; an assignee needs only `read` (`assignments.py:278-290`). |
| F-P1A-008 | still open *(read)* | pyshacl only in `api/services/shacl.py`, called by `api/services/documents.py:731-742` (`validate`, `_check`); stale docstring `core/domain/sparql_parsing.py:12-13` names `services.shacl`. |
| F-P4-005 | changed, partly open | `provenance/services/visible_part.py:20-30` drops invalidations (deletes) of entities the follower may not read (test `tests/unit/provenance/test_visible_part.py:47`). Still undeclared: what a delete of a readable aggregate discloses; `rp-events` "Server-sent events respect access" (`spec.md:57-70`) has no delete scenario. |
| F-P4-015 | open (informs the design) | Own evaluation over an ODRL subset (`model/rp_access.yaml`); roles from a YAML list (`load_role_definitions` `access.py:75`). |
| F-P3-012 | still open | `rp-events` `:57-70` states no bound on how soon a revoked grant takes effect. |
| F-P1A-004 | still open *(read)* | `AccessRules.readable_slots` `access.py:365-375` returns `None`; callers `api/entrypoints/catalogue_routes.py:87`, `api/services/lookup.py:95`, `:222-230`. |
| F-P1A-016 | still open, accepted | `collaboration/services/write_guards.py:1-10` (RISK-8 of its change). |
| F-P1A-030 | still open, deliberate | `access.py:272-273`; declared by `rp-access` "Tenants without a grant stay hidden" (`spec.md:23`); test `tests/unit/api/test_service_kit.py:176`. |
| F-P1B-022 | still open, declared | `kit.py:860-893` logs a failed release at ERROR and leaves it; `release_assignees` `:822-858` opens its session with `may_read=lambda _iri: True`. `Assignments.release_unreadable` (`assignments.py:170-195`) rescans every aggregate under a workflow on each run, so the next grant change retries a left root *(read)*. Declared in `rp-workflow` `:257-269`. |
| F-P1B-023 | still open | `api/entrypoints/sse.py:89-104`; `events/services/event_stream.py:135-152` `_Access.current` re-reads access after `SseSettings.access_ttl_seconds` (default 1.0 s, `rp_api_settings.py:54`); tests `tests/unit/api/test_events_route.py:122`, `:133`. |
| F-P3-004 | still open | Same code as F-P1A-004; no spec names slot-level read. |

## Facts the PLAN leans on (planner, read)

- `AccessRules` already lives in the library (`access/services/access.py`), not in `api`; what is
  REST-only is **who calls it** (`Gate`, `ServiceKit`) and where its answer is applied.
- Theme order (`.importlinter:49-60`): `persistence` sits below `access`, so the session cannot
  import `AccessRules`; a check in the session needs a port in `persistence` that `access`
  implements (as `WriteGuard`).
- `Tenancy.tenant_session(tenant, principal, may_read=None)` and `application_session`
  (`tenancy/services/tenancy.py:203-294`) build every session the kit uses; only the testkit
  (`testkit/fakes.py:565`) calls `open_session` directly.
- The seam: B4's `SessionScope` (`persistence/services/session_scope.py`, B4 design D-2 and § "The
  seam for B5", merged as a plan on `origin/develop` `2efd50c73`): `scope.graph(iri)` for every read
  or change naming one aggregate, `scope.catalogue` for every listing, the line before
  `scope.update(request_text(...))` in `CommitRequest.send` for every commit; `UnitOfWork` reaches
  both through `Session`.
- `access.py` holds 425 lines: new code goes into new modules (`module-size-and-layers`, "A module
  holds at most 300 lines").
