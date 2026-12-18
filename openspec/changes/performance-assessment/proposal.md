<!-- Parents: openspec/specs/rp-aggregate-store (the write and the commit), rp-catalogue (the stream),
     rp-service-api (listings, referrers, the delete), rp-events (the relay and the stream).
     Seeds: inputs/seed.md. Code read: inputs/code-facts.md. -->

# EPIC: A performance assessment under load, then the fixes it ranks first

> Shaped 2026-12-18 by the shaping lead from the seed (the owner's order of 2026-12-09: "clean,
> maintainable code first, then a performance assessment, then optimisations") and issues #1052,
> #971, #963, #252 and #125. The owner is away and delegated the decisions: every DEC is the lead's
> choice, open to the owner's overrule at the PLAN's sign-off (see Open questions). Not planned: the
> PLAN is derived in its own session.

**Golden-thread parent:** `rp-aggregate-store`, `rp-catalogue`, `rp-service-api` and `rp-events`
(the capabilities whose code the five issues name; none changes its contract unless stage 2 takes
#963, see DEC-6).

**Starts after:** split-the-themes

## Appetite

**MEDIUM** (2 stages). One new capability of the repository, a measured load profile with a ranked
list of costs, and a bounded set of fixes drawn from it. Neighbours are touched lightly: the perf
lane gains the profile's runs, and each fix edits the module its finding names. Not SMALL: five
issues over four areas (write path, catalogue read, listings and referrers, events), and no figure
yet says which cost is real. Not LARGE: no boundary moves and nothing migrates. The appetite is
fixed: stage 2 takes at most three findings (DEC-5), so a long list of findings cannot grow it.

## Why

The owner's order puts a performance assessment after the clean-code work and before any
optimisation. No open change owns it. Five issues each hold one suspected cost, and none has a
measurement that settles it.

- **A write that does not scale (#1052).** One `POST` of 1,000 chapters takes 110 to 131 s against
  about 1.3 s at 100 (archived `robustness-at-run-time`, `evidence/measurements.md`: median 117.3 s
  against 1.39 s). SHACL is under 1 % of it. The figure was taken on the fake store, whose own
  parsing may be the cause. Nobody has measured Fuseki.
- **A budget that fails (#971).** The stream of 1,226 summaries has a median of 1,346 ms and 1,224 ms
  in two runs against a budget of 1,045 ms (`STREAM_MEDIAN_MS` in
  `tests/perf/store/test_catalogue_budgets.py`). Both runs were on a loaded machine; nobody has run
  it alone on an idle one.
- **An unbounded query (#963).** A listing with `held_by` or `not_held_by` puts every member of the
  collection into its query, on every page, with no cap. Measured only at 1,000 members: 0.076 s
  held, 0.137 s excluded, per page of 50 (issue #963).
- **Costs that wait for a profile (#252, #125).** The referrer guard's three costs and the event
  stream's load items h1 to h5 were left under the review floor with one trigger: "a profile under
  load" and "a real load". This EPIC is that profile.

## Solution outline

- **Stage 1: the assessment** (no fix). Define one load profile (DEC-1) and run it against Fuseki
  (DEC-2). Time the five suspects at the profile's sizes: the write path from 1 to 1,000
  chapters (#1052); the 1,226 stream on an idle machine, with a bisect if it is still over (#971);
  the held and excluded listing at 1,000, 10,000 and 100,000 members (#963); a delete, a refused
  cascade and a referrers page (#252); a relay round with a growing pending backlog, a resume of a
  full resume window, and the open streams (#125, h1 to h3; h4 and h5 are read in code, DEC-7).
  Keep the figures and the method in `evidence/profile.md` of this change. End with one ranked list
  of findings (DEC-4), each a row: the suspect, the size where it hurts, the figure, how it grows,
  the likely cause. The owner picks from the list (DEC-5). Stage 1 changes no production code.
  Its tests are the perf-lane runs it adds, kept only where a budget is worth guarding.
- **Stage 2: the fixes the owner picks.** At most three findings from the ranked list (DEC-5), each
  one fix with its own test, in the module the finding names. Each fix is re-measured with the
  same load on the same store and the before and after figures go to `evidence/profile.md`. Every
  other finding becomes or stays a GitHub issue carrying its figure.

It succeeds when the ranked list exists with a figure per row and its method, each stage 2 fix
shows a before and after figure from the same profile, and no budget is raised or deleted to pass
(a re-baseline is allowed only as #971 says: the measurement and the origin recorded in the test's
docstring). It fails if a fix lands for a cost the profile did not rank, or if a figure is taken on
a different store or load than its baseline.

## Key decisions

All are the shaping lead's choice on the owner's delegation, 2026-12-18; each is open to overrule.

- **DEC-1: the load is the toy service scaled to the sizes the issues name.** The profile uses the
  existing toy service and the catalogue fixture (1,226 aggregates) at the sizes the five issues
  state: 1, 10, 100 and 1,000 chapters; 1,000, 10,000 and 100,000 members; a full resume window
  of activities. The first consumer's own sizes are used only if the owner supplies them; none is
  known to this EPIC (assumed). Reason: repeatable by any contributor, generic (principle 3), and
  every size comes from an issue, not from a guess.
- **DEC-2: Fuseki is the reference store for every figure.** The fake store is run beside it only
  for a figure that differs, to say whether the fake's own cost is the cause (as #1052 asks). A
  figure on the fake alone is never a finding. Reason: the fake parses every request itself (the
  measurements file, "upper bounds of what a real store gives"), and the first consumer runs a
  real store. The one real store the repository tests against is Fuseki (`tests/perf/store/`); a
  second store is `second-store`'s.
- **DEC-3: one assessment machine rule.** Each figure is a median of repeated runs after a warm-up
  (the form of `test_catalogue_budgets.py`), the 95th percentile recorded, the machine's load
  noted beside it, and a run on a loaded machine is repeated idle before it counts. Reason: #971's
  own runs were on a loaded machine and its cause is unproven.
- **DEC-4: the ranking rule.** A finding is listed when its figure is past an existing budget or
  rule, or its cost grows faster than the size between two sizes of the profile. Listed
  findings are ranked by the time lost at the largest profile size, then by how steeply the cost
  grows. The thresholds are assumed (the owner may set others). Reason: the repository has budgets
  for the stream and the page, and a decision-rule form for locks and SHACL (DEC-4 of the archived
  `robustness-at-run-time`), but none for the five suspects.
- **DEC-5: stage 2 takes at most three findings, picked by the owner from the ranked list.** The
  rest are filed or kept as issues with their figures, and the EPIC does not wait for them. It is
  one change with one fix per finding, each its own task and test, not one change per finding.
  Reason: a fixed appetite; the list may be longer than three, and a fix per finding in separate
  changes would add overhead for fixes that mostly edit one module each.
- **DEC-6: #963's cap is a protection, not an optimisation.** Stage 1 measures it at the three
  sizes. If the owner picks it, stage 2 adds a bound on the resolved members in `held_plan`
  (`rdf_persistence/api/entrypoints/listing_membership.py`), a refusal that names the limit, a test
  on each side of the bound, and the docs. The value of the bound comes from the stage 1 figures
  and is not guessed here. It counts as one of the three findings. This is a change to a
  requirement (`rp-service-api`, the listing filters); the PLAN writes the delta once the value is
  known.
- **DEC-7: #125 is measured where it can be and read where it cannot.** h1, h2 and h3 are measured
  (a backlog behind a stopped broker, a full resume window, many open streams). h4 and h5 are
  ordering and shutdown questions: stage 1 reads the code and tests them once; a finding is only
  listed if one fails. The Redis `failing` hook (i3) is a test-harness defect with no load behind
  it and is left out. Reason: a profile ranks costs; a shutdown order is not a cost.
- **DEC-8: the suspects of #252 are one finding each, not one group.** The delete's collaboration,
  the cascade diagnosis and the referrers page are measured apart, so the owner can pick one
  without taking the others. Reason: each is "a cost only, no wrong answer" and has its own size.
- **DEC-9: evidence stays in the change.** `evidence/profile.md` holds the method, the machine
  notes, the figures and the ranked list; the perf lane holds only budgets worth guarding after a
  fix. The seed and the code facts stay in `inputs/`. Reason: the findings feed an owner decision
  and the archive keeps them (as `measurements.md` was kept by `robustness-at-run-time`).

## Rabbit-holes

- **Timing is noisy on a shared machine.** Stop at DEC-3's rule; a figure that moves more than
  the gap between two candidates is reported as a range, never ranked on.
- **The fake store hides or invents a cost.** Every figure that matters is taken on Fuseki
  (DEC-2); a cost that only the fake shows is a note, not a finding.
- **#1052 may be several costs.** A superlinear write may come from the mapper, JSON-LD framing,
  SPARQL building or Fuseki. Profile by phase (the SHACL timing of `test_write_costs.py` is the
  model) and stop at the phase that holds the growth; do not fix the other phases.
- **A hot loop in code that `split-the-themes` is still moving.** This EPIC starts after it so a
  fix lands where the code finally lives. A finding in a module still scheduled to move goes to
  the owner before it is picked.
- **A number the issue cites may have changed.** #1052's 110 to 131 s and #971's 1,224 to 1,346 ms
  are from 5 to 8 Dec; stage 1 measures again and the old figures are history, not the baseline.
- **Stage 2 growing.** Three findings is the cap (DEC-5). A fourth, or a finding that needs a port
  change, goes to an issue or to its owning change.

## No-gos

- No fix in stage 1, and no fix in stage 2 that the ranked list does not name.
- No more than three findings in stage 2; the rest are issues.
- #1053 and #947 (the restore and upload memory, `file-routes-per-class`), #1051 (the quads of a
  dump, `second-store`), #1015 (`react-layer-follow-ups`) and #1056 (several processes, trigger
  gated) are left out.
- No second store product, no change to the `Store` port, no Oxigraph or Virtuoso figures.
- No change to SHACL validation or to the two locks: `robustness-at-run-time` DEC-4 measured both
  within their rules. A new figure past a rule reopens them as a finding, not as a change here.
- No cache, index or new service component added without a figure that ranks the cost first.
- No new event-bus scale-out, relay lease or durable observer (`robustness-at-run-time` DEC-5).
- No consumer-specific load or term in the package, tests or docs (principle 3).
- No budget raised to pass, outside #971's recorded re-baseline.

## Open questions (for the owner)

The owner may overrule any of these at the PLAN's sign-off. Each took the recommended option.

- **Q-1: which load is "real" (DEC-1).** (a) The toy service scaled to the sizes the issues name;
  (b) the first consumer's own sizes, which the owner would supply; (c) both. Recommended (a): it
  is repeatable and generic, and every size comes from an issue. (c) is cheap if the owner gives
  sizes for the first consumer's biggest class before stage 1 starts.
- **Q-2: which store for each figure (DEC-2).** (a) Fuseki for all, the fake only to explain a
  difference; (b) Fuseki for the write path and the catalogue, the fake for events (the fake store
  carries no weight for the relay); (c) both for everything. Recommended (a): the fake is known to
  parse in-process and so cannot rank a cost; (b) is lighter if the relay's cost does not depend
  on the store.
- **Q-3: stage 2 as one change or one session per finding (DEC-5).** (a) One change, one task per
  finding, at most three; (b) one change per finding as each is picked. Recommended (a): the
  appetite stays fixed and the findings share a profile and its evidence; (b) is better only if a
  finding turns out LARGE, in which case it leaves as its own EPIC.
- **Q-4: how many findings stage 2 takes (DEC-5).** (a) Three; (b) two; (c) as many as fit the
  appetite. Recommended (a): three is a figure of this lead's judgement (assumed), enough for
  the write path, the stream and one cap; (c) lets the scope grow.
- **Q-5: #963's cap, protection or measure first (DEC-6).** (a) Measure at three sizes, then take
  it if picked, counting it among the three; (b) take it unconditionally, outside the three,
  because the unbounded query is a risk whatever its speed; (c) leave it to its issue. Recommended
  (a): the issue itself names the bound by a figure it does not have ("say `MAX_HELD`"); if the
  owner sees the abuse risk as pressing, (b) is the choice.
- **Q-6: the ranking thresholds (DEC-4).** (a) Past an existing budget, or superlinear growth
  between two sizes; ranked by time lost at the largest size; (b) a fixed share (say, 10 % of a
  request) of total time. Recommended (a): it reuses the budgets the repository has and needs no
  new number; (b) would add a figure with no source.

---

## What Changes

- `evidence/profile.md` in this change: method, machine notes, the figures, the ranked list.
- `tests/perf/`: the profile's runs, kept as a budget only where a fix makes one worth guarding;
  the budget of #971 either holds or is re-baselined with its origin in the docstring.
- Stage 2, at most three of: the write path (#1052), the stream (#971), the cap in `held_plan`
  (#963), the delete's collaboration, the cascade diagnosis or the referrers page (#252), the
  relay's backlog, the resume paging or a cap of open streams (#125).
- Docs: only where a fix changes what a page says (for #963, `http-api.adoc` and
  `howto/reference-collections.adoc` name the limit). The PLAN lists the pages.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: only if stage 2 takes #963, a bound on the members a listing resolves, with a
  refusal that names the limit. No delta is written at EPIC time because the value is not known
  until stage 1; the PLAN adds it. No other capability changes its contract: a fix of the write,
  the stream, the referrer guard or the relay is a cost change with no visible behaviour change.

## Impact

Code: stage 1 touches tests and evidence only. Stage 2 touches the modules its findings name, among
`rdf_persistence/api/entrypoints/listing_membership.py`,
`rdf_persistence/api/entrypoints/document_api.py`,
`rdf_persistence/collaboration/services/collaboration.py`,
`rdf_persistence/persistence/services/`, `rdf_persistence/events/services/relay.py` and
`event_stream.py`. Visible behaviour changes only through #963's refusal (a 400 problem above the
bound), which is the one possible breaking edge for a caller that lists a very large collection.
Position: after `split-the-themes` (stage 3 and the structure work), so a fix lands in a module at
its final place; beside `file-routes-per-class` and `second-store` it shares no file (they own
#947, #1053 and #1051).
