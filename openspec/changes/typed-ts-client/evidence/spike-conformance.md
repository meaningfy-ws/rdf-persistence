# Spike: why twelve components differ from their LinkML TypeScript

Stage 1, 2026-12-06, after task 1.4b's conformance test (D-5) found twelve names besides `Page`
that are not mutually assignable; decided as DD-9 (design.md). Run in a scratch copy of
`tests/client` and the toy's generated folder, with one-direction probes per name and an `Omit`
probe per named key; its code is not kept. c2g: the component is assignable to the LinkML
interface; g2c: the reverse.

| Name | Fails | Differing property | Component side | LinkML side | Group |
|---|---|---|---|---|---|
| BookCollection | g2c | `member_class` | `"Book"`, a one-value constraint the document renders as `const` | `string`: the TypeScript step ignores it | B |
| BookCollectionWrite | g2c | `member_class` | same | same | B |
| Grant | g2c | `role?` / `action?` | `& ({role} \| {action})`, `exactly_one_of` rendered as `oneOf` | both optional: the TypeScript step ignores `exactly_one_of` | C |
| GrantSet | g2c | `grants[]` | cascade of `Grant` | cascade | C |
| LookupItem | g2c | `label` | `Any`, a union of JSON kinds | `unknown` (`extensions/typescript.py:141`) | A |
| LookupPage | g2c | `items[].label` | cascade of `LookupItem` | cascade | A |
| MemberPage | g2c | `items` | `Any[]` | `unknown[]` | A |
| TenantCreate | g2c | `root` | `Any` | `unknown` | A |
| WriteOperation | g2c | `body` | `Any` | `unknown` | A |
| WriteBatch | g2c | `operations[].body` | cascade of `WriteOperation` | cascade | A |
| PrefixEntry | c2g | `version` | absent: `components.py` `_hidden_properties` hides bookkeeping slots | required `string` | D |
| PrefixList | c2g | `entries[].version` | cascade | cascade | D |

`Page` differs as group A (g2c, `items`). No effect in either direction (the `Omit` probes): the
optional `type` only the components carry, `readonly id` from `readOnly`, `additionalProperties:
false`, `format`, `pattern`, `minimum` and `maximum`. With the named key left out, each of the
twelve was equal: no second difference hides behind the first.

## Groups and fixes

- **A, `Any`:** the spike proposed the generator render `Any` as the document's union; the lead
  proposed, and the owner chose, the other side: the document describes `Any` as any JSON value
  (an unconstrained schema), which openapi-typescript renders as `unknown`, so no consumer's
  TypeScript changes and `Page` stops differing.
- **B, a one-value constraint:** the TypeScript step renders it as its literal.
- **C, `exactly_one_of`:** the component is strictly narrower; rendering it in TypeScript would
  break "each interface lists every slot". Checked one way (c2g) for `Grant` and `GrantSet`, a named
  decision.
- **D, `version` hidden:** the prefix routes answer with the model's JSON, whose `version` is
  required, so the document is most likely wrong (read from the code, to be proved by a request
  first).

DD-8 (`PagePosition`) touches none of the twelve.

## Upstream

None: openapi-typescript renders `Any`, `const` and `oneOf` as written.
