# Hand-over: mcp-surface, after stage 2

## Done
Stage 2 (tasks 2.1 to 2.5): the read tools `list_tenants`, `describe_class`, `list_aggregates`
and `lookup`, and the how-to's read part (`howto/mcp.adoc`). PR opened by the lead after this
note; the coordinator merges it.

## Decided since the PLAN
DD-1 to DD-7 (design.md, Delivery decisions). New in stage 2:
- DD-6: REST's `assigned_to` and `workflow_status` filters combine (0.3's last check, a spike on
  the toy service); the toy's review states are `draft`, `in_review`, `accepted`.
- DD-7: three accepted review findings (F2-1 the MCP listing pages through REST's own JSON page,
  now the public `DocumentApi.json_page`; F2-2 `lookup` caps `limit` at `max_page`; F2-3 the
  how-to's ceiling, order and lookup wording), and the list of findings left under the floor.

## Open
none

## Next
Notes carried into the next item, none a blocker:

- `declined_moves` still stops at `build_router` (`service.py:250`, `route_assembly.py:115`): the
  kit does not keep them. 3.2 adds them to the kit's constructor as planned (TC-3.2-11).
- DD-5's and DD-7's floor lists: findings not fixed in stages 1 and 2; the full review at the end
  of the epic reads them again.
- `howto/mcp.adoc` was checked whole on 2026-12-08; 3.4 adds the write part, checks the whole
  page again and moves the date.
- The face tests record every public member: a new public method on `DocumentApi`, `ServiceKit`
  or `Documents` owes its row in `tests/unit/api/test_api_faces.py`, and new tests owe
  `make scenario-map` (stage 2's first `check-all` failed on both).
- Open issues in tasks.md, new this stage: a `search` tool over `kit.search` (B13, #968), when a
  story needs it.
- The builders' task gate misses what only the full lanes check (stage 1's note stands): a new
  generated class owes `make refresh-snapshot` and `make refresh-served-golden`; a new settings
  slot owes its row in `test_settings_model_adversarial.py`. 3.1 changes `rp_provenance.yaml`: its
  builder works in its own worktree and runs `make generate` there.
- A file near the 300-line guard: `document_api.py` is at 299 lines.

The next item:
Stage 3, task 3.1. Read first: tasks.md § 3, design.md D-5, D-6, D-9, D-10, DD-1 to DD-7,
specs/rp-mcp-surface.

## Prompt
Act as the team lead. Deliver stage 3 of openspec/changes/mcp-surface from handover.md.
