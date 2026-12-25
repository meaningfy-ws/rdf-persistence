# Demo: removing the denial-wins raise fails the INV-2 test (task 5.7)

Date: 2026-12-24. Run in a detached scratch worktree of `HEAD`, removed afterwards.

Change made there, in `AccessRules._require` (`rdf_persistence/access/services/access.py`):

```diff
-        if permissions.prohibited(caller, access, scope, action):
-            raise Forbidden(f"{action.value} is prohibited")
```

Command:

```sh
uv run pytest tests/unit/access/test_inv_2_denial.py
```

Failure lines (exit 1; paths shortened):

```text
E   icontract.errors.ViolationError: File rdf_persistence/access/services/access.py, line 102 in AccessRules:
E   INV-2: denial wins: no_prohibition_applies:
FAILED tests/unit/access/test_inv_2_denial.py::test_require_passes_nothing_prohibited_or_ungranted
FAILED tests/unit/access/test_inv_2_denial.py::test_decide_verb_passes_no_move_whose_action_is_prohibited
2 failed, 2 passed in 1.17s
```

# Demo at the close: all four invariants

Date: 2026-12-25. Run on `develop` at `ca57ba460` (all five stages merged), in a detached scratch
worktree, removed afterwards. Unbroken, the four `test_inv_*` files pass: 28 passed. Then one break
at a time, each followed by `uv run pytest` on that invariant's test file; every run exited 1.

| Break | Tests that failed | What named it |
|---|---|---|
| INV-1: `request_text` (`write_request.py`) joins no guard | `test_a_batch_applies_whole_or_not_at_all`, `test_a_part_changed_between_discovery_and_commit_refuses_the_removal` | the tests only (`DID NOT RAISE Conflict`), as the design expects |
| INV-2: the prohibition raise removed from `AccessRules._require` | `test_require_passes_nothing_prohibited_or_ungranted`, `test_decide_verb_passes_no_move_whose_action_is_prohibited` | `ViolationError`, "INV-2: denial wins" |
| INV-3: `within_ceiling` removed from the body of `decide` | `test_decide_passes_an_agent_only_when_listed`, `test_decide_verb_passes_an_agent_only_when_listed`, `test_an_agent_not_listed_to_modify_changes_no_assignee` (3 cases) | `ViolationError`, "INV-3: an agent does only what is listed" |
| INV-4: `check_graphs` removed from `_moved` | `test_a_moved_dump_is_refused_or_holds_only_the_new_tenants_graphs` | `ViolationError`, "INV-4: a moved dump holds only graphs minted for the new tenant" |
| INV-4: the cleanup `drop_made` removed from the restore | `test_a_restore_that_fails_at_any_step_leaves_no_tenant` (5 cases) | the test only ("no database or bucket is left") |
