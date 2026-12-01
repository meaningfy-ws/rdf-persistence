# Q&A record of spec-grooming-guarded-behaviour (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question holds the options, the
answer the planner recommends and its evidence (R-0014); every answer is a `DEC-` of
`proposal.md` or a `RISK-` of `design.md`, and the PLAN defaults to the recommendation. Facts read
on `develop` at `6561fd18a`, 2026-12-01.

## Round 1 (2026-12-01), for the owner

**Q-1 What may a row's outcome be?** (#635: "write the requirement … or decide that the behaviour
is an implementation detail and say so in the row's evidence")
- a. A requirement (scenario level when a scenario names the case), or an implementation detail
  kept at level `capability` with evidence starting `implementation detail:`.
- b. Implementation details at level `none`, evidence `design decision <id>`.
- c. Every row gets a requirement.
**Recommended: a.** `refresh_map.py` refuses a `none` row that names a capability, and these
behaviours do belong to one; c would put cache forms and memos into the truth. → DEC-1.
Owner's answer (2026-12-01): as recommended, a.

**Q-2 Are these five behaviours implementation details?** (rows 7, 11, 13, 22, 23 of
`design.md#rows`)
- a. Yes, all five: the served TypeScript schemas built once (a memo), the cache entry kept as
  pickled bytes (a cost choice), the private `hbreader` attribute (a dependency canary),
  `AggregateHead` requiring `head_version` (an internal model), `caller_access` copying the record
  (a projection whose effect `rp-access` states).
- b. Only the first three; `AggregateHead` and `caller_access` get requirements.
**Recommended: a.** No caller sees any of them; `AggregateHead` is a services model generated from
LinkML (`rp_persistence_services.yaml`), `caller_access` feeds the access check
`rp-access` already specifies. → DEC-2.
Owner's answer (2026-12-01): as recommended, a.

**Q-3 How should a string slot read an IRI?** (row 4,
`test_an_iri_among_the_objects_of_a_string_slot_does_not_break_the_order`)
Today the mapper reads the IRI `urn:x` among a string slot's objects as the text `"urn:x"`
(`mapper.py` `_value`, the last `return str(term)`), while a language-tagged literal in the same
slot is refused as stored data that cannot be decoded (`rp-service-api` "A language tag is never
dropped"). The test's purpose is the order; it also pins the text reading.
- a. Refuse it as undecodable stored data, naming the class and the slot, as a tagged literal is
  (a code change: a follow-up issue).
- b. State the text reading as a rule.
- c. Decide later; here the row maps at requirement level and no text says how an IRI reads.
**Recommended: c now, a as the direction.** a matches the strictness the language-tag work chose
(PD-14: the stored term must fit the slot's range); b would bless what may be a defect. → DEC-6.
Owner's answer (2026-12-01): as recommended, c now (no requirement), a as the direction of a
follow-up issue the lead opens (`tasks.md` 0.2).

**Q-4 Which capability owns the test queue, the seed and the planner?** (#635 part 2, D-13)
- a. Split by subject: `rp-testkit` states what the testkit's modules do for any project;
  `rp-developer-checks` states how this repository's Makefile and classifier use them. Whole
  requirements move (worded as Q-8 decides); mixed ones are removed and re-added in parts.
- b. Keep D-13 as a mapping tie-break only; move no text.
- c. Move all of test control, the Makefile's targets included, into `rp-testkit`.
**Recommended: a.** A consumer runs `rdf_persistence.testkit.run_queue` from its Makefile and
enables `rdf_persistence.testkit.memory_plugin` in its conftest (the consumer repository's
`Makefile` lines 113-116, `tests/conftest.py`), and `user-manual/test.adoc#test-control` teaches
them to consumers, yet the queue's slot policy is stated only in `rp-developer-checks`. b leaves
the overlap (#635 done-when unmet); c puts this repository's paths into a consumer's truth. The
rows already split by folder: 82 rows of `tests/unit/testkit/` map to `rp-developer-checks`
today. → DEC-4, DEC-5.
Owner's answer (2026-12-01): as recommended, a.

**Q-5 What appetite?**
- a. MEDIUM, two stages (the 26 rows; the boundary), one PR each.
- b. SMALL: the 26 rows only; the boundary goes to a new issue.
**Recommended: a.** #635 asks for both and its done-when includes the overlap; stage 2 is specs and
rows only, about 99 rows moved by one rule (D-3). b is the fallback if the owner holds to SMALL.
→ Appetite.
Owner's answer (2026-12-01): as recommended, a.

**Q-6 Where does the `rp_loaded_graph` value check go?** (row 8)
- a. A new requirement, "An annotation the toolkit reads takes only its allowed values".
- b. "Generation fails on missing IRIs, labels or definitions", where its sibling hard-check rows
  map today.
**Recommended: a.** b's text says nothing of annotation values; the siblings are candidates to
follow (Q-7). → DEC-3.
Owner's answer (2026-12-01): as recommended, a.

**Q-7 Re-map the other rows the new requirements could hold?** (`proposal.md#candidates`, Rabbit-holes)
- a. No; list them for the owner's next sample.
- b. Yes, in stage 1.
**Recommended: a.** The same choice as `tooling-and-changelog-hygiene` DEC-4: the owner's sample
decides whether more re-mapping is due; b grows the change past its issue. → DEC-7.
Owner's answer (2026-12-01): as recommended, a.

## Round 2 (2026-12-01, after the lead's gate run 1), for the owner

**Q-8 How are the moved test-control sentences worded in `rp-testkit`?** (gate run 1, gaps A, B)
The first PLAN claimed "unchanged" moves, but the deltas reword them: about 20 sentences and 15
scenario bodies name the module (the seed, the planner, a run with `-n @workers`) where the old
text named this repository's targets (`make test-seed`, `make test-changed`, `make test-fast`).
- a. Reworded and generalised to the module; every change listed in `inputs/moves.md#moves`; the
  checker compares against that table.
- b. Verbatim, make-target wording kept in `rp-testkit`; `rp-developer-checks` keeps nothing
  of them.
**Recommended: a.** A consumer runs the queue from its own Makefile targets
(`PYTEST = … run_queue -- pytest`); text naming this repository's targets is not the module's
contract. The table keeps the move auditable sentence by sentence. → DEC-8.
Owner's answer (2026-12-01): as recommended, a.

### General risk questions (R-0002)

**R-a What outside this work could change under it?**
- a. Another open change edits `scenario-map.csv` or the same requirements (five planning
  worktrees are open today).
- b. The OpenSpec validator changes its rules for MODIFIED blocks.
- c. A consumer starts using the planner and the seed (it uses only the queue and the memory
  plugin today).
**Recommended: watch a** (likely; rebase before each PR, RISK-4); b and c are accepted, c only
strengthens DEC-4.
Owner's answer (2026-12-01): as recommended, watch a; b and c accepted.

**R-b Who is hurt, and how badly, if it goes wrong?**
- a. A spec reader loses a rule a move dropped (medium; RISK-1).
- b. Every PR is blocked by a `check-map` that fails after the archive (low, found at once; RISK-2).
- c. A consumer reads a wrong rule in `rp-testkit` (medium; RISK-3).
**Recommended: guard a and c** with the checker's comparisons (tasks 1.4, 2.6); b is caught by
task 2.4.
Owner's answer (2026-12-01): as recommended, guard a and c; b caught by task 2.4.

**R-c What do we accept?**
- a. The `@manual` memory scenarios naming this repository's files in `rp-testkit` (RISK-5).
- b. Nothing; reword them.
**Recommended: a.** Rewording them past DEC-8's generalisation risks losing detail; their titles
now name the archived change whose task measured them.
Owner's answer (2026-12-01): as recommended, a.

### What the EPIC must prove (test-scenario interview)

- a. `openspec validate --strict` passes with every delta, and the archive applies them.
- b. `make check-map` exits 0 before and after the archive.
- c. Each of the 26 rows names a requirement or carries `implementation detail:` and its reason.
- d. No SHALL sentence of a moved or split requirement is lost or kept twice.
- e. Each new scenario matches its test's assertions; no test changes.
**Recommended: all five**, checked by tasks 1.1, 1.3, 1.4, 2.2 to 2.4 and 2.6.
Owner's answer (2026-12-01): as recommended, all five.
