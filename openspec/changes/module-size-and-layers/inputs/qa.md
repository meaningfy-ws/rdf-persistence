# Q&A record (secondary, never groomed)

The planner ran as a subagent and could not ask the owner. Each question below is one the planner
would ask; the answer recorded is the planner's **provisional** recommendation, taken so the PLAN
could be derived. The lead brings every one to the owner in one round; the owner decides at
review. Evidence: [`survey.md`](survey.md) unless another source is named.

Appetite LARGE allows four rounds; two were enough.

## Round 1: scope, threshold, order

**Q1. Which variant?** #630 asks whether and how to apply the size and layer rules outside the
converter. The survey finds 38 hand-written modules over 300 lines (about 22,000 lines, five times
what `uml-converter-followups` split in eight stages) and 20 adapter-to-service import lines in the
library.
- (a) Everything in this change: every split, the generator's layers, the library's direction.
  HUGE: must be split anyway.
- (b) The generator only: its seven modules and four layers. LARGE; the library's direction, which
  the owner's comment adds, waits.
- (c) New code only: a guard that stops any module from growing over 300 lines or over its
  current size; no splits. SMALL; nothing gets better.
- (d) **Recommended.** This change installs the guard everywhere with a shrinking allow-list
  (c's guard), settles #629's guard items, and aligns the library's layer direction; the splits
  follow as one change per area, each emptying its slice of the list. LARGE, three stages.
- Reason: the guard stops the growth today (session.py had 36 commits in two months), the
  direction is the one rule the owner asked to be held now, and each split area stays a change a
  team can deliver in one appetite.
- **Provisional answer: (d)** → DEC-1.
- **Owner's answer (2026-12-01):** as recommended, (d).

**Q2. Which threshold?** DEC-7 of `uml-converter-followups` chose 300 lines for the converter.
- (a) **Recommended.** 300 lines, as the converter. Reason: one number for the repository; DEC-7's
  argument holds (at 400 a three-concern module passes).
- (b) 400 lines: 10 fewer modules to split (those between 301 and 400).
- (c) Statements (`ast.stmt`) instead of lines: blind to docstrings, but a new measure to learn.
- **Provisional answer: (a)** → DEC-2.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q3. How does the allow-list treat a listed module that grows?** The converter's `OVERSIZED` let
a listed module grow; the library's listed modules are its most-edited ones.
- (a) A plain allow-list, as the converter: listed modules may grow until split.
- (b) **Recommended.** A ceiling per listed module (its lines today): growing past it fails; a
  change that must grow it raises the ceiling in the same diff, where the review sees it.
- (c) Ceiling equals lines exactly: every edit updates the list, even a shrinking one.
- Reason: (a) lets `session.py` keep growing unseen for months; (c) is noise on 36 commits.
- **Provisional answer: (b)** → DEC-3.
- **Owner's answer (2026-12-01):** as recommended, (b).

**Q4. What does the rule count?**
- (a) **Recommended.** Every `*.py` under `rdf_persistence/` and `rdf_persistence_generation/`,
  both testkits included; every path with a `generated` segment excluded (LinkML output, principle
  2); `rdf_persistence/__init__.py` exempt with its reason (one concern: the public-name table,
  514 lines, 91 statements).
- (b) The same, with `__init__.py` in the shrinking list, to be split by theme later.
- (c) Runtime layers only (testkits out).
- Reason: a table of names is one concern; listing it would make the list never empty. The
  testkits are shipped code consumers import.
- **Provisional answer: (a)** → DEC-4.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q5. Which #629 items does this change take?** #629 has four groups; the review-floor sweep
(`.worktrees/review-floor-sweep`) collects review nits.
- (a) **Recommended.** The guard items only: contracts on the six split packages' sibling edges,
  the signature test failing instead of skipping, the packaging test checking `rp-uml2linkml`
  (the pin on `uml-layers`' list already exists:
  `tests/generator/unit/test_uml_passes_pure.py::test_only_services_import_adapters_never_the_reverse`). Leave the counting test (D-12), the Structure items (`dump.py`'s
  `yaml` included), and the Docs and traceability items to the sweep.
- (b) The guard items plus `dump.py` (L3-W1), as a layer item.
- (c) All of #629.
- Reason: these are guards on structure, the subject of this change; `dump.py` serialises to a
  string (no file I/O) and the converter's `models` layer has no purity contract, so whether it is
  a defect is itself a decision for the sweep.
- **Provisional answer: (a)** → DEC-5.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q6. Does a living spec change?**
- (a) **Recommended.** Yes, two: `rp-developer-checks` gains "A module holds at most 300 lines";
  `rp-package-boundaries` modifies "Layers import downward only" to the owner's order.
- (b) Only `rp-package-boundaries`; the size rule stays a design decision as in the converter.
- Reason: the direction is already a spec requirement, so its change must be one; the size rule
  now binds every future change, which would not find it in an archived design.
- **Provisional answer: (a)** → DEC-6.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q7. In what order do the split changes follow?** Churn since 2026-10-01: session.py 36, router
28, kit 27, openapi 25, schema_structure 23, listing 21, typescript 19, documents 19,
pydantic_split 18, aggregate_validators 18.
- (a) **Recommended.** persistence → api → generator (with its layers) → collaboration and
  messaging → tenancy and migrations → iris, schema, core, access → the testkit.
- (b) generator first (proven pattern, no consumer), then the library by size.
- (c) by size alone.
- Reason: the most-edited, largest modules cost every feature most; the generator's layering is
  its own design question and gains nothing from going first.
- **Provisional answer: (a)** → DEC-7 (the order is recorded; each change is shaped on its own).
- **Owner's answer (2026-12-01):** as recommended, (a).

## Round 2: the library's direction, risks, scenarios

Confirming round 1: (d), 300 lines, ceilings, generated excluded and the root `__init__` exempt,
#629's guard items only, two spec deltas, persistence first.

**Q8. Where do the technical models an adapter uses go?** `HttpSettings`, `LogContext`,
`VerifiedCaller`, `AccountSummary`, `JwksSettings`, `DirectorySettings`, `EventEnvelope`,
`EventSettings` are generated into `<theme>/services/generated`; the spec already says a technical
model sits "in the lowest layer every user of it may import" (which the change rewords "highest",
design D-10).
- (a) **Recommended.** Into `<theme>/adapters/generated` of the same theme (the spec's rule under
  the new order), through the technical schemas and `[tool.rp-generate]`; services import them
  from there.
- (b) A fifth layer `models/` below `adapters/` in each theme, as the converter has.
- (c) Adapters take plain values and return plain data; no shared type.
- Reason: (a) needs no new layer name in the generator's folder rules (`checks/boundary.py`
  `LAYER_FOLDERS`, which consumers' targets also meet); (c) cannot work for return types such as
  `VerifiedCaller`.
- **Provisional answer: (a)** → DEC-8.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q9. Where do the port types an adapter names go?** `Receive` and `EpochClock` are callable
aliases in `services/`; the ports (`EventBus`, `TokenVerifier`, …) are Protocols no adapter
imports.
- (a) **Recommended.** Only the aliases an adapter names move, to `<theme>/adapters/ports.py`;
  the Protocols stay in `services/`.
- (b) Every port moves to `adapters/` (cosmic-python's place for abstractions).
- (c) Each adapter spells the callable type itself.
- Reason: a Protocol makes no import edge, so (b) moves about a dozen types for no rule; (c) duplicates.
- **Provisional answer: (a)** → DEC-9.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q10. Where does the telemetry helper go?** `log_extra` (in `core/services/telemetry.py`, 75
lines, imported by 23 modules) builds a log record's `extra=`.
- (a) **Recommended.** The whole module moves to `core/adapters/telemetry.py`.
- (b) Only `log_extra` moves; the span helpers stay.
- Reason: the module is one concern (log and span records over OpenTelemetry); splitting it for
  one function is the over-fragmentation DEC-7 refused.
- **Provisional answer: (a)** → DEC-10.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q11. How does `JwksTokenVerifier` get its IRI policy?** It defaults `iris=DEFAULT_IRIS`, an
import of the `iris` service; the first consumer always passes `iris=Iris(settings)`.
- (a) **Recommended.** `iris` becomes a required keyword typed by a Protocol in
  `access/adapters/ports.py` (`principal`, and `effective_policy.principal_template`, which
  `api/entrypoints/service.py` compares); the 29 Python and 5 AsciiDoc constructions in this
  repository that omit it pass `DEFAULT_IRIS` (listed in [ceilings.md](ceilings.md)). A *Changed* entry in the CHANGELOG.
- (b) The adapter keeps a default by its own copy of the default principal template, pinned equal
  to `DEFAULT_IRIS` by a test.
- (c) The edge stays, named in the contract as the one exception.
- Reason: one home for the policy; the only caller outside the repository already passes it. (b)
  duplicates a template; (c) is a hole in the rule.
- **Provisional answer: (a)** → DEC-11.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q12. May an entrypoint import an adapter?** The owner's rule allows it for a composition root;
the library has none (the consumer's is). But with Q8 (a), four entrypoints (`router`, `kit`,
`sse`, `auth`) import `VerifiedCaller`, and `kit` and `problems` import `LogContext` or
`EventEnvelope`, from `adapters/generated`.
- (a) **Recommended.** Keep `entrypoints-of-themes-import-no-adapters` for adapter code, and let
  an entrypoint import a generated technical model of an adapters layer (`adapters.generated`),
  which is data, not an adapter.
- (b) Keep it whole: then Q8 (a) cannot place `VerifiedCaller`, and Q8 needs (b).
- (c) Drop it, as the converter allows `cli`.
- Reason: (a) holds the rule for code and keeps Q8 to one layer; (c) opens every adapter to every
  entrypoint in a library with no composition root.
- **Provisional answer: (a)** → DEC-12.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q16 (added after the gate's run 1). How do entrypoints use telemetry once it is an adapter?**
`api/entrypoints/kit.py:68` and `problems.py:33` import `error_type` and `log_extra`; after
DEC-10 they would import `core.adapters.telemetry`, adapter code the entrypoints contract forbids.
Telemetry imports `opentelemetry`, so it cannot go to `domain`.
- (a) **Recommended.** A named exception in the entrypoints contract for
  `core.adapters.telemetry` only.
- (b) Entrypoints reach telemetry through a service (a re-exporting service, or the log calls
  moved into services).
- (c) Adopt AGENTS.md principle 1's "entrypoint acting as the composition root" allowance: every
  entrypoint may import every adapter (DEC-12 rejects it today).
- Reason: logging is cross-cutting, with no port; (a) keeps every other adapter out of the
  entrypoints; (b) adds a shim or a behaviour-bearing refactor; (c) opens all adapters in a
  library with no composition root.
- **Provisional answer: (a)** → DEC-13.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q17 (added after the gate's run 2). Who may use AGENTS.md's composition-root clause?**
Principle 1 lets "an entrypoint acting as the composition root" import adapters. The toolkit's
entrypoints act as none; the first consumer's `bootstrap.py` wires `FusekiStore`,
`ZitadelIdentity` and `JwksTokenVerifier`.
- (a) Keep it for the toolkit too: a toolkit entrypoint may import adapters; contract 4/4 goes.
- (b) **Recommended.** Keep it for consumers only: the toolkit's own entrypoints import no adapter
  code (but the `adapters.generated` and telemetry exceptions); a consumer's composition root
  imports adapters.
- (c) Drop it: no entrypoint anywhere imports adapters.
- Reason: (b) says what is true on both sides; (a) opens every adapter to the toolkit's
  entrypoints; (c) forbids the wiring every consumer must do.
- **Provisional answer: (b)** → DEC-14; task 2.2 writes principle 1 that way; 4/4 as D-8.
- **Owner's answer (2026-12-01):** as recommended, (b).

**Q13. One stage or two for the direction?**
- (a) **Recommended.** Two: first the contracts in the new order, with today's 20 edges named as
  ignored imports (the allow-list pattern) and the spec and docs; then the edges removed and the
  list emptied.
- (b) One stage that moves everything and reorders at once.
- Reason: each PR stays reviewable; the first stops new edges at once.
- **Provisional answer: (a)** → part of DEC-1.
- **Owner's answer (2026-12-01):** as recommended, (a).

**Q14. Risks (R-0002).**
- *What outside this work could change?* Open changes (`collections-of-route` edits `router.py`
  and `openapi.py`; `second-store` may add an adapter) grow a listed module or add an
  adapter-to-service edge between stages. Options: (a) **recommended** measure the ceilings on the
  stage's own `develop` and let a later change raise a ceiling in its own diff; (b) freeze the
  listed modules until stage 1 lands. → RISK-1.
- *Who is hurt, how badly?* A consumer importing a moved technical model by its deep path breaks
  at import. The first consumer imports only top-level names (survey §2.2). Options: (a)
  **recommended** the top-level names stay, a *Changed* entry lists the moved deep paths; (b)
  shims at the old paths (refused by the restructure's no-shim rule). → RISK-2.
- *What do we do if the import-linter ignore list hides a new edge?* `ignore_imports` names exact
  module pairs; a new module in an adapter is not covered. Options: (a) **recommended** a test
  that every ignored pair still exists (stale check) plus the planted-import tests; (b) trust the
  list. → RISK-3.
- *What do we accept?* Ceilings make a feature that grows a listed module raise a number in its
  diff: accepted, it is the point. → RISK-4.
- **Owner's answer (2026-12-01):** as recommended, (a) for RISK-1, (a) for RISK-2, (a) for
  RISK-3, RISK-4 accepted.

**Q15. What must the EPIC prove (test-scenario interview)?**
- A module of 301 lines not listed fails the guard, 300 passes; a listed module over its ceiling
  fails; a listed module at or under 300 fails as stale; a generated module of any size passes.
- A reversed sibling edge in each of the six converter packages fails `make check-architecture`.
- A missing listed pass fails the signature test.
- Changing `uml-layers`' or `themes-layered`'s list fails the pin test.
- An adapter importing a service fails; a service importing an adapter passes; an entrypoint
  importing an adapter still fails.
- No behaviour changes: every existing test passes unchanged but for imports and the
  `JwksTokenVerifier` calls (DEC-11); the public names stay.
- **Provisional answer:** these become the spec scenarios, `features/` and the test design.
- **Owner's answer (2026-12-01):** as recommended, the scenarios signed off.
