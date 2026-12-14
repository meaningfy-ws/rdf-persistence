---
kind: rule
id: P-0045
type: procedure
strength: default
status: dropped
scope:
  - activity:coding
when: a subagent or the lead runs a gate (make test-changed check-quality, make check-all, make test-seed or any make test lane)
do: run it in the background with the tool's longest background limit, and wait for its completion notice; never let a default limit cut a gate mid-run and restart it
instead_of: running it in the foreground with a timeout, or waiting on it with tail --pid, a pgrep loop or a timeout wrapper
because: gates killed at the 600 s Bash timeout were run again from the start, and wait loops blocked the turn (test-time-cuts findings 2 and 5)
source: "2026-11-28: test-time-cuts DEC-6, signed off by the developer"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
retired: 2026-12-14
retired_reason: covered by AGENTS.md (run in the background, wait for the notice)
private: false
---
