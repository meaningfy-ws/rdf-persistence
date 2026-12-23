# EPIC: Assurance for data integrity, and one home for every architecture fact

Parents: N-2, N-3, N-8 (`docs/modules/ROOT/pages/architecture/index.adoc`, Consumer needs).
Starts after: none.

## Appetite

`VERY LARGE` as one EPIC, in stages. Recommended instead: two `LARGE` EPICs, split along the two
parts below (open question Q1 in `inputs/qa.md`).

## Why

The expensive failures of this library are a wrong access decision, a tenant leak and a lost write,
and nothing states those rules as contracts or mutates the access and persistence services that
keep them. The repository also declares no assurance tier, and its architecture facts have no
checked home.

## Kind

Part A is `development`. Part B is `general`: it moves and records facts and switches checks on.
One kind per shape is a further reason to split.

## Solution outline

**Part A, assurance for access and data integrity.** The tier is declared, the invariants that must
stay true are named, and each is proven by tests that fail when it is broken.

| Id | Draft invariant | Source capability |
|---|---|---|
| INV-1 | A commit of several aggregates of one tenant applies every change or none; a stale version refuses it | `rp-aggregate-store` |
| INV-2 | Denial wins, and what is not permitted is denied | `rp-access` |
| INV-3 | A service agent is allowed an action only when its user is and the policy lists it for the agent | `rp-access` |
| INV-4 | A tenant restored under a new id has every quad in a graph minted for that tenant, and a failed restore leaves no tenant | `rp-tenancy` |

Holding and breaking, for example: a commit of two replaces with one stale writes nothing (breaking:
it writes the other); a Permission with a Prohibition on the same aggregate refuses (breaking: it
allows).

- `icontract` pre- and postconditions on the few service methods that decide these.
- Each port's error and postcondition rows written into the six conformance suites of `testkit`, and
  a test that every fake and shipped adapter runs its suite.
- `INV-` ids on the proving tests, and a `tester` Hypothesis profile.
- `make mutation` widened to the access, persistence and tenancy services, survivors triaged.
- fermut on changed lines tried beside mutmut, then one is chosen.

**Part B, architecture as docs, and the rest of the 5.1 adoption.**

The published site stays the read source. Skillery's `architecture/` folder is an Antora module of
the same component, so moving a page there changes its source path and its URL, not where a reader
reads. What moves, and where each kind of fact lives afterwards:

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
| Tier file | Part A declares it; part B switches `check-profile` on once the enforced checks exist |
| 4.x steps 1 to 3: scaffold dry run, records, `Makefile`, lint group | Part B |
| 4.x steps 4 and 5: strict mypy, coverage floor, reasons on silenced errors | Part B |
| 4.x step 6: use case files | Out; `## Kind` on open changes is in part B |
| 4.x step 8, domain model | Nothing to move: the library has no `architecture/model/` |
| 4.x step 9, pins | Part B: `QUALITY_VERSION = v5.1.0`; OpenSpec stays 2.4.1, not the guide's 1.4.1 |
| 4.x step 10, gates and the CI job `artefacts` | Part B |
| Optional: port contract check, fit check, mutation on changed lines | As the tier, DEC-5 and DEC-6 say |
| Other optional elements | Out |

### Strict mypy and Semgrep

Out of part A, in part B. They prove nothing about the invariants, so they do not belong with them.
They cannot be dropped either: `strict = True` is a floor of every tier, the shared Semgrep rules are
enforced at Critical, and the upgrade work that was to carry them no longer does. Strict mypy
reports 142 errors in 52 of 530 files (re-run 2026-12-23). The Semgrep findings (125 under gating
rules in the seed, not re-checked) are triaged before the check is switched on.

### Success measure

| Part | Inputs | Baseline | Not to be reached by |
|---|---|---|---|
| A | A break of each invariant; mutmut over the three service layers | No `icontract`; of those layers mutmut mutates `tenant_move.py` only | Weakening tests, or excluding mutants without a written reason |
| B | `make check-all` with the Critical lists; a deliberately wrong record row | No tier file, no records | More than three overrides, or a check that passes by seeing nothing |

A is met when a named test fails for each broken invariant and each survivor is killed or listed as
equivalent. B is met when the gate is green and the wrong row fails it.

### Demo

- A: remove the denial-wins rule on a scratch branch; a contract and a test fail, naming INV-2.
- B: edit a present decision row; `make check-records` asks for a new reading of the page.

## Key decisions

- **DEC-1** (owner) Tier Critical, with `contracts` advisory by a recorded override until the contract
  work lands. Because: the library holds access control, tenancy and transactions. Not: Standard,
  which is a lowering against the tier questions.
- **DEC-2** (owner) Ports stay `typing.Protocol`, with no breaking public interface. Not: ABCs with
  `icontract.DBC`, which would break consumers who implement a port by its shape.
- **DEC-3** (owner) `icontract` may be a runtime dependency, only for service methods that carry a
  named invariant: transaction, access decision, tenant move.
- **DEC-4** (owner) Port promises are written into the conformance suites, `INV-` ids sit on the
  proving tests, and Hypothesis gets a `tester` profile.
- **DEC-5** (owner) mutmut is widened, fermut is tried beside it, and mutation stays out of
  `check-all` and CI.
- **DEC-6** (proposed) The port contract check is set off by a second recorded override, and a local
  test proves that each fake and adapter runs its suite. Because: the check looks for `<Thing>ABC`
  classes, finds none beside 27 `Protocol` classes and exits 0 (re-run 2026-12-23).
- **DEC-7** (proposed) Behaviour stays in the `rp-*` specs; use case files are not written for it.
  Because: 30 specs with 494 requirements already hold it, and a second wording would drift.

## Rabbit-holes

- Rewriting the 33 use cases or the specs into the use case form.
- Turning every architecture paragraph into a record; only tables a check reads become records.
- Chasing every mutmut survivor of the wider selection: triage by invariant first.
- `second-store`, `listing-query-cost` and `themes-follow-features` touch the same service folders.
  Both sides may run; the second to land rebases.
- A change to a planned or present record needs `make page-read` by a listed person. An unattended
  lead stops before that merge.
- `check-features`, `check-integrity`, ls-lint and checkmake have never run here: their findings are
  unmeasured. The PLAN of part B measures them first.
- Assumed, to be proven first by the PLAN of part B: `check-specs` passes with no use case table, and
  the record scripts work with the module layout above.

### Risks

| Id | Risk | Likelihood, harm | Answer |
|---|---|---|---|
| RISK-1 | A contract raises a new exception type at a caller | medium, medium | Mitigate: contracts only where a breach is already a bug; settle the production switch (Q3) |
| RISK-2 | The wider mutation run is too slow or noisy to be used | medium, low | Mitigate: per-layer runs; cut to the invariant methods |
| RISK-3 | Moving the overview and ADR pages breaks published links, the consumer's among them | high, low | Accept, with every link in this repository fixed and `check-docs` green |
| RISK-4 | Reading records becomes a rubber stamp or blocks delivery | medium, medium | Mitigate: keep the record set small |
| RISK-5 | A newer skillery changes the checks during delivery | medium, medium | Mitigate: pin `QUALITY_VERSION` |

## No-gos

- No port becomes an ABC, and no public interface breaks.
- No strict type check of the tests, no clearing of the `ANN401` findings.
- No import contracts generated from records.
- No `deal`, CrossHair or formal reasoning.
- No port check that passes because it sees nothing.
- No mutation in `check-all` or CI.
- No change to the consumer repository, no release.

---

## What Changes

- Part A: a tier file; `icontract` in the runtime dependencies; contracts on the named service
  methods; rows and ids in the conformance suites; a `tester` profile; a wider mutation selection; a
  fermut trial.
- Part B: an `architecture/` module with the overview, the ADRs and the record tables; the shared
  checks and the CI job `artefacts`; strict mypy; Semgrep triage; pins and `AGENTS.md`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: the mutation selection, the gates of the tier, the record checks.
- `rp-testkit`: the conformance suites gain rows.

## Impact

- Code: the `services/` of `access`, `persistence` and `tenancy`; `rdf_persistence/testkit/`; type
  arguments across both packages.
- Dependency: `icontract` at run time.
- Docs and tooling: `docs/`, the new `architecture/`, the Antora playbooks, `Makefile`, CI.

## Candidate skillery-feedback requests

Recorded here, not filed.

1. `check_port_contracts.py` sees only `<Thing>ABC` classes, so a `Protocol`-ported library passes
   with no port checked.
2. `check_contracts.py` expects a `layers` contract exhaustive over the root package; a themed layout
   fails it. Here it prints 53 findings: 1 of that kind and 52 `ignore_imports` lines without a
   decision comment (re-run 2026-12-23; the seed said 10).
3. `project-setup`'s archetype table names no record check among a library's gates, while the tier
   registry and the upgrade guide require records from Standard.
4. The upgrade guide at tag `v5.1.0` pins `QUALITY_VERSION v5.0.0` and `OPENSPEC_VERSION 1.4.1`; a
   project on OpenSpec 2.4.1 would downgrade by following it.
