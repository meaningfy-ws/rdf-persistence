# Hand-over: typed-ts-client, after stage 2a

## Done

Stage 2a (the server, problems and paging, the docs) is the PR of `feat/typed-ts-client-2a`, merged
after this note. It covers tasks 2.0a, 2.1, 2.2, 2.4a and 2.5a. The owner split stage 2 (DD-10).

- **Gate:** `make check-all` was green on `112fce44a`, rebased onto `develop` `d5fbe3bfd` (#919):
  unit 11896 passed, feature 404, generator 2907, client 6, in 1411 s.
- **GitNexus:** `detect_changes` rated the stage CRITICAL through one symbol, `PrefixEntry`, whose
  `version` field description alone changed. This went to the owner with the PR text.
- **Review:** L1+L2 and L3+L4+L5, 21 findings. R2a-1 to R2a-7 are fixed; the rest are under the
  floor.
- **Checker:** every item met, and the gate item closed by the run above.
- **How-to:** two cold reads, both "not followable". After the second, the owner chose a narrow pass
  on its three blockers, checked by the lead, with no third read (DD-13).

## Decided since stage 1

- DD-10: the split.
- DD-11: only a summary listing (`fields`) is cursor-paged today. The owner chose to have the
  service cursor-page full listings, as task 2.6 of stage 2b.
- DD-12: tools and worktrees.
- DD-13: the how-to's two extra passes.
- G-11: the served goldens.
- G-12: the known flake.
- R2a-1 to R2a-7: the stage 2a review fixes.

All are in design.md: "Delivery decisions", "Stage 2a gate findings" and "Stage 2a review".

## Open, for stage 2b

- **Starts when B6 stage 5 merges** on `develop` (files and dump). B6 stage 4 brings comments and
  assignees.
- **Task 2.0:**
  - Read the merged golden for upload, content read and replace, dump, restore, and the comment
    and assignee bodies. Amend D-3 and D-6 where they differ (RISK-4).
  - DD-3: whether B6 mounts `PUT …/assignees` for an assignable review, and whether `ToyService`
    has a `tenant_restorer_roles` keyword.
  - DD-2: whether search is on `develop`.
  - Run `make typecheck-client`.
- **Task 2.6, not yet planned** (DD-11): full listings paged by cursor.
  - At task 2.0, a planner (epic-planning) writes its design, TC table and impact, and a spec delta
    of this change: `rp-service-api` "A listing pages by cursor", MODIFIED.
  - The clarity gate scores it before any brief.
  - B6 stage 4's hand-over records where the listing route and the cursor code end up (the
    coordinator asked it to). Plan from that.
  - Then `listing.test.ts` and the how-to's `bookLabels` region drop `fields`, and "five books in
    pages of two" is proved on the full listing.
- **GitNexus:** `ToyService` is CRITICAL (158 direct callers). Adding a `tenant_restorer_roles`
  keyword to it (task 2.3, if B6 adds none) goes to the owner before the brief.
- **Task 2.3:** the fixture gains DD-3's test-only configuration
  (`tests/integration/client/conftest.py`):
  - `rules=`, with a `commenter`;
  - `workflows=`, with the assignable review;
  - `tenant_restorer_roles=["restorer"]`;
  - the `restorer` caller and principal in `RP_TOKENS` and `RP_PRINCIPALS`.
- **Task 2.4b:**
  - the how-to's upload, as task 2.0 reads the bodies;
  - from DD-13, the how-to's minor gaps: a `tsconfig` for the reader's project, and how a caller
    gets a token;
  - from the 2a review (under the floor), `ApiError`'s constructor in the reference page.
- **Under the floor in 2a, worth doing when 2b adds four run files:**
  - one subprocess helper for `run_node`, `tsc` and `node --test` (L5 S7);
  - a shared `tests/client/run/toy.ts` for the clients, a new tenant and `refusedWith` (L5 S8);
  - the fixture helpers moved out of `conftest.py` (L3 S4).
- **`make check-map CHANGE=typed-ts-client`** lists four ADDED scenarios with no test: a file
  round trip, a dump restored, assignees, a comment. They pass at 2b's close.
- **Follow-up outside the change, still open:**
  `test_test_control_shims.py::…[run_queue-args0]` fails under load (G-12).

## Next

Stage 2b, task 2.0. Read first:

- tasks.md § "Stage 2b";
- design.md D-3, D-6, D-7, DD-2, DD-3, DD-10, DD-11;
- `specs/rp-typescript-client/spec.md`: the four family scenarios and "five books in pages of two";
- B6 stage 4's and stage 5's hand-overs.

## Prompt

Act as the team lead. Deliver stage 2b of openspec/changes/typed-ts-client from handover.md, once
B6 stage 5 is merged on develop. Start with task 2.0 in a worktree off develop, including the
planning and gating of task 2.6.
