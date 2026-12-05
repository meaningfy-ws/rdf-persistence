# From `generator-boundary` (B10), delivered 2026-12-05

B10 is complete on `develop` (stages 1 to 3: #839, #847 and the stage-3 PR). What B6 plans on:

- **RISK-9 of B10 (your RISK-10).** `rdf_persistence_generation/library_interface.py` names
  `rdf_persistence.api.services.documents` in `TESTKIT_ONLY`: the conformance kit under
  `rdf_persistence_generation/testkit/` reads a body exactly as the server does through
  `Documents`. Keep `Documents` importable from `api/services/documents.py`, or, in the PR that
  moves it, re-point `TESTKIT_ONLY` to its new module; `tests/generator/unit/test_library_interface.py`
  fails naming the module otherwise (every table's modules must exist).
- A library module the generator reads is listed in `READING` and is a manifest input: an edit to it
  stales every target until `make generate`. None of B6's six new modules is in `READING` today;
  adding one is a change its PR names.
- `TESTKIT_ONLY` matches a package exactly now (name, or name and a dot).
