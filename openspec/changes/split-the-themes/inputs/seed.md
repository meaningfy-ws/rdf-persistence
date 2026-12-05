<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of split-the-themes

## The owner's instruction (2026-12-05)

> Shape the module-split follow-ups of module-size-and-layers: F4 #819 (collaboration and message
> bus), F5 #820 (tenancy and migration), F6 #821 (iris, schema, core, access), F7 #822 (testkit).
> F3 #818 (generator) waits for generator-boundary (B10) and is out of scope. First decide with the
> owner whether this is one EPIC with a stage per issue or one EPIC each (recommend one). Reuse
> split-the-session's pattern (a module map, one split per concern, the CEILINGS list emptying);
> read openspec/changes/split-the-session/ and its design's Delivery decisions. Each stage names
> what it waits for in flight: B10 (collaboration/services), B14 robustness (tenancy, testkit), B5
> enforcement (access), B4 split-the-session (persistence/services). Fresh-reviewer gate at least
> 9/10. Planning only.

`split-the-session`'s `## Delivery decisions` reads "(none)" on `develop` at `e15eea4bd`: B4 has not
been delivered, so it gives no delivery lesson yet; its PLAN gives the pattern.

## The issues, as opened on 2026-12-05

| Issue | Follow-up | Modules (lines at the issue) | Appetite (issue) |
|---|---|---|---|
| #819 | F4 | `collaboration/services/` `aggregate_validators`, `reference_collections`, `write_guards`, `workflows`, `assignments`, `collaboration`, `discussion`; `messaging/services/messagebus.py` (3,489) | LARGE |
| #820 | F5 | `tenancy/services/tenancy.py` 1,047, `tenant_dump.py` 467, `migration_runner.py` 338, `migrations/services/migrations.py` 543 | MEDIUM |
| #821 | F6 | `iris/services/iris.py` 785, `schema/services/schema_structure.py` 782 (a manifest input), `schema/services/vocabulary.py` 305, `core/domain/sparql.py` 454, `access/services/access.py` 411 | MEDIUM |
| #822 | F7 | `testkit/fakes.py` 714, `run_queue.py` 425, `selection_data.py` 409, `changed_tests.py` 402 | MEDIUM |

Parent of each: `module-size-and-layers` DEC-7 (archived `2026-12-05-module-size-and-layers`,
`inputs/follow-ups.md`).

## Measured on `develop` at `e4e97e5d3` (2026-12-05)

`CEILINGS` in `tests/unit/tooling/test_module_size.py` holds the lines measured when the guard came;
`wc -l` today agrees with each ceiling but `aggregate_validators.py` (689 < 694).

| Module | Lines | Note |
|---|---|---|
| `collaboration/services/aggregate_validators.py` | 689 | ceiling 694 |
| `collaboration/services/reference_collections.py` | 570 | |
| `collaboration/services/write_guards.py` | 468 | |
| `collaboration/services/workflows.py` | 454 | |
| `collaboration/services/collaboration.py` | 337 | |
| `collaboration/services/assignments.py` | 324 | |
| `collaboration/services/discussion.py` | 320 | |
| `messaging/services/messagebus.py` | 327 | |
| `tenancy/services/tenancy.py` | 1,047 | |
| `tenancy/services/tenant_dump.py` | 467 | |
| `tenancy/services/migration_runner.py` | 338 | |
| `migrations/services/migrations.py` | 543 | |
| `iris/services/iris.py` | 785 | |
| `schema/services/schema_structure.py` | 952 | the issue says 782; a manifest input |
| `schema/services/schema.py` | 335 | listed in `CEILINGS`, in no follow-up (DD-4 of `module-size-and-layers`); a manifest input |
| `schema/services/vocabulary.py` | 305 | |
| `core/domain/sparql.py` | 454 | |
| `access/services/access.py` | 442 | the issue says 411 |
| `testkit/fakes.py` | 737 | the issue says 714 |
| `testkit/run_queue.py` | 425 | |
| `testkit/selection_data.py` | 409 | |
| `testkit/changed_tests.py` | 402 | |

## In-flight changes that edit these modules (their PLANs on `develop`)

| Change | Backlog | What it does to these modules |
|---|---|---|
| `generator-boundary` | B10 | DEC-3 splits `schema_structure.py` itself (952 → about 690) and adds `vocabulary.py` to manifest inputs; moves roles and workflows into the model (`workflows.py`) |
| `robustness-at-run-time` | B14 | DEC-9 moves `run_queue`, `selection_data`, `changed_tests`, `wide_run` into a second distribution (a uv workspace member); dump and restore on worker threads (`tenant_dump.py`); one session per generic write |
| `enforcement-in-the-core` | B5 | the policy in the library; edits `access.py`, `aggregate_validators.py`, `write_guards.py`, `reference_collections.py`, `assignments.py`, `collaboration.py`, `discussion.py`, `messagebus.py`, `tenancy.py`; non-goal: splitting `access.py` |
| `split-the-api-kit` | B6 | routes for comments, assignees, dump and restore: edits `assignments.py`, `discussion.py`, `collaboration.py`, `tenant_dump.py` |
| `split-the-session` | B4 | moves `utc_now`, `Clock`, `OnCommit`, `GuardContext`, `WriteGuard`, `Transaction`, ... out of `session.py`; every module here that imports them changes its import lines; its F4/F5 todos (registry, provenance home, `Tenancy` bundle) |

## Review findings brought in by the owner's Q-4 and Q-5 (toolkit critical review, P8)

- F-P1A-009 / F-P7-020: three rule registries repeat one structure in `aggregate_validators.py`.
- F-P1A-011: activity ids are minted in three places. F-P1A-029: provenance is split across
  `provenance`, `persistence/services/decoding.py` and `collaboration/services/aggregate_activities.py`;
  discussions, workflows, collections and prefixes share one `collaboration` theme.
- F-P1A-020 / F-P7-019 / F-P0-005: `Tenancy` takes 20 constructor parameters; `tenancy.py` mixes
  five concerns (lifecycle, store routing, access records, restore, the application database).
