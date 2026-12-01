# Clarity gate of tenant-prefix-registry

PLAN = `design.md` + `tasks.md`, with the spec deltas and `features/prefix_registry.feature`.
Attack: [`attack.md`](attack.md) (A1 to A14), folded in before the self-check. The real gate is run
by a fresh reviewer, given the files and not this score.

- run 0 (planner self-check), 2026-12-01, 8.9/10
  Rubric: actionability 9.0, specificity 9.0, consistency 9.0, structure 9.0, disambiguation 8.5,
  reference clarity 9.0.
  Checklist: 13 items met, with two soft points. Minimums for MEDIUM met: 5 anti-pattern rows, 10
  error rows, 3 worked examples; `design.md` 10 976 bytes of 12 288.
  Soft points left for the reviewer: (1) every decision is provisional until the owner answers
  task 0.0, so a changed DEC-1, DEC-3 or DEC-4 re-plans a stage; (2) D-3's decoding of a stored
  declaration names `mapper.from_graph` but not the graph IRI argument (the builder copies
  `discussion.decode_typed`, `discussion.py:67`).
  Fixed during the self-check: tasks 1.6, 1.7, 2.5 lacked a `design.md` anchor (item 12).

- run 1, 2026-12-01, 8.75/10, fail
  Independent reviewer, given the files, not run 0. Read on `b57109fbb`; `openspec validate
  tenant-prefix-registry --strict` valid; `design.md` 10 976 bytes of 12 288; task gate
  `make lint check-quality` (P-0049) as in `AGENTS.md`; 1.1 and 2.1 (manifest inputs) are the
  lead's, alone, `make generate` in the stage's worktree.
  Rubric: actionability 9.0, specificity 8.5, consistency 8.0, structure 9.5, disambiguation 8.5,
  reference clarity 9.0.
  Verified: the tenant-scoped key across concurrent creates and renames (`unique_keys.py`
  guard in the commit, `test_unique_keys.py:77`); kit sessions carry `aggregate_keys`
  (`tenancy.py:189`), `fake_session` defaults to none (`fakes.py:541`); the generic DELETE needs
  `delete` (`router.py:949`); `require_principal` (`kit.py:509`); `Gate.authorised` from a route
  (`router.py:628`); `served_roots` drops toolkit-written roots; generated pattern validators use
  `fullmatch` through `tojson` (`templates/pydantic/validator.py.jinja`).
  Gaps:
  - A. `design.md` D-2, D-4; `tasks.md` 2.1, 2.2: `problems.py:68` builds `KINDS` from every
    `ProblemSlug` through `_ROWS`, so 2.1's new slugs without `_ROWS` rows make `problems.py`
    raise `KeyError` on import until 2.2; and slug values are underscored (`value.replace("_",
    "-")`). Fix: D-2 names `invalid_prefix_declaration`, `prefix_taken`; D-4 adds the two `_ROWS`
    rows and kind constants; 2.1 adds the rows in its own commit.
  - B. `design.md` D-4: `install_problem_handlers.mapped_error` (`problems.py:308-334`) answers
    every mapped error with `problem_for` except `InUse`, so the 422/409 stays a plain `Problem`
    without `problem_field`; `problem_for` drops a 409's detail (`_EXPLAINED`, `problems.py:147`)
    while plan-detail §2 defines one. Fix: D-4 names the `mapped_error` branch to
    `prefix_problem` and says whether the 409 carries its detail.
  - C. `design.md` D-1, D-2: where the patterns sit is not said. On the global slots,
    `PrefixDeclarationBody` ("no pattern") needs other slots of the same names in another served
    schema, the clash Q-9 avoids. Fix: patterns in `PrefixDeclaration`'s `slot_usage`;
    `rp_api_entrypoints.yaml` imports `rp_prefixes` and reuses its slots.
  - D. `proposal.md` DEC-3, `inputs/qa.md` Q-5 say `field`; D-2 and the spec say `problem_field`,
    while `Problem`'s slots carry JSON aliases (`problem_type` → `type`,
    `rp_api_entrypoints.yaml:311-315`). Fix: state the JSON key once (alias or not) and align
    DEC-3.
  - E. `design.md` D-2, D-5: `PrefixEntry.id` is the IRI, the routes take the object id, and only
    the POST's `Location` gives the path; a client reading the list cannot address an entry.
    Fix: add the object id to `PrefixEntry`, or state the rule a client follows.
  - F. `design.md` RISK-1, `tasks.md` 0.1: `module-size-and-layers` D-11 also renames
    `rp_access_services.yaml` → `rp_access_callers.yaml`, moves `VerifiedCaller`/`CallerAccess`
    to `access.adapters.generated.callers` and edits `rp_api_entrypoints.yaml:24`, which 2.1
    edits. Fix: add the renames and moves to RISK-1 and to 0.1's check.
  - G. `proposal.md` Impact, `design.md` D-7: the five new served classes become names a
    consumer schema may not declare (`_clashes`, `typescript.py:250-264`), and a served schema
    importing `rp_prefixes` makes it a shared module (`_shared`, `typescript.py:337`), so
    `rp_prefixes.ts` likely reaches every consumer, not only importers. Fix: say both in Impact
    and D-7; check the first consumer's class names.
  - H. `tasks.md` 1.1, `design.md` D-1: the accept list omits the two schema locks
    (`rdf_persistence/model/migrations/schema.lock.json`,
    `tests/fixtures/library/migrations/schema.lock.json`); D-1 cites "an added optional slot",
    the rule is "class added" SAFE (`lock.py:266`). Fix: add the locks; cite the rule.
  - I. `design.md` D-3, `inputs/plan-detail.md` §4: `PrefixDeclarations(session, iris, mapper)`
    vs `(session, *, iris, mapper, view)`; §4 says `Collaboration` holds `mapper`, but `__init__`
    does not store it (`collaboration.py:57-62`). Fix: one signature in D-3; 1.4 stores
    `self._mapper`.
  - J. `tasks.md` 2.4 has no `design.md#d-5` anchor; plan-detail §1 gives XSD as a reason for
    BMP-only while the namespace pattern's `\x00-\x20` is not XSD either and the toolkit's shapes
    already use Python syntax (`(?!`, `access/domain/generated/shapes.ttl:415`). Fix: add the
    anchor; give ECMAScript as the reason.
  Accepted gaps: none (owner decides).

- run 2, 2026-12-01, 8.75/10, fail
  Independent reviewer, given the files; scored before reading runs 0 and 1. Read on
  `b57109fbb`; `openspec validate tenant-prefix-registry --strict` valid; `design.md` 12 270
  bytes of 12 288; task gate `make lint check-quality` (P-0049) as in `AGENTS.md`.
  Rubric: actionability 9.0, specificity 8.5, consistency 8.0, structure 9.5, disambiguation 8.5,
  reference clarity 9.0.
  Verified: `Session.add_graph` commits in its own transaction, so `KeyConflict` (keys named, the
  guard in the commit, the loser diagnosed after the refusal) reaches `declare` (`session.py:1157`,
  `:1749`, `unique_keys.py:195-208`); kit sessions carry `aggregate_keys` (`tenancy.py:189`);
  `KINDS` builds every `ProblemSlug` at import (`problems.py:68-88`); `kind_of` walks the MRO, so
  the order of `ERROR_KINDS` rows does not matter (`:158-164`); `mapped_error` (`:308-334`); 422
  is in `_EXPLAINED`, 409 not (`:147-156`); generic DELETE needs `delete` (`router.py:949`);
  `require_principal` (`kit.py:509-529`); `_clashes` reserves served classes and enums
  (`typescript.py:250-264`); `Collaboration.__init__` does not store `mapper` (`:57-62`);
  `RpModel` forbids extra keys (`core/domain/base.py:30`); generated pattern validators use
  `fullmatch`. Run 1's gaps A to J are fixed.
  Gaps:
  - A. `tasks.md` 1.2, 2.2, "Tests moved or rewritten": `tests/unit/api/test_problems.py:26-30`
    collects every class of `exceptions.py` and `:116-117` requires a `ROWS` row for each, so 1.2
    breaks `make check-all` at 1.8; in stage 2, `:125` validates each answer as a plain `Problem`,
    whose `extra="forbid"` refuses the `field` key of a `PrefixProblem`. Fix: 1.2 adds the two
    `ROWS`/`TITLES` rows (stage 1: `invalid-body` 400, `key-conflict` 409); 2.2 updates them to the
    new slugs and validates `PrefixProblem`; list the file under "Tests moved or rewritten".
  - B. `tasks.md` 1.3, 2.3: `tests/unit/layout_table.py:487-500` fails "has no row in LAYOUT" for
    every new hand-written module in a theme layer (`collaboration/services/prefixes.py`,
    `api/entrypoints/prefix_routes.py`; `test_theme_layout.py:36`). Fix: 1.3 and 2.3 add the
    module to the `_rows(...)` of their theme and layer (`layout_table.py:134-160`).
  - C. `design.md` E4, `specs/rp-service-api/spec.md` ("not JSON ... SHALL answer 400"):
    `read_model` (`router.py:214-223`) answers a non-JSON media type with `UnsupportedMediaType`
    (415) and only malformed JSON or a missing or extra key with 400. Fix: E4 and the spec say 415
    for a media type other than JSON, 400 for a body that does not parse or fit.
  - D. `design.md` D-5: `matched_version(if_match, current)` needs a `current()` read for `*` or
    a tag list (`negotiation.py:200-219`); D-5 does not name it. Fix: `current` reads
    `session.heads([iri])` after the resolve, `NotFound` when absent.
  - E. `design.md` D-3 `entries()`: `graphs_with` then `heads` are two reads; a write between
    them can pair a graph with a newer version, so a client's `If-Match` overwrites content it
    never saw; a removal leaves a graph without a head. Fix: read the versions in the same
    transaction as the graphs, or read `heads` first (a listed version then is never newer than
    its content: a stale `If-Match` answers 409); join by IRI; drop a graph without a head.
  Accepted gaps: none (owner decides).
  Gaps A–E folded in by the planner, 2026-12-01; accepted by the lead pending the owner (8.75, one-line gaps).
