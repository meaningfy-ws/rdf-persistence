> Derives from: [`proposal.md`](proposal.md) (EPIC `file-hooks`), DEC-1 to DEC-7.

`S/`, `E/`, `T/`, `G/`, *file class*, *served file class*, *Stored*, *earlier aggregate*, *filled
slot*, *fill hook* and *service slots* are defined in `design.md`, Context. `C-n` is a fact of that
section, `F-n` a finding of `inputs/qa.md`. Two stages, one pull request each into `develop`,
stage 1 first (DEC-1). Each stage is one builder's, its tasks in the order written. The riskiest
task is 2.4 (it holds INV-1 to INV-3).

A task's `Files:` line names at most three source files; its test files and the files a `make`
target regenerates are listed after them.

**Precondition: met.** The owner said yes to the build on 2026-12-29 and confirmed INV-1 to INV-5
as `design.md` words them (`inputs/qa.md`, second round). What had to go first (the queued fixes,
`confirm-stored-write`, `comment-activity-graph`) is in `develop` at `86202132d`. Task 1.1 starts
with the merge of this plan. What a full gate and a stage's merge wait for is under "Gates of each
stage".

**The builder's worktree.** Tasks 1.1, 2.1 and 2.2 edit an input of generated manifests
(`rp_api_entrypoints.yaml`; `rp_core.yaml` and two modules of `G/`; RISK-7). The builder of each
stage works in a worktree of its own, branched from `develop`, and runs `make generate` there
after each such edit; the regenerated files go into that task's commit. Until `make generate` has
run, every pytest session of that worktree stops.

**Guards for builders** (`AGENTS.md`, pasted into each brief word for word by the lead): never run
by hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice; stop a process by PID
only.

## Shared files, and the order that follows

Read on 2026-12-30: the work this plan had to wait for is in `develop` (0.44.0), and the tasks below
are written against it. Two jobs are still open; their file lists were not available to this
session.

| Other work | Files it shares with the tasks below | What follows |
|---|---|---|
| Repairs from another chat | Not known; the records at least: every `rp-manifest.json`, `CHANGELOG.md`, `tests/audit/scenario-map.csv`, `llms.txt` and the reference partials | They merge before a stage does. The lead merges `develop` into the stage branch and reads the tasks' files again where they changed |
| The move of this repository to skillery 5.6.0 | None of the source files, by its name; it changes the check scripts | It merges before a stage does; the full gate runs with its scripts |

The order: stage 1, then stage 2. Building and narrow tests do not wait for the two jobs; the full
gate and the merge of a stage do. When `develop` is merged into a stage branch, take `develop`'s
copy of the scenario map and the manifests, run `make generate` and `make scenario-map` again, and
keep both entries of the changelog. Task 2.3 sets `NAMES` to the value on `develop` at its start
plus one (182 at `86202132d`).

## 1. A callback learns the earlier aggregate, and a removal calls its own (issue 1279)

Size: about 85 added lines outside tests and docs.

- [x] 1.1 Add `previous` and `remove` to the record, and give each callback a deep copy · D-1 · D-3 · DEC-5 · DEC-7 · small 25
  Files: `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`, `E/file_commit.py`,
  `E/kit_files.py`; test: `T/test_after_commit.py`; generated: `make generate` (the models, the
  manifests, the fixture library), `make refresh-snapshot` (`tests/fixtures/model-shape.yaml`),
  `make refresh-served-golden` (the served TypeScript golden)
  Steps:
  1. In the test file add `test_each_callback_gets_its_own_copy_of_previous`: build a
     `FileCommit` with `previous=Principal(id="urn:a")` and `change=FileChange.DOCUMENT`, call
     `tell_committed([first, second], commit, logging.getLogger())` where `first` sets
     `commit.previous.id = "urn:b"` and `second` records `commit.previous.id`; assert `"urn:a"`.
     Add `test_the_record_names_a_removal`: `FileChange.REMOVE.value == "remove"` and
     `FileCommit(tenant="t", aggregate="urn:x", version="1", principal="p",
     change=FileChange.UPLOAD).previous is None`. Run the file: red (no `previous`, no `REMOVE`).
  2. Edit the schema as D-1 says. Run `make generate`, `make refresh-snapshot` and
     `make refresh-served-golden`. Check that each regenerated difference holds `previous`, the
     value `remove`, a reworded description or a changed hash, and nothing else: if it holds more,
     stop and report to the lead.
  3. `tell_committed(callbacks: Iterable[AfterCommit], commit, log)`: loop over `callbacks`, pass
     `commit.model_copy(deep=True)`. In `KitFiles._committed` pass
     `self._kit.file_hooks.callbacks_of(str(cls.name))`.
  4. Run the file: green, with every test that was there unchanged.
  Reuses: `Any` of the same schema (the slot `label`, line 277).
  Keep: the five slots of `FileCommit` required, their ranges, and the three values of
  `FileChange`; the log step `after-commit-failed`, its `exc_info=traceable(error)` and `error_type`.
  Done when: `uv run pytest tests/unit/api/test_after_commit.py` passes and `make lint` is clean.
  Impact: `tell_committed` has one caller, `E/kit_files.py:69`. `FileCommit` is built there only.

- [x] 1.2 Hand the earlier aggregate from the write to the `after_commit` callbacks · D-2 · D-3 · DEC-5 · INV-4 · small 35 · after 1.1
  Files: `S/file_write.py`, `S/file_upload.py`, `E/kit_files.py`; test: `T/test_after_commit.py`
  Steps:
  1. Add to the test file, each over `served(after_commit={"Scan": [recorder]})` as
     `test_tc_2_5a` is:
     - a) rows 1 and 2 of the error matrix: upload a scan with the label "first", replace its
       bytes with a document whose label is "second", then change its document to the label
       "third". The three records hold `previous is None`, `previous.label == "first"` and
       `previous.label == "second"`, and each `previous` after the first is an instance of the
       generated `Scan` model.
     - b) row 3: with `monkeypatch.setattr(scene.service.kit.mapper, "from_graph", raises)` where
       `raises` raises `ValueError("x")`, a document change answers 200, the record's `previous`
       is `None`, and one log record at `WARNING` has `rp.step == "previous-undecoded"`. A second
       case raises a pydantic `ValidationError` over the stored label: the record has its
       `error.type` and no `exc_info`, and the label is not in `caplog.text`.
     - c) INV-4: with no `after_commit`, `kit.mapper.from_graph` replaced by a function that fails
       the test is not called by an upload, a replacement and a document change.
     - d) INV-5 on the two other paths: with a callback that raises and a second one, a
       replacement of the bytes and a document change each answer 200, log one `WARNING` with
       `rp.step == "after-commit-failed"`, and the second callback ran (as `test_tc_2_5c` does
       for an upload).
     Run the file: a) and b) red; d) green already, c) green already (nothing decodes today), which is expected:
     it guards step 3.
  2. Change the answers of `FileWrite.replace` and `FileWrite.change_document` and of
     `FileUpload._put_and_write`, `_store`, `upload` and `change_document` as D-2 says.
  3. In `KitFiles`: add `_previous` as D-3 gives it; `_committed` takes
     `(tenant, principal, callbacks, kind, iri, version, change, earlier)`, returns when
     `callbacks` is empty, and builds the record with
     `previous=None if earlier is None else self._previous(tenant, iri, kind, earlier)`. `upload`
     and `change_document` unpack the earlier aggregate, pass `cls` as `kind` and `stored[2]` as
     `version`, and answer what they answered.
  4. Run the file, then `T/test_file_upload.py`, `T/test_file_document_change.py` and
     `T/test_api_faces.py`: green, unchanged.
  Reuses: `Documents.stored_class`; `Mapper.from_graph` with `kit.models.named`, as
  `WriteTransformers.decode_stored` decodes; `log_extra`, `LogContext`, `error_type` and
  `traceable` as `E/file_commit.py` uses them.
  Keep: the signatures and answers of `ServiceKit.upload` and `change_document`; `FileWrite.add`;
  no read after the commit.
  Done when: the four test files pass and `make lint` is clean.
  Impact: `FileWrite.replace` is called by `FileUpload._store` and `FileWrite.change_document`
  only; `FileUpload.upload` and `change_document` by `E/kit_files.py:103` and `:144` only. Two
  tests replace `FileWrite.replace` and read no answer (D-2).

- [x] 1.3 Take `after_removal` at `install_service` · D-4 · DEC-6 · small 12 · after 1.2
  Files: `S/file_hooks.py`, `E/service.py`; tests: `T/test_after_removal.py` (new),
  `tests/toy_service.py`, `T/test_api_faces.py`; generated: `make docs-reference` (the reference
  partials and `llms.txt`)
  Steps:
  1. Write `test_a_wrong_key_or_callback_stops_the_start_up` in the new file, as `test_tc_2_5e`
     of `T/test_after_commit.py`: `ToyService(after_removal={"Book": [recorder]})` raises
     `ValueError` matching `after_removal`, and `{"Scan": [None]}` raises `TypeError`. Add
     `after_removal` to `ToyService.__init__` and its `install_service` call, beside
     `after_commit`. In `T/test_api_faces.py` add `("after_removal", K, "{}")` after the entry of
     `after_commit` in the face of `install_service`. Run both files: red.
  2. `FileHooks.__init__` gains `after_removal: Mapping[str, Sequence[Callable[..., object]]] = {}`,
     checked in the same loop; add `removal_callbacks_of`. `install_service` gains
     `after_removal` after `after_commit`, passes it on, and its docstring's paragraph on
     `after_commit` says: a removal calls no `after_commit` callback; `after_removal`, keyed the
     same, is called once a file's removal through the kit is committed, with the change `remove`
     and the removed aggregate as `previous`.
  3. Run `make docs-reference`. Run both test files: green.
  Reuses: the key check `_is_file_class` and the loop of `FileHooks.__init__`.
  Keep: the type `AfterCommit` for both arguments; no new public name.
  Done when: both test files pass, `make lint` is clean.
  Impact: `FileHooks(` is built at `E/kit.py:197`, `E/service.py:262` and
  `T/test_file_validators.py:173`; the new argument is optional. `install_service`'s face is
  pinned by `T/test_api_faces.py`.

- [x] 1.4 Call the removal callbacks after a file's removal · D-4 · DEC-6 · INV-4 · INV-5 · small 18 · after 1.3
  Files: `S/file_removal.py`, `E/kit_files.py`; test: `T/test_after_removal.py`; generated:
  `make docs-reference` (`docs/modules/ROOT/partials/reference/python-api.adoc` prints the
  answer of `remove_with_files`)
  Steps:
  1. Add, each over `served(after_removal={"Scan": [recorder]}, after_commit={"Scan": [other]})`:
     - a) row 4: a REST `DELETE` of an uploaded scan answers 204; `recorder` saw one record with
       `change == FileChange.REMOVE`, `version` the `ETag` the upload answered, `aggregate` the
       scan's IRI, `principal == principal_of("ada")` and `previous.label` the uploaded label;
       `other` saw the upload only.
     - b) row 4 over GraphQL: `deleteScan`, as `test_a_delete_removes_the_document_and_the_bytes`
       (`T/test_graphql_files.py:253`) sends it, over a service started with the same
       `after_removal`; one record with the change `remove`.
     - c) row 5: a `DELETE` with a stale `If-Match` answers 409 and `recorder` saw nothing.
     - d) row 7 and INV-5: with a callback that raises, the `DELETE` answers 204, one `WARNING`
       has `rp.step == "after-commit-failed"`, and a second callback still ran.
     - e) row 6: `kit.remove_with_files` of the scene's book calls no callback.
     Run the file: a), b), d) red; c) and e) green already, which is expected.
  2. `file_removal.remove_with_files` answers the `Stored` it read (`found = await
     session.stored_graph(iri)`, returned after the blobs are deleted); its docstring says so.
     Run `make docs-reference`.
  3. `KitFiles.remove_with_files` follows steps 1 to 3 of D-4.
  4. Run the file and `T/test_remove_with_files.py`, `T/test_after_commit.py` (`test_tc_2_5d`
     stays as it is): green. Mark the tests of tasks 1.1 to 1.4 with the `spec` markers of the
     scenarios of `specs/rp-file-store/spec.md` named in `features/file-hooks.feature`.
  Reuses: `Documents.served_class` (raises `StoredDataInvalid`), `_committed` and `_previous` of
  task 1.2.
  Keep: `remove_with_files` checks no class and raises what it raised; the callbacks run after
  the blobs are deleted.
  Done when: the three test files pass and `make lint check-quality` is clean.
  Impact: `file_removal.remove_with_files` is called by `E/kit_files.py:202` and by tests that
  ignore its answer (`T/test_remove_with_files.py`,
  `tests/integration/tenancy/test_tenant_sweep.py:133`, `tests/library_app.py:131`); it is public
  as `rdf_persistence.api.remove_with_files`.

- [x] 1.5 Say it on the page and in the records · D-1 · D-4 · DEC-6 · small 0 · after 1.4
  Files: `docs/modules/ROOT/pages/howto/serve-collaboration-routes.adoc`, `CHANGELOG.md`;
  generated: `tests/audit/scenario-map.csv` (`make scenario-map`)
  Steps:
  1. In the section `[#file-checks]`, under "After a commit.": the record's `previous` (the model
     of the earlier aggregate; none after an upload and when it does not decode), with the
     example of a file moved from one edition to another; `after_removal`, its record, and what
     calls none (a cascade, a tenant's deletion, a session used directly), and the two
     differences D-4 names (which class's callbacks run; a removal callback runs inside the
     caller's open session, so it hands long work on, RISK-11). Also: a write answered 503 because
     its commit stayed unconfirmed calls no callback, though the change may be stored (row 23);
     and a callback's error is logged with its text, so that text quotes no value of the file or of
     `previous` (D-3). Move the page's `:page-checked:` to the day of the edit.
  2. `CHANGELOG.md`, `[Unreleased]`, under `### Added` (add the heading when the section has
     none; it is empty at 0.44.0): one entry naming
     `file-hooks`, `FileCommit.previous`, `FileChange.remove` and `after_removal`.
  3. Run `make scenario-map`, then `make check-docs`.
  Reuses: the wording of the docstring of task 1.3.
  Keep: no new page.
  Done when: `make check-docs` passes and `make check-map CHANGE=file-hooks` reports no unmarked
  scenario of the two stage-1 requirements.
  Impact: none; pages and records only.

## 2. A fill hook fills a file's slots from its bytes (issue 1278)

Size: about 115 added lines outside tests and docs. All tests of tasks 2.3 to 2.6 use the schema
copy of D-10, built by a fixture `filled_schema` in the new `T/test_file_fills.py`:
`scans_with(tmp_path, "      rp_load_as_graph: true\n", "      rp_load_as_graph: true\n      rp_derived: label description\n")`,
and the hook `counts(name, media_type, content, graph)`, which answers
`{"label": f"{len(graph)} statements", "description": name}`.

- [x] 2.1 Let a file class carry `rp_derived` · D-5 · DEC-2 · small 12
  Files: `rdf_persistence/model/rp_core.yaml`, `G/checks/hard/classes.py`; test:
  `tests/generator/unit/test_hard_check.py`; generated: `make generate`
  Steps:
  1. In the test file change the row `Derived("scans.yaml", SCAN_PATH, SCAN_PATH +
     "      rp_derived: label\n", "Scan", "label", "neither")` to expect no problem (fragment
     `None`), and add the row `Derived("books.yaml", BOOK_PATH, BOOK_PATH +
     "      rp_writes: service\n      rp_derived: label\n", "Book", "label", "neither")`, so the
     scenario "on a service-written root" keeps a test. Add a row that plants
     `rp_derived: file_key` on `Scan` and expects `"internal"`. Run the file: the first row red.
  2. Change `_derived_problems` (the condition and the message; the rows' fragment `"neither"`
     still matches) and the description of `rp_derived` as D-5 says. Run
     `make generate`; the differences are the description and changed hashes.
  3. Run the file: green.
  Reuses: `served_roots`, `is_stored_file`, `_family_names`, `_ancestor_names`.
  Keep: `_bad_derived_slot`; the refusal for a root annotated `rp_writes: service` that is no
  file class.
  Done when: `uv run pytest tests/generator/unit/test_hard_check.py` passes, `make lint` is clean.
  Impact: `_derived_problems` is called by the class check of the same module only.

- [x] 2.2 Show a filled slot read-only in the API description · D-5 · DEC-2 · small 5 · after 2.1
  Files: `G/components/properties.py`; tests: `tests/generator/unit/test_openapi_components.py`,
  `tests/generator/unit/test_ext_form_hints.py`; generated: `make generate` (hashes only: no
  committed schema names a filled slot)
  Steps:
  1. In `test_openapi_components.py` add a test beside
     `test_a_derived_slot_is_not_required_by_the_write_form`: over a copy of the toy whose `Scan`
     carries `rp_derived: label`, the component `Scan` has `label` with `readOnly: true`, and the
     component `Book` of a copy whose `Book` carries `rp_derived: label` has no `readOnly` on
     `label`. In `test_ext_form_hints.py` add the case of a file class to the parametrized
     `test_a_derived_toolkit_filled_or_bookkeeping_slot_is_read_only` (it passes without a code
     change, C-7). Run: the component test red.
  2. In `shown_properties`, when `is_stored_file(view, view.get_class(name))`, add the JSON names
     of `derived_slots(view, name)` to `read_only`. Run `make generate`.
  3. Run both files: green.
  Reuses: `derived_slots` (`schema_families.py`), `json_name`, `is_stored_file`.
  Keep: the component of a class that is no file class; `G/extensions/form_hints.py`; the
  TypeScript generator and the client template.
  Done when: both test files pass, `make check-generated` reports nothing stale, `make lint` is
  clean.
  Impact: `shown_properties` has one caller, `G/components/forms.py:51`.

- [ ] 2.3 Take `file_fills` at `install_service` and check it · D-6 · DEC-3 · small 60 · after 2.2
  Files: `S/file_hooks.py`, `E/service.py`, `rdf_persistence/__init__.py`; tests:
  `T/test_file_fills.py` (new), `tests/toy_service.py`, `T/test_api_faces.py`,
  `tests/unit/package/test_public_surface.py`; generated: `tests/fixtures/public-surface.json`
  (`make refresh-surface`), the reference partials and `llms.txt` (`make docs-reference`)
  Steps:
  1. In the new test file write the fixture and the hook named above and one test per message of
     D-6, each `ToyService(schema=…, file_fills=…)` in `pytest.raises`. `good` is
     `{"CatalogueFile": counts}`; the order of the checks (D-6) decides which message comes
     first, so each case gives every other class what it needs:
     - no hook: `file_fills={}` (`match="CatalogueFile: no fill hook fills"`);
     - a wrong key: `{**good, "Scan": counts}` and `{**good, "Book": counts}`
       (`"no served file class that names filled slots"`; `Scan` names none in this copy);
     - a value `None`: `{"CatalogueFile": None}` (`TypeError`);
     - check 2: a copy whose `rp_derived` is `label sha256`, with `good` (`"set by the service"`);
     - check 3: no slot of `CatalogueFile` is held, and the fixture gains none. On the first
       copy with `good`, after `monkeypatch.setattr("rdf_persistence.api.services.file_hooks.is_held",
       lambda view, slot: slot.name == "label")`, the start-up raises `"holds its values"`
       (`file_hooks.py` imports `is_held` by name, so the patch reaches it);
     - check 4: a copy with two edits, `rp_derived: label description` on `CatalogueFile` and
       `is_a: CatalogueFile` plus `rp_derived: scan_of` on `Scan` (the `is_a` edit of
       `T/test_graphql_files.py:459`; `scans_with` makes one edit, the second is a `replace` on
       the copied `scans.yaml`), with `{**good, "Scan": counts}` (`"its filled slots differ"`);
     - row 21: the same copy without `rp_derived` on `Scan`: `good` alone raises
       `"Scan: no fill hook fills"`, and `{**good, "Scan": counts}` starts;
     - the service starts with `good` on the first copy.
     Unit tests of `FileHooks` over `hooks_of`-style construction
     (`T/test_file_validators.py:173`):
     - `filled` answers JSON names: over a copy whose `Scan` carries `rp_derived: scan_of` and
       whose slot `scan_of` is given `alias: of_book`, `filled("Scan") == ("of_book",)`, and
       `filled("Book") == ()`;
     - row 12: `fill` with a hook that answers `{"label": "x", "title": "y"}`, with one that
       answers `["x"]` and with one that answers `{"label": date(2026, 1, 1)}` raises
       `TypeError` naming the hook, and one that raises `ValueError("secret")` a `RuntimeError`
       naming the hook and `ValueError`; the messages quote neither the answered values nor
       `secret`;
     - `fill` with a hook that answers `{"label": None, "description": "d"}` gives
       `{"description": "d"}`.
     Add `file_fills` to `ToyService` and to the face in `T/test_api_faces.py`, after
     `after_removal`. Run: red.
  2. Add `FileFill`, the argument `fills`, the checks in D-6's order, `filled`, `has_fill` and
     `fill` to `S/file_hooks.py` as D-6 says.
  3. `install_service` gains `file_fills` after `after_removal`, passes it as `fills`, and its
     docstring gains a paragraph on it. Export `FileFill` from `rdf_persistence/__init__.py` in
     the two places `FileValidator` is (lines 359 and 601).
  4. Set `NAMES` in `tests/unit/package/test_public_surface.py` to its value plus one and add
     "file-hooks' FileFill" to its comment; run `make refresh-surface` and `make docs-reference`.
  5. Run the test files of this task: green.
  Reuses: `_run`'s way of calling a rule; `derived_slots`, `family`, `is_held`
  (`schema_families.py`); `json_name`, `flag` and `RpAnnotation.TOOLKIT_FILLED`
  (`schema_annotations.py`); `SERVICE_SLOTS`. Check 2's `toolkit_filled` branch has no test of
  its own: it shares the message and the line of the service-slot branch.
  Keep: `validate`, `callbacks_of`, the checks of the other three arguments; a `FileHooks(view)`
  with no served class raises nothing.
  Done when: the four test files pass; `from rdf_persistence import FileFill` works; `make lint`
  is clean.
  Impact: as task 1.3. `S/file_hooks.py` imports `S/multipart_upload.py` (same package, no
  cycle: that module imports no hook).

- [ ] 2.4 Call the fill hook in the upload and store its answer · D-7 · DEC-3 · DEC-4 · INV-1 · INV-2 · INV-3 · small 20 · after 2.3
  Files: `S/multipart_upload.py`, `S/file_upload.py`; test: `T/test_file_fills.py`
  Steps:
  1. Add, each over `served(schema=filled_schema, file_fills={"CatalogueFile": counts})` unless
     said, uploading a Turtle file of two statements to `/catalogue-files` with a document that
     names neither filled slot (the helpers `send` and `uploaded` of `T/file_scene.py`):
     - a) INV-1, INV-2: the answer is 201 with `label == "2 statements"` and `description` the
       file's name; a `GET` answers the same document and the same `ETag`; the hook was called
       once with the stored media type, the bytes and a graph of two statements.
     - b) row 10: a document naming `label` is 422, the detail names `label`, and the count of
       blobs (`blobs(scene)`) is unchanged; the same document on `PUT …/content` of a stored
       file is 422, and a `GET` shows the earlier `ETag`.
     - c) a hook written as `async def` is awaited and its answer stored.
     - d) INV-1, INV-2 on a replacement: `PUT …/content` with a file of three statements answers
       `label == "3 statements"` at the `ETag` a `GET` then shows; the hook ran twice in all.
     - e) row 11: a hook raising `InvalidBody("no")` gives 422 whose detail holds "no"; no
       aggregate and no blob more.
     - f) row 12: a hook raising `KeyError`, and one answering `{"title": "x"}`, give 500; nothing
       more is stored.
     - g) row 13: a hook answering `{"description": "d"}` (the required `label` left out) gives
       422; nothing more is stored.
     - h) INV-3 on a replacement: with the hook of e) switched on after the upload (a flag the
       hook reads), `PUT …/content` is 422, a `GET` shows the earlier label, `sha256` and
       `ETag`, and the count of blobs is unchanged.
     - j) rows 14 and 15: an upload whose bytes are no Turtle, and one whose document is `[]`,
       are 422 and the hook was not called.
     Row 19 has no test: the node limit is the parser's, tested in
     `T/test_documents_strict.py`. Row 22 is tested in task 2.6 d), where the helpers for a
     slot policy are.
     - i) INV-4: over `served()` with the committed schema, an upload to `/catalogue-files`
       stores the document's own label, as today. Row 18 has no test: a kit without
       `install_service` is built by no helper of `T/`, and its behaviour follows from
       `filled(cls)` and the absent hook (D-6).
     Run the file: a) to d), e) (by its detail), f) and h) red. Green already, as guards: g)
     (the document lacks the required `label` today too), i), and both cases of j) (the write
     and `plain_body` refuse them today).
  2. `refuse_service_slots(document, filled=())` as D-7 step 3 says.
  3. `FileUpload._store` as D-7 steps 1, 3 and 4 say; import `json` and `parse_graph`
     (`rdf_persistence.persistence.services.loading`).
  4. Run the file and `T/test_file_upload.py`, `T/test_file_graph_load.py`,
     `T/test_file_validators.py`, `T/test_upload_memory.py`: green.
  Reuses: `Documents.plain_body`; `parse_graph`; `FileHooks.fill` of task 2.3.
  Keep: the order format check, validators, refusal of the document; nothing is put before the
  hook has answered; `FileWrite` unchanged in this task.
  Done when: the five test files pass and `make lint` is clean.
  Impact: `refuse_service_slots` is called at `S/file_upload.py:147` and `:203` and by
  `T/test_file_upload.py`; the new argument is optional.

- [x] 2.5 Keep the filled slots on a document change · D-8 · DEC-2 · INV-2 · small 10 · after 2.4
  Files: `S/file_upload.py`, `S/file_write.py`; test: `T/test_file_fills.py`
  Steps:
  1. Add, over the service of task 2.4 with a counter in the hook:
     - a) row 16: a `PUT` of the member with the document `{}` answers 200 with the stored
       `label` and `description` (the required `label` is kept, so the document is valid).
     - b) row 10: a `PUT` whose document names `description` is 422 and a `GET` shows the stored
       document at the earlier `ETag`.
     - c) the hook's counter did not move in a) and b).
     Run: a) and b) red.
  2. `FileUpload.change_document` and `FileWrite.change_document` and `_kept_values` as D-8 says.
  3. Run the file and `T/test_file_document_change.py`: green.
  Reuses: `Documents.slot_predicates`.
  Keep: what `_kept_values` keeps today; `FileWrite.replace`.
  Done when: both test files pass and `make lint` is clean.
  Impact: `FileWrite.change_document` is called by `FileUpload.change_document` only;
  `_kept_values` by `FileWrite.change_document` only.

- [x] 2.6 Leave the filled slots out of GraphQL's file update · D-9 · DEC-2 · INV-2 · small 8 · after 2.5
  Files: `E/graphql_mutations.py`, `E/surface_files.py`; test: `T/test_graphql_file_fills.py` (new)
  Steps:
  1. Write, with the helpers of `T/graphql_files.py`, GraphQL switched on as
     `T/test_graphql_files.py` switches it, over a copy of its own:
     `scans_with(tmp_path, "      rp_path: scans\n", "      rp_path: scans\n      rp_derived: description\n")`
     and `file_fills={"Scan": named}`, where `named(name, media_type, content, graph)` answers
     `{"description": name}` (`Scan` loads no graph, so `graph` is `None`):
     - a) row 17: the input type of `updateScan`'s `set` has the field `label` and no field
       `description`.
     - b) `updateScan` setting `label` answers the new label and the stored `description`, and a
       `GET` over REST shows both.
     - c) over the copy of task 2.4, where both plain slots of `CatalogueFile` are filled, the
       schema has no `updateCatalogueFile` (a patch with no field gives no update, as
       `_file_patch` answers `None` today) and still has `deleteCatalogueFile`.
     - d) row 22, the owner's answer 4: over `library(toy_args={"schema": <the copy of this
       task>, "file_fills": {"Scan": named}, "rules": <policy>})`, where the policy is built as
       `hiding_policy()` of `T/test_graphql_files.py:201` builds its own, with
       `"slot_name": "description"` (a helper in the new file; `Scan.description` is then for a
       cataloguer alone, and a librarian may still modify a scan). An upload over REST by ada,
       sent with `send(scene, doc=…)` of `T/file_scene.py` with a document that does not name
       `description`, answers 403, and `blobs(scene)` and the listing of scans are as before.
       The same upload by mia, after `grant_role(scene, "mia", "cataloguer")`, answers 201
       with `description` the file's name.
     Run: red (a: the field is there; b: 422, the document sent back names a filled slot; c: the
     update is there). d) is green already, the upload being task 2.4's: it proves the answer
     the how-to gives. If d) is not green, stop and report to the lead: the documented answer
     would be wrong, and that is the owner's decision.
  2. Change `_file_patch`, `_file_writes_of` and `change_file_document` as D-9 says.
  3. Run the file, `T/test_graphql_files.py` and `T/test_graphql_file_attacks.py`: green.
  Reuses: `FileHooks.filled` of task 2.3 (`kit.file_hooks`); the argument `not_sent` of
  `changed_document` (`S/document_size.py`); for d), `load_policy`,
  `SLOTS_POLICY`, `load_role_definitions`, `ROLES`, `grant_role` and `library` as
  `T/test_graphql_files.py` imports them.
  Keep: `_NOT_SENT`; the size check `require_sendable`; the update and delete of a class with no filled slot.
  Done when: the three test files pass and `make lint check-quality` is clean.
  Impact: `_file_patch` is called by `_file_writes_of` only, `_file_writes_of` at
  `E/graphql_mutations.py:97` only; `change_file_document` by `_change_file` only.

- [x] 2.7 Say it on the pages and in the records · D-5 to D-9 · DEC-2 · DEC-4 · small 0 · after 2.6
  Files (pages and records, no source file): `docs/modules/ROOT/pages/howto/serve-collaboration-routes.adoc`,
  `howto/files.adoc`, `howto/model.adoc`, `architecture/generation.adoc`,
  `reference/upgrade-notes.adoc`, `CHANGELOG.md`;
  generated: `tests/audit/scenario-map.csv` (`make scenario-map`)
  Steps:
  1. Mark the tests of tasks 2.1 to 2.6 with the `spec` markers of the scenarios named in
     `features/file-hooks.feature` (it names every scenario of the three spec deltas).
  2. `[#file-checks]`: a part "Fill fields from the bytes" with the model lines
     (`rp_derived` on the file class), the hook's four arguments and its answer, when it runs and
     when not, that it answers JSON values, what a refusal or a failure answers (rows 11 to 13
     and 19), the start-up errors (rows 9, 20 and 21), and the warning of RISK-2 (a client that
     sends back a whole document must drop the filled slots; the typed client does not say so)
     and RISK-1 (files stored before), and that the text of a hook's error quotes no content of the
     file (D-6). `howto/files.adoc`: one sentence and a link where the document
     of an upload is described. `howto/model.adoc`, section `[#derived-slots]` (lines 341-398): one
     paragraph that the annotation on a file class names the slots a fill hook fills, with a
     link to `[#file-checks]`; the sentence of lines 357-359 (not on a service-written root)
     gains "except a file class"; the rule cell of line 393 names the file class too, and the
     message of line 394 takes its new wording (D-5).
     `architecture/generation.adoc`: the row of `rp_derived` (line 66) gains
     "or on a file class, where the slots are those a fill hook fills". The warning of RISK-13
     goes into the part of `[#file-checks]`. Move the four pages' `:page-checked:`.
  3. `CHANGELOG.md`, `[Unreleased]`, `### Added`: one entry naming `file-hooks`, `file_fills`,
     `FileFill` and `rp_derived` on a file class, with the sentences of RISK-2 and RISK-12.
     `reference/upgrade-notes.adoc`, `[#unreleased]`: the notes of RISK-2 and RISK-12, because
     that page keeps one for each breaking entry of the changelog.
  4. Run `make scenario-map`, then `make check-docs`.
  Reuses: the docstring of task 2.3.
  Keep: no new page; no consumer term (the example is an RDF file whose statements are counted).
  Done when: `make check-docs` passes and `make check-map CHANGE=file-hooks` reports no unmarked
  scenario.
  Impact: none; pages and records only.

## Gates of each stage (the lead)

`make reindex-graph` and `impact` on the symbols of the stage's `Impact:` lines at the stage's
start (RISK-9); `make check-all` once before the pull request and once after the fix pass. No
adapter changes in this plan, so no `make test-containers`; if one does change, run it too.

- **Waits for two jobs.** No full gate is run and no stage is merged until the repairs from another
  chat and the move to skillery 5.6.0 are in `develop`. The coordinating chat tells the lead when
  both are in; the lead then merges `develop` into the stage branch before its full gate.
- **The machine.** One full gate on this repository at a time, with `TMPDIR` under
  `/home/lps/.cache/agent-tmp` and at least 8 GB of memory free. `make check-all` took up to 41
  minutes on a busy machine: a limit of 30 minutes is too short.
- **Before every merge** an independent review. No release is part of this change.
- **Models.** Opus for the lead, reviewers and testers; Opus or Sonnet for builders. No Fable.
