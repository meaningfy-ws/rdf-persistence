# Clarity gate of assignee-release-hardening

PLAN = `design.md` + `tasks.md`, with the spec deltas and `features/assignee_release_hardening.feature`.

- run 0 (planner self-check), 2026-11-28, 8.9/10. Not a gate run; a fresh reviewer gates next.
  Rubric: actionability 9 (every D-n names files, calls and order); specificity 9 (the caught
  exceptions, the span name and status, the start-up condition are explicit); consistency 9 (DEC
  in the EPIC, D in the PLAN, each said once); structure 9 (tables for D-4, D-9, the error
  matrix, the tests); disambiguation 8.5 (tenant states, paths and refusals are enumerated; the
  exact test-file name for T14 is left to the builder as "the listing test file holding
  `BadQuery` cases"); reference clarity 9 (line-anchored code facts, `design.md#d-n` per task).
  Known gaps: `design.md` is above the MEDIUM byte budget (12 288); the scenario "a role dropped by
  a migration" is proven by two unit tests jointly, not one end-to-end start-up.

Accepted gaps (`DEC-` ids): none.

- run 1 (fresh reviewer), 2026-11-29, 8.7/10, fail
  Rubric: actionability 9, specificity 8.5, consistency 8.5, structure 9, disambiguation 8,
  reference clarity 9. Checked and sound: the only package caller of `Tenancy.set_grants` is the
  route; `migrate_shared` is the only `grants=True` caller of `migrate_database`; the only caller
  of `Collaboration.release_unreadable` is `kit.release_assignees`; `TenantState` is `active` |
  `deleting`; `tenancy.behind`, `tenancy.toolkit`, `FakeStore.after_read`/`on`, `traced`, the
  `ruff.toml` lines and the listing check are as cited.
  1. D-4/DEC-5 miss two per-root refusals the commit can raise: pydantic `ValidationError`
     (`run_aggregate_validators` passes it through as a 422, `aggregate_validators.py` l.470-499)
     and `InvalidIri` (`Session.replace_graph` Raises; `write_guards.py` l.331). As written they
     abort the whole tenant's release. Fix: add both to the "leave" row of D-4, DEC-5 and the
     spec sentence; a T3 case for `ValidationError`. Say whether `KeyConflict` (a `Conflict`)
     is retried or left at once.
  2. A schema without `rp_workflow`: `kit.workflows` is never `None` (`Workflows.from_files(())`),
     so `release_unreadable` raises `LookupError` (`_require_module`); D-1 then logs an ERROR with
     traceback on every grants change and D-3 one per tenant. Fix: D-2 returns at once when
     `self.view.get_class("Assignment") is None`; an error-matrix row; a T6 case.
  3. `migrate_shared` raising after a `grant_roles` migration committed (a later migration of the
     chain, or the application database, fails): the start-up stops, the next finds nothing
     pending, nothing is released. Not RISK-3 (crash after `migrate_shared`). Fix: an error-matrix
     row and RISK-3 widened, accepted or handled.
  4. D-7 omits `howto/workflow.adoc` l.434-437 ("Only that route releases. A migration that ...
     releases nothing"), false after D-3. Fix: name that bullet's rewrite in D-7 and task 1.7.
  5. Error-matrix row "forged `CallerAccess`: impossible, no public call takes one" is untrue:
     `Assignments.release_unreadable(record)` stays public and importable; T7 pins in-package
     callers only. Fix: drop the parameter (use `self._access`, which D-2 already passes) or
     reword the row.
  6. T7 extends `test_private_transaction_pieces.py`, whose `DEFINED_IN` is `session.py`;
     `release_unreadable` is defined in `assignments.py`. Fix: say T7 is its own test function
     with its own defining file.
  7. T6 "a `deleting` tenant is left" names no set-up: `Tenancy.delete` finishes the deletion at
     once. Fix: name it (a failing `drop_dataset` through `FakeStore.on`, leaving the record
     `deleting`).

  gaps 1-7 folded in by the planner, 2026-11-29; accepted by the lead under R-0005 (no re-run)
