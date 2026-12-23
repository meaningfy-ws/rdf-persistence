# Cold read: the docs stage

One fresh agent (sonnet), 2026-12-23, given only `howto/enforce-access-on-a-new-surface.adoc`, the one
how-to this stage changes.

| Step | What it did | Where it got stuck | Fix |
|---|---|---|---|
| 3 Refusals (the step this stage changed) | Mapped the four errors to the codes | Nowhere | none needed |
| 1, 2 Token and session | Verified, opened `kit.caller_session` | No construction call for an own-audience verifier; no signatures for `kit.require` and its siblings | not this change's |
| 4 Complete, validate, stage | Copied the snippet | Where `version` comes from; how to create | not this change's |
| 5, 6 Raw read and slots | Partly | Where `access`, the graph list, `cls` and `root` come from | not this change's |
| Background jobs | Found `require_principal` | How to open a session from its result | not this change's |

The stuck points outside step 3 are older than this EPIC, which moved modules and changed no behaviour
the page teaches. They are left for a change to the page itself (D-26).
