# Decisions log: client-for-servers

## Delivery decisions

- **D-1 (stage 1, 2026-12-21). Pre-existing red on develop fixed outside the EPIC.** After #1126
  removed `generator.yaml`, 13 workflow tests failed, `test_generator_workflow.py` could not be
  collected and `make check-map` was stale. Fixed in PR #1135 (`fix:`, merged before this stage);
  the stage starts from it. Undo: revert #1135.
- **D-2 (stage 1). Re-anchor D-3 to D-6 to the split modules** (the PLAN's D-9). Since the PLAN's
  anchor `42ae138eb`, `steps.py` became the package `steps/` and `extensions/typescript.py` the
  package `extensions/typescript/`. Mapping: `_write_typescript` and its client and React staging →
  `steps/writes.py`; `client_file()`, `react_files()`, `CLIENT_MODULE`, `REACT_MODULE` →
  `extensions/typescript/files.py`; reserved names → `extensions/typescript/served.py`. Behaviour of
  D-2 to D-6 unchanged. A re-anchor inside the PLAN, not a scope change. Undo: none needed.
- **D-3 (stage 1). Builders work in the stage worktree, one after another.** The stage worktree is
  its own (no other session writes there), so the manifest guard is met without a child worktree
  per task; each builder runs `make generate` there after each edit of a manifest input. Tasks 1.1
  to 1.4 share files and run in order anyway. Undo: none.
- **D-4 (stage 1). GitNexus reindex and impact not run.** The index is stale and the reindex slot is
  the coordinating session's; impact was taken by reading callers instead: `client_file` and
  `react_files` are called only from `steps/writes.py`; `_refuse_client_owner` only inside
  `config.py`. Nothing HIGH. Undo: none.
- **D-5 (stage 1, task 1.1). Two small departures from D-2's wording, same behaviour.** (a) The
  yaml needs `range: boolean` beside the `any_of` of boolean and string, or the generator emits the
  default as the truthy string `"false"`; the generated field is `bool | str` (RISK-1 did not
  trigger). (b) `_refuse_client_folder` checks the path by hand (leading `/`, `\`, `:`, an empty,
  `.` or `..` segment) instead of calling `pattern_typescript`; the cases of TC-1.1c and TC-1.1f
  are tested. Undo: reuse `pattern_typescript` if the two ever differ.
- **D-6 (stage 1, task 1.3). Red seen at compile level only.** TC-1.3c was seen red at
  `make typecheck-client`; the run tests TC-1.3a, b and e were written with the template and not
  run against the old one. TC-1.3e (Content-Length sent, not chunked) held, so the design's error
  row did not trigger. Reviewer and checker read these tests. Undo: none.
- **D-7 (stage 1, task 1.4). Red seen at compile level.** TC-1.4a failed at `tsc` (the options and
  `maybeVersionOf` not in the types), not at the runtime 503. Undo: none.
- **D-8 (stage 1, task 1.5). Two how-to pages outside the task's list corrected.** `howto/generate`
  and `howto/react-layer` said the client lands in the TypeScript folder; they now say "or the
  client folder". A docs claim that the change made false, so in scope. Undo: revert the two edits.
