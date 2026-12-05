<!-- SECONDARY INPUT: preserved, never groomed. Not shaped yet: no proposal.md. -->

# Seed of themes-follow-features

**Origin:** the owner, 2026-12-05, while shaping `split-the-themes` (its `inputs/qa.md`, Q-5 and
Q-8). The owner chose to include the theme half of review finding F-P1A-029; the bet then became
HUGE, and the owner split it out as this second EPIC (`split-the-themes` DEC-6).

**The finding** (toolkit critical review, P1A, `archive/2026-12-04-toolkit-critical-review/analysis/`):
F-P1A-029, "The library's grouping does not follow the feature areas: discussions, workflows,
collections and prefixes share one `collaboration` theme" (`rdf_persistence/collaboration/__init__.py:1`).
The review's response: "align themes with the catalogue's capabilities when the catalogue is
settled". Its provenance half is `split-the-themes`' (DEC-11 there).

**What is known now (develop at `e15eea4bd`):**
- `rdf_persistence/collaboration/services/` holds 16 modules; the LinkML schemas are already
  separate (`model/rp_discussion.yaml`, `rp_collections.yaml`, `rp_prefixes.yaml`,
  `rp_collaboration.yaml`), but generate into one package,
  `rdf_persistence.collaboration.domain.generated` (`pyproject.toml` `[tool.rp-generate]`), plus
  the technical `rp_collaboration_services.yaml`.
- A theme move changes `[tool.rp-generate]` rows, generated deep paths (consumer-visible), the
  `themes-layered` and `collaboration-layers` contracts and the docs' architecture pages.

**Appetite (the planner's estimate):** LARGE.

**Waits for:** `split-the-themes` stages 4a and 4b merged, so that each module moves whole, once,
at its final size. Questions for its shaping session: the theme map (one theme per feature or
fewer), shims for generated deep paths, whether the catalogue is "settled" (the review's trigger).
