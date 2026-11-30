<!-- Parents: issues #537 (the importable check's mypy cache grows without bound) and #534
     (test_sparql's "too long for the parser" test depends on test order). -->

# EPIC: the type check's cache stays bounded, and the pattern length limit is explicit

## Appetite

**TINY.** Two small bugs, one module each: `rdf_persistence_generation/checks/importable.py`
(#537) and `rdf_persistence/core/domain/sparql.py` (#534), each with its test.

## Why

- **#537.** The generator's type check keeps mypy's cache under
  `user_cache_path("rp-generate-mypy") / sha256(base.resolve())[:16]`. The key is the checked
  folder, so each worktree and each temporary folder a generation run checks (every generator test
  that type-checks) adds a cache folder of some megabytes, and nothing removes one. On a developer
  machine it reached 7,855 folders and 129 GB and filled the disk.
- **#534.** `checked_group` refuses a pattern as too long only because rdflib's pyparsing grammar
  reaches Python's recursion limit (about a hundred triples at the default limit). A test that
  raised the limit earlier in the same worker (hypothesis does while a property test runs) lets
  the 400-triple pattern parse, and
  `test_a_pattern_too_long_for_the_parser_is_refused_with_the_advice_to_split` fails with
  `DID NOT RAISE`. The product's answer depends on the ambient limit, not only the test's.

## Solution outline

- **#537.** One cache per git repository, keyed on its git common dir, shared by all its
  worktrees; a base outside any git repository (a temporary folder) gets a throw-away cache that
  is removed when the check ends.
- **#534.** `checked_group` counts the triple patterns of the parsed text and refuses more than
  a named constant, `MAX_TRIPLE_PATTERNS`, set below the point where the parser fails at the
  default limit. A text the parser cannot read at all is still refused with the same advice. The
  test pins the outcome under the default and a raised recursion limit.

## Key decisions

- **DEC-1 (#537): key on the git common dir, throw away a cache outside git.** Reason: the bound is
  then structural (one folder per repository on the machine), the cache still warms across
  `make generate` runs and worktrees, and the temporary folders, the source of the thousands, leave
  nothing. Rejected: pruning entries older than N days (a day of generator tests still writes
  hundreds of folders, several GB, and the bound depends on N); a throw-away cache for every run
  (every `make generate` pays a cold mypy run).
- **DEC-2 (#534): count the triples, refuse above a named constant.** Reason: the outcome is
  the same at any recursion limit and any stack depth for every pattern above the constant.
  Rejected: parsing under a fixed `sys.setrecursionlimit` scope (process-global, not thread-safe,
  and the outcome still depends on the caller's stack depth).

## Rabbit-holes

- Counting triples in the text before parsing: literals and IRIs may hold `.` and `;`. The count
  reads the parse tree.

## No-gos

- Removing the cache folders older versions left behind (the developer removes them by hand
  once; tasks.md carries the note).
- Any change to rdflib's parser or to the recursion limit.

---

## What Changes

- `rdf_persistence_generation/checks/importable.py`: `_cache_dir` becomes the context manager
  `_mypy_cache`, with `_repository` asking git for the common git folder; the regenerated
  manifests follow (commit 4fca0ff4).
- `rdf_persistence/core/domain/sparql.py`: `MAX_TRIPLE_PATTERNS = 64` and `_triple_patterns`,
  checked in `checked_group` before the other checks of the tree (commit d42b4c4d).
- `docs/modules/ROOT/pages/howto/migrate.adoc`: the limit is stated as the number.
- Tests: `tests/generator/unit/test_mypy_cache.py` (new), `tests/unit/core/test_sparql.py`.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-developer-checks`: "The checks give the same answer on every run" gains the scenario "the
  pattern length test after a raised recursion limit".
- `rp-generation`: gains the requirement "The type check's cache stays bounded".

## Impact

- Code: two modules. Docs: one sentence of the migration how-to. A migration step whose pattern
  has more than `MAX_TRIPLE_PATTERNS` triple patterns and parsed before (a template, which the
  parser reads deeper) is now refused: the how-to already said "more than about a hundred".
