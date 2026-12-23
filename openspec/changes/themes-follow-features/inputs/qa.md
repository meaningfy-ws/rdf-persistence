<!-- SECONDARY INPUT: preserved, never groomed. -->

# Questions for the owner: round 1 (2026-12-23)

The owner's order, 2026-12-23: "shape openfga-role-source and themes follow up topics in subagents.
Shape and plan. Consider the including the related open issues".

Shaped by an agent with no live owner. **No question is answered yet.** The EPIC and PLAN assume the
recommendation of each; an answer that differs re-shapes the parts named.

## Q-1 What does this EPIC hold: the theme split alone, or the structure feedback too?

`structure-feedback.md` holds findings F-1 to F-8, frozen 2026-12-12, "nothing decided".

**Recommendation (assumed): the split of `collaboration` alone** (F-P1A-029, theme half, which is
what `seed.md` asks). Per finding:

| Finding | Recommended home | Why |
|---|---|---|
| F-1 generated vs hand-written | no work | answered in `architecture/generation.adoc#kinds` |
| F-2 adapters name their port | a SMALL change of its own | independent of any theme move; ports move to `domain/` or `adapters/` |
| F-3 the S3 adapter | with F-2, or nothing | a paginator swap and a `list_buckets` check, unrelated to themes |
| F-4 a `file_activities` module | no work until asked | a schema split with no behaviour |
| F-5 generated classes outside `domain/` | **P-0011 stands**; no work | changing it reverses a hard rule, two specs, a generator check and the import contracts |
| F-6 unused `.ttl`/`.jsonld` copies | a generator change of its own (drop, do not move) | reaches consumers' generated output |
| F-7 the two buses | no work | the finding answers itself: they are complementary |
| F-8 the `api` theme by feature | **the next EPIC**, after this one | needs the shared API base (`auth`, `kit`, `router`) moved below the features first; a different bet, LARGE on its own |

Affects, if changed: the appetite (with F-8 it is VERY LARGE), the stages, the No-gos.

## Q-2 One theme per feature, or fewer?

**Recommendation (assumed): four new themes** `discussion`, `workflow`, `reference_collections`,
`prefixes`, named after the spec capabilities; `collaboration` stays as the theme that composes them
(the `Collaboration` face, the write rules, the referrers, the history). Not: a fifth `rules` theme
(no finding asks for it); fewer themes (they would keep the mix the finding names).

## Q-3 Shims for the old deep paths?

**Recommendation (assumed): no shim**, one **BREAKING** `feat!` per stage with old → new in the
CHANGELOG, as `split-the-themes` DEC-5 and `rp-package-boundaries` did; the three stages ship in one
release, so the consumer regenerates once. Not: re-export modules for one release (a second path to
keep, and generated code asks to be regenerated anyway).

## Q-4 Is the catalogue "settled" (the review's trigger)?

**Recommendation (assumed): yes for these four.** `rp-discussion`, `rp-workflow`,
`rp-reference-collections` and `rp-prefix-registry` are living capabilities and match the four
themes.

## Q-5 Invariants

Proposed by the planner, not confirmed: `design.md` § Invariants, INV-1 to INV-4.
**Recommendation: confirm them.**

## Q-6 The order of one TypeScript type

Raised by the plan attack. `rp_service.ts` writes the served types in schema file order, so the
split of `MemberList` into its own theme moves its block within the file (stage 3 only); the types
themselves do not change. **Recommendation: accept the one reviewed golden refresh** (design
DEC-8). The alternative, leaving `MemberList` in collaboration's schema, makes a lower theme import
a higher one.

# Answers, round 1 (the owner, 2026-12-23)

"Accept all six". This supersedes "no question is answered yet" above. Each recommendation stands:

- Q-1: the split of `collaboration` alone; F-2 with F-3, and F-6, are changes of their own; F-8 is
  the next EPIC.
- Q-2: four themes.
- Q-3: no shim; breaking; all three stages in one release.
- Q-4: the catalogue is settled for the four features.
- Q-5: invariants INV-1 to INV-4 confirmed.
- Q-6: `MemberList` moves, with one reviewed golden refresh.

Risks RISK-1 to RISK-3 (`design.md`) are accepted.

# Test scenarios (what the EPIC must prove)

Not interviewed; derived from the seed and from `split-the-themes` DEC-13, and carried as the spec
deltas' scenarios: the themes import in the new order; each domain module is generated in its new
theme; every public root name is the same object; the served OpenAPI document does not change; no
import contract stops covering a moved module.
