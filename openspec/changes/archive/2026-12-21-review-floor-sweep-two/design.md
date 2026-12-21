# Design: sweep the review floors, again

> Derives from: EPIC `review-floor-sweep-two` ([proposal.md](proposal.md)), DEC-1 to DEC-8. Code
> read on develop at `d5188e9dd` (no code, test or workflow change since `7c5d1b882`, where the
> triage read it). Tasks: [tasks.md](tasks.md).

## Context

Fourteen review findings survive the owner's cut (DEC-1): 6 tests and 8 small refactors. Each was
checked again against today's code. **All 14 still hold; none is already fixed**, so none is
dropped. Three were found slightly different from the proposal or the triage, and the plan follows
the code:

- R-22 is partly exercised already. `tests/unit/api/test_aggregates_completed.py`
  `test_validation_sees_the_completed_graph[write-all]` runs the slot-rules branch of
  `_planning_read` in a batch, but pins only the outcome, not that the stored aggregate is read
  once. The no-read branch with no guard is pinned indirectly by
  `tests/unit/api/test_aggregates_slots.py`
  `test_an_internal_read_is_unfiltered_and_a_served_read_is_the_callers_view[batch-replace]`. A
  guard *without* slot rules (no read) has no test.
- #692 S11: the two test importers of the shim are `tests/unit/collaboration/test_aggregate_validators.py`
  and `tests/unit/collaboration/test_find_adversarial.py` (the proposal says "the two kit-parts
  tests").
- R-13: `tests/unit/tooling/test_ci_workflows.py` covers `ci.yaml` and `nightly.yaml`; no test
  names `release.yaml`.

### Anchors: present state, change, check

| Item | Symbol and file (today) | Present state | Change | Check |
|---|---|---|---|---|
| R-13 | job `build` in `.github/workflows/release.yaml` | Step "Both wheels carry the release version and run" holds two `test -f "dist/<wheel>-${VERSION}-py3-none-any.whl"` lines, installs both wheels and checks `rdf_persistence.__version__` against `${VERSION}`; no test reads it | One text test in `test_ci_workflows.py` ([D-2](#d-2)) | New test green; red if a wheel line is removed |
| R-38b | `_retrying_arguments` in `rdf_persistence/core/adapters/_http.py`; `httpx._utils.get_environment_proxies` | `_http.py` calls `urllib.request.getproxies()` on the assumption that httpx reads proxies the same way; httpx 0.28.1 does (`httpx/_utils.py` imports `getproxies`), no test pins it | One test in `tests/unit/core/test_http.py` ([D-3](#d-3)) | New test green; `monkeypatch.setattr` raises if httpx drops the name |
| #949 6a | `THREAD_REFUSAL`, `page_request(...)` in `rdf_persistence/api/entrypoints/thread_routes.py` | `GET …/comments` refuses any query but `limit` and `offset`; no test asks a bad query | One parametrised test in `tests/unit/api/test_thread_routes.py` ([D-4](#d-4)) | 3 cases answer 400 `bad-query` |
| R-8 | `restore` in `rdf_persistence/tenancy/services/tenant_dump.py`; TC-1.5f `test_tc15f_a_failing_put_closes_the_blob_generator_and_the_tar_and_leaves_nothing` in `tests/unit/tenancy/test_tenant_dump.py` | Production closes the blob generator (`async with aclosing(_blobs_async(...))`) before the tar (`finally: await _close_reader(head)`); the test keeps two separate lists, so it proves both close, not the order | TC-1.5f records both closes in one list and asserts `["generator", "tar"]` ([D-5](#d-5)) | Green on today's code; red with `aclosing` removed (planted fault, reverted) |
| R-22 | `Aggregates._planning_read` in `rdf_persistence/api/services/aggregates.py` | Reads the stored graph when the class family has more than one class, a transformer applies, or the guard has slot rules; else returns `None` | Two cases in `tests/unit/api/test_write_round_trips.py` ([D-6](#d-6)) | 1 planning read with slot rules, 0 without |
| R-24 | TC-2.1f `test_a_replace_of_the_tenant_root_is_vetted_and_answered` in `test_write_round_trips.py` | Asserts 200 and one `vet_root` call, not the body | Also assert the answered `label` ([D-7](#d-7)) | `response.json()["label"] == "Ghent"` |
| #698 item 2 | `WITH`, `WITH_LABEL` in `rdf_persistence/api/entrypoints/reach_queries.py`; `referrers()` in `aggregate_openapi.py`; `DEEP` in `route_doc_constants.py` | `"with"` and `"label"` are constants in `reach_queries.py` and literals in `aggregate_openapi.py` | Both constants move beside `DEEP`; both modules import them | `test_openapi.py` and `test_referrers_route.py` stay green |
| #949 6b | `checked_families` in `rdf_persistence/api/entrypoints/route_assembly.py` | `declined_routes="comments"` becomes the set of its letters and fails naming `c` | A non-empty `str` is refused by name ([D-8](#d-8), DEC-7) | New row in `tests/unit/api/test_declined_routes.py` |
| R-34 | `_Budget.charge`, `_Counted.read` in `rdf_persistence/tenancy/services/tenant_archive.py` | Both build the same `InvalidBody(f"the archive holds more than {limit} bytes once decompressed, more than this service restores")` | One module function builds it ([D-9](#d-9)) | Budget tests of `test_tenant_dump.py` green; text unchanged in review |
| R-32 | same module, imported by `tenant_dump.py` | `tenant_dump.py` imports 17 names, 13 of them underscored | The 13 get public names from a fixed table ([D-10](#d-10)) | `test_tenant_dump.py`, `test_model_guard.py` green |
| R-20 | `Aggregates._transformed`, `Aggregates._replace_triples` | Take `tenant`, `principal` (`_transformed`) and `tenant`, `guard` (`_replace_triples`) beside a `session` that holds them | Drop those parameters; read `session.tenant`, `session.principal`, `session.guard` ([D-11](#d-11)) | TC-2.1h and the R-22 test green |
| R-26, R-38a | `_replace_triples` docstring; `Session.completed` in `rdf_persistence/persistence/services/session.py` | Docstring says "a guard always has it"; `completed` writes `(stored or await self.stored_graph(iri))[0]` | Docstring says "a guard with slot rules always has it"; `stored if stored is not None else await self.stored_graph(iri)` | TC-2.1h (`own == 2`) and the R-22 test green |
| #692 S11 | `rdf_persistence/collaboration/services/aggregate_validators.py` | Re-exports `_adapter as _adapter`, `checked_find_values as checked_find_values` and `find_items as find_items` from `find_checks`; two tests import them from here | The two tests import from `find_checks`; the two unused re-exports go, `find_items` stays a plain import ([D-12](#d-12)) | The two tests green; no importer left (search) |

## Goals and non-goals

**Goals.** The 6 tests pin what the 8 refactors must keep; the 8 refactors land with behaviour
preserved, except DEC-7's message; #692 can close.

**Non-goals.** Everything the proposal's No-gos list: no cut item, no #969, no #1050, no generator
file, no `make generate`, no docs. No code move inside `aggregates.py` (R-25 stays out). No change
to the stale `ALLOWED` rows for `tenant_dump._Counted` and `_Budget` in
`tests/unit/package/test_removed_keywords_adversarial.py`: they are a `split-the-themes` item.

## Decisions

<a id="d-1"></a>**D-1: One stage, tests first (tasks 1.1 to 1.6), then refactors (1.7 to 1.13), then the close (1.14).** Because DEC-4 orders it and the refactors of 1.11 and 1.12 lean on the tests of 1.5 and 1.6. So a builder may run 1.1 to 1.6 in parallel, then 1.7, 1.8 and 1.9 in parallel, 1.10 after 1.9 (same file), then 1.11 before 1.12 (same file), and 1.13 at any point after 1.6.

<a id="d-2"></a>**D-2: R-13 is one test in `test_ci_workflows.py`, with its own spec marker.** Because the file already has `load_workflow` and `steps_of`, and a new file for one test is waste. Its module marker names `rp-developer-checks`, which is not what this test proves, so the test carries `@pytest.mark.spec("rp-release", "The version lives in one file and the release matches the tag", "a release carries its wheel")` (from `openspec/specs/rp-release/spec.md`). It asserts, on `steps_of(load_workflow("release.yaml"), "build")`: a step runs `uv build --all-packages`; the step after it contains both `test -f "dist/rdf_persistence-${VERSION}-py3-none-any.whl"` and `test -f "dist/rdf_persistence_test_control-${VERSION}-py3-none-any.whl"`; the last step runs `gh release upload` of `dist/*`. So removing one wheel check or the upload fails the test. The file already puts function-level `spec` markers beside its module `pytestmark`, so the marker follows that form.

<a id="d-3"></a>**D-3: R-38b pins httpx's own reader, not ours.** With the environment emptied by the existing `no_proxy_environment` fixture, the test does `monkeypatch.setattr(httpx._utils, "getproxies", lambda: {"https": "http://proxy.invalid:3128"})`, builds an `httpx.AsyncClient()` and asserts that the transport for `https://example.invalid` has a pool of type `AsyncHTTPProxy` (the same probe as `test_an_environment_proxy_is_kept`). So if httpx stops calling `urllib.request.getproxies`, either the setattr raises `AttributeError` (the name is gone) or the assertion fails (the name is unused); `_http.py` then needs a review.

<a id="d-4"></a>**D-4: #949 6a lives in `test_thread_routes.py`, mirroring the assignee route's test.** It is `test_a_query_other_than_limit_and_offset_in_range_is_refused`, parametrised `["sort=label", "limit=0", "limit=201"]`, calling the file's `thread(scene, query=...)` helper and `assert_problem(response, 400, "bad-query")`, as in `tests/unit/api/test_assignee_routes.py`. The proposal said "beside `test_comment_routes_adversarial.py`": same folder; `test_thread_routes.py` already owns the route's helper and fixture.

<a id="d-5"></a>**D-5: R-8 records both closes in one list.** In TC-1.5f, a local spy on `tarfile.TarFile.close` appends `"tar"` and the wrapped `_blobs` generator's `finally` appends `"generator"`, both to one list `order`; the test asserts `order == ["generator", "tar"]` and keeps its existing "leaves nothing" assertions. The shared helper `_spy_tar_close` stays as is (TC-1.5d and TC-1.5g use it). The builder shows the test red once with `aclosing` removed from `restore` (`blobs = _blobs_async(head, budget)`), then reverts that edit; the planted fault is never committed.

<a id="d-6"></a>**D-6: R-22 counts the planning reads of a batch PUT, two cases.** In `test_write_round_trips.py`, with the TC-2.1h pattern (`CountingTenancy`, a real `Session` opened with the guard, `reads_of`, the guard's own reads subtracted, the `at` callback of TC-2.1g to count only the planning pass): a `write_all` PUT of books (a lone class, no transformer) under a `CallerGuard` whose policy has `.with_slot_rules(...)` makes **1** stored read in the planning pass; the same under a policy without slot rules makes **0**. Written and green on today's code (DEC-4), green again after 1.11 and 1.12.
Assumed: `AccessPolicy.from_document(load_policy(SLOTS_POLICY))` without `.with_slot_rules(...)` has `has_slot_rules` False, as `test_aggregates_slots.py` `test_the_kit_policy_carries_the_resolved_slot_rules` suggests for a policy without resolved rules. The builder asserts `has_slot_rules is False` in the second case before counting, so a wrong assumption shows as that assertion, not as a wrong count.

<a id="d-7"></a>**D-7: R-24 adds one assertion to TC-2.1f.** `assert response.json()["label"] == "Ghent"`, the label that `put_root(scene, "Ghent", etag)` sends (helper in `tests/unit/api/tenant_requests.py`). Assumed: the 200 answer of a root replace is the root as JSON with `label`; if it is not, the builder stops and reports.

<a id="d-8"></a>**D-8: #949 6b refuses a non-empty `str` only.** Counterexample found: `declined_routes=""` is accepted today as no family; refusing every `str` would refuse it, a behaviour change beyond DEC-7. Every non-empty `str` already raises `ValueError` today (no family name is one character), so refusing only those changes the text, not the outcome. The check sits first in `checked_families`: `if isinstance(declined_routes, str) and declined_routes: raise ValueError(f"declined_routes is the string {declined_routes!r}, not a collection of family names: give ({declined_routes!r},)")`. The test is two rows added to the existing `FAMILIES` list that parametrises `test_a_family_name_is_checked_before_anything_is_created` in `test_declined_routes.py` (each row is `(declined, refused or None when accepted)`): `pytest.param("comments", "is the string 'comments'", id="a-bare-string")` and `pytest.param("", None, id="an-empty-string")`, the second pinning that `""` is still accepted. These are rows of an existing test, not a new test function (No-gos: "no new test beyond the 6 kept"); a message change with no test would be logic that can break unseen.

<a id="d-9"></a>**D-9: R-34 is one function, text verbatim.** `def _over_budget(limit: int) -> InvalidBody` in `tenant_archive.py` returns the exact message used today; `_Budget.charge` and `_Counted.read` `raise _over_budget(self._limit)`. The existing tests match only `"bytes"`, so the reviewer compares the string character for character (RISK-3).

<a id="d-10"></a>**D-10: R-32 renames from this table, no other.** A plain underscore drop collides with locals: `tenant_dump._head` binds `manifest = _manifest(...)` and `parsed = _parsed(...)`, so `manifest = manifest(...)` would raise `UnboundLocalError`; `member` is a local in `tenant_archive.py`. Hence:

| Today | Public name |
|---|---|
| `_add` | `add_member` |
| `_blobs_async` | `blobs_async` |
| `_Budget` | `Budget` |
| `_close_reader` | `close_reader` |
| `_close_writer` | `close_writer` |
| `_Counted` | `Counted` |
| `_Head` | `Head` |
| `_manifest` | `read_manifest` |
| `_member` | `next_member` |
| `_open_writer` | `open_writer` |
| `_parsed` | `read_graphs` |
| `_readable` | `readable` |
| `_Writer` | `Writer` |

`BLOBS`, `END`, `GRAPHS`, `HEADER_ALLOWANCE`, `MANIFEST` are public already. `_read`, `_blobs`, `_block_cost`, `_check_key`, `_finish`, `_DAMAGED`, `_DONE` stay private: tests monkeypatch `tenant_archive_module._read` and `._blobs`, and `tenant_dump.py` does not import the others. `tests/unit/testkit/test_model_guard.py` lists `tenant_archive.py:_Writer` and `:_Head` in `HAND_WRITTEN`; those two entries become `:Writer` and `:Head`. None of the new names is a removed keyword of `test_removed_keywords_adversarial.py`; `public-surface.json` maps only `rdf_persistence.__all__`, so it does not change.

<a id="d-11"></a>**D-11: R-20 drops only parameters the session holds.** `Session.tenant` is the session's tenant IRI as a string, `Session.principal` its principal, `Session.guard` the guard it was opened with; `Tenancy.tenant_session` opens the session with the same `tenant`, `principal` and `guard` that `create`, `replace` and `_plan` pass today, so production behaviour is the same. `_transformed(self, session, cls, iri, data, media_type, *, creating, stored=None)` and `_replace_triples(self, session, data, media_type, cls, iri, stored)` read them from `session`. `_plan` drops `principal`, which it only passed on to `_transformed` (its one caller, `write_all`, changes with it); it keeps `tenant` and `guard`, which it still uses. `_planning_read` and `_completed` keep their signatures. In the same file, R-26 corrects the docstring of `_replace_triples` and R-38a makes `Session.completed` test `stored is not None` (anchors table), which changes no behaviour: an empty stored graph is still a stored graph. If a builder finds a value not on the session, that parameter stays (proposal, Rabbit-holes). Test doubles: `TenancyDouble` and `CountingTenancy` open a session with the caller's guard or none; the only tests that pass a different guard than the session's (`test_aggregates_completed.py`, TC-2.1h) pass two non-`None` guards, and `_completed` tests only `guard is None`, so they stay equivalent (RISK-4).

<a id="d-13"></a>**D-13: #698 item 2 puts `WITH` and `WITH_LABEL` in `route_doc_constants.py`, beside `DEEP`.** `reach_queries.py` and `aggregate_openapi.py` both import them, so the parameter name and its one value are written once; the OpenAPI document does not change by a byte.

<a id="d-12"></a>**D-12: S11 removes two re-exports and repoints two tests.** `test_aggregate_validators.py` and `test_find_adversarial.py` import `_adapter`, `checked_find_values`, `find_items` and `refuse_values_not_of_the_slot` from `rdf_persistence.collaboration.services.find_checks`. In `aggregate_validators.py`, `_adapter as _adapter` and `checked_find_values as checked_find_values` go (unused inside); `find_items as find_items` becomes `find_items` (used inside); `refuse_values_not_of_the_slot` stays. `split-the-themes` D-5 (its task 4.2, not started) plans the same; whichever lands second finds it done (RISK-2).

## Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Drop the underscore of every `tenant_archive` name mechanically | Use the D-10 table | `manifest = manifest(...)` raises `UnboundLocalError` |
| Refuse every `str` in `checked_families` | Refuse a non-empty `str` (D-8) | `""` is accepted today; refusing it is a behaviour change |
| Reword the budget refusal while moving it | Copy it verbatim (D-9) | Tests match only `"bytes"`; a reword passes unseen |
| Move `_transformed` or `_replace_triples` code, or change `_planning_read`'s signature | Drop the named parameters only (D-11) | Three other changes edit `aggregates.py`; R-25 is out |
| Leave the planted fault of R-8 in the diff | Revert it before the task's gate | It is a demonstration, not a change |
| Add a session field when a value is missing | Keep that parameter | Proposal, Rabbit-holes |
| Edit `ALLOWED` in `test_removed_keywords_adversarial.py` | Leave it | `split-the-themes` owns it |
| Raise module-size ceilings for `aggregates.py` (563) or `session.py` (680) | Keep the files at or under their ceilings | Each refactor removes lines; a ceiling rise hides growth |

## Invariants

| Id | Invariant | Example (holds; breaks) | Write paths | Test per path |
|---|---|---|---|---|
| INV-1 | A replace reads the stored aggregate at most once in its planning (DD-12) | Holds: a batch PUT of books under slot rules reads once. Breaks: `_replace_triples` stops receiving `stored` and reads again | create: none; update: none; replace: `Aggregates.replace`; delete: none; bulk or import: `write_all` PUT; internal: none | replace: TC-2.1h (`own == 2`); bulk: the R-22 test of task 1.5 |
| INV-2 | A replace under a guard keeps the stored statements the caller cannot see | Holds: a hidden slot value survives a PUT. Breaks: R-20 makes `_replace_triples` read `session.guard` where the session holds no guard while the caller passed one | create: none; update: none; replace: `Aggregates.replace`; delete: none; bulk or import: `write_all`; internal: none | replace: `test_aggregates_completed.py` `[replace]`, TC-2.1h; bulk: `[write-all]` |
| INV-3 | A failing restore closes the blob generator, then the tar, and leaves nothing | Holds: a failing PUT ends with `["generator", "tar"]` and no graph. Breaks: `restore` drops `aclosing` | create: none; update: none; replace: none; delete: none; bulk or import: `tenant_dump.restore`; internal: none | bulk or import: TC-1.5f, task 1.4 |

## Error matrix

| Failure mode | How detected | Expected handling |
|---|---|---|
| A rename of D-10 shadows a local | `uv run pytest tests/unit/tenancy/test_tenant_dump.py` raises `UnboundLocalError` | Use the D-10 name; never an ad hoc one |
| A test monkeypatches a renamed name | `AttributeError` in `test_tenant_dump.py` | `_read` and `_blobs` stay private (D-10); any other hit is fixed in the same task |
| R-20 on a test double where the session's guard differs from the passed one and one is `None` | `test_aggregates_completed.py`, `test_write_round_trips.py`, `test_aggregates_slots.py` red | Stop; the builder reports the test; the parameter stays (D-11) |
| R-8's new test is green with the planted fault | Builder's red run in task 1.4 | The test is wrong; rewrite until red with the fault, green without |
| R-22's second case reads once | Task 1.5 red on today's code | Check `has_slot_rules` (D-6 assumption) before changing anything else |
| R-24's answer has no `label` | Task 1.6 red on today's code | D-7 fallback; report it |
| 6b refuses `""` | The `an-empty-string` row of D-8 goes red | Guard is `isinstance(..., str) and declined_routes` (D-8) |
| S11 leaves an importer of `_adapter` or `checked_find_values` from `aggregate_validators` | Grep over `rdf_persistence/`, `tests/`, `docs/`, `examples/` in task 1.13; collection error | Repoint it to `find_checks` |
| A refactored module grows over its ceiling | `make check-quality` (`test_module_size`) | Shrink the edit; do not raise the ceiling |
| `split-the-themes` lands first and moved a file named here | Rebase conflict | Find the item by symbol (anchors table), re-apply the same edit (RISK-1, RISK-2) |

## Risks

- **RISK-1: `split-the-themes` runs first in the same group and moves library modules.** Its stage
  4a moves `aggregates.py` and `aggregate_validators.py` imports (its task 4.2); its task 2.5 edits
  `HAND_WRITTEN` in `tests/unit/testkit/test_model_guard.py`, which task 1.10 also edits.
  `file-routes-per-class` and `delete-with-referenced` also name `aggregates.py`. Mitigation: every
  item is named by symbol as well as path; the second to land rebases; R-20 stays inside the two
  signatures.
- **RISK-2: S11 is planned twice.** `split-the-themes` D-5 also drops the re-export. Whichever lands
  second finds the imports already pointing at `find_checks` and skips that part; the lead notes it
  on that change's task 4.2.
- **RISK-3: the budget text is weakly pinned.** Tests match `"bytes"` only, so a typo in D-9's
  move passes. Mitigation: the reviewer compares the text; no new test (No-gos).
- **RISK-4: test doubles ignore the guard they are given.** `TenancyDouble`
  (`tests/unit/api/iri_policy_helpers.py`) and `CountingTenancy` open the session with their own
  guard. After R-20, a test that passed a guard to `Aggregates` but opened the session with none
  would change path. Today no such test exists (read on `d5188e9dd`); the error-matrix row covers
  one added later.
- **RISK-5: the GitNexus impact is stale.** The index is 14 commits behind and was not rebuilt
  (planner's brief). Read: `_transformed`, `_replace_triples`, `Session.completed`,
  `checked_families`, `_Budget` and `tenant_archive.py` LOW; `aggregate_validators.py` as a file
  CRITICAL upstream (540 impacted, 31 direct), which measures the whole hub module, not the two
  re-exports S11 removes. The lead re-runs `impact` after the stage-start reindex (task 1.14 and
  the stage-start note).
- **RISK-6: DEC-7 is the one text a caller reads.** A service-kit caller that matched the old
  message breaks. It is a `ValueError` at start-up, with a wrong argument; the lead decides on a
  CHANGELOG line (open question).

## Test strategy

All new and rewritten tests are in `tests/unit/**` and run in the unit lane; nothing moves tier.
TC-1.5f (R-8) keeps its "leaves nothing" assertions and now also proves the order; TC-2.1f (R-24)
keeps the 200 and the single `vet_root` and now also proves the body; the `FAMILIES` rows of
`test_declined_routes.py` all stay and two are added. The refactors add no test beyond D-8's rows:
they are pinned by the tests in the anchors table.

## Open questions

Written under the recommendation of each; the lead takes them to the owner.

1. **S11's CRITICAL file-level impact.** Recommendation: proceed; the change removes two unused
   re-exports with two test importers, and the CRITICAL reading counts every importer of the hub.
2. **S11 here or in `split-the-themes` 4.2.** Recommendation: here (this change is small and ready);
   `split-the-themes` 4.2 then finds it done (RISK-2).
3. **D-8's two test rows against the No-gos' "no new test".** Recommendation: keep them; they are
   cases of an existing test and pin DEC-7's only visible change and its edge.
4. **A CHANGELOG *Unreleased* line for DEC-7.** Recommendation: yes, one *Changed* line by the lead
   in the close task, since a caller can read the text.
