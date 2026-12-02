# Attack on the PLAN of generic-api-client-types

Planner, inline, 2026-12-01, before the self-check. For each: the input, state or order of events
under which the PLAN fails, and what it became.

## Counterexamples

| # | Attack | Finding | Became |
|---|---|---|---|
| A1 | A consumer write form holds a toolkit class through an owned slot (the toy's `Shelf.membership_rule` → `MembershipRule`, in `rp_collections`) | the consumer's generation cannot write a TypeScript interface into a toolkit module it imports; the first W crossed targets | D-6 keeps W to the target's own classes; RISK-7; spec rp-generation and DEC-3 aligned |
| A2 | The generator and the service compute W apart | the service would ask `component_schemas` for a name the file lacks: `KeyError` at start | one `write_set(view, folder)` in `schema_structure.py` (D-5), read by both (D-6, D-8) |
| A3 | `rp_derived` on `Magazine`, the transformer keyed on `SpecialIssue` only | `Magazine` creates would answer 422 | D-8 checks every family kind with `select(kind)`: start refused for `Magazine`; T9 |
| A4 | `rp_derived` on `Magazine`, the transformer keyed on `Magazine` | `select(SpecialIssue)` includes the ancestor's rules: no refusal; correct | T9 positive case |
| A5 | A referrer with no `label` slot | the toolkit's `Comment` root has none (`rp_discussion.yaml` l.60-91) and is a referrer by `comment_references` (TC-58); first draft used `rp_unlabelled`, which marks owned value classes, not roots | DEC-6, the spec scenario and the feature use a comment |
| A6 | One referrer listed twice (two slots) | two items, one IRI | `root_texts` gets a set; both items take the label; T3 |
| A7 | A referrer deleted between the listing and the label read | no row | item without label, `total` unchanged; error row, T2 |
| A8 | `VALUES (?s ?g)` read differently by Fuseki and the rdflib fake | unit tests green, production wrong | T12 on Fuseki; the lead runs `make test-containers` in stage 1 |
| A9 | 200 referrers on a page | one query of 200 pairs; bounded by `limit` | DEC-7; accepted |
| A10 | A client that sent `with=…` and relied on the 400 | the answer changes | RISK-5, accepted |
| A11 | Toy fixture annotated with `rp_derived` | every `ToyService` without a transformer would refuse to start (DEC-4) | the toy carries no `rp_derived`; derived cases run on schema copies in `tmp_path` (T7 to T9), as `plain_schema` |
| A12 | A schema copy served by `ToyService` uses the toy's generated package | the served document of a copy would not show the derived form | the derived form is proven at the generator tier on the copy (T7, T8); the served tier proves the bodies name the forms (T10) and the start refusal (T9) |
| A13 | A write form whose `required` empties | an empty `required` list is invalid JSON Schema in strict tools | D-6 drops the key |
| A14 | A consumer class named `BookWrite` | two components of one name | rule `WRITE_FORM`, RISK-2, T6 |
| A15 | `rp_derived: "label  isbn"` (two spaces) or `"label,isbn"` | ambiguous parse | the pattern takes one space only; feature outline row |
| A16 | `collections-of-route` lands after this starts | both edit `router.py`, `openapi.py`, `rp_collaboration_services.yaml` and goldens | DEC-11, task 0.1, D-9 rebase rule |

## The assumption which, if false, sinks it

- **The consumer can state `rp_derived` in its model.** Its LinkML is converted from EA; a class
  tagged value named like a toolkit class annotation becomes the annotation with no converter change
  (`uml/adapters/toolkit.py` l.38-43, `uml/services/tags.py` l.59-89). Checked in the code; T6 adds
  the converter case. If the owner prefers the registry (Q-2 b), the TypeScript part of #613 is lost
  and stage 2 shrinks to the served document.
- **The consumer types its client from the generated TypeScript.** Checked: `frontend/src/domain/generated/`
  and no `openapi-typescript` (code-facts, *The consumer*). Were it the OpenAPI document, the served
  forms alone would serve it, and DEC-2's reason would weaken, not the PLAN.
