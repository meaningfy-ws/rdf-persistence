<!-- SECONDARY INPUT: the shaping session of 2026-12-25. Never groomed. The EPIC (../proposal.md)
     is the shaped truth. -->

# Q&A record for graphql-second-contract, session 2026-12-25

fit: 1 · architecture: it changes the GraphQL half of ADR-006 · consulted: DR-9, ADR-0005, ADR-0006, C-2, `architecture/modules/architecture/pages/index.adoc` (building-block table)

need: no · needed by `graphql-read-write` DEC-1, which starts after this change is archived · extends `architecture/modules/architecture/pages/decisions/` · smallest: one decision record, the rows that carry it and the places that state the old position; left out: everything about how GraphQL is built

## Inputs read

- `seeds/owner-decision-2026-12-25.md`: the owner's answer and the lead's scope.
- `seeds/owner-note-2026-12-25.md`: the owner's note on GraphQL's standing beside REST.
- `graphql-read-write` on its branch (pull request 1268, commit `09436a64e`): `proposal.md`,
  `inputs/qa.md`, `inputs/seeds/owner-request-2026-12-25.md`, and sections 1 to 6 of
  `inputs/seeds/framework-lessons-2026-12-25.md`.
- ADR-006, the decisions page, the building-block table, the record tables, the decision log.
- The record checks: `check_records.py`, `check_page.py`, `check_fit.py`, `flip_records.py`, and the
  opening description of `check_test_integrity.py`.

## Settled by the inputs

| Id | Fact | Source |
|---|---|---|
| S-1 | GraphQL becomes a full second contract, of equal standing with REST, with four consequences | the owner's answer and note |
| S-2 | A planned row names a change that is open in `openspec/changes/` | `check_records.py`, `unclaimed_rows` |
| S-3 | A planned row becomes present when the change it names is archived | `flip_records.py` |
| S-4 | A present row is not edited: a planned row of the same id goes beside it | `living-specification`, *Changing the source* |
| S-5 | The page of a present decision may change for wording only, named in a decision line | `check_test_integrity.py` |
| S-6 | ADR-005 already narrowed ADR-006 with the cell `supersedes` empty | `decisions.csv`, ADR-006 |
| S-7 | Any change to the content of a record table needs a new reading, which only the owner records | `check_page.py`, `AGENTS.md` |

## Questions

None for the owner. DEC-2 to DEC-5 are the planner's, taken from the method and the checks (S-2 to
S-7); the owner can still overturn them.

## Taken as known, with no question

**Facts that must stay true:** no page says GraphQL writes before it does (breaks: a building-block
row that says "reads and writes" today); the REST half of ADR-006 reads as before.

**What the change must prove:** the checks named in the success measure pass after the owner's
reading; a search for "backup" and "read-only" beside GraphQL finds no position in force without a
pointer to ADR-020.
