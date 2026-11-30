# Design: test-and-cache-hygiene

> Derives from: EPIC `test-and-cache-hygiene` (proposal.md, DEC-1, DEC-2). Issues #537, #534.

## Context

- `importable._mypy` passes `--cache-dir _cache_dir(base)`, with
  `_cache_dir(base) = user_cache_path("rp-generate-mypy") / sha256(str(base.resolve()))[:16]`.
  Each generator test that type-checks runs on its own `tmp_path`, so each adds a folder.
- `sparql.checked_group` parses `ASK { text }` or `INSERT { text } WHERE {}` with rdflib and turns
  a `RecursionError` (or pyparsing's `TypeError` near the limit) into `SparqlError(_TOO_LONG)`.
  Measured at the default limit 1000, from a shallow stack: a where pattern of 80 triples parses,
  of 90 does not; a template of 120 parses. In the raw parse tree the triples sit, as flat lists
  of terms three per triple, under the `triples` key of a `TriplesBlock` (where) or `Quads`
  (template) node.

## Decisions

- **PD-1 The cache (DEC-1).** `_cache_dir(base)` becomes the context manager
  `_mypy_cache(base) -> Iterator[Path]`. It runs `git -C <base> rev-parse --path-format=absolute
  --git-common-dir`; on success it yields `user_cache_path("rp-generate-mypy") /
  sha256(<common dir>)[:16]`, kept. Otherwise (no git, or the base is in no repository) it yields
  a `tempfile.TemporaryDirectory(prefix="rp-generate-mypy-")`, removed on exit. `_mypy` runs mypy
  inside it. The user's own cache folder keeps the old guarantee: no other user of a shared
  temporary folder plants a cache; a throw-away cache is created fresh with mode 0700 by
  `tempfile`.
- **PD-2 The limit (DEC-2).** `MAX_TRIPLE_PATTERNS = 64` in `sparql.py`, below the 80 a where
  pattern parses at the default limit, leaving room for a caller's stack. After parsing,
  `checked_group` counts the terms under every `triples` key of the tree, divided by three, and
  refuses more than the constant with `_TOO_LONG`. The refusal of a text the parser cannot read
  (the `RecursionError`/`TypeError` branch) stays.
- **PD-3 Spec deltas.** `rp-generation` gains "The type check's cache stays bounded";
  `rp-developer-checks` "The checks give the same answer on every run" gains one scenario.

## Test plan (R-0003: how each fix succeeds, how it fails, how it is checked)

| TC | Scenario | Succeeds when | Fails when | Tier |
|---|---|---|---|---|
| TC-1 | a base in no git repository | the cache folder exists inside the block and is gone after it, and the cache root under `XDG_CACHE_HOME` is empty | the old `_cache_dir` keeps a folder per base | generator unit (`tests/generator/unit/test_mypy_cache.py`) |
| TC-2 | a repository and its worktree | both yield the same folder under the cache root, kept after the block | the old key gives one folder per worktree | generator unit |
| TC-3 | a pattern above the limit, default and raised recursion limit | `SparqlError("too long to check")` at both limits | at the raised limit the old code parses 400 triples and returns | unit (`tests/unit/core/test_sparql.py`) |
| TC-4 | a pattern at the limit, where and template | it is accepted at both limits | the limit is set above what the parser reads at the default limit | unit |

Checked by `uv run pytest <file>` (red before each fix, green after), `make lint`, and the task
gate `make test-changed check-quality`.

## Delivery decisions

- **D-1 The cache is chosen by git, not by the folder's location (#537).** A base is a
  repository when `git rev-parse --git-common-dir` answers, whatever folder it is in; any other
  base gets the throw-away cache. So a temporary folder that holds a repository keeps one cache
  for that repository, and a missing `git` makes every check cold but never fills the disk.
- **D-2 The test of the cache moves the user's cache folder through `XDG_CACHE_HOME`** (an
  environment setting `platformdirs` reads), not by patching the module: no `# X` patch needed.
- **D-3 The red of each test was seen in two steps.** First the import of the new name
  (`_mypy_cache`, `MAX_TRIPLE_PATTERNS`) failed; then, with the name added and the old behaviour
  kept, the behaviour failed: for #537 the temporary base kept its folder and two worktrees got two
  folders; for #534 seven of twelve rows failed, among them the issue's own case (400 triple
  patterns in a where pattern at a raised limit, not refused).
- **D-4 The triple patterns are counted before the other checks of the tree**, so a pattern that is
  both too long and breaks another rule is refused as too long, at any recursion limit.
- **D-5 Spec deltas as planned (PD-3).** `rp-generation` gains a requirement; the
  `rp-developer-checks` requirement gains a scenario.
- **D-6 Task gate green, without selection data.** `make test-changed check-quality`: no seed in
  this worktree, so `test-changed` fell back to the fast lane (12251 passed, 2 xfailed, 517 s,
  after 908 s in the test queue); every quality check passed. The generator tests of the new file
  ran narrowly (3 passed); `make check-all` is the owner's, in 1.3.
- **D-7 Archived before the PR, at the owner's request.** Task 1.3 and the todo for the old cache
  folders stay open in the archived tasks.md.

## Risks

- **RISK-1 a template of more than 64 triple patterns that passed before is now refused.** The
  how-to already promised a limit of "about a hundred"; the refusal names the advice to split the
  step. Accepted.
- **RISK-2 concurrent checks of two worktrees share one cache.** mypy writes its cache files
  atomically and validates each entry against the source hash, so a shared cache can be slower
  (entries overwritten), never wrong. Accepted.
