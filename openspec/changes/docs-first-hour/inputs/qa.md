# Q&A record (secondary, never groomed)

The planner ran as a subagent and could not ask the owner. Each question below is one the planner
would ask, with its recommendation. The lead brought them to the owner in one round.

**Answered by the owner on 2026-12-04 (relayed by the lead): all six as recommended**: Q-09 (a),
B15-Q1 (a), B15-Q2 (a) with the lead deciding at the end of stage 3, B15-Q3 (a), B15-Q4 (a),
B15-Q5 (a). They are DEC-7, DEC-10, DEC-11, DEC-8, DEC-9 and DEC-4's strictness in
[../proposal.md](../proposal.md). Evidence: [recheck.md](recheck.md) and the review's
`analysis/p8-synthesis.md` § Docs restructure.

**Already decided, not reopened** (owner, 2026-12-04): D-Q1 the background study in an Archive
section of the site; D-Q2 the user manual dissolved into how-to pages; D-Q3 the first hour ends at
the API over HTTP until the typed client exists; D-Q4 `:page-revised:` replaced by a quadrant tag and
a last-checked date that `check-docs` enforces; D-Q5 three docs EPICs, this the first.

Appetite MEDIUM allows three rounds; this is round 1.

## Round 1

**Q-09. Where do upgrade notes go?** Upgrade steps sit inside how-to pages today ("Changed in 0.3.0"
in `store-and-read`, the upgrade notes of `change-model`, the old keywords of `settings` § 4), while
the release history already lives in `CHANGELOG.md`, which `check-docs` keeps in step with `VERSION`.
- (a) One page, `reference/upgrade-notes.adoc`: per version, only what an adopter must do beyond
  regenerating, newest first; `CHANGELOG.md` stays the history and links to it.
- (b) Put the steps into `CHANGELOG.md` and link it from the docs.
- (c) Keep each note in its how-to, under a marked "Upgrade" section.
- **Recommended: (a).** An adopter needs the steps, not the history; one page is found from the
  start page, and the CHANGELOG is not part of the site.

**B15-Q1. One EPIC with four stages, or two EPICs?** The scope is about 28 working days by the
page counts (design.md § Size), at the top of MEDIUM (≤ 6 weeks). Four stages each end in one PR:
(1) the first hour, (2) the new structure, (3) the splits and the upgrade page, (4) freshness tags,
ADRs and the LinkML-first how-to.
- (a) One EPIC, four stages, one PR each, the first hour first.
- (b) Two EPICs: stages 1 and 2 as "first hour and structure", stages 3 and 4 as a second EPIC.
- (c) One EPIC, one PR at the end.
- **Recommended: (a).** Each stage ships value on its own (the first hour lands in week 2), a PR
  per stage keeps reviews small and limits conflicts with in-flight changes, and one EPIC keeps one
  page map and one set of decisions.

**B15-Q2. What goes if the EPIC runs over six weeks?** R-0021 asks for the cut before the work, not
during it.
- (a) Stage 4's new ADRs from the decision log (G11) and the LinkML-first how-to (G6) move to B16;
  the freshness tags and their check stay.
- (b) The splits of the explanation and contributor pages (`architecture/index`, `data-flows`,
  `generation`, `develop/index`) move to B16.
- (c) No cut: the EPIC grows to LARGE.
- **Recommended: (a).** G6 and G11 serve contributors and a second path, not the adopter's first
  hour; the tags are D-Q4 and close F-DOC-008. The lead decides at the end of stage 3 against the
  days spent.

**B15-Q3. How is the tutorial's example "tested against its pinned release"?** The tutorial must
show the reader a released version, and the site is built from `develop`, which runs ahead of the
release.
- (a) Three guards: `check-docs` fails when the example's pin differs from `VERSION`; release-please
  moves the pin in the release PR; the example runs on every PR against the PR's code (as
  `toy-library` does) and nightly against the pinned tag, installed from GitHub as a reader would.
- (b) The first two guards and the PR run only: the tag itself is never installed.
- (c) The pin guard and the nightly run against the tag only.
- **Recommended: (a).** The PR run catches a toolkit change that breaks the page before merge; the
  nightly run catches a page that teaches what the release does not yet have, which is exactly
  F-DOC-003's failure. The nightly costs one job of a few minutes.

**B15-Q4. How do old URLs keep working when pages move?** Seven pages move, the manual index
merges, and `getting-started` becomes `first-api`; archived changes, specs, MWBv2 and outside
readers link the old paths.
- (a) An Antora `:page-aliases:` line on every moved or merged page, as `architecture/commits.adoc`
  and `user-manual/index.adoc` already do; `check-docs` already resolves xrefs through aliases.
- (b) Leave a stub page at each old path that links to the new one.
- (c) Nothing: fix the links we own and let others break.
- **Recommended: (a).** It is the repository's practice, costs one line per page, and Antora writes
  the redirect.

**B15-Q5. What does the last-checked date promise, and what does `check-docs` enforce?** D-Q4
replaces `:page-revised:` with two attributes; the question is how strict the check is. A date that
any edit leaves behind is F-DOC-008 again.
- (a) `check-docs` fails when a product page lacks `:page-quadrant:` (tutorial, how-to, reference,
  explanation, or archive) or `:page-checked:` (a date not in the future); the rule in
  `develop/agents.adoc` says whoever changes a page's claims checks the whole page against the code
  and moves the date, and the stage checker verifies it on the diff.
- (b) As (a), and `check-docs` also fails when the page's last commit is later than its date.
- (c) As (a), and it fails when a date is older than a set age (for example 90 days).
- **Recommended: (a).** (b) breaks on rebases, which rewrite commit dates, and turns the date into
  a stamp every edit must bump; (c) fails CI on pages nobody changed. (a) keeps the date honest
  through review, at no tool cost.
