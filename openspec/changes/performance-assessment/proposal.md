<!-- Parents: openspec/specs/rp-aggregate-store (the write and the commit), rp-catalogue (the stream),
     rp-service-api (listings, referrers, the delete), rp-events (the relay and the stream).
     Seeds: inputs/seed.md. Code read: inputs/code-facts.md. -->

# EPIC: A performance assessment under load

> Shaped 2026-12-18 by the shaping lead from the seed (the owner's order of 2026-12-09: "clean,
> maintainable code first, then a performance assessment, then optimisations") and issues #1052,
> #971, #963, #252 and #125. The owner is away and delegated the decisions: every DEC is the lead's
> choice, open to the owner's overrule at the PLAN's sign-off (see Open questions). The PLAN was
> derived on 2026-12-19.

> **Cut 2026-12-19 by owner decision** ("apply the recommended cuts and order changes"): stage 2,
> the fixes the owner picks, is cut, because nobody can size a fix before its figure exists. What
> stays is the assessment: the ranked list with a figure and a method per row. After it, each
> finding becomes or stays a GitHub issue with its figure, the owner picks, and each picked fix is
> a small change or an EPIC of its own, outside this change. The EPIC now starts after nothing.

**Golden-thread parent:** `rp-aggregate-store`, `rp-catalogue`, `rp-service-api` and `rp-events`
(the capabilities whose code the five issues name; none changes its contract, see DEC-6).

**Starts after:** none

## Appetite

**SMALL** (1 stage). One new capability of the repository: a measured load profile with a ranked
list of costs. Neighbours are touched lightly: the perf lane gains the profile's runs and the
evidence file is written. No production code changes. Five issues over four areas (write path,
catalogue read, listings and referrers, events) are measured, not fixed. The appetite is fixed:
fixes are outside this change, so a long list of findings cannot grow it.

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

- **The assessment, one stage, no fix.** Define one load profile (DEC-1) and run it against Fuseki
  (DEC-2). Time the five suspects at the profile's sizes: the write path from 1 to 1,000
  chapters (#1052); the 1,226 stream on an idle machine, with a bisect if it is still over (#971);
  the held and excluded listing at 1,000, 10,000 and 100,000 members (#963); a delete, a refused
  cascade and a referrers page (#252); a relay round with a growing pending backlog, a resume of a
  full resume window, and the open streams (#125, h1 to h3; h4 and h5 are read in code, DEC-7).
  Keep the figures and the method in `evidence/profile.md` of this change. End with one ranked list
  of findings (DEC-4), each a row: the suspect, the size where it hurts, the figure, how it grows,
  the likely cause. The change changes no production code. Its tests are the perf-lane runs it
  adds, kept without a new budget (DEC-13).
- **After the list.** Every finding becomes or stays a GitHub issue carrying its figure (DEC-5).
  The owner picks; each picked fix is a small change or an EPIC of its own, outside this change.

It succeeds when the ranked list exists with a figure per row and the method per row, in
`evidence/profile.md`, and no budget is raised or deleted. It fails if a fix lands in this change,
or if a figure is taken on a different store or load than its baseline.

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
  own runs were on a loaded machine and its cause is unproven. This is the one real constraint on
  the start: the machine must be idle for a figure to count.
- **DEC-10: the EPIC does not wait for `split-the-themes`.** It starts after nothing. The one
  stage changes no production code, only perf-lane runs and the evidence file, so it does not
  collide with the module moves. This revises, for this EPIC only, the owner's "structure first"
  order of 2026-12-09 (owner decision 2026-12-19).
- **DEC-4: the ranking rule.** A finding is listed when its figure is past an existing budget or
  rule, or its cost grows faster than the size between two sizes of the profile. Listed
  findings are ranked by the time lost at the largest profile size, then by how steeply the cost
  grows. The thresholds are assumed (the owner may set others). Reason: the repository has budgets
  for the stream and the page, and a decision-rule form for locks and SHACL (DEC-4 of the archived
  `robustness-at-run-time`), but none for the five suspects.
- **DEC-5: findings become issues with figures; fixes are outside this change.** Every finding of
  the ranked list becomes or stays a GitHub issue carrying its figure. The owner then picks, and
  each picked fix is a small change of its own, or an EPIC by its size. Reason: nobody can size a
  fix before its figure exists. (Cut 2026-12-19, owner: the earlier rule took at most three
  findings into a second stage of this change.)
- **DEC-6: #963's cap is measured here, not added.** This change measures it at the three sizes.
  Whether to add the bound, and its value, is decided on #963 with the figures. No requirement
  changes here (`rp-service-api`, the listing filters stay as they are). Reason: the value of the
  bound comes from the figures and is not guessed.
- **DEC-7: #125 is measured where it can be and read where it cannot.** h1, h2 and h3 are measured
  (a backlog behind a stopped broker, a full resume window, many open streams). h4 and h5 are
  ordering and shutdown questions: the assessment reads the code and tests them once; a finding is only
  listed if one fails. The Redis `failing` hook (i3) is a test-harness defect with no load behind
  it and is left out. Reason: a profile ranks costs; a shutdown order is not a cost.
- **DEC-8: the suspects of #252 are one finding each, not one group.** The delete's collaboration,
  the cascade diagnosis and the referrers page are measured apart, so the owner can pick one
  without taking the others, each as its own issue. Reason: each is "a cost only, no wrong answer" and has its own size.
- **DEC-9: evidence stays in the change.** `evidence/profile.md` holds the method, the machine
  notes, the figures and the ranked list; the perf lane holds only budgets worth guarding after a
  fix. The seed and the code facts stay in `inputs/`. Reason: the findings feed an owner decision
  and the archive keeps them (as `measurements.md` was kept by `robustness-at-run-time`).

DEC-11 to DEC-14 are the planner's choice, 2026-12-19, open to the owner's overrule.

- **DEC-11: the sizes the issues do not name.** #252 and #125 name none, so the profile reuses
  the ladders it has: 1,000, 10,000 and 100,000 books for the delete and for the referrers of one
  aggregate (#963's); 10, 100 and 499 members for the refused cascade (499: the most a cascade
  holds under the default `max_roots` of 500, the collection being the 500th); 10, 100 and 1,000
  for the pending backlog, the resumed activities and the open streams (#1052's). Reason: no size
  is guessed.
- **DEC-12: what "idle" means (DEC-3).** A run counts when no other test run, build or container
  stack of any session runs on the machine from its start to its end, checked before and after.
  The load average and the core count are recorded beside its figures, never compared with a
  threshold. Reason: the proposal gives no load figure, and a threshold would have no source.
- **DEC-13: the profile's runs stay in the perf lane, without a new budget.** Each run prints its
  figures and asserts only that its operation answered right. Reason: a fix picked later needs the
  same run to show its figure moved; its budget is set by that fix, once a figure exists.
- **DEC-14: #971's budget is measured here, not re-baselined.** The idle runs and, if still over,
  the bisect go to #971; the owner then decides on #971 between a fix and a re-baseline. Reason:
  that choice is a fix decision, which DEC-5 keeps outside this change; no budget moves here.

## Rabbit-holes

- **Timing is noisy on a shared machine.** Stop at DEC-3's rule; a figure that moves more than
  the gap between two candidates is reported as a range, never ranked on.
- **The fake store hides or invents a cost.** Every figure that matters is taken on Fuseki
  (DEC-2); a cost that only the fake shows is a note, not a finding.
- **#1052 may be several costs.** A superlinear write may come from the mapper, JSON-LD framing,
  SPARQL building or Fuseki. Profile by phase (the SHACL timing of `test_write_costs.py` is the
  model) and stop at the phase that holds the growth; do not fix the other phases.
- **A hot loop in code that `split-the-themes` is still moving.** This change edits no production
  code, so it does not collide with the moves (DEC-10). A finding in a module still scheduled to
  move says so in its issue, so the owner knows before a fix is picked.
- **A number the issue cites may have changed.** #1052's 110 to 131 s and #971's 1,224 to 1,346 ms
  are from 5 to 8 Dec; the assessment measures again and the old figures are history, not the baseline.
- **Fixes creeping in.** A fix found while measuring goes to its issue (DEC-5), not into this change.

## No-gos

- No fix in this change. Findings become issues with their figures (DEC-5).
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
  sizes for the first consumer's biggest class before the assessment starts.
- **Q-2: which store for each figure (DEC-2).** (a) Fuseki for all, the fake only to explain a
  difference; (b) Fuseki for the write path and the catalogue, the fake for events (the fake store
  carries no weight for the relay); (c) both for everything. Recommended (a): the fake is known to
  parse in-process and so cannot rank a cost; (b) is lighter if the relay's cost does not depend
  on the store.
- **Q-3: stage 2 as one change or one session per finding (DEC-5).** **Cut 2026-12-19 (owner):**
  there is no stage 2; each picked fix is a change of its own, outside this change.
- **Q-4: how many findings stage 2 takes (DEC-5).** **Cut 2026-12-19 (owner):** there is no stage
  2 and no cap of three; the owner picks from the issues after the assessment.
- **Q-5: #963's cap, protection or measure first (DEC-6).** **Cut 2026-12-19 (owner):** this
  change only measures the cap at the three sizes; whether to add the bound, and its value, is
  decided on #963 with the figures.
- **Q-6: the ranking thresholds (DEC-4).** (a) Past an existing budget, or superlinear growth
  between two sizes; ranked by time lost at the largest size; (b) a fixed share (say, 10 % of a
  request) of total time. Recommended (a): it reuses the budgets the repository has and needs no
  new number; (b) would add a figure with no source.

---

## What Changes

- `evidence/profile.md` in this change: method, machine notes, the figures, the ranked list.
- `tests/perf/store/`: the profile's runs, without a new budget (DEC-13); the budget of #971 is
  measured on an idle machine, not re-baselined (DEC-14). No budget is raised or deleted.
- The GitHub issues of the findings: each carries its figure (DEC-5).
- No docs page changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No requirement changes here, including #963's (DEC-6).

## Impact

Code: tests and evidence only. No production module is edited. Visible behaviour does not change.
Position: it starts after nothing (DEC-10). It edits no production code, so it does not collide
with `split-the-themes`; beside `file-routes-per-class` and `second-store` it shares no file (they
own #947, #1053 and #1051). The fixes it ranks are outside this change and land later, each in
its own change.
