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
- **D-9 (stage 2). Builders one after another in the stage worktree; GitNexus not run.** 2.1 edits
  a manifest input (stops pytest until `make generate`), so 2.1, 2.2 and 2.3 ran in order in the
  stage's own worktree, each builder running `make generate` there; the lead did `uv lock` and
  `uv sync` once. Index stale and reindex slot is the coordinator's, as D-4 of stage 1; impact by
  reading callers (`start_on_loopback`, `serve_on_loopback` of `tests/loopback.py`: client and `ui`
  lanes only; signatures kept). Nothing HIGH. Undo: none.
- **D-10 (stage 2, task 2.1). Fake details D-6 leaves open.** `StatusOf` takes numeric statuses
  only (not `default`); an unmatched call is recorded with `template: ""` and empty `params` before
  the throw. TC-2.1a red was seen on the Python side (`ImportError`), not as a TypeScript run
  against the old template. Undo: widen `StatusOf` if a consumer needs `default`.
- **D-11 (stage 2, task 2.2). `LoopbackError` imported eagerly in `rdf_persistence.testkit`**, like
  `TokenRefusedError` (no heavy import); `serve_on_loopback` and `Loopback` are lazy and uvicorn
  loads only inside `loopback.py`. TC-2.2c builds a bare `FastAPI()` after the sleep, since a
  `ToyService` build overran the join window. Undo: make the name lazy.
- **D-12 (stage 2). The `dev` group keeps its `uvicorn` line.** The open item asks whether `dev`
  installs the `testkit` extra; it was not verified that it does, and the toy's tests need uvicorn
  either way, so the line stays (same pin in both places). Undo: delete the `dev` line once `dev`
  installs the extra.
- **D-13 (stage 2, task 2.3). `reference/upgrade-notes.adoc` and `questions.adoc` unchanged.** The
  new `uvicorn` in the `testkit` extra breaks nothing; the section extends the existing TypeScript
  how-to question. Undo: add a line.
- **D-14 (stage 2). Review: no Critical; the Warnings are under the floor, not fixed** (no
  follow-up issue opened; the lines stay here for the owner). Correctness: (1) `fake.test.ts`
  TC-2.1d proves the segment-count rule only, not "most literals wins" between two same-length
  templates; (2) no test for re-answer replaces, URI-decoded params, query ignored, header shapes,
  `application/problem+json` from 400; (3) `fake-misuse.ts` has no case for a method the path lacks;
  (4) `rp_client_fake.ts.jinja:68` `decodeURIComponent` throws `URIError` on a malformed `%` before
  the call is recorded. Design: (5) `Loopback.app` is `Any`, D-7 said `Loopback[A]` (the wrapper
  keeps a side list for the typed `ToyService`); (6) the success path does not close the listening
  socket explicitly and a `LoopbackError` in teardown replaces the body's exception (chained).
  Nits: `SystemExit` from uvicorn on a bind error is not caught; two classes named `Loopback`.
  Undo: none; each is a later fix.
- **D-15 (stage 2). Gate restarted once after the tick of 2.4.** `merge-ready.sh` refuses any file
  but the note changed after the gate commit, so `tasks.md` and this log were committed before the
  gates were started again. Undo: none.
- **D-16 (stage 2, task 2.2). `Loopback` is a plain read-only class, not a dataclass.** The full
  gate's model guard refused the `@dataclass` (AGENTS.md principle 2); `app` is an arbitrary ASGI
  object, which LinkML cannot express, and the guard accepts a plain class. Same names and
  attributes (`base_url`, `app`); read-only through `__setattr__`; equality is by identity, not by
  value as D-7's frozen dataclass. Gates run again on the fixed head. Undo: none.
- **D-17 (stage 2, task 2.2). The join after the stop waits `max(ceiling, 10)` seconds.** The
  PLAN's "alive `ceiling` seconds after the stop" shrank the old fixture's fixed 10 s join to the
  start ceiling; `test_a_server_that_never_starts_fails_naming_the_port` (short ceiling) then failed
  under load with the thread message. A scope-free fix that keeps the old behaviour; the
  `rp-testkit` spec sentence follows. Gates run again on the fixed head (second restart after the
  merge of develop). Undo: join with `ceiling` again.
- **D-18 (stage 2). Develop merged into the branch twice, the gates re-run each time.** Sibling
  merges edited the same `CHANGELOG.md` hunk, so GitHub could not merge; each resolution kept both
  entries. `merge-ready.sh` refuses a file change after the gate commit, so each merge commit is a
  new gate commit. Undo: none.

## Close decisions

- **D-19 (close, 2026-12-21). The `dev` group's `uvicorn` line is dropped; it settles D-12.** Both
  install paths, `make install` and the CI setup action, run `uv sync --all-extras`, so `dev`
  always has the `testkit` extra's `uvicorn==0.55.0`. One pin in one place. Taken by the lead's
  recommendation under the owner's standing acceptance (2026-12-20). Checked: `uv lock` removes two
  lines only; `tests/integration/network/test_loopback_launcher.py` and `make lint` green after
  `uv sync --all-extras`. Undo: restore the line and `uv lock`.
