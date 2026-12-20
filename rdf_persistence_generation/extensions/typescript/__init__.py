"""Step 6: TypeScript types, one file per schema module and an index (PD-25).

The stock ``gen-typescript`` renders one file from a template fixed in its source: enums become
``enum`` declarations (runtime code the JSON the API carries never needs), dates become ``Date`` objects
(JSON carries ISO strings), inlined parts are told apart from references by ``inlined`` flags this
toolkit does not set, ``internal`` slots are not skipped, and a slot narrowed in a subclass breaks
``extends``. This subclass keeps the stock name and identifier helpers and renders the toolkit's own
template: enums are unions of string literals, dates are strings, owned and inlined classes are
nested and every other class is an IRI string, ``linkml:Any`` is ``unknown``, and each interface
lists every slot of its class. A schema that renders here also gets ``rp_service.ts``, the toolkit's
service types; its module and type names are reserved.
"""
