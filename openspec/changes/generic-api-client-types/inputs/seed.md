# Seeds of generic-api-client-types (secondary; never deleted or groomed)

Copied verbatim on 2026-12-01 from the GitHub issues of meaningfy-ws/rdf-persistence, as exported to
`temp/issues/<n>.md` of the main checkout (body and comments). The EPIC is the shaped truth.

---

Source: issue #613, read 2026-12-01.

````markdown
# #613 api: a slot a write transformer derives stays required in the generic create body (OpenAPI and TypeScript)
created 2026-11-30T23:48:57Z

## Summary

With #528, a consumer derives a slot through `install_service(write_transformers=…)`, so a create or replace body need not carry it. The OpenAPI create body of that class is still the whole model, with the derived slot under `required`. The generated TypeScript type requires it too. A client typed from either has to send a throw-away value that the transformer then overwrites. (`id` is listed as required on every create body as well, though the service mints it.)

## Seen in

MWB2 at v0.22.0: `POST /api/v1/projects/{t}/conceptual-mappings`, `application/json` body `#/components/schemas/ConceptualMapping`, `required: [has_source, id, label]`. MWB2 derives `label` with a `ConceptualMapping` write transformer (MWB2 #185). Unchanged from v0.20.0, and no test or doc says otherwise (`tests/unit/api/test_openapi.py:533–543` checks only the media types).

## Ask

A way for the create (and replace) body to mark a transformer-derived slot, and the minted `id`, as optional, with the class itself (and its SHACL, which a `Session` write still checks) unchanged. For example: a write-body schema per class that drops the derived slots named by the registry, or a model annotation for a derived slot.

## Evidence

`openspec/changes/mwb2-toolkit-v0-22/evidence/stage-1-diff.md` (F-2) and `evidence/model-assessment.md` MA-4 (c), A-5 in mapping-workbench-v2.


````

---

Source: issue #633, read 2026-12-01.

````markdown
# #633 Referrers route: optionally name each referrer by its label
created 2026-12-01T08:05:35Z

## Context

Mapping Workbench 2 adopted `GET /{tenant_segment}/{t}/{rp_path}/{id}/referrers` (v0.20.0, from #486) for its delete pre-check: one read now finds every aggregate that points at a collection, so a referrer type added to the model is no longer missed (mapping-workbench-v2#204, merged in #213).

## Gap

The page names each referrer by IRI, class, slot, `referrer_rp_path` and `referrer_id`, but carries no label (the howto says so: the route reads no referrer, it only names it). A client that must show the holders to a person therefore reads one listing per referrer class that occurs (or one generic GET per referrer) only to get names. MWB2 keeps such names-only listings for collections and mapping packages, which is part of what #486 was meant to retire.

## Ask

An opt-in label on each `Referrer` (for example `?with=label`, or a `referrer_label` filled from the class's label slot where it has one), read under the same `read` filter that already decides which referrers are listed. Without the option, the answer stays as today.

## Done when

One call to the referrers route can name every readable referrer by its label, and the default answer is unchanged.


````

---

Source: issue #497, read 2026-12-01.

````markdown
# #497 Type the items of a members page in the OpenAPI document
created 2026-11-28T21:57:46Z

Follow-up named by the EPIC of `collection-members-route` (#419, PR #490): rabbit-hole "Typing the
items in the OpenAPI document", RISK-5, accepted with Q-5 on 2026-11-28.

`GET …/{rp_path}/{id}/members` declares one item schema for every collection class: an object
with `id`. A client of the generated TypeScript gets `{ id: string } & Record<…>` items and narrows
them itself.

Proposal (Q-5 option B): where the collection class fixes its member class (`equals_string`), the
page's items reference that class's schema; otherwise, or for a deep read of a collection of
collections (which mixes classes), keep the object with `id`, or a `oneOf` of the served classes
the walk can reach.

When: when a consumer needs typed members in its client.


````
