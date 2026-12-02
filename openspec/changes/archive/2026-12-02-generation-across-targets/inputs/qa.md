# Q&A record of generation-across-targets (secondary, never groomed)

The planner could not ask the owner (subagent run, 2026-12-01). Each question below is answered by
a **provisional** decision proposed by the planner from the evidence named; the owner decides at
review. Appetite MEDIUM: cap three rounds; two were needed.

## Round 1: the shape

### Q-1 One change or three?
- Context: #648 touches the converter; #649 and #651 touch the pipeline and `cli.py`; all three
  touch `rp_generation.yaml` (a manifest input: `make generate`).
- Options: (a) one change, three stages, one PR each, in the order #648, #651, #649;
  (b) three changes; (c) one change, one stage.
- **Recommended (a)**: one regeneration owner and serial PRs on the shared `cli.py`, `pipeline.py`
  and `rp_generation.yaml`; ordered by what the consumer lacks (#648 blocks a reuse, #651 is a
  workaround on every model change, #649 the consumer guards with its own test).
- Evidence: seed.md (each issue's "Until then"); `cli.py`, `pipeline.py`.
- → DEC-1 (provisional)

### Q-2 How does a converted module say where it is generated (#648)?
- Options: (a) an optional `python_package` key in the converter's settings file (the prefixes
  file), written on every schema the converter writes; (b) a `--python-package` flag; (c)
  `rp-generate` finds the target whose closure holds the module.
- **Recommended (a)**: the file already holds what goes into every module's header (`schema_base`,
  `default_prefix`, `version`), so `convert-model` and `check-model` read one value; (c) would
  leave the TypeScript owner lookup (`typescript.py:_imported_from_owners`, keyed by
  `python_package`) without it, and load every other target's closure per module.
- Evidence: `uml/entrypoints/cli.py:load_settings`; `pydantic_split.py:289-305`;
  `typescript.py:304-317`; consumer `Makefile` `convert-model`, `models/mwb2_prefixes.yaml`.
- → DEC-2

### Q-3 Which converted schemas carry it?
- Options: (a) every module and the converted root; (b) modules only.
- **Recommended (a)**: another target may import the converted root (it imports every module);
  without the key, nothing changes (the converter's goldens stay as they are).
- Evidence: `uml/services/schemas.py:_write_module`, `_root`.
- → DEC-2

### Q-4 Which pairs on one IRI are refused (#649)?
- Options: (a) the issue's set: two classes, two enums, a class or enum with a slot or a
  permissible value's meaning, a slot with a permissible value's meaning (the issue's own
  example), two slots of different ranges; (b) only the pairs that make a graph
  read ambiguous (two classes, two enums, a class and an enum, slot ranges).
- **Recommended (a)**: the probe finds no such pair in the toolkit or the first consumer once
  technical modules are left out (Q-6), so the stricter rule costs nothing today and catches a
  copied or mis-minted IRI.
- Evidence: `evidence/probes/probe_iris_*_filtered.txt`.
- → DEC-3

### Q-5 Two slots on one IRI with different names, across targets?
- Options: (a) allowed when their ranges agree; only different ranges refused (the issue);
  (b) refused, as #206 does within a target.
- **Recommended (a)**: #206 guards one target's merged view and context; across targets each
  class reads its own slot. The first consumer has one such pair, `release_tag` (domain) and `tag`
  (value module) on one IRI, both strings: (b) would break it.
- Evidence: `probe_iris_consumer_filtered.txt`; `checks/hard.py:468-476`.
- → DEC-3

### Q-6 Which modules count?
- Options: (a) every module whose `module_kind` is not `technical`; (b) every module.
- **Recommended (a)**: technical modules are never written to a graph (D-49). With (b) the
  toolkit's own project is refused 15 times (13 slot ranges such as `limit` integer/string in
  `persistence-services`/`schema-templates`, one slot `refused` against `ProblemSlug.refused`, the
  LinkML idiom `linkml:Any` in three modules).
- Evidence: `probe_iris_toolkit.txt` against `probe_iris_toolkit_filtered.txt` (empty).
- → DEC-3

### Q-7 When does the check run?
- Options: (a) once per run, after every target's steps and before anything is moved into place,
  under `--check` too; (b) after writing, as the import check.
- **Recommended (a)**: a refused run writes nothing, as every other check; the views are already
  loaded.
- Evidence: `pipeline.py:generate`, `cli.py:_run`.
- → DEC-4

### Q-8 How is a lock reset asked for (#651)?
- Options: (a) a flag, `rp-generate --reset-lock`, never a `pyproject.toml` key; (b) docs only:
  "delete the lock, then generate"; (c) a `reset-lock` key per target.
- **Recommended (a)**: an act, typed each time; a key would stay set and pass every later change
  silently; (b) keeps the workaround and leaves no trace.
- Evidence: seed.md #651; consumer `develop/rdf-persistence.adoc#schema-change`.
- → DEC-5

### Q-9 What does a reset accept?
- Options: (a) every change the lock check refuses at an unchanged version (needs a version, and
  not migratable); (b) only "needs a version".
- **Recommended (a)**: a project that re-seeds migrates nothing, so a not-migratable change is as
  harmless to it; the record names each one.
- Evidence: `lock_step.py:77-94`.
- → DEC-6

### Q-10 How is a reset kept from hiding stored data?
- Context (gate run 1, section 4): a migration file shows that a project keeps data, but the
  likeliest risky case has stored data still at its first version, with no migration file yet.
  Every option keeps the visible trail: the flag typed each time, one printed line per accepted
  change, the record in the lock, the how-to's warning.
- Options: (a) refused only when the migrations folder holds a migration file; (b) refused unless
  the target declares `reseeds = true` in its `[[tool.rp-generate]]` entry (a key, no flag);
  (c) both: the key is required, and a target that declares it while its folder holds a migration
  file is refused as contradictory.
- **Recommended (c)**: the key states the project's policy once, where reviewers read the
  configuration, so a project with data at its first version cannot reset by typing a flag; the
  flag stays the act each time (the key alone accepts nothing, so DEC-5's objection to a key does
  not apply); the migration-file guard catches a key left set after a project starts migrating.
  It also settles a project with two migrating targets: only the declared ones reset. Cost: one
  optional field on `GenerationTarget`, with no `cli_flag` annotation (so no flag can set it,
  `config.py:cli_flags`). The first consumer adds one line to its domain entry.
- Evidence: `lock_step.py:_existing_migrations`; `config.py:51-59`; consumer `pyproject.toml`
  (one target with `migrations`), `models/migrations/` (the lock only).
- → DEC-6

### Q-11 A reset at a raised version?
- Options: (a) refused: a raised version drafts a migration; (b) allowed, no draft.
- **Recommended (a)**: one meaning per act; the re-seeding project keeps its version.
- → DEC-6

### Q-12 How long does the lock keep the reset?
- Options: (a) carried forward by every run while the version is unchanged, dropped when it is
  raised; (b) only in the lock the reset wrote.
- **Recommended (a)**: with (b) the next plain run rewrites the lock and a consumer's
  "regenerate, then diff" gate fails (`make check-generated` in the first consumer).
- → DEC-7

### Q-13 Before or after `module-size-and-layers`?
- Options: (a) independent: no module on its ceiling list grows; land any time; (b) after it.
- **Recommended (a)**: this change edits `pipeline.py` (253 lines), `cli.py` (111), `lock_step.py`
  (166), `uml/entrypoints/cli.py` (205), `uml/services/schemas.py` (253) and adds one module; none
  is on `inputs/ceilings.md` (`hard.py`, `pydantic_split.py`, `lock.py`, `steps.py` are, and are
  not edited). Each stays under 300.
- Evidence: `module-size-and-layers/inputs/ceilings.md`; `wc -l` at `b57109fbb`.
- → DEC-8

## Round 2: risks and what the EPIC must prove

### Q-14 What outside this work could change under it?
- Options: (a) a parallel change edits the same files: `generic-api-client-types` edits `hard.py`
  (not edited here), `module-size-and-layers` stage 1 adds the size guard; we rebase and re-count;
  (b) ignore.
- **Recommended (a)** → RISK-1.

### Q-15 Who is hurt if the IRI check refuses an existing project, and how badly?
- Options: (a) refuse at once, named in the CHANGELOG as breaking (0.x minor); (b) warn for one
  release, then refuse.
- **Recommended (a)**: zero hits in the toolkit and the first consumer; a warning nobody reads
  leaves the ambiguity in stored graphs. → RISK-2.

### Q-16 What if a reset is used on a project that keeps data without migration files?
- Options: (a) accept: printed, recorded, documented consequence; runtime detection is a no-go;
  (b) add a runtime check of a lock fingerprint against each database.
- **Recommended (a)**: (b) is a new capability of `rp-schema-migrations` (LARGE). → RISK-3.

### Q-17 What if a converted module's `python_package` differs from its target's package?
- Options: (a) rely on the existing import check after generation (it fails naming the module);
  (b) a new hard rule comparing every module's package with the project's targets.
- **Recommended (a)**: the import check exists (`checks/importable.py`); (b) cannot work for a
  run built from flags (one target). → error matrix E-3.

### Q-18 The test-scenario interview: what must the EPIC prove?
- Proposed, one scenario each (`features/generation_across_targets.feature`):
  1. a value target holds a converted domain class, imported, not generated again (#648 repro);
  2. without the key the converter writes as before; a key that is not a dotted name is a usage
     error;
  3. two value targets with one class IRI are refused, nothing written (#649 repro);
  4. a module shared by two targets counts once;
  5. a slot in one target and an enum value's meaning in another are refused;
  6. two slots of one IRI and one range, different names, in two targets pass;
  7. two slots of one IRI and different ranges are refused;
  8. a technical module's clash is not counted;
  9. a rename at the same version is refused without the flag (as today);
  10. with `--reset-lock` it passes and the lock records the accepted change;
  11. a later plain run keeps the record; a raised version drops it;
  12. `--reset-lock` with nothing refused writes the same lock as a plain run;
  13. `--reset-lock` refused with a migration file, at a raised version, and with `--check`.
- **Recommended**: all thirteen; the owner signs them off.

## The owner's answers

2026-12-01, the owner: "all as recommended". DEC-1 to DEC-8, RISK-1 to RISK-7, Q-10 (c) and the
scenarios, each as the planner recommended.
