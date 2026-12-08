# Design: a dependent goes with a root it references

PLAN of EPIC `delete-with-referenced` ([proposal.md](proposal.md)); DEC-1 to DEC-3 stand. Goal:
#967's acceptance, in-process and on the generic route. Out: the no-gos; `extensions/asciidoc.py`.

## Context: anchors on `develop` 875155c58

| Anchor | Found |
|---|---|
| `persistence/services/dependence.py:link_pairs`, `discovery_query` | Queries join on `VALUES (?t ?pointer)`: the cascade follows predicates |
| `persistence/services/cascade.py:Cascade.expand` | One query per level; found parts in `_cascaded` (naming, PD-10) |
| `persistence/services/commit_request.py:_kind`, `access/services/guard.py:_require_not_prohibited` | A cascaded part is `CASCADED`: no grant, only a delete Prohibition refuses (DD-31) |
| `persistence/services/transaction.py:_collect_removal` | `prepare_remove` (delete rules), loaded graphs, registry entries |
| `schema/services/schema_structure.py:dependence_links` (READING) ; `served_structure.py:whole_class_iris` → `api/entrypoints/aggregate_openapi.py` | Builds `DependenceLink`; the classes whose DELETE lists 413 |
| `persistence/services/referrers.py:dependent_records_query` | Records dropped with the root they point at (PD-15) |

Seed out of date: `reference/rules-and-checks.adoc` holds no delete rule (the rules are in
`howto/model.adoc`, the delete in `howto/store-and-read.adoc#refuse-referenced`). #932 is open; no
code shared with it.

## Decisions

| Id | Decision | Options weighed | Reason |
|---|---|---|---|
| <a id="d-1"></a>D-1 | `DependenceLink` gains `swept_pointers`: the predicate IRIs of the link's marked slots | a second list wired through 7 files; a flag on mixed links; marked pairs in `dependent_records` | One field, no wiring. `dependent_records` is rejected: `CASCADED`, no version guard, no loaded graphs, parts or delete rules |
| <a id="d-2"></a>D-2 | The mark is read from the class naming `rp_dependent_on`; subclasses inherit it; a differing subclass fails generation | per-class marks | One mark per link; narrows DEC-3 (Q1) |
| <a id="d-3"></a>D-3 | Discovery rows carry `?by` (0 pointer, 1 mark) and select `(MIN(CONCAT(STR(?by), " ", STR(?w))) AS ?key)`; `discovered` splits it, so the whole and the kind come from one row. `by` 1 parts go to `_swept` and `_cascaded`. With no link carrying `swept_pointers`, `develop`'s template is sent unchanged and `discovered` reads both row shapes | a second pass; `MIN(?w)` beside `MIN(?by)` (whole and kind from different rows) | Chains in the existing loop; the right origin named |
| <a id="d-4"></a>D-4 | A swept record is `REMOVED` (full delete decision) | DD-31 | DEC-2; #967 acceptance 3 (Q2) |
| <a id="d-5"></a>D-5 | `link_pairs` adds the marked pairs (no-late-part guard and diagnosis); `note_part` keeps marked targets in `_swept_targets`, never `_parts`; `refuse_parts_of_removed` reads both | referrer guard alone | Leaves no dangling record; `_parts` would make `check_wholes` guard X as a whole |
| <a id="d-6"></a>D-6 | Generator rules G1 to G4 (`BoundaryRule.DEPENDENCE`); a boolean value (`hard.py`) | | DEC-3 |
| <a id="d-7"></a>D-7 | Toy `audits.yaml`: `Auditor` (`auditors`, `refuse`); `Audit.led_by` → `Auditor`; `AuditResult.checked_by` → `Auditor`, multivalued, marked | a schema copy per test | Served on the route; one regeneration (1.1) |
| <a id="d-8"></a>D-8 | `DependenceLink.swept_classes` (the concrete classes the marked slots range over); `whole_class_iris` returns `whole_classes` and `swept_classes` | compute from the view in `kit_wiring` | DELETE of `Auditor` documents its 413 (E3); `whole_class_iris` now means "classes whose delete cascades" |

## Worked example

Auditor X; audit A1 with result R1 (`checked_by` X, finding F1, loaded graph L1); audit A2
`led_by` X. `DELETE /auditors/X`: level 1 finds R1 (`by` 1), level 2 F1 (`by` 0). A2 is outside the
removed graphs: 409 `in-use` naming A2 only, nothing removed. Without A2: 204; X, R1, F1, L1 gone.

## Error matrix

Nothing is written on any row: refusals before sending send nothing; guards fail the one update.

| Id | Failure | Detected by | Response |
|---|---|---|---|
| E1 | caller may not delete a swept record | `require_commit` | 403 / `Forbidden`, no IRI |
| E2 | an unmarked referrer of a refusing root | referrer guard | 409 `in-use` naming it only |
| E3 | removal and found > `max_roots` | `_discover` | 413 / `CommitTooLarge` |
| E4 | a record naming X written after discovery | no-late-part guard | 409 `conflict` "a part of X was added since its parts were read; retry" |
| E5 | the same commit adds or replaces a record naming X through a mark | `refuse_parts_of_removed` | `Conflict` naming both: `<record> goes with <X>, which the same commit removes` |
| E6 | a delete rule refuses a swept record | `prepare_remove` | its `Refused` / `RuleRefusal` |
| E7 | a swept record updated (marked or not any more) or deleted after discovery | version guard, `CommitRefusals._reasons` | 409 `conflict` "a part of X changed since the delete read it"; a retry discovers afresh |
| G1 | mark on a class with no pointer | `dependence_problems` | `marks <slot> rp_delete_with_referenced but has no rp_dependent_on` |
| G2 | marked slot owned, inlined, or not over served roots | same | `marked slot <slot> is no reference to a served root: <why>` |
| G3 | the pointer slot marked | same | `marks its pointer slot <slot>: a part already goes with its whole` |
| G4 | a subclass marks unlike its base | same | `<class> marks <slot> unlike <base>: mark it on <base>` |

E5's counterpart: R1 held and replaced without X in the same commit is skipped (`held`) and kept.
A swept record the caller may not read is named as X (`Cascade.named`). A record reached by pointer
and mark at one level is `CASCADED`; one first reached by a mark stays swept (stricter, accepted).

## Anti-patterns

| Do not | Do instead | Why |
|---|---|---|
| add a marked slot as a second `DependenceLink` | `swept_pointers` | one-value and whole-guard rules would apply to X |
| add marked pairs to `dependent_records` | the cascade (D-1) | no version guard, parts, loaded graphs or delete rules |
| remove swept records as `CASCADED` | `REMOVED` | X's deleter would take records it has no right on |
| add marked pairs to the cycle check | the `seen` set of `_discover` | a reference loop ends |
| touch the referrer guard | grow the removal set before it | no-go |

## Risks

| Id | Risk | Likelihood, impact | What we do |
|---|---|---|---|
| RISK-1 | `split-the-themes` B10 moves `dependence_links` | medium, low | edit it where it lives |
| RISK-2 | a toy pin (class lists, goldens) fails after D-7 | high, low | fixed in 1.1 |
| RISK-3 | a store treats `MIN` over the key differently | low, high | plain strings; a Fuseki case (1.5) |

## Compatibility and tests

Not breaking: with no mark the fields are empty and every query text is unchanged (TC-1.4a). Unit
tests pin the queries and the cascade on the fake store (1.4); unit tests of the generic route on
`ToyService` (1.5) prove the route scenarios; Fuseki runs the key (1.5). Each failure row reads the
store back unchanged.
