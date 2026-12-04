# Q&A record of record-rules-and-decisions (secondary; never deleted or groomed)

The planner ran as a subagent on 2026-12-04 and could not ask the owner; the lead carried the
questions. Each question gives a little context, the options, and one recommendation with its
reason (R-0014). Q-04 to Q-07 and Q-16 come from the review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md` § Open
questions); Q-B2-1 to Q-B2-3 are new, met while shaping.

## Owner's answers (2026-12-04, through the lead): all eight as recommended

| Q | Answer | Becomes |
|---|---|---|
| Q-04 | (a) keep 422 and record it | DEC-3 |
| Q-05 | (a) record the drop | DEC-4 |
| Q-06 | (a) keep `declared, unbuilt` with a note | DEC-5 |
| Q-07 | (c) archive `soa-review`; the study pages stay | DEC-6 |
| Q-16 | (a) its own later EPIC after B3; B2 records the decision and adds the missing rows by hand | DEC-7 |
| Q-B2-1 | (a) the rule for new and edited citations only; fix the one wrong cite | DEC-8 |
| Q-B2-2 | (a) rulebook rules, "as written": cite decisions as `<change-id> DEC-n`; a change names what it reverses; tick or strike every box before archive. The lead writes them through `rules.py` in the delivery PR, not a builder | DEC-9 |
| Q-B2-3 | (a) never edit archives; keep a ledger in this change | DEC-10 |

The other options are rejected. The owner's "as written" on Q-B2-2 is the approval of the three
rules' wording (design.md D-3): it stands in for the rule card, so the lead writes them through
`rules.py` with no `rule-learner` draft; the delivery PR still shows them. The questions as asked
follow.

## Round 1 (shaping, 2026-12-04): answered

### Q-04. A malformed prefix-declaration body: 422 or 400?

Context: the change that built the prefix registry decided 400 for a body that does not parse, then
delivered 422 like every other route and asked you to validate it; the living spec already says 422.

- (a) keep 422 and record that it supersedes the 400 of `tenant-prefix-registry`. **Recommended:**
  422 is the toolkit's code everywhere for a well-formed request with a bad body, and only the
  record is missing (no code or spec change).
- (b) change to 400: code, spec and tests change, and the prefix routes differ from all others.

### Q-05. Typed query fields (`Person_.name` over one runtime `Field`): drop or plan?

Context: the first architecture decision (DEC-37 of `soa-python-rdf-orm`) promised a generated
typed companion per class for queries; it was never built and nothing records dropping it.

- (a) record the drop. **Recommended:** none of the confirmed stories S1 to S8 needs typed queries,
  and the decided direction (generate contracts, configure behaviour) does not call for it.
- (b) keep it as a target feature and plan an EPIC for it (MWBv2 cost medium: it changes how MWBv2
  writes queries).

### Q-06. How is a requirement met by a document or a manual step shown?

Context: the review's catalogue reads `declared, unbuilt` for two requirements that need no code
(the study page, the manual release step), because its status list has nothing else.

- (a) keep `declared, unbuilt`, with a note naming the document or step. **Recommended:** the
  catalogue is archived history, so a new status would change nothing that is maintained.
- (b) add a status such as `declared, by process` for future reviews.

### Q-07. Keep, rename or archive the `soa-review` spec?

Context: `openspec/specs/` holds 25 toolkit capabilities (`rp-*`) and one `soa-review` folder whose
three requirements describe the background study pages, not the toolkit; the pages meet them.

- (a) keep as is.
- (b) rename it `rp-...` (it is still not a toolkit capability).
- (c) archive it: remove its three requirements by a spec delta; the study pages stay (B15 moves
  them to the Archive section). **Recommended:** the living specs then name only toolkit
  capabilities, and nothing that is maintained depends on it.

### Q-16. Generate the scenario map from a marker on each test?

Context: `tests/audit/scenario-map.csv` maps 7,062 tests to spec scenarios by hand; 63 % of its rows
stop at the requirement. A marker on each test (`@pytest.mark.spec(...)`) would make the map
generated and exact. Doing it touches about 7,000 tests, a generator and the `check-map` gate:
far beyond a SMALL EPIC.

- (a) yes, and build it in its own later EPIC (proposed name "Scenario map from test markers",
  MEDIUM, after B3 so it marks the tests B3 keeps); B2 records the decision and adds by hand the
  rows still missing. **Recommended:** the direction is decided now at no cost, and the work is
  sized and ordered on its own (R-0022).
- (b) yes, inside B2: B2 grows from SMALL to MEDIUM and waits for B3.
- (c) no: keep the hand map and `make refresh-map`.

### Q-B2-1. Rewrite the existing bare decision citations in code?

Context: decision ids restart in every change, so a bare "(PD-2)" is ambiguous; the code holds
1,127 such citations, 84 of them with the change id in front. The review asks for
`<change-id> DEC-n` from now on.

- (a) the rule applies to new and edited citations only; B2 fixes the one known wrong cite
  (`session.py:1794`, "PD-2, PD-3" meaning `atomic-commit`'s). **Recommended:** most bare cites
  sit in a module whose docstring names its change, so they are readable in place; a sweep of
  1,000 lines of docstrings is churn with no reader asking for it.
- (b) sweep every bare citation in code and docs now (MEDIUM work, every module touched).

### Q-B2-2. Where do the three record conventions live?

Context: B2 brings three conventions for agents: cite a decision as `<change-id> DEC-n`; a change
that reverses a decision names it and marks it superseded; a change is archived only when every
task box is ticked or struck with a reason. This repository keeps agents' rules in `docs/rules/`,
changed only through the rulebook, and the rulebook drafts a rule only from your own words.

- (a) three rulebook rules, drafted by `rule-learner` from your answer to this question (your
  words are the source), approved on the rule card and merged by PR; `develop/agents.adoc` cites
  them. **Recommended:** it is the repository's one place for agents' rules, and it keeps the
  thin `openspec/config.yaml` rules thin.
- (b) add them to `openspec/config.yaml` `rules:` (its comment says "only the 3 hard rules").
- (c) write them only on `develop/agents.adoc`, as practice, not as rules.

If (a): please state the three in your own words (one line each is enough), or say "as written
above".

### Q-B2-3. May B2 edit archived changes?

Context: archived changes are the history of what was decided and done. Thirty archived
`tasks.md` hold 86 unticked boxes (some for merged work), one ticks a task it says was not done,
and four archived files link docs targets that no longer exist.

- (a) never edit an archive: B2 writes one ledger in its own change that lists each finding with
  what actually happened (done in which PR, moved where, dropped), and the tick-or-strike rule of
  Q-B2-2 stops new cases. **Recommended:** history stays as it was written, the ledger is found
  beside the review in the archive, and no reader of an old change is misled about whether it is
  edited.
- (b) fix the boxes and links in place, each with a note "corrected on <date> by
  record-rules-and-decisions".

## Already settled (no owner question)

- F-P6-001: option B is decided (`p6-generate-or-configure.md` § Owner's decision, 2026-12-03);
  B2 only writes it down.
- The review's "todos that need no decision": DEC-21 superseded, decision citation, reversals
  named, spec capabilities as the key with P1 names as aliases.
