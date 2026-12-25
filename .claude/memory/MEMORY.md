<!-- Regenerable orientation INDEX for RDF Persistence. Auto-loaded into every session (first ~200
     lines) — keep it ≤200 lines and curate ruthlessly. This is an INDEX, NOT authority: the truth
     is `openspec/specs/` (orientation: openspec/config.yaml's `context:` field). If this note ever
     disagrees with it, it wins. Stable, CONFIRMED facts only: codebase patterns, key paths. No
     session notes, no unverified conclusions, no epic detail (in-flight work lives in
     openspec/changes/). One-line entry per linked note. -->

# Project Memory (index) — RDF Persistence

## Project Overview

- A toolkit for model-driven RDF applications: a library, a code generator and a service kit.
- Packages: `rdf_persistence/` and `rdf_persistence_generation/` (no `/src`). Default branch: `develop`.
- Layers: `entrypoints → services → adapters → domain`; only services import adapters. Enforced by
  `.importlinter` (`make check-architecture`).
- `make` is the dev/CI interface (`make help`); Python runs through uv. Binding: `AGENTS.md`.

## Spine (where work and truth live)

- EPIC ≡ `openspec/changes/<id>/proposal.md`; PLAN ≡ `design.md` + `tasks.md`.
- Durable truth: the `rp-*` capabilities in `openspec/specs/`. Docs: `docs/`, start with
  `questions.adoc`.
