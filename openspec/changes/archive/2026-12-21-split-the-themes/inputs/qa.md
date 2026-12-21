<!-- SECONDARY INPUT: preserved, never groomed. -->

# Q&A record of split-the-themes

The planner asked the owner directly, in four rounds (the VERY LARGE cap), on 2026-12-05. Each question offered the
options below with one recommendation; the owner chose. Where the owner chose against the
recommendation, the row says so.

## Round 1 (shape)

| Q | Question | Recommended | Owner's answer | Decision |
|---|---|---|---|---|
| Q-1 | F4–F7: one OpenSpec change with a stage per area, or four changes? | one EPIC | **one EPIC** | DEC-1 |
| Q-2 | F4 (eight modules, 3,489 lines): one stage or two? | two (4a commit-side rules; 4b collaboration and bus) | **two** | DEC-3 |
| Q-3 | B14 moves `run_queue`, `selection_data`, `changed_tests` into a second distribution, out of the guard's reach. What does the testkit stage cover? | `fakes.py`, and the guard's `PACKAGES` gains the new distribution's package, so the three keep their ceilings there and are split in the same stage | **as recommended** | DEC-9 |
| Q-4 | B4's F4/F5 design debts (keyed registry F-P1A-009; `Tenancy` bundle F-P1A-020, breaking): in this change? | no, pure moves only | **include the redesigns** (against the recommendation) | DEC-5 |

## Round 1, second batch

| Q | Question | Recommended | Owner's answer | Decision |
|---|---|---|---|---|
| Q-5 | Which redesigns join? (multi-select) | registry, provenance and ids home, `Tenancy` bundle; not the theme move | **all four**, the theme move included (against the recommendation on the fourth) | DEC-5; the theme move re-decided in Q-8 |
| Q-6 | A stage that both splits and redesigns: how delivered? | move PR, then redesign PR | **as recommended** | DEC-4 |
| Q-7 | `schema/services/schema.py` (335, listed, in no follow-up): include? | add it to F6's stage | **as recommended** | DEC-2 |
| Q-8a | Faces: may a face stay listed, as `session.py` does in B4? | no: every module leaves `CEILINGS`; a face over 300 shortens its delegate docstrings | **as recommended** | DEC-7 |

## Round 2 (appetite, redesign homes, proofs)

| Q | Question | Recommended | Owner's answer | Decision |
|---|---|---|---|---|
| Q-8 | With all four redesigns the bet is HUGE; `epic-planning` splits a HUGE bet before planning. Proceed how? | two EPICs: `split-the-themes` (VERY LARGE) and `themes-follow-features` (LARGE, after stages 4a and 4b) | **two EPICs** | DEC-1, DEC-6 |
| Q-9 | Home of provenance and activity-id minting? | the `provenance` theme | **as recommended** | DEC-11 |
| Q-10a | Shipping the `Tenancy` break? | hard break, 0.x minor, migration note | **as recommended** | DEC-12 |
| Q-11 | Proofs every stage carries (multi-select) | (offered: unchanged suite on moves; a face test per face; redesign equivalence; guard and contracts) | **all four** | DEC-13 |

## Round 3 (risks)

| Q | Question | Recommended | Owner's answer | Decision |
|---|---|---|---|---|
| Q-12 | When may a stage start, given B5, B6, B10, B14 edit most modules? | after its waits merge; never edit a file another change has in flight | **as recommended** | DEC-8 |
| Q-10 | B10 and B5 reshape `schema_structure`, `vocabulary`, `access`, `workflows`: how firm are those stages' maps? | provisional concern map plus a re-map task at stage start, verified by the checker | **full symbol-level maps now** (against the recommendation): a drifted map returns to the planner for a re-plan and re-gate | DEC-10 |
| Q-13 | GitNexus HIGH/CRITICAL impacts? | pre-approved for move PRs (no expected value changed, `make check-all` green); each redesign PR's impacts go to the owner | **as recommended** | DEC-14 |
| Q-14 | Record the second EPIC how? | `themes-follow-features/inputs/seed.md` and a backlog row in this PR; no GitHub issue until the owner says so | **as recommended** | DEC-6 |

## Round 4 (the module maps' questions)

Five read-only map readers, one per stage, read `develop` at `e15eea4bd`. Their findings raised
four questions for the owner. The planner settled the rest in design.md, following
`split-the-session`'s precedents; the owner may overrule them at sign-off.

| Q | Question | Recommended | Owner's answer | Decision |
|---|---|---|---|---|
| Q-15 | A class too big for its face (`Iris` 573 lines, `AccessRules`, `WriteGuards`, `ReferenceCollections`): a linear base-class chain (bodies byte-identical) or composition with delegates? | base chain | **"It must follow the cosmic python architecture. It has to be clean and robust and importantly maintainable and elegant."** Read as: composition by responsibility (`cosmic-python` CC-SRP, CC-DIP), no partial-class inheritance for size, no splinters (AP-OVER-FRAGMENTATION) | DEC-15 |
| Q-16 | The tool faces `selection_data` and `changed_tests` pin their public `__all__` | the face re-exports its `__all__` | **as recommended** | DEC-16 |
| Q-17 | One `urn:uuid:` constant, though iris ranks below provenance | the constant in `iris/domain/layout.py`; minting in `provenance/services` | **as recommended** | DEC-11 |
| Q-18 | `SessionInvariants` sits above tenancy; `Tenancy` derives its `keys` today | move it to `persistence/services/session_scope.py`; `Tenancy` derives `keys` and refuses invariants that carry keys | **as recommended** | DEC-12 |

## The gate's question (after run 1 of the fresh-reviewer gate)

| Q | Question | Recommended | Owner's answer | Decision |
|---|---|---|---|---|
| Q-19 | `Tenancy` has 31 public members; its face is estimated at 290–340 lines. If over 300 after the move? | the public part `tenancy.records` in the bundle PR (CC-ISP); a measured ceiling until then | **as recommended** | DEC-17 |

## Not asked, assumed (the developer may overrule)

- The change id `split-the-themes` (the planner's working id, told to the coordinator).
- The CHANGELOG lists each moved deep path, old → new, as B4's D-4 does; no shim (DEC-4 of
  `split-the-session` reused, `rp-package-boundaries` D-26).
- The first consumer's deep imports are unverified (as B4's RISK-1); the owner tells it the moved
  paths after each stage (D-12).
