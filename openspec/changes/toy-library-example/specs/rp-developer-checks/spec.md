## ADDED Requirements

<!-- Candidate delta: the EPIC (proposal.md) is shaped, the PLAN is not derived yet; the
     requirements follow the recommended answers to Q-1 to Q-9 and are refined when the developer
     decides them. The CI requirement ("CI runs the static checks and the tests in parallel jobs,
     without containers") is MODIFIED in the PLAN to list the example's job (Q-3). -->

### Requirement: The toy-library example runs as its tutorial shows it

The repository SHALL hold a toy-library example project that the toy-service tutorial includes,
with its own `pyproject.toml` naming the local toolkit. `make check-example` SHALL, in the
example's own environment, generate its code, check it with `rp-generate --check`, run `try_it.py`
and fail when its output differs from the example's expected-output file other than in UUIDs, and
fail when a token signed by `token.py` in another process is refused by the example's app. A CI job
SHALL run it on every pull request into `develop`. The example SHALL use no route of its own for a
transition and SHALL print no token from the server process.

#### Scenario: a toolkit change breaks the tutorial
- **GIVEN** a pull request that renames the generic transition route
- **WHEN** CI runs
- **THEN** the example's job fails, naming the line of `try_it.py`'s output that differs

#### Scenario: a token from another process
- **GIVEN** the example's key file absent
- **WHEN** `make check-example` runs `token.py ada` in one process and the app verifies the token in another
- **THEN** the token is accepted and Ada creates a library

#### Scenario: the tutorial's drawing yields the example's model
- **GIVEN** the tutorial's step-2 model drawn with the test `.qea` builder
- **WHEN** it is converted as step 3 says
- **THEN** the written files equal the example's `models/` and the report the tutorial shows

### Requirement: Every docs include resolves

`make check-docs` SHALL fail when an `include::` in a docs page names a file that does not exist in
the component, or a tag that the file does not open with `tag::` and close with `end::`, naming the
page, the include and what is missing.

#### Scenario: a renamed tag
- **GIVEN** a page includes `example$toy-library/app.py[tag=service]` and `app.py` has no `tag::service[]`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page, the include and the missing tag

#### Scenario: includes in step
- **GIVEN** every include of every page names an existing file and existing tags
- **WHEN** `make check-docs` runs
- **THEN** the include check passes
