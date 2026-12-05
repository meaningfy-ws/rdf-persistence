# Hand-over: module-size-and-layers, after stage 3

## Done
Stage 3 "the library's direction, held" (tasks 3.1 to 3.4), PR #815 (merged by the watch-and-merge
command after this note). Stage 1: PR #757. Stage 2: PR #795. Every build stage of the PLAN is done:
no adapter imports a service, the waiting list is gone (L6), and `JwksTokenVerifier` requires `iris`.

## Decided since the PLAN
DD-1 to DD-24; the stage findings of stages 1, 2 and 3 (design.md, Delivery decisions). DD-20 is the
owner's (the two example apps get `iris`).

## Open
- Under the floor from stage 3, for a later change: L2-4 (no literal "model in services/generated used
  by an adapter" case), L3-1 (say once what "port" means here), L4-1 (renamed schemas keep their
  `…-services` id, by D-11), L5-1 (`tests/import_contracts.py` parses `.importlinter` twice), K-3
  (`.test_durations` keeps old ids until its refresh).
- The breaking entries (`iris` required; three renamed schemas) get their section of
  `reference/upgrade-notes.adoc` with the release that carries them (DD-24).
- Another session rebased this branch in this worktree once (DD-24); the docs-first-hour lead reports
  the same kind of action on its branch (#812). The owner was told; who coordinates is the owner's call.
- #629: the stage-1 comment still needs the owner's yes, if it has not been posted.

## Next: closing the EPIC (in this order, `epic-delivery` stage-loop close order)
1. Acceptance demo or its skip, recorded in `evidence/acceptance.md` (the owner decides; the change
   moves code and adds one `TypeError`, so a skip with that reason is the recommendation).
2. Docs owed: `evidence/docs-owed.md` (the pages were updated in each stage; the upgrade notes wait for
   the release).
3. P-0004: reconcile `proposal.md` with what was built (stages and PRs #757, #795, #815; the DD-20
   examples; the counts of DD-17, DD-20, DD-21).
4. The issue todos of `tasks.md` for the owner's yes: the #630 comment, follow-ups F1 to F7 (one issue
   each, DEC-7's order), the consumer trace (`iris` required, the moved deep paths), the review-floor
   sweep, the optional skillery feedback.
5. Archive (`spec-stewardship`): sync the three spec deltas into `openspec/specs/`, move the change to
   `archive/`.
