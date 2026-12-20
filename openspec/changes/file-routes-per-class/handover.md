# Hand-over: file-routes-per-class, stage 3 closed, the close is next

## Done

Stage 3 "bounded and hardened" (tasks 3.1 to 3.8) on `feat/file-routes-per-class-3`, PR #1111
(merged by the merge command after this note). Stage 2 was PR #1096, stage 1 PR #1067.

- 3.1 `FileStore` gains `write_from` and `read_into` (S3 adapter, the fake, Garage round trip).
- 3.2 The streaming multipart parse (`multipart_stream.py`); `python-multipart==0.0.34` is a direct
  dependency (the toy library's lock too). 3.3 The content route streams through a spool.
- 3.4 The clean-up paths: a cancelled upload deletes its blob (only when no graph names it), the
  dump closes its buffer, restore writes off the event loop. 3.5 Shared helpers
  (`content_disposition`, `delete_blob`, `FILES`, `TENANT_DUMP`). 3.6 `write_planned`, the
  transaction route's write shared with the kit (#948). 3.7 Docs and the `feat!` CHANGELOG entry.
- The stage 1 and 2 todos are done but for the limit of a bytes replace (left as is, in #1112).
- Review (L2+L3, L4+L5) and the adversarial tester: two findings promoted to Critical and fixed
  in `54bce0d22` (a multipart boundary over 70 characters or empty gave a 500; a cancel after the
  commit deleted a committed blob). The rest is under the floor in issue #1112. Checker: 5 of 5
  met, three notes, none fixed (they would move a file after the gates): the tasks.md tick of the
  W4 todo only covers the RISK-3 widening and the "old graph stays" half (the W4 clause of TC-2.4e
  stays open, as #1112 says); `test_a_streamed_write_of_a_refused_key_stores_nothing` has no
  `spec` marker.
- Gates on `7b569bbb3`, with develop merged: `make check-all` passed (13369 passed);
  `make test-containers` passed (481). `make check-map CHANGE=file-routes-per-class` exits 0.

## Decided since the PLAN

Under `## Delivery decisions` of `tasks.md` (stage 3, three entries): one builder for 3.1 to 3.7,
three fix passes, the accepted deviations (public-interface changes planned by RISK-2), and the
two Criticals.

## Open
none

## Next

Acceptance, the close of `file-routes-per-class`: the acceptance report (`evidence/acceptance-report.md` or as
`epic-delivery`'s close says), against the EPIC's `proposal.md`; then, on the owner's accept (the
standing acceptance holds when every criterion reads pass), the docs stage if owed, the archive and
the close-out. Read first: `proposal.md`, the specs deltas, `tasks.md` "Delivery decisions" and the
todos, issue #1112.

## Prompt

Act as the team lead. With stage 3 of openspec/changes/file-routes-per-class merged, run the close
of file-routes-per-class: write the acceptance report from handover.md, proposal.md and the
evidence, and open the close PR.
