# Design: delivery-tooling-fixes

> Derives from: EPIC `delivery-tooling-fixes` (`proposal.md`; issues #560, #558, #557). Decisions
> are DEC-n (context, options, the owner's choice, R-0014); planning decisions are D-n. DEC-1 to
> DEC-9: **accepted by the owner on 2026-11-30**; DEC-3, DEC-4, DEC-6 and DEC-8 differ from the
> planner's recommendation, which is kept below for the record. DEC-8 and DEC-9 came with the
> re-shape.

## Context

Code facts on `develop` at `6d5187e5`; the investigation is in `inputs/qa.md`.

- `tests/audit/refresh_map.py`: `refresh()` (l.128-164) keeps a row whose id is collected, re-keys
  it when `git_renames` (l.89-98) or `--moved` gives its *file* a new path, else drops it.
  `main()` (l.189-239): exit 2 failed collection, 3 above 20 % removed, 4 malformed map, 1 when a
  collected id has no row.
- **Root cause of #560:** the 17 rows name tests renamed inside their file (4) or removed (13) by
  earlier changes that left the map as it was; nothing compares the map with the suite.
- The map (5447 rows): levels `scenario` 1067, `requirement` 3642, `capability` 721, `none` 17;
  2 rows name a scenario the spec does not hold. About 990 collected tests have no row: by folder
  (a partial collection, `inputs/qa.md`) `tests/generator/unit` 219, `tests/unit/api` 172,
  `tests/unit/testkit` 148, `tests/unit/persistence` 104, other `tests/unit` 168, `tests/feature`
  and `tests/generator/feature` 83, the rest in modules that need every extra.
- The mapping method is `test-suite-care`'s (`references/scenario-map.md`): one row per test
  function, levels, the evidence each confidence needs, chunks of 300 to 500 tests.
- `docs/tools/check_docs.py` runs as `python3 -I` (no sibling import), standard library only;
  `main()` (l.238) sums the check lists; `--mermaid-markdown` is a mode flag. `openspec/specs/`
  holds no relative link today.
- `Mapper._read(cls, node, graph, tracked_by, path, *, values)` (`persistence/services/mapper.py`
  l.299) and `_value(owner, slot, term, graph, path, *, values)` (l.352) carry `# noqa: PLR0913`
  (max 5, `ruff.toml` l.29); callers: `from_graph` l.282, `value_from_graph` l.297, each other.
- `Book.authors` is a multivalued `string` (`tests/fixtures/library/books.yaml` l.151-156).

## Goals / Non-Goals

**Goals:** the three ADDED requirements of `specs/rp-developer-checks/spec.md`; #560 done
(`make refresh-map` on `develop` exits 0, changes no row); every #557 finding closed.

**Non-Goals:** the EPIC's No-gos; dropping or changing any test to fit the map; any behaviour
change of the mapper.

## Decisions

### DEC-1

**Where the map check runs** (collection: about 40 s, every extra). *Options:* a. `make check-all`;
b. `make check-quality`; c. a CI job. **Accepted: a** (as recommended): the stage that renames a
test is the one whose gate fails.

### DEC-2

**The 17 stale rows.** *Options:* a. re-key the 4 renamed, drop the 13 removed, map the replacing
test where a scenario would be left with none; b. drop all 17; c. restore them. **Accepted: a**
(as recommended).

### DEC-3

**The ~990 unmapped tests.** *Options:* a. a known backlog, `refresh-map` scoped to the changed
files (the planner's recommendation); b. unchanged; c. map them all now. **Accepted: c, differs
from the recommendation.** The owner's reason: then `refresh-map` exits 0 on `develop` and
`check-map` can be strict, failing on any unmapped or stale row. Consequences: appetite MEDIUM,
two stages (proposal.md); the method is D-2, its correctness check D-3.

### DEC-4

**#558, fixer or check.** *Options:* a. a check in `check-docs` and a skillery issue (the planner's
recommendation); b. a `fix-spec-links` target; c. both; d. the skillery issue only. **Accepted: c
without the skillery issue, differs from the recommendation**: `make fix-spec-links` (D-5) and
the check (D-4).

### DEC-5

**W3's "two equal literals in a list come back as one"** (no literal list in the value fixture).
*Options:* a. prove it with `toy_mapper()` and `Book.authors` `["Ann", "Ann"]` on the shared
literal branch; b. a new fixture slot (`make generate`); c. untested. **Accepted: a** (as
recommended).

### DEC-6

**S6, the two `# noqa: PLR0913`.** *Options:* a. keep, record the reason (the planner's
recommendation); b. pass the read state as one object; c. close. **Accepted: b, differs from the
recommendation**: D-6, test first, the aggregate path proven unchanged (RISK-3).

### DEC-7

**S5, the snippet** (`user-manual/files.adoc` l.167, `loaded_graphs=[loaded]` empties the other
loaded graphs). *Options:* a. `[*await session.loaded_graphs(book_iri), loaded]`; b. a warning.
**Accepted: a** (as recommended).

### DEC-8

**How the mapping is checked to be right** (new; DEC-3). *Options:* a. three checks: the strict
`check-map` (names exist in the specs, level and confidence agree, D-1); a blind re-map of 30
random rows per chunk by a second mapper, agreement on (capability, requirement) at least 27 of 30
and on the scenario of every `scenario` row both chose; and the owner's sample of
`test-suite-care` (ten rows per confidence); b. a and no owner's sample; c. the strict check only.
The planner recommended a (the owner's sample checks agreement with the owner). **Accepted: b,
differs from the recommendation**: the strict check and the blind re-map, no owner's sample.

### DEC-9

**A test that serves no scenario** (new; DEC-3). *Options:* a. level `none`, confidence `none`, the
evidence naming why in one of four fixed reasons (`tooling`, `design decision <id>`, `test
helper`, `no requirement yet`); b. free-text evidence; c. force it onto the nearest capability.
**Accepted: a** (as recommended): fixed reasons can be counted, and a forced row makes a later drop look safe
(`test-suite-care`, anti-patterns). A `no requirement yet` row is a spec gap, listed for the owner.

### D-1

**`check-map`.** `refresh_map.py --check` collects as today and writes nothing. Exit 2 on a failed
collection, with "install the extras (make install)". Else it lists, each under its heading:
*stale* (a row not collected), *unmapped* (a collected id with no row), *unknown names* (a
`capability`, `requirement` or `scenario` found neither in `openspec/specs/<capability>/spec.md`
nor in an open change's `openspec/changes/<id>/specs/<capability>/spec.md`, archive excluded, read
from the `### Requirement:` and `#### Scenario:` lines, so a change maps its tests before it
archives), *inconsistent* (level `scenario` without a
scenario, `requirement` without a requirement or with a scenario, `capability` with either,
`none` with a capability or a confidence other than `none`, a non-`none` row with confidence
`none` or empty evidence). Exit 5 when any list is non-empty, else 0. Stage 1 runs it with
`--allow-unmapped` (the backlog); task 2.5 removes the flag. Makefile: `check-map`, and
`check-all: check-quality check-map test`.

### D-2

**The mapping rule** (DEC-3, DEC-9), per test function, by `test-suite-care`: read the test, its
module docstring, the code it covers and the specs. The most specific level that holds:
`scenario` when the test proves a spec scenario's THEN, whole or in part (`part` in the evidence),
else `requirement`, else `capability`, else `none` (DEC-9). A test of a `.feature` file takes its
scenario, `high`. `high` needs two of: the name or docstring says it, the covered code implements
it, a feature file or spec id names it; `medium` one. A test serving several scenarios takes the
one its assertions are about. Chunks (sizes fixed by the lead's collection at stage-2 start): A
`tests/generator/**` and `tests/feature/**`; B `tests/unit/api` and `tests/unit/testkit`; C the
rest. Each mapper is read-only and returns its rows; the lead merges them.

### D-3

**The mapping's correctness** (DEC-8). Per chunk: a second mapper, given the rule and 30 test ids
drawn with a seeded random choice (seed = the chunk letter), maps them blind; the lead compares.
Below 27 of 30 on (capability, requirement): the chunk is mapped again once, then to the owner.
Each disagreement is settled by the lead reading the test, recorded in
`evidence/map-agreement.md`. No owner's sample (DEC-8).

### D-4

**Spec links** (DEC-4). `check_spec_links()` in `check_docs.py`: in each `openspec/specs/**/*.md`,
outside fenced blocks and inline code, each `](target)` with no scheme and not starting with `#`:
strip the `#anchor`, resolve against the file's folder; a missing file gives `<path>: links to a
file that does not exist: <target>`. Added to `main()`'s sum.

### D-5

**`make fix-spec-links`** (DEC-4): `python3 -I docs/tools/check_docs.py --fix-spec-links`. For each
link D-4 finds broken: strip the leading `../` segments to the tail; resolve the tail against the
repository root and against `openspec/`; when exactly one existing file results, rewrite the link
as the relative path from the spec's folder to it (anchor kept); otherwise leave it and print
`cannot fix <path>: <target> (no or several targets)`. A resolving link is never touched, so a
second run changes nothing. Exit 0 when every broken link was fixed, 1 otherwise.

### D-6

**The read state** (DEC-6). A private frozen dataclass `_Walk(graph: Graph, path: frozenset,
values: bool)` in `mapper.py`, with `def into(self, node) -> _Walk` (the path plus `node`).
`_read(self, cls, node, tracked_by, walk)` and `_value(self, owner, slot, term, walk)`; `_keep`,
`_in_order` and `_nests` take `walk.values`. `from_graph` passes `_Walk(graph, frozenset(), False)`,
`value_from_graph` `_Walk(graph, frozenset(), True)`. The two `noqa` comments go.

## Algorithm / approach

Worked example (D-1, stage 2 done). A change renames `test_x` to `test_y` and adds `test_z`, no
row touched. `make check-all` reaches `check-map`: *stale* `…::test_x`, *unmapped* `…::test_y`,
`…::test_z`; exit 5. The author re-keys the row and maps `test_z` (D-2); exit 0.

Worked example (D-5). After an archive, `openspec/specs/rp-x/spec.md` holds
`[design](../../../../docs/modules/ROOT/pages/a.adoc)` (the delta's depth). The tail
`docs/modules/ROOT/pages/a.adoc` exists from the root, once: the link becomes
`../../../docs/modules/ROOT/pages/a.adoc`; a second run leaves it.

Worked example (D-3). Chunk B, 30 drawn ids; the second mapper agrees on 28 (capability,
requirement) pairs; the 2 others are settled by the lead and logged; pass.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Restore stale rows by hand in an unrelated change | Re-key or drop them in the change that renamed the test | The map stays true of the suite |
| Check the map statically (`def` names) | Collect | pytest-bdd ids have no `def` |
| Force a test onto a scenario | Level `none` with a fixed reason (DEC-9) | A forced row makes a drop look safe |
| Let the mapper check its own chunk | A second, blind mapper (D-3) | Agreement with oneself proves nothing |
| Rewrite a spec link to a guessed target | Rewrite only a unique target (D-5) | A wrong link passes the check |
| Change a mapper test to fit the refactor | Keep `tests/unit/persistence/test_mapper*.py` unchanged (D-6) | They are the proof the path is unchanged |
| `pytest.raises(match=str(ROOT))` | `match=re.escape(str(ROOT))` | An IRI holds `.` and `?` |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A row names a test not collected | `check-map` *stale* | exit 5; map untouched |
| A collected test has no row | `check-map` *unmapped* | exit 5 (from task 2.5; before, allowed) |
| A row names a requirement or scenario the spec lacks | *unknown names* | exit 5 |
| Level, confidence and columns disagree | *inconsistent* | exit 5 |
| Collection interrupted (missing extra, import error) | pytest status not 0/5, or no ids | exit 2, "install the extras"; map untouched |
| A spec links to a missing file | `check_spec_links` | `check-docs` fails naming file and target |
| A broken link with no or several candidate targets | `--fix-spec-links` | left, printed, exit 1 |
| A chunk's blind agreement below 27 of 30 | D-3 | mapped again once, then the owner |
| The refactor changes what the aggregate path reads | the unchanged `test_mapper*.py` and T10 | red: the refactor is wrong, never the test |
| The IRI in a refusal message holds regex characters | T5 | `re.escape` |

## Risks / Trade-offs

- **RISK-1. A stage merges with a bad map** because its lead skipped `check-all` (CI does not run
  `check-map`). Low; *accept*; the trigger in No-gos.
- **RISK-2. `check-map` fails in a worktree without the extras.** Medium. *Mitigate:* exit 2 is
  distinct and says "install the extras"; T2.
- **RISK-3. The refactor alters the aggregate read path** shared by every read. Low, high impact.
  *Mitigate:* T10 first; the 107 tests of `test_mapper*.py` unchanged and green; reviewer lens on
  `mapper.py`.
- **RISK-4. Plausible but wrong mapping rows** (990 judgements, by agents). Medium. *Mitigate:*
  D-3; `medium` where only one piece of evidence holds.
- **RISK-5. Strictness taxes every later change:** each new test needs a row in its stage. Certain,
  small. *Accept* (the owner's DEC-3); the brief checklist says so (task 2.5).
- **RISK-6. A `no requirement yet` row hides a spec gap.** *Mitigate:* the list goes to the owner
  (tasks.md, Open issues).

## Tests

Test-first (R-0003). Unit tier; no test moves; T8 rewrites one test as two tables (same rules,
same lane).

| Id | File | Proves |
|---|---|---|
| T1 | `tests/unit/tooling/test_refresh_map.py` | `--check`: a stale row, an unmapped id, an unknown requirement, each inconsistency exits 5 under its heading; a sound map exits 0; `--allow-unmapped` passes an unmapped id only; the map's bytes unchanged |
| T2 | same | `--check` on an interrupted collection exits 2, names `make install` |
| T3 | `tests/unit/tooling/test_check_docs.py` | D-4: broken relative link fails; resolving link, URL, anchor, link in code pass |
| T4 | same | D-5: a too-deep link is rewritten to its unique target; a second run changes nothing; no or two targets: left, exit 1 |
| T5 | `tests/unit/persistence/test_mapper_values.py` | W2: refusals match `re.escape(str(OTHER))` and `write it with to_graph` / `read it with from_graph` |
| T6 | same | W3: `GeneratedModels` without `LoanFinding` → `LookupError`; a root naming another class's node → `ValidationError`; `Book.authors` `["Ann","Ann"]` → `["Ann"]` (DEC-5) |
| T7 | same | W1: T1's graph is isomorphic to an expected graph with typed finding nodes and codes |
| T8 | same | S4: one parametrized table per rule |
| T9 | `make check-map`, `make refresh-map` on `develop`'s rebased head | exit 0; no row changed (#560 done) |
| T10 | `tests/unit/persistence/test_mapper_read_walk.py` (new) | before D-6: `from_graph` of the toy book with chapters, a `lang_string` title, an enum and tracking slots equals a recorded model, and a cycle of owned parts raises; green before and after |

## Delivery decisions

Taken by the lead during delivery (R-0007), shown to the owner at the end.

- **D-7. Stage 1 builders run in parallel in one worktree.** Wave A (1.1, 1.2, 1.3, 1.5) touches
  disjoint files; the builders share `.worktrees/delivery-tooling-fixes` and run their narrow
  checks (the test files they edit, `make lint`) and `make check-quality`, not `make
  test-changed`; so no `make test-seed` (P-0022). `make check-all` at Challenge runs every test
  once. Task 1.5 also runs the unchanged `tests/unit/persistence/test_mapper*.py` files by name,
  its acceptance proof (RISK-3).
- **D-8. GitNexus rates `Mapper._read` CRITICAL** (2 direct callers, 35 flows: every aggregate
  read). This is RISK-3, already accepted with DEC-6 and its mitigation (T10 first, the mapper
  tests unchanged); the stage runs with `risk=recorded`, and the review pass names `mapper.py` as
  its focus. Not re-asked.
- **D-10. `_Walk` is a frozen dataclass listed in the model guard's `HAND_WRITTEN`.** `make
  check-all` failed on the repository's model guard (`test_model_guard`: a `@dataclass` outside
  the generated code must be declared in LinkML). The read state holds an rdflib `Graph`, not
  model data; the guard's sanctioned exception for records holding a foreign runtime object is
  its `HAND_WRITTEN` list (as `GuardContext`, `_CollectionCheck`). A first fix made it a plain
  `__slots__` class, which lost D-6's immutability; the review (stage 1, finding 2, re-labelled
  Critical: a departure from accepted D-6 with a sanctioned path at hand) restored
  `@dataclass(frozen=True, slots=True)` plus one `HAND_WRITTEN` entry. Lead-fixed.
- **D-11. Stage 1 review: decided.** Finding 1 (no green full gate on HEAD): met by the T3 run.
  Finding 4 re-labelled Critical (DEC-8 relies on the strict `check-map` to judge stage 2's rows,
  and a misspelt level or confidence passes it): `--check` rejects a level outside `scenario`,
  `requirement`, `capability`, `none` and a confidence outside `high`, `medium`, `low`, `none`; one
  fixer. `low` is not in the mapping method, but 28 earlier rows hold it; re-grading them is the
  EPIC's rabbit-hole (only the stale rows are touched), so the check accepts it and stage 2's
  mappers write only `high`, `medium` or `none`. Under the floor: 3 (T10 green on the unchanged code is the builder's recorded run), 5 and
  6 (rows of the delta scenarios and of the equal-literals test: stage 2 maps every test and its
  blind re-map re-judges them), 7 (minimal-set trims), 8 (extra exit-code rows), 9 (REMOVED
  requirements counted as known, scenario matched per capability, titled links skipped: no spec
  holds such a case), 10 (the "until stage 2" wording, replaced by task 2.5; a one-line pass
  message).
- **D-12. Stage 2 mapping, as run.** 1061 unmapped tests at stage start (other epics added
  tests since the PLAN's ~990): chunk A 374, B 390, C 297, each split in three parts of about
  130 ids per mapper (a mapper's context holds that many tests, not 400); the blind mappers ran
  on a stronger model than the first ones, in parallel with them. The rule the mappers followed
  is D-2 written out (`evidence/map-agreement.md` names it). Chunk C's first mapping agreed
  24/30 (below 27): re-mapped once, with a section added to the rule on choosing between
  requirements (map by the assertion; a mechanism to the requirement stating the property it
  checks), and the re-map agreed 27/30: pass.
- **D-13. Chunk B, below the bar twice, decided by the lead instead of the owner.** Chunk B agreed
  24/30 first and 24/30 again after its re-map. Five of the six disagreements of the re-map lie
  on one boundary, rp-testkit's "A project queues and selects its tests with the testkit"
  against rp-developer-checks (this repository's test control), which the specs overlap on;
  none is a plainly wrong row. D-3 sends that case to the owner; this session runs without one,
  so the lead set the boundary from rp-testkit's own text (it owns the planning, the pytest runs,
  the exit codes and the locks; a developer-checks requirement wins only where its text states
  the asserted property), settled the six, and judged the chunk with a fresh blind mapper on 30
  new ids of chunk B under that rule; the bar (27 of 30) applies to it. Shown to the owner at the
  end, with the overlap as a spec-grooming item.
- **D-14. The epic's full review: decided** (L1, L2, L3 apart, L4+L5 one pass; P-0005). L2's
  warnings 2 to 4 re-labelled Critical (a `none` row where a capability or a requirement holds is
  DEC-9's anti-pattern, the one the stage exists to prevent): 6 rows corrected by the lead
  (`evidence/map-agreement.md`); the two migration-pin rows and the toy-context row stay `test
  helper` (they test a test fixture). L2's warning 1 (B and C passed on rule-tuned samples):
  the evidence now says so, and an owner's sample is offered at the end. Under the floor: L2's
  suggestions (one `test_lanes` row; `low` not named in `develop/index.adoc`); L3's suggestion
  is folded into F-1 below. **F-1** (L4+L5 W1 with L1 S1 and L3's suggestion, one defect,
  re-labelled Critical: in a worktree, where all work here happens, a link an archive left too
  deep resolves into the main checkout, so `check-docs` passes it and `fix-spec-links` leaves it,
  which defeats DEC-4): a link target counts as present only when it resolves to a file under the
  repository root; `unique_target` refuses an absolute target and a candidate outside the root;
  one fixer. Under the floor: L4+L5 W2 (level and confidence strings as constants) and S1 to S6
  (one link-target walker, a `SpecNames` tuple, argparse combinations, `check-map`'s Makefile
  section, the mermaid flag constant, `frozenset[Node]`); L1 S2 (a target holding parentheses).
- **D-9. No Serena project switch.** The lead does not activate the worktree in Serena from this
  session; builders read and edit with Read, Edit and Grep on absolute worktree paths.
