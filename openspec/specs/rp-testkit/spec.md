# rp-testkit Specification

## Purpose
What the toolkit gives a consumer's tests: in-process fakes, real containers for adapter tests, deadline-bound waiting, model guards, a token signer with shared keys, and the test queue, the seed, the changed-tests planner and the memory plugin a project runs.

## Requirements

### Requirement: Consumers test without servers

`rdf_persistence.testkit` SHALL provide in-memory fakes of the store, file store and identity
ports, a fake session, and a token signer whose tokens a `JwksTokenVerifier` given the testkit's in-memory
JWKS accepts, so a consumer's unit tests need no running server.

#### Scenario: a unit test of a domain service
- **WHEN** a consumer's domain service is tested with the fakes
- **THEN** the test runs with no network access

### Requirement: Adapters are tested against real containers

The toolkit SHALL ship container fixtures (Fuseki, Garage, Zitadel) in `rdf_persistence.testkit`,
behind the extra `rdf-persistence[testkit]`, and run each adapter's
integration tests against them, and one end-to-end test that serves the toy library over the API.

#### Scenario: the end-to-end proof
- **WHEN** the end-to-end suite runs
- **THEN** a librarian creates, reads, replaces and deletes a book over the API, a reader is
  refused the write, and an outsider gets 404

### Requirement: Tests wait on a condition with a deadline through the public test module

`rdf_persistence.testkit` SHALL export `wait_until`, which calls a probe until it returns a truthy
value and returns that value, and `wait_until_async`, which does the same for a probe that returns
an awaitable. Both SHALL take the thing waited for (`what`), a `timeout`, the errors that mean "not
ready yet" (`retry_on`), and an injected sleep and clock, and SHALL raise `TimeoutError` naming
`what` when the deadline passes. Any other error of the probe SHALL propagate.

#### Scenario: the import an application test makes
- **WHEN** an application test module runs `from rdf_persistence.testkit import wait_until, wait_until_async`
- **THEN** the import succeeds and `assert_public_imports` accepts the module

#### Scenario: a probe that never succeeds
- **GIVEN** a probe that always returns `None` and an injected clock that advances past the timeout
- **WHEN** `wait_until` or `wait_until_async` runs with `what="the file listing"`
- **THEN** it raises `TimeoutError` whose message names "the file listing"

#### Scenario: an async probe that succeeds on the third call
- **GIVEN** an async probe that returns `None` twice, then `["a.csv"]`, and an injected async sleep
- **WHEN** `wait_until_async` awaits it
- **THEN** it returns `["a.csv"]` and slept twice, never really sleeping

#### Scenario: an error that is not "not ready yet"
- **GIVEN** a probe that raises `ValueError` and `retry_on=(OSError,)`
- **WHEN** either helper runs
- **THEN** the `ValueError` propagates on the first call

#### Scenario: the checklist names only public helpers
- **WHEN** a reader follows rule 11 of `develop/testing.adoc`
- **THEN** every helper it names is importable from `rdf_persistence.testkit`

### Requirement: A waiting helper can bound one probe call

`wait_until` and `wait_until_async` SHALL take an optional `probe_timeout` (seconds, default none).
When it is set, a probe call that has not returned within it SHALL count as "not ready yet", and the
wait SHALL go on until the overall `timeout`, then raise `TimeoutError` naming `what`. When it is
not set, the helpers SHALL behave as before. A `probe_timeout` that is not positive SHALL raise
`ValueError`. `wait_until` SHALL NOT start a second call while an earlier one is still running: it
waits for that call again on the next poll, so at most one hung call is left behind.

#### Scenario: a probe that never returns
- **GIVEN** a probe that blocks forever, `probe_timeout=0.05` and `timeout=0.2`
- **WHEN** `wait_until` or `wait_until_async` runs with `what="the bucket"`
- **THEN** it raises `TimeoutError` whose message names "the bucket", within about the timeout

#### Scenario: a slow call, then an answer
- **GIVEN** a probe whose first call blocks longer than `probe_timeout` and whose second call
  returns `["a.csv"]`
- **WHEN** `wait_until_async` runs
- **THEN** it cancels the first call and returns `["a.csv"]`

#### Scenario: a slow sync call is waited for, not repeated
- **GIVEN** a probe whose first call blocks longer than `probe_timeout`, then returns
- **WHEN** `wait_until` runs
- **THEN** it starts no second call while the first runs; it returns the first call's value when
  that is truthy, and otherwise calls the probe again

#### Scenario: a probe timeout that is not positive
- **GIVEN** `probe_timeout=0` or a negative value
- **WHEN** either helper runs
- **THEN** it raises `ValueError` before calling the probe

#### Scenario: an error inside the bounded call
- **GIVEN** `probe_timeout=1.0`, `retry_on=(OSError,)` and a probe that raises `ValueError` at once
- **WHEN** either helper runs
- **THEN** the `ValueError` propagates on the first call

### Requirement: The model guards are public names of the testkit

`rdf_persistence.testkit` SHALL export `assert_models_generated`, `assert_isomorphic`,
`class_shapes`, `read_snapshot`, `write_snapshot`, `snapshot_diff` and `model_shape_diff`;
`rdf_persistence_generation.testkit` SHALL export `Conformance`, `conformance_problems`,
`round_trip` and `aggregate`, which `rdf_persistence.testkit` no longer exports (#165). Those whose
modules load `hypothesis` or `pyshacl` SHALL load on first use, so `import rdf_persistence.testkit`
loads neither library. The adoption guide SHALL import the four from
`rdf_persistence_generation.testkit` and the others from `rdf_persistence.testkit`.

#### Scenario: the guide's model guards pass the public-imports check
- **GIVEN** a consumer test written as the adoption guide's step 6 shows
- **WHEN** `assert_public_imports` checks it
- **THEN** it passes

#### Scenario: an undocumented testkit module is still refused
- **GIVEN** a test that imports `rdf_persistence.testkit.strategies`
- **WHEN** `assert_public_imports` checks it
- **THEN** it is refused, naming the file, the line and the module

#### Scenario: importing the testkit stays light
- **WHEN** a process imports `rdf_persistence.testkit` and nothing else
- **THEN** neither `hypothesis` nor `pyshacl` is loaded

### Requirement: The guards catch a required-flag mismatch

The model guards SHALL fail when a generated Python field and the class's generated JSON Schema
disagree on whether the slot is required, naming the class and the slot.

#### Scenario: Python requires what the JSON Schema does not
- **GIVEN** generated output where a class's Python field is required and its JSON Schema leaves the slot optional
- **WHEN** the model guards run
- **THEN** they fail and name the class and the slot

### Requirement: A test signer can start from a given key

`TokenSigner` SHALL accept an optional keyword `key` (an RSA private key) and sign with it under its
first key id. Without `key`, it SHALL generate a fresh key, as before. `rotate` SHALL always generate
a fresh key. `rdf_persistence.testkit` SHALL export `new_key()`, which generates such a key, so a
consumer can share one without importing a private module.

#### Scenario: two signers from one key
- **GIVEN** one RSA key and two `TokenSigner(key=that_key)`
- **WHEN** each issues a token
- **THEN** each signer's JWKS verifies the other's token

#### Scenario: no key given
- **GIVEN** two `TokenSigner()` with no key
- **WHEN** the first issues a token
- **THEN** the second's JWKS does not verify it

#### Scenario: rotation after a given key
- **GIVEN** a `TokenSigner(key=k)`
- **WHEN** it rotates to a new key id
- **THEN** the new key is not `k`, and `k` stays in its JWKS

### Requirement: Tests share one signing key and poll in-process fakes quickly

The testkit SHALL offer `shared_key()`, one RSA private key per process, for tests that need a
signing key but not a distinct one; `wait_until` and `wait_until_async` SHALL take
`poll_seconds` (default 1 s, positive) so a wait on an in-process fake can poll faster; a
`poll_seconds` that is not positive raises `ValueError` naming it.

#### Scenario: two calls in one process
- **WHEN** a test calls `shared_key()` twice
- **THEN** both calls return the same key object

#### Scenario: a fast poll
- **GIVEN** a condition that becomes true after three polls
- **WHEN** `wait_until_async(probe, poll_seconds=0.01)` waits for it
- **THEN** it returns before one default poll interval (1 s) has passed

#### Scenario: a poll interval that is not positive
- **WHEN** `wait_until(probe, "x", poll_seconds=0)` is called
- **THEN** it raises `ValueError` naming `poll_seconds`

### Requirement: The generator's test helpers live with the generator

The freshness plugin, the conformance suite, the round trip and the instance strategies SHALL live
in `rdf_persistence_generation.testkit`, which SHALL export `Conformance`, `conformance_problems`,
`round_trip` and `aggregate`. The graph comparison `assert_isomorphic`, which the round trip uses,
SHALL stay in `rdf_persistence.testkit`. Their former paths under `rdf_persistence.testkit`
(`freshness`, `conformance`, `roundtrip`, `strategies`) warned for 0.5.0 and are removed in 0.6.0
(#165). The freshness plugin SHALL be enabled only by the project's `pytest_plugins`.

#### Scenario: the old paths are gone
- **WHEN** a consumer imports `rdf_persistence.testkit.freshness`, or `conformance_problems` from
  `rdf_persistence.testkit`
- **THEN** it fails with `ModuleNotFoundError`, resp. `ImportError`; the generator's
  `rdf_persistence_generation.testkit` serves both

#### Scenario: the testkit alone
- **WHEN** a consumer imports `rdf_persistence.testkit` and uses only the fakes
- **THEN** no warning is raised and no generator module is imported

#### Scenario: the graph comparison stays in the library
- **WHEN** a consumer imports `assert_isomorphic` from `rdf_persistence.testkit`
- **THEN** no warning is raised and no generator module is imported

### Requirement: The testkit opens a tenant's event stream in-process

`rdf_persistence.testkit.open_event_stream` SHALL open the events route of an app built by
`install_service`, return its status, headers and the first `events` parsed events, then leave, and
SHALL raise `TimeoutError` naming the URL rather than hang.

#### Scenario: a reader follows the stream
- **GIVEN** a reader's token on tenant `t`
- **WHEN** a test opens `.../t/rp-events`
- **THEN** it returns 200 with a `text/event-stream` content type within the timeout

#### Scenario: one event
- **GIVEN** a commit in `t` after the stream opened
- **WHEN** the helper waits for `events=1`
- **THEN** it returns one event whose `id` is the activity's IRI

#### Scenario: a refusal
- **GIVEN** a caller with no right on `t`
- **WHEN** the helper opens the stream
- **THEN** it returns 404 without waiting for the timeout

#### Scenario: nothing arrives
- **WHEN** `events=1` and `timeout=0.5` on a silent stream
- **THEN** it raises `TimeoutError` naming the URL

#### Scenario: the server ends the stream early
- **GIVEN** a stream the server ends after one event
- **WHEN** the helper waits for `events=3`
- **THEN** it returns that one event instead of raising

#### Scenario: the lifespan runs only when it is not running
- **GIVEN** an app whose lifespan the toolkit's own lifespan has not started (`app.state.rp_lifespan_started`
  is not set)
- **WHEN** the helper opens a stream on it
- **THEN** it enters the app's lifespan for the call and leaves it once
- **AND** on an app where the flag is set it does not enter the lifespan again

#### Scenario: an app that fails after the head
- **GIVEN** an app that sends the head and one event, then raises
- **WHEN** the helper waits for more events than came
- **THEN** it returns the head and the event that came, and does not re-raise

#### Scenario: a lifespan start-up longer than the timeout
- **GIVEN** an app whose lifespan the helper enters, and whose start-up takes longer than `timeout`
- **WHEN** the helper opens a stream on it with that `timeout`
- **THEN** it returns the head without raising, because the lifespan's start-up is outside `timeout`

### Requirement: The event-bus conformance kit polls at a caller's interval

`run_case` of `rdf_persistence.testkit.event_bus_conformance` SHALL take `poll_seconds` (default
the testkit's `POLL_SECONDS`) and pass it to every wait of the case, so a bus that delivers within
milliseconds is not waited on in one-second steps; a case called without it SHALL behave as before.

#### Scenario: a fast poll on a slow-delivering bus
- **GIVEN** a bus pair that delivers 100 ms after `publish`
- **WHEN** `run_case(case, pair, poll_seconds=0.02)` runs a delivery case
- **THEN** the case passes before one default poll interval (1 s) has passed

#### Scenario: the default
- **WHEN** a case is run as `run_case(case, pair)`
- **THEN** its waits poll every `POLL_SECONDS`

### Requirement: The aggregate strategy draws what the class accepts

`aggregate(conformance, class_name)` SHALL draw each slot from the class's induced slot, its
`slot_usage` applied: `equals_string` SHALL give that exact value, `equals_string_in` one of its
values, and a slot made `multivalued` by `slot_usage` a list.

#### Scenario: a reference collection's member class
- **GIVEN** a class with `slot_usage: {member_class: {equals_string: Book}}`
- **WHEN** the strategy draws it
- **THEN** `member_class` is `Book` and the round trip passes

#### Scenario: a slot made multivalued by the class
- **GIVEN** a class with `slot_usage: {holds: {multivalued: true}}` on a single-valued slot
- **WHEN** the strategy draws it
- **THEN** `holds` is a list and the round trip passes

### Requirement: A fault test can keep the relay out

The testkit documentation SHALL show how to run a request inside `kit.relay.paused()`, so that a
fault armed with `FakeStore.on` is taken by the request's own store call and not by the relay's.

#### Scenario: the request takes the armed fault
- **GIVEN** a service over `FakeStore` with its relay running, an activity pending and the relay woken
- **WHEN** inside `kit.relay.paused()` the test arms `on("update", StoreUnavailable(...))` and calls a write route that awaits a thread before writing
- **THEN** the route answers 503 on every run, and after the block the pending activity is relayed

### Requirement: A test can hold concurrent writes

`FakeStore.hold(operation, until, timeout)` SHALL make the first `until` calls of `operation`
inside its block wait until `until` of them are waiting, then release them in arrival order. A
hold that does not fill within `timeout` SHALL release its waiters and fail when its block exits.

#### Scenario: two writers at one version
- **GIVEN** a service over `FakeStore`, the relay paused, and `hold("update", until=2)`
- **WHEN** two requests replace the same root at the same version at once
- **THEN** one commits and the other is answered 409 `conflict`

#### Scenario: a hold that never fills
- **GIVEN** `hold("update", until=2, timeout=0.1)`
- **WHEN** only one `update` arrives
- **THEN** it completes after the timeout, and leaving the block raises `AssertionError` naming the operation and the count seen

#### Scenario: a hold left by an exception
- **GIVEN** `hold("update", until=2)` with one `update` waiting
- **WHEN** the block's body raises
- **THEN** the waiting call is released and completes, and the body's exception propagates, not an `AssertionError`

#### Scenario: a mistaken hold
- **GIVEN** an unknown operation, `until` below 1, or a hold already open on the operation
- **WHEN** `hold` is entered
- **THEN** it raises (`ValueError`, `ValueError`, `RuntimeError`) and no call waits

### Requirement: A project queues and selects its tests with the testkit

The test-control distribution SHALL ship the test queue (`rdf_persistence_test_control.run_queue`),
the selection data (`rdf_persistence_test_control.selection_data`) and the changed-tests planner
(`rdf_persistence_test_control.changed_tests`) as public modules run with `python -m` from the
installed package. A project SHALL supply only a classifier (what a changed path selects, and
which paths testmon sees) and a layout; the planning, the pytest runs, the exit codes and the
locks SHALL be the distribution's. The modules SHALL NOT be loaded by importing the testkit's root,
and SHALL directly import nothing of the library but the testkit's generated types (and, for the
planner, the selection data).

#### Scenario: run from outside the repository
- **GIVEN** an environment with the toolkit and its test-control distribution installed and a
  working directory outside its repository
- **WHEN** `python -I -m rdf_persistence_test_control.run_queue --workers` runs
- **THEN** it prints a positive worker count and exits 0

#### Scenario: a project's own classifier
- **GIVEN** a classifier that maps `src/app/x.py` to `tests/unit/app/`
- **WHEN** the planner runs with `src/app/x.py` changed and no selection data
- **THEN** it runs pytest on `tests/unit/app/` with the layout's ignores and markers, and hints
  that the lead runs `make test-seed`

#### Scenario: the root stays light
- **WHEN** a test imports `rdf_persistence.testkit`
- **THEN** none of the three modules is loaded

### Requirement: A fallback path counts only if it changed since the seed

The testkit's seed SHALL record, beside the selection data it swaps in, the commit it ran on, and
SHALL remove that record when it swaps in data whose commit it cannot read or whose tracked files
differed from that commit when the seed started. When the selection
data is sound and a seed commit is recorded and readable, the changed-tests planner SHALL keep a
changed path's fallback reasons only if that path differs between the seed's commit and the
working tree, and SHALL name every path it set aside in a hint; a path that differs from the
seed's commit but not from the base SHALL still be classified, and its fallback reasons SHALL
count. Otherwise the planner SHALL plan
as it did without the record.

#### Scenario: a shared file changed before the seed
- **GIVEN** a branch whose `Makefile` changed, and a sound seed taken after that change
- **WHEN** a task changes one source file and runs the planner
- **THEN** the planner runs testmon's selection, does not fall back, and hints that `Makefile`
  is unchanged since the seed

#### Scenario: a shared file changed after the seed
- **GIVEN** a sound seed, then a change to `Makefile`
- **WHEN** the planner runs
- **THEN** it falls back, as it does without a seed commit

#### Scenario: a shared file reverted after the seed
- **GIVEN** a branch that changed `Makefile`, a sound seed taken then, and `Makefile` since
  reverted to the base's content
- **WHEN** the planner runs
- **THEN** it falls back, because the data was recorded under a `Makefile` the worktree no longer
  has

#### Scenario: no seed commit
- **GIVEN** selection data with no recorded commit, or a commit git cannot read
- **WHEN** the planner runs
- **THEN** it plans exactly as it does without the record

#### Scenario: a seed on a dirty tree
- **GIVEN** a tracked file with uncommitted changes
- **WHEN** a seed runs and finishes
- **THEN** its data is swapped in with no recorded commit, so the planner plans as it does without
  the record

#### Scenario: a seed that did not finish
- **GIVEN** a recorded seed commit C
- **WHEN** a later seed is interrupted before its run finishes
- **THEN** the selection data and the recorded commit C both stay as they were

### Requirement: A rule is unit-tested with the testkit's reader

`rdf_persistence.testkit` SHALL offer `FakeAggregateReader`, an in-memory `AggregateReader` seeded
with generated aggregates and the IRIs the writer may not read. It SHALL answer `classes_of`,
`aggregate` and `find` as the real reader does for the aggregates seeded, leave out the unreadable
ones, refuse what the real reader refuses with the same error and in the same order (a dotted
keyword included, with `BadQuery`), and record each call with its arguments in order; a `Contains`
value is its one limit (`NotImplementedError`). `rdf_persistence.testkit.reader_conformance`
SHALL hold the cases of that contract, each taking a reader seeded the same way, so that one test
runs them against the fake and the real reader.

#### Scenario: a rule under unit test
- **GIVEN** a validator under unit test and a `FakeAggregateReader` seeded with two books, one unreadable by the writer
- **WHEN** the validator is called with it
- **THEN** the rule sees only the readable book, and the test asserts the reader calls the rule made, with no consumer-side stub

#### Scenario: the fake and the real reader agree
- **GIVEN** the reader conformance cases
- **WHEN** they run against the fake and against the real reader over the same seeded aggregates
- **THEN** every case passes for both

#### Scenario: a dotted keyword (S4)
- **WHEN** a rule calls `find` on either reader with a dotted keyword such as `**{"holder.name": "x"}`
- **THEN** it raises `BadQuery`, before any query, and the conformance kit holds the case

### Requirement: A test can plant a change between a read and a write

`FakeStore.after_read(iri, callback, nth=1)` SHALL await the async `callback` once, after the
`nth` successful read of the aggregate `iri` counted from the registration and before that read
returns, where a read of `iri` is the query `Session.get_graph(iri)` sends. The hook SHALL be
disarmed before its callback runs, and the store calls a callback makes SHALL neither count
towards nor fire any hook. A read that fails SHALL neither count nor fire.

#### Scenario: a change planted after a read
- **GIVEN** an aggregate at version `v1` over `FakeStore`, and `after_read` armed on it with a callback that moves it through the kit
- **WHEN** a service reads the aggregate and then moves it at the version it read
- **THEN** the read returns `v1`, the move raises `Conflict`, and this holds on every run

#### Scenario: the nth read
- **GIVEN** `after_read(iri, callback, nth=2)`
- **WHEN** the aggregate `iri` is read three times
- **THEN** the callback runs once, after the second read and before it returns

#### Scenario: a callback does not trigger itself
- **GIVEN** `after_read(iri, callback)` whose callback reads and writes the aggregate `iri`
- **WHEN** the aggregate is read
- **THEN** the callback runs once, its own reads count for no hook, and they are listed in `sent("query")`

#### Scenario: a failed read fires nothing
- **GIVEN** `after_read(iri, callback)` and a fault armed on the next `query`
- **WHEN** the aggregate is read twice
- **THEN** the first read raises the fault and the callback runs after the second read only

#### Scenario: a mistaken hook
- **GIVEN** `nth` below 1 or an empty `iri`
- **WHEN** `after_read` is called
- **THEN** it raises `ValueError` and nothing is armed

### Requirement: The testkit stops a wide run on one process outside make

The test-control distribution SHALL offer a pytest plugin, `rdf_persistence_test_control.wide_run`,
that a project enables in its root conftest. After collection and deselection, it SHALL stop the
session with pytest's usage-error exit, before any test runs, when the run is outside make
(`MAKELEVEL` unset), outside CI (`CI` unset), not allowed by `RP_WIDE_RUN=1`, on one process (no
xdist workers), not `--collect-only`, and selects more tests than the ini option
`rp_wide_run_limit` (default 300); one process means fewer than two xdist workers, or xdist not
loaded. The message SHALL give the number of tests, say to narrow to one test file, and name
`make test-changed` and `RP_WIDE_RUN=1`.

#### Scenario: a folder on one process
- **GIVEN** the plugin enabled and 301 tests collected
- **WHEN** pytest runs them on one process (no `-n`, `-n 1`, or `-p no:xdist`), outside make and CI
- **THEN** no test runs, the exit is 4, and the message names `make test-changed` and
  `RP_WIDE_RUN=1`

#### Scenario: at the limit
- **GIVEN** the plugin enabled and 300 tests collected
- **WHEN** pytest runs them on one process, outside make and CI
- **THEN** the tests run

#### Scenario: runs it lets through
- **GIVEN** the plugin enabled and 301 tests collected
- **WHEN** pytest runs under make, or with `CI` set, or with `RP_WIDE_RUN=1`, or with `-n 2`, or
  with `--collect-only`, or with `-k` selecting fewer than 300
- **THEN** the session is not stopped

### Requirement: A container session removes the stacks of dead runs

The testkit's container fixtures SHALL name each session's compose project
`rp-test-<boot>-<ns>-<pid>-<id>`, where `boot` identifies the kernel's boot, `ns` the PID
namespace and `pid` the creating process. Before a session starts its first container, it SHALL
remove, with their containers, volumes and networks, the `rp-test-` projects whose `boot` and
`ns` both equal its own and whose process is no longer alive (`rdf_persistence/testkit/reaper.py`).
It SHALL NOT remove a project of another boot or PID namespace, or of a live process. Each Docker call SHALL
stop after 30 seconds. When Docker is absent, a call times out or fails, the session SHALL report
it on stderr, naming the project where there is one, skip the removal and go on.

#### Scenario: a killed run's stack
- **GIVEN** a stack of this boot and PID namespace whose process was killed
- **WHEN** a container session starts
- **THEN** that stack, its volumes and its networks are removed before the session's own stack starts

#### Scenario: stacks that stay
- **GIVEN** a stack of this boot and namespace whose process is alive, a stack of another PID
  namespace (a container sharing the host's network and Docker socket), and a stack of an earlier boot
- **WHEN** a container session starts
- **THEN** all three stay

#### Scenario: Docker absent or refusing
- **GIVEN** no `docker` on the path, or removing a dead stack fails or takes more than 30 seconds
- **WHEN** a container session starts
- **THEN** stderr names the stack (or the stacks) and the reason, and the session's tests run

### Requirement: A test prohibits one aggregate for one principal

The testkit SHALL export `prohibit(kit, tenant, principal, target, action=Action.READ)`, which adds
to the tenant's access record one Prohibition of `action` for `principal` on `target` (an aggregate
of the tenant, or the tenant itself), keeping every grant and prohibition of the record, through
`kit.set_grants`, and answers the record's version. The Prohibition SHALL be one the access check
applies to `target`. A `target` that is neither the tenant nor one of its aggregates SHALL be
refused with `ValueError` and nothing written; a Prohibition already in the record SHALL NOT be
added again. It SHALL work over the testkit's fakes and over real stores alike.

#### Scenario: one of two collections hidden
- **GIVEN** a member who may read tenant T, and a file of T held by collections C1 and C2
- **WHEN** a test prohibits the member from reading C2, and the member's collaboration reads the collections of the file
- **THEN** it gets C1, with a hidden count of 1

#### Scenario: the members of the hidden collection
- **GIVEN** the member prohibited from reading C2
- **WHEN** the member's collaboration reads the members of C2
- **THEN** it raises `Forbidden`

#### Scenario: grants kept
- **GIVEN** a tenant whose access record grants three principals a role and prohibits one aggregate already
- **WHEN** a test prohibits another aggregate for one of them
- **THEN** the record holds the three grants and both prohibitions

#### Scenario: a target outside the tenant
- **GIVEN** an aggregate IRI of tenant U
- **WHEN** a test prohibits it on tenant T
- **THEN** it raises `ValueError` and T's access record is unchanged

### Requirement: A test signer's key can be kept in a file

The testkit SHALL export `file_key(path, algorithm=RS256)`, which answers the unencrypted PKCS#8
PEM private key stored at `path`, and, when no file is there, creates one with a fresh key that
fits `algorithm` (as `new_key` makes it), readable by its owner only, and answers that key. A file
SHALL be written at most once and never rewritten: two callers that race to create it SHALL both
answer the key that was stored. A file that holds no unencrypted PEM private key, or a key that
does not fit `algorithm`, SHALL be refused with `ValueError` naming the path, and left unchanged.
`TokenSigner(key=file_key(path))` in two processes SHALL sign tokens that each other's JWKS
verifies. The function is for tests and toy servers; the library SHALL NOT import it.

#### Scenario: a server and a client in two processes
- **GIVEN** no file at `toy-key.pem`
- **WHEN** one process builds `TokenSigner(key=file_key("toy-key.pem"))` and serves its JWKS, and another process builds a signer the same way and issues a token
- **THEN** the first process's verifier accepts the token

#### Scenario: a restart keeps the key
- **GIVEN** a token issued by a signer from `toy-key.pem`
- **WHEN** the server process restarts and builds its signer from the same file
- **THEN** its verifier accepts the token until it expires

#### Scenario: the file is written once
- **GIVEN** eight callers asking `file_key` for the same absent file at once
- **THEN** each answers the same key and the file holds it

#### Scenario: a file that holds no key
- **GIVEN** a file at the path that holds no PEM private key
- **WHEN** `file_key` is called on it
- **THEN** it raises `ValueError` naming the path, and the file is unchanged

### Requirement: The test queue shares a machine's core slots among one user's runs

The test queue (`python -m rdf_persistence.testkit.run_queue -- <command>`) SHALL share the
machine's core slots (the cores minus 3 on a machine of more than 6 cores, else the cores) among
the queued runs of one user across every repository on the machine. A run with `-n @workers` SHALL
take the free slots except two, which it SHALL always leave free, and SHALL start once it holds 4
slots (the slots less two, at least 1, on a machine of fewer) and memory for as many workers, or as
soon as no other run holds a slot. Any other run SHALL hold `TEST_QUEUE_SLOTS` slots (default 1)
and, when `TEST_QUEUE_MB` is set, start only once that much memory is available beyond the
reservations of the other runs, unless no other run holds a slot. A run with `-n @workers` and
`TEST_QUEUE_SLOTS=<min>-<max>` SHALL take up to `<max>` slots (the two reserved ones included),
limited by the free slots and the memory, start once it holds `<min>` or when no other run holds a
slot, and run on as many workers as slots it holds. The worker count of a run with `-n @workers`
SHALL be the number of core slots the run holds (at most the slots less the two it leaves free), and
no more than the available memory, less the reservations of the other runs, divided by
`PYTEST_WORKER_MB` (default 1536), at least 1, counted when the run leaves the queue; `PYTEST_N`
SHALL override it and SHALL be the number of slots the run holds. One run SHALL collect slots at a
time, and a run that cannot start SHALL hold no slot while it waits. Two queued runs in the same
working folder SHALL NOT run at the same time. A run that waits SHALL say once whose runs hold what
it waits for (folder, command, process, start time), and, when it starts, how long it waited.
Everything a run holds SHALL be released when it ends, however it ends, and the run SHALL exit with
its command's status.

#### Scenario: a container run and a lane side by side
- **GIVEN** 20 cores, 40 GB available, and a run of `TEST_QUEUE_SLOTS=2-6` reserving 3072 MB (a
  container lane) running in one folder
- **WHEN** a run with `-n @workers` starts in another folder
- **THEN** it starts without waiting, pytest starts 13 workers, and two slots stay free

#### Scenario: a narrow run beside a wide one
- **GIVEN** 20 cores, 40 GB available, and a run with `-n @workers` running alone in one folder
- **WHEN** a run of `TEST_QUEUE_SLOTS=2-6` starts in another folder
- **THEN** it starts without waiting

#### Scenario: a narrow run beside a waiting wide one
- **GIVEN** 20 cores and queued runs holding all but 5 slots, and a run with `-n @workers` waiting
  for its 4 slots and the 2 it leaves free
- **WHEN** a run of `TEST_QUEUE_SLOTS=2-6` starts in another folder
- **THEN** it starts without waiting

#### Scenario: two sessions start a lane
- **GIVEN** a session's run with `-n @workers` that holds every slot but the two it leaves free
- **WHEN** another session of the same user starts a run with `-n @workers` in another repository
  on the same machine
- **THEN** the second prints `waiting for the test queue:` with the first run's folder and its
  command, once, and starts only after the first run ends

#### Scenario: the same folder
- **GIVEN** a queued run in a folder
- **WHEN** another queued run starts in the same folder
- **THEN** it waits for the first, naming it, although slots are free

#### Scenario: a run is killed
- **GIVEN** a queued run that holds slots
- **WHEN** its process is killed
- **THEN** the next waiting run starts without any manual clean-up

#### Scenario: the worker count
- **GIVEN** a machine with 20 cores, 40 GB available, no `PYTEST_N` and no other queued run
- **WHEN** a run with `-n @workers` leaves the queue
- **THEN** pytest starts 15 workers (the 17 slots less the two a wide run leaves free)

#### Scenario: little memory available
- **GIVEN** a machine with 20 cores, 12 GB available, no `PYTEST_N` and no other queued run
- **WHEN** a run with `-n @workers` leaves the queue
- **THEN** pytest starts 8 workers, and the run says so

### Requirement: The planner runs what a project's classifier selects, the same way every time

The changed-tests planner (`rdf_persistence.testkit.changed_tests`) SHALL list the paths changed
against its base (`BASE`, default `develop`): committed, uncommitted, untracked and deleted, both
sides of a rename, each path as it is. It SHALL hand each path to the project's classifier and make
the pytest runs the selections call for: the selected folders and the selection by recorded
execution in parallel, on at most `PYTEST_CHANGED_N` workers (default: the layout's
`default_workers`; `PYTEST_N` is ignored),
and a selection of test files alone on one process. The same changes and the same selection data
SHALL give the same plan, and selecting SHALL NOT change the recorded data. The selection data
SHALL count as absent, with the message the testkit publishes for the case, when its file is
missing or damaged or the installed packages differ from those the seed recorded. A path whose
classification gives a fallback reason, or a selected folder that does not exist, SHALL make the
planner run no test and exit 75 (run the project's full fast suite), naming each reason by its
path; a changed file that no longer exists SHALL be dropped without a reason. A hint SHALL go to
stderr and SHALL NOT be a fallback. The planner SHALL exit 0 when its runs pass or there is
nothing to run, with pytest's status 1, 2 or 4 as it is, and with 2 for pytest's 3.

#### Scenario: no changed path
- **GIVEN** a branch equal to its merge base with the base and a clean working tree
- **WHEN** the planner runs
- **THEN** it runs no test, says that there is nothing to run, and exits 0

#### Scenario: the same plan twice
- **GIVEN** a classifier, selection data and a set of changed paths
- **WHEN** the plan is made twice
- **THEN** both plans are the same, and the selection data is unchanged

#### Scenario: a fallback reason
- **GIVEN** a classifier that gives a fallback reason for a changed path
- **WHEN** the planner runs
- **THEN** no pytest runs, stderr names the path and its reason, and the planner exits 75

#### Scenario: selection data recorded under other packages
- **GIVEN** selection data whose recorded packages differ from the installed ones
- **WHEN** the planner runs
- **THEN** it plans as without selection data, and the message names the changed packages

### Requirement: A bad worker count is a usage error

A `PYTEST_CHANGED_N` that is not an integer of at least 1 SHALL end the changed-tests planner with
exit status 2 and one line naming the value, before any git call and before any test runs.

#### Scenario: a bad count
- **WHEN** `PYTEST_CHANGED_N` is `abc`, `0`, `-1` or `2.5` and the planner runs
- **THEN** it prints `PYTEST_CHANGED_N must be a positive integer, got '<value>'` and exits 2

### Requirement: The planner prints its hints before its fallback reasons

When the changed-tests planner falls back, it SHALL print its hints (such as `make test-seed` when
no selection data exists) before the fallback reasons.

#### Scenario: a package file changed without selection data
- **GIVEN** a worktree without selection data
- **WHEN** a theme file and one shared file change and the planner runs
- **THEN** stderr names `make test-seed` and then the fallback reason, and the planner exits 75

### Requirement: The seed swaps its data in only when its run completed

The testkit's seed (`rdf_persistence.testkit.selection_data`) SHALL record which code each test
executed (pytest-testmon) and SHALL replace the selection data with what its run recorded only when
the run completed (pytest exit 0 or 1), in one step, leaving one readable file, so that a reader
never sees partial data. A run that is interrupted (a signal counts as 128 plus its number, a
keyboard interrupt as 130), or whose command cannot start (127), SHALL swap nothing: the earlier
data SHALL stay, the run's own data SHALL be deleted, and the seed SHALL exit non-zero. A swap
with no recorded run SHALL fail and keep the earlier data.

#### Scenario: the seed completes with a failing test
- **WHEN** a seed runs and one test fails
- **THEN** the selection data is replaced, and the failing test is selected by the next planner run

#### Scenario: the seed is interrupted
- **GIVEN** selection data from an earlier seed
- **WHEN** a seed is interrupted
- **THEN** the earlier data stays and the seed exits non-zero

### Requirement: The whole seed cycle runs inside one queued run

The seed SHALL delete the seed files of an earlier run, run the tests and swap the new data in, all
inside one run that holds the test queue, so that a second seed starts only after the first has
swapped. When the deletion fails, the seed SHALL stop with a non-zero exit and run no test.

#### Scenario: two seeds in one worktree
- **GIVEN** a seed running in a worktree
- **WHEN** a second seed starts in the same worktree
- **THEN** the second waits for the queue, and the first run's seed database is swapped in intact

### Requirement: A worktree reuses a green seed of its commit

The seed SHALL first look for a seed of the commit `HEAD` is on, recorded under the installed
packages, in the machine's seed cache (`seeds/` beside the test queue's lock). When one is found and
is intact, it SHALL become the worktree's selection data, with its commit, without running pytest
or taking the test queue. Otherwise the seed SHALL run as before. A seed that completed with every
test passing and a recorded commit SHALL be stored in the cache; a seed with failing tests SHALL be
kept in its worktree, SHALL NOT be stored, and SHALL say so. The cache SHALL keep the newest eight
seeds. A failure to store SHALL warn and SHALL NOT change the seed's exit.

#### Scenario: a second worktree on the same commit
- **GIVEN** a green seed stored for commit `C` under the installed packages
- **WHEN** a seed runs in another worktree whose `HEAD` is `C` and whose tracked files are clean
- **THEN** that worktree has the seed's selection data and commit, and no pytest ran

#### Scenario: another commit or other packages
- **GIVEN** a green seed stored for commit `C`
- **WHEN** a seed runs in a worktree on another commit, or with other installed packages
- **THEN** the seed runs in full and stores its own entry

#### Scenario: a seed with failing tests
- **WHEN** a seed completes with one failing test
- **THEN** the worktree's selection data is replaced, the output says the seed is not shared,
  and the cache has no entry for that commit

#### Scenario: a damaged cache entry
- **GIVEN** a cache entry for commit `C` that is not an intact database
- **WHEN** a seed runs on `C`
- **THEN** the entry is deleted and the seed runs in full

### Requirement: A test worker releases memory between test modules

With the testkit's memory plugin (`rdf_persistence.testkit.memory_plugin`) enabled, after every
test, a test process SHALL clear the caches of linkml-runtime's `SchemaView` and of FastAPI's
dependency models; when it moves from one test module to the next, and after its last test, it
SHALL also collect garbage and return freed memory to the system where the platform allows.
`TEST_RELEASE=off` SHALL turn the release off.

#### Scenario: the feature tests on one process (@manual, measured in agent-test-control task 1.3)
- **WHEN** the feature tests not marked slow run on one process
- **THEN** its maximum resident memory stays under 600 MB

#### Scenario: one module that builds a service per test (@manual, measured in agent-test-control task 1.3)
- **WHEN** `tests/unit/api/test_allowed_actions_adversarial.py` runs on one process
- **THEN** its memory does not grow with the number of tests it has run (about 35 MB per test
  before)

#### Scenario: apps no test holds
- **GIVEN** three service apps built and dropped by a test module
- **WHEN** the process moves to the next module
- **THEN** none of their service kits is still in memory

#### Scenario: a library drops its caches
- **GIVEN** a linkml-runtime or FastAPI release without the caches the release clears
- **WHEN** the tooling tests run
- **THEN** a test fails naming the library

### Requirement: The testkit's reader answers whether a hidden aggregate refers to the root

`FakeAggregateReader` SHALL take an optional keyword `root`, the IRI of the root the rule under test
guards, and SHALL answer `any_hidden_referrer(cls, slot)` as the real reader does: `True` when a
seeded model of `cls` or of a class derived from it that is in `unreadable` holds `root` as a value
of `slot`, else `False`, with the real reader's refusals in its order. Without `root` the call SHALL
raise `RuntimeError`. It SHALL record the call in `calls`. Its `find` SHALL match models of `cls`
and of classes derived from it, as the real reader does. `rdf_persistence.testkit.reader_conformance`
SHALL hold `ROOT_CASES`, each taking a factory of readers bound to a root, run against the fake and
the real reader when the `Seeded` given names `referred` (held by the unreadable seeded aggregate on
`iri_slot`) and the derived-class fields they need; a case whose fields are absent SHALL be skipped,
so a `Seeded` without them keeps running the existing cases.

#### Scenario: a rule under unit test refuses for a hidden referrer
- **GIVEN** a `FakeAggregateReader` bound to shelf `s1`, seeded with a book on `s1` listed as unreadable
- **WHEN** a rule for `Shelf` runs on it
- **THEN** `any_hidden_referrer(Book, "shelf")` answers `True` and the rule refuses

#### Scenario: the fake is not bound to a root
- **GIVEN** a `FakeAggregateReader` built without `root`
- **WHEN** a rule calls `any_hidden_referrer(Book, "shelf")`
- **THEN** it raises `RuntimeError`

#### Scenario: the fake finds a derived class
- **GIVEN** a `FakeAggregateReader` seeded with a `Magazine` and a `SpecialIssue` both labelled "Wired"
- **WHEN** a rule calls `find(Magazine, label="Wired")`
- **THEN** it receives both IRIs, sorted, as the real reader does

#### Scenario: the fake and the real reader agree on hidden referrers
- **GIVEN** the reader conformance cases and a `Seeded` that names a `referred` root
- **WHEN** they run against the fake and against the real reader over the same seeded aggregates
- **THEN** every case passes on both

### Requirement: The test-control tools are their own distribution

The test queue, the selection data, the changed-tests planner and the wide-run plugin SHALL ship
in the distribution `rdf-persistence-test-control`, import package
`rdf_persistence_test_control`, built from this repository and released at the same version as
`rdf-persistence`, on which it depends at that version. The `rdf-persistence` wheel SHALL NOT carry
them, nor a shim at their old paths. The library SHALL NOT import the new package, and the new
package SHALL import only `rdf_persistence.testkit.generated` of the library.

#### Scenario: run by its new name
- **GIVEN** an environment with both distributions installed and a working directory outside the repository
- **WHEN** `python -I -m rdf_persistence_test_control.run_queue --workers` runs
- **THEN** it prints a positive worker count and exits 0

#### Scenario: one version for both
- **WHEN** the release version is read from `VERSION`
- **THEN** the test-control distribution's version equals it
- **AND** it accepts only an `rdf-persistence` of that version

### Requirement: The testkit serves an application on a loopback port

`rdf_persistence.testkit.serve_on_loopback(build, ceiling=10.0)` SHALL be a context manager that
calls `build` in a server thread, serves the ASGI application it returns with uvicorn on a free
port of 127.0.0.1, gives a handle with `base_url` and `app`, and stops the server and joins its
thread on exit. It SHALL raise `LoopbackError` on a failure, naming what its
scenarios name. uvicorn SHALL come with the extra `rdf-persistence[testkit]`, never imported by
`rdf_persistence.testkit` (DEC-5).

#### Scenario: an installed service over HTTP
- **GIVEN** a `build` that returns a FastAPI application made with `install_service` over the
  testkit's fakes
- **WHEN** a test enters `serve_on_loopback(build)` and reads `/openapi.json` from its `base_url`
- **THEN** the answer is 200 with the application's document, and after the exit nothing listens on
  the port and the server thread is gone

#### Scenario: a server that raises
- **GIVEN** a server that raises while running
- **WHEN** a test enters `serve_on_loopback(build)`
- **THEN** it raises `LoopbackError` naming the error

#### Scenario: an application that fails to build
- **GIVEN** a `build` that raises `ValueError("bad")`
- **WHEN** a test enters `serve_on_loopback(build)`
- **THEN** it raises `LoopbackError` naming `ValueError: bad`

#### Scenario: a server that does not start in time
- **GIVEN** a `build` that returns 0.3 seconds after it is called, longer than a `ceiling` of 0.2
  seconds and shorter than twice it
- **WHEN** a test enters `serve_on_loopback(build, ceiling=0.2)`
- **THEN** it raises `LoopbackError` naming `127.0.0.1` and the port

#### Scenario: a thread still alive after the stop
- **GIVEN** a server thread that is still alive after the stop, which the launcher waits for at
  least 10 seconds, or `ceiling` if longer
- **WHEN** the test exits `serve_on_loopback`
- **THEN** it raises `LoopbackError` naming the thread

#### Scenario: the testkit loads without the server
- **WHEN** a fresh interpreter imports `rdf_persistence.testkit`
- **THEN** `uvicorn` is not in `sys.modules`

### Requirement: The store suite holds the scoped read

The store conformance suite SHALL hold each store to `query_within`'s promises: no graph named is
a `ValueError`, only the named graphs are read, and an answer past `max_bytes` is `QueryRefused`.

#### Scenario: a graph that is not named
- **WHEN** a case reads with `query_within` naming one of two graphs
- **THEN** no triple of the other graph is answered

#### Scenario: no graph named
- **WHEN** `query_within` is called with no graph
- **THEN** it raises `ValueError` and reads nothing

#### Scenario: an answer past the limit
- **WHEN** the answer is larger than `max_bytes`
- **THEN** it raises `QueryRefused`

### Requirement: The file-store suite holds the streamed forms

The file-store conformance suite SHALL hold each store to `write_from` and `read_into`: the bytes
written come back, and reading a missing blob is `NotFound`.

#### Scenario: a streamed blob
- **WHEN** a case writes a blob with `write_from` and reads it with `read_into`
- **THEN** the sink holds the same bytes
