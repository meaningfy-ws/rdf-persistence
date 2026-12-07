# Hand-over: fine-grained-access, after stage 1

## Done

Stage 1 (slot rules and filtered reads), PR #930 of branch `feat/fine-grained-access-1`, rebased
on develop `874f18e49` (#862, B7 2a and the fixes #926 to #929 merged). `make check-all` was green on
`2ce5d5105`:
- unit: 12,029 passed, coverage 96.60 %
- feature: 446 passed, coverage 77.58 %
- generator: 2,909 passed, coverage 97.45 %
- typed client: 6 passed

`detect_changes` against develop rated the stage critical, because of the `get_graph` re-point and
the module splits. Every file it named is in the stage's own diff. Tester:
one finding (ORPHAN-LEAK), fixed. Review L2+L3 and the security lens: no Critical; four findings
were raised to Critical by the lead and fixed (DD-14), the rest are under the floor (DD-15).
Checker: 23 of 25 met at its pass, and both partial items are now closed. The result lines are in
the PR body.

- The policy file declares `slots:` (`SlotRule`: class, slot, reader and modifier roles).
  `SlotRules.of` resolves them per class and its descendants at kit start. It refuses an unknown
  class or slot, an identifier, a unique-key slot, an `ifabsent` slot and conflicting roles.
- `AccessPolicy.with_slot_rules(view)` is called in `kit_wiring.py`. A policy that declares slots
  and is never resolved refuses its first slot question (fail closed).
- Reads:
  - `Session.get_graph` is the caller's view (`CallerGuard.visible`); `Session.stored_graph` is
    the toolkit's internal read.
  - The catalogue filters each item (`visible_in_listing`) and refuses a filter, `via` or sort on
    a hidden slot.
  - Referrer rows, `root_values` and `root_texts` drop hidden predicates.
  - `collections_of` skips a rule on a hidden slot.
  - `members` hides a hidden `has_part`.
- Internal reads use `stored_graph`, `stored_root_values` or `_stored_collection`:
  - `aggregates.py`: `_replace_class`, `_stored_model`, `replace`, `remove`, `_apply`;
  - `file_removal.py`;
  - `UnitOfWork._stored_version_if_equal`;
  - `Transaction._keep_pointer`;
  - `ReferenceCollections.delete_cascade`;
  - collaboration's assignments, transitions, discussion and `_alike_nested_versions`.
- Modules split by concern in stage 1: `hidden_statements.py` (out of `guard.py`),
  `slot_policy.py` and `agent_ceilings.py` (out of `policy.py`), and `key_reads.py` (out of
  `aggregate_reads.py`).
- Feature: `tests/feature/protected_slots_read.feature`, run through REST and `kit.caller_session`.

## Decided since the PLAN

DD-1 to DD-15 (design.md, Delivery decisions).
- DD-3: every internal read moves in stage 1, by the owner's answer.
- DD-11: the 1.3a / 1.4 / 1.3b split around B6 stage 3 and #862.
- DD-14: the findings fixed.
- DD-15: the findings under the floor.

## Open

- **2.2 edits a generation input** (`CommitChange.triples` in `rp_persistence_services.yaml`, DD-8).
  Brief its builder in an own worktree with `make generate`. Its file list names
  `access/services/guard.py`, but the graph helpers now live in `hidden_statements.py`. Put
  `require_commit`'s slot check where its concern sits, and keep `guard.py` under 300 lines.
- **2.1's `completed` sits beside `stored_graph`** in `session.py`, whose size ceiling is now 652.
  Either split `Session` first or raise the ceiling with a reason (open issue in tasks.md).
- **Under the floor, for stage 2** (DD-15):
  - Fold `refuses_predicate` into `refused_slot` (the port overlaps).
  - Security N2: a hidden part's IRI in a PUT body gets no 422 (an existence oracle). `completed`
    should close it; add the case to 2.1's table.
  - `graphs_with` is unfiltered: never a surface source.
- **Brief every builder explicitly:**
  - a new module needs a `tests/unit/layout_table.py` row;
  - a new public name needs `make refresh-surface`, and then a check that it rewrote only that
    name, because it rewrote 5 unrelated paths in stage 1;
  - a model change needs `make refresh-snapshot`;
  - a new test needs `make scenario-map`;
  - hand-written dataclasses are refused: use the generated models.
- **Generator bootstrap** (tasks.md open issue): a class added to `rp_access.yaml` and imported in
  `policy_file.py` in one change makes `rp-generate` fail. Stub it for one run, or file a generator
  issue.
- GitNexus: query by the worktree path, not the name `rdf-persistence`.

## Next

Stage 2 (writes), wave A: 2.1 ∥ 2.2. Read first:
- tasks.md § 2 with its TC tables;
- design.md D-5, D-6, DD-8, DD-14 and DD-15;
- `persistence/services/session.py` (`stored_graph`), `api/services/aggregates.py` and
  `access/services/hidden_statements.py`.

## Prompt

Act as the team lead. Deliver stage 2 of openspec/changes/fine-grained-access from handover.md.
