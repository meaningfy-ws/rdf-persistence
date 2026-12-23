# Docs owed: oversized-modules

Inventory on `935439452`. Searched `docs/`, `README.md` and the living specs for the moved paths
(`problems`, `kit_wiring`, `session`, `aggregates`), the eight outbox delegates and the moved private
names. The stage builders had already updated the outbox calls and the private names (task 3.8).

| Page (under `docs/modules/ROOT/pages/`) | Owed | Type | Check |
|---|---|---|---|
| `reference/upgrade-notes.adoc` | Unreleased: the moved deep import paths (only the outbox break was noted) | Reference | Clarity check |
| `howto/enforce-access-on-a-new-surface.adoc` | §3 names `problems.py` for the error map, now in `problem_kinds.py` (D-6) | How-to | Cold reader |
| `architecture/index.adoc` | *Where a module lives*: the new modules of the five stages | Explanation | Clarity check |

Not owed here:

- `openspec/specs/rp-package-boundaries/spec.md` (the session face "and `open_session`"): the archive step merges the delta; it only ADDS a requirement, so the archive checks this older wording.
- The API reference no longer lists the eight `Session.outbox` signatures (D-20): it covers exported names only, so this is a code change.
- The module table of `architecture/index.adoc` also misses many older modules; not this change's.
