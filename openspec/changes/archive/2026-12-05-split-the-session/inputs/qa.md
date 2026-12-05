# Q&A record of split-the-session (secondary; never deleted or groomed)

The planner ran as a subagent on 2026-12-04 and could not ask the owner. Each question gives a
little context, the options, one recommendation with its reason (R-0014). Evidence:
[recheck.md](recheck.md); the backlog row: [seed.md](seed.md).

## Round 1 (shaping, 2026-12-04): settled by the lead

**The lead's choice (2026-12-04), on the developer's instruction "go ahead, finish":** the
recommended option (a) for every question. The developer did not answer each question; the
developer may overrule any choice, and design.md *Open Questions* says what each other option
changes.

| Q | Option taken | Decision |
|---|---|---|
| Q-1 what B4 covers | (a) the session only; the row's other findings become todos | DEC-1 |
| Q-2 the face's shape | (a) composition, `session.py` about 650 lines with a ceiling | DEC-2 |
| Q-3 moved deep paths | (a) no shim; the CHANGELOG lists old and new paths | DEC-5 |
| Q-4 B5's seam | (a) `SessionScope` and its test, no check or port | DEC-6 |
| Q-5 GitNexus impacts | (a) HIGH and CRITICAL pre-approved, no expected value changed, `make check-all` green | DEC-9 |

The other options are not taken. The questions as they were put follow.

### Q-1 What does B4 cover?

The P8 row lists 18 findings. Ten are about `session.py`; the others are about `tenancy.py`
(F-P1A-020, F-P7-019, F-P0-005), the three rule registries and provenance homes in `collaboration`
(F-P1A-009, F-P1A-011, F-P1A-029, F-P7-020), the root `__init__.py` and the `api` names in it
(F-P0-004, F-P1A-007), and `served_root` (F-P1A-010). `module-size-and-layers` DEC-7 (owner,
2026-12-01) orders the splits persistence, api, generator, collaboration, tenancy, iris, testkit,
each its own change.

- (a) **recommended**: the session only: `session.py` split in four stages, the catalogue
  injection (F-P3-003) and the decision on the three write paths (F-P1A-023). Every other finding
  gets a todo naming the follow-up change of DEC-7 that takes it. Reason: the session alone fills
  LARGE (2,235 lines, 113 importing files, 830 persistence test ids); B5 needs only the session's
  seam; DEC-7's order stands.
- (b) the session plus a fifth stage that splits `tenancy.py` into routing, lifecycle and restore
  and gives `Tenancy` a bundle for its nine session options (B1's `SessionInvariants` for three of
  them). VERY LARGE; the bundle changes `Tenancy`'s signature (**BREAKING**), against B1's LD-1
  "Tenancy keeps its signature".
- (c) the whole row: HUGE, to be cut into several EPICs before planning.

Preview of (a)'s todo for `Tenancy`: "F5 `split-tenancy`: split `tenancy.py` (F-P7-019); take
`SessionInvariants` in place of `removals`, `dependent_records`, `dependence` (F-P1A-020); breaking,
so its own `feat!`."

### Q-2 What shape does the session's face take?

The split moves each concern into its own module. `Session` has 34 public methods and properties,
each with a docstring the docs and the consumer read (10 to 30 lines each).

- (a) **recommended**: composition. Each concern is a class of its own (`AggregateReads`,
  `Outbox`, `LoadedGraphs`, `Transaction` with its commit parts) that receives only what it needs.
  `Session` keeps every public method as a one-line delegate under its full docstring. `session.py`
  shrinks from 2,235 to about 650 lines and stays on the size guard's list with that ceiling
  (`module-size-and-layers` DEC-3 allows it); every new module is at most 300. Reason: real seams,
  each part testable alone, one place for B5's check, the documented face unchanged.
- (b) mixins: `class Session(AggregateReadsMixin, OutboxMixin, ...)`, one module each. Every module
  under 300 and no test touched, but the concerns still share every private attribute, so the
  coupling does not change and B5's check has no one place.
- (c) composition with a thin face: delegates keep a one-line docstring pointing at the part.
  `session.py` near 400 lines, but the API reference and the IDE help lose the detail on `Session`.

Preview of (a):

```python
async def pending_activities(self) -> list[tuple[str, Graph]]:
    """The activities of the provenance graph that wait to be relayed, ... (docstring unchanged)."""
    return await self._outbox.pending_activities()
```

### Q-3 What happens to the deep paths of the names that move?

Only `Session` and `open_session` are root names, and they stay in `session.py`. Twenty other
names are imported from `rdf_persistence.persistence.services.session` by the library, the
testkit and the tests (`GuardContext`, `WriteGuard`, `Transaction`, `utc_now`, `Clock`, `Stored`,
`OnCommit`, `changed_text`, the request builders); a consumer may import some of them by deep path
(unverified, the review's Q-25).

- (a) **recommended**: no shim. Every importer in this repository imports the name from its new
  module in the same task; the CHANGELOG's *Changed* entry lists each old path and its new one.
  Reason: the precedent (`rp-package-boundaries` "The public names survive the move, the old deep
  paths do not", D-26; `module-size-and-layers` no-go "no shim at a moved deep path";
  `howto/settings.adoc:270` "only a deep import breaks").
- (b) `session.py` re-exports the moved names for one minor release, with a `DeprecationWarning`
  on use, then drops them. Costs a module `__getattr__` and a follow-up removal; against D-26.

### Q-4 How much of B5's seam does B4 build?

B5 puts one access check below every surface (F-P5-005, F-P1A-003). Its form waits on B5's own
questions (Q-20, Q-21, Q-27 of the review).

- (a) **recommended**: B4 builds the place, not the check. Every store call of the session goes
  through one object, `SessionScope`; every listing through its `catalogue`; every commit through
  one call in `CommitRequest`; a test fails if a session module reaches the store another way.
  B5 adds its check there. Reason: no guessed port; B5 shapes the check after its own answers.
- (b) B4 also adds an allow-all `AccessCheck` port on `SessionScope`, called at the three points
  and doing nothing. Saves B5 one stage, but fixes the port's signature before B5's questions are
  answered.

### Q-5 May the lead accept GitNexus HIGH or CRITICAL impacts on the moved symbols?

`AGENTS.md`: a HIGH or CRITICAL impact goes to the developer. Every stage moves symbols that
`Session` and `Transaction` callers reach (113 importing files), so every stage will report one.

- (a) **recommended**: pre-approve them for this change, as `module-size-and-layers` did, on
  the condition that a stage changes no assertion of an existing test and `make check-all` is green.
  Reason: the proof of a pure move is the unchanged suite, not the impact count.
- (b) each stage's impact goes to the owner before the stage's first move.
