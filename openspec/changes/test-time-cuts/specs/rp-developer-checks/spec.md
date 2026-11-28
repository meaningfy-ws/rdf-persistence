## ADDED Requirements

### Requirement: A changed generation manifest selects no tests

`make test-changed` SHALL select no test for a changed `rp-manifest.json`, wherever it sits, and
SHALL name `make check-freshness` as the check that covers it; such a file SHALL NOT make the
command fall back to `make test-fast`. Every other file under a `generated/` folder SHALL be
classified as before.

#### Scenario: a generator change regenerates the core manifests
- **GIVEN** selection data and a branch whose changes are a generator template, the generated
  Python files and the `rp-manifest.json` files under `rdf_persistence/core/`
- **WHEN** `make test-changed` runs
- **THEN** the tests selected by recorded execution and `tests/generator/` run, `make test-fast`
  does not, and the output names `make check-freshness` for each manifest

#### Scenario: a schema edit still falls back
- **GIVEN** selection data and a branch whose changes include `rdf_persistence/model/rp.yaml`
- **WHEN** `make test-changed` runs
- **THEN** it runs `make test-fast`

#### Scenario: a core module still falls back
- **GIVEN** a worktree without selection data and a branch whose only change is
  `rdf_persistence/core/domain/sparql.py`
- **WHEN** `make test-changed` runs
- **THEN** it runs `make test-fast`

### Requirement: A worktree reuses a green seed of its commit

`make test-seed` SHALL first look for a seed of the commit `HEAD` is on, recorded under the
installed packages, in the machine's seed cache (`seeds/` beside the test queue's lock). When one
is found and is intact, it SHALL become the worktree's selection data, with its commit, without
running pytest or taking the test queue. Otherwise the seed SHALL run as before. A seed that
completed with every test passing and a recorded commit SHALL be stored in the cache; a seed with
failing tests SHALL be kept in its worktree, SHALL NOT be stored, and SHALL say so. The cache
SHALL keep the newest eight seeds. A failure to store SHALL warn and SHALL NOT change the seed's
exit.

#### Scenario: a second worktree on the same commit
- **GIVEN** a green seed stored for commit `C` under the installed packages
- **WHEN** `make test-seed` runs in another worktree whose `HEAD` is `C` and whose tracked files
  are clean
- **THEN** that worktree has the seed's selection data and commit, and no pytest ran

#### Scenario: another commit or other packages
- **GIVEN** a green seed stored for commit `C`
- **WHEN** `make test-seed` runs in a worktree on another commit, or with other installed packages
- **THEN** the seed runs in full and stores its own entry

#### Scenario: a seed with failing tests
- **WHEN** `make test-seed` completes with one failing test
- **THEN** the worktree's selection data is replaced, the output says the seed is not shared,
  and the cache has no entry for that commit

#### Scenario: a damaged cache entry
- **GIVEN** a cache entry for commit `C` that is not an intact database
- **WHEN** `make test-seed` runs on `C`
- **THEN** the entry is deleted and the seed runs in full

## MODIFIED Requirements

### Requirement: The lead seeds the test selection of a worktree

`make test-seed` SHALL run every unit and feature test of the worktree, slow tests included,
without coverage, and record which code each test executed (pytest-testmon), unless a green seed
of the same commit and packages is reused (Requirement: A worktree reuses a green seed of its
commit). The recorded data SHALL replace the previous data only when the run completed (pytest
exit 0 or 1), in one step, so that a reader never sees partial data.

#### Scenario: the seed completes with a failing test
- **WHEN** `make test-seed` runs and one test fails
- **THEN** the selection data is replaced, and the failing test is selected by the next
  `make test-changed`

#### Scenario: the seed is interrupted
- **GIVEN** selection data from an earlier seed
- **WHEN** `make test-seed` is interrupted
- **THEN** the earlier data stays and the target fails
