# Hand-over: class-hierarchy-parts, after stage 1

## Done
Stage 1, "the type follows the part" (tasks 0.1 to 0.3, 1.1 to 1.7, D-15), PR #764 (merged by the
watch-and-merge command after this note). One L2+L3 review pass and one checker ran (P-0005);
two findings were re-labelled Critical and fixed (DD-7, DD-8), every other one is under the floor.
The full gates passed, with #736's case deselected (DD-10 to DD-12). Rebased after
`module-size-and-layers` stage 1 (#757); five module ceilings raised (DD-13).

## Decided since the PLAN
DD-3 to DD-13 (design.md, Delivery decisions), with the findings under the floor listed there.

## Open
- The developer validates DD-1 to DD-13 at the end of the EPIC (R-0007).
- Stage 2 grows `documents.py`, `specificity.py`'s callers and `aggregate_validators.py`
  (ceiling 694): new logic goes in a new module beside the old one, the old gains only the call
  (tasks.md, Module size), or the ceiling is raised in the same diff with a DD-n.
- #736 (and #729): a review's `Invalidation` part answers an `id` its schema forbids; schemathesis
  finds it at random in `test_contract.py` (`POST /libraries/{t}/reviews`). Not this EPIC's; it
  makes `make check-all` red at random until fixed (DD-10, DD-11).
- Follow-ups 4.1, 4.3, 4.4 are drafted, not filed, in the earlier session's scratchpad
  (`/tmp/claude-1000/-home-lps-work-workspace-charm-rdf-persistence/da7e69e9-5d9a-4348-ae9e-92378bd8d555/scratchpad/followup-drafts.md`,
  may be gone after a reboot); 4.5 and 4.6 are new (DD-12, DD-7). Each needs the developer's yes.
- Task 4.2: the message to the first consumer's session is drafted after the merge and shown to
  the developer; nothing is sent by an agent.
- Under the floor and worth a look in stage 2 before the full review: W2 (flattened JSON-LD
  bodies over an abstract range), W3 (the refusal names the class, not the range), the "held with
  two or more members" predicate restated in four places, and 4.6's serializer warning.
- `make reindex` could not take the index lock during stage 1 (DD-5): re-index at stage-2 start.
- `epic-delivery` and the `code-reviewer` contract list no L2+L3 group, while P-0005 asks for one
  (DD-6): a skillery feedback item, not filed.
- Merge order: this stage merges before any `module-size-and-layers` stage 2 or 3 PR; its stage 1
  merges in either order.

## Next
Stage 2, "the rule's other users", from task 2.1 (D-8, then D-6/D-7, D-9, D-10, docs 2.5).
Read first: tasks.md §2 and §4, design.md D-6 to D-10, D-15, RISK-3, Delivery decisions;
specs/rp-service-api (the create refusal), specs/rp-reverse-references, specs/rp-uml-import.
At the end of stage 2 the full review runs once (L1, L2, L3 separately, then L4+L5; P-0005).

## Prompt
Act as the team lead (`epic-delivery`) for the OpenSpec change `class-hierarchy-parts`, stage 2
("the rule's other users", D-15), from openspec/changes/class-hierarchy-parts/handover.md.
mark: change=class-hierarchy-parts phase=deliver stage=2
Work only in a new worktree .worktrees/class-hierarchy-parts-2 on a branch
feat/class-hierarchy-parts-2 from origin/develop (after stage 1's PR #764 merged); never read,
edit or run anything in the main checkout (P-0017). Activate Serena on that absolute path before
any brief, or tell builders not to use it and record that as a DD-n. Read first: AGENTS.md;
docs/modules/ROOT/pages/develop/agents.adoc; the change's handover.md, tasks.md §2 and §4,
design.md (D-6 to D-10, D-15, RISK-1 to RISK-5, Delivery decisions DD-1 to DD-12);
`epic-delivery` references stage-loop.md and team-and-briefs.md. Load the rules with
`rulebook load --activity coding` and paste `load --brief` into every brief.
Steps: Prepare (`make reindex`, GitNexus impact on `most_specific`, `aggregate_validators._select`,
`Documents._settle`, `openapi.py`'s `_write`, `referrer_naming.named`, `shared_slots.share`; a
HIGH or CRITICAL goes to me first), then build 2.1 to 2.5 one builder per task test-first
(2.4 is [manifest]: its own worktree, `make generate` there). Then Challenge: `make check-all`
once in the background with a two-hour limit (if #736 is still open, deselect its one case
`tests/unit/api/test_contract.py::test_every_json_body_is_valid_against_its_schema[POST /libraries/{t}/reviews]`
through PYTEST_ADDOPTS and say so in the PR body); show me the PR title and body before pushing.
This stage ends the series, so the review is the full one (P-0005): L1, L2 and L3 as separate
code-reviewer runs, L4+L5 as one, plus one checker, all in parallel in one message, reading the
check-all result and running no tests. Decide: only Critical findings are fixed, every other one
goes "under the floor" in design.md; one fix pass, then `make check-all` once (T3). Before the
last merge, reconcile proposal.md with what was built (P-0004). Commit handover.md last, rewritten
for the acceptance demo (task 3.1), and ask me before merging; on my yes run the watch-and-merge
command from stage-loop.md in the background. Ask me only for the PR, the merge, a HIGH or
CRITICAL impact, or a change to the PLAN (P-0019); decide the rest and record it as DD-n (R-0007).
Not in scope: the demo 3.1 itself, the release.
