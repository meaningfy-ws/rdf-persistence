---
kind: rule
id: P-0051
type: constraint
strength: default
status: dropped
scope:
  - activity:delivery
when: a session syncs its environment, after a rebase or in a new worktree
do: run uv sync --all-extras (as make install does)
instead_of: a plain uv sync, which drops the extras the gates import
because: a plain uv sync removed jinja2 and faststream and failed make check-all's type checks
source: "2026-11-29 '#519's session needs to rebase on develop and run uv sync --all-extras, not a plain uv sync'"
added: 2026-11-29
approved: 2026-11-29
last_confirmed: 2026-11-29
retired: 2026-12-14
retired_reason: covered by the Makefile (make install)
private: false
---
