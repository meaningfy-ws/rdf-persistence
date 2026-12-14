---
kind: rule
id: P-0046
type: procedure
strength: default
status: dropped
scope:
  - activity:coding
when: a builder runs a narrow check after an edit
do: run only the edited test file (uv run pytest <file>); a folder goes through make test-changed
instead_of: running a whole test folder with uv run pytest on one process
because: narrow checks over whole folders on one process took 546 to 601 s each (test-time-cuts finding 3)
source: "2026-11-28: test-time-cuts DEC-6, signed off by the developer"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
retired: 2026-12-14
retired_reason: merged into P-0049
private: false
---
