# Retrofit analysis: rdf-persistence against skillery 5.1

Date: 2026-12-23. Repository read at `origin/develop` = `f6a84eba3`. Read-only: no gates or tests were run.

**Path shorthands.** Unprefixed paths are in the repository. `SK:` is the installed plugin cache `~/.claude/plugins/cache/meaningfy-skillery/`, with `SKB:` for `SK:meaningfy-building/5.1.0/skills/`. `SKR:` is the skillery checkout `~/work/workspace-charm/agent-skills/`.

## 0. The answer in brief

- The repository is already strong on the substance: layered and enforced by about 80 import contracts, large test suite, Hypothesis, shared conformance suites for its ports, on-demand mutation testing. The distance to skillery 5.1 is mostly **declared process** (tier, shared checks, records) and two real engineering gaps: **contracts** and **type strictness**.
- **Mutation tool:** skillery names **fermut** (`FERMUT_VERSION 0.10.0`, `SKB:project-setup/assets/templates/root/Makefile.tmpl`), not mutmut. The repository already runs **mutmut 3.8.1** (`make mutation`). "futmut" is probably fermut.
- **Tier:** skillery's own questions give **Critical** for this library.
- The one-line version of what the other worker covers: tier file, shared-check targets, lint group, strict mypy, reasons on silenced errors, records, use cases, pins and CI `artefacts` job are all in `SKR:docs/development/upgrading-to-5.md`. Section 6 lists what I expect it to trip on.

## 1. Repository as it is

| Area | What is there | Path |
|---|---|---|
| Kind | Python 3.12 library, uv, version 0.42.1, Apache-2.0; extras generate, testkit, events, settings, mcp, graphql | `pyproject.toml`, `AGENTS.md` |
| Packages | `rdf_persistence/` (themes access, api, collaboration, core, events, files, iris, messaging, migrations, persistence, provenance, schema, tenancy, each with some of domain/adapters/services/entrypoints; plus model/, testkit/) and `rdf_persistence_generation/`; `test-control/` workspace member | those folders |
| Size, generated code excluded | library 361 files, 49,788 lines; generator 158, 17,579; tests 953, 220,089 | counted on `f6a84eba3` |
| Model | LinkML is the single source; many `rp-generate` targets | `AGENTS.md`, `pyproject.toml` |
| Gates | `check-quality` = lint, check-architecture, bindings, version, guards, style, types, spec-docs, freshness; `check-all` adds map, example, client, UI, test. Coverage floors: unit 80 %, feature 50 %, generator 80 % | `Makefile` |
| Tests (`test_*.py` files / `def test_` / `.feature`) | unit 521/6395; generator 136/1346/8; integration 60/362/7; feature 68 files, 66 features; e2e 3; perf 12; manual 5 features | `tests/` |
| Test control | markers incl. `slow`, `quarantine`, `spec`; 120 s timeout; pytest-randomly, testmon; spec-to-scenario map | `pytest.ini`, `Makefile` `check-map`, `test-control/` |
| CI | pull request: style, types, architecture, spec/docs/generation, **no tests**; nightly: all tests, coverage, SonarCloud if enabled | `.github/workflows/ci.yaml`, `nightly.yaml` |
| Spine and docs | openspec `meaningfy` schema, ~30 `rp-*` specs, seven active changes; Antora docs; rulebook rules | `openspec/`, `docs/`, `docs/rules/` |
| Absent | `architecture/`, `quality-profile.toml`, Semgrep, ls-lint, checkmake, `check-integrity`, `check-records` | repository root, `Makefile` |

## 2. What skillery 5.1 asks of an ideal project

### 2.1 The tiers

Source: `SKB:assurance-profile/SKILL.md`, `assets/tiers.tsv`, `assets/limits.tsv`, `assets/questions.tsv`. E = enforced, A = advisory, O = off.

| Control | Script | Standard (default) | Critical |
|---|---|---|---|
| lint, strict types, bindings, done statement, profile | E | E | E |
| layers, spine, records, specs, model, features, Gherkin first, integrity guard, layout, Makefile check | O | E | E |
| tests with coverage | A | E | E |
| Semgrep rules, model invariants | A | E | E |
| `Properties` for `INV-` rows | O | E | E |
| port contract tests | O | A | E |
| contracts (icontract on ports and services) | O | A | E |
| fit check, `INV-` traceability | O | A | E |
| mutation on changed code | O | O | E (the tester's task, never a gate) |
| symbolic run (formal reasoning on rule tables) | O | O | A |

Floors (`limits.tsv`): `mypy.ini` `strict = True`; coverage 80 %; a `layers` import contract. The five questions (`questions.tsv`), highest yes wins: deployed or run by others, or depended on, or outlives one EPIC: Standard; holds data that must stay consistent, or money, personal data or access control; or a wrong result is expensive to notice or undo: **Critical**. Lowering a tier needs a decision id; more than three overrides means the tier is wrong.

### 2.2 Required (at Standard and above unless stated)

| Requirement | Source |
|---|---|
| Declared tier in `quality-profile.toml` | `SKB:assurance-profile/SKILL.md` |
| `make check-all` with the tier's `CHECKS`; CI `artefacts` job | `SKR:docs/development/upgrading-to-5.md` |
| Strict mypy; reason on every silenced type error (`# -- reason`) | `limits.tsv`; upgrade guide 4.x steps 4 and 5 |
| Cosmic-python layers with a `layers` contract; abstract interfaces in adapters; strict model base | `SKB:cosmic-python/SKILL.md`; `limits.tsv`; `SKR:quality/semgrep/rules/` |
| Test-first; a stated success and failure check | `SK:meaningfy-core/*/skills/test-driven-development`, `test-strategy` |
| Every scenario tested, business-language features | `SKB:bdd-gherkin/SKILL.md`; `check-features` |
| Testing checklist: port fakes held to a shared suite, no network or real sleeps, every test asserts, property tests for invariants | `SKB:cosmic-python/references/testing-checklist.md` |
| Shared Semgrep, ls-lint, checkmake checks; integrity guard | `Makefile.tmpl` |
| Architecture page, decisions, records, use cases as the requirement source | `SK:meaningfy-architecture/*/skills/living-specification`; upgrade guide. Note `SKB:project-setup/SKILL.md` says a library has no `architecture/model` |
| Contracts, where they apply: only `INV-` rows, error-matrix rows or ports; on the abstract port, none on concrete adapters; no I/O in conditions; on in every test run; never weakened without a decision | `SKB:design-by-contract/SKILL.md` |
| Pre-PR review with three lenses, deep from LARGE | `SKB:meaningfy-code-review/SKILL.md` |
| Critical only: port contract check, fit check, mutation on changed lines | `tiers.tsv` |

### 2.3 Recommended or optional only

From `SKR:docs/development/upgrading-to-5.md` "Optional" and the skills: `make mutate-changed` below Critical; `make beartype-tests`; port contract and fit checks below Critical; Critical tier itself; extra records and record queries; generated import contracts; artefact registry; use case docs pages; light CI job; gap rubric; test queue; UI testing tool; formal reasoning (`SK:meaningfy-architecture/*/skills/formal-reasoning`). `test-suite-care` is a method for when the suite grows slow, not a standing requirement. `ci-cd-delivery` is for deployable applications and does not apply.

Edge complexity ceiling 5 on entrypoints and adapters is in the scaffold (`Makefile.tmpl` `EDGE_MAX_COMPLEXITY`); the upgrade guide does not list it as a minimum setting.

## 3. Gap table

| # | Requirement | State | Evidence |
|---|---|---|---|
| G1 | Declared tier | absent | no `quality-profile.toml` |
| G2 | Strict typing | partial | `mypy.ini` has several strict flags, not `strict = True`; `--strict` gives 142 errors in 52 files (M1); `typecheck` does not check `tests` (`Makefile`) |
| G3 | Contracts on ports and invariants | absent | no icontract, deal or crosshair in `pyproject.toml`; one ABC port (`rdf_persistence/persistence/adapters/sparql_protocol.py:43`), the rest `typing.Protocol`, mostly in `services/` (e.g. `persistence/services/store.py:22`, `files/services/files.py:12`, `access/services/identity.py:24`) |
| G4 | Model invariants | present | strict base `core/domain/base.py` (`extra="forbid"`, `validate_assignment`); generated validators |
| G5 | `INV-` rows proven by tests | partial | used and mapped to tests in change designs (`openspec/changes/openfga-role-source/design.md:150-152`, `themes-follow-features/design.md:168-171`); no traceability check |
| G6 | Port fakes held to a shared suite | present, strong | `testkit` store, file store, identity, reader, search and event bus conformance suites |
| G7 | Port contract **check** | absent, and would pass vacuously | skillery finds only classes named `<Thing>ABC` under `adapters/` (`check_port_contracts.py`); run against the repository it exits 0 having found no ports (M3). `Raises:` sections: identity 4, store 3, files 3, events 0 |
| G8 | Layer and import contracts | present, beyond the standard | `.importlinter`: exhaustive layers per theme, domain-pure, about 80 contracts |
| G9 | Skillery contract-hygiene script | fails as written | M4: "no layers contract is exhaustive over the root package" (the containers here are themes), plus 9 `ignore_imports` lines without a decision comment |
| G10 | Property-based testing | present | Hypothesis in about 76 test files; profiles `ci` and `default` (`tests/conftest.py:51-57`). Skillery uses `dev`, `gate`, `tester`; no `tester` profile (1000 examples) here |
| G11 | Mutation testing | present on demand, narrow; not skillery's form | `setup.cfg [mutmut]`: `*/domain/*`, iris services, `tenant_move`. **No access, persistence or collaboration services.** `openspec/specs/rp-developer-checks/spec.md:340-347` keeps it out of `check-all` and CI |
| G12 | Shared Semgrep rules | absent | M2: 125 findings under gating rules in library code, 0 in tests |
| G13 | Layout, Makefile and integrity checks | absent | no such targets; ls-lint, checkmake and integrity guard not run |
| G14 | Scenarios and features | present, different check | 66 feature files; `check-map` traces spec scenarios (`tests/audit/refresh_map.py`); no `check-features` |
| G15 | Testing checklist | partial | adapted with recorded deviations in `docs/modules/ROOT/pages/develop/testing.adoc`; 7 real sleeps in 5 test files; 9 skip/xfail/quarantine marks |
| G16 | Coverage floor 80 % | partial | unit and generator 80; feature 50 (`Makefile`) |
| G17 | Records, use cases | absent | no `architecture/` |
| G18 | Extra type rules (scaffold) | absent | `ruff.toml` lacks `ANN401`, `PGH003`: 569 findings, all `ANN401` (M5). Edge complexity 5: 22 findings (M6) |
| G19 | Run-time type checks | absent (optional) | no beartype in `pyproject.toml` |
| G20 | Tests on pull requests | absent in CI | `.github/workflows/ci.yaml` (not a skillery finding for this analysis: the gate is local `check-all`) |

### Measurements

Run 2026-12-23 in the worktree, with the main checkout's `.venv` binaries and caches under `/tmp`. Load average 4.2 to 5.0 throughout.

| Id | Command (abridged) | Result | `uptime` at start |
|---|---|---|---|
| M1 | `mypy --strict rdf_persistence rdf_persistence_generation test-control/rdf_persistence_test_control` | 142 errors, 52 of 530 files: 108 `type-arg`, 15 `no-untyped-def`, 13 `misc`, 5 `no-untyped-call`, the rest other; 106 library, 36 generator; 9 s | 22:30:51, load 4.36 |
| M2 | semgrep 1.185.0, `SKR:quality/semgrep/{rules,report-only}` | gating: `sparql-built-from-strings` 114, `exception-outside-exceptions-module` 10, `model-not-on-strict-base` 1. Report-only: `free-string-key` 160, `adapter-built-in-service` 60, `dict-as-model` 11; 6 s | 22:29:26, load 4.24 |
| M3 | `check_port_contracts.py rdf_persistence tests` | exit 0, no output | same run |
| M4 | `check_contracts.py .importlinter` | 10 findings | same run |
| M5 | `ruff check --select ANN401,PGH003` | 569 | 22:31:17, load 4.98 |
| M6 | `ruff --select C901` with max 5 on entrypoints and adapters | 22 | same run |
| M7 | `mypy tests` with the repository's `mypy.ini` | 1,460 errors in 366 files (`arg-type` 522, `attr-defined` 229, `union-attr` 192). Not the skillery settings for tests, so an upper-bound indication only | 22:31:00, load 4.68 |

M2 did not apply the repository-specific gate path exclusions or the suppression rules. Some SPARQL findings are expected: this library's job is to build SPARQL (`core/domain/sparql.py`); I did not triage them.

## 4. Retrofit options per gap

Effort: S under a day, M a few days, L more than a week of agent-team work. All effort figures are **estimates**.

### 4.1 Which assurance tier (G1)

| Option | Consequence | Effort | Risk |
|---|---|---|---|
| A. Critical, with one override: contracts advisory until the contract EPIC lands (decision id) | honest; matches the rubric (access control, tenancy, transactions); adds port check, fit, mutation duty | S | port check is vacuous here until G7 is fixed |
| B. Standard | less obligation; it is a lowering against the rubric, so needs a decision id | S | access and tenancy code held to the default bar |
| C. Script | wrong for a library others depend on | n/a | n/a |

Recommend A.

### 4.2 Design by contract (G3, G5)

| Option | What it needs | Effort | Risk |
|---|---|---|---|
| A. **Contracts as suites**: write each port's error and postcondition rows into the existing conformance suites; add `INV-` ids to the proving tests | tests and docstrings only; no new dependency | S to M | not checked at run time; a consumer's own implementation is checked only if they run the testkit suite |
| B. **Contracts on services**: `icontract` `require`/`ensure` on the few service methods carrying real invariants (transaction, access decision, tenant move) | new runtime dependency (icontract 2.7.3 cited in `SKB:design-by-contract/assets/examples.md`); about 1.5 µs per precondition (same source); typed named functions, since strict mypy skips lambda bodies | M | no public signature change; a new exception type can surface to callers |
| C. **Contracts on ports**: turn the Protocols into ABCs with `icontract.DBC` | adapters and fakes must subclass; move ports to `adapters/` if the check is to see them | L | **breaking** for consumers who implement ports structurally; how `DBCMeta` combines with `Protocol` is unverified and needs a spike; moves many imports and contracts |
| D. Stronger types only (NewType, constrained models) | cheapest form in the skill's own order (type, model constraint, then condition) | S per case | covers values, not call protocols |
| E. `deal` or CrossHair instead | not skillery's tool; symbolic checking is a bonus | M | divergence from the standard |
| F. Do nothing | allowed at Standard (advisory), not at Critical without an override | 0 | invariants stay in prose |

Gate time: A adds tests of ordinary speed; B and C add microseconds per call. Recommend A plus B where an invariant is named. Do C only if the owner accepts the break. `icontract-hypothesis` is not usable: it breaks `import hypothesis` with 6.170.15 (`assets/examples.md`); the repository pins 6.170.14, not tested.

### 4.3 Mutation testing (G11)

| Option | What it needs | Effort | Gate time | Risk |
|---|---|---|---|---|
| A. **Widen mutmut** to access, persistence and tenancy services | edit `setup.cfg` and its test selection; triage survivors | S to set, M to triage | none (on demand). Today's narrow selection: 1 m 13 s for 1,085 mutants, measured 2026-11-16 (`openspec/changes/archive/2026-11-16-test-suite-grooming/design.md:63`); wider selection longer, not measured | triage cost; 33 known equivalents already listed (`tests/audit/equivalent-mutants.md`) |
| B. **Add fermut `mutate-changed`** as skillery defines it: changed lines only, never a gate, run by the adversarial tester | copy target and script; adapt: the script assumes `<pkg>/<layer>/` with `tests/unit/<layer>/`, here it is `<pkg>/<theme>/<layer>/` (`SKB:project-setup/assets/templates/`, `mutate_changed.py`) | M | none in gates; per-run time unmeasured | two mutation tools unless mutmut is retired; fermut not tried here, its behaviour unverified |
| C. Replace mutmut with fermut | B plus changing the `rp-developer-checks` requirement | M | as B | loses the known-survivor baseline |
| D. Do nothing | at Critical this leaves a control unmet | 0 | 0 | access-control tests never proven to bite |

Recommend A now; trial B on one change before choosing between B and C. A does not by itself meet the Critical control, which is mutation on changed code.

### 4.4 Property-based testing (G10)

| Option | Needs | Effort | Risk |
|---|---|---|---|
| A. Add a `tester` profile (1,000 examples) and use it for `INV-` rows and attack passes | `tests/conftest.py` | S | longer attack runs only |
| B. Stateful machines for session, transaction and tenancy invariants where none exists | new tests; existing coverage not audited | M | slow tests |
| C. Schemathesis beyond `tests/unit/api/test_contract.py` (generated APIs, example app) | tests | M | gate time |
| D. Do nothing | | 0 | little: this is already good |

### 4.5 Architecture and import layers (G8, G9)

Nothing to add to the repository's rules. Options for the script failure: (a) add one exhaustive outer `layers` contract over `rdf_persistence` listing the themes (S; may conflict with `themes-ordered`, untested); (b) report to skillery that the script assumes one root package with layers directly under it, and keep the repository's check (S); (c) do not adopt `check_contracts.py`. Recommend b, plus the nine decision comments (S). Do not regenerate `.importlinter` from records.

### 4.6 Typing strictness (G2, G18, G19)

| Option | Needs | Effort | Risk |
|---|---|---|---|
| A. `strict = True`, fix 142 errors | mostly adding type arguments (108); no behaviour change | S to M | changing public generics can surface new errors in consumers' type checks |
| B. Ratchet (`mypy-ratchet.ini`, per `SKB:project-setup/references/modernizing-existing-projects.md`) | strict globally, listed exemptions | S | exemptions linger |
| C. Type-check tests | 1,460 errors today (M7); under the template's looser test settings fewer, not measured | L | churn for little safety |
| D. Add `PGH003` | 0 findings | S | none |
| E. Add `ANN401` | 569 findings | L | noise; much `Any` is probably legitimate at RDF and JSON boundaries (not triaged) |
| F. `beartype-tests` | optional target | S to try | unknown failure count |

Recommend A and D. Put C and E in an explicit "not now" decision.

### 4.7 Shared checks (G12, G13, G14, G16)

| Gap | Options | Effort | Note |
|---|---|---|---|
| Semgrep, 125 gating | fix; or accept SPARQL building in `core` with a recorded path exclusion or per-line reasons; or report the rule to skillery as unfit for a triple-store library | M | triage before fixing; the 10 exception findings are cheap. Renaming or moving exception classes can break imports |
| ls-lint, checkmake, integrity | adopt one target per pull request (the modernising reference's order) | S each | findings unmeasured |
| `check-features` vs `check-map` | adopt both, or keep `check-map` with a decision | S | two traceability mechanisms otherwise |
| Feature floor 50 % vs 80 % | leave: the floor skillery checks is the `make test` one; confirm with `check-profile` | 0 | unverified how `check-profile` reads three floors |

### 4.8 Port contract check (G7)

(a) Rename and move ports to `<Thing>ABC` under `adapters/`: breaking, L, same decision as 4.2 C. (b) Keep the suites and add a small local test that each `testkit` fake and shipped adapter runs its suite: S. (c) Ask skillery to recognise Protocols and configurable suite names: S to file. (d) Accept the green-but-empty target: **not acceptable**, it claims a check that does not happen. Recommend b and c.

### 4.9 Records and use cases (G17)

(a) Full migration to `architecture/`: M to L; there is existing material in `docs/modules/ROOT/pages/architecture` and ADRs, and 30 `rp-*` specs would need a use case view or stay outside the table (the guide allows specs not listed). (b) Minimal records, no use cases rewritten: M. (c) Override records off for a library: S, needs a decision id and skillery's agreement that it is sensible. Owner call; I lean to b.

## 5. Recommendation

### Shortlist, cheapest and most valuable first

| Order | Item | Effort | Breaks public interface? | Owner decision? |
|---|---|---|---|---|
| 1 | Declare tier Critical with the contracts override | S | no | **yes** |
| 2 | Widen mutmut to access, persistence, tenancy services; triage | S + M | no | no (amends `rp-developer-checks` wording if it names the selection) |
| 3 | `strict = True`, fix 142 errors, add `PGH003` | S to M | type-level only | no |
| 4 | Contracts as suites: `INV-` rows for ports, fake and adapter suite coverage test, `tester` profile | M | no | no |
| 5 | Triage the 125 Semgrep findings, then gate | M | possibly (exception moves) | only for rule exclusions |
| 6 | `icontract` on the named service invariants, after 4 names them | M | no (new dependency) | **yes**, runtime dependency and on-in-production question |
| 7 | Trial fermut `mutate-changed` on one change | M | no | yes, which tool stays |

### Grouping

- **Upgrade worker (now):** item 1 is part of it, as are shared-check wiring and pins.
- **One EPIC, "assurance for access and data integrity":** items 2, 4, 6, 7. They share the same invariants and modules.
- **One small change outside an EPIC:** item 3.
- **One small EPIC or a PR series:** item 5 with ls-lint, checkmake and integrity.
- **Separate owner decisions:** records migration (4.9); ports to ABCs (4.2 C).

Reasoning: the library's expensive failures are a wrong access decision, a tenant leak or a lost write. Items 2, 4 and 6 test exactly those. Item 3 is bounded and measured.

### What I would not do

- Convert the Protocols to ABCs just to satisfy a script. Structural typing is what consumers use today (assumption: I did not check MWBv2), and the conformance suites already give most of the value.
- Put mutation testing in `check-all` or CI; skillery and the repository's own spec both forbid or avoid it.
- Type-check all tests strictly, or clear 569 `ANN401` findings.
- Regenerate the import contracts from records; the hand-written ones are richer.
- Add `deal`, CrossHair or formal reasoning now.
- Accept a port check that passes because it sees nothing.

## 6. Open questions, unknowns, assumptions

### Questions for the owner

1. Critical with one override, or Standard with a recorded lowering?
2. May ports become ABCs (a breaking change), or do they stay Protocols?
3. May the library take `icontract` as a runtime dependency, and are contracts on in production?
4. Does "futmut" mean fermut? If yes, does it replace mutmut or sit beside it?
5. Are records and use cases wanted for a library, or overridden?

### For the upgrade worker (not re-analysed, only likely trip points)

- The guide pins `OPENSPEC_VERSION = 1.4.1`; `check-spec` here uses openspec 2.4.1 (`Makefile`). Do not downgrade without a check.
- The guide says `QUALITY_VERSION = v5.0.0`; the 5.1 scaffold template says v5.1.0.
- `make check-all` cannot go green on "Necessary" steps alone without the work in M1, M2 and M4, unless it uses ratchets or advisory overrides.
- `project-setup/SKILL.md` (library: no architecture model) and the upgrade guide (records necessary from Standard) pull in different directions: a candidate for `skillery-feedback`, with 4.5 and 4.8.

### Unknowns

Not run: ls-lint, checkmake, the integrity guard, `check-features`, `check-records`, `check-profile`, fermut, beartype, any test or gate. Not read: the consumer repository, `test-suite-care/references/measuring.md`. The worktree `skillery-5-1-0` was not touched, so its state may already differ from "develop".

### Assumptions

"futmut" is fermut or mutmut. Consumers implement some ports structurally. File and test counts are from text search and are approximate where stated as "about". The main checkout's `.venv` holds the same tool versions as `uv.lock` on this commit (not verified).
