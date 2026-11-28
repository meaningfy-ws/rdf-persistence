> Derives from: EPIC `langstring-followups` (proposal.md, DEC-1 to DEC-4).

One stage, one PR off `develop`. One builder, tests first; the lead runs the gates.

## 1. Stage 1: the findings under the floor

- [ ] 1.1 Tests, one acceptance per finding:
  - F-1 ([PD-1](design.md#pd-1)), `tests/feature/test_decimal_numbers.py`: the step's message and
    docstring name the entrypoint's 422 test; the feature passes.
  - F-3 ([PD-2](design.md#pd-2)), `tests/generator/unit/test_openapi_components.py`,
    `tests/generator/unit/test_ext_typescript.py`: the new tests pass and prove the rp-generation
    scenario "a type derived from decimal, and the property's text".
  - W4 ([PD-5](design.md#pd-5)), `tests/unit/persistence/test_mapper_lang_string.py`: four tests
    where there were two, the same rows and assertions, one idea each (row counts reported).
  - F-8 ([PD-4](design.md#pd-4)), both `decimal_numbers.feature` copies: aligned, `cmp` silent,
    no scenario text changed.
- [ ] 1.2 Refactors, every existing test green unchanged:
  - F-6 ([PD-3](design.md#pd-3)), `rdf_persistence_generation/components.py`.
  - W5 ([PD-6](design.md#pd-6)), `rdf_persistence/api/services/documents.py`.
- [ ] 1.3 Lead: `make generate` must leave the generated files byte-identical except the
  manifests' generator input hashes (`make check-generated` clean after their commit);
  `make check-all`, `make test-containers`; PR; archive.

## Verification

`make check-all`, `make test-containers`; `openspec validate langstring-followups --strict`.
