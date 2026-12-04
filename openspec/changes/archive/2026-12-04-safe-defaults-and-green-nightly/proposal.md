<!-- Parents: backlog EPIC B1 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 1, approved by the owner 2026-12-04); capabilities
     rp-access, rp-aggregate-store, rp-developer-checks. Seeds: inputs/recheck.md, inputs/qa.md. -->

# EPIC: Close the open doors and the red nightly

**Golden-thread parents:** backlog EPIC **B1** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 1), answering findings F-P5-009 (with F-P1B-005, F-P3-005), F-P1A-002, F-P2-001, F-P2-002 (with
F-P3-007, F-P7-014) and F-P7-010; capabilities `rp-access`, `rp-aggregate-store`,
`rp-developer-checks`.

**Need served (D-12):** MWBv2, the first consumer, gets a toolkit whose tenant creation and
sessions are safe without extra code, and a generator whose regressions are caught before a
release it waits for. MWBv2's own change names this change id when it sets its creator roles.

**The owner's answers:** all six questions of [inputs/qa.md](inputs/qa.md) answered by the owner
on 2026-12-04, as recommended; each decision below cites its question.

## Appetite

**SMALL.** Three cheap fixes, each in a few places, reusing what exists: one access rule and one
setting, one session factory over parts that already exist, and one CI lane with timeouts. No new
concept, no migration of stored data.

## Why

Any caller with a valid token can create a tenant, which costs a database and a bucket each time.
A library user who opens a session the documented way gets no unique keys, no refusal of
referenced removals and no dependence. And the nightly generator lane went red two nights running
on one test's timeout, while PRs never run that lane, so a generator regression is found a day
late. All three are cheap to fix, and B3 (faster tests) waits for a green nightly.

## Solution outline

1. **Tenant creation is closed by default** (DEC-1 to DEC-3).
   `ServiceSettings` gains `tenant_creator_roles`, empty by default. `POST /{tenant_segment}`
   answers 403 unless the caller's token carries one of those global roles, or the setting is
   `*`. The same check is offered to a consumer's restore route. The consumer's root validators
   still run after it.
2. **Sessions opened from the schema enforce the schema** (DEC-4, DEC-5). A factory, `open_schema_session`, derives the unique keys, the refusal of referenced
   removals, the dependent records and the links of dependence from the schema, all on, each
   switched off only by name. The service kit uses the same bundle for `Tenancy`, so there is one
   wiring, not two. The docs teach the factory; `open_session` stays as the low-level call.
3. **The generator lane is green and runs before merge** (DEC-6 to DEC-9). One timed run of the failing test decides between a code fix and a
   timeout. Whole-pipeline tests carry an explicit timeout set from their measured time. A
   path-filtered PR workflow runs `make test-generator` in 3 shards. The lane keeps its slow
   tests, and the testing page says so.

## Key decisions

- **DEC-1** (Q-01 (a), owner 2026-12-04): who may create a tenant is a rule of `rp-access`, closed by
  default. Rejected: open by default (the hole), a fixed toolkit role (the consumer cannot choose),
  a hook only (as today: nothing is closed unless the consumer writes code).
- **DEC-2** (Q-B1-2 (a), owner 2026-12-04): the rule is the setting `tenant_creator_roles` (global role
  names; `*` for any verified caller), checked by `AccessRules`. Rejected: a new ODRL action at
  level `system` (it widens every system role and changes the LinkML enum); a callable (code, not
  policy).
- **DEC-3**: a refused creation is 403 without detail; an unverified caller stays 401. The
  consumer's root validators run after the rule, as today.
- **DEC-4** (Q-B1-3 (a), owner 2026-12-04): one schema-driven bundle of session invariants, used by a new
  `open_schema_session` and by the service kit. Opt-out is by name; an unknown name is refused.
  Rejected: required arguments on `open_session` and `Tenancy` (about 100 call sites, breaks
  MWBv2 direct calls); docs only (the door stays the documented one).
- **DEC-5**: write guards are not in the bundle: they need generated models and the consumer's
  validators, not only the schema. The factory takes them as an argument, as `open_session` does.
- **DEC-6** (Q-17 (a), owner 2026-12-04): the first task times the failing test alone and profiles it, once;
  the result picks the fix (a code fix when one call takes 30 % or more of the test's time,
  otherwise the explicit timeout alone). Rejected: guessing.
- **DEC-7** (Q-14 (c), owner 2026-12-04): `make test-generator` runs on PRs whose diff touches the
  generator's paths, in 3 shards with a combined 80 % floor, and nightly as today. The shard count
  follows B3's Q-13: if the owner refuses the runner minutes there, `GENERATOR_SPLITS` becomes 1
  (design.md#risks--trade-offs, RISK-4). Rejected: nightly
  only (a day late); every PR (minutes spent on PRs that cannot break it).
- **DEC-8** (Q-B1-1 (a), owner 2026-12-04): the generator lane keeps its slow tests; the testing page is
  corrected. Rejected: `not slow` in the lane (CI would never run the generator end to end).
- **DEC-9**: only a generator test marked `slow` that runs the CLI end to end may carry its own
  `pytest.mark.timeout`, at most 600 s, set from its measured time; every other test keeps the
  120 s cap. A tooling test enforces where the mark may stand. *Widened in delivery by D-12
  (owner, 2026-12-04): any test marked `slow`, not only a generator test, and one named exception
  (the pyld race test).*

## Rabbit-holes

- **Moving enforcement into the core.** B5 does that. Here: one rule in `AccessRules`, one check
  at the route.
- **Splitting the session.** B4 does that. Here: a factory beside `open_session`, nothing moved.
- **Speeding up the generator tests.** B3 does that (shared fixtures, durations, PR feature
  shards). Here: only what makes the lane green and puts it on PRs.
- **Sharding without durations.** `.test_durations` holds no generator tests; the shards split by
  count until B3 refreshes the file. Uneven shards are accepted.
- **A path-filtered required check.** A workflow skipped by its path filter never reports; if
  branch protection required it, every other PR would wait forever. It stays not required.

## No-gos

- No change to the ODRL access model, the role definitions file or the meaning of any role.
- No change to `restore_tenant`'s signature; its docs point to the new check.
- No change to `open_session`'s or `Tenancy`'s defaults or signature.
- No write guards derived by the factory (DEC-5).
- No unit lane, feature lane or e2e work on PRs; no containers in CI.
- No consumer terms in package code, tests or architecture pages; MWBv2 is named only in this
  change and its docs' consumer notes.
- No new speed work on the generator tests beyond what the timing run proves necessary.

---

## What Changes

- **BREAKING** `POST /{tenant_segment}` answers 403 unless the caller holds a role named in
  `tenant_creator_roles` (or it is `*`); the default is empty, so nobody creates a tenant until the
  consumer sets it.
- New setting `tenant_creator_roles` on `ServiceSettings` (LinkML, generated).
- New `AccessRules` check for tenant creation, and a kit method a consumer's restore route calls.
- New `open_schema_session` and `schema_invariants` (collaboration services); the kit wires
  `Tenancy` through `schema_invariants`.
- New workflow `generator.yaml`: `make test-generator` in 3 shards on PRs that touch the generator's
  paths, a combined coverage floor; new make targets for the shard and the combine.
- Whole-pipeline generator tests carry an explicit timeout; possibly one code fix in the
  TypeScript step (DEC-6).
- `rp-developer-checks` "A test cannot hang the checks" drops its stale exception "the unit-test
  job stops after 60 minutes": no job has run 60 minutes since the unit lane was sharded (each
  shard has 30). The nightly generator job gets 45.
- Docs: the testing page (slow tests, the PR lane), the user manual (the factory, who may create a
  tenant), the tutorial example (a creator role).

### As delivered (PR #789, P-0004)

Everything above was built as shaped, in one stage and one PR, with these differences (each a
delivery decision in design.md):

- **1.2b struck:** the timing run found no call at 30 % or more (`evidence/timing.md`); the explicit
  timeouts alone (marks of 150 s, 150 s and 270 s on three whole-pipeline tests).
- **Timeouts set from the hosted runner (D-15, D-16, owner):** the runner ran the whole-pipeline
  tests far more than 3 times slower than locally, so the 3 × rule did not hold; every generator
  test of 20 s or more locally (34, nine of them BDD scenarios made explicit) carries `slow` and the
  600 s ceiling (PR #789 and the follow-up PR #793). The nightly went green on the second run by
  hand (`evidence/timing.md`).
- **DEC-9 widened (D-12, owner):** any test marked `slow` may carry a measured mark of at most
  600 s, not only a generator test; the pyld race test is the one named exception. The spec delta
  and its scenario say so.
- **The first-api example too (D-8, owner):** it was merged after the shaping and creates a tenant,
  so it got the creator role like the toy. The nightly `example-release` job (pinned `v0.28.0`)
  stays red until the release the owner authorised right after the merge.
- **`opentelemetry-api` capped `<1.46` (D-14, owner):** an external break (1.46.0 against `fastapi`
  0.162.0) failed every unlocked install; the cap ships with this change. Upstream issue drafted in
  `evidence/upstream-fastapi-otel.md`, not posted.
- **Repository guards (D-13):** module-size ceilings raised for `access.py`, `kit.py` and
  `router.py`; the new module in the theme layout; `SessionInvariants` on the model guard's
  allow-list; the shape snapshot and the served TypeScript golden refreshed for the new slot.
- **Docs beyond D-6:** `howto/dump-restore.adoc` and `user-manual/test.adoc` (review findings F-1,
  F-2).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-access`: a requirement on who may create a tenant.
- `rp-aggregate-store`: a requirement on sessions opened from the schema.
- `rp-developer-checks`: the PR gate runs the generator lane on its paths; the timeout cap allows a
  marked whole-pipeline test up to 600 s; the generator lane runs slow tests.

## Impact

- Code: `rdf_persistence/model/technical/iris/rp_iris_services.yaml` (and its generated code),
  `rdf_persistence/access/services/access.py`, `rdf_persistence/api/entrypoints/{auth.py,router.py,kit.py}`,
  a new module in `rdf_persistence/collaboration/services/`, possibly
  `rdf_persistence_generation/extensions/typescript.py` or `rdf_persistence/schema/services/schema_structure.py`.
- CI: `.github/workflows/generator.yaml` (new), `nightly.yaml`, `Makefile`.
- Tests: `tests/toy.py` `SETTINGS`, new unit and feature tests, `tests/generator/unit/test_lock_step.py`
  timeouts, `tests/unit/tooling/test_lanes.py`.
- Example: `examples/toy-library/{app.py,try_it.py,sign_token.py}`.
- **MWBv2 (consumer), medium:** it must set `tenant_creator_roles` (one line) or its tenant
  creation answers 403 after upgrading; its tests that create tenants need the role in their
  tokens or `*` in their settings. Code that opens sessions directly keeps working and should move
  to `open_schema_session` to get the invariants (whether it does open sessions directly is
  unverified, Q-25 of the review). Its own change names `safe-defaults-and-green-nightly`.
