# Hand-over: safe-defaults-and-green-nightly, after stage 1

## Done
Stage 1 (the only stage), PR #789 (merged by the watch-and-merge command after this note, on the
owner's yes: the change is BREAKING for MWBv2).

## Decided since the PLAN
D-7 to D-15, F-1 to F-4 (design.md, Delivery decisions and "Stage 1 review"); the owner's: D-8,
D-12, D-14, D-15.

## Open
- **Release right after the merge** (D-8, D-14, authorised by the owner): it moves the first-api pin
  so the nightly `example-release` job turns green, and ships the tenant-creation rule and the
  `opentelemetry-api<1.46` cap to consumers. Until then that nightly job is red.
- **Upstream:** the FastAPI issue is drafted in `evidence/upstream-fastapi-otel.md` and reproduced;
  it is posted only on the owner's yes. Lift the cap in `pyproject.toml` when FastAPI is fixed.
- **Tasks 2.1, 2.2** (tasks.md §2): trigger the nightly by hand on `develop` and record its
  generator job in `evidence/timing.md`; tell MWBv2's owner to set `tenant_creator_roles` and name
  this change id (through the owner; nothing sent without consent).
- **Archive overlaps:** docs-first-hour's delta also MODIFIES `rp-developer-checks` "CI runs the
  static checks and the tests in parallel jobs, without containers" (D-9); the second to archive
  rebases its delta to keep both changes' scenarios. module-size-and-layers stage 2 declares the
  import contracts: whichever merges second rebases on develop and runs `make check-architecture`
  (`collaboration/services/schema_sessions.py` is the new module). docs-first-hour stage 2 also
  edits the user manual and tutorials: the second to merge rebases and resolves.
- **For B3 (faster-tests-and-ci-lanes)**, inherited from here: the PR workflow
  `.github/workflows/generator.yaml` (path filter = every manifest input; not a required check);
  `GENERATOR_SPLITS = 3` with `make test-generator-ci GROUP=<n>` and `make
  coverage-combine-generator` (Makefile); shards split by count, since `.test_durations` holds no
  generator tests (B3's S3 refreshes it, and its Q-13 decides the shard count, RISK-4); the
  explicit timeout rule and its tooling test `tests/unit/tooling/test_timeouts.py` (D-12); the
  nightly generator job at 45 minutes; timing evidence in `evidence/timing.md`. The nine lock-step
  whole-pipeline tests carry the 600 s ceiling because the hosted runner runs them far slower than
  3 × their local time (D-15): speeding them up is B3's first lever on this lane.
- **Under the floor** (design.md "Stage 1 review"): S5 to S8, test-strength suggestions, owed by
  nobody. Four pre-existing `rp-developer-checks` scenarios carry no row in the scenario map
  ("a failing lint in CI", "no containers in CI", "the fast lane", "the stage gate"), as before
  this change.
- **Session hygiene:** a builder of 1.7 waited with a `timeout` around `tail -f` (trigger T1, the
  check re-run by the full gates); the stage worktree had no `temp/` folder, so the first
  `make reindex` failed until it was made.

## Next
The acceptance demo (offered: the change alters the tenant-creation use case), then the archive in
its own PR (`openspec archive safe-defaults-and-green-nightly --yes`, then `make fix-spec-links`).
Read first: proposal.md "As delivered", design.md D-8, D-14, tasks.md §2.

## Prompt
Act as the team lead (meaningfy-building:team-lead) and close the OpenSpec change
`safe-defaults-and-green-nightly` in rdf-persistence from
openspec/changes/safe-defaults-and-green-nightly/handover.md, following epic-delivery: the
acceptance demo or its skip record in evidence/acceptance.md, tasks 2.1 and 2.2, then the archive in
its own PR from a fresh worktree off origin/develop (`openspec archive safe-defaults-and-green-nightly
--yes`, `make fix-spec-links`), rebasing the rp-developer-checks delta if docs-first-hour archived
first. Authority: commit, push, open the PR into develop and merge it with
`gh pr merge <n> --merge --admin` only on green CI. Questions to me in one round.
