# Hand-over: generation-across-targets, after stage 3

## Done
Stage 1 (#648), PR #678; stage 2 (#651), PR #681; stage 3 (#649, the project IRI check, BREAKING)
on branch `feat/project-iri-check`, merged after this note on the owner's grant (local
`make check-all` green, its one red generator test fixed and re-run, then green again after the
rebase onto #682; no wait for GitHub CI). The full review ran once after stage 3 and its fix pass
is in this PR.

## Decided since the PLAN
DD-1 to DD-10, the stage 1 and stage 2 review records, the full review's fix pass and floor
(design.md, Delivery decisions).

## Open
- Follow-ups under the floor (design.md, full review section): the feature split by Rule (L3-W1),
  `Entry` as a NamedTuple, one `is_dotted_name` with a keyword check (L1-W1, needs
  `pydantic_split.py`), an options model for `generate`, and the smaller items listed there.
- The owner's call: R1-W2 and R2-W3 (E-rows proven at unit and feature tier).
- Close order: archive the change, sync the specs, row 36 of `openspec/changes/README.md` to
  "delivered", comment on #648, #651, #649, the consumer note (drafted, not posted).

## Next
Archive `generation-across-targets` (spec-stewardship), in its own PR from develop.

## Prompt
Act as the team lead. Archive openspec/changes/generation-across-targets from handover.md: sync
the specs, update openspec/changes/README.md, and open the PR.
