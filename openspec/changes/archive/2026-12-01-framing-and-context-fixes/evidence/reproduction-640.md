# #640 reproduced: pyld's shared caches race in worker threads

Systematic debugging, phase 1 (reproduce) and 2 (root cause). Probes run by the planner on
2026-12-01 in this worktree with `uv run python` (CPython 3.13.11, GIL enabled, pyld 3.3.0,
cachetools 7.2.8, as `uv.lock` pins them). The probe scripts are throw-away and were not committed:
`temp/probe_640.py`, `temp/probe_640_reliable.py`, `temp/probe_640_locked_cache.py`,
`temp/probe_640_loop_wait.py`, `temp/probe_640_documents.py`.

## Root cause (read in the installed source)

- pyld keeps three shared, unlocked `cachetools.LRUCache`s: `_resolved_context_cache` (100,
  `pyld/jsonld.py` l.162), `_inverse_context_cache` (20, l.164), and one per `ResolvedContext`
  (10, `pyld/resolved_context.py` l.25), the latter shared through the first.
- `LRUCache.__setitem__` evicts with `popitem`: it reads the oldest key, then the value
  (`cachetools/__init__.py` l.316-324). Two threads inserting into a full cache pick the same
  oldest key; the second finds it gone and `__missing__` raises `KeyError(<uuid>)`, the trace of
  #640. A thread iterating the order while another mutates it raises
  `RuntimeError: OrderedDict mutated during iteration`.
- An entry is added per *active context*: every scoped context (an enum slot's `@context`, a
  type-scoped term) is one. A schema with more than 20 of them evicts on every listing; the toy
  schema has fewer, which is why the toolkit's own tests never saw it.
- pyld 3.3.0 is the latest release on PyPI (2026-12-01) and has no lock, no option and no hook for
  its caches (`grep -n "thread\|Lock" pyld/*.py`: nothing).
- The toolkit calls pyld from worker threads in three places: `Documents.frame` (via `render` and
  `framed_body`), `triples_of` (via `Documents._triples` and `loading._parse`), and on the event
  loop in two (`Documents.expand_iri`, `Documents._unknown`).

## Reproduction (pyld alone, 8 threads × 50 frames, 40 distinct contexts, 10 runs each)

| Case | Runs red | Mean run |
|---|---|---|
| one context, default switch interval | 0/10 | 0.146 s |
| 40 contexts, default switch interval | 0/10 | 0.145 s |
| 40 contexts, switch interval 1e-6 | 4/10 (`KeyError: '<uuid>'` ×2, `RuntimeError: OrderedDict mutated during iteration` ×3) | 0.136 s |
| 40 contexts, switch 1e-6, one lock around each call | 0/10 | 0.180 s |
| one thread, 400 frames | n/a | 0.157 s |

## Reliable red: shrink pyld's caches (20 runs each)

| Case | Runs red | Mean run |
|---|---|---|
| caches `maxsize=2`, 8 × 50, switch 1e-6 | 19/20 | 0.045 s |
| caches `maxsize=2`, 8 × 200, default switch | 20/20 | 0.048 s |
| caches `maxsize=2`, 8 × 200, one lock | 0/20 | 0.661 s |
| **toolkit seam**: `Documents.frame` on the toy book, caches `maxsize=2`, 8 × 50, barrier start | **20/20** (`KeyError`) | ~0.2 s |
| **toolkit seam**: `triples_of` on the toy book body, caches `maxsize=2` | **20/20** | ~0.2 s |
| the same two, caches at pyld's sizes | 0/20 | ~0.2 s |

Shrinking the caches to 2 entries makes every insert evict, so the race window opens on almost
every call: the toolkit's own seams go red 20 times in 20 with no switch-interval trick.

## The committed race test (task 1.1, 2026-12-01)

T2 (`tests/unit/api/test_documents_threads.py`): `Documents.frame` on the toy book, a fresh
`Documents`, caches `maxsize=2`, 8 threads × 50 calls on a barrier, on unchanged code.

| Harness | Runs red | Time |
|---|---|---|
| T2 `frame`, 50 calls (builder, then lead) | 19/20 (10/10, 9/10): `KeyError` (uuid, `LRUCache is empty`), `StopIteration`, wrapped in `JsonLdError` | 0.3 to 2 s |
| T2 `frame`, 100 calls (lead) | 9/10 | 2.6 to 5.3 s |
| T1 `triples_of`, 50 calls | 1/10: dropped (owner) | 0.1 to 1.8 s |
| T2 `framed_body`, 50 calls | 2/10: dropped (owner) | 5.1 to 5.6 s |

The owner accepted 19/20 at 50 calls (2026-12-01): the race reproduces as the probe did; green
after the lock is deterministic.

## Options measured

| Option | Red | Cost in the probe |
|---|---|---|
| one module lock around each pyld call | 0/20 | 8 threads: 0.181 s vs 0.145 s unlocked, 0.157 s one thread |
| a locked `LRUCache` subclass patched into pyld's three caches | 0/20 | 1.19 s (`maxsize=2`), 0.82 s (`maxsize=20`): lock convoy on every cache read |
| the event loop's own pyld calls wait for the module lock | n/a | 200 waits behind 8 framing workers: median 2.14 ms, p95 8.22 ms, max 19.10 ms (probe frames take 0.24 ms each) |

Under the GIL pyld (pure Python) gains no CPU parallelism from threads, so one lock costs only the
hand-over between threads; the locked caches cost a hand-over per cache read.
