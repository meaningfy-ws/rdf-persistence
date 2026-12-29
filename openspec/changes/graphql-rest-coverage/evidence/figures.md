# Figures of `graphql-rest-coverage`

Each figure names its method, its commit and the machine load, so that a later run can repeat it.

## Introspection answer (RISK-5)

| When | Commit | Writes and deletes | Bytes | Types | Load average (1, 5, 15 min) |
|---|---|---|---|---|---|
| Stage 1, before any change (task 1.1), 2026-12-28 | `740b4f29e` | on | **239,833** | 180 | 4.16, 2.91, 2.10 before; 4.13, 2.95, 2.13 after |
| Same run | `740b4f29e` | off | 183,175 | 134 | same |
| Stage 1, every field built (task 1.16), 2026-12-28 | `daf8a114d` | on | **253,935** | 182 | 5.78, 10.35, 10.77 before |
| Same run | `daf8a114d` | off | 193,793 | 134 | same |
| Stage 2, every field built (task 2.16), 2026-12-29 | `edafbe364` | on | **280,748** | 199 | 8.33, 14.81, 19.20 before; 7.99, 14.63, 19.12 after |
| Same run | `edafbe364` | off | 220,606 | 151 | same |
| Stage 3, every field built (task 3.9), 2026-12-29 | `c9713cbe6` | on | **286,824** | 203 | 2.97, 2.62, 3.44 before; 2.97, 2.63, 3.44 after |
| Same run | `c9713cbe6` | off | 223,309 | 153 | same |
| Stage 4, every field built (task 4.6), 2026-12-29 | `157aa9472` | on | **276,849** | 206 | 2.36, 1.68, 1.77 before; 2.36, 1.68, 1.77 after |
| Same run | `157aa9472` | off | 213,334 | 156 | same |
| Stage 5, the JSON-LD context served (task 5.6), 2026-12-29 | `53932d613` | on | **276,849** | 206 | 2.39, 2.04, 2.42 before; 2.16, 2.03, 2.40 after |
| Same run | `53932d613` | off | 213,334 | 156 | same |

- The figure to compare is the first row. It is about 2.3 % of `max_result_bytes` (10,485,760, the
  default), the limit that bounds this answer.
- Two runs gave the same bytes. The load is recorded for form: the figure is a size, not a time.
- With the query option `one_of=True` the answers are 242,623 bytes (on) and 185,233 (off).

**Method.** The toy service of the unit tests (`tests/toy_service.py`) with GraphQL on; the
standard query of graphql-core 3.3.2, `get_introspection_query()` with no option, sent by `POST` to
`{tenant}/rp-graphql` as Ada; the figure is the length of the answer's body, uncompressed. Save the
script outside the repository and run it from the worktree's root:

```sh
uptime; PYTHONPATH=. uv run --no-sync python <script>; uptime
```

```python
import asyncio

from graphql import get_introspection_query, version

from tests.scene import Scene
from tests.toy_service import ADA, ToyService
from tests.unit.api.graphql_writes import settings


async def measure(writes: bool, **options: bool) -> tuple[int, int, int]:
    toy = ToyService(toolkit=settings(writes=writes, deletes=writes))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        answer = await http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": get_introspection_query(**options)},
            headers=scene.headers(ADA),
        )
    body = answer.json()
    assert answer.status_code == 200 and "errors" not in body, answer.text[:300]
    types = len(body["data"]["__schema"]["types"])
    return len(answer.content), types, toy.kit.toolkit.graphql.max_result_bytes


async def main() -> None:
    print("graphql-core", version)
    for writes in (True, False):
        for options in ({}, {"one_of": True}):
            print(f"writes and deletes {writes}, {options}:", *await measure(writes, **options))


asyncio.run(main())
```

## Store reads of `allowed_actions` on a page of 50 (RISK-7)

Task 1.9, 2026-12-28, on `4ea9d35a5` with the change of the task. A count, not a time, so the
machine load does not matter.

| Caller | `id` | `id allowed_actions` | `id allowed_actions held_roles` |
|---|---|---|---|
| Ada, `librarian`: no role by assignment | 4 | 4 | 4 |
| Pat, `reader` and `reviewer`, a role held as an assignee only | 4 | **54** | 54 |

- One read more for each aggregate, only for a caller who holds a role by assignment; `held_roles`
  beside `allowed_actions` adds none.
- In the budget the page counts 100 aggregates with either field and 50 with neither, for every
  caller.

**Method.** The toy service of the unit tests with 50 books, none assigned (`library`, `made` and
`post` of `tests/unit/api/graphql_writes.py`; Pat's roles by `grant_role` of `tests/scene.py`), the
relay paused. Each cell is one request `{ bookPage(limit: 50) { items { <fields> } } }`: the
queries the fake store recorded (`len(store.sent("query"))`) after it less those before it, so the
reads that let the caller in count too.

## Assumptions, at `740b4f29e`

| Assumption | State | Evidence |
|---|---|---|
| A-1 | Holds | `uv run pytest tests/unit/api/test_graphql_applied.py`: 6 passed. `Mutated.cut` (`rdf_persistence/api/entrypoints/graphql_answers.py:46`) cuts an applied write's answer to id, version and type name |
| A-2 | Holds as written; not measured again | The archived `2026-12-28-graphql-applied-answer/evidence/slow-query.md` states it; no stage 1 field takes `where`, `in` or `ids` |
