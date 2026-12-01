# Which release each *Unreleased* entry belongs to (input of task 1.5)

Read on `origin/develop` at `f3f2819b3`, 2026-12-01. *Unreleased* is `CHANGELOG.md` l.8-145.

**Method.** (1) `git blame` gives the commit that wrote each line; the first tag of v0.19.0 to
v0.22.0 that holds it (`git merge-base --is-ancestor`) is the release that shipped the **entry**.
(2) The GitHub release notes (`gh release view vX.Y.Z`) name the commits of the **code** each entry
describes. When the two differ, the code's release wins (D-6): an entry written after the release
that shipped the code goes to that earlier release. Tags: v0.19.0 2026-11-29, v0.20.0 2026-11-29,
v0.21.0 2026-11-30, v0.22.0 2026-11-30 (the release notes' dates). No `feat`, `fix`, `perf` or
`revert` commit landed after v0.22.0 (`git log v0.22.0..origin/develop`): after the clean-up,
*Unreleased* is empty.

| Entry (CHANGELOG l.) | Section | Entry's release (blame) | Code's release (notes) |
|---|---|---|---|
| `dependents=` → `dependent_records=` (11) | BREAKING | 0.21.0 `53dff4d0d` | 0.21.0 (in the notes' BREAKING) |
| `referrers.Dependents` → `DependentRecords` (13) | BREAKING | 0.21.0 `7ea767098` | 0.21.0 (not in the notes) |
| `discussion.dependents` (15) | BREAKING | 0.21.0 `7ea767098` | 0.21.0 (not in the notes) |
| `schema_structure.is_whole` removed (17) | BREAKING | 0.21.0 `7ea767098` | 0.21.0 (not in the notes) |
| `AggregateOpenApi` takes `wholes=` (19) | BREAKING | 0.21.0 `7ea767098` | 0.21.0 (not in the notes) |
| `Aggregates.remove` keyword-only (21) | BREAKING | 0.20.0 `0b6c69ffb` | 0.20.0 (in the notes' BREAKING) |
| `Collaboration.release_unreadable` removed (24) | BREAKING | 0.20.0 `4c675e72c` | 0.20.0 (not in the notes) |
| `ServiceKit.set_grants` switch (27) | BREAKING | 0.20.0 `4c675e72c` | 0.20.0 (not in the notes) |
| failed-release record WARNING → ERROR (30) | BREAKING | 0.20.0 `4c675e72c` | 0.20.0 (not in the notes) |
| replace naming another class → 422 (33) | BREAKING | 0.22.0 `3eb9f5eaa` | 0.22.0 (in the notes) |
| family routes as `anyOf` (36) | BREAKING | 0.22.0 `c4cc5fb94` | 0.22.0 (in the notes) |
| `<Class>Family` refused (39) | BREAKING | 0.22.0 `c4cc5fb94` | 0.22.0 (in the notes) |
| family filters and sort (43), `anyOf` (49), TypeScript family (53) | Added | 0.22.0 | 0.22.0 |
| `value_to_graph` / `value_from_graph` (58) | Added | 0.21.0 `9fa7e7e6b` | 0.21.0 (`a2e452e`) |
| strict `check-map` (64), spec-link check (67), value-mapping tests (70) | Added | 0.22.0 | 0.22.0 |
| `require_principal` (72), `.tenant` (77), `testkit.prohibit` (79) | Added | 0.21.0 `e4858f17c` | 0.21.0 |
| `ServiceKit.set_grants` (81), start-up release (83), span (85), `caller_access` (87) | Added | 0.20.0 `4c675e72c` | 0.20.0 |
| the cascade refuses service-written members (91) | Changed | 0.21.0 `fdce71fab` | 0.21.0 (`a82984e`) |
| refused-removal texts agree in number (97), boundary check names the kind (99) | Changed | 0.20.0 `0b6c69ffb` | 0.20.0 |
| `release_assignees` on a non-active tenant (101), IRI filter check (103), assignee docs (105) | Changed | 0.20.0 `4c675e72c` | 0.20.0 |
| the mapper's read state (107) | Changed | 0.22.0 `8c5c1d673` | 0.22.0 |
| the `files.adoc` snippet (110), subclass reads (113), subclass create (117) | Fixed | 0.22.0 | 0.22.0 |
| nesting save `Conflict` (122) | Fixed | 0.21.0 `fdce71fab` | 0.21.0 |
| hand-built `GuardContext` (124, #533) | Fixed | 0.21.0 `a53723b81` | 0.21.0 (`60b9655`) |
| equal `$defs` entry listed once (128, #459) | Fixed | 0.20.0 `0b6c69ffb` | 0.20.0 (`d996315`) |
| toolkit target the module's target does not generate (131, #192 a) | Fixed | **0.21.0** `56913f212` | **0.20.0** (`b98ba58`) |
| untyped root links a removed root (133, #252 a) | Fixed | **0.21.0** `56913f212` | **0.20.0** (`e97e80d`) |
| member-class race (135), cascade over nested (138), shortest way back (140) | Fixed | 0.21.0 `56913f212` | 0.21.0 |
| `EventHub.followers` / `backlog` (144, the second `### Added`) | Added | 0.21.0 `56913f212` | 0.21.0 (`ce706b4`) |

**0.19.0** has no hand-written entry: every line of *Unreleased* was written after v0.19.0 was
tagged. Its section holds only the link to its release (DEC-8).

**Changes the hand-written file never recorded** (evidence for DEC-8): `grep` of `CHANGELOG.md`
finds no entry for 0.19.0's members route and model reference, 0.20.0's referrers route, cascade
delete over HTTP and core-slot test queue, or 0.21.0's batch writes (`rp-transactions`) and write
transformers; they are in the release notes only.

**Breaking notes the release notes lack** (evidence for DEC-1): of the 12 breaking entries above,
7 are in no GitHub release (0.20.0: 3 of 4; 0.21.0: 4 of 5; 0.22.0: 0 of 3). They reached a reader
through the hand-written file only.

The rows marked as verified against the notes were checked by the planner; task 1.5 checks every
row against the notes again before it moves an entry, and records any change here.

**Re-check of task 1.5** (2026-12-01, `origin/develop` at `94d2c012d`). Each blame commit of the
table is first held by the tag its row names (`git merge-base --is-ancestor`); each commit named
in the *Code's release* column is in that release's notes and first held by its tag; `a2e452e`,
`a82984e`, `60b9655`, `ce706b4` in 0.21.0, `d996315`, `b98ba58`, `e97e80d` in 0.20.0. Release
dates from `gh release view`: 0.19.0 and 0.20.0 2026-11-29, 0.21.0 and 0.22.0 2026-11-30. No row
changes. One fact changed since the plan: four `feat` commits landed after v0.22.0
(`toy-service-without-workarounds`, PR #606), so *Unreleased* keeps their lines after the
clean-up; they are not moved (RISK-1).
