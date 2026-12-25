# EPIC: One home for every architecture fact, and the rest of the 5.x setup

Parents: none; the owner's ask of 2026-12-23 (`inputs/seeds/owner-seeds.md`, item 3).
Starts after: none for stages 1 and 2; stages 3 and 4 wait for `assurance-retrofit` archived (DEC-4).

## Appetite

`LARGE`

## Why

Architecture facts have no checked home: needs, decisions and components are prose tables that
nothing compares. The repository also lacks the shared checks of the skillery 5.x setup that its
tier enforces.

## Kind

`general`: it moves and records facts and switches checks on.

## Solution outline

The published site stays the read source. Skillery's `architecture/` folder is an Antora module of
the same component, so moving a page there changes its source path and its URL, not where a reader
reads.

| Kind of fact | One home | What checks it |
|---|---|---|
| Consumer needs, as drivers | `drivers.csv` rows, ids mapped from N-1..N-11 | `make check-records` |
| Decisions that outlive a change | ADR page under `architecture/` and its `decisions.csv` row | `make check-records` |
| Decisions of one change | that change's `design.md` | `openspec validate` |
| Components and their dependencies | `components.csv`; `.importlinter` stays hand-written and enforces | `make check-architecture` |
| Required behaviour | `openspec/specs/rp-*`, changed only by deltas and archive | `make check-spec`, `make check-map` |
| Who uses the toolkit for what | `requirements/use-cases.adoc`, an index that points to capabilities | `make check-docs` |
| How it works and why | the explanation pages under `docs/modules/ROOT`, not moved | `:page-checked:`, `make check-docs` |
| Domain and API shape | the LinkML schemas | `make check-generated` |
| Work in flight | `openspec/changes/` | `make check-spec` |

The management rule: one home per kind of fact, cite and never restate; a statement is draft,
planned or present; what an agent derives stays draft until a listed person reads it back.

### What this takes over from the 5.x upgrade guide

State checked 2026-12-23: the `skillery-5-1-0` upgrade is one local commit (`c75a71e3e`, the roadmap
page only), with no branch on the remote and no pull request.

| Upgrade guide item | Here |
|---|---|
| 4.x step 7, roadmap page | Out: the `skillery-5-1-0` work ships it |
| Tier file | `assurance-retrofit` declares it; this change switches `check-profile` on |
| 4.x steps 1 to 3: scaffold dry run, records, `Makefile`, lint group | In |
| 4.x steps 4 and 5: strict mypy, coverage floor, reasons on silenced errors | In |
| 4.x step 6: use case files | Out; `## Kind` on open changes is in |
| 4.x step 8, domain model | Nothing to move: the library has no `architecture/model/` |
| 4.x step 9, pins | `QUALITY_VERSION = v5.1.0`; OpenSpec stays 2.4.1, not the guide's 1.4.1 |
| 4.x step 10, gates and the CI job `artefacts` | In |
| Optional: fit check | In, as the tier asks |
| Other optional elements | Out |

Strict mypy and the shared Semgrep rules are here because `strict = True` is a floor of every tier
and Semgrep is enforced at Critical. Run 2026-12-24: strict mypy reports 142 errors in 52 files.
Semgrep's gating rules report 123 findings on 38 lines of the two packages (114 SPARQL built from
strings, 8 exceptions outside their module, 1 model off the strict base) and 1,519 in 230 test
files (1,004 SPARQL, 277 `model_copy` updates, 141 tests without an assert, 97 others).

### Success measure

The acceptance source is the upgrade guide's "Am I done?" table at skillery `v5.1.0`.

| Inputs | Baseline | Not to be reached by |
|---|---|---|
| `make check-all` with the Critical lists; `make check-setup`; the CI job `artefacts`; `make build-docs`; a deliberately wrong record row | No records; no shared checks | More than three overrides, or a check that passes by seeing nothing |

Met when `check-all`, `build-docs` and `artefacts` are green, `check-setup` prints nothing and the
wrong row fails.

### Demo

Edit a present decision row: `make check-records` asks for a new reading of the page.

## Key decisions

The owner answered the shaping round of 2026-12-23 with "Accept all seven".

- **DEC-1** This work is a change of its own, delivered after `assurance-retrofit`; DEC-4 as changed
  on 2026-12-24 lets stages 1 and 2 go first.
- **DEC-2** Records sit beside the Antora site: the overview, the ADRs and the record tables move to
  the `architecture/` module; explanation pages and `rp-*` specs stay; no use case files are written
  for behaviour the specs hold. Not: a full move to use cases, which rewrites 494 requirements for
  no new check; a table of homes with records off, which leaves decisions unchecked.
- **DEC-3** The owner alone reads records back (`architecture/readers.txt`), and the record set stays
  small: drivers, stakeholders, decisions, components, a few risks.

- **DEC-4** Owner, 2026-12-23: "after assurance-retrofit, plan and deliver the second epic too".
  This change is planned and delivered once `assurance-retrofit` is finished, led by the rp-lead
  bot; no further word is needed to start it.
  Changed by the owner, 2026-12-24: "Then implement ASAP". Stages 1 and 2 start before
  `assurance-retrofit` is archived; stages 3 and 4 still wait for that archive.
- **DEC-5** Owner, 2026-12-23: "prioritise this upgrade (along with the followup epic also for the
  upgrade) over other epics and the delivery and implementation". It comes directly after
  `assurance-retrofit` in the roadmap.
- **DEC-6** Lead decision by recommendation, 2026-12-24, not an owner answer; the owner may
  overturn it: the Semgrep rules gate the two packages; on the tests they report only. Because: the shaped triage counted the packages, and the test findings are
  twelve times that and mostly the rules meeting test fixtures. So: fixing the test findings is not
  part of this change.
- **DEC-7** Owner, 2026-12-24: "Yes: mark as assumed, merge at 8.7 or more". The stakeholder that
  owns each need N-1 to N-11 and the reader's name are assumed in the PLAN (`design.md` D-14) until
  the owner confirms them in stage 4. This PLAN passes the clarity gate at 8.7/10 or more.

## Rabbit-holes

- Turning every architecture paragraph into a record; only tables a check reads become records.
- Rewriting the 33 use cases or the specs into the use case form.
- Measured 2026-12-24 on a scratch copy, so no rabbit-hole: ls-lint and `check-features` find
  nothing; checkmake finds 7 target-specific variable lines; `check-specs` passes with no use case
  table; the record scripts pass on the scaffold's draft rows.
- `docs/tools/check_docs.py` reads the `ROOT` module only: pages moved without teaching it the new
  module would go unchecked.
- A change to a planned or present record needs `make page-read` by the owner: an unattended lead
  stops before that merge.

### Risks

| Id | Risk | Likelihood, harm | Answer |
|---|---|---|---|
| RISK-1 | Moving the overview and ADR pages breaks published links, the consumer's among them | high, low | Accept, with every link in this repository fixed and `check-docs` green |
| RISK-2 | Reading records becomes a rubber stamp or blocks delivery | medium, medium | Mitigate: DEC-3 |
| RISK-3 | A newer skillery changes the checks during delivery | medium, medium | Mitigate: pin `QUALITY_VERSION` |

## No-gos

- No strict type check of the tests, no clearing of the `ANN401` findings.
- No import contracts generated from records.
- No port becomes an ABC, and no public interface breaks.
- No mutation in `check-all` or CI.
- No change to the consumer repository, no release.

---

## What Changes

- An `architecture/` module with the overview, the ADRs and the record tables.
- The shared checks, `check-profile` among them, and the CI job `artefacts`.
- Strict mypy, Semgrep triage, pins and `AGENTS.md`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: the gates of the tier and the record checks.

## Impact

- Code: type arguments across both packages.
- Docs and tooling: `docs/`, the new `architecture/`, the Antora playbooks, `Makefile`, CI.

## Candidate skillery-feedback requests

Recorded here, not filed.

1. `check_port_contracts.py` sees only `<Thing>ABC` classes, so a `Protocol`-ported library passes
   with no port checked.
2. `check_contracts.py` expects a `layers` contract exhaustive over the root package; a themed layout
   fails it. Here it prints 53 findings: 1 of that kind and 52 `ignore_imports` lines without a
   decision comment (run 2026-12-23).
3. `project-setup`'s archetype table names no record check among a library's gates, while the tier
   registry and the upgrade guide require records from Standard.
4. The upgrade guide at tag `v5.1.0` pins `QUALITY_VERSION v5.0.0` and `OPENSPEC_VERSION 1.4.1`; a
   project on OpenSpec 2.4.1 would downgrade by following it.

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 the checked home | #1234 | as shaped | none |
| 2 the strict floors | #1237 | as shaped | none |
| 3 the gate | #1263 | as shaped | the pins are skillery 5.3.0 and OpenSpec 2.4.2 (D-33); the development style is recorded too (D-34) |
| 4 the reading | #1265 | all 58 rows are present | four needs are narrowed to what exists (D-48); the roadmap lead ran the recording on the owner's word, a departure from DEC-3 (D-50) |
| acceptance | #1266 | accepted by the owner with two exceptions (D-55) | `make check-setup` prints 9 lines since skillery 5.4.0 came out; `check-specs` and `check-models` pass with nothing to compare (D-54) |

Not closed here: the findings under the floor (#1235) and the move to skillery 5.4.0. Each D-n is in
`evidence/decisions-log.md`.
