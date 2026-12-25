<!-- Parents: toolkit critical review F-P1A-029 (theme half; archived
     2026-12-04-toolkit-critical-review), `split-the-themes` DEC-6 (archived 2026-12-21);
     capabilities rp-package-boundaries, rp-generation.
     Seeds: inputs/seed.md, inputs/structure-feedback.md, inputs/qa.md, inputs/issue-triage.md. -->

# EPIC: Themes follow features

## Why

Discussion, workflow, reference collections and prefixes share one `collaboration` theme (44
modules and one generated domain package), so a change to one feature sits among the other three
and selects all their tests (F-P1A-029). `split-the-themes` has brought every module to its final
size, so each file can now move once.

**Need served (D-12):** no consumer asks. The first consumer regenerates once and changes a line per
deep import of a moved name.

**Kind:** development. **Starts after:** `listing-query-cost` archived (its open stages edit the
modules that move), `oversized-modules` archived.

## Appetite

**LARGE.** Three stages, one PR each. Four new themes, one removed domain package, four generated
domain targets and three generated service targets replace two. No behaviour changes.

## Solution outline

Each feature the catalogue names gets its own theme; `collaboration` keeps only what composes them.

| Theme | Holds | Capability |
|---|---|---|
| `discussion` | comments | `rp-discussion` |
| `workflow` | states, transitions, assignees | `rp-workflow` |
| `reference_collections` | collections, members, nesting | `rp-reference-collections` |
| `prefixes` | the tenant prefix registry | `rp-prefix-registry` |
| `collaboration` (stays) | the `Collaboration` face, write rules, referrers, history | the rest |

| Stage | Moves | Value on its own |
|---|---|---|
| 1 | shared write helpers down to `persistence`; `prefixes` | a prefix change stays in one theme; the recipe is proven on the smallest feature |
| 2 | `discussion`, `workflow` | comments and workflows are changed and tested apart |
| 3 | `reference_collections`; the `rp_collaboration` root goes | `collaboration` holds only composition; the docs describe the final map |

## Key decisions

Decided by the owner, 2026-12-23, on Q-1 to Q-6 of [inputs/qa.md](inputs/qa.md): "Accept all six".

- **DEC-1** This EPIC splits `collaboration` by feature and nothing else (Q-1). Because: that is the
  seed; the other findings are independent bets. So: the structure feedback's F-2 to F-6 and F-8 are
  No-gos here; F-2 with F-3, and F-6, are changes of their own, and F-8 is the next EPIC. Not: F-8 in
  this EPIC (VERY LARGE, and its shared API base moves first).
- **DEC-2** Four themes, `discussion`, `workflow`, `reference_collections`, `prefixes`, named after
  the capabilities; `collaboration` stays on top (Q-2). Because: they import each other in one
  direction only. So: the order is `tenancy` < `discussion` < `prefixes`, `reference_collections`,
  `workflow` < `collaboration`, `events`. Not: a theme named `collections` (it reads as the standard
  library's module).
- **DEC-3** No shim at an old path; each stage is **BREAKING** and lists old → new in the CHANGELOG;
  the three stages ship in one release (Q-3). Because: the consumer regenerates once.
- **DEC-4** A stage moves; it changes no logic. A body changes only an import or a module
  qualifier; a test changes only its path, imports, patch targets, logger names and pinned module
  lists. Because: `split-the-themes` DEC-4, whose diffs read as moves.
- **DEC-5** The catalogue is settled for these four features (Q-4).

## Rabbit-holes

- **Improving what moves.** A smell becomes a note in `tasks.md`, never an edit.
- **A theme for the write rules.** `collaboration` keeps them; no finding asks.
- **Logger names** follow the module (`__name__`); they change with it and the CHANGELOG says so.
- **Every guard that names `collaboration`** (import contracts, layout table, public surface, ruff
  ignores, the generator's reading list) must name the new themes, or it silently covers less.

## No-gos

- No behaviour change: no request or response text, stored triple, class or slot URI, exception or
  message, or public signature changes.
- No root name of `rdf_persistence` or `rdf_persistence.api` is removed or changes object.
- No move of the metamodel schemas' files under `model/` (a consumer's `imports:` stay valid), but
  for the removed `rp_collaboration.yaml` root.
- No split of the `api` theme (F-8), no port moves (F-2), no S3 change (F-3), no activity module
  (F-4), no change to P-0011 (F-5), no change to which data files are generated (F-6).
- No fix of the issues in [inputs/issue-triage.md](inputs/issue-triage.md).
- No consumer repository edit, no release by this EPIC.

---

## What Changes

- **BREAKING** deep paths: the modules and generated classes of the four features move from
  `rdf_persistence.collaboration.*` to `rdf_persistence.<theme>.*`.
- **BREAKING** `rdf_persistence/model/rp_collaboration.yaml` and
  `rdf_persistence.collaboration.domain` are removed.
- The stage map is `design.md` D-1 to D-4.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-package-boundaries`: MODIFIED "Themes import in one order"; ADDED "Each collaboration feature
  has a theme of its own".
- `rp-generation`: MODIFIED "Each domain module is generated in its theme".

## Impact

`rdf_persistence/{collaboration,persistence,api,messaging,testkit}/`, the root `__init__.py`, the
model annotations and `pyproject.toml` targets (`make generate`), `rdf_persistence_generation`
imports, `.importlinter`, `ruff.toml`, `tests/`, the docs, `CHANGELOG.md`.

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 shared helpers and `prefixes` | #1233 | as shaped | the `Assignable` block of the TypeScript reference file moved until stage 2 moved it back (D-1) |
| 2 `discussion`, `workflow` | #1238 | as shaped | `Assignable` left the generated context and shapes of the API package (D-7) |
| 3 `reference_collections` | #1241 | as shaped, with `member_sources.py`, which the plan had missed (D-10) | `hidden_count` is declared in two schemas, and `MemberList` left the generated context and shapes of the API package (D-13) |
| docs | #1244 | the upgrade note (D-18) | none |

Promised and not got: none; all 18 criteria pass (`evidence/acceptance-criteria.md`). What is left
open is in section 7 of `evidence/acceptance-report.md` and in #1232. Each D-n is in
`evidence/decisions-log.md`.
