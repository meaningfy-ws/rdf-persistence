# Design: toolkit-critical-review

> Derives from: EPIC `toolkit-critical-review` ([proposal.md](proposal.md)). Decisions: DEC-1 to
> DEC-18 (proposal.md), D-1 to D-13 (below). Attacked once ([evidence/attack.md](evidence/attack.md)). Risks: RISK-1 to RISK-4 (proposal.md), RISK-5 to
> RISK-7 (below).

## Context

This design is over the LARGE size budget on purpose (about 21 KB against 16 KB): the attack's
fixes (D-9, D-12, D-13) carry the detail that makes the passes checkable.

The toolkit at the pinned commit `1431881bb` (DEC-8): 324 Python modules, about 52,000 lines in two
packages. The library `rdf_persistence/` has `api` 7.7k lines, `persistence` 6.4k, `testkit` 5.5k,
`collaboration` 4.5k, `tenancy` 2.6k, `access` 2.0k, `schema` 1.7k, `core` 1.6k, `iris` 1.3k and
six smaller packages, plus the LinkML schemas in `rdf_persistence/model/`. The generator
`rdf_persistence_generation/` has `uml` 7.0k, `extensions` 2.6k, `checks` 2.0k, `generated` 1.1k,
`testkit` 0.7k, plus templates and `model/rp_generation.yaml`. The tests are 698 files, and
`tests/audit/scenario-map.csv` already maps 7,034 tests to the spec requirement or scenario they
prove. `make complexity` (radon) and `make clean-code` (xenon) exist. The docs are an Antora site
in nine sections; `background/soa/` holds the earlier survey of 12 RDF libraries.

MWBv2 is at `../mapping-workbench-v2`, pinned here to `3adb83ce` (2026-12-03). It has a
`frontend/`, which makes it a real yardstick for the React scenario. No `.qea` file is tracked in
this repository; the converter (`rdf_persistence_generation/uml/adapters/qea/`) only reads one,
opening it read-only (`query_only=ON`).

The main checkout has already moved past the pin (`8451b28de` on 2026-12-03, an hour after the
EPIC was pinned), so nothing may read it: Serena and GitNexus must read the worktree (D-13).
MWBv2 tracks an EA model, `docs/mwb2_ea_model_v1.qea` (last changed at `088c5ca7`), which shows
what rows EA itself writes. `openspec validate toolkit-critical-review --strict` passes with
`skip_specs: true` (checked 2026-12-03).

## Goals / Non-Goals

**Goals:**
- Nine pass documents, a requirements catalogue, a target model, a decision paper and a ranked
  backlog of follow-up EPICs, all in `analysis/` (DEC-2), each finding verifiable (DEC-10, DEC-11).
- Every requirement of the 27 living specs and every capability the code shows appears in the
  catalogue with its status (D-4).

**Non-Goals:**
- Anything in the EPIC's No-gos. No PR beyond those of D-11. No follow-up EPIC is opened as an
  OpenSpec change here; the backlog only describes them.

## Decisions

### D-1 Layout of analysis

  One file per pass, plus shared files:

  | File | Written by | Holds |
  |---|---|---|
  | `README.md` | lead, task 1.2 | finding format, severity scale, statuses, ids, index of files |
  | `p0-baseline.md` | member M3 | metrics (D-6) |
  | `handover.md` | lead, at each stage end | the state the next stage's session starts from |
  | `p1-code-library.md`, `p1-code-api-generator.md` | M1, M2 | capabilities and findings, blind |
  | `catalogue-rows-p1a.md`, `catalogue-rows-p1b.md` | M1, M2 | requirement rows from code |
  | `p2-history.md` | M3 (continued) | intent, decisions, dropped scope, drift |
  | `p3-declared.md` | M5 | declared requirements against the catalogue |
  | `docs-inventory.md` | M4 (continued) | every docs page: quadrant, revised date, code it describes |
  | `requirements-catalogue.md` | lead merges (task 3.1), M5 adds statuses | the one catalogue (DEC-12) |
  | `p4-landscape.md` | M4 | products, standards, docs benchmark |
  | `p5-target.md`, `model/target.qea`, `model/target.yaml`, `model/target.md` | lead | target concepts, model, gap list, story walk-throughs |
  | `p6-generate-or-configure.md` | lead | decision paper |
  | `p7-maintainability-tests.md` | M6 | splits, test redundancy, run strategy |
  | `p8-synthesis.md` | lead | ranked findings, backlog, docs restructure |
  | `verification/stage-<A..C>.md` | verifiers V1 to V3 | sample checks (DEC-11) |

### D-2 Finding format

  (DEC-10) One table row or block per finding: `F-<pass>-<nnn>` id
  (`F-P1A-007`), claim (one sentence), evidence (one or more of `path:line` at the pinned commit, a
  metric with the command that produced it, a spec requirement, a dated URL), severity, recommendation,
  MWBv2 cost (`none`, `low`, `medium`, `high`, with one line why), status (`open`, `confirmed`,
  `refuted`, `merged into F-…`). Findings are never deleted; a refuted one stays, marked (RISK-2).
### D-3 Severity scale

  `critical`: blocks the target scenario or risks data loss or a security
  breach. `high`: a design choice that makes a major capability harder, or a large measured cost.
  `medium`: local complexity, duplication, or a gap with a workaround. `low`: a polish item.
  `info`: an observation, no action.
### D-4 The catalogue

  (DEC-12) Columns: id (`FR-<capability>-nn` or `NFR-<ISO 25010 characteristic>-nn`),
  statement, sources (`C` code, `S` spec, `D` doc, `H` history), evidence, status. Status is derived
  from the sources: `built, declared, documented` (C+S+D); `built, declared, undocumented` (C+S);
  `built, documented, unspecified` (C+D); `built only` (C); `declared, unbuilt` (S or D without
  C); `historical only` (H alone: intended once, neither built nor declared now); `contradicts`
  (C and S or D differ; overrides the others). Capability names are those the code
  shows (P1); a spec capability (`rp-*`) is mapped to them in a column, so a P1 grouping that differs
  from the specs is itself a finding.
### D-5 Team

  (DEC-9) Six members and three verifiers, nine agents.

  | Id | Pass | Agent | Reads |
  |---|---|---|---|
  | M1 | P1, library core and its testkit | `general-purpose` | `rdf_persistence/` except `api/`, `rdf_persistence/model/` |
  | M2 | P1, API and generator | `general-purpose` | `rdf_persistence/api/`, `rdf_persistence_generation/` |
  | M3 | P0 (stage A), then P2 (stage B) | `general-purpose` | code, tests, git history, `make complexity` output, the durations table; then the archived changes |
  | M4 | P4 (stage A), then the docs inventory (stage B) | `general-purpose` | `background/soa/`, the web; then `docs/` |
  | M5 | P3 | `general-purpose` | `openspec/specs/`, the catalogue, the P1 documents |
  | M6 | P7 | `general-purpose` | P0, P1 outputs, `tests/`, `scenario-map.csv` |
  | V1 to V3 | sample checks | `general-purpose` | one stage's outputs and their evidence |

  The lead is not counted: nine subagents, within DEC-9. A member's second pass (M3, M4) and every
  fix pass are sent to the same agent with SendMessage, so they spawn nothing; a member that runs
  out of context and must be replaced is the only new spawn, and a tenth spawn needs the owner's
  yes. P2 goes to M3 and the docs inventory to M4, because one agent cannot hold 123 changes, 341
  requirements with 1,266 scenarios, and 93 pages at once.

  P1 is split by package, because one agent cannot hold 52,000 lines: about 28,500 lines for M1 and
  23,500 for M2, which also follows endpoints into the library (RISK-5). M1 and M2 are blind
  (DEC-3): they read no `openspec/`, `docs/`, `README*` or `CHANGELOG`, and no test file. A test is
  used as evidence only by name, through GitNexus or Serena references. Two leaks are accepted and
  stated in the P1 documents: the auto-loaded `AGENTS.md` and `CLAUDE.md`, and docstrings that cite
  `PD-`, `D-` and `rp-` ids.
### D-6 P0 metrics

  Lines per module and package, hand-written against generated (from
  `rp-manifest.json` and the `generated/` folders), cyclomatic complexity (`make complexity`), the
  import graph between packages (GitNexus clusters), modules over 300 lines, churn per module
  (git log since the first commit), test files and tests per tier, and test times from
  `.test_durations` (described in `develop/testing.adoc`) and the latest CI run. No test lane runs (Rabbit-holes).
### D-7 P4 scope

  (Rabbit-holes, RISK-3) The 12 surveyed libraries are re-read, not re-surveyed.
  Added: at most six application platforms (Hasura, PostgREST, Supabase, Directus, TerminusDB, one
  Solid/LDP server) and the standards SHACL (with SHACL-AF), LDP, the SPARQL 1.1 Protocol and Graph
  Store Protocol, Hydra, ODRL, WAC and ACP, PROV-O, Web Annotation, JSON-LD 1.1 framing, LinkML, and
  MCP. Each gets one row of a feature matrix across the target's feature areas (D-8). The docs
  benchmark covers FastAPI, Django and Hasura's docs: the structure, the first-hour path, and how
  reference pages are generated (DEC-15).
### D-8 Target feature areas

  (P5) Fixed so that P1, P4 and P5 line up: modelling (both paths,
  DEC-18), CRUD and queries, transactions and concurrency, validation, identity and tenancy, access
  control, discussions and annotations, workflow and state, events and change feeds, provenance and
  tracing, files, search, API surfaces (REST, MCP, SPARQL, GraphQL, DEC-13), LLM exposure, client
  types and SDK (TypeScript, React), operations (migrations, observability, deploy), developer
  experience and docs.
### D-9 The target model

  (DEC-5, DEC-18, RISK-4) Concept level only: classes, key
  associations, generalisations, and the W3C term each reuses. The owner creates an empty EA
  project at `analysis/model/target.qea` (EA: New Project). The agent writes elements into a working
  copy with a script in `temp/`, never into the package. Each row it inserts fills every column EA
  itself fills: the column lists come from `tests/generator/uml_qea.py` (`EA_COLUMNS`) and from
  rows EA wrote in MWBv2's `.qea` at `088c5ca7`, read only. That includes `ea_guid` in EA's
  `{GUID}` form, the dates, and the package's twin row in `t_object`, plus one diagram per package.
  The converter needs `--package` and a prefixes file, so `model/target_prefixes.yaml` declares
  `schema_base`, `default_prefix`, `version` and every W3C prefix the concepts reuse. **Clean
  read-back** means `rp-uml2linkml --check` reports no problem (or each remaining one is listed and
  accepted in `p5-target.md`), and the diff of `model/target.yaml` shows only the intended
  elements. **Done** means more than that: the owner opens the copy in EA, runs the Project
  Integrity Check without errors, and sees the elements on their diagrams. `model/target.md` holds
  the Mermaid view drawn by the generator's own step (`ToolkitMermaidGenerator`,
  `rdf_persistence_generation/extensions/mermaid.py`), so the LinkML-first path is exercised too.
  The owner revises the copy in EA; it then replaces `target.qea`. A binary `.qea` is committed as
  MWBv2 commits its own.
### D-10 The invented application

  A review and approval tool: authors submit documents,
  reviewers comment in threads and approve or reject, an admin sees the audit trail, and an LLM
  assistant answers "what is pending for me". The lead drafts 5 to 8 user stories in P5; the owner
  confirms them before the walk-through (DEC-17). Each story is walked against the target areas
  (D-8), and each step records `covered`, `partial`, or `missing`, with the finding it raises.
### D-11 Commits and PRs

  One branch, `docs/toolkit-critical-review`. PR 1: the EPIC, the PLAN and
  the rule changes (P-0052, P-0053, P-0032), after the gate and the owner's yes. Then one PR per
  stage (A to D), each after its verification and the owner's yes. The gate per PR is
  `make check-spec-docs` (the OpenSpec spine and the docs checks), run once by the lead in the
  background; not `make check-quality`, whose style, type and architecture checks see no change
  here; no test lane, since no code changes. `make check-docs` does not scan `openspec/changes/`,
  so the no-go on consumer terms is held by the docs-rewrite EPIC's promotion, where it does apply.
### D-12 Pass check

  (DEC-11) The verifier samples ten findings per pass document: every
  `critical`, then `high` up to seven, then at least three at random from `medium` and `low`. V2
  also samples ten catalogue rows and their statuses. For each it re-reads the evidence at the
  pinned commit, in the worktree, and judges whether the evidence supports the claim, not only that
  it exists. It writes `confirmed`, `wrong` (with the correct reading), or `unverifiable`. The pass
  is accepted when at most one is wrong and none is unverifiable. Otherwise the member gets one fix
  pass (SendMessage, D-5): re-check every `critical` and `high` finding and fix the wrong ones. The
  lead then re-checks the fixed items itself and accepts the pass, marking anything still open. The
  `.qea` read-back (D-9) is checked mechanically, not sampled.
### D-13 Everything reads the worktree at the pin

  The lead's session for each stage is started
  in the worktree, so Serena's project is the worktree (`develop/agents.adoc#serena-worktree`).
  GitNexus indexes the worktree under its own repository name (`make reindex` run in the worktree),
  and every brief names that repository. Before each stage the lead checks that the worktree `HEAD`
  of the analysed code is `1431881bb` and that the index reports that commit. If either differs,
  the stage stops until it is fixed.

## Algorithm / approach

**Stages.** Each stage ends with its verification and a summary for the owner.

| Stage | Runs | Parallel | Owner checkpoint |
|---|---|---|---|
| A | P1 (M1, M2), P0 (M3), P4 (M4) | all four | creates the empty `target.qea`; reads four summaries |
| B | the catalogue merge (lead), then P2 (M3), P3 (M5), the docs inventory (M4) | M3, M4, M5 | reads the summaries and the catalogue status counts |
| C | P5 (lead), P7 (M6) in parallel; then P6 (lead); V3 before the owner's P6 decision | M6 beside the lead | confirms the user stories (D-10), revises `target.qea` in EA, decides P6 after V3 |
| D | P8 (lead) | none | approves the backlog and the docs restructure |

P4 runs in stage A because it reads no output of P1; the lead diffs its matrix against the
catalogue in P5.

**Brief per member** (the epic-delivery brief plus this repository's `develop/agents.adoc#tools`,
P-0043). It holds:
- the goal and the pass question;
- the paths to read, and for M1 and M2 the forbidden paths;
- the pinned commit and the absolute worktree path;
- the finding format, severity scale and catalogue format (`analysis/README.md`);
- the output files it owns, and that it writes only those;
- the tools: Serena `s.lsp` read queries, ast-grep, GitNexus read queries, Grep for text; no
  `s.edit`, no re-index, no test lane;
- the report shape: result, evidence, unexpected, open questions, not done; the report also names
  the tool behind each finding and lists the folders it read.

**Worked example of a finding** (the shape only, not a claim):

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P1A-012 | The session service holds three concerns: unit of work, change tracking and event dispatch | `rdf_persistence/persistence/services/session.py:1-2188`, radon rank E for `Session.commit` | high | split per concern, follow-up EPIC | low: public API unchanged | open |

**Worked example of a catalogue row** (D-4; the shape only):

| Id | Statement | Sources | Evidence | rp- spec | Status |
|---|---|---|---|---|---|
| FR-persistence-04 | A caller saves an aggregate and its parts in one transaction, or nothing is saved | C, S | `persistence/services/session.py`, the commit symbol; the matching `rp-aggregate-store` requirement | `rp-aggregate-store` | `built, declared, undocumented` (no doc page) |

**Worked example of a walk-through step** (D-10; the shape only):

| Story | Step | Target area | Today | Finding |
|---|---|---|---|---|
| S3 "a reviewer comments on paragraph 2" | the React app posts a comment anchored to a text range | discussions and annotations | `partial`: threads exist, no anchor to a part of a resource | F-P5-006 (Web Annotation selectors missing) |

**Idempotency.** Every pass reads the pinned commits only, so running it again gives the same
evidence. A member rewrites only its own files; a re-run replaces its file whole. The lead's merge
into the catalogue keys rows by id, so merging twice adds nothing.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Let M1 or M2 read specs, docs or tests "to check" | read code only; P3 checks | DEC-3, the point of the blind pass |
| State a finding without evidence | give `path:line`, a metric with its command, a spec id or a dated URL | DEC-10; unverifiable findings fail D-12 |
| Read whole files into the report | cite lines and symbols | members' context and the reader's time |
| Run a test lane to measure | use the durations table, CI timings and `make complexity` | repository guards; no code changes |
| Design APIs or slots in P5 | stay at concept and requirement level | Rabbit-holes |
| Recommend from a marketing claim | primary source, version, date; else mark unverified | RISK-3 |
| Edit the `.qea` the owner has open, or the original | edit a working copy, read it back with the converter | RISK-4, P-0039 |
| Two members writing one file | one owner per file (D-1); the lead merges | no lost edits |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| The GitNexus index or Serena's project is not the worktree at `1431881bb` | the lead's check before each stage (D-13) | stop the stage; start the session in the worktree, `make reindex` there, check again |
| The worktree branch gains commits (this change's own files) | expected | harmless: the analysed code is unchanged; the check compares the code's last commit (`git log -1 --format=%h -- rdf_persistence rdf_persistence_generation tests`) with the pin |
| A blind member read a forbidden path | its report's list of folders read; the lead greps the report for `openspec/` and `docs/` | the findings of that read are tagged `not blind`, and P3 weighs them so |
| `AGENTS.md` and `CLAUDE.md` enter the members' context automatically | known in advance | accepted: orientation, not specs; stated as a limitation in the P1 documents |
| A member runs out of context | its report is incomplete, or no report arrives | split its scope by package and re-brief once |
| A web source is unreachable or behind a login | M4's report | the claim is marked `unverified` (RISK-3) |
| A verifier finds more than one wrong of ten, or an unverifiable one | `verification/stage-<x>.md` | one fix pass (D-12) |
| A `.qea` write breaks the copy or adds unintended elements | the converter's read-back fails, or the YAML diff shows more | discard the copy; that iteration goes LinkML-first (RISK-4) |
| EA rejects the copy or hides the elements, though the read-back is clean | the owner's Project Integrity Check or view (D-9) | compare the rejected rows with EA-written rows of the same table, fix the script, write again once; if it fails again, go LinkML-first and record the gap as a backlog item |
| A member or verifier would be a tenth spawn | the lead counts spawns (D-5) | ask the owner before spawning |
| The owner cannot revise the `.qea` in stage C | no revision by the time P6 starts | P5 proceeds on `target.yaml`; the EA revision becomes a backlog item |
| MWBv2 moves during P6 | P6 reads only `3adb83ce` | none needed; findings cite that commit |
| The work outgrows LARGE (a pass exceeds its scope) | the lead sees a member asking for more scope or more agents than D-5 | stop and ask the owner: cut scope or re-shape (epic-planning) |
| `make check-spec-docs` fails on a PR | its result | fix the markdown or the spec validation, re-run that check only |

## Risks / Trade-offs

- **RISK-5**: splitting P1 by package hides cross-package capabilities (an API endpoint whose
  behaviour lives in `persistence`). Mitigation: M2 follows each endpoint into the library through
  GitNexus flows and cites the library symbols; the lead's catalogue merge matches rows across the two
  files by symbol.
- **RISK-6**: the catalogue grows too large to read (7,034 mapped tests hint at hundreds of
  requirements). Mitigation: rows are kept at requirement altitude (one row per behaviour a caller
  sees, not per function); P3's summary gives status counts per capability; the full table is
  reference only.
- **RISK-7**: the verifiers share the same model and the same blind spots as the members.
  Accepted: they check evidence, not judgement; judgement is the owner's, at each checkpoint.
- **Trade-off:** the lead does P5, P6 and P8 alone. That keeps the owner's decisions in one
  context, at the cost of the lead's context. The stage boundaries are the reset points (session
  hygiene): each stage after A starts from the hand-over note and the `analysis/` files.

## Open Questions

None blocking. Owner inputs are scheduled as tasks rather than left open: the empty `target.qea`
(task 1.4), the user stories (task 4.1), the EA revision (task 4.4) and the P6 decision (task 4.8).

## Delivery decisions

The owner's session decisions (2026-12-03, R-0007); where they differ from the PLAN, they win.

- **S-1 One session for all stages.** Replaces D-13's fresh session per stage and P-0016. Each
  stage ends with `analysis/handover.md` (state, next task, open questions) and a `/compact`;
  everything the next stage needs is in files.
- **S-2 Skip CI.** After a stage's local `make check-spec-docs` is green and the owner says yes:
  commit, push, open the stage PR into `develop`, merge it at once with
  `gh pr merge <n> --merge --admin`, without waiting for checks. The branch is kept and pushed
  again for the next stage.
- **S-3 Never rebase or merge develop into the worktree** (an exception to P-0002): the analysed
  code stays at `1431881bb`. Stage PRs touch only this change folder.
- **S-4 The owner's yes at every checkpoint the tasks name** (stage summaries, 4.1, 4.4, 4.8, 5.2),
  one question round at a time (R-0014).
- **S-5 The pin check** (lead, stage A start). `1431881bb` is a merge commit with no change of its
  own to the code folders, so `git log -1 --format=%h -- rdf_persistence rdf_persistence_generation
  tests` (D-13, the error matrix) prints its parent `d2e5247d6` and can never print the pin. The
  check used instead: `git diff --quiet 1431881bb HEAD -- rdf_persistence
  rdf_persistence_generation tests` exits 0.
- **S-6 Serena** (lead, stage A start). The session started in the main checkout; the lead
  activated the worktree as Serena project `toolkit-critical-review` and checked one
  `get_symbols_overview` reads it (`develop/agents.adoc#serena-worktree`).
- **S-7 The starting `.qea`** (owner, 2026-12-03; replaces task 1.4's empty EA project). The lead
  takes MWBv2's `docs/mwb2_ea_model_v1.qea` at `088c5ca7` with `git show` (MWBv2's checkout is not
  touched), deletes its packages, elements, connectors, attributes and diagrams below the model
  root, and writes the target concepts into that copy (task 4.3). EA's own tables and settings come
  with it, so fewer rows are written by hand.
- **S-8 Pipeline the passes** (owner, 2026-12-03: "as parallel as possible"). Within the nine
  agents of D-5, a pass starts as soon as its own inputs exist, not at the stage boundary: M3 goes
  from P0 to P2 and M4 from P4 to the docs inventory as soon as each finishes (neither reads P1);
  V1 to V3 verify each document as it arrives, by SendMessage; M5 starts once the catalogue is
  merged. The stage PRs, the owner's checkpoints and the D-12 acceptance per document are kept;
  a fix pass reaches a busy member by SendMessage.
- **S-9 The agent cap is raised** (owner, 2026-12-03). M3 read the 123 archived changes for P2
  with 11 read-only helper agents of its own, past DEC-9's "under ten agents" and D-5's
  owner's-yes for a tenth spawn. The owner accepted P2 as written and raised the cap for this
  EPIC: a member may use read-only helper agents for wide reading. Helpers write nothing but notes
  in the member's `temp/` folder; the member owns its output and its evidence; V1 to V3 verify as
  before.
- **S-10 No GitNexus index for this EPIC** (lead, 2026-12-03; the owner may overrule). The
  worktree's `make reindex` (embeddings) ran 30 minutes and was stopped at the tool's time limit,
  on a machine shared with other sessions' reindexes. All passes that would use it were done
  without it: capabilities rest on a symbol plus a test name (RISK-2's alternative), coupling on
  the static import graph (P0 metric 4). Not restarted: the code is pinned, so flows would confirm
  but not add evidence, at a cost of another long CPU-heavy run. The D-13 index check is
  therefore not met; recorded, not hidden.
- **S-11 User stories confirmed** (owner, 2026-12-03): all eight stories S1 to S8 of
  `p5-target.md`, as drafted (task 4.1).
- **S-12 P8 drafted by a team** (owner, 2026-12-03: "work in parallel with orchestrated
  subagents"; replaces the trade-off "the lead does P8 alone"). Four new members draft into
  `temp/D1` to `temp/D4`: D1 and D2 register and score every finding (one scoring rubric, split by
  pass), D3 drafts the docs restructure, D4 gathers the open owner questions. The lead merges them,
  writes the backlog and `p8-synthesis.md`, and the owner approves it (task 5.2) as before.
- **S-13 P6 decided: option B** (owner, 2026-12-03, task 4.8). Task 4.4, the owner's EA check of
  `target.qea`, is not done yet; recorded and left open, stage C went on with the current
  read-back (the error matrix).
