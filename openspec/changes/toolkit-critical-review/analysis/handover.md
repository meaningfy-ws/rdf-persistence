# Hand-over: toolkit-critical-review

The state a later stage (or a session after `/compact`) starts from. Session decisions S-1 to S-8:
`design.md` § Delivery decisions.

## Stage A (in progress)

### Checks at stage start (task 1.3)

- Pin (S-5): `git diff --quiet 1431881bb HEAD -- rdf_persistence rdf_persistence_generation tests`
  exits 0; the worktree HEAD `f944e3c24` adds only the change folder.
- Serena (S-6): project `toolkit-critical-review` activated on the worktree; one
  `get_symbols_overview` on `rdf_persistence_generation/extensions/mermaid.py` read it.
- GitNexus: `make reindex` started in the worktree on 2026-12-03 21:35; still running at the first
  member reports. Every worktree index is named `rdf-persistence`; the worktree's entry is told
  apart by its `path`. Members were told to use only that entry, never the main checkout's.

### Team and spawns (D-5: nine)

| Id | Agent | State |
|---|---|---|
| M1 | P1 library, blind | report accepted (2.5); P1A in V1's queue |
| M5 | P3 declared | dispatched after the merge (3.1), S-8; P2's historical rows to be sent when ready |
| M6 | P7 | dispatched early (S-8): its inputs P0 and P1 exist |
| M2 | P1 API and generator, blind | report accepted (2.5); P1B in V1's queue |
| M3 | P0, then P2 | P0 accepted (2.5), in V1; now on P2 (S-8) |
| M4 | P4, then docs inventory | P4 accepted (2.5), in V1's queue; now on the docs inventory (S-8) |
| V1 | stage A verification | verifying P0, then P1B, then P4 |

Spawns used: 7 of 9 (V2, V3 left).

Catalogue merge (3.1): `temp/merge_catalogue.py`, idempotent (same checksum twice). 107 rows from
P1A, 80 from P1B (the members' reports said 108 and 77; the files are what counts), 32 P1B ids
renumbered on collision, 47 rows matched across packages by qualified symbol.

### Accepted reports, notes

- M1's first brief went out with an unfilled `{COMMON}` placeholder; the standing context followed
  by SendMessage before its first finding. Check its report for that window (forbidden reads).
- M3 (P0): 17 findings. No complexity block ranks C or worse (the ruff cap of 10 and xenon rank B
  hide hotspots; 46 blocks sit at 10); `session.py` leads size, summed complexity and churn; the PR
  gate takes 16.8 min; the generator nightly lane 27 to 29 min, 2 of the last 3 nightlies failed;
  `.test_durations` holds unit tests only. GitNexus clusters (metric 4) to be added once indexed.
- M2 (P1B): 27 findings, 62 FR and 15 NFR rows; no GitNexus flows (index missing), tests cited by
  name instead. Not blind: none.

- M1 (P1A): 30 findings (3 high: F-P1A-001 session holds six concerns; F-P1A-002 `open_session`
  defaults switch the guards off, only the api kit wires them; F-P1A-003 no access checks in
  `Session`/`UnitOfWork`, bus handlers get full reach), 107 rows. Not blind: none; Serena reference
  results showed 2 to 3 lines of test code, no finding rests on them. Ran read-only `wc`/`find`/
  ast-grep CLI beyond "git only": accepted, no test lane. `AccessRules.readable_slots` is a stub
  (F-P1A-004); SHACL validation only in `api` (F-P1A-008); testkit imports `api` (F-P1A-007).
  Open: MWBv2 cost cells marked unverified, for P6 (lead reads MWBv2 at `3adb83ce`).
- M4 (P4): 30 matrix rows, 22 findings, about 45 of 50 sources primary. Key: no standard gives
  row- or class-level access control (gated SPARQL needs our own enforcement point); SHACL 1.2 is a
  Working Draft (2026-11-26); Hydra is only a CG draft; LinkML 1.12 generates OpenAPI 3.1; MCP
  2026-07-28 has no protocol session; docs now serve agents (`llms.txt`, docs MCP servers). Open,
  to P5: workflow as a target concept (M4 recommends yes, minimal: state plus event-triggered
  actions); tenancy beyond policy (no platform has first-class tenants).

- M4 (docs inventory, 3.4): 89 pages, 15 findings. Quadrants: 42 explanation (32 of them the
  background study), 17 mixed, 16 how-to, 8 reference, 2 tutorial, 4 index. **The brief's
  premise was wrong**: `#how-long-the-checks-take` resolves (`develop/index.adoc:106` with
  `idprefix ''`, `idseparator '-'` in `docs/antora-playbook.yml:29-30`; lead re-checked), so
  F-DOC-001 is `refuted`. The getting-started tutorial installs `v0.7.0` while the release is
  `0.27.0` (F-DOC-003); `:page-revised:` 2026-11-10 on 14 pages edited 2 to 61 times since
  (F-DOC-008); the first hour has no API, client or React (F-DOC-004/005). Open, to P8: background
  study as an archive section (recommended) or out of the site; release notes in how-tos to one
  upgrade page (recommended) or a changelog.
- V2 spawned early (S-8), 8 of 9 spawns; docs inventory first.

### Open questions for the owner (to P5 or P8, not blocking stage A)

- F-P1B-013: in the EA-first path, which file is the master: EA, LinkML after the first
  conversion, or both with a drift check (M2 recommends the drift check).
- F-P1B-005: who may create a tenant; M2 recommends a consumer-set policy, closed by default.
- F-P1B-020: is a typed TypeScript or React client in the target's scope (today only types).
- The nightly generator-lane failures of 2026-12-02 and 2026-12-03: P2 or P7 to explain.

## Stage A summary (for the owner, task 2.7)

Verification (`verification/stage-A.md`, V1): all four documents accepted. P0 9/10 confirmed,
1 wrong; P1B 10/10; P4 10/10 (matrix cells 4/5); P1A 9/10, 1 wrong. Lead fixes from V1: F-P0-013
and F-P1A-006 refuted (testkit test-control tooling is a documented consumer feature); F-P1B-005
re-graded medium → high; PostgREST transactions cell `yes` → `partial`.

GitNexus: the worktree index never became available during stage A (`make reindex` still
computing embeddings 26 min in). Every P1 capability rests on a symbol plus a test name (RISK-2's
alternative); no GitNexus flow is cited. Endpoint-to-library flows to be re-checked once indexed.

**P0 baseline (M3, 17 findings).** 324 modules, ~52k lines. `session.py` (2,235 lines) leads size,
summed complexity (334) and churn (104 commits with renames). No block ranks C: the ruff cap (10)
and xenon (B) flatten complexity, 46 blocks sit exactly at 10, so per-function complexity cannot
rank hotspots. PR gate 16.8 min (`testing.adoc` says "a few minutes"); generator nightly 27 to
29 min; `.test_durations` holds unit tests only, `tests/unit/api` 56 % of it. 1,789 renames in one
month make path churn undercount.

**P1A library (M1, 30 findings, 107 rows).** Top: F-P1A-001 (high) `Session`/`Transaction` hold
six concerns; F-P1A-002 (high) `open_session` defaults switch off unique keys, write guards,
referenced-delete refusal and dependence, only the api kit wires them, so the library alone has no
safe set-up; F-P1A-003 (high) `Session` and `UnitOfWork` check no access, bus handlers get full
reach; F-P1A-004 `readable_slots` always `None` (property-level access is a stub); F-P1A-008 SHACL
validation lives only in `api`.

**P1B API and generator (M2, 27 findings, 80 rows).** Top: F-P1B-005 (high) any valid token can
create a tenant (a database and a bucket); F-P1B-006 no routes for comments, assignments, file
upload/download, tenant dump/restore; F-P1B-013 nothing writes back to `.qea` (EA-first path is
one-way); F-P1B-004 one `PUT` reads the aggregate up to three times; reads in seven formats, writes
in JSON and JSON-LD only; the generator's testkit imports the API.

**P4 landscape (M4, 22 findings, 30 matrix rows).** No standard gives row- or class-level access
control, so gated SPARQL needs our own enforcement point; ODRL defines no evaluation; SHACL 1.2 is
a Working Draft with forms and rules split out; Hydra is a CG draft; LinkML 1.12 generates
OpenAPI 3.1; MCP 2026-07-28 has no session (explicit handles, re-authorised per call); only
Directus covers workflow; docs now serve agents (`llms.txt`, docs MCP). Docs benchmark: FastAPI,
Django and Hasura each give a running first hour and generated reference.

**Unexpected in stage A.** M3 used 11 helper agents for P2 (S-9, owner raised the cap). The
anchor `#how-long-the-checks-take` that the session brief called undefined resolves (F-DOC-001
refuted). The nightly failures are one slow test past its 120 s timeout in a lane that should skip
slow tests (F-P2-001/002). The session's own pin check could not work (S-5).

## Next

Owner's yes on the stage A summary (S-4), then PR 2 (S-2) with the stage A files only. Stage B is
already running (S-8): P2 done, docs inventory done, M5 on P3, V2 verifying.
