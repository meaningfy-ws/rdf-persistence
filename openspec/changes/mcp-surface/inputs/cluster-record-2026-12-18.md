# Cluster record: surfaces and access, 2026-12-18

- **Members:** `mcp-surface`, `gated-sparql-graphql`, `fine-grained-access`, `ldes-view`,
  `second-store`.
- **Main:** `mcp-surface` (the only one in delivery with a stage left that a consumer story reads).
- **Absorbed:** none. Issues #752 and #742 go to `fine-grained-access`; #1051 to `second-store`.
- **Deferred:** `fine-grained-access` stage 3 (OpenFGA), resumes when a consumer needs roles
  derived from relations. `ldes-view` and `second-store` stay deferred (owner, 2026-11-30).
- **Overlaps by kind:**
  - Stale cross-reference: every member names `enforcement-in-the-core`, `split-the-api-kit` or
    `split-the-session` as open; all are archived. `fine-grained-access` and the README rows of
    B8 and B9 said "not started".
  - Duplicate mechanism: none. `gated-sparql-graphql` reuses `mcp-surface`'s read calls and error
    vocabulary (its parents line: `mcp-surface` D-5, D-8) and adds none of its own.
- **Facts rows cited:** ticks `mcp-surface` 16/23, `fine-grained-access` 12/19,
  `gated-sparql-graphql` 2/18; PF-3 rows of the five members; PRs #965, #993, #930, #994 merged.

## Decisions

| Move | Changes | Owner's decision |
|---|---|---|
| roadmap move | `gated-sparql-graphql` after `mcp-surface` stage 3 | 2026-12-18, "take decisions yourself"; chosen by the lead |
| defer | `fine-grained-access` stage 3 to the deferred pool | 2026-12-18, "take decisions yourself"; chosen by the lead. The owner's "priority low" of 2026-11-30 stands for the part not built |

## Status corrections applied

- `mcp-surface`: README "not started, waits for B5 and B6 stage 2" → stages 1 and 2 merged.
- `fine-grained-access`: "not started, waits for B5 stage 2" → stages 1 and 2 merged.
- `gated-sparql-graphql`: "waits for B5 and B8" → both waits met.
