EPIC: test-and-cache-hygiene (proposal.md, #537, #534). Decisions: DEC-1, DEC-2, design.md PD-1 to PD-3.

## 1. One stage — branch `fix/test-and-cache-hygiene`, one PR

- [x] 1.1 **generator unit: the bounded cache** (4fca0ff4) — PD-1, TC-1, TC-2. Test first in
  `tests/generator/unit/test_mypy_cache.py`, then `_mypy_cache` in
  `rdf_persistence_generation/checks/importable.py`; `make generate` (the generator package is an
  input of the manifests). Accept: the test failed before the fix and passes after; task gate
  green.
- [x] 1.2 **unit: the explicit pattern limit** (d42b4c4d) — PD-2, TC-3, TC-4. Test first in
  `tests/unit/core/test_sparql.py`, then `MAX_TRIPLE_PATTERNS` in
  `rdf_persistence/core/domain/sparql.py`; the how-to sentence in `howto/migrate.adoc`. Accept: the
  test failed before the fix and passes after; task gate green.
- [ ] 1.3 **owner** — `make check-all`; one review pass (TINY); PR into `develop` naming #537 and
  #534; merged on green CI; both issues closed. The change is archived with the fixes, at the
  owner's request, so this task is open in the archive until the PR merges.

## Open

- [ ] **todo (R-0012):** the cache folders the old key left under
  `~/.cache/rp-generate-mypy/` stay until removed by hand (`rm -rf ~/.cache/rp-generate-mypy`
  once, on each developer machine); the new key never reuses them.

## Roadmap

- [x] 1.1 · [x] 1.2 · [ ] 1.3

## Verification

Both tests pass alone and inside `make check-all`; `make check-quality` green.
