# Acceptance report: split the oversized modules (`oversized-modules`)

Written 2026-12-23 on `develop` at `1a7e100f4`. **All criteria pass.**

## 1. In short

The project limits a source file ("module") to 300 lines. Six library modules were over it and only
stopped from growing. Each was split: the original module stays as the public front (the "face") and
the work behind it moved to smaller modules (the "parts"). Four are now under 300 lines. The other two
are shorter but still over, and stay on the limit's exception list at their measured size. For users
of the library, behaviour is the same, with one breaking change: the eight methods of a database
session that read and mark the outbox (the queue of events waiting to be published) are now reached
as `session.outbox.<name>`. Some internal import paths also changed; the changelog lists each one.

## 2. What was done

| Stage | What | Pull request |
|---|---|---|
| 1 | Split the problem (error answer) module and the service wiring module; shortened the documents module | [#1202](https://github.com/meaningfy-ws/rdf-persistence/pull/1202) |
| 2 | Split the aggregates module (read and write of stored objects) into four parts | [#1204](https://github.com/meaningfy-ws/rdf-persistence/pull/1204) |
| 3a | Moved `open_session` to its own module; shortened the session module's method descriptions | [#1207](https://github.com/meaningfy-ws/rdf-persistence/pull/1207) |
| 3b | The breaking change: the outbox methods moved to `session.outbox` | [#1209](https://github.com/meaningfy-ws/rdf-persistence/pull/1209) |
| 4 | Shortened the method descriptions of the service kit (the object an application builds its web routes with) | [#1212](https://github.com/meaningfy-ws/rdf-persistence/pull/1212) |

## 3. How it was done

Code moved unchanged, with a test recording each face's public members before the move. Each stage had
two code reviews and an independent check; all five checks passed and no review finding was rated
critical.

### Acceptance criteria

The criteria are the six scenarios of the change's specification. "Gates" means `make check-all` on
`1a7e100f4`: exit 0; the full test run gave 14,217 passed, 1 skipped, 2 expected failures; 67 of 67
layering rules kept; the map from scenarios to tests is in step.

| Criterion | Evidence | Verdict |
|---|---|---|
| A face keeps its members (names and parameters) | Face tests in `test_oversized_faces.py`, `test_api_faces.py`, `test_session_face.py`, in the gates. The only members removed are the eight of the approved breaking change | Pass |
| A moved name (`open_session`) is not re-exported, and the top-level `rdf_persistence.open_session` still works | `test_open_session_is_not_re_exported_by_the_session_module`, in the gates | Pass |
| The outbox is read through its part, and the session no longer has the methods | `test_the_outbox_is_read_through_its_part` (all eight names), in the gates; the relay tests call the new path | Pass |
| A part that imports its face fails the architecture check | Tried for this report: an import of the face was added to a copy of each of the six new parts of the faces; each broke one layering rule, which named the part | Pass |
| An error answer keeps its type, title and status | `test_every_problem_kind_answers_as_recorded`, in the gates | Pass |
| Size limit after the last stage: the four split modules are off the exception list; the other two are listed at their measured size with the reason | `test_module_size.py`, in the gates; line counts in section 6 | Pass |

The plan's limits also hold: no file of the code generator changed, no test file was deleted or
renamed, and the only change to the recorded public surface is the new home of `open_session`. One
test function was replaced in stage 3b because the number of session methods it counts changed.

The first gate run of this report failed in the type check because the new working copy lacked the
optional dependencies; after `make install` the whole run passed.

## 4. Decisions to vet

| Decision taken in delivery, not yet validated by you | Consequence | Recommendation |
|---|---|---|
| The session module stays at 508 lines, not the planned 325 (D-16, D-19; 493 then, 15 added by another change) | Two of its parts had no room for the longer descriptions | Accept |
| The service kit stays at 515 lines, not the planned 443 (D-22) | The estimate assumed one-line descriptions; going lower needs a breaking change, listed in the backlog as `service-kit-groups` | Accept |
| The code reference page no longer lists the eight outbox method signatures (D-20) | A reader finds them through the changelog and upgrade notes | Accept, add the entry later |
| Review findings below "critical" were not fixed (D-6, D-14, D-20, D-24) | Small inaccuracies in test descriptions and notes | Accept |
| In the last review, one of the two reviews ran on a smaller AI model than planned (D-24) | Slightly weaker structure review | Accept |

(`D-n` numbers are entries in the change's `evidence/decisions-log.md`.)

## 5. Demo and assessment

No separate demo: the work moves code, and the one change a user sees (the outbox path) is shown by
its test above. The success measure, the six scenarios, is met.

## 6. Measurements

| Module (lines) | Before | After | Target in the plan |
|---|---|---|---|
| `kit_wiring.py` | 308 | 255 | at most 300: met |
| `problems.py` | 408 | 279 | at most 300: met |
| `documents.py` | 315 | 205 | at most 300: met |
| `aggregates.py` | 548 | 240 | at most 300: met |
| `session.py` | 698 | 508 | listed at measured size: met (estimate 325 missed) |
| `kit.py` | 658 | 515 | listed at measured size: met (estimate 443 missed) |

All seven new modules are between 66 and 177 lines.

## 7. Left open

- `session.py` and `kit.py` remain over 300 lines.
- One how-to page (`enforce-access-on-a-new-surface`) points to `problems.py` for the error mapping;
  the list of error kinds it relates to now lives in `problem_kinds.py`.
- The `open_session` module imports the session face. The plan places it above the face, so it is not
  a part in the sense of the rule, but the specification does not say so in words.
- The first consumer must change any direct calls to the eight outbox methods and any old import paths.
  Its repository was not checked.

## 8. Your answer

Reply `accept oversized-modules` or `reject oversized-modules: <what is wrong>`.
