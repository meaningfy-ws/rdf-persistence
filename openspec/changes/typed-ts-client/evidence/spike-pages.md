# Spike: how `pages` can type its items on the golden

Stage 1, 2026-12-06, after task 1.4a's TC-1.4-12 failed; decided as DD-8 (design.md). Run in a
scratch copy of `tests/client` and the toy's generated folder (tsc 5.9.3, openapi-fetch 0.17.0); its
code is not kept.

## Root cause (not in `pages`)

openapi-fetch types `data` as `ParseAsResponse<Readable<SuccessResponse<...>>>`.
openapi-typescript-helpers `Readable<T>` has `T extends (infer E)[] ? Readable<E>[]`
(`dist/index.d.ts:158`). The listing's `items` is the intersection `Book[] & Any[]` (and
`BookSummary[] & Any[]`), because every listing page is `allOf: [Page]` plus its own `items`, and
`Page.items` is `Any[]`; `infer E` on an intersection of arrays keeps one candidate, `Any`. By the
time `pages` sees `data`, both members of the listing's `anyOf` say `items: Any[]`. The raw 200 type
in `paths.ts` still has `Book & Any` elements: the item type is lost inside the external helper, and
no signature of `pages` can recover it from `call`'s result.

## Candidates (golden as it was; yield on `/libraries/{t}/books`)

| # | Signature | Yield | Page without `items` refused | Offset page refused | Cast at call site |
|---|---|---|---|---|---|
| today | `call` returns `{ data?: { items: T[]; next_cursor?: string; next_offset?: never } }`, yield `T[]` | `Any[]` | yes | yes | no |
| 1 | `P extends { items: readonly unknown[]; next_cursor?: string; next_offset?: never }`, yield `P["items"]` (or `Array<P["items"][number]>`) | `Any[]` | yes | yes | no |
| 2 | as 1, yield `Array<Exclude<P["items"][number], Any>>` | `never[]`; depends on the toy's `Any` name | yes | yes | no |
| 3 | path-keyed `pages(path, call)` reading the raw `paths` type | `(Book & Any) \| (BookSummary & Any)` items | not tested | not tested | no; the path is passed twice, outside D-3's call shape |
| 4 | as 1 with `items?: readonly unknown[]`, yield `NonNullable<P["items"]>`; needs the listing pages not to inherit `Page.items` | `Book[] \| BookSummary[]` | yes | yes | no |

## `Page.items` in the golden

- Without `items` in the pages' base: `items` is each page's own, so the yield is
  `Book[] | BookSummary[]` (candidate 4; candidate 1's required `items` then rejects the listing).
- `items: unknown[]` in place of `Any[]`: still collapses, to `unknown[]` (the same `Readable`
  rule). Only taking the property out of the pages' base helps.

## Outcome

Candidate 4, with the listing pages built on a base that declares no `items`. The owner chose the
narrow form, a new `PagePosition` that `Page` extends (DD-8), over removing `items` from `Page`
(GitNexus CRITICAL on `Page`).

## Upstream

- External, openapi-typescript-helpers 0.x `Readable` and `Writable`: `T extends (infer E)[] ?
  Readable<E>[]` collapses `A[] & B[]` to one element type. Reproduced on the golden's books listing;
  a minimal `Readable<A[] & B[]>` case was not run on its own. No workaround here: DD-8 removes the
  intersection at its source.
- Ours: the listing pages' `allOf: [Page]` with `Page.items: Any[]` made the intersection; fixed by
  DD-8.
