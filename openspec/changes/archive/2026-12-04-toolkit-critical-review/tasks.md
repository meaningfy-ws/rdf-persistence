> Derives from: EPIC `toolkit-critical-review` (proposal.md). Decisions: DEC-1 to DEC-18 (proposal.md), D-1 to D-13 (design.md).

Every task names who does it (lead, a member of D-5, or the owner) and what proves it done. No task
changes code, tests, living specs or docs pages (No-gos). Members write only the files D-1 gives
them. Every stage ends with `handover.md` updated; the next stage starts a fresh session in the
worktree from it (D-13).

## 1. Ready (lead, the owner)

- [x] 1.1 The owner says yes to the gated PLAN; commit the EPIC, the PLAN, `inputs/`, `evidence/`
  and the rule changes (P-0052, P-0053, P-0032); `make check-spec-docs` once; open PR 1 (D-11).
  Done: PR 1 open, check green. (Done as #748, merged before this session.)
- [x] 1.2 Write `analysis/README.md`: the finding format (D-2), the severity scale (D-3), the
  catalogue format (D-4), the file index (D-1), the feature areas (D-8). Done: every column and
  status of D-2 to D-4 appears with one example.
- [x] 1.3 Start the session in the worktree; `make reindex` there; check the analysed code's last
  commit is `1431881bb` and the index reports it (D-13). Done: both recorded in `handover.md`.
- [x] 1.4 Lead (S-7, was the owner's): copy MWBv2's `.qea` at `088c5ca7`, emptied of its model
  content, to `analysis/model/target.qea` (D-9). Not blocking until task 4.3.

## 2. Stage A: code, baseline, landscape (M1 to M4 in parallel, then V1)

- [x] 2.1 Brief and dispatch M1 (P1, library core and its testkit, blind) →
  `p1-code-library.md`, `catalogue-rows-p1a.md`. Done: both files exist, every finding and row in
  [D-2](design.md#d-2-finding-format) and [D-4](design.md#d-4-the-catalogue) format, the report
  lists the folders read.
- [x] 2.2 Brief and dispatch M2 (P1, API and generator, blind; follows endpoints into the library,
  RISK-5) → `p1-code-api-generator.md`, `catalogue-rows-p1b.md`. Done: as 2.1.
- [x] 2.3 Brief and dispatch M3 (P0, [D-6](design.md#d-6-p0-metrics)) → `p0-baseline.md`. Done:
  every metric of D-6 with the command or source that produced it.
- [x] 2.4 Brief and dispatch M4 (P4, [D-7](design.md#d-7-p4-scope), dated primary sources) →
  `p4-landscape.md` with the feature matrix over D-8's areas and the docs benchmark. Done: every
  product and standard of D-7 has a matrix row, every claim a source, version and date or
  `unverified`.
- [x] 2.5 Read the four reports: the folders M1 and M2 read (no `openspec/`, `docs/`, tests), no
  test lane run, every finding in D-2's format. Done: each report accepted, or its member
  re-briefed once by SendMessage.
- [x] 2.6 Dispatch V1 over the four documents (D-12) → `verification/stage-A.md`; one fix pass
  where a document fails; the lead re-checks the fixed items. Done: each document accepted.
- [x] 2.7 Write the stage A summary for the owner (one page per pass, top findings, anything
  unexpected) and `handover.md`; `make check-spec-docs`; commit; PR 2 after the owner's yes.

## 3. Stage B: catalogue, history, declared, docs (lead, then M3, M4, M5 in parallel, then V2)

- [x] 3.1 Merge `catalogue-rows-p1a.md` and `catalogue-rows-p1b.md` into
  `requirements-catalogue.md`, keyed by id, matching cross-package rows by symbol (RISK-5). Done:
  no duplicate id, every row with evidence.
- [x] 3.2 SendMessage M3 → `p2-history.md`: intent, decisions, dropped scope and drift across the
  123 archived changes, each drift citing the change and the code. Done: every archived change
  read, every finding in D-2 format.
- [x] 3.3 Brief and dispatch M5 → `p3-declared.md`: every `rp-*` requirement found or not in the
  catalogue, each P1 claim confirmed or refuted (RISK-2), and the catalogue's status column (D-4).
  Done: all 341 requirements of the 27 specs appear in the catalogue.
- [x] 3.4 SendMessage M4 → `docs-inventory.md`: every docs page, its Diátaxis quadrant, its
  `:page-revised:` date, and the code it describes. Done: all 89 pages under
  `docs/modules/ROOT/pages/` listed (nav and partials excluded).
- [x] 3.5 Dispatch V2 over the three documents and ten catalogue rows (D-12) →
  `verification/stage-B.md`; one fix pass where one fails; the lead re-checks the fixed items.
- [x] 3.6 Write the stage B summary (status counts per capability, RISK-6) and `handover.md`;
  `make check-spec-docs`; commit; PR 3 after the owner's yes.

## 4. Stage C: target, tests, generate or configure (lead, M6, the owner, then V3)

- [x] 4.1 Draft the target concept list over D-8's areas from the catalogue and `p4-landscape.md`,
  and the 5 to 8 user stories of the invented application
  ([D-10](design.md#d-10-the-invented-application)); the owner confirms the stories. Done: every
  D-8 area has at least one concept, the stories confirmed in `p5-target.md`.
- [x] 4.2 Brief and dispatch M6 (P7, DEC-16), running beside 4.3 to 4.5 →
  `p7-maintainability-tests.md`: splits and merges with evidence, redundant tests mapped through
  `scenario-map.csv`, what could be generated or configured instead of hand-written, and a run
  strategy with its expected effect on full runs. Done: the three DEC-16 questions answered, each
  finding in D-2 format.
- [x] 4.3 Write `model/target_prefixes.yaml`; write the concepts into a working copy of
  `target.qea` (script in `temp/`, rows modelled on EA-written rows, D-9); read it back with
  `rp-uml2linkml --check` into `model/target.yaml`; check the diff; generate the Mermaid view into
  `model/target.md`. Done: clean read-back as D-9 defines it.
- [ ] 4.4 Owner: open the copy in EA, run the Project Integrity Check, revise. The lead reads it back
  again and replaces `target.qea`. Done as D-9 defines it. If no revision comes before 4.6, record
  it and go on with `target.yaml` (error matrix).
  Recorded 2026-12-03: the owner has not yet checked the copy in EA; stage C goes on with the
  current read-back. Open as an owner item until the EA revision is read back.
- [x] 4.5 Walk each user story through the target and today's toolkit, step by step (D-10), and
  through the API surfaces in DEC-13's order → `p5-target.md` with the gap list as findings.
- [x] 4.6 Read MWBv2 at `3adb83ce` (its models, what it generates, what it writes by hand, its
  `frontend/`) and write `p6-generate-or-configure.md`: two or three options from full generation
  to run-time configuration over W3C standards, each assessed for MWBv2 and for this toolkit's
  own code (DEC-14), with a recommendation. Done: two or three options, each assessed twice, one
  recommendation, every claim with evidence.
- [x] 4.7 Dispatch V3 over `p5-target.md`, `p6-generate-or-configure.md` and
  `p7-maintainability-tests.md` (D-12) → `verification/stage-C.md`; one fix pass where one fails;
  the lead re-checks the fixed items.
- [x] 4.8 The owner decides P6 on the verified paper. Done: the decision recorded in the paper.
- [x] 4.9 Write the stage C summary and `handover.md`; `make check-spec-docs`; commit (the `.qea`
  included); PR 4 after the owner's yes.

## 5. Stage D: synthesis (lead, the owner)

- [x] 5.1 Write `p8-synthesis.md`: findings ranked by value, cost and risk (D-2, D-3); the backlog
  of follow-up EPICs, each with its size, why, the findings it answers, MWBv2 cost and its place in
  the order (dependencies first, then value); the docs restructure (DEC-15) from
  `docs-inventory.md` and the benchmark.
- [x] 5.2 The owner approves, edits or cuts the backlog and the docs restructure. Done: decisions
  recorded in `p8-synthesis.md`.
- [x] 5.3 Reconcile `proposal.md` with what was produced (P-0004); leave a todo for each open issue
  in this `tasks.md` (R-0012, the owner's vault rulebook); `make check-spec-docs`; commit; PR 5 after the owner's yes.
- [x] 5.4 After PR 5 merges, archive the change (`spec-stewardship`; `skip_specs`, so no spec sync).

## Open issues (todos, R-0012)

Left open when this change closes; each names who acts and why. The questions Q-01 to Q-27 are
stated in full, with options and a recommendation, in `analysis/p8-synthesis.md` § Open questions;
the owner decided (5.2) to settle each when the backlog EPIC named here is shaped.

- [ ] Owner: check `analysis/model/target.qea` in EA (task 4.4, Q-26), then the lead re-reads it
  with `rp-uml2linkml --check` and regenerates `target*.yaml` and `target.md`. Why: DEC-5's owner
  revision of the target model has not happened.
- [ ] Lead: shape the backlog EPICs in the approved order, first B1, B2 and B15 in parallel
  (`analysis/p8-synthesis.md` § Backlog). Why: the backlog is proposed, not opened (No-gos).
- [ ] B1 shaping: Q-01 who may create a tenant; Q-14 where the generator test lane runs; Q-17
  diagnose the nightly timeout first. Why: B1 fixes the tenant-creation hole and the red nightly.
- [ ] B2 shaping: Q-04 422 or 400 on a bad prefix body; Q-05 drop or plan typed query fields;
  Q-06 status for requirements met by a document; Q-07 keep, rename or archive `soa-review`; Q-16
  generate the scenario map from test markers. Why: each is a record or spec decision.
- [ ] B3 shaping: Q-10 the test reductions R-1, R-2, R-5, R-7, S3, S7; Q-11 feature or unit side
  for doubly proven scenarios; Q-12 container-test twins; Q-13 runner minutes for shards; Q-15 a
  cached selection seed. Why: they set the test-speed EPIC's scope.
- [ ] B5 shaping: Q-20 SHACL validation in the core; Q-21 delete events and stream guarantees;
  Q-27 `fine-grained-access` on the core enforcement point. Why: they set where enforcement lives.
- [ ] B6 shaping: Q-25 fill the MWBv2 cost cells marked unverified (read MWBv2 at `3adb83ce`).
  Why: route replacement cost for MWBv2 is not measured.
- [ ] B10 shaping: Q-02 which file is master on the EA-first path. Why: it decides the drift check.
- [ ] B12 shaping: Q-23 how a consumer extends a toolkit class; Q-24 tenant as a first-class
  concept. Why: they set the extension mechanism.
- [ ] B13 shaping: Q-22 text search only or vector too. Why: it sizes the search EPIC.
- [ ] B14 shaping: Q-18 test-control tooling as an optional extra; Q-19 same-id restore or store
  move. Why: packaging and tenant handling.
- [ ] B15 shaping: Q-09 where release and upgrade notes go (Q-08 decided with D-Q1). Why: it
  places the upgrade page.
- [ ] Lead, no decision needed: mark DEC-21 superseded (F-P2-004); cite decisions as
  `<change-id> DEC-n` and name reversals (F-P2-006, F-P2-007); spec capabilities as the key with P1
  names as aliases (F-P1A-029, F-P3-009); measure MWBv2's generic page share inside B11
  (F-P6-004). Why: D4 found them; they go into B2 and B11 when shaped.

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 (lead, S-7) · [x] 2.1 · [x] 2.2 ·
  [x] 2.3 · [x] 2.4 (2.1 to 2.4 in parallel) · [x] 2.5 · [x] 2.6 · [x] 2.7 · [x] 3.1 · [x] 3.2 ·
  [x] 3.3 · [x] 3.4 (3.2 to 3.4 in parallel) · [x] 3.5 · [x] 3.6 · [x] 4.1 · [x] 4.2 · [x] 4.3 ·
  [ ] 4.4 (owner, open todo) · [x] 4.5 · [x] 4.6 (4.2 beside 4.3 to 4.6) · [x] 4.7 · [x] 4.8 ·
  [x] 4.9 · [x] 5.1 · [x] 5.2 · [x] 5.3 · [x] 5.4

## Verification

Each stage: [D-12](design.md#d-12-pass-check) and [D-11](design.md#d-11-commits-and-prs); the
whole change: tasks 3.3, 4.4, 4.8 and 5.2 done, and `openspec validate toolkit-critical-review
--strict` green.
