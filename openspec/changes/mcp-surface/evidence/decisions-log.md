# Decisions log: mcp-surface

The delivery decisions DD-1 to DD-9 of stages 1 to 3 are in [design.md](../design.md#delivery-decisions).
The close adds D-n here.

## Delivery decisions

- **D-1 (close, 2026-12-20): the floor lists moved to one issue.** Every finding left under the
  floor in DD-5, DD-7 and DD-9, with the stale `require_ceiling` name in `tasks.md`, is in
  [#1101](https://github.com/meaningfy-ws/rdf-persistence/issues/1101), one section per list.
  Undo: close the issue and read the lists in `design.md`.
- **D-2 (close): the one-line fix to the B5 how-to was made here.** `enforcement-in-the-core` is
  archived, so `howto/enforce-access-on-a-new-surface.adoc` belongs to no live change; it now says
  "the surface's verifier". Undo: revert the page's commit.
- **D-3 (close): the stale `require_ceiling` name stays in the archived `tasks.md`**, listed in the
  issue (D-1), not rewritten, since the archive keeps the plan as it was and DD-1 records the
  correction. Undo: edit the archived file.
- **D-4 (close): the manual run is not run** (`evidence/manual-run.md`); task 4.2 stays open.
- **D-5 (close): the consumer notice is drafted and not sent** (task 4.1); it needs the owner's
  consent.
- **D-6 (close): the docs stage cold read was done by the close worker, not by a fresh agent**
  (`evidence/cold-read.md`), because the close task forbade helpers.

## Review cost

Recorded in [review-cost.md](review-cost.md) (counts only).
