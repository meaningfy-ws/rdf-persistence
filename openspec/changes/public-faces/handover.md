# Hand-over: public-faces, after stage 1

## Done
Stage 1 is built (tasks 1.1 to 1.9 of `tasks.md`): the `rdf_persistence.api` service face, the
root's derived lists, the 21 names off the root, the generator and the testkit reading both faces,
the docs. Gates: `make check-all` green on 5e4ca51f2 (the PR head before this note line), `make test-containers`
green on 50ea8fab2.
- Delivery decisions D-2 to D-4 are in `evidence/decisions-log.md` (the plan drift, routing by
  export for `FileChange`/`FileCommit`, the contract's three ignored `TYPE_CHECKING` edges).
- The review (correctness, design) found no Critical; its findings under the floor are issue #1174.

## Decided since the PLAN
D-2 to D-4 of `evidence/decisions-log.md`.

## Open
None.

## Next
Stage 2: the default for `rules` (start at task 2.1 of `tasks.md`, to 2.3), branch `feat/public-faces-2`
from `develop`. Its close also owns the scenario-map rows of "a first project with no rules" and
"a project that passes its own". Both stages ship in one release (DEC-8); no release is cut by the
lead. RISK-1: the nightly "example-release" check stays red until the release.

## Prompt
Act as the team lead. Deliver openspec/changes/public-faces from its gated PLAN, stage 2, in a
worktree under .worktrees/, branched from develop.
