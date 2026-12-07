<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of typed-ts-client (backlog B7)

The seed is backlog row 6, **B7 Typed TypeScript client**, of the toolkit critical review, approved
by the owner on 2026-12-04:
`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog.

| Field | Value (as P8 states it) |
|---|---|
| Wave | 6, after B6 and B10 |
| Appetite | MEDIUM |
| Why | a vibe-coder's agent should not write the client |
| Findings | F-P5-003 (high, with F-P4-006), F-P1B-020 (medium) |
| Risk | medium: it replaces about 5.7k lines of the first consumer's hand-written services, page by page |
| Depends on | B6 (`split-the-api-kit`: every route in the OpenAPI) |
| Open questions | none |

The findings, as their stage reports word them:

- **F-P5-003** (`analysis/p5-target.md`): "The generated client is types only: no HTTP calls, no
  React hooks, so a vibe-coder's agent writes the client by hand." Recommendation: "Generate a typed
  TypeScript client (calls plus types) from the model and the OpenAPI document."
- **F-P4-006** (`analysis/p4-landscape.md`): the platforms a vibe-coder would choose ship a typed
  client generated from the schema (Supabase, Directus); LinkML 1.12 has a TypeScript generator.
- **F-P1B-020** (`analysis/p1-code-api-generator.md`): "The client output is TypeScript types only:
  no HTTP client, no generated fetch functions, no React hooks."

The owner's option B (`analysis/p6-generate-or-configure.md`, § Owner's decision; AGENTS.md
principle 2): generated code is what a compiler or type checker reads, "the Python classes, the
TypeScript types and, once built, a typed client".

The lead's brief added, for this change (2026-12-04):

- Plan how the client is generated (from the OpenAPI the service serves, or from the model through
  the generator), reusing a mature generator if one fits (P-0008: openapi-typescript with
  openapi-fetch, orval, hey-api); compare in variants, recommend one.
- Read B10's contract (`generator-boundary` design § "What B7 and B11 receive") and plan against it.
  B6 adds threads, comments, assignees, files (multipart upload included) and dump and restore to the
  OpenAPI: the client covers them, with the problem+json errors, `ETag`/`If-Match` and paging.
- Decide where the client ships, how it is versioned with the Python release, and how it is tested
  against the toy service.
- Generic only: describe the consumer's hand-written services in generic terms.

## History this change reverses or builds on

- `archive/2026-11-27-typescript-client`: a typed client EPIC, shaped 2026-11-06, **closed unbuilt
  2026-11-27** (its DEC-5), "overtaken by consumer practice". Its seed recorded the developer's
  answers of 2026-11-06: calls generated from the OpenAPI document ("yes generate from openapi doc
  please"); `fetch` only; plain JSON first; ESM; an async iterator over pages; a versioned package
  with the toolkit's version. Its closure note recorded that the first consumer had typed its web
  app with openapi-typescript, hit defects of the document, and moved to the LinkML-generated types,
  and the developer's rule of 2026-11-27 that the client's models come from the model, no second
  source. This change reopens the calls half under option B; Q-B7-3 asks how it keeps that rule.
- `archive/2026-12-02-generic-api-client-types`: the `<Class>Write` forms in both the OpenAPI
  components and the TypeScript.
- `archive/2026-11-27-typescript-toolkit-modules`: one owner of the toolkit's TypeScript
  (`toolkit-typescript`).
