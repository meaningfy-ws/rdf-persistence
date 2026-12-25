# `fermut` trial (task 5.2, DEC-8), 2026-12-24

**Tool chosen: `mutmut` alone. `fermut` is not chosen.** Both tools made mutants on the lines and the
run completed, but they do not leave the same survivors by line. Task 5.3 is "not chosen".

## Run

Merge base: `250713467`, the first parent of PR #1224's merge (`6cc434e04`), the last `develop`
commit before this change touched `rdf_persistence/access`.

```
RP_WIDE_RUN=1 PYTEST_ADDOPTS="-p no:rdf_persistence_generation.testkit.freshness -p no:randomly" \
  uv run --with fermut==0.10.0 fermut run --no-cache --no-history --no-coverage --no-fail \
  rdf_persistence/access --tests tests/unit/access --diff-only 250713467 \
  --jobs 3 --baseline-timeout 900 --json temp/fermut.json
```

The two environment settings turn off the wide-run guard and the freshness check, either of which
would stop pytest and make mutants look killed. The unmutated baseline was green. About 21 minutes.

`mutmut` 3.8.1: the results of the full run (`setup.cfg` selection) for the 25 functions that hold a
changed line, keeping the mutants whose own line is a changed one.

| Tool | Mutants on the changed lines | Killed | Survived |
|---|---|---|---|
| `fermut` | 86 | 28 | 58 |
| `mutmut` | 110 | 100 | 10 |

## Survivors of `fermut` (58)

Paths are under `rdf_persistence/access/services/`. "Contract six" is `arg-to-none`,
`constant-replace`, `keyword-arg-drop`, `remove-decorator`, `string-sentinel`, `string-to-empty`.

| Line | Survivors |
|---|---|
| `access.py:102`, `:103`, `:177` | contract six on each |
| `access.py:155` | `remove-decorator` |
| `access.py:157` | `arg-to-none`, `keyword-arg-drop`, `string-sentinel`, `string-to-empty` |
| `access.py:158` | `constant-replace` |
| `policy.py:131`, `:164`, `:165`, `:191`, `:204` | contract six on each |
| `access_contracts.py:61`, `:62` | `bool-op-swap` |
| `policy_contracts.py:25` | `bool-op-swap` |
| `role_questions.py:33` | `keyword-arg-drop` |

## Survivors of `mutmut` (10)

| Line | Mutant |
|---|---|
| `access_contracts.py:39` | `x_no_prohibition_applies__mutmut_3` |
| `access_contracts.py:60` | `x_a_grant_or_role_permits__mutmut_19` |
| `access_contracts.py:61` | `x_a_grant_or_role_permits__mutmut_18` |
| `agent_ceilings.py:18` | `AgentCeilings.ceiling_of__mutmut_3`, `__mutmut_5` |
| `policy_contracts.py:25` | `x_agent_is_listed_for__mutmut_7` |
| `policy_contracts.py:41` | `x_no_prohibition_applies_to_the_verb__mutmut_1`, `__mutmut_4`, `__mutmut_5` |
| `role_questions.py:33` | `RoleQuestions.roles__mutmut_8` |

## Reading

- Common survivor lines: `access_contracts.py:61`, `policy_contracts.py:25`, `role_questions.py:33`.
- 54 of the 58 `fermut` survivors sit on contract decorator lines, which `mutmut` does not mutate.
- `fermut` ran `tests/unit/access` only; `mutmut` picks tests from the whole selection. The verdict
  does not depend on it: `mutmut` cannot make the decorator mutants.
- The bodies moved by DEC-15 are not changed lines in git's diff, so neither count includes them
  except where a line of them changed.
