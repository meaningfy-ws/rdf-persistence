# Q&A record of safe-defaults-and-green-nightly (secondary; never deleted or groomed)

The planner ran as a subagent on 2026-12-04 and could not ask the owner. Each question gives a
little context, the options, one recommendation with its reason (R-0014). The lead put them to the
owner; the answers are recorded below and in `proposal.md` (*Key decisions*). Evidence:
[recheck.md](recheck.md); the review's rows: `openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`
(Q-01, Q-14, Q-17; Appendix A).

## Round 1 (shaping, 2026-12-04): answered

**Owner's answer (2026-12-04, through the lead): all six as recommended.**

| Q | Answer | Decision |
|---|---|---|
| Q-01 who may create a tenant | (a) a rule in `rp-access`, closed by default | DEC-1, DEC-3 |
| Q-B1-2 how the consumer says who may | (a) setting `tenant_creator_roles`, empty by default, `*` any verified caller | DEC-2 |
| Q-B1-3 session invariants by default | (a) schema-driven `open_schema_session`, all on, each off by name, the kit uses the same wiring | DEC-4, DEC-5 |
| Q-14 where the generator lane runs | (c) PRs touching generator paths, 3 shards, explicit timeouts, plus nightly; the shards depend on B3's Q-13 | DEC-7, DEC-9 |
| Q-B1-1 slow tests in the generator lane | (a) keep them, correct `testing.adoc` | DEC-8 |
| Q-17 diagnose the timeout first | (a) one timed, profiled run decides | DEC-6 |

The other options are rejected. The questions as they were put follow.

### Q-01 Who may create a tenant?

Today any caller with a valid token creates a tenant (a new database and bucket); no requirement
says who may.

- (a) **recommended**: a rule in `rp-access`, closed by default: nobody creates a tenant until
  the consumer names who may. Both review passes that found it recommend it; MWBv2 pays one
  setting.
- (b) a fixed global role the toolkit checks (for example `tenant-creator`).
- (c) a consumer hook only, as today (the root validator).
- (d) open by default, documented.

### Q-B1-2 How does the consumer say who may create a tenant? (new; follows Q-01 (a))

The role definitions file has no action for "create a tenant", and a role at level `system`
already permits its actions in every tenant, so reusing it would grant far more than creation.

- (a) **recommended**: one setting, `tenant_creator_roles`, a list of global role names in
  `ServiceSettings` (beside `creator_role`), empty by default. A caller whose token carries one of
  them may create; the value `*` means any verified caller, written on purpose. Simplest, no change
  to the ODRL model, and B5's single policy file can absorb it later.
- (b) a new action `create` in the access model, granted at level `system` in the role
  definitions. Closer to ODRL, but it changes the LinkML enum and every system role's meaning.
- (c) a callable the consumer passes to `install_service`. Most flexible, but code, not policy.

### Q-B1-3 How are the session's invariants switched on by default? (new)

`open_session` and `Tenancy` enforce no unique keys, no refusal of referenced removals and no
dependence unless the caller passes them; only the service kit wires them, by hand.

- (a) **recommended**: a schema-driven factory, `open_schema_session(store, view, ...)`, and the
  bundle it uses, `schema_invariants(view, limits)`, which the kit also uses for `Tenancy`. Every
  invariant the schema implies is on; a caller turns one off by name (`without={"keys"}`).
  `open_session` stays as the low-level call, and the docs teach the factory. This is the review's
  own remedy, and it breaks no caller.
- (b) make the invariant arguments of `open_session` and `Tenancy` required (no silent default).
  Closes the door for everyone, but changes about 100 call sites here and every direct call in
  MWBv2.
- (c) docs only: warn louder.

### Q-14 Where does the generator test lane run?

It runs only nightly, so a generator regression is seen a day late; it was red two nights in a row.

- (a) nightly only, with a named owner of red runs.
- (b) on every PR.
- (c) **recommended**: on PRs that touch the generator's paths (the generator package, the LinkML
  models, the manifest inputs, `tests/generator/`, the lock and the lane's own files), in 3 shards,
  with explicit timeouts; and nightly as today. Catches regressions before merge at no cost for
  PRs that cannot break it. The 3 shards spend runner minutes, which is Q-13 (B3's): if Q-13 is
  "no", the PR lane runs as one job of up to 30 minutes on those PRs only.

### Q-B1-1 Does the generator lane keep its slow tests? (new: the review contradicts itself)

The testing page says the nightly leaves slow tests out; the generator lane runs them, and one of
them is the test that timed out. F-P3-007 says add `not slow` to the lane; F-P7-014 says keep them.

- (a) **recommended**: keep the slow tests in the lane and correct the page. They are the lane's
  whole-pipeline proofs (the CLI run end to end); with `not slow` they would run only in a local
  `make check-all`, never in CI.
- (b) add `not slow` to `make test-generator`; the page stays as written. Faster, but CI then
  never runs the generator's end-to-end runs.

### Q-17 Diagnose the nightly timeout first, or accept the planned fix?

The test that timed out runs the generator four times. New evidence: the nightly of 2026-12-04 was
green with the same test, the whole lane in 1147 s instead of 1682 s, and nothing relevant changed
in between. This points to runner load. Also, the planned fix S7 ("reuse one generation") is
already in place, so it would not change this test.

- (a) **recommended**: the first task times the test alone and profiles its TypeScript step,
  once. If one call takes 30 % or more of the time, a task fixes it; otherwise whole-pipeline tests
  get an explicit timeout from the measured time. Cheap, and it decides between a code fix and a
  test setting.
- (b) skip the diagnosis; give whole-pipeline tests an explicit timeout now.

## Decisions taken by the planner (not the owner's; listed for review)

- 403 for a caller who may not create a tenant, with no detail: the collection route hides nothing
  (rp-access keeps 401, 403 and 404 without detail).
- The toolkit's own test settings (`tests/toy.py` `SETTINGS`) use `*`, so existing tests keep
  creating tenants; new tests prove the closed default and the role rule.
- Write guards stay the caller's in the factory: they need generated models and the consumer's
  validators, not only the schema (B5 moves enforcement later).
