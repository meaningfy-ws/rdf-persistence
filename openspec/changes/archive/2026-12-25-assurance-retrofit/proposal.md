# EPIC: Assurance for access and data integrity

Parents: N-2, N-3, N-8 (`docs/modules/ROOT/pages/architecture/index.adoc`, Consumer needs).
Starts after: none.

## Appetite

`LARGE`

## Why

The expensive failures of this library are a wrong access decision, a tenant leak and a lost write,
and nothing states those rules as contracts or mutates the access and persistence services that
keep them. The repository also declares no assurance tier.

## Kind

`development`

## Solution outline

The tier is declared, the four facts that must stay true are named, and each is proven by tests
that fail when it is broken.

| Id | Invariant | Source capability |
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

The architecture records and the rest of the skillery 5.x adoption are
`architecture-records-adoption`, which starts after this change is archived.

### Success measure

| Inputs | Baseline | Not to be reached by |
|---|---|---|
| A break of each invariant; mutmut over the three service layers | No `icontract`; of those layers mutmut mutates `tenant_move.py` only | Weakening tests, or excluding mutants without a written reason |

Met when a named test fails for each broken invariant and each survivor is killed or listed as
equivalent.

### Demo

Remove the denial-wins rule on a scratch branch: a contract and a test fail, naming INV-2.

## Key decisions

The owner accepted the seed report's recommendations (DEC-1 to DEC-5) and, on 2026-12-23, answered
the shaping round with "Accept all seven" (DEC-6 to DEC-10).

- **DEC-1** Tier Critical, with `contracts` advisory by a recorded override until the contract work of
  this EPIC lands. Because: the library holds access control, tenancy and transactions. Not:
  Standard, which is a lowering against the tier questions.
- **DEC-2** Ports stay `typing.Protocol`, with no breaking public interface. Not: ABCs with
  `icontract.DBC`, which would break consumers who implement a port by its shape.
- **DEC-3** `icontract` is a runtime dependency only for service methods that carry a named invariant:
  transaction, access decision, tenant move.
- **DEC-4** Port promises are written into the conformance suites, `INV-` ids sit on the proving
  tests, and Hypothesis gets a `tester` profile.
- **DEC-5** mutmut is widened, fermut is tried beside it, and mutation stays out of `check-all` and CI.
- **DEC-6** Two EPICs: this one for assurance, `architecture-records-adoption` after it.
- **DEC-7** Contracts stay on in production (`enabled=True`), on the named methods only. Because: a
  broken invariant there is a data leak or a lost write.
- **DEC-8** fermut replaces mutmut only if, on one trial change, it finds the same survivors on the
  changed lines and handles the themed layout; otherwise mutmut stays alone.
- **DEC-9** INV-1 to INV-4 are the facts that must stay true; no other is added until these are proven.
- **DEC-10** The port contract check is set off by a second recorded override, and a local test proves
  that each fake and adapter runs its suite. Because: the check looks for `<Thing>ABC` classes, finds
  none beside 27 `Protocol` classes and exits 0 (run 2026-12-23).

- **DEC-16** Owner, 2026-12-23: "prioritise this upgrade (along with the followup epic also for
  the upgrade) over other epics and the delivery and implementation". This change comes first in
  the roadmap, `architecture-records-adoption` directly after it.

## Rabbit-holes

- Chasing every mutmut survivor of the wider selection: triage by invariant first.
- `second-store`, `listing-query-cost` and `themes-follow-features` touch the same service folders.
  Both sides may run; the second to land rebases.
- The tier file is declared here; `make check-profile` is switched on by
  `architecture-records-adoption`, once the checks the tier enforces exist.

### Risks

| Id | Risk | Likelihood, harm | Answer |
|---|---|---|---|
| RISK-1 | A contract raises a new exception type at a caller, in production too (DEC-7) | medium, medium | Mitigate: contracts state only what a correct implementation already guarantees |
| RISK-2 | The wider mutation run is too slow or noisy to be used | medium, low | Mitigate: per-layer runs |

## No-gos

- No port becomes an ABC, and no public interface breaks.
- No `deal`, CrossHair or formal reasoning.
- No port check that passes because it sees nothing.
- No mutation in `check-all` or CI.
- No architecture records, shared checks, strict mypy or Semgrep work: the second change holds them.
- No change to the consumer repository, no release.

---

## What Changes

- A tier file, `quality-profile.toml`, with its overrides.
- `icontract` in the runtime dependencies, and contracts on the named service methods.
- Rows and `INV-` ids in the conformance suites and their tests; a `tester` profile.
- A wider mutation selection; a fermut trial.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: the mutation selection and the `tester` profile.
- `rp-testkit`: the conformance suites gain rows.

## Impact

- Code: the `services/` of `access`, `persistence` and `tenancy`; `rdf_persistence/testkit/`.
- Dependency: `icontract` at run time.
- Tooling: `setup.cfg`, `Makefile`, `tests/conftest.py`.

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 tier and the commit invariant | #1224 | as shaped | none |
| 2 the access invariants | #1227 | as shaped | the contracts sit in three new modules, for the size guard (D-4) |
| 3 the restore invariant | #1230 | as shaped | none |
| 4 ports and the test profile | #1236 | as shaped | new cases in the store and file-store suites only: the PLAN found the other promises already covered or not askable of every implementation (`design.md`) |
| 5 mutation | #1239 | as shaped; `mutmut` stays alone | `fermut` not chosen (D-16); the full mutation run was not repeated on the final head (D-17) |
| docs | #1254 | the changelog, the upgrade note and two pages | none |

Not closed here, each for a change of its own: the assurance check that fails with 19 lines (D-23) and
the `vet_root` defect (D-19). The known limit RISK-5 of the PLAN stays. Each D-n is in
`evidence/decisions-log.md`.
