# Acceptance: react-layer

Appetite LARGE: the demo is mandatory (`epic-delivery`). Source: `tests/manual/react_layer.feature`
(`@manual`, one scenario per step below). The owner chose to watch the UI journeys run headed
(2026-12-08).

## Run 2026-12-08, with the owner

Run by the lead on develop `99dfdbca5` (after #1005), Linux, Chromium from `make ui-browsers`,
`web/dist` from `make build-web`. There is no serve target: each journey ran in its own `ui_app`
fixture over fakes, one file at a time:
`uv run pytest tests/integration/ui/test_s<n>_*.py --headed --slowmo 800 -p no:randomly`.
All 19 journeys passed (s1 7, s2 3, s3 1, s4 4, s5 1, s6 3).

| Step | Story / scenario | Shown (journey) | Result |
|---|---|---|---|
| 1 | S1; the toy's book | s1 the navigation lists the registered classes | pass |
| 2 | S1 | s1 each registered class has a list | pass |
| 3 | S1; the toy's book | s1 a book is created with a sequel picked by typing | pass |
| 4 | S1 | s1 a book is edited and deleted | pass |
| 5 | S1; a referenced author is deleted | s1 an author two books name is not deleted | pass |
| 6 | S2; upload | s2 a scan of a new book is uploaded | pass |
| 7 | S2; a required value is missing | s2 a book with no label is refused | pass |
| 8 | S2; save outline (409) | s2 two pages edit one book | pass |
| 9 | S3; comment and reply | s3 a reviewer comments and the librarian replies | pass |
| 10 | S4; assign and move | s4 the librarian assigns a reviewer and moves the book to review | pass |
| 11 | S4; assigned and unassigned reviewer | s4 only the assigned reviewer has a move | pass |
| 12 | S4 | s4 the assigned reviewer accepts the book | pass |
| 12a | S4; #1004 | s4 the assignees save is open when the user types before the read lands | pass |
| 13 | S5; live update | s5 the reviewer accepts a book the librarian has open | pass |
| 14 | S6; history | s6 the history lists both moves, oldest first | pass |
| 15 | S5 search; a filtered second page (partial) | s6 books are found by a word of their label | pass; only the `label~` filter, no paging |
| 16 | S6 export | s6 an administrator exports the library | pass |
| 17 | the ledger is complete | `evidence/story-ledger.md` Summary; `test_story_ledger.py` passes | every step has a status |
| 18 | DEC-9, DEC-11 | `evidence/app-share.md`, `evidence/friction.md` | 188 bespoke page lines + 11 wiring |

Not shown, and why:

- S7 (assistant over MCP): proved elsewhere, B8's `tests/feature/mcp_surface.feature` (DD-1).
- S8 (regenerate, migrate, the page picks up the field): generator and migration tests and
  component test TC-2.3-7; the journey over a second model version was dropped by the owner.
- Component-only scenarios: a field added, two terms for one property, an edit keeps what the form
  does not show, a field rendered by the application, save outline 412, 422 and 403.
- A consumer that does not ask: a generator test; nothing to show in a browser.
- A reader opens a book: observed in step 11, asserted by no journey.
- A filtered second page: paging and the genre filter are in no journey (step 15 is partial).
- A librarian puts a book through review: no single journey; shown across steps 6 and 9 to 14.

**Verdict:** accepted: "I accept B11". Owner: the developer, the word given to the coordinator
session and relayed verbatim (P-0061). Date: 2026-12-08.

Rejections become decisions in `design.md` and a fix stage: none.
