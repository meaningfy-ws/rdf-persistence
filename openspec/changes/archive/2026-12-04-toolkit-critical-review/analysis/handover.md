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

PR 2: #754, merged 2026-12-03 (owner's yes; F-P1B-005 kept `high` by the owner).

## Stage B and C (running together, S-8)

- M3 P2 done (19 findings, 27 historical rows, 21 drift rows), accepted by the owner with S-9.
  Nightly failures explained: F-P2-001/002. Open for the owner (P8): 422 vs 400 on a bad prefix
  body and exact vs contains catalogue lookup (F-P2-018); DEC-37's typed query fields, drop or
  keep (M3 recommends recording the drop unless P5 needs typed queries).
- M4 docs inventory done (above). M5 on P3 (has P2's rows). V2 verifying docs inventory, then P2.
- M6 P7 done (21 findings): little real redundancy (614 of 1,060 scenarios have one test); the
  cost is set-up, 66 unit files building a fresh `ToyService` per test hold 68 % of unit time
  (F-P7-001); recommended S1 shared service fixture, est. 30 to 53 % off unit serial time; then
  S2 sharding; `.test_durations` stale (1,438 of 5,180 unit functions missing, F-P7-008); CI time
  is worker-bound (generator lane 1:46 locally on 17 workers vs 27 min on CI, F-P7-011). Seven
  open questions in the file, to P8. V3 spawned (9 of 9) and verifying P7.
- Lead: user stories drafted in `p5-target.md` (await the owner); MWBv2 notes in
  `temp/lead-p6-notes.md` (front end ~47k hand-written lines vs ~9k backend).

- V2: docs inventory accepted (1 wrong: F-DOC-006 count, fixed by M4 with the audience counts and
  a new F-DOC-016); P2 accepted (1 wrong: F-P2-018/D20, fixed by M3 with F-P2-004/005/012).
- V3: P7 NOT accepted (3 wrong: F-P7-001 68 % is all test time in those files, not build cost,
  builds ≤ 40 %; F-P7-008 211 files not 126; F-P7-011 test counts changed too; S1 "30 to 53 %"
  unsupported, about 20 to 40 %). Fix pass sent to M6; the lead re-checks the four items after.
- M5 P3 done: 341/341 requirements in the catalogue (25 `rp-*` specs + `soa-review`; "27 specs"
  counted README); 277 rows: 222 built-declared-documented, 12 built-declared-undocumented, 3
  built-documented-unspecified, 8 built only, 3 declared-unbuilt, 26 historical only, 3
  contradicts (all tooling or docs: the `rp-developer-checks` hook not shipped; `AGENTS.md` layer
  direction vs spec and import contract, #630; nightly runs slow tests though `testing.adoc` says
  not). 179/187 P1 rows confirmed as declared; NFR-flexibility-02 and FR-listing-05 refuted in
  part. No requirement says who may create a tenant (F-P3-005). Open, to P8: tenant-creation
  policy in `rp-access`, closed by default (M5 recommends); a status for requirements met by a
  document or manual step (M5: keep `declared, unbuilt` with a note); keep `soa-review` in the
  living specs or not.
- S-10: no GitNexus index for this EPIC; S-11: stories confirmed.

- V2: P3 NOT accepted (F-P3-011 docs judged from headings; F-P3-015 "nothing proves" vs a map
  gap); catalogue rows accepted (FR-tenancy-92 a no-go read as intent). Fix pass sent to M5,
  including the no-go pattern over all P2-origin rows, NFR-flexibility-02, FR-persistence-91.
- P7 accepted after M6's fix pass; the lead re-checked F-P7-001/008/011, S1, OQ 7.
- Lead stage C: 4.1, 4.3, 4.5, 4.6 done. Model: `model/target_concepts.yaml` (52 concepts, 6
  packages) → `temp/qea/write_target.py` (rows copied from EA-written MWBv2 rows) →
  `model/target.qea` → `rp-uml2linkml --check` (3 accepted lines) → `model/target*.yaml` (42
  classes + 10 reused toolkit classes; 36 slots = 51 associations − 15 from toolkit classes) →
  `model/target.md` (6 Mermaid diagrams, `temp/qea/draw_mermaid.py`, run with
  `uv run --no-sync --with linkml==1.12.1`, since the worktree has no `generate` extra and no
  `uv sync` was run). P5: 12 findings (3 critical: F-P5-001 no routes for half the
  collaboration, F-P5-002 only REST, F-P5-005 enforcement at the REST gate). P6: options A, B
  (recommended: generate contracts, configure behaviour in W3C forms), C; 4 findings.
  V3 verifying P5, then P6.

## Stage B summary (for the owner, task 3.6)

Verification (`verification/stage-B.md`, V2): docs inventory accepted (9/10, the wrong count fixed);
P2 accepted (9/10, F-P2-018 fixed); P3 not accepted at first (8/10), accepted after M5's fix pass
and the lead's re-check (six rows moved to documented by page-body Grep; F-P3-015 restated as a
map gap; 12 P2 rows marked "(no-go)"); ten catalogue rows accepted (9/10, FR-tenancy-92 fixed).

**Catalogue (277 rows, 341/341 spec requirements).** 228 built, declared, documented; 6 built,
declared, undocumented; 3 built, documented, unspecified; 8 built only; 2 declared, unbuilt; 27
historical only (12 of them no-gos, never intended); 3 contradicts, all tooling or docs (the
`rp-developer-checks` hook not shipped; `AGENTS.md` layer direction against the spec, the import
contract and the architecture pages, #630; the nightly runs slow tests though `testing.adoc` says
not). Per-capability counts: `p3-declared.md` § Status counts per capability. Reading: what is
built is declared and documented to an unusual degree; the gaps are not between code and spec but
between the toolkit and the target (P5).

**P2 history (M3, 19 findings, 123 changes).** The nightly fails on one slow test past 120 s in a
lane that should skip slow tests (F-P2-001/002); the PR gate grew from ~3 to 16.8 min in a week
(F-P2-003); DEC-21 reversed without a record, docs still state it (F-P2-004); decision ids reused
across changes, the code cites bare ids (F-P2-006); at least eleven reversals unnamed (F-P2-007);
admin merges and skipped generator lanes routine (F-P2-008); archived changes carry unticked or
wrongly ticked tasks (F-P2-009).

**P3 declared (M5, 15 findings).** 179 of 187 code rows confirmed as declared; the catalogue is
not injectable though a requirement implied it could be replaced (F-P3-003); no requirement says
who may create a tenant (F-P3-005); 16 requirements have no scenario-map row (F-P3-015).

**Docs inventory (M4, 16 findings, 89 pages).** 42 explanation (32 background study), 17 mixed,
16 how-to, 8 reference, 2 tutorial; the first page an adopter reads installs `v0.7.0` against
`0.27.0` (F-DOC-003); the first hour ends with no API, client or React (F-DOC-004/005);
`:page-revised:` no longer means reviewed (F-DOC-008); the anchor the session brief called broken
resolves (F-DOC-001 refuted).

PR 3: #755, merged 2026-12-03 (owner's yes).

## Stage C summary (for the owner, task 4.9)

Verification (`verification/stage-C.md`, V3): P7 not accepted at first (3 wrong), accepted after
M6's fix pass and the lead's re-check; P5 accepted 10/10; P6 accepted 9/10 (front-end count
corrected to 43,888 lines). Owner decisions: stories S1 to S8 confirmed (S-11); P6 **option B**
(4.8, 2026-12-03); 4.4 the EA check not done yet, recorded and left open, stage C went on with
the current read-back.

**Target model (lead, 4.1, 4.3).** 52 concepts in 6 packages over all 17 D-8 areas, written into
`model/target.qea` from EA-written MWBv2 rows and read back by `rp-uml2linkml --check`: 42
generated classes, 10 reused toolkit classes, 36 slots, 6 Mermaid diagrams; three
`drawn-toolkit-parent` lines kept on purpose.

**P5 target and walk-through (lead, 12 findings).** Critical: half the library's collaboration
has no REST route (comments, assignments, files, dump and restore, F-P5-001); only REST exists, no
MCP, SPARQL or GraphQL (F-P5-002); enforcement sits in the REST gate, not the core, so every new
surface must re-implement it (F-P5-005). High: the generated TS is types only, no client
(F-P5-003); no form or view schema (F-P5-004); no acting-for service agent (F-P5-006); any
token holder can create a tenant (F-P5-009).

**P6 generate or configure (lead, 4 findings).** The toolkit is already an unplanned hybrid; the
generation boundary sits where MWBv2 writes least (~44k front-end lines against ~9k back end).
Decided: B, generate contracts, configure behaviour in W3C forms.

**P7 maintainability and tests (M6, 21 findings).** Little real redundancy (614 of 1,060
scenarios have one test); unit time is dominated by files that build a fresh `ToyService` per
test (F-P7-001, builds at most 40 %); a shared service fixture (S1) est. 20 to 40 % off unit
serial time, then sharding; `.test_durations` stale in 211 files (F-P7-008); CI time is
worker-bound (F-P7-011).

PR 4: #756, merged 2026-12-03 (owner's yes).

## Stage D summary (task 5.3)

Drafting team (S-12): D1 and D2 scored all 183 findings on one rubric, D3 drafted the docs
restructure, D4 gathered 26 open questions; the lead merged them into `p8-synthesis.md`
(`temp/p8_register.py`, `temp/p8_assemble.py`) and added Q-27. V4 verified it: accepted, 0 wrong of
10 sampled; its 20 fixes to placement, overlaps with in-flight changes and labels applied. One
stale figure in `p3-declared.md` F-P3-001 corrected (222 → 228, lead light chore).

Owner (2026-12-04, task 5.2): the backlog of 17 EPICs approved as ordered (B1, B2, B15 first, in
parallel); the docs restructure accepted as a bundle; Q-01 to Q-27 carried as todos in `tasks.md`
§ Open issues. `proposal.md` reconciled (§ Reconciliation). Next: PR 5, then archive (5.4).

## Next (state at the compaction, 2026-12-03)

Done: tasks 1.2 to 4.3, 4.5, 4.6 ticked; PRs #754 (stage A) and #755 (stage B) merged; the branch
is kept. All nine agents spawned (cap raised by S-9). Uncommitted (stage C, for PR 4):
`p5-target.md`, `p6-generate-or-configure.md`, `p7-maintainability-tests.md`,
`verification/stage-C.md`, `model/` (target.qea populated, target_concepts.yaml,
target_prefixes.yaml, target*.yaml, target.uml-report.txt, target.md), tasks.md, handover.md.

V3 done (4.7 ticked): P7 accepted after fix; P5 accepted 10/10 (read-back reworded: `--check`
exits 1 on three lines kept on purpose); P6 accepted 9/10 evidence claims (front end corrected to
43,888 lines in `frontend/src`, "~44k of ~53k", in P5 and P6). No agent is running now.

Update 2026-12-03, after the compaction: 4.8 decided (B) and ticked; 4.4 recorded as not done
and left open (owner item, also a backlog line in P8). Stage C summary above; PR 4 follows the
owner's yes.

Owner item still open:
- 4.4: open `analysis/model/target.qea` in EA, run Project Integrity Check, check the six package
  diagrams, revise. Then re-read it with `uv run --no-sync rp-uml2linkml <qea> --package Target
  --prefixes analysis/model/target_prefixes.yaml --check`, regenerate `target*.yaml` with `--out
  temp/qea/out --root-name target` and copy into `model/`, redraw `target.md` with
  `uv run --no-sync --with linkml==1.12.1 python temp/qea/draw_mermaid.py`. If no revision comes
  before 4.8, record it and go on (error matrix).

Then: 4.9 (stage C summary in this file, `make check-spec-docs` in the background, the owner's
yes, commit including the `.qea`, PR 4, `gh pr merge <n> --merge --admin`, keep the branch).
Stage D: 5.1 `p8-synthesis.md` (findings ranked by value, cost, risk; backlog of follow-up EPICs
with size, why, findings answered, MWBv2 cost, order; Diátaxis docs restructure from
`docs-inventory.md` and P4's benchmark), 5.2 owner approves the backlog, 5.3 reconcile
`proposal.md` (P-0004) and a todo per open issue in `tasks.md` (R-0012), PR 5, 5.4 archive with
`spec-stewardship` (`skip_specs`). Open owner questions for P8 are listed per pass above. Lead: concept list, `.qea` write (4.3), walk-throughs
(4.5), P6 (4.6); M5 finishes P3; V2 over P2, P3, ten catalogue rows; V3 over P5, P6.
