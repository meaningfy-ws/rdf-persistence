# Seeds of assignee-release-hardening (secondary; never deleted or groomed)

The EPIC (`proposal.md`) is the shaped truth. This file keeps what it was shaped from.
Source: rdf-persistence issue #460, copied verbatim on 2026-11-28 from
`temp/issues/460.md` of the main checkout. The finding ids (L1 to L5) refer to the bodies of
PRs #443 and #458 (read with `gh pr view <n> --json body` on 2026-11-28).

## Issue #460

> # #460 workflow-assignees follow-ups: release hardening, missing tests, duplication
> Follow-ups of `workflow-assignees` (#426, delivered in #443 and #458, archived
> `openspec/changes/archive/2026-11-28-workflow-assignees/`). Each point was found by the
> stage reviews and left under the floor (not Critical, so not fixed in the EPIC). The
> finding ids (L1 to L5) match the lists in the bodies of #443 and #458. Grouped by theme,
> most important first.
>
> ## 1. The release on lost access (`collaboration/services/assignments.py`, `api/entrypoints/kit.py`, `router.py`)
>
> - **Only one route releases** (L3 #1, RISK-2). The release after a grants change runs only
>   in `TenantApi.set_grants` (`PUT …/grants`). A grants change through
>   `kit.tenancy.set_grants`, a migration's `grant_roles`, or another route leaves principals
>   assigned to aggregates they can no longer read.
>   *Proposal:* add a kit-level `set_grants(...)` that sets the grants, then releases and
>   logs; the router calls only that.
> - **`Collaboration.release_unreadable` is public and trusts its argument** (L3 #2). Any
>   holder of a `Collaboration` can pass a partial or forged `CallerAccess` and strip
>   assignees with no `modify` check, writing an `Assignment` under its own name.
>   *Proposal:* keep the system act off the facade (reach it only from
>   `ServiceKit.release_assignees`), or derive the access record inside.
> - **The catch is too broad** (L1 #4, L4 #4). `_release_root` catches every `Exception`
>   (`noqa: BLE001`) and logs without `exc_info`. That covers `DatabaseGone` and programming
>   errors too: a tenant whose database is gone logs one warning per root, and a mapper bug
>   hides as one `error_type` per root.
>   *Proposal:* catch the expected refusals (`Forbidden`, `InvalidBody`, `StoredDataInvalid`,
>   `Conflict`); let `DatabaseGone` abort the loop; add `exc_info=True`.
> - **A failed release cannot be seen** (L1 #1, D-6 accepted). It is one `warning` log
>   (`step=release-assignees-after-grants`) and the route answers 200.
>   *Proposal:* a metric or alertable event so monitoring sees it.
> - **Cost at scale** (L5 #3). Every grants edit loads the graph of every aggregate that holds
>   assignees (`Session.graphs_with`), then `_release_root` reads each affected graph again.
>   *Proposal:* reuse the graph already loaded on the first attempt; narrow the scan to roots
>   assigned to principals whose access changed.
> - **A race between assign and a grants change** (L1 #2). `assign` checks the readers
>   (`_require_readers`) before `_store` commits. A grants change and its release in between
>   can leave an unreadable assignee until the next grants change.
>   *Proposal:* re-check inside the commit, or document the window in D-6 and the `Raises`.
> - The kit rebuilds `CallerAccess` from `TenantAccess` field by field, as the private
>   `Tenancy._access_of` does (L3 #3). *Proposal:* one public tenancy-service function.
>
> ## 2. Missing tests
>
> - The conflict retry in `_release_root` (first `replace_graph` raises `Conflict`, the second
>   succeeds; and a root that keeps conflicting logs one warning naming it) (L2 #2).
> - The release under a workflow that is no longer `assignable` but still holds stored
>   assignees (L2 #3; stage-1 L2 #3 for the plain write).
> - The queue (T15) with a caller who cannot read one assigned book: the page and the total
>   must hold only readable books (L2 #1).
> - A principal who reads only through a global role: refused when added, released by the
>   release (stage-1 L2 #1, L4 note; RISK-3 accepts the behaviour, but no test proves it).
> - A kept principal not re-checked (stage-1 L2 #2); a `command=` passed to `assign`
>   (stage-1 L2 #4); the kit's `access_of` wiring (stage-1 L2 #5); history with two agents
>   (stage-1 L2 #6).
> - Scenario-map rows for the parametrised T14 cases "nobody leaves" and "a prohibition takes
>   the reading", the only test of the Prohibition path in the release (L2 #4).
> - `tests/unit/api/test_assignee_release.py`: the module-level mutable `ARMED` (order
>   dependent; use a closure per test) (L2 #5), and seeding through the private
>   `_allow_assignees` instead of `collaboration.assign` (L2 #6).
>
> ## 3. Structure and duplication
>
> - "The assignees of the root in this graph" is written four times (`assignments.py` ×3,
>   `transitions.py`). *Proposal:* `assignees_of(graph, iri)` beside `current_state` in
>   `workflows.py` (L5 #1).
> - "Drop these predicates on the root, append new triples" appears in `assignments._assigned`
>   and `transitions._moved` (L5 #2); building an activity record from the computed slots or
>   `command.replaced(...)` appears in both services (L5 #6).
> - `_workflow_of` is duplicated in `assignments.py` and `transitions.py` (stage-1 L3 #12).
> - Long parameter lists: `Assignments._store` has 7 (`wanted` can be derived; a waiver in
>   `ruff.toml` hides it) and `workflows._replaced` has 10 (L4 #1, #2).
> - `transaction._allow_assignees` (like `_allow_state`) is called from other modules (L3 #4).
> - Small ones: `for _ in range(2)` rebinds `_` inside the loop (L4 #3); `_unreadable`
>   computed twice (L4 #7); `assert self._access_of is not None` in service code (L1 #3,
>   L4 #5); `URIRef(str(...))` on a `str` (L4 #6); `type: ignore` in
>   `aggregate_activities._of` (L5 #5); the `access_of` partial built on every
>   `collaboration()` open (L5 #4); an unused `iris` parameter in `Assignments` and the
>   unused constants `ASSIGNED_PRINCIPALS`, `RELEASED_PRINCIPALS` (stage-1 L3 #13, #14).
> - The duplicated absolute-IRI checks in `persistence/services/listing.py` and
>   `persistence/services/jsonld.py` could use `core/domain/sparql.is_absolute_iri` (D-18).
>
> ## 4. Docs and product points for the developer
>
> - `user-manual/access.adoc` should say that a consumer authorises before calling
>   `ServiceKit.release_assignees` itself (L2 #8), and confirm the RISK-3 wording (L2 #7).
> - `assignments(iri)` of an aggregate re-created at the same IRI shows the old aggregate's
>   history (documented; decide whether to scope it by creation time) (L1 #5).
> - A Prohibition of `modify` also blocks an assignee from removing itself (by design, error
>   matrix; a product decision) (L1 #6).
>
> Refs: workflow-assignees, #426, #443, #458
>
>
