# D-6 and D-8 sites against the code (0.2, RISK-5), 2026-12-05

Read at `feat/enforcement-in-the-core-2` `bd7aef00b` (develop `1f84b2aec` plus docs). Paths under
`rdf_persistence/`. Decisions on what changed: DD-26 in design.md.

| D-6 / D-8 location | Now | Status |
|---|---|---|
| `aggregates.py` `_replace_class`, `_transformed`, `create`, `replace`, `remove`, `write_all`, `_plan` | `api/services/aggregates.py:82`, `:110`, `:198`, `:232`, `:283`, `:313`, `:362` | moved +2 |
| `aggregates.py` `tenant_session(..., may_read=may_read)` | `:100`, `:139`, `:228`, `:277`, `:309`, `:346` | moved +2 |
| `aggregates.py` `may_read=` to `_transformed` / `_replace_class` / `_plan` | `:223`, `:270`, `:390` | moved +2 |
| `file_removal.py` def, session | `api/services/file_removal.py:21`, `:48` | same |
| `router.py` `may_read=...readable_by(...)` | `api/entrypoints/router.py:536`, `:569`, `:631` (`checked.caller_access`), `:716` | moved +1 |
| `kit.py` `remove_with_files` def, call | `api/entrypoints/kit.py:730`, call `:759` (`may_read=` `:768`) | moved |
| `router.py` `set_label` → `Tenancy.rename` → `_relabel_root` | `router.py:851`, `:858`, `:863`; `tenancy/services/tenancy.py:764`, `:790`, `:794`, session `:798` | moved |
| `sse.py` `may_read=readable_by(access)` | `api/entrypoints/sse.py:98`; `readable_by` is a local closure `:89` over `kit.policy.may` | same |
| `sse.py` replay `kit.session(...)` | `sse.py:100` | same |
| `router.py` `kit.session(...)` (listing, members, referrers, collections) | `router.py:354`, `:378`, `:427`, `:464` | moved +1 |
| `catalogue_routes.py` `kit.session` | `api/entrypoints/catalogue_routes.py:98` | moved +1 |
| `kit.py` lookup find, `aggregates_with` sessions | `kit.py:798`, `:829` | moved |
| `kit.py` incoming events (system) | `kit.py:440` in `_hand_over` (`:432`); `application_session(toolkit)` `:438` | moved |
| `release_assignees` session (system) | def `kit.py:848`, session `:872`, lambda `:873` | moved |
| `release_assignees_everywhere` session | def `:921`; opens none, calls `release_assignees` `:944` | gone |
| `ServiceKit.session` | `kit.py:989` | moved |
| `ServiceKit.collaboration` | `kit.py:836` → `_collaboration` `:959`, `tenant_session(..., may_read=...)` `:962-963` | changed: already `may_read` |
| `MessageBus.publish`, `handle` | `messaging/services/messagebus.py:192`, `:132` | same |
| migrations, migration runner, tenant sweep, IRI policy guard | `migrations/services/migrations.py:523`, `:543`; `tenancy/services/migration_runner.py:300`; `tenant_sweep.py:114`, `:115`, `:147`; `iri_policy_guard.py:78`, `:106` | same |
| `Tenancy` store calls | `tenancy.py:413`; system sessions `get` `:722`, `_records` `:746`, `:955` | moved |
| `load_caller_access` | `access/services/access.py:106` | moved |
| `Session.__init__`, `open_session` | `persistence/services/session.py:80`, `:563` | exist |
| `Tenancy._session`, `tenant_session`, `_routed_session`, `application_session` | `tenancy.py:202`, `:236`, `:258`, `:273` (no `may_read`) | exist |
| `open_schema_session` | `collaboration/services/schema_sessions.py:72` (`may_read` last, no `catalogue`) | exists |
| trusted verbs | `discussion.py:169` (via `collaboration.py:197`); `transitions.py:77`; `assignments.py:98`; `release_unreadable` `assignments.py:171` | exist |

Missed by the table:

- `api/services/aggregates.py:193` `Aggregates.read`: `tenant_session(tenant, principal)`, no check;
  callers `router.py:327` (GET), `:276` (`_version_reader`), `:597` (re-read after a transition).
- `tenancy/services/tenancy.py:828` `Tenancy.vet_root`: unchecked session; `aggregates.py:276`
  calls it inside a replace, with the caller's principal.
- `kit.py:1011` `ServiceKit.application_session`: public, unchecked; toolkit caller `kit.py:438`
  (incoming events, system).
- `events/services/relay.py:151`, `:161`: the relay (system, named in D-6 without lines).
