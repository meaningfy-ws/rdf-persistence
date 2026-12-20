# Hand-over: model-extension, after stage 1 (merge note)

Written 2026-12-08 by the stage 1 lead, restructured 2026-12-20 for the roadmap queue. Stages 2
and 3 came back from the deferred pool (D-19, D-20).

## Done: what stage 1 delivered

Branch `feat/model-extension-1`, rebased on `develop` `b7bd0457a` (0.40.0). Tasks 0.2 and 1.1 to
1.7 are ticked; 1.7 is #762 (D-13, D-14).

- **Anchored comments** (D-1 to D-3): `Comment.anchor`, a Web Annotation specific resource with a
  text quote or text position selector, checked against the target's parts, and taken and
  answered by `POST {member}/comments`.
- **A comment committed with its aggregate** (#762, D-14): `Discussion.comment` and
  `Collaboration.comment` take `transaction=`; `UnitOfWork.commit` takes `also=`.
- **File mappings** (D-4): `rp_files` maps `StoredFile` to `ldp`, `dcat`, `spdx` and `prov`
  terms; the model reference renders a "W3C mappings" row.
- **Compact IRIs expanded on write** (D-5): `Mapper.expanded`, applied by `UnitOfWork.commit`
  and wired by the service kit. A behaviour change, in the CHANGELOG.

## How it was checked

- Review set (repository override, `develop/agents.adoc#challenge`) on `d6f2f7461`: L1 alone,
  L2+L3, L4+L5; no blocker. The floor is D-16: F-1 to F-10 accepted and fixed in one pass,
  the rest declined with reasons. D-15's ask (task 1.7's tests written after the code) was
  checked by L1 and L2: TC-1.7-3 passed with `transaction=` ignored and was fixed (F-1); the
  fixer saw F-1, F-2 and F-4's tests red under a temporary mutation.
- Checker: verdict fail on two points, both fixed: three stage 1 scenarios had no test naming
  them (now marked), and the changed how-to pages kept their old `:page-checked:`. Three
  pages are dated 2026-12-07; `howto/store-and-read.adoc` keeps 2026-12-05, since only its
  stage 1 parts were checked. `make check-docs` passed.
- Gate runs before the last rebase found gaps the build's cut run had not reached, each fixed by a
  builder: the shape snapshot, the recorded faces and four module size ceilings (D-17); an
  order-dependent `a_part_of` helper; the metamodel's first `value_bounds` conformance case and
  its SHACL component.
- The rebase on `b7bd0457a`: generated files regenerated at each stop (P-0003); the module size
  ceilings merged with develop's, `transaction.py` at 322 (develop's base grew by 2 lines); the
  shape snapshot refreshed and holding both sides; three CHANGELOG entries the rebase had placed
  in the released 0.38.0 section moved back under `[Unreleased]`.
- GitNexus `detect_changes` against `develop`: HIGH, every flagged flow in the plan (`wire`, the
  compact IRI expansion, D-5; `comment` to `_require_open_of`, D-14; `doc_class`, the W3C
  mappings row, D-4). No owner stop (P-0064).
- `make check-all` on the rebased head (`0237f04e5`): passed, 12678 passed, 1 skipped,
  1 xfailed, coverage 96.56%. No adapter changed, so no
  `make test-containers`.
- `make check-map CHANGE=model-extension` lists 10 ADDED scenarios with no test, all of stages
  2 and 3 (the pool): rp-discussion 2 (the extension), rp-generation 3, rp-metamodel 1 (the
  extensible classes), rp-service-api 2 (the history), rp-uml-import 2. They are expected
  until those stages are built.

## Notes: for whoever takes up stage 2 or 3

- Read D-12 and the "At 0.2" notes under D-6 (stage 2) and D-9 (stage 3) first; re-run 0.2's
  checks against the `develop` of the day.
- Stage 3 owns D-15's choices that touch it and the `most_specific` CRITICAL impact (D-9 note).
- The open issues in `tasks.md`: a selector text cap and public names for
  `Transaction._require_open_of` and `_require_present` (stage 1 review); the full check of
  `howto/store-and-read.adoc`, the `discussion.py` split (D-17) and the upgrade note for RISK-2
  and RISK-3 at the next release (D-18).

## Open

none (D-18 settled everything: no toy prefix for TC-1.5-6; D-17's ceilings stand).

## Next

Stage 2 (the history), task 2.1 `Session.history`. Read first: tasks.md section 2, design.md D-6
and D-20. Branch `feat/model-extension-2`.
