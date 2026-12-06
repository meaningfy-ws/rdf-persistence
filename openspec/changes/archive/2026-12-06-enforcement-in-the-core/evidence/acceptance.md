# Acceptance: enforcement-in-the-core

Date: 2026-12-06. Code: develop after #886 (`fc214be8e`). Demo offered and run at the owner's
request; the owner asked the lead to judge the findings.

## What was run

A throwaway script (not committed) built each case from the feature step modules over the
in-process fakes and printed every answer. The lead re-ran it and read the output.

1. **A reader is refused a write below REST.** Rita (reader) adds a book through a caller's
   session: refused, `Forbidden: modify is not permitted`; nothing stored (1 book before and
   after). The same write through REST: 403.
2. **An assignee-only role.** Pol (reviewer, not assigned) moves the book to `in_review`: 403.
   Pia (reviewer, assigned): 200. Pia's read shows `Held-Roles: reader,reviewer`; Pol's
   `Held-Roles: reader`.
3. **An agent held to its ceiling.** Ada (may modify) via `reader-bot` (ceiling `read`): read 200,
   replace 403, the same replace through a caller's session 403. Via `stranger-bot` (not in the
   policy): 403. A background job through `kit.require_principal(..., agent=...)`: refused,
   `modify is beyond the agent's ceiling` and `the agent may not act for users`.

## Verdict

Accepted (lead, by the owner's delegation, DD-33). Every answer matches the spec deltas
(D-3, D-4, D-9) and the refusal messages name the action, never an IRI (DD-29).

## Findings

- A first run printed 409 for a move to `approved`: the script's mistake (the workflow's edge goes
  to `in_review`); 409 for an edge the workflow lacks is correct.
- The step modules import only under pytest; the script stubbed `pytest_bdd.scenarios`. Test
  design, not a defect.
- A Pydantic serializer warning on `Note` / `MarginNote` (the polymorphic `notes` part) shows on
  import and in `make check-all` (`test_listing_routes.py`). It predates this change and is not
  access; a follow-up outside this change.
