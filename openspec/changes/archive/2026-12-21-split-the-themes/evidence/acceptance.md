# Acceptance: split-the-themes

Date: 2026-12-20. Verdict: **accepted**, every criterion passes.

The owner's standing accept (2026-12-20): "Merge whatever possible, accept all, and execute next
via bot"; "yes align both". Taken as `accept split-the-themes` for a report in which every
criterion reads pass.

Checked on `develop` at `9c9dd9253` (every stage PR merged: #870, #1072, #1094, #1097, #1103,
#1108, #1114, #1117, #1120). The face, size, mint, bundle and public-surface tests of the change,
and `tests/unit/tenancy`, passed in one run; `lint-imports` kept 61 contracts, broke none.

| Spec | Criterion | Evidence | Verdict |
|---|---|---|---|
| rp-developer-checks | A module holds at most 300 lines; listed ceilings; generated and exempt modules | `tests/unit/tooling/test_module_size.py` green; the listed modules are of the api and persistence themes, none of the change's | pass |
| rp-messages | An activity id is minted in one place; one `urn:uuid:` literal; ids unchanged | `tests/unit/provenance/test_activity_mint.py` green; `activity_ids.py` mints, `URN_UUID` lives in `iris/domain/layout.py` | pass |
| rp-package-boundaries | Faces keep members; moved names not re-exported; tool faces keep `__all__` | the faces' tests (testkit, core, rule, collaboration, tenancy) green | pass |
| rp-package-boundaries | A part does not import its face | import-linter: 61 contracts kept, 0 broken | pass |
| rp-package-boundaries | No themed module listed with a ceiling after the last stage | CEILINGS holds only api and persistence modules | pass |
| rp-tenancy | `Tenancy` takes `SessionInvariants` and `TenantSessionOptions`; old keywords refused; keys from the mapper; root names | `tests/unit/tenancy/test_tenancy_bundle.py` green | pass |

## Not done

Task 6.2's remainder (close issues #819 to #822 and #1054, tell the first consumer's owner the
moved paths and the `Tenancy` break) waits on the owner. Nothing was sent. No release.
