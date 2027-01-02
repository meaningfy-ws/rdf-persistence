# In-flight changes

Each in-flight unit of work is a directory `openspec/changes/<id>/` carrying the spine artifacts:

| File / dir | Meaningfy noun | Authored with |
|---|---|---|
| `proposal.md` | **EPIC** (the Shape-Up work shape) | `/opsx:propose` (or `/opsx:explore` first) |
| `design.md` + `tasks.md` | **PLAN** (clarity gate scores the pair ≥9/10) | `/opsx:propose` / `epic-planning` |
| `specs/<cap>/spec.md` | normative requirements (SHALL + GWT deltas) | the proposal's Capabilities |
| `inputs/` | **seed inputs** (briefs, notes, codebase analysis) | preserved, never groomed |

Implement with `/opsx:apply` (tracks `tasks.md`). `/opsx:sync` / `/opsx:archive` merge the spec
deltas into `openspec/specs/` (the durable truth) and move the change under `archive/`.

**Golden thread (cite your parent):** `tasks.md` cites its EPIC id on the first line; specs cite
their capability; commits reference the change id.


## The backlog, in order (reshaped 2026-11-12)

Reshaped by the lead on 2026-11-12, with the developer away and asked to decide: the open issues
come first (#72, #76, #78–#81, #83), then the candidate EPICs. Each EPIC owns one concern; where
two met, one now names the other as a dependency and the shared piece lives in exactly one of them
(the table's last column). Delivered work is under `archive/`; `test-profiling` was deleted
(superseded by `test-lanes`, 2026-11-09).

"PLAN" means `design.md` + `tasks.md` exist; "delivered" means merged and archived under `archive/`. "Gated" means a fresh reviewer scored the PLAN ≥9/10
after an attack; until then it is the planner's own score.

| # | Id | Appetite | Issues | PLAN | Depends on | Owns (and nobody else) |
|---|---|---|---|---|---|---|
| 1 | `boundary-owned-hint` | TINY | #72 | delivered 2026-11-13 (#85) | none | the REFERENCE problem's fix text |
| 2 | `release-pipeline` | SMALL | none | delivered 2026-11-13 (#86, v0.2.0) | none | versioning, release notes, the 0.2.0 cut |
| 3 | `atomic-commit` | MEDIUM (2 stages) | #83, #76 | delivered 2026-11-13 (#91, #93, #94) | none | `Session.transaction()`: one guarded update request for many aggregates; `UnitOfWork.remove`/`version`; the root limit and batch mode; the tenant-root comparison |
| 4 | `collaboration-and-reference-collections` | LARGE (4 stages) | #78, #79, #80, #81 | delivered 2026-11-14 (#95, #98, #99, #100, #101) | 3 | reverse references, reference collections, discussion, workflow, the `annotate` action |
| 5 | `cross-aggregate-unique-keys` | MEDIUM | none | delivered 2026-11-14, archived | 3 | key guards added to the transaction; `KeyConflict` |
| 6 | `tenant-dump-restore` | MEDIUM | none | delivered 2026-11-13 (#89) | none | the dump format (manifest with schema version), restore into a new tenant |
| 7 | `app-level-data` | MEDIUM | none | delivered 2026-11-14 (#102) | none | the application database and its aggregates |
| 8 | `tenant-stores` | MEDIUM (2 stages) | none | delivered 2026-11-16 (#122, #123), accepted, archived | 6 (copies are dump + restore) | several wired stores; the access record names a tenant's store |
| 9 | `message-bus` | LARGE (4 stages) | none | delivered 2026-11-15 (#107, #110, #114), accepted | 3 (the activity is one more transaction operation), 4 (its `TransitionRecord` became the `Transition` activity, stage 2) | commands as `prov:Activity` subclasses in three layers, activity records on every commit, the fixed PROV events (`Generation`, `Invalidation`), `MessageBus` with hierarchy dispatch (in process) |
| 10 | `aggregate-events` | LARGE (3 stages) | none | delivered 2026-11-16 (#124, #126), accepted, archived | 3, 9 (publishes 9's one message per commit) | outbox, relay, `EventBus` port on FastStream (Redis Streams first), incoming messages into the bus, SSE |
| 11 | `schema-migrations` | LARGE (3 stages) | none | delivered 2026-11-15 (#109, #112, #113), accepted, archived | 6 (reads the dump's schema version), 7 (its last stage reaches the application database) | schema version per database, the schema lock and its rules in `rp-generate`, migrations applied at start-up |
| 12 | `second-store` | MEDIUM (3 stages) | none | re-shaped 2026-12-22 for Oxigraph; planned and gated 9.2 (`evidence/clarity-gate.md`) | 3, 5 | embedded Oxigraph (`pyoxigraph`) as a further store; stage 1 delivered (#1208), parked 2027-01-02 until the owner resumes it. GraphDB and the capability descriptor are `graphdb-store`'s, resumed 2027-01-02; streaming (#1051) is `streamed-dump-restore`'s, parked 2026-12-22 |
| 13 | `typescript-client` | LARGE | none | closed unbuilt 2026-11-27, overtaken by consumer practice; archived with `--skip-specs`; live remainder #402, #415 | 2 | the generated client |
| 14 | `fine-grained-access` | VERY LARGE (staged) | none | no | 10 | OpenFGA, property- and triple-level access |
| — | `graphql-read-api` | LARGE | none | no | — | superseded by `gated-sparql-graphql` (backlog B9) and archived unbuilt, 2026-12-05 (developer's Q-B9-1) |

### Where the backlog stands (2026-11-19)

Every row of the table above is delivered and archived, except 12 to 14 and `graphql-read-api`.
Work outside the table, all delivered and archived: `test-suite-grooming`, `align-project-setup`
(2026-11-16); `manual-revision-notes`, `otel-observability`, `technical-models` (2026-11-17);
`generator-package` (2026-11-18); `documentation-improvements`, `thematic-structure`,
`target-kind-from-the-model` (#188) and `domain-model-per-theme` (#191) (2026-11-19, released as
0.7.0). In flight now:

| Id | Appetite | PLAN | Next |
|---|---|---|---|
| `test-debt-paydown` | LARGE (three stages, one PR) | re-planned 2026-11-21, gate 8.9 accepted (DEC-5, R-0005) | delivered 2026-11-21 (#265), archived `2026-11-21-test-debt-paydown`; follow-ups #272, #273 |
| `activity-iri-policy` | SMALL (one stage) | #197; re-planned on develop 2026-11-25, attacked, gated 8.9 → 9.2, pass; OPEN-1, OPEN-5 answered | delivered 2026-11-26 (#407), released in 0.16.0, demo skipped; archived `2026-11-28-activity-iri-policy`, `rp-iri-policy` and `rp-messages` synced; #197 closed; under the floor D-5 |
| `review-floors` | MEDIUM (3 stages, one PR each) | planned 2026-11-22, re-planned 2026-11-25 on `develop` 12d84873: 8.6 → 9.4, pass (fresh reviewer) | delivered 2026-11-25 (#393, #400, #401), archived `2026-11-25-review-floors`; #215, #272, #273, #275 closed, the rest narrowed, 189-v split into #402. Pays the behaviour-preserving review floors of #252, #235, #215, #214, #192, #189, #125 and all of #272, #273, #275 (folded in 2026-11-25); the behaviour changes stay in their issues (OPEN-1 to OPEN-8, accepted). #371, #372 are `consumer-friction`'s |
| `test-control-testkit` (#403 and its OPEN-2) | LARGE (3 stages, one PR each) | 2026-11-26, attacked and gated by a fresh reviewer 7.5 → 8.7, gaps folded in, DEC-11 (`evidence/clarity-gate.md`) | delivered 2026-11-26 (#411, #412 and the stage-3 PR), archived `2026-11-26-test-control-testkit`; the adoption comment on MWB2 #129 follows the release |
| `test-memory-followups` (#416's fallback gap) | MEDIUM (1 stage), re-shaped from SMALL 2026-11-26 | gated 8.4 → 8.9 (2026-11-25); additions DEC-5 to DEC-7 re-gated 7.4 → 8.5, accepted (D-1) | delivered 2026-11-26 (#421), archived `2026-11-26-test-memory-followups`; the seed spike failed (testmon vs branch coverage); DEC-8 measured: `check-all` met, builder gates missed (to the developer) |
| `typescript-toolkit-modules` (#402, split from #189; MWB2's three copies of the toolkit's TypeScript) | SMALL (1 stage) | 2026-11-27, gated by a fresh reviewer 8.7 → 8.9, pass; scenarios signed off, P1 to P5 confirmed (`evidence/signoff.md`) | delivered 2026-11-27 (#425), demo skipped, archived `2026-11-27-typescript-toolkit-modules`; #402 closed, #189 (v) done; under the floor W2, S3, S4, S5 (D-7); flaky tooling test #432 (D-8). **BREAKING** for projects with several TypeScript targets (PD-9 migration note) |
| `typescript-toolkit-reconcile` (R-1 to R-11 of a checker's pass over `typescript-toolkit-modules`) | SMALL (1 stage) | 2026-11-28, planned by the lead from the checker's findings (R-0007) | delivered 2026-11-28 (#438, merged with `--admin` on the local green gate at the developer's word), archived `2026-11-28-typescript-toolkit-reconcile`; the toy proves a toolkit import under `tsc`; under the floor S4, S6 (D-1) |
| `flaky-worker-count-test` (#432) | TINY (1 stage) | 2026-11-28, planned by the lead | delivered 2026-11-28 (#436), archived `2026-11-28-flaky-worker-count-test`; #432 closed |
| `consumer-write-rules` (#415, #397, #387, #386) | MEDIUM (2 stages, one PR each) | 2026-11-27, gated by a fresh reviewer 8.7 → 9.0, pass; scenarios and the three pending points signed off 2026-11-27 (`evidence/signoff.md`) | stage 1 delivered 2026-11-28 (#434: a consumer `Problem` subclass, raised as `RuleRefusal`, answered by the generic routes; the generator's schema cache, linkml/linkml#4306); stage 2 delivered 2026-11-28 (#447: `find`, typed rules, `state_name`, the fake reader); demo skipped by the developer, no docs owed; archived `2026-11-28-consumer-write-rules`; #415, #397, #387, #386 closed; follow-ups #455; task 1.4 (the document lists the classes) back to shaping (D-5). **BREAKING**: `AggregateReader.find` (DEC-8) |
| `workflow-assignees` (#426) | MEDIUM (2 stages, one PR each) | 2026-11-27, gated 8.6 → 9.1, pass; scenarios signed off (`evidence/clarity-gate.md`) | stage 1 delivered 2026-11-28 (#443: `assigned_to`, `assign`, the `Assignment` record, the clearing edge); stage 2 delivered 2026-11-28 (#458: the release on lost access, the queue filter, docs); both merged with `--admin` at the developer's grant; full review 31 findings, none Critical, all under the floor (D-23); demo skipped by the developer, no docs owed; archived `2026-11-28-workflow-assignees`; #426 closed |
| `ldes-view` | MEDIUM | no | a shaping session |
| `consumer-friction` (#371, #372; MWB2 `v2-05`) | SMALL (1 stage) | 2026-11-25, attacked and gated by a fresh reviewer 8.7 → 9.3, pass (`evidence/clarity-gate.md`); scenarios signed off | delivered 2026-11-25 (#391), demo skipped, accepted; archived `2026-11-25-consumer-friction`; #371, #372 closed; follow-up tests L2-1, L2-2 under the floor (D-8). **BREAKING** for generated TypeScript (DEC-6) |
| `narrowed-slot-override` (#417; MWB2 EA round 26) | TINY (1 stage) | 2026-11-27, gated by a fresh reviewer 8.6 → 9.0, pass (`evidence/clarity-gate.md`); scenarios signed off 2026-11-27 | delivered 2026-11-27 (#427), demo skipped, accepted; archived `2026-11-27-narrowed-slot-override`; #417 closed; follow-up #428 (D-8). `typescript-toolkit-modules` and `consumer-write-rules` rebase onto it |
| `ci-minimal-gate` (the developer, 2026-11-28: no 10k tests per PR) | SMALL (1 stage) | shaped and planned in one session 2026-11-28, no clarity-gate score (developer's "quickly") | delivered 2026-11-28 (#439, #440, admin-merged on the developer's word), `main` fast-forwarded to `develop` so the schedule runs; first nightly run 46084903352; archived `2026-11-28-ci-minimal-gate`. Supersedes D12 one way (DEC-4) |
| `openapi-refusal-problems` (#457; task 1.4 of `consumer-write-rules`, stopped by its D-5) | SMALL (1 stage) | 2026-11-28, one question round (`inputs/qa.md`); gated by a fresh reviewer 8.2 → 8.9, accepted (R-0005); scenarios S1–S4 signed off | delivered 2026-11-28 (#462, admin-merged on the local green gate at the developer's word), demo skipped, archived `2026-11-28-openapi-refusal-problems`; #457 closed; under the floor: #459 |
| `write-rules-followups` (#455, `consumer-write-rules`' floor) | SMALL (1 stage) | 2026-11-28, shaped in one round (`inputs/qa.md`); `_item_type` and the cache's lock dropped (DEC-1); gated by a fresh reviewer 8.1 → 8.8, accepted (R-0005); scenarios signed off | delivered 2026-11-28 (#464, admin-merged on the local green gate at the developer's word), demo not run (no use case added), no docs owed; archived `2026-11-28-write-rules-followups`; #455 closed; under the floor: D-7, D-8. **BREAKING**: a rule's `find(cls)` with no slot, the fake's `BadQuery` for a dotted keyword (DEC-6), `Seeded`'s two new arguments (D-8) |
| `test-queue-core-slots` (test-containers held the machine's lock at 15 % of a core, 2026-11-29) | MEDIUM (1 stage) | planned 2026-11-29, planner's score 9.1 → 9.2; fresh reviewer 8.4 → 9.2, pass, its findings folded; `CORE_RESERVE` kept at 3 by the developer (DEC-3); OPEN-1 to OPEN-5 answered by the developer 2026-11-29 (OPEN-1: a wide run leaves two slots free); scenarios signed off 2026-11-29 (`evidence/clarity-gate.md`) | delivered in #522 (2026-11-29), accepted and archived as `archive/2026-11-29-test-queue-core-slots`; MWBv2 migrated in mapping-workbench-v2#179 |
| `second-store`, `fine-grained-access` | as above | no | a shaping session; no consumer need yet (`graphql-read-api` is superseded by `gated-sparql-graphql`) |

### The first consumer's needs (shaped 2026-11-20)

MWB2 opened seven issues; each is one EPIC, in the consumer's order (D-12). The first two unblock its
`v2-02` and run in parallel (generator vs library, no shared code).

| # | Id | Appetite | Issue | Depends on | Needed by (MWB2) | PLAN (gate, 2026-11-20) |
|---|---|---|---|---|---|---|
| 1a | `uml-to-linkml` | MEDIUM (2 stages) | #196 | none | `v2-02` phase B, now | 8.8, accepted (R-0005); delivered 2026-11-21 (#212, #228), accepted, archived; hardening follow-up #229 |
| 1b | `collection-has-part` | SMALL (**BREAKING**) | #199 | none | `v2-02` 2.1b, now | 9.0, delivered 2026-11-20 (#207), archived |
| 2 | `delete-refuses-referenced` | MEDIUM (re-shaped from SMALL) | #201 | none | `v2-03` 7.1 | 8.4 → 9.2, delivered 2026-11-21 (#224, #225), archived; follow-ups #226, #227 |
| 3 | `nested-collections` | SMALL | #198 | 1b | `v2-03` 7.2 | 8.5 → 9.1, delivered 2026-11-21 (#234), accepted, archived; follow-up #235 |
| 4 | `unique-key-nulls-equal` | SMALL | #202 | none | `v2-04` stage C, `v2-05` 6.1 | 8.7 → 9.2, delivered 2026-11-20 (#211), archived |
| 5 | `listing-contains-filter` | SMALL | #203 | none | `v2-05` 4.4 | 8.8, accepted (R-0005); delivered 2026-11-20 (#216), accepted, archived |
| 6 | `testkit-event-stream` | SMALL (re-shaped from TINY) | #204 | none; before `test-debt-paydown` | not blocking | 8.5 → 9.0, delivered 2026-11-20 (#213), archived |

Every PLAN was attacked by its planner and gated by a fresh reviewer; the owner answered one round of
questions (each change's `inputs/qa.md`).

#200 is a plain bug fix (PR with a test); #197, #189, #192 block nothing and stay in the issue list.

#### Where it stands (2026-11-20, evening)

- **Delivered:** `collection-has-part` (#207, BREAKING), `unique-key-nulls-equal` (#211),
  `uml-to-linkml` stage 1 (#212: the `.qea` reader and the plain UML rules; both spikes passed),
  `listing-contains-filter` (#216), `testkit-event-stream` (#213; its tests timed out on CI, #220,
  fixed by #221).
- **Next:** `uml-to-linkml` stage 2 (critical path for the consumer's `v2-02`); wave 2,
  `nested-collections` and `delete-refuses-referenced`, unblocked since #207; `test-debt-paydown`'s
  PLAN to update for what #213 landed (its RISK-1) before that EPIC starts.
- **Release:** 0.8.0 (#210) is held until `uml-to-linkml` stage 2 merges, so the consumer upgrades once
  for its `v2-02`.
- **Issues found on the way:** #206 (two slots sharing one `slot_uri`), #208 (module import cycles;
  the converter merges such packages meanwhile), #209 (`rdf:langString`; the converter refuses it
  meanwhile), #214 and #215 (testkit follow-ups). #217 (38 unmapped tests) was closed by #216's
  map refresh.
- **2026-11-21:** `uml-to-linkml` stage 2 delivered (#228: the toolkit-aware rules, R-30, the docs),
  accepted with a follow-up (#229, the review's floor) and archived; the hand-written working classes
  were decided as D-24 (generated UML records, LinkML's `SlotDefinition`). The 0.8.0 release (#210)
  is no longer held.
- **2026-11-21:** `nested-collections` delivered (#234: the `nests` slot, the cycle check with version
  guards a write guard relies on through `GuardContext`, deep reads of a tree), accepted with a
  follow-up (#235: the member-class race, D-5, and the floor) and archived.
- **2026-11-21: released as 0.8.0** (BREAKING; #238 the CHANGELOG, #210 the release PR; tag
  `v0.8.0`, `main` fast-forwarded). All seven EPICs above ship in it: `has_part` and the toolkit's
  schema version 3 (migration `2__3`), `rp-uml2linkml`, nested collections, the refusal to delete
  a referenced aggregate, unique keys with nulls equal, the contains filter and
  `testkit.open_event_stream`. The GitHub Release tells the consumer what it gets and what to do
  (regenerate against `has_part`, raise its lock's schema version where the lock names a collection
  class) and asks it to upgrade once, for `v2-02` to `v2-05`.
- **2026-11-21: released as 0.8.1** (PATCH; #253 the CHANGELOG, #250 the release PR; tag `v0.8.1`,
  `main` fast-forwarded). It carries the fixes MWB2's `v2-02` phase B hit: the generator's
  cross-module `is_a` order (#242) and library-name aliases (#243), with `rp-generate` now importing
  its output and `--check` running mypy on it (#249); the converter's member class and `module_kind`
  (#241, #245 part 1, #247); and #226 and #200 (#251). #249 and #251 were each green, but merged
  together they left the rows target stale on `develop`; #255 regenerated it (P-0003). The
  consumer moves its lock from `v0.8.0` to `v0.8.1` and regenerates.
- **Worktrees** go in `.worktrees/` (P-0017), never beside the repository; a stage PR merges on green
  CI without waiting for the developer (P-0013).

Open follow-ups, each under the floor of its review: #125 (`aggregate-events`), #189
(`target-kind-from-the-model`), #192 (`domain-model-per-theme`). Not shaped yet; the consumer's
upgrade to 0.8.1 is planned in MWBv2 (D-12).

### The first consumer's needs, second wave (shaped 2026-11-21)

Two more issues from MWB2's `v2-02` phase B, shaped the same way: seeds in `inputs/`, one round of
the owner's questions (`inputs/qa.md`), the PLAN attacked and gated by a fresh reviewer. Library
vs generator, no shared code: they run in parallel. Part 1 of #245 (`module_kind` per package) is
fixed separately and is not in either.

| # | Id | Appetite | Issue | Depends on | Needed by (MWB2) | PLAN (gate, 2026-11-21) |
|---|---|---|---|---|---|---|
| 8 | `aggregate-validators` | SMALL | #240 | none | `v2-02` phase B, the package's 0..1 collection limits | 8.1 → 8.9, accepted (R-0005); delivered in #266, archived `2026-11-21-aggregate-validators` |
| 9 | `uml-roles-and-workflows` | MEDIUM (2 stages: roles, workflows) | #245 parts 2, 3 | `uml-to-linkml` (archived); for the consumer, #245 part 1 (RISK-3) | `v2-02` phase B, its hand-written roles and workflow files | 8.0 → 9.0; delivered in #257 and #263, archived in #264 |
| 10 | `slot-resolution` | SMALL | #277, #278 | none | `v2-02` phase B, every write of an aggregate with a business `identifier` or its own `version` | not gated: delivered as a bug fix in #289, recorded after delivery and archived `2026-11-22-slot-resolution` |
| 11 | `abstract-collection-member-class` | TINY | #274 | `uml-to-linkml` (archived), #241 | `v2-02` phase B, its abstract `Collection` and five concrete collections | no gate: run as a bug fix, delivered 2026-11-22 in #287; EPIC and PLAN written afterwards, archived `2026-11-22-abstract-collection-member-class` (#292) |
| 12 | `tenant-root-owned-parts` | TINY | #276 | none | `v2-02` phase B, creating a tenant whose root owns two required parts | no gate: run as a bug fix, delivered 2026-11-22 in #288; recorded afterwards and archived `2026-11-22-tenant-root-owned-parts` (#291) |

Row 11 was added on 2026-11-22, after the fact: the fix ran as a plain bug-fix session, and its
spine was written and archived at the developer's request once it had merged. Found on the way:
#290 (`make refresh-map` collects no tests), fixed in #294 and recorded the same way as
`refresh-map-collect` (TINY, test tooling, no spec delta), archived `2026-11-22-refresh-map-collect`.
From now on a bug fix opens its OpenSpec change before the fix (P-0020).

**2026-11-22: released as 0.9.0** (MINOR; #262 the release PR, tag `v0.9.0`, `main`
fast-forwarded; #298 the CHANGELOG). Rows 8 to 12 ship in it: aggregate validators, drawn role
definitions and workflows, and the fixes for #277, #278, #274 and #276. The release PR merged
before the CHANGELOG PR, so the CHANGELOG at the tag lacks the 0.9.0 section; the release notes
link `develop`'s. The consumer refreshes its lock (it follows `develop`) and regenerates.

### The first consumer's needs, third wave (shaped 2026-11-24)

These are issues #300 to #312, from MWB2's `v2-05` and `v2-06`. The owner's priority was #301,
#300, #302, #304, then #303, then the rest. The owner sliced them by concern and kept the
in-flight epic's own order (`consumer-gap-fixes/inputs/qa.md`).

| # | Id | Appetite | Issues | Depends on | Needed by (MWB2) | State |
|---|---|---|---|---|---|---|
| 13 | `domain-values-and-fixes` | MEDIUM (4 stages) | #301, #303, #302, #300 | none | `v2-05` stage 1 (#301); `v2-02` round trips and the transition route | delivered 2026-11-24 in #313, #314, #315, #316; archived `2026-11-24-domain-values-and-fixes` (#321); released as 0.10.0 (#317) |
| 14 | `consumer-gap-fixes` | SMALL (4 stages) | #304, #306, #311, #312 | row 13 merged | `v2-06`: one ontology collection per version (#304), roles, discussion, coverage | delivered 2026-11-24 in #330, #335, #336, #337; archived `2026-11-24-consumer-gap-fixes`; released as 0.11.0 (#333) |
| 15 | `aggregate-guards` | SMALL (2 stages) | #305, #309 | none | `v2-07` package range; `v2-06` CM delete while under review | delivered 2026-11-24 in #334, #346; planned: 8.2 → 9.3, pass (#324) |
| 16 | `grant-roles` | SMALL (2 stages) | #307, #310 | row 14 stage 2 (#306) | `v2-06` role rounds (RISK-2), audience warning | delivered 2026-11-25 in #345, #367; archived `2026-11-25-grant-roles`; stage 1 released as 0.12.0, stage 2 as 0.14.0 |
| 17 | `reference-filters` | MEDIUM (1 stage) | #308 | row 14 stage 4 (`absent` filter, same listing code) | `v2-06` CM list by source version | delivered 2026-11-25 in #356; archived `2026-11-25-reference-filters`; released as 0.13.0 (#357) |
| 18 | `consumer-test-gaps` | SMALL (3 stages: testkit, API, generator) | #319, #323, #320, #332 | none | `v2-03`: its `times=2` fault (#319), its `store.update` wrapper (#323), its label-less referrers (#320); #332 from #330's review (P-0020) | delivered 2026-11-25 in #355, #360, #361; archived `2026-11-25-consumer-test-gaps`; demo skipped; released in 0.13.0 |

Rows 14 to 16 were shaped on 2026-11-24 in one session, and each PLAN was attacked and gated by a
fresh reviewer. Rows 14 and 15 can be delivered in parallel. Row 16 starts after row 14's stage 2.
Row 17 was shaped the same day, in its own session. Its PLAN was attacked and gated by a fresh
reviewer, and it starts after row 14's stage 4 merges.
Row 18 was shaped on 2026-11-24 in its own session, from two rounds of the owner's questions
(`consumer-test-gaps/inputs/qa.md`). Its PLAN was attacked and gated by a fresh reviewer. It
shares no code with rows 15 to 17 and can start at once.

**2026-11-24: released as 0.10.0** (MINOR, **BREAKING** for generated code; #327 the CHANGELOG,
#317 the release PR; tag `v0.10.0`, `main` fast-forwarded). Row 13 ships in it: value modules
(#301), the public `expected_version` and `matched_version` (#300), the `slot_usage` fix (#302)
and the abstract-root fix (#303), which makes a slot over an abstract aggregate root an IRI in
generated code. The CHANGELOG PR merged before the release PR this time, so the tag carries the
0.10.0 section. The consumer refreshes its lock, regenerates and passes an IRI where it built the
embedded class.

### The first consumer's needs, fourth wave (shaped 2026-11-28)

These are the issues MWB2 left open after pinning 0.18.0 (none of them closed in it). They were
shaped in one session: one planner per change in parallel, the developer's answers in one round
(each change's `inputs/qa.md`), scenarios signed off by the developer, each PLAN gated by a
fresh reviewer. #472 (two rule notes with id P-0025) needed no change: the "deliver in parallel"
rule became P-0044 through `rules.py`. They are delivered in parallel, one session each (P-0044).

| # | Id | Appetite | Issues | Overlaps (merge order) | Needed by (MWB2) | State |
|---|---|---|---|---|---|---|
| 19 | `uml-workflow-assignee-tags` | SMALL (1 stage) | #471 | `collaboration/services/workflows.py` with row 20: merges first | `v2-06-cm-assignees` (unblocked by the release) | delivered 2026-11-28 (#500) |
| 20 | `kit-api-gaps` | SMALL (1 stage) | #410, #414, #477 | rebases on row 19 | worker without the identity token; batch authorisation; one `Workflows` | delivered 2026-11-28 (#499), archived |
| 21 | `listing-curie-filter` | SMALL (1 stage) | #473 | `api` router and the toy's generated files with row 22: merges first | `mwb2-toolkit-v0-17` task 2.6 filters | delivered (#498), archived |
| 22 | `collection-members-route` | MEDIUM (1 stage) | #419 | rebases on row 21 | `v2-03-collection-nesting` strict xfail | delivered 2026-11-28 (#490), archived |
| 23 | `testkit-store-hook` | SMALL (1 stage) | #413 | none; ships in the next release that comes | `v2-06-cm-review` D-8 skipped scenario | delivered (PR #485), archived |
| 24 | `model-reference-docs` | MEDIUM (1 stage) | #481 | generator manifests with rows 19, 21, 22; the toy's roles file renamed: merges last | its Antora model reference, roles table included | delivered 2026-11-28 (#491); the `docs` key, one AsciiDoc fragment per module, the roles table; review follow-ups listed under the floor in its design.md |

### The open issues, fifth wave (shaped 2026-11-28/29)

The open issues no change covered: the consumer's generic API needs left by
`v2-03-collection-management` and the review floors of earlier changes. Shaped in one session
while the developer was away: one planner per change in parallel, each question answered by the
lead from the code, the docs and the consumer's changes (each change's `inputs/qa.md`; every
such decision says "decided by the lead for the developer … revisit at sign-off"), each PLAN
gated by a fresh reviewer, the gaps folded in and accepted under R-0005. Scenarios are signed
off provisionally by the lead; the developer confirms them before delivery. Left open with their
triggers, in no change: #489 and #493 (#493 since taken by `catalogue-port`, task 2.8, ahead of
its trigger; developer, 2026-12-01), #497 (the consumer reads only `items[].id`), #125
h1–h5, #252 b–c, #235 n and o1, #192 c, d, g, #344.

| # | Id | Appetite | Issues | Overlaps (merge order) | Needed by (MWB2) | State |
|---|---|---|---|---|---|---|
| 25 | `generic-api-collection-routes` | MEDIUM (2 stages) | #494, #486, #488, #487 | `api` router, `openapi.py`, the technical schemas: merges first | `v2-03-collection-management` (referrers before delete, cascade, moves between collections) | delivered 2026-11-29 (#513, #520), archived; review floor #516, DEC-12's trigger #515 |
| 26 | `assignee-release-hardening` | MEDIUM (1 stage) | #460 | `api/entrypoints/kit.py` and `router.py` with row 25: rebases on it | `v2-06-cm-assignees` (members added through the kit release lost assignees); the consumer switches to `ServiceKit.set_grants` | delivered 2026-11-29 (#512), accepted, archived |
| 27 | `floor-behaviour-fixes` | MEDIUM (2 stages) | #252 a d g3, #189 n o, #192 a, #459, #235 k l, #214 f, #271 | `openapi.py` with row 25, the commit's guards with row 28 | none (review floors) | delivered 2026-11-29 (#511, #519), archived; follow-up #517 |
| 28 | `session-and-converter-structure` | MEDIUM (2 stages) | #453, #343 (part) | `persistence/services/session.py` and the transaction: after rows 25–27, merges last | none (refactor, behaviour unchanged) | delivered 2026-11-29 (#539, #545), archived |
| 29 | `collections-of-route` | SMALL (1 stage) | #567 | `router.py`, `openapi.py`, `rp_api_entrypoints.yaml` with `toy-service-without-workarounds`: after it | the first consumer's collection workspace and resources page (show ruled holders, drop the `has_part` subtraction); not blocking | delivered 2026-12-01 (#642), demo skipped, archived; follow-ups #643, #644, #645 |

Rows 25, 26 and 27 deliver in parallel, one session each (P-0044); row 28 waits for them.

### The sixth wave (shaped 2026-12-01)

The open issues after 0.23.0, low-priority EPICs (`fine-grained-access`, `graphql-read-api`,
`ldes-view`, `second-store`) and trigger-gated issues (#235, #515, #489, #493, #497) left out; #493 was later taken by
`catalogue-port` (task 2.8).
One planner per change in parallel, each question proposed with its evidence and a
recommendation, each PLAN gated by a fresh reviewer until it passed (≥ 8.8, R-0005), then every
decision accepted by the owner on 2026-12-01 ("all as recommended"; each change's
`evidence/signoff.md`). #192 and #189 were closed on triage; #192 c, d, g moved to #630.

| # | Id | Appetite | Issues | Overlaps (merge order) | Needed by (MWB2) | State |
|---|---|---|---|---|---|---|
| 30 | `framing-and-context-fixes` | SMALL (1 stage) | #640, #612 | delivered 2026-12-01 (#660; re-planned at stage start, re-gated 9.0) | concurrent listings answer 500; consumer contexts keep `"id": "@id"` | delivered |
| 31 | `generic-api-client-types` | MEDIUM (2 stages) | #613, #633 | planned before row 29 was delivered (#642): re-read its `inputs/code-facts.md` anchors in `router.py` and `openapi.py` at stage start; stage 2 is breaking (0.x minor, migration note) | derived slots not required in create bodies; referrer labels | delivered 2026-12-02 (#659, #682), archived `2026-12-02-generic-api-client-types`; follow-up #698 |
| 32 | `spec-grooming-guarded-behaviour` | MEDIUM (2 stages) | #635 | specs and `tests/audit/scenario-map.csv` only: any time | none | delivered 2026-12-01 (#657, #658), archived; follow-up #656 on an IRI in a string slot |
| 33 | `toy-library-example` | MEDIUM (2 stages) | #597 | CI workflow (sixth job), `check_docs.py`, the tutorial | none | gated 9.1, accepted; **low priority** (owner, 2026-12-01): not delivered in this wave |
| 34 | `review-floor-sweep` | MEDIUM (3 stages; was SMALL, amended 2026-12-01, DEC-10) | #620, #608, #607, #516, #252, #125; stage 3: #643, #644, #645 | stage 2 in `router.py` / `aggregates.py`; stage 3 the class rule and the toy fixture schema (`make generate`): before row 35 | none (review floors) | delivered 2026-12-02 (#676, #687, #689), archived `2026-12-02-review-floor-sweep`; #620, #608, #607, #516, #643, #644, #645 closed, #252 and #125 trimmed to their load triggers; demo skipped by the owner; follow-ups #691 (a referrer stored with two types listed twice, Q-20), #693 (a subclass created through its parent's route), #694 (a second most-specific rule) |
| 35 | `module-size-and-layers` | LARGE (3 stages) | #630, #629 | every package (contracts, generated-model moves, three schema renames): merges last | none (structure; BREAKING schema renames) | delivered (#757, #795, #815), accepted by the owner (`evidence/acceptance.md`), archived `2026-12-05-module-size-and-layers`; follow-ups F3 to F7 are #818 to #822 |

Row 29 (`collections-of-route`, above) was delivered while this wave was planned. Rows 30 to 32
and 34 deliver in parallel, one session each (P-0044); row 33 was moved to low priority by the
owner on 2026-12-01; row 35 waits for rows 30 to 32 and 34.

### The seventh wave (shaped 2026-12-01)

The issues opened while the sixth wave was delivered. One planner per change in parallel, each
PLAN gated by a fresh reviewer (R-0005). Every decision was proposed by the planner and decided
by the owner on 2026-12-01 ("all as recommended"; each change's `evidence/signoff.md`).

| # | Id | Appetite | Issues | Overlaps (merge order) | Needed by (MWB2) | State |
|---|---|---|---|---|---|---|
| 36 | `generation-across-targets` | MEDIUM (3 stages, in series) | #648, #651, #649 | the generator package (`rp_generation.yaml`, `cli.py`, `pipeline.py`; manifest inputs); BREAKING for a project with an IRI clash | value targets that hold converted domain classes; its IRI guard test; its re-seed runbook | delivered 2026-12-02 (#678, #681, #684), archived `2026-12-02-generation-across-targets` (#686); follow-up #695 |
| 37 | `tenant-prefix-registry` | MEDIUM (2 stages) | #653 | a new module, the collaboration and four routes; with `catalogue-port`, whichever merges first, the other rebases (DEC-11) | #187: false `unknown_prefix` findings; `v2-06-coverage-and-checks` RISK-6 waits on it | delivered 2026-12-02 (#674, #680), archived `2026-12-02-tenant-prefix-registry` (#685) |
| 38 | `write-rule-hidden-matches` | SMALL (1 stage) | #652 | the rule reader and the testkit fake: before `catalogue-port` and row 35 (DEC-7) | `v2-06-coverage-and-checks` (a server-side lock of a shared fragment); not blocking | delivered 2026-12-02 (#679), archived `2026-12-02-write-rule-hidden-matches` (#688); follow-up #692 |
| – | `catalogue-port` | LARGE (5 stages) | #647, #493 | after rows 37 and 38; stages released together (DEC-11), but 0.26.0 and 0.27.0 went out with stages 1 to 3 | #220 (slow browsing), #224 (search) | delivered 2026-12-03 (#675, #707, #718, #720, #731), archived `2026-12-03-catalogue-port`; #647 and #493 closed; demo measurement owed (7.12); EPIC B `search-index` drafted (the stream misses DEC-9 at p95) |

### The review's backlog (shaped 2026-12-04)

The backlog of the toolkit critical review, in its order:
`archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md` § Backlog. Its order line:
B1, B2, B15 now → B3 → B4 → B5 → B6 and B10 in parallel → B7 → B8 → B11 → B9 → B12, B13, B14;
B16 after B15; B17 rolls. The rows below the line of B17 are the changes added since.

Where it stands (2026-12-06): B1, B2, B3, B4, B10, B15 and `scenario-map-from-markers` are
archived; 0.32.0, 0.33.0 and 0.34.0 were released on 2026-12-05. The critical path is B5 stage 2
→ B6 → B7. MWBv2 upgrades at 0.34 now and again after B6 and B7 (owner, 2026-12-05).

Order from 2026-12-09 (owner: clean, maintainable code first, then a performance assessment,
then optimisations): `split-the-themes` stage 2 and `model-extension` stage 2 are raised to the
top; the refactors #914, #920 to #924 run before `split-the-themes` stage 3; `model-extension`
stage 3 runs after `split-the-themes` stage 3, which moves the schema modules it edits.

| # | Id | Appetite | Issues | Overlaps (merge order) | Needed by (MWB2) | State |
|---|---|---|---|---|---|---|
| B1 | `safe-defaults-and-green-nightly` | SMALL | none | none | safe session defaults, one tenant-creation rule | delivered (#789, #793), archived (#794); released in 0.29.0 |
| B2 | `record-rules-and-decisions` | SMALL (1 stage) | none | `docs-first-hour` (B15) on `AGENTS.md` and `architecture/index.adoc`: the second to merge rebases; before `split-the-session` (B4) | none (records and specs) | delivered 2026-12-04 (#778), archived `2026-12-04-record-rules-and-decisions` (#780); accepted by the owner without a demo, 2026-12-04 (no behaviour changed: the records are the deliverable); no docs owed (the docs pages were the work); B3 todos in its `tasks.md` § Open issues |
| B15 | `docs-first-hour` | MEDIUM (4 stages) | none | beside B1 and B2 (B2: the second to merge rebases); before B16 and B17 | none | delivered (#779, #790, #801, #811), accepted (`evidence/acceptance.md`), archived `2026-12-05-docs-first-hour` (#812) |
| B3 | `faster-tests-and-ci-lanes` | MEDIUM | none | after B1; before `split-the-session` (B4) | none (test-only) | delivered (#803), accepted by the owner (`evidence/acceptance.md`), archived `2026-12-05-faster-tests-and-ci-lanes`; M2 missed (unit shards spread 1.59, target 1.3): open issue for the owner; follow-ups in its `tasks.md` § Open issues |
| B4 | `split-the-session` | LARGE (4 stages) | none | after B1, B2, B3 and `module-size-and-layers`; before B5 (`enforcement-in-the-core`) and `split-the-themes` | none (structure; deep import paths moved, no root name) | delivered (#826, #837, #844, #849), accepted by the owner without a demo (`evidence/acceptance.md`: no use case changed), archived `2026-12-05-split-the-session` (#853); the seam for B5 in its `design.md`; follow-ups in its `tasks.md` § Open issues, drafted as issues for the owner |
| B5 | `enforcement-in-the-core` | LARGE (3 stages) | none | after B1 (stage 1) and B4 (stage 2); before B6, B8, B9, B13 and `fine-grained-access` (its DEC-10); `graphql-read-api` moves onto its point | medium: access set-up moves from the API kit to the core; one policy file replaces YAML roles | stage 1 delivered (#838, #845; released in 0.32.0 and 0.33.0); DD-20 fix: tenant creation bounded by the agent's ceiling (#855, released in 0.34.0); stage 2 (#883) and stage 3 (#886) delivered; accepted (`evidence/acceptance.md`, demo run, assessed by the lead on the owner's delegation), archived `2026-12-06-enforcement-in-the-core`; `fine-grained-access` reshaping filed as #887; follow-ups in its `tasks.md` § Open issues and DD-38 |
| B6 | `split-the-api-kit` | LARGE (5 stages) | #698 (item 2) | after B5 stage 2 and B3 (stage 1), B5 stage 3 (stage 2); beside B10; before B7 | medium: its routes for comments, files and dump may be replaced (unverified, Q-25) | delivered (#902, #906, #916, #936, #943; the consumer's decision, task 3.6, #918), archived `2026-12-07-split-the-api-kit`; stages 1 and 2 released in 0.36.0, stage 3 in 0.37.0, stages 4 and 5 unreleased; the first consumer declines `assignees` (DD-18); follow-ups in its `tasks.md` § Open issues, filed as #946 to #950; the consumer note mapping-workbench-v2#400; no acceptance demo asked (owner, 2026-12-07) |
| B10 | `generator-boundary` | LARGE (3 stages) | none | after B2 (stage 1) and B5's stage 1 (stage 2); beside B6; before B7, B11 | **BREAKING** (stage 2): `rp-uml2linkml` writes roles and workflows into the root schema, no files | delivered (#839, #847, #854), accepted by the owner (`evidence/acceptance.md`, no demo asked for), archived `2026-12-05-generator-boundary` (#858); released in 0.34.0; B6, B7, B11 told through their `inputs/` |
| B7 | `typed-ts-client` | MEDIUM (2 stages) | none | after B10 stage 1 and B6 stage 3 (stage 1), B6 stage 5 (stage 2); before B11 and B17 stage 2 | medium: replaces about 5.7k lines of its services, page by page | delivered (#911, #925, #952), archived `2026-12-07-typed-ts-client`; stage 1 released in 0.36.0, 2a in 0.37.0, 2b in 0.38.0; full listings page by cursor (task 2.6), which unblocks `listing-queries`; follow-ups in its `tasks.md` § Open issues |
| B8 | `mcp-surface` | LARGE (3 stages) | none | after B5 (every stage) and B6 stage 2; before B9 | none: new surface | planned 2026-12-04, PLAN gated (`evidence/clarity-gate.md`); not started, waits for B5 and B6 stage 2 |
| B11 | `react-layer` | LARGE (3 stages) | none | after B10 stage 3, B7 and B6 stages 3 and 5, B5, B8 (per stage); before B9 | high if adopted wholesale; adopted page by page, never forced | delivered (#959, #974, #1003; fix #1005), demo run 2026-12-08 with all 19 journeys passing (`evidence/acceptance.md`, verdict the owner's), archived `2026-12-08-react-layer`; S7 proved by B8's `mcp_surface.feature`; follow-ups filed as #1006 to #1023 |
| B9 | `gated-sparql-graphql` | MEDIUM (2 stages) | none | after B5 (every stage), B6 stage 2 and B8 stages 1 and 2 | none | both stages built 2026-12-22 (#1182, #1183); the close is next |
| B12 | `model-extension` | MEDIUM (3 stages) | none | after B4, B5, B6 and B10; beside B13 and B14; before B11's waiting steps and B17 | low: additive | planned 2026-12-05, PLAN gated (`evidence/clarity-gate.md`, accepted under R-0005); stage 1 delivered (#972); stages 2 and 3 back from the deferred pool on the owner's priority (2026-12-09, design D-19); PLAN re-checked against the code 2026-12-09, gated 8.75 → 8.88 by fresh reviewers, accepted under R-0005 (`evidence/clarity-gate.md`); stage 2's waits all met and O-1 and O-2 answered (a) by the owner 2026-12-09 (design D-20), so it may start; stage 3 after `split-the-themes` stage 3 |
| B13 | `search` | MEDIUM (2 stages) | none | after B4, B5 and B6 stages 2 and 3; beside B12 and B14 | low: lookups keep working | planned 2026-12-05 (`evidence/clarity-gate.md`: the lead's fresh reviewer's gaps folded in, not re-scored); not started, waits for B5 and B6 |
| B14 | `robustness-at-run-time` | MEDIUM (3 stages) | none | stage 2 after B5 stage 2 and B6 stage 3; stage 3 on the `Makefile` with B3 (the later PR rebases); `second-store`, `ldes-view` | medium: a same-id restore or store move changes tenant handling (Q-19); add `rdf-persistence-test-control` on upgrade | delivered (#831, #841, #1048); accepted without a demo by the owner 2026-12-09 (`evidence/acceptance.md`); full review fixes R-29 to R-31 with the archive; archived `2026-12-09-robustness-at-run-time`; follow-ups filed as #1051 to #1057 |
| B16 | `docs-generated-reference` | MEDIUM (2 stages) | none | after B15; stage 2 after B6 stage 3 and B5 | none in code; an OpenAPI golden it keeps changes on upgrade (unverified) | stage 1 delivered (#825); stage 2 not started, waits for B6 stage 3 and B5 |
| B17 | `docs-client-side` | SMALL (2 stages; P8 said MEDIUM) | none | after B15 (stage 1); after B7 in a tagged release and B10 stage 3 (stage 2); rolls with B8, B9, B11 | none | delivered (#836, #1036), archived `2026-12-08-docs-client-side`; accepted by the owner 2026-12-09; `AGENTS.md` principle 2 corrected the same day: roles and workflows are derived from the model since B10 (this change's DD-11) |
| – | `fine-grained-access` | LARGE (3 stages) | none | re-shaped 2026-12-05 onto B5's point (Q-27 (b), B5 DEC-10); after B5 stage 2 | nothing changes until its policy file names a slot | re-shaped and PLAN gated 2026-12-05 (`evidence/clarity-gate.md`); priority low, position last; not started, waits for B5 stage 2 |
| F4–F7 | `split-the-themes` | VERY LARGE (5 stages, 8 PRs) | #819, #820, #821, #822 | per stage: B4 always; B14 (stages 1, 2, 4a); B5 (2, 3, 4a, 4b); B6 (2, 4a, 4b); B10 (3, 4b); before `themes-follow-features` | none (structure); **BREAKING** `Tenancy`'s constructor (stage 2) | stage 1 delivered (#870); PLAN re-checked against the code 2026-12-09, gated 8.8 by a fresh reviewer, accepted under R-0005; OQ-1 answered (a) 2026-12-09: task 5.5 waits for #914, met (#1060); stage 2 ready (B5, B6 delivered); stage 3 after the refactors #914, #920 to #924 (owner, 2026-12-09); stage 4a after B14 stage 2; stage 4b ready (§ The module-size follow-ups) |
| – | `themes-follow-features` | LARGE (planner's estimate) | none | after `split-the-themes` stages 4a and 4b | none | seed only (`inputs/seed.md`); not shaped |
| – | `listing-queries` | MEDIUM (2 stages) | #771, #879, #881 | after B7 stage 2b (its task 2.6, full listings by cursor; DEC-8); B6 stages 4 and 5 touch no listing code | `v2-03-resources-one-view` ("Not in <collection>", sort inside a collection), `v2-06-cm-review-states` (several states in one tab); **BREAKING**: a repeated equality parameter ORs (DEC-1) | planned 2026-12-06 (`evidence/clarity-gate.md`); #880, #489, #497 left out (DEC-9); not started, waits for B7 2b |
| – | `scenario-map-from-markers` | MEDIUM (2 stages) | none | after B3; open branches mark their new tests (D-8) | none (test tooling) | delivered (#842, released in 0.32.0; #850), accepted (`evidence/acceptance.md`, demo assessed by the lead on the owner's delegation), archived `2026-12-05-scenario-map-from-markers` (#851); the map is generated from `spec` markers only; follow-ups (tool robustness, one `--check` test, structure, docs) in its `tasks.md` § Open issues |

### The eighth wave (triaged 2026-12-02, state 2026-12-04)

The issues opened while the seventh wave was delivered, and the sixth and seventh waves'
follow-ups. The owner decided each home on 2026-12-02.

| # | Issues | Home | State |
|---|---|---|---|
| 39 | #662 | `workflow-route-control` (SMALL): decline the generic move per class, refuse a shadowed route | delivered 2026-12-02 (#717), archived `2026-12-02-workflow-route-control` (#727); follow-ups #725, #726 (closed as a duplicate of #729) |
| 40 | #708 | bug fix (TINY): `If-Match` compared before the validators | delivered 2026-12-02 (#721) |
| 41 | #709, #710, #695 (keyword item) | `generator-consumer-schemas` (SMALL): keyword slots get an alias; `canonical_prefixes` takes an `exclude` | delivered 2026-12-02 (#714), archived `2026-12-03-generator-consumer-schemas` (#738); BREAKING: a keyword slot dumps as `class`, not `class_`; follow-up #713 closed |
| 42 | #711 | investigation, report in the issue | done: one follow-up, the workflow how-to, #724 |
| 43 | #669, #673, #670, #693, #694, #691 | `class-hierarchy-parts` (MEDIUM to LARGE): one most-specific class rule | shaped (#716), delivered (#764, #783); acceptance and archive next |
| — | #698, #695 (the rest) | folded into `module-size-and-layers`, which moved code and split nothing | both still open, routed on 2026-12-05: the generator items to F3 (#818), #698 item 2 to `split-the-api-kit` (B6) |
| 44 | #729, #725, #692 | bug-fix session "contract and test hygiene" | closed (PR #740) |
| 45 | #713, #715, #656 | bug-fix session "slot naming and usage" | closed |
| 46 | #719 | debugging session: a service kit keeps about 28 MB | closed |

### The module-size follow-ups (shaped 2026-12-05)

`module-size-and-layers` DEC-7's follow-ups F4 to F7, shaped with the owner in four rounds
(`split-the-themes/inputs/qa.md`). F1 and F2 are `split-the-session` (B4) and `split-the-api-kit`
(B6); F3 (#818, the generator) waited for `generator-boundary` (B10), delivered and archived 2026-12-05.

| # | Id | Appetite | Issues | Waits for (merged) | Needed by (MWB2) | State |
|---|---|---|---|---|---|---|
| F4–F7 | `split-the-themes` | VERY LARGE (5 stages, 8 PRs) | #819, #820, #821, #822 | per stage: B4 always; B14 (stages 1, 2, 4a); B5 (2, 3, 4a, 4b); B6 (2, 4a, 4b); B10 (3, 4b) | none (structure); **BREAKING** `Tenancy`'s constructor (stage 2) | planned 2026-12-05; PLAN gated by a fresh reviewer (`evidence/clarity-gate.md`); re-checked against the code 2026-12-09 (8.8, accepted under R-0005) |
| – | `themes-follow-features` | LARGE (planner's estimate) | none | `split-the-themes` stages 4a and 4b | none | seed only (`inputs/seed.md`), the owner's split of `split-the-themes` (its DEC-6); not shaped |
| – | `service-kit-groups` | not sized | none | `oversized-modules` stage 4 | none (structure); **BREAKING** `ServiceKit` | the group-wide break of `ServiceKit` (`oversized-modules` DEC-10): `kit.py` stays in `CEILINGS` until then; not shaped |

### The ninth wave (shaped 2026-12-08)

The first consumer filed #976 to #992 against v0.40.0, most "requested for 0.41.0". The
coordinator triaged them with the open pool. The owner asked for them to be shaped and placed
without questions, so each DEC is the coordinator's choice, open to the owner's overrule at its
PLAN's sign-off.
- The new changes are shaped: each has its EPIC and its seeds in `inputs/`. Each PLAN is derived in
  its own session.
- The bugs go to fix sessions, outside any EPIC.

| # | Home | Appetite | Issues | Position | State |
|---|---|---|---|---|---|
| W9-1 | fix session "typed client and comment fixes" | outside an EPIC | #987, #988, #989, #990, #977, #981 | after `fine-grained-access` s2 (#994); before 0.41.0 | not started |
| W9-2 | the #933/#938 fixes PR | outside an EPIC | #991 (the 0.40.0 upgrade-note heading; the release-step check goes to the release how-to) | in the merge queue now | branch rebased, gates next |
| W9-3 | `collaboration-for-clients` | MEDIUM (2 stages) | #976, #978, #979; #950 split (DEC-5: item 1 done by #972, item 3 to `mcp-surface` s3, item 2 stays) | after `fine-grained-access` s2 | planned 2026-12-08, gated 8.2 → 9.1, pass (fresh reviewers); Q-1 to Q-4 answered (a), scenarios signed off; waits for #994 |
| W9-4 | `client-for-servers` | MEDIUM (2 stages) | #982, #983, #984, #985, #986 | after W9-1 (same template) | shaped |
| W9-5 | `file-routes-per-class` | LARGE (3 stages) | #980, #753, #947, #948 | independent; rebases on `split-the-themes` if that goes first | shaped |
| W9-6 | `search-in-list-screens` | SMALL (1 stage) | #992, #880 | after `listing-queries` s2 | planned 2026-12-08, gated 8.6 → 9.33, pass (fresh reviewer); Q-1 answered by the owner (2026-12-08): an unusable `q` is `400 bad-query`, like every listing filter (was 422) |
| W9-7 | `delete-with-referenced` | SMALL (1 stage) | #967 | after the #932 fix session | shaped |

Already placed and unchanged: #932 with the hidden count (fix session after #933/#938), #963
(after `listing-queries` s2), #966 and #945 (draft PR #975), #969 and #971 (the test and perf
pool), and #771 (`listing-queries` s2).

### The tenth wave (placed 2026-12-08)

The issues filed against the React layer and the tooling while the ninth wave was planned. The
owner placed them on 2026-12-08: the bugs go to fix sessions, outside any EPIC; the layer's
features are shaped now into one change and delivered after `collaboration-for-clients`. Each DEC
of that change is the lead's choice, open to the owner's overrule at its PLAN's sign-off.

| # | Home | Appetite | Issues | Position | State |
|---|---|---|---|---|---|
| W10-1 | fix session "React layer fixes" | outside an EPIC | #1019, #1023, #1016 | now | running |
| W10-2 | fix session "tooling fixes" | outside an EPIC | #1007, #1013 | now | running |
| W10-3 | the #933/#938/#991 fixes PR (W9-2) | outside an EPIC | #1024 | with that PR | joined |
| W10-4 | fix session "relations reader" | outside an EPIC | #1021, #1014, #1010 | after `collaboration-for-clients` s1: they touch `CallerGuard` and the relations code it edits first | not started |
| W10-5 | `react-layer-follow-ups` | MEDIUM (2 stages) | #1008, #1009, #1011, #1012, #1015, #1017, #1018, #1022 | after `collaboration-for-clients` (its s2 after that change's s2: #1008 needs the thread's authors and roles) | shaped 2026-12-08, read cold by a fresh reviewer, its findings folded in; Q-1 to Q-6 answered (a) and DEC-1 to DEC-9 confirmed by the owner 2026-12-08 |
| W10-6 | the first React tutorial ends on the layer | outside an EPIC | #1020 | after `docs-client-side` s2 | not started |
| W10-7 | deferred pool | – | #1006 (a structured list of refused fields in a 422) | an API contract change, shaped when a consumer asks | deferred |

### The portfolio review (2026-12-18)

All fifteen open EPICs and the 63 open issues were reviewed together (`epic-portfolio-review`),
from a facts report first. The owner delegated the decisions ("take decisions yourself", 2026-12-18),
so each move below is the lead's and the owner may overrule it. The order is in
`openspec/roadmap.yaml`. For an open change, the State column here replaces the one in the tables
above.

**Where each open EPIC stands** (facts: ticked tasks and merged PRs, not header text):

| Group | Id | State | Next |
|---|---|---|---|
| Structure first (owner, 2026-12-09) | `split-the-themes` | stage 1 (#870) and stage 2's moves (#1072) delivered | task 2.5, the **BREAKING** bundle; then stage 3 (waits met); 4a and 4b |
| | `model-extension` | stage 1 delivered (#972) | stage 2 now; stage 3 after `split-the-themes` stage 3 |
| Finishing what has started | `docs-generated-reference` | stage 1 delivered (#825); stage 2 built on its branch, no PR | open the stage 2 PR |
| | `search` | both stages merged (#968) | close task 2.4 and archive (`spec-stewardship`) |
| | `collaboration-for-clients` | stage 1 delivered (#1038) | stage 2 (threads) |
| | `file-routes-per-class` | stage 1 delivered (#1067) | stages 2 and 3 |
| | `mcp-surface` | stages 1 and 2 delivered (#965, #993) | stage 3 (writes, deletes, the audit) |
| From the consumer's issues | `search-in-list-screens` | gated 9.33, waits met | deliver |
| | `delete-with-referenced` | gated 9.15, waits met (#932 closed) | deliver |
| | `client-for-servers` | PLAN written, 0 of 10 | after the fix session W11-1 |
| | `react-layer-follow-ups` | EPIC only | derive the PLAN; after `collaboration-for-clients` stage 2 |
| The review's backlog | `gated-sparql-graphql` | gated 9.0, not started | after `mcp-surface` stage 3 |
| Deferred pool | `fine-grained-access` | stages 1 and 2 delivered (#930, #994) | stage 3 (OpenFGA) parked until a consumer needs it |
| | `ldes-view`, `second-store` | EPIC only, low priority (owner, 2026-11-30) | unchanged; `second-store` takes #1051 |

**Moves** (decided by the lead on the owner's delegation, 2026-12-18):

| Move | What | Why |
|---|---|---|
| defer | `fine-grained-access` stage 3 goes to the deferred pool | property-level access is delivered; no consumer asks for OpenFGA |
| roadmap move | `gated-sparql-graphql` starts after `mcp-surface` stage 3, not beside it | finish one surface before the next; both use the same read calls and error vocabulary |
| absorb | #863 and #1054 into `split-the-themes`; #1053 into `file-routes-per-class` (its task 3.4); #1051 into `second-store`; #752 and #742 into `fine-grained-access` | each reads that change's contract; a merge is a cut, so nothing else moved |
| new EPIC | `public-faces`, MEDIUM, 3 stages (#860, #946, #782) | one face for the library, one for the service kit; after `split-the-themes` |
| new EPIC | `generator-layers`, LARGE, 4 stages (#818; parts of #629 and #695; #698 item 1) | F3 of `module-size-and-layers`, never opened; eight modules over the size guard today |
| new EPIC | `performance-assessment`, MEDIUM, 2 stages (#1052, #971, #963, #252, #125) | the owner's second step of 2026-12-09 had no owner; after `split-the-themes` |
| new EPIC | `review-floor-sweep-two`, MEDIUM, 3 stages (#1057, #949, #692, #969, #698 item 2) | the floors since `review-floor-sweep`; its triage found 31 of 49 items still true |

No two open EPICs were merged: the review found no duplicate mechanism between them, only stale
waits. The four new EPICs were shaped the same day, one planner each, with the owner away: every
DEC is the planner's choice, listed with its options under each proposal's open questions for the
owner's overrule at the PLAN's sign-off. None has a PLAN; each PLAN is derived in its own session
(`epic-planning`). What their triage left out: #1050 waits for `split-the-themes` task 3.3 and is
then a small refactor of its own; the rest of #629, #695, #946 and #949 stays in those issues,
named under each proposal's No-gos. `themes-follow-features` stays a seed.

**Issues outside an EPIC:**

| # | Home | Issues | Position |
|---|---|---|---|
| W11-1 | fix session "generated contract fixes" | #1046, #1058, #1059 | now; before `client-for-servers` stage 1 (the same generated client) |
| W11-2 | fix session "docs and examples tooling" | #749, #750, #751 | any time |
| W11-3 | release chore | #1055 (remove the test-control shims) | with 0.42.0, whose release PR #1041 is open |
| – | trigger-gated pool | #1006, #950 (item 2), #489, #497, #515, #235, #1056 | each when its trigger fires |
| – | rolling, no EPIC | #1073 (the token cost of agent sessions) | process, not the product |

Every other open issue is owned by the open EPIC that names it in the tables above.

**Status corrections applied:** each open proposal now opens with a dated status line. The rows of
B8, B9 and `fine-grained-access` above said "not started"; W9-1 said "not started" (merged as
#1026); W10-1 and W10-4 are merged (#1065, #1066, #1074); the #932 fix and `listing-queries` are
done, so nothing waits on them. The facts report also lists text inside designs that names an
archived change as open (PF-3); the status lines answer those, and the design text is left as it
was written.

### The economy pass (2026-12-19)

A second read of the same portfolio for cost, from each change's open tasks. The owner decided on
2026-12-19: "apply the recommended cuts and order changes, where unsure do nothing". Where a row
here differs from the tables above, this one holds.

| Move | Change | Before | After | Where the cut part lives |
|---|---|---|---|---|
| cut | `generator-layers` | LARGE, 4 stages | MEDIUM, 2 stages: the splits of the eight oversized modules | the layers and the move of 36 modules stay on #818; the feature test split on #695; the `dump.py` item on #629 |
| cut | `public-faces` | MEDIUM, 3 stages | SMALL, 2 stages: the two faces, the default for `rules` | the keyword bundles and the router items stay on #946 |
| cut | `performance-assessment` | MEDIUM, 2 stages | SMALL, 1 stage: the assessment | each finding is an issue with its figure; a fix is a change of its own |
| cut | `review-floor-sweep-two` | MEDIUM, 3 stages, 31 items | SMALL, 1 stage, 14 items: 6 tests, 8 small refactors (`inputs/cut-2026-12-19.md`) | #969 is a fix of its own, now; 16 items are fixed on touch and stay on their issues |
| cut, archive | `fine-grained-access` | LARGE, stage 3 parked | archived with stages 1 and 2 | stage 3 is the seed `openfga-role-source`; #752 and #742 are roadmap rows |
| order | `react-layer-follow-ups` | after `collaboration-for-clients` | after `client-for-servers`, which moves its templates; only its stage 2 waits for `collaboration-for-clients` stage 2 | – |
| order | `performance-assessment` | after `split-the-themes` | starts after none: it changes no production code | – |
| order | `search-in-list-screens`, `delete-with-referenced` | separate sessions | one session, back to back | – |
| order | `generator-layers`, `review-floor-sweep-two` | fifth group, clean code next | first group, beside `split-the-themes` (owner, 2026-12-19: "move generator-layers and review-floor-sweep-two up beside split-the-themes") | – |

Not applied, the owner's call: parking stage 2 (GraphQL) of `gated-sparql-graphql`; moving tasks
4.5 (the keyed registry) and 5.5 (the provenance home) of `split-the-themes` out to issues; shipping
#782 before `split-the-themes`. No two EPICs were merged. The todo "an MCP `search` tool" stood in
two changes and now stands in `mcp-surface` only.

### PLANs derived (2026-12-19)

Owner's words: "derive the PLANs for generator-layers and review-floor-sweep-two … is there any
other epic that has not plan, if so do it now". Five EPICs gained `design.md`, `tasks.md` and
`evidence/clarity-gate.md`, each planned by its own planner and read by a fresh gate reader:

| EPIC | Gate | Left for the owner |
|---|---|---|
| `generator-layers` | 8.6, then 9.0 (lead, gaps only) | DEC-13 to DEC-17; Q-2; the spec scenario with no test |
| `review-floor-sweep-two` | 8.9, accepted | S11 here or in `split-the-themes`; two test rows beyond the six |
| `public-faces` | 8.5, then 9.0 (lead, gaps only) | appetite (the reader says MEDIUM); DEC-9, a break for consumers |
| `performance-assessment` | 8.9, accepted | DEC-11 to DEC-14; the Fuseki heap (Q-7) |
| `react-layer-follow-ups` | 8.7, then 9.0 (lead, gaps only) | DEC-10 to DEC-13; stage 2 waits on a stage |

In all five the invariants are the planner's proposals and await the owner's confirmation.
`ldes-view` and `second-store` stay without a PLAN (low priority, owner, 2026-11-30).

### Why this order

1. **#72 and the release first, as fillers.** Both are independent and small. Cutting 0.2.0
   (pending since 2026-11-10) before `atomic-commit` gives consumers a version tag from before the
   commit behaviour change.
2. **`atomic-commit` before every other feature.** MWB2's v2-02 waits on it, and three EPICs write
   several aggregates at once: the collaboration EPIC (cascade delete, a transition with its
   record and comment, delete with comments), unique keys (their guard joins the transaction's
   guard) and events (the outbox insert joins the transaction). Issue #76 is folded in: it fixes
   the same hub (`Session._graph`), so one impact gate covers both.
3. **The collaboration EPIC next**: the consumer's shaped model waits on it. Its stage order was
   changed to reverse references, collections, discussion, workflow, because a transition posts
   its comment into the thread. The version token on read (its former DEC-8) moved to
   `atomic-commit`.
4. **Unique keys** after it: no consumer is waiting for them, and they reuse the transaction.
5. **Tenant governance** (dump/restore, application data, several stores): the developer's own need
   of 2026-11-10, in the order that lets each reuse the one before.
6. **Message bus, events, then migrations.** The developer confirmed the events need on
   2026-11-13 and widened it to event-driven applications as in Cosmic Python, so the in-process
   layer (`message-bus`) comes first and the broker layer (`aggregate-events`) builds on it;
   migrations become pressing once consumers keep data across schema changes. Dump/restore's
   manifest records the schema version that migrations will read.
7. **`second-store`, the client, fine-grained access** last: no consumer need yet.

### Readiness and what the developer reviews (2026-11-13)

**Reviewed 2026-11-13: the developer accepted every recommendation** ("accept all
recommendations"), the review items of the table below included. Each proposal carries a
"Developer review 2026-11-13" note; `message-bus` DEC-13 and `aggregate-events` DEC-10 record the
event decisions.

Every PLAN below was attacked and clarity-gated by a reviewer who did not write it; the findings
are recorded in the PLAN's last gate PD. "Ready" means it can go to an epic session now; the
review items are decisions the lead took on the developer's behalf and the developer may overrule.

| Change | Gate | Ready? | Review first |
|---|---|---|---|
| `boundary-owned-hint` | 9 | delivered, archived | none |
| `release-pipeline` | 8 → 9 | delivered, archived | PD-1: `main` is moved to the tag by hand after each release (`GITHUB_TOKEN` cannot push workflow changes); PD-4: CHANGELOG kept by hand, release-please writes only the notes; PD-5: PyPI jobs removed; PD-9: 0.2.0 cut by the first run |
| `atomic-commit` | 8 → 8.5 → fixed | delivered, archived | DEC-4: default limit 500 roots and batch mode built now; the all-or-nothing behaviour change ships without a flag; #76 folded in |
| `cross-aggregate-unique-keys` | 8 → 9 | delivered, archived | PD-2: an unscoped `unique_keys` declared on a root now fails generation; PD-11: duplicates are found by an operator call `key_duplicates()`, not by generation (generation never sees data); PD-8/PD-9: 409 `key-conflict`, version conflicts reported first |
| `tenant-dump-restore` | 7.5 → 9 | delivered, archived | DEC-1: restore always into a new tenant; DEC-2: the tenant id is rewritten in every IRI, policies that glue the id to other characters are refused; DEC-4: grants not dumped, the restorer is the only grantee |
| `collaboration-and-reference-collections` | 8 → 8.5 → fixed | delivered, archived | a `Collaboration` service opened from the kit (not `session.*` methods); comments and transition records are toolkit-written aggregates no generic route serves; replies target the aggregate; undefined transition → `Conflict`, state changed by a plain write → `Forbidden`; deleting a resource deletes its comments and records |
| `app-level-data` | 7.8 → 9 | delivered, archived | DEC-1: a database of its own, `{prefix}-app`; DEC-2: access from global roles at level `system` only, so an application editor can edit every tenant; DEC-3: Python only (`require_application`, `application_iri`, `application_session`); the application IRI never answers as a tenant; the annotation is inherited along `is_a`; a session refuses the other space's classes by `rdf:type` |

Shaped, not planned (PLAN at the start of their epic session): `tenant-stores`,
`second-store`, `message-bus`, `aggregate-events`, `schema-migrations`, `typescript-client`,
`fine-grained-access`. Their open questions are answered as leader's choices in each proposal and
`inputs/seed.md`. The three that needed the developer were answered on 2026-11-13:

- Restore under the original tenant IRI or across IRI policies: not now (`tenant-dump-restore`
  DEC-1 confirmed).
- GraphDB Free as the second store: yes (`second-store` DEC-5 confirmed).
- Events: yes, and more broadly event-driven applications as in Cosmic Python, adopting libraries
  where needed. `aggregate-events` was split: `message-bus` (in process, hand-rolled as in the
  book) and `aggregate-events` (outbox, FastStream with Redis Streams first, SSE). Then, the same
  day, the messages were integrated with PROV-O: commands are `prov:Activity` subclasses in three
  layers, the events a fixed PROV set, one message per commit (`message-bus` DEC-1 to DEC-7,
  repository rule P-0001). Review the leader's choices: `message-bus` DEC-10 (activity records kept
  as audit) and DEC-11 (hand-rolled bus), `aggregate-events` DEC-6 (FastStream).
