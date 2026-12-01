# Hand-over: collections-of-route, after stage 1

## Done
Stage 1 (tasks 0.1 to 1.5, the only stage), PR into `develop` (merged by the owner after this note).

## Decided since the PLAN
DD-1 to DD-5; F-1 and F-2 accepted and fixed, F-9 lead-fixed; W3, S4 to S8 under the floor
(design.md, *Delivery decisions* and *Review findings*).

## Open
- GitNexus `detect_changes` rated the stage critical, from the regenerated modules; the owner
  decides at the PR (tasks.md, *Open issues*).
- Follow-ups in tasks.md, *Open issues*: trim the unit route tests the feature file repeats (W3);
  name a holder by its most specific class (S7); `fake_session` takes a `database` (testkit, ours).
- After merge: the #567 comment and the consumer trace (D-12), both in tasks.md.

## Next
Archive the change: sync the spec deltas, `openspec archive collections-of-route --yes`, add its row
to `openspec/changes/README.md`. Read first: tasks.md *Open issues*, proposal.md (reconcile, P-0004).

## Prompt
Act as the team lead. The PR of collections-of-route is merged: archive openspec/changes/
collections-of-route from handover.md (sync specs, reconcile proposal.md, README row, the #567
comment), and carry its open follow-ups into issues.
