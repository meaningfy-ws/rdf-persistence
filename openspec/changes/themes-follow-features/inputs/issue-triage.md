<!-- SECONDARY INPUT: preserved, never groomed. -->

# Open issues related to `themes-follow-features` (triage of 2026-12-23)

All open issues (limit 200) were read by title and searched for theme, themes, feature folders,
package structure, styling, and the moving names (`collaboration`, `rp_*`, `.importlinter`,
deep path). No issue was commented on, edited or closed.

**In scope: none.** No open issue asks for the theme split; it comes from review finding
F-P1A-029 and the owner's `split-the-themes` DEC-6.

## Out of scope (near the change)

| Issue | What it holds | Why out |
|---|---|---|
| #1206 | `listing-query-cost` floor, items in `collection_reads.py`, `reference_collections.py` | behaviour and helper fixes; a move changes no logic. Its paths move: fix on touch |
| #1156 | `model-extension` floor, an item held by `Collaboration` | same |
| #1174 | `public-faces` floor: the theme-packages test exempts `api/__init__` by prefix | a test-guard nit of the `api` face |
| #946, #949 | API kit and router interface debt; test tidy-up after the split | the `api` theme (F-8), not this split |
| #978, #950 | new collaboration answers and routes | features |
| #252, #235, #963 | referrer guard, nested-collections race, member cap | behaviour |
| #752 | limit a root class's writes to a role | an access feature |
| #863 | `Tenancy` passes a catalogue | a signature, no move |
| #818, #695, #629, #1105 | generator structure | the generator package, not the library's themes |

## Unrelated

Every other open issue (stores, performance, events, listing budgets, test hygiene, process).
The search for "styling" finds none.
