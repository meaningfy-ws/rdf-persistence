# Acceptance: test-queue-core-slots

## Task 1.4 assumption (the lead, 2026-11-29)

Does `docker compose -p <name> down -v --remove-orphans`, run without the compose file, remove a
project's named volumes? **Yes.** A throwaway project (`rpdowncheck`: one busybox service, one
named volume `data`) was brought up from its compose file; `down -v --remove-orphans` from `/`
(no compose file) left no container, no volume (`rpdowncheck_data` was listed before) and no
network carrying the project's label. PD-7's removal by label stays as a safety net and finds
nothing in the normal case.

## TC-10 (task 1.6, after merge)

Pending.
