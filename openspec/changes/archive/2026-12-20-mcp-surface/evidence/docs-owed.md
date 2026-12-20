# Docs owed: mcp-surface

Decided at accept, 2026-12-20. The EPIC added user-facing behaviour (a second surface), so docs are
owed. The stages wrote the new pages; this stage owes the checks and corrections below.

| Page | Owed | Type | Check | Done |
|---|---|---|---|---|
| `architecture/access-control.adoc` | Whole-page check against the code (names, order of checks, defaults, links); DD-9's imprecise sentence about how MCP tools reach the move and the delete | Explanation | Clarity check | Yes: every `kit`, `Gate`, `AccessPolicy` and `Transitions` name read against the code; the sentence now says tools reach a move or a delete through `kit.collaboration`; `:page-checked:` stays 2026-12-20 |
| `howto/enforce-access-on-a-new-surface.adoc` | One line owed by B5's how-to (`enforcement-in-the-core` is archived, the page lives here): "the surface's verifier", not "the kit's verifier" | How-to | Cold reader | Yes; `:page-checked:` moved to 2026-12-20 |
| `howto/mcp.adoc` | Define tenant and aggregate at first use (DD-7 cold-reader remainder) | How-to | Cold reader | Yes |
| `howto/access.adoc` (agents section), `howto/settings.adoc` (`mcp` group) | The sections the EPIC edited re-read for the names they use | How-to | Cold reader | Sections only: the whole pages were not re-checked, so their `:page-checked:` dates are not moved |

Not owed: `questions.adoc` (carries the MCP question since stage 2), the CHANGELOG (written per
stage).

Not done from DD-7's remainder: "no snippet for setting the group" and dense table cells in
`mcp.adoc`; not defects of correctness, listed in the floor issue.
