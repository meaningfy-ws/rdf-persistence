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
