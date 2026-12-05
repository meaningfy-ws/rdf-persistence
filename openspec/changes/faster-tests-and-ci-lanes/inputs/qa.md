<!-- SECONDARY INPUT: preserved, never groomed. -->

# Questions and answers of faster-tests-and-ci-lanes

## Round 1, shaping, 2026-12-04 (answered)

Each question was taken as recommended by the lead, on the developer's instruction "go ahead,
finish" (2026-12-04). These are the lead's choices, not the developer's own answers: the developer
may overrule any of them, and an overruled answer re-opens the decision it feeds.

| Question | Context | Options | Taken | Why | Feeds |
|---|---|---|---|---|---|
| Q-10 which reductions | P7 proposed R-1 (shared service), R-2 (one set-up per grant case), R-5 (parametrised tables), R-7 (structure guards as checks), S3 (durations). R-2's probes write; R-5 and R-7 save seconds | (a) S3, then R-1 by the go rule; R-2 dropped; R-5, R-7 open issues; (b) all five now; (c) S3 only | (a) | the largest measured lever first; nothing that changes what a test proves | DEC-1, DEC-2 |
| Q-11 and Q-12 drop the twins | 151 feature scenarios also proven at unit (R-3); 89 container scenarios also proven at unit over conformant fakes (R-4) | (a) none in this change, revisit after B2's scenario markers; (b) per scenario now; (c) wholesale | (a) | a drop needs a survivor at `high`, which 63 % of the map's rows cannot name; R-4 saves nothing in CI | DEC-2, open issue |
| Q-13 feature shards | the repository is public: standard runners cost no minutes; the limit is 20 jobs at once | (a) 3 shards on PRs and nightly; (b) 2 shards; (c) one job | (a) | the PR gate from about 12.5 to about 5 to 7 min | DEC-3 |
| Q-15 a seed in a stage | P-0022 and P-0049 forbid it | (a) no; (b) build a seed cached per commit | (a) | an uncached seed costs more than the run it saves | DEC-10 |
| Q-B3-1 durations fresh | `.test_durations` went stale because it is refreshed by hand | (a) nightly records, the Actions cache serves, committed file as fallback; (b) by hand; (c) nightly artifact the lead commits | (a) | no person in the loop; no 7,600-line commits | DEC-4 |
| Q-B3-2 spine-only PRs | planning PRs run the 10 to 17 min feature lane | (a) skip `ci.yaml`, `make check-spec` in `docs.yaml`; (b) run everything | (a) | nothing those jobs test can change | DEC-5 |
| Q-B3-3 sharing the service | the router's unit tests build a service per test | (a) `service`, `client`, `scene` shared, rule-matched tests move to `fresh_*`; (b) new `shared_*` fixtures adopted per file | (a) | the common case needs no edit; the teardown check and the seeded runs find the tests that must move | DEC-6 |

## Round 2, delivery, 2026-12-05 (answered by the developer)

| Question | Options | Answer | Feeds |
|---|---|---|---|
| Q-B3-4 sign off the 12 ADDED or MODIFIED scenarios of `specs/rp-developer-checks`; fold the marker fix of the open issue "A shard stops before writing" into task 1.2, so "a failed shard" holds as written | (a) sign off, fold the fix; (b) sign off, fix stays open; (c) revise first | (a) | D-9, task 1.2 |

The answers of round 1 still hold on `develop` at `9e2de5aa6`; none revisited.

Q-14 and Q-17 were answered in B1 (`safe-defaults-and-green-nightly/inputs/qa.md`). Q-18 belongs to
B14 (DEC-11).
