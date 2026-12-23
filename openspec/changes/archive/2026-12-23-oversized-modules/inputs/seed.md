# Seed: the seven modules still over the size guard

Secondary input, never groomed. The EPIC (`../proposal.md`) is the primary truth.

## The owner's request (2026-12-20, through the coordinator)

Shape an EPIC, suggested id `oversized-modules`, that splits the seven modules still over the
300-line guard, listed in `tests/unit/tooling/test_module_size.py` `CEILINGS`:

| Module | Ceiling in the list | Lines on `origin/develop` at `14f0666a7` |
|---|---|---|
| `persistence/services/session.py` | 685 | 685 |
| `api/entrypoints/kit.py` | 659 | 658 |
| `api/services/aggregates.py` | 563 | 563 |
| `api/entrypoints/problems.py` | 410 | 408 |
| `api/services/documents.py` | 315 | 315 |
| `api/entrypoints/kit_wiring.py` | 308 | 308 |
| `api/entrypoints/service.py` | 301 | 301 |

Follow the `split-the-themes` pattern: its proposal, design and tasks, and its decisions on face and
parts, no re-export (its DEC-4), and a CHANGELOG that lists each moved path. Weigh whether the layer
move of #818 (the generator outside `uml/`, 36 modules) belongs in the EPIC or stays separate, and
say why in `design.md` and a DEC; `generator-layers` already holds #818 in the roadmap. Add the EPIC
to `openspec/roadmap.yaml` (a fitting group, for example `structure`) with
`starts_after: [model-extension]`, because both touch `kit.py` and `session.py`. Check the overlap
with `public-faces` (#860, the #946 cuts) and record it. Derive the PLAN, attack it, and run the
clarity gate to at least 9 of 10 with fresh reviewer agents. Decisions that are the owner's go under
Open questions with a recommendation.

## What was read

`AGENTS.md`, `docs/modules/ROOT/pages/develop/agents.adoc`, `split-the-themes` (proposal, the first
135 lines of design, the head of tasks, its specs and handover), `public-faces` (design anchors for
`service.py`, tasks 2.1), `model-extension` (design O-1 on `session.py` and `kit.py`), the archived
`generator-layers` (proposal), `openspec/roadmap.yaml`, `openspec/changes/README.md`,
`tests/unit/tooling/test_module_size.py`, `.importlinter`, and the seven modules themselves.
