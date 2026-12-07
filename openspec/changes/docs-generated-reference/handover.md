# Hand-over: docs-generated-reference, stage 2 built, waiting for its merge turn

Written by the lead of the stage 2 session (2026-12-07). The next session starts here.

## Where it stands

- **Stage 1**: merged.
- **Stage 2** (worktree `.worktrees/docs-generated-reference-2`, branch
  `feat/docs-generated-reference-2`, not pushed, based on develop `b552fd2cf`): tasks 0.2 and 2.1 to
  2.4 done and ticked. The review set, the fix pass (DD-9 C-1 to C-3), the checker, the cold read
  of `for-agents.adoc` and `make build-docs` (clone under `temp/`) are done. M1 is to be re-run
  (DD-10, owner). Task 2.5 is open: its M1 re-run, `make check-all`, the PR and the archive.
- **Merge queue**: the session coordinator ("Session coordinator for parallel epics") holds it.
  Until it sends "B16 is next", only read: no rebase, no `make check-all`. Ahead on 2026-12-07:
  B13 s2, B12 s1, B11 s2, fixes #933/#938 (router, `howto/serve.adoc#shadowed-routes`: expect
  conflicts in the routes docs), listing-queries s2.

## Read first in the next session

`design.md` DD-7 to DD-10 (DD-9 lists what stage 2 left under the floor); `tasks.md` 2.5 and the
todos at the end; `evidence/agent-read.md` (M1, to be replaced by the re-run);
`evidence/docs-owed.md` "Stage 2".

## When the coordinator sends "B16 is next"

1. Rebase on develop. A conflict on `rp-manifest.json`: delete the conflicted manifests and run
   `make generate` (P-0003); never `git checkout --ours`.
2. Every operation the merged stages added needs a `Need` passed to its gate and docs builder
   (`rdf_persistence/api/entrypoints/need.py`); `routes_table` raises on an operation whose
   description does not open with `Needs:`. Brief a builder (P-0063). Then `make
   refresh-served-golden` (check that only descriptions changed), `make docs-reference`, `make
   scenario-map`; check the "Where each route is explained" list in `reference/http-api.adoc`.
3. M1 re-run (DD-10): a fresh agent, `features/docs_generated_reference_manual.feature`, from
   `llms.txt` at the stage head; replace `evidence/agent-read.md`.
4. Ask the coordinator for the reindex slot: `make reindex-graph`, then `detect_changes`
   (repo = the worktree path).
5. `export TMPDIR=/tmp`; `make check-all` once, in the background (timeout 7200000 ms).
6. `openspec validate docs-generated-reference --strict`; `make check-map
   CHANGE=docs-generated-reference`; CHANGELOG entry current.
7. Archive (spec-stewardship) and tick 2.5, or leave this note if the archive follows the merge.
8. Push; PR "feat: document every route and write the docs for agents" (Why, What, how tested,
   `Refs: docs-generated-reference stage 2`); send the number to the coordinator and the PR text
   to the owner.

## What the stage learnt

- The served golden is refreshed only by `make refresh-served-golden`; compare it with descriptions
  blanked to prove nothing else moved.
- `make build-docs` in a fresh clone needs `make install-antora` first.
- The no-shell-edits hook denies inline scripts and heredoc writes; tick boxes with Edit.

## Open

The todos at the end of `tasks.md` (R-0012) and DD-9's floor list. B17 (`docs-client-side`) waits
for this PR; whoever merges second rebases and runs `make check-docs`.
