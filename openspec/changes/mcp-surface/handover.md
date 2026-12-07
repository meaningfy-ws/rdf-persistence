# Hand-over: mcp-surface, after stage 1

## Done
Stage 1 (tasks 0.3, 1.1 to 1.8), PR #965 (merged by the coordinator after this note).

## Decided since the PLAN
DD-1 to DD-5 (design.md, Delivery decisions). For stage 2 the ones that matter: DD-1 (B5 already
has the move's ceiling as `within_ceiling`, and `visible_tenants` already takes the policy, so
2.1 does not widen it), DD-2 (one route, host from `resource`, the SDK client in tests), DD-3
(the catalogue lists only the tools that have a call: stage 2 adds calls to `mcp_calls.CALLS`, and
`build_catalogue` lists them), DD-4 (-32603 logged once).

## Open
- Before stage 2 (0.3's last check): over REST on the toy service, list books with
  `assigned_to=<a principal>&workflow_status=<a state>`; if the two filters do not combine, stop
  and ask the developer.
- `declined_moves` reach `build_router` through `route_assembly.py` (B11); the kit still lacks
  them. Stage 3 re-reads it.
- Open issues in tasks.md: the `problems.py` split (its ceiling raised to 410), and the earlier ones.
- DD-5's floor list: nine findings not fixed in stage 1; the full review at the end of the epic
  reads them again.
- The builders' task gate misses what only the full lanes check. A stage that adds a generated
  class owes `make refresh-snapshot` and `make refresh-served-golden`; a new settings slot owes its
  row in `test_settings_model_adversarial.py`; a new extra owes `make lock` for the example. Stage 1
  needed four fix commits for these after the rebase. A log call in an MCP module takes
  `log_extra`; `.importlinter`'s `mcp-modules-reach` allows only `mcp_server` the logging imports.

## Next
Stage 2, task 2.1. Read first: tasks.md § 2, design.md D-5 (the `list_tenants`,
`describe_class`, `list_aggregates`, `lookup` rows), DD-1 to DD-5, specs/rp-mcp-surface.

## Prompt
Act as the team lead. Deliver stage 2 of openspec/changes/mcp-surface from handover.md.
