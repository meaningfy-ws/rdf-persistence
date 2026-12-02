# Risks of generation-across-targets, in full (secondary; design.md keeps one line each)

All proposed by the planner on 2026-12-01, provisional; the owner decides at review.

- **RISK-1** A parallel change edits these files (`module-size-and-layers` adds the size guard;
  `framing-and-context-fixes`, `generic-api-client-types` regenerate). Likelihood medium; impact
  a rebase and a regeneration. We do: D-7; each stage re-counts its modules' lines (task 0.1).
- **RISK-2** A project with a clash today, across targets or inside one target (E-18), is refused
  after upgrading (BREAKING). Likelihood low (probes: none in the toolkit or the first consumer);
  impact: generation stops until an IRI is fixed. We do: the CHANGELOG names both cases, the
  message says what to do.
- **RISK-3** A target that declares `reseeds = true` while its deployments hold data they keep,
  and has no migration file yet, resets: its stored data no longer matches the lock. Likelihood
  low once the key is required (Q-10 (c)); impact high for that deployment. We accept (No-go: a
  runtime check); the key in the reviewed configuration, the flag, the printed lines, the record
  and the how-to's warning make it visible. With Q-10 (a) instead, the likelihood is medium: any
  project at its first version can reset by typing the flag.
- **RISK-4** A toolkit test fixture shares an IRI across the targets it generates, or inside one,
  and now fails. Likelihood low; impact a red generator test. We do: the lead's `make check-all`
  at stage 3; a fixture with an intended clash gets its own IRI.
- **RISK-5** Another step of the value target (shapes, context, TypeScript, docs) fails on a
  converted domain module in its closure; #648 then needs more than the converter. Likelihood low
  (they read `own_schemas`); impact a re-plan. We do: task 1.3 runs every step; a red step stops
  the builder and goes to the owner.
- **RISK-6** A lock with `reset_changes`, or a `pyproject.toml` with `reseeds`, read by an older
  library after a downgrade, may be refused (unknown field). Likelihood low; impact one
  regeneration or one removed line. We accept; the CHANGELOG says so.
- **RISK-7** A shared module whose slots name no range is typed by each importing root's
  `default_range` (LinkML's `induced_slot`, `linkml_runtime/utils/schemaview.py:1949`), while the
  check counts it once with its own module's default: two targets of different defaults pass.
  Likelihood low; impact as #649's. We accept; the how-to advises an explicit range on a shared
  slot.
