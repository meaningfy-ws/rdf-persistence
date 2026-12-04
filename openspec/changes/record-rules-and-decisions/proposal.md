# EPIC: Write down the rules, repair the record

## Appetite

SMALL. One stage, one PR. Records, principles and specs only: `AGENTS.md`, four docs pages, four
spec deltas, the scenario map, the package description and one docstring. No behaviour changes,
no new test, no archived change edited.

## Why

The toolkit critical review (`toolkit-critical-review`, archived 2026-12-04) found the record
unreliable where later EPICs lean on it. The owner decided option B of P6 on 2026-12-03 (generate
contracts, configure behaviour in W3C forms), but it is written nowhere an agent reads, so B10, B5
and B11 would each re-argue it (F-P6-001, high). At least eleven decisions were reversed without
the reversing change naming them, DEC-21 is still stated as in force, and DEC-37's typed queries
are neither built nor dropped (F-P2-004, -005, -007). Decision ids restart in every change, so a
bare "(PD-2)" in code is ambiguous (F-P2-006). The living specs carry a hook the repository does
not ship, a non-toolkit folder, uneven altitude and two unspecified public behaviours (F-P3-002,
-008, -010, -014); the scenario map misses 16 requirements (F-P3-015); archives carry unticked work
(F-P2-009, F-DOC-002). B2 is first in the backlog because B10 depends on the rule being written.

Golden-thread parents: `toolkit-critical-review` backlog row B2 and its findings
(`archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`), the owner's decision of
P6 (`p6-generate-or-configure.md` § Owner's decision). Re-check against develop:
[inputs/recheck.md](inputs/recheck.md).

## Solution outline

After B2, an agent starting any later EPIC finds:

1. **The option B rule as a principle**: `AGENTS.md` principle 2 states what is generated (what a
   compiler or type checker reads) and what is configured (what the server and UI do with a
   model), in W3C forms; `architecture/index.adoc` lists it as decision O-3 beside O-1 and O-2,
   and `architecture/generation.adoc` § The decision points to it.
2. **One table of superseded decisions** on `architecture/index.adoc`, each row
   `<change-id> DEC-n`, what it said, the change that superseded it, and what holds now; the
   superseded statements on the study's decisions page are marked in place.
3. **Living specs that state only toolkit behaviour at one altitude**: `soa-review` archived, the
   hook requirement removed, one low-altitude requirement folded into its parent, and two public
   behaviours declared.
4. **Three record conventions as rules** (citation, naming a reversal, tick or strike before
   archive), and a ledger that says what really happened to the unticked archived tasks and dead
   links.
5. **Every living requirement in the scenario map** that a test proves; the rest named as todos.

## Key decisions

- **DEC-1**: Option B is written as `AGENTS.md` principle 2 (extended, not a new principle), as
  O-3 in `architecture/index.adoc` § Decisions taken, and referenced from
  `architecture/generation.adoc` § The decision (O-1). It names today's split honestly: routes,
  roles, workflows and validation are already configured; roles and workflows are not yet in a W3C
  form (B5, B10 bring them). Reason: the owner decided it; the principles are where agents look
  first. Rejected: a rulebook rule (it is architecture, not an agent habit); a new page (B15
  restructures the docs).
- **DEC-2**: Reversals are recorded once, in a "Superseded decisions" table on
  `architecture/index.adoc`, citing `<change-id> DEC-n` both ways; the pages that restate a
  superseded decision (the study's `decisions.adoc`) get an in-place "superseded by" note.
  Reason: one place, next to the decisions in force. Rejected: editing archived proposals (DEC-10);
  a separate decisions page.
- **DEC-3**: A malformed prefix-declaration body answers 422; recorded as superseding
  `tenant-prefix-registry`'s 400 (owner, 2026-12-04, Q-04). No code or spec change: the living
  spec already says 422.
- **DEC-4**: DEC-37's typed query fields are dropped, recorded in the superseded table and on the
  study's decisions page; the "no hand-written domain classes" half stays in force (owner,
  2026-12-04, Q-05).
- **DEC-5**: No new requirement status; a requirement met by a document or a manual step keeps
  `declared, unbuilt` with a note (owner, 2026-12-04, Q-06). Nothing maintained changes: the
  catalogue is archived; this decision is the record.
- **DEC-6**: `soa-review` is archived: its three requirements are removed by a spec delta, its row
  leaves `requirements/capabilities.adoc`, the study pages stay (owner, 2026-12-04, Q-07).
- **DEC-7**: The scenario map will be generated from a per-test marker, built in its own later
  EPIC ("Scenario map from test markers", MEDIUM, after B3); B2 records the decision and adds the
  missing rows by hand (owner, 2026-12-04, Q-16).
- **DEC-8**: New and edited decision citations read `<change-id> DEC-n`; existing bare citations
  are not swept; B2 fixes the one known wrong cite, `session.py:1794` (owner, 2026-12-04,
  Q-B2-1).
- **DEC-9**: The three record conventions become rulebook rules, in the owner's words of
  2026-12-04 (Q-B2-2, "as written": cite decisions as `<change-id> DEC-n`; a change names what it
  reverses; tick or strike every box before archive). The lead writes them through `rules.py` in
  the delivery PR, never a builder; `develop/agents.adoc` cites them.
- **DEC-10**: Archived changes are never edited. A ledger in this change
  (`inputs/archive-ledger.md`) lists each unticked or wrongly ticked task and each dead link of
  F-P2-009 and F-DOC-002 with what actually happened (owner, 2026-12-04, Q-B2-3).
- **DEC-11**: The requirement "Agents' shell commands do not poll" leaves `rp-developer-checks`:
  it specifies `meaningfy-core`'s `no-poll-loops` hook, which this repository does not ship and
  `AGENTS.md` already names (F-P3-002). Rejected: rewording it to name the plugin (a spec of
  another repository's code, untestable here).
- **DEC-12**: Altitude: one paragraph in `openspec/specs/README.md` (a requirement states one
  behaviour a caller sees; a detail of it is a scenario), and the one named requirement with a
  clear parent folded in ("The tenant root is recognised whatever the IRI's type" becomes a
  scenario of "One named graph per aggregate, at a derived IRI"). No sweep (F-P3-008).
- **DEC-13**: Two requirements are added to `rp-service-api`: the tenant listing and the JSON-LD
  context URL built from the configured service base. The six internal guarantees F-P3-010 lists
  stay with their tests.
- **DEC-14**: Spec capabilities are the key: `requirements/capabilities.adoc` gains one column
  naming the package themes each capability is specified for (`collaboration`, `persistence`, …),
  so module names read as aliases (F-P3-009, F-P1A-029). Moving code to match is B4's.
- **DEC-15**: `pyproject.toml` `description` names the three parts: library, generator, service
  kit (F-P1B-021).
- **DEC-16**: Closed by record, no work: F-P2-014 (the review's catalogue already holds the 28
  `historical only` rows), F-P3-001 and F-P0-016 (`info`, context). Requirements left without a
  test after the map rows are added become todos for B3, not new tests here.

## Rabbit-holes

- Rewriting every bare citation, or every archived box, "while we are there" (DEC-8, DEC-10).
- Grooming all 59 `rp-service-api` requirements for altitude (DEC-12 does one).
- Designing the marker-generated map here (DEC-7).
- Wording the option B principle as a design: it states the rule and today's state, and leaves
  the SHACL UI, policy file and derived workflows to B5, B10 and B11.

## No-gos

- No code behaviour change; the only code edit is one docstring (DEC-8).
- No edit to any archived change (DEC-10).
- No new test, marker or gate; no change to `make check-map` or `refresh-map`.
- No layer-direction text: `module-size-and-layers` owns it (F-P2-011, F-P3-006).
- No docs restructure or page move: B15's.
- No rule written to `docs/rules/` without the owner's words and the rulebook (DEC-9).

---

## What Changes

- `AGENTS.md` principle 2: the option B rule (DEC-1).
- `docs/modules/ROOT/pages/architecture/index.adoc`: O-3 and the "Superseded decisions" table
  (DEC-1 to DEC-4).
- `docs/modules/ROOT/pages/architecture/generation.adoc`: a pointer from O-1 to O-3 (DEC-1).
- `docs/modules/ROOT/pages/background/soa/decisions.adoc`: DEC-21 and DEC-37 marked superseded or
  dropped in place (DEC-2, DEC-4).
- `docs/modules/ROOT/pages/requirements/capabilities.adoc`: `soa-review` row out, package-theme
  column in (DEC-6, DEC-14).
- `docs/modules/ROOT/pages/develop/agents.adoc`: cites the three record rules (DEC-9).
- `docs/rules/`: three new rules through the rulebook (DEC-9).
- `openspec/specs/README.md`: the altitude paragraph (DEC-12); `openspec/config.yaml`
  `context:` "Decisions so far" points to the decisions and the superseded table.
- Spec deltas: `soa-review` (3 REMOVED), `rp-developer-checks` (1 REMOVED), `rp-aggregate-store`
  (1 MODIFIED, 1 REMOVED), `rp-service-api` (2 ADDED).
- `tests/audit/scenario-map.csv`: rows for the requirements a test proves (DEC-16).
- `pyproject.toml` description (DEC-15); `persistence/services/session.py:1794` docstring (DEC-8).
- `inputs/archive-ledger.md` in this change (DEC-10).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-aggregate-store`: the tenant-root IRI rule becomes a scenario of "One named graph per
  aggregate, at a derived IRI".
- `rp-service-api`: the tenant listing and the context URL are specified.
- `rp-developer-checks`: the polling-hook requirement is removed.
- `soa-review`: all three requirements removed (the capability is archived).

## Impact

No API, behaviour or dependency change. MWBv2 cost: none (records and specs; typed query fields are
dropped, not built, DEC-4). Later EPICs cite O-3 (B5, B10, B11, B17) and the record rules (all).

## As delivered (P-0004, 2026-12-04)

Delivered as shaped, in two PRs instead of one (`design.md` D-8): the stage PR carries every
What Changes item except the archive; the archive PR merges the deltas, deletes `soa-review` and
adds the map rows of the two ADDED requirements, which the strict map refuses before the archive.
The superseded table holds 16 rows: one beyond the seeds (`soa-python-rdf-orm` DEC-35), and
`agent-test-control` DEC-6 left out as not a reversal. The three rules are P-0055 to P-0057.
Requirements still without a test are B3 todos in `tasks.md` § Open issues.
