# Cluster record: structure, 2026-12-18

- **Members:** `split-the-themes`, `themes-follow-features` (seed), and the candidates
  `public-faces`, `generator-layers`, `review-floor-sweep-two` (seeds).
- **Main:** `split-the-themes`.
- **Absorbed:** issue #1054 (the same work as #820, stage 2); issue #863 (to decide at task 2.5,
  beside DEC-12). No EPIC was absorbed.
- **Deferred:** none. `themes-follow-features` keeps its wait: stages 4a and 4b merged (DEC-6).
- **Overlaps by kind:**
  - Same check twice: #1054 and #820 both ask for `tenancy.py` under the size guard.
  - Stale cross-reference: the design names `robustness-at-run-time`, `react-layer`,
    `split-the-api-kit`, `consumer-upgrade-fixes` and `enforcement-in-the-core` as open; all are
    archived.
  - Inverted dependency note: none. `model-extension` stage 3 reads the schema modules stage 3
    moves, so it waits for it, as its own D-19 says.
- **Facts rows cited:** PF-3 `split-the-themes` (five rows); PF-6 `themes-follow-features` (no
  `proposal.md`, accepted: it is a seed by DEC-6); ticks 10/33; PR #1072 merged 2026-12-13;
  `tenancy.py` 461 lines on `develop` at `4d4e96d83`.

## Decisions

| Move | Changes | Owner's decision |
|---|---|---|
| roadmap move | `split-the-themes` and `model-extension` stay first | 2026-12-09, "clean, maintainable code first, then a performance assessment, then optimisations" |
| re-shape (new candidates) | `public-faces`, `generator-layers`, `review-floor-sweep-two` opened as seeds | 2026-12-18, "take decisions yourself ... integrate them as well into the existent or new epics"; chosen by the lead |

## Status corrections applied

- `split-the-themes`: the README row said "stage 2 ready" → the moves of stage 2 are merged
  (#1072); task 2.5 is next.
- `split-the-themes`: "stage 3 after the refactors #914, #920 to #924" → all closed (#1060);
  stage 3 waits for nothing.
