# Q&A record of tooling-and-changelog-hygiene (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question holds the options, the
answer the planner recommends and its evidence (R-0014); every answer is a `DEC-` of
`proposal.md`, and the PLAN defaults to the recommendation. A different answer re-opens the PLAN,
not the EPIC. Facts read on `origin/develop` at `f3f2819b3` (v0.22.0 plus docs).

## Round 1 (2026-12-01), for the owner

**Q-1 How is `CHANGELOG.md` kept true at each release?** (#602)
- a. Keep the hand-written file; the release procedure's cut stays (it exists:
  `develop/index.adoc#release`, step 3), and `make check-docs` fails when the released version
  (`VERSION`) has no section of its own or a section repeats a `###` heading.
- b. Let release-please write `CHANGELOG.md` (`skip-changelog: false`); breaking notes only in
  commit footers.
- c. Delete the file; the README links the GitHub releases.
**Recommended: a.** The cut was done for 0.16.0 to 0.18.0 (`docs(changelog): release 0.18.0`,
`71fee201a`) and skipped for 0.19.0 to 0.22.0, four releases in two days: the step exists, nothing
notices when it is skipped. Of the 12 breaking entries in *Unreleased*, 7 are in no GitHub release
note (`evidence/changelog-attribution.md`): the footers miss them, so b and c lose them; b would
also print commit subjects twice (v0.21.0 lists "write several aggregates in one transaction"
twice). Neither source is complete: the release notes miss those 7 breaking notes, the
hand-written file misses whole features (Q-8); a keeps the explained notes and links the full list
(DEC-8). → DEC-1.

**Q-2 Does the PR gate run `make check-map`?** (#584 comment; RISK-1 of delivery-tooling-fixes)
- a. Yes, a step of the `spec-docs-generation` job (`make install` there installs every extra;
  about 40 s).
- b. Nightly only. c. No (accept the risk again).
**Recommended: a.** Four epics ran in parallel during delivery-tooling-fixes and two run now; one
lead's skipped `make check-all` leaves `develop` red for all. b finds it after the merge; c is the
risk as it stands. → DEC-2.

**Q-3 How does a builder's narrow check catch formatting?** (#584 comment)
- a. `make lint` runs `ruff format --check` before `ruff check`.
- b. The brief checklist adds `make format-check`. c. Nothing.
**Recommended: a.** One target the brief already names; a cost of under a second; b relies on
every brief carrying one more line. → DEC-3.

**Q-4 The owner's sample of chunks B and C** (#584, for the owner; DV-4)
- a. This change prepares 10 rows per chunk drawn with a seeded choice; the owner judges them;
  rows the owner corrects are fixed in this change.
- b. No sample: B and C stand on the rule-tuned blind samples (D-12, D-13).
**Recommended: a.** B passed only on a fresh sample after the lead set a boundary the owner never
saw (D-13); twenty rows take the owner about twenty minutes and settle it. DEC-8 of
delivery-tooling-fixes declined a sample before that evidence existed. → DEC-4.

**Q-5 The 23 capability-level rows that name behaviour no requirement states** (for the owner)
- a. One spec-grooming issue lists them by capability; groomed by `spec-stewardship` later.
- b. Add the requirements in this change. c. Leave them.
**Recommended: a.** Writing 23 requirements is spec work beyond a SMALL appetite; c loses the list.
→ DEC-5.

**Q-6 rp-testkit and rp-developer-checks overlap on the test queue and planner** (for the owner)
- a. The same grooming issue, with D-13's boundary rule (rp-testkit owns planning, pytest runs,
  exit codes and locks; a developer-checks requirement wins only where its text states the
  property) as the proposal to decide there.
- b. Move requirements between the two capabilities in this change. c. Leave it.
**Recommended: a.** Moving requirements renames map rows across both capabilities while two
parallel epics add rows to the same map. → DEC-6.

**Q-7 `test_a_result_posted_for_a_missing_audit_is_404_naming_nothing_but_the_kind` against its
scenario ("404 naming A1")** (for the owner)
- a. The spec follows the code: the requirement and its scenario say 404 `not-found` with no
  `detail`. `problem_for` sends `detail` only for 400, 406, 413, 415, 422, 428 and a rule's refusal
  (`problems.py` l.146-176); the service's `NotFound` names the whole, the HTTP answer does not.
- b. The code follows the spec: a `detail` on this 404 (a change of the problem policy in
  `problems.py`, library code). c. Rename the test only.
**Recommended: a.** The policy is deliberate and route-wide (cascade-refusals-docs DEC-2 kept it for
the 403); b is library work outside this appetite; c leaves the spec false. → DEC-7.

**Q-8 The changes no hand-written entry covers** (found while planning: 0.19.0 has no entry at
all; the members, referrers, cascade-over-HTTP, batch-write and write-transformer routes of 0.19.0
to 0.21.0 are in the release notes only)
- a. Each version section, 0.19.0 to 0.22.0 and every later one, ends with the line "Every commit:
  [the GitHub release](…/releases/tag/vX.Y.Z)"; 0.19.0 holds that line alone. The release
  procedure's cut adds it.
- b. Transcribe into each section the release-note lines no hand-written entry covers.
- c. Write consumer-facing entries for them from the notes and the code.
**Recommended: a.** Sourced and cheap. b needs a judgement per note line of whether an entry
already covers it (about 80 lines, error-prone); c is new writing about released work, which the
brief forbids ("never invented"). The file keeps what a consumer must act on; the release keeps
the full list. → DEC-8.

**Q-9 The 19 `none` rows whose evidence names none of DEC-9's four reasons** (found while
planning: 34 `none` rows, 15 with a fixed reason)
- a. Re-judge each: a level where one holds, else evidence that starts with a fixed reason
  (`design decision PD-28a; covered code …`); the check then holds for every row.
- b. The check applies to new rows only (a list of exempt ids). c. Drop the check.
**Recommended: a.** An exempt list is a second map to keep; five of the 19 hold evidence `none` or
nothing, which DEC-9 exists to prevent. → DEC-9.

## The owner's answers

Given on 2026-12-01, through the coordinator:

- **DEC-1: a**, as recommended: keep the hand-written CHANGELOG and enforce the cut.
- **DEC-2: c, differs from the recommendation (a).** `check-map` stays local only (`make
  check-all`); no CI step. RISK-1 of delivery-tooling-fixes (a stage merges with a bad map because
  its lead skipped `make check-all`) stays accepted.
- **DEC-3 to DEC-8: as recommended**, including the owner's 20-row sample (DEC-4).
- **DEC-9: a**, as recommended: each of the 19 rows is re-judged.
