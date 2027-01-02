<!-- PLAN (design half); PLAN = this file + tasks.md. Cites the EPIC's DEC-n, never restates them.
     Measurements: inputs/plan-measurements.md. History: evidence/decisions-log.md. -->

> Derives from: [`proposal.md`](proposal.md) (EPIC `easy-install`), DEC-1, DEC-3 to DEC-7, DEC-9, DEC-10.

## Records touched

- Specifications, by delta. Added: `rp-release` (two), `rp-developer-checks` (one), `rp-file-store`
  (one). Changed in `rp-developer-checks`: "A test cannot hang the checks" and "Shards are balanced on
  durations the nightly keeps fresh" now name the version-set jobs of D-4. That clause is the only
  change of meaning; the wording is also tightened, because `make check-spec` refuses a changed
  requirement that is above 500 characters and longer than before. "The first tutorial names the current release" stays as it is and stays true.
- Read, not changed: ADR-004 (the `pyjwt` pin), `release-pipeline` DEC-8 (the install from git),
  `safe-defaults-and-green-nightly` D-14 (the OpenTelemetry cap).
- Architecture rows: none. No component and no interface is added or removed; `S3FileStore` keeps
  its name, its module and its place behind the `FileStore` port.

## Context

Facts at `develop` `ac12ac7db` (release 0.44.0), measured on 2027-01-02:

- **C-1** Other pins of ours set floors: `linkml-runtime==1.12.1` needs `pydantic>=2.13.5` and
  `rdflib>=7.6.0`, `linkml` needs `pydantic-settings>=2.15.0`, `faststream` needs `anyio>=4.14.2`,
  `mcp` needs `uvicorn>=0.31.1`. uv's `lowest-direct` then installs the higher version **without a
  word**, so a lower end we declare below the floor is never tested.
- **C-2** An import that works is no proof of support. FastAPI 0.137.2 has every name the service
  uses, but up to 0.140.11 it splits the data of a server-sent event at Unicode line separators: a
  title that holds one breaks the JSON of the event stream. 0.140.12 is the first without the fault.
  httpx 0.27 writes JSON bodies with spaces; our tests of the body limit count the bytes that 0.28
  and later send.
- **C-3** `opentelemetry-sdk` requires the API at exactly its own version. The test group pins the
  SDK to 1.45.2, so no run can reach either end of the API's range.
- **C-4** `rdf_persistence/files/adapters/s3.py` is the only module of the packages that imports
  `boto3`; `rdf_persistence/__init__.py` loads it on first use of `S3FileStore`.
- **C-5** The nightly runs the unit lane in 8 shards of 21 to 34 minutes, the feature lane in 3 of
  15 to 30 and the generator lane in one job of 37. The shards split on `.test_durations`; the
  job `durations` saves a new copy of it to the cache while other jobs may still wait to start.
- **C-6** `make build-docs` builds the site from a checkout of a tag in 5 to 7 seconds. Antora shows
  `display_version` in the navigation while the addresses stay without a version.
- **C-7** The `generic` updater of release-please moves a version on a line that carries
  `x-release-please-version`, and every version between `x-release-please-start-version` and
  `x-release-please-end`. In a page's code sample either marker would be visible or need a comment.
- **C-8** `make check-example` installs `examples/first-api/` without a lock, in `make check-all`
  and in the nightly. With ranges it gets the newest libraries there (RISK-3).
- **C-9** GitHub Pages is off (`has_pages: false`); the default branch is `develop`, on which
  `release.yaml` runs.

**Start of the build.** It waits for the EPIC `file-hooks` to be merged. "Where file-hooks meets
this EPIC" below says what is checked again then; task 0.1 does it.

## Decisions

All of them are the lead's, taken in planning on 2027-01-02 under the coordinator's brief, not the
owner's.

### D-1 The ranges
Exact pins refuse an application's own versions (DEC-3). These are declared, each without an upper
end:

| Library | Range | What sets the lower end |
|---|---|---|
| `fastapi` | `>=0.140.12` (2026-07-28) | C-2: a test of ours fails on every version below |
| `pydantic` | `>=2.13.5` | C-1 |
| `rdflib` | `>=7.6.0` | C-1; also the newest release today |
| `anyio` | `>=4.14.2` | C-1 |
| `httpx` | `>=0.28.0` (2024-11-28) | C-2: three tests of ours fail on 0.27.2 |
| `python-multipart` | `>=0.0.18` | the oldest tried |
| `pyyaml` | `>=6.0.2` | the oldest tried |
| `boto3`, extra `s3` | `>=1.36.0` | the oldest tried |
| `pydantic-settings`, extra `settings` | `>=2.15.0` | C-1 |
| `uvicorn`, extra `testkit` | `>=0.31.1` | C-1 |

Because: both ends of every row were installed together and tested
(`inputs/plan-measurements.md`, which says which tests; the newest end needs D-13). "The oldest tried" is a release about two years old; nothing older
was tried, because no adopter is known to need it. DEC-3 asks for the lowest version that passes, and
this is our reading of it. The consequence to know: a project on a FastAPI from before 28 July 2026 is
still refused. Going lower would need our own framing of events and, below 0.137, another way to read
the routes; the proposal wants no change of behaviour. So: the builder copies the table. A lower end moves only up, and
only when the lowest run proves it wrong. Trap: a lower end below another pin's floor looks tested
and is not (C-1); D-4 catches it.

The pin test of `pydantic-settings` is renamed, because it no longer tests a pin; `make check-integrity`
accepts that from this line: D-1, `tests/unit/package/test_packaging.py`.

### D-2 The exact pins keep their reason beside them
A reader of `pyproject.toml` cannot tell a needed pin from a habit. Every `==` of the runtime
dependencies and the extras gets a comment: its own reason where DEC-3 or `inputs/recheck.md` has
one, and one shared line for the rest (`pyshacl`, `icontract`, `python-mimeparse`, `testcontainers`,
`faststream`, `graphql-core`, `mypy`): "exact: the latest on its day (PD-2); no application is known
to need another". Because: the next person who raises a pin needs to know what it holds. So:
comments only, no version changes.

### D-3 The OpenTelemetry cap stays below 1.46
DEC-3 leaves it to the PLAN. With today's newest FastAPI, 1.46.2 works; with FastAPI 0.162.0, which
the range allows, every request fails. The cap stays. Because: a resolver would otherwise be free to
choose a broken pair. So: an application that already needs OpenTelemetry 1.46 is still refused; the
install page says so. The test group's SDK becomes `opentelemetry-sdk>=1.44,<1.46`, so that both
ends of the API's range can be installed (C-3). Not: raising FastAPI's lower end to the first
release that works with 1.46; it would refuse many more projects than it admits.

### D-4 Two nightly runs, one job with a matrix
DEC-9 asks for two runs of the suite. `nightly.yaml` gets one job, `version-set`, whose matrix is
`resolution: [lowest-direct, highest]` times `lane`, the twelve `make` commands of the existing unit
shards, feature shards and generator lane. The job sets `UV_RESOLUTION: ${{ matrix.resolution }}` for
all its steps, runs the set-up action, then `make lock-upgrade`, then `make ${{ matrix.lane }}`.
`make lock-upgrade` is new: `uv lock --upgrade`, `uv sync --all-extras`, and
`uv tree --outdated --depth 1`, which prints each library's installed and newest version.

Because: the lanes exist, and each `uv run` inside them reads the same variable, so it cannot drop
back to the committed lock. Cost: 24 jobs more and about 11 hours of runner time per night, free for
a public repository; the nightly ends later, because GitHub runs 20 jobs at a time (RISK-4). So,
traps:

- **Do not restore the cached durations in this job.** The cache may change between two of its
  shards (C-5), the split would differ, and some tests would run in no shard. It uses the committed
  `.test_durations`, which is the same for all.
- The matrix key is `lane`, not `group`: `is_sharded` in `tests/unit/tooling/test_ci_workflows.py`
  takes a `group` for a shard that must restore and record durations.
- `fail-fast: false`, no coverage upload, no durations upload. Node is set up as in the job
  `test-generator`, and the time limit is that of the longest lane, 60 minutes.
- The browser, TypeScript client and example jobs are not repeated: they test our TypeScript, or
  already run on the newest libraries (C-8). Pull requests get neither run.

The two sets never change a committed file. Generated files and goldens are compared as in the
normal lane: our lock file stays their reference, and a difference that only another version makes
is a red run, answered as in D-5 (RISK-5 of the shaping round).

**A package test keeps the lower ends honest (INV-1).** In `tests/unit/package/test_packaging.py`,
one test reads each requirement with a `>=` from the runtime dependencies and the extras. When
`UV_RESOLUTION` is `lowest-direct`, the installed version must equal the lower end; otherwise it must
be at least that. It is never skipped.

### D-5 How a break is repaired
DEC-4 promises quick repairs without saying how. The release section of `develop/index.adoc` states:
a red newest run is read from its log; the version that breaks is excluded with `!=` and a comment
that links the cause; that is a `fix:` and goes out as a PATCH release; the exclusion is lifted when
a newer version passes. Because: an exclusion refuses one version and leaves later ones open. So: a
red newest run also holds a release back, since a release waits for a green nightly; that is
intended. A library that we import or get through another one and do not declare, such as `starlette`
through FastAPI, gets a line of its own in the same list,
`"starlette>=<the version installed before the break>,!=<the version that breaks>"`, with the same
comment. The lower end is needed: once declared, the library is lowered too, to a version nobody tried. When every version from one on breaks, an upper end with its reason is right (DEC-4, "a
break is known").

### D-6 The extra `s3` and its error
DEC-5. `boto3` moves to the extra `s3`. `s3.py` wraps its `boto3` and `botocore` imports in one
`try`/`except ImportError` and raises `ImportError` naming `rdf-persistence[s3]`, as
`rdf_persistence/testkit/containers/__init__.py` does. Because: the lazy import exists already, so
the guard belongs where the import fails. So: nothing else in the packages changes. Consequence,
named in the upgrade note: without the extra, `from rdf_persistence import *` and
`hasattr(rdf_persistence, "S3FileStore")` raise too, because both load the name. Not: leaving the
name out of `__all__` when the extra is missing; what a package exports would depend on the install.

### D-7 One version attribute, and the README in markers
DEC-10 wants the same tag on every page, moved by the release. `docs/antora.yml` gets one line,
`display_version: '<VERSION>'` with `# x-release-please-version`. Antora gives every page that value as
the attribute `page-component-display-version`, so pages write `v{page-component-display-version}`, in
code blocks with `subs="+attributes"` (tried on a built site). `README.md`, which GitHub renders without
attributes, holds the literal command between `<!-- x-release-please-start-version -->` and
`<!-- x-release-please-end -->`. Both files join `release-please-config.json` as `generic`. Because: one
line moves all pages, and no marker shows in a sample (C-7). So: on GitHub's view of a page the
attribute is not resolved, which is one more reason why the README points to the site.
`examples/first-api/pyproject.toml` stays as it is.

The instruction is DEC-10's `uv add` of the tag, then `uv add --dev "rdf-persistence[generate,testkit]"`
where the page needs the generator. The second tutorial writes a whole `pyproject.toml`, so it shows
the source table with `tag = "v{page-component-display-version}"`. An upgrade is the first command again with the new
tag; it keeps the extras.

### D-8 One check for the instructions
`docs/tools/check_docs.py` gets `check_install_pins()` beside `check_example_pin()`, which stays. It
does what the delta of `rp-developer-checks` says, as a positive rule:

- An **install instruction** is a line that holds `git+https://github.com/meaningfy-ws/rdf-persistence`,
  or `git = "https://github.com/meaningfy-ws/rdf-persistence`, with or without `.git`.
- On a page under `docs/modules/ROOT/pages/` the address must be followed by
  `@v{page-component-display-version}`, or the same line must hold
  `tag = "v{page-component-display-version}"`. A branch, no reference at all, a literal tag and a
  placeholder such as `@vX.Y.Z` all fail. `reference/upgrade-notes.adoc` is not read: its instructions
  belong to the release they describe.
- In `README.md` every install instruction stands between the markers and names `@v<VERSION>`; there is at
  least one. `display_version` in `docs/antora.yml` is there, equals `VERSION` and carries its marker.

Because: a release then cannot leave one page behind unseen, and a pattern for each wrong form would
always miss one. So: prose such as "from its `develop` branch" is not seen by the check; task 2.1 removes
the two places. `docs.yaml` gets `README.md` in both lists of paths, since `ci.yaml` skips Markdown and
a README edited alone would otherwise meet no check.

### D-9 The publishing jobs
DEC-6, DEC-7. `release.yaml` gets two jobs, neither of which `build` needs or is needed by:

- `site`: `needs: release-please`, the same `if` as `build`, `permissions: contents: read`; checkout of
  the tag, Node 22, `make install-antora`, `make build-docs`, `actions/upload-pages-artifact` with
  `docs/build/site` and `retention-days: 30`.
- `publish-site`: `needs: site`, `permissions: pages: write` and `id-token: write`, `environment:
  github-pages`; one step, `actions/deploy-pages`.

Because: a release made with the workflow's token starts no other workflow, so the jobs live here. Two
jobs, because recovery is a rerun: in one job, a rerun would upload a second artifact of the same name
into the run, which the deployment may refuse. The artifact's default life is one day, shorter than the
owner may need to switch Pages on. Both jobs stop after 15 minutes and use the newest major version of
the two actions on the day. So: no manual trigger and no second playbook. Recovery is **Re-run
failed jobs** on the release's run, within 30 days and for the latest release only. Trap: **Re-run all
jobs** runs release-please again, which finds no release to make, and both jobs are skipped.

`docs/antora-playbook.local.yml` gets `site.url`, because `make build-docs` reads it; canonical links, the
site map and the error page need it. The header partial would then send the title link of a local
preview to the online site, so its `href` becomes `{{{or siteRootUrl siteRootPath}}}` (tried: the
links stay as they are today).

### D-10 Stage 2 is accepted without a release
Publishing happens only with a release, and a release needs the owner's yes. So stage 2 is accepted
on four things that need none:

1. the site built from the branch with the job's own two `make` targets, and read: version,
   instruction, links (`features/easy-install-manual.feature`);
2. the shape of the two jobs, by a unit test: condition, the tag checked out, permissions,
   environment, `make` targets, artifact path;
3. the README's command in a new project. It names the latest release, which exists;
4. `gh api repos/meaningfy-ws/rdf-persistence --jq .has_pages` answers `true` after the owner's step.

The first publication is **observed, not awaited**: the scenarios marked for the first release
run when the owner next approves one, together with the success measure from the release's tag (task
2.6), and a step in the release how-to says to open the site after
each release. Until then stage 2 is merged and its requirement "Each release publishes its
documentation" is recorded as proven by shape, not seen live. Because: holding the merge for a
release, or making one for the check, are both the owner's to decide. So: stage 2's check record
carries that line, and the change is not archived before the first publication was seen.

### D-11 The owner's step
Just before stage 2 merges, the owner or an administrator, in the repository's settings:
**Pages → Build and deployment → Source: GitHub Actions**; then, on the repository's front page,
**About → Website**: `https://meaningfy-ws.github.io/rdf-persistence/`. Because: the builder changes
no setting. So: it is task 2.5, marked for a person, and the merge waits for it. If the yes does not
come, stage 2 stays unmerged and stage 1 loses nothing. The address answers 404 until the first
release after the merge (RISK-6).

### D-12 The invariants
`inputs/qa.md` proposed four and asked the PLAN to confirm them. I-1 and I-4 were about a package index and do not apply (DEC-1).
I-3 becomes INV-1 and I-2 becomes INV-2, as worded below. Because: both are facts kept in two places.

### D-13 A `HEAD` request is answered as the application's FastAPI answers it
From 0.170.0 (2026-12-28) FastAPI answers `HEAD` on every `GET` route by running that route, and adds
`HEAD` to the `Allow` header of a 405. Before, the answer was 405. Nine tests of ours fail for it on the
newest set, and one place in the library is wrong: `query_text` in
`rdf_persistence/api/entrypoints/sparql_routes.py` takes every method but `GET` for a `POST`, so a
`HEAD` asks for a body. Both answers are accepted: the route treats every method but `POST` as a read,
and the tests hold for both. Because: `HEAD` runs the same access checks as the `GET` and sends no body,
so it shows nothing more. So: the same toolkit answers `HEAD` with 405 or 200 by the FastAPI beside it;
the upgrade note says it. Not: an upper end `<0.170`, which refuses every new project from the first
day, against DEC-4; nor a middleware that refuses `HEAD`, which is code to keep a limit nobody asked for.

One test is renamed; `make check-integrity` accepts that from this line: D-13, `tests/unit/api/test_allowed_actions_adversarial.py`.

## Algorithm / approach

Worked example, one night after stage 1. FastAPI 0.171.0 came out at noon and renamed a function.

1. `version-set (highest, …)` runs `make lock-upgrade`, which resolves 0.171.0 and prints it. The unit
   shards fail; the lowest run and all normal lanes stay green, so the new release is the cause.
2. A person writes `"fastapi>=0.140.12,!=0.171.0"` with the cause beside it, as a `fix:`.
3. The newest run, started by hand on that branch, resolves 0.170.x and is green. The owner approves
   the PATCH release. An application that was hit moves its tag and has the fix.

Worked example, one release after stage 2. The release pull request moves `VERSION`, `pyproject.toml`,
the line of `docs/antora.yml`, the README's block and the first tutorial's example to 0.46.0. The
owner merges it. `build` attaches the wheels, `site` builds the pages of `v0.46.0` and `publish-site`
puts them online.

Every step is safe to repeat: `make lock-upgrade` resolves again, the nightly keeps nothing, and a
second run of `publish-site` publishes the same pages.

## Invariants

| Id | Invariant | Kind | Example (holds; breaks) | Write paths that can break it | Home | Test |
|---|---|---|---|---|---|---|
| INV-1 | Every lower end that `pyproject.toml` declares for a runtime dependency or an extra is the version installed in the lowest run | state | `anyio>=4.14.2`, and the lowest run installs 4.14.2; `anyio>=4.0` is declared, and the run installs 4.14.2 | create: a new range; update: a lower end edited, or another pin raised that lifts the floor; replace: an exact pin made a range; delete: none; bulk or import: none; internal: none (the newest run never reads a lower end) | `pyproject.toml` | one property over all requirements, in the package test of D-4, run each night by the lowest run |
| INV-2 | `VERSION`, both packages, the site's version and every install instruction name one version | state | all say 0.46.0; the README still says 0.45.0 | create: a new page with an instruction; update: the release pull request, or a hand edit; replace: a page's instruction rewritten; delete: a marker or a line removed; bulk or import: none; internal: none | `VERSION` | one property per source, in `make check-docs` (`check_install_pins`, `check_example_pin`), `make check-version` for the toolkit and `test_test_control_distribution.py` for the test-control package; unit tests give each path an example (task 2.2) |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| An application needs a version below a range | the resolver: "No solution found", naming the library | the install page names the ranges' source; the application upgrades, or stays on its version without the toolkit |
| An application needs OpenTelemetry 1.46 or another `pyjwt`, `linkml-runtime` or `pyld` | as above | refused, and the install page says so (D-3, No-gos) |
| A library's new release breaks the toolkit | the newest run is red | D-5 |
| A new release of a library we do not declare breaks the toolkit | both runs are red and the normal lanes green: `lowest-direct` lowers only what we declare, so both sets hold the new version | D-5, with a line for that library |
| The newest run is not at the newest version, because another pin holds it back | the log of `make lock-upgrade` shows installed and latest side by side | no failure; read when the ranges are next changed (RISK-2) |
| A declared lower end is not the one installed | the package test in the lowest run | raise the lower end to the installed version |
| A test fails in the lowest run only | the lowest run is red, the newest green | a change of ours uses something newer: raise that library's lower end, with a line in the upgrade notes |
| `uv run` in a lane re-resolves with the committed lock | the same package test: in the lowest run the versions are then the locked ones | the variable is set for the job, never for one step |
| An application on S3 upgrades without the extra | `ImportError` at the first use of `S3FileStore`, naming `rdf-persistence[s3]` | add the extra; the upgrade note comes first in its section |
| Only `botocore` is missing or broken | the same `ImportError`, with the cause chained | as above |
| `from rdf_persistence import *` without the extra | the same `ImportError` | import by name; upgrade note |
| The release pull request leaves the README or the site behind | `make check-docs` fails on the next branch (a release pull request gets no checks) | correct the file and `release-please-config.json` |
| The markers or the version line are removed by an edit | `check_install_pins` reports it, also on a pull request that changes the README alone (D-8) | put them back |
| GitHub Pages is off at a release | `publish-site` fails; `build` and the release are whole | the owner's step, then "Re-run failed jobs" (D-9) |
| The site's build fails at a release, for example because Antora's theme cannot be downloaded | `site` fails; the release is whole | "Re-run failed jobs"; if a page is at fault, correct it and it goes online with the next release |
| The rerun comes after the artifact's 30 days, or somebody chose "Re-run all jobs" | `publish-site` finds no artifact, or both jobs are skipped | the site waits for the next release; the repository still builds it locally |
| `publish-site` of an older release is rerun after a newer one | the site shows the older version | rerun the latest release's `publish-site` |

## Where file-hooks meets this EPIC

Read at `feature/file-hooks` `fa2cae8a2`: stage 1 is in `develop`, stage 2 is built and not merged,
85 files differ.

| Both touch | What file-hooks does there | What this EPIC does there |
|---|---|---|
| `CHANGELOG.md`, `reference/upgrade-notes.adoc` | notes under Unreleased | notes under Unreleased |
| `howto/files.adoc` | the hooks' sections | one sentence naming the extra, at the `FileStore` port |
| `tests/audit/scenario-map.csv` | rows of its tests | rows of ours; regenerated, never merged by hand |
| `openspec/specs/rp-file-store` | changes one requirement, adds four | adds one requirement of its own |
| The library (`rdf_persistence/api/…`) | new code on FastAPI and pydantic | one line of `sparql_routes.py` (D-13), which file-hooks does not touch; but both ends must hold for the new code |

It does not touch `pyproject.toml`, the lock files, `s3.py`, the workflows, the Makefile,
`check_docs.py`, the release configuration, the README or the install pages.

**Checked again once it is merged, before the first task (task 0.1):**

1. both sets, on the merged code: the lowest matters most, for `fastapi` and `pydantic`; the newest
   for a new test that expects an exact `Allow` header or a 405 to `HEAD` (D-13); and the
   generator's tests, which planning did not run at either end;
2. that `s3.py` is still the only module that imports `boto3` (C-4);
3. that no new dependency or exact pin came in, and what is newest that day;
4. the latest release: pull request 1414 proposes 0.45.0, so the tag in the examples here will
   probably be another;
5. that Unreleased in the changelog and the upgrade notes is where our notes belong;
6. that GitHub Pages is still off, and that no other open change edits the files of `tasks.md`.

## Risks / Trade-offs

- **RISK-1** A new release of a library breaks new installs. Likely; medium. Accepted by the owner
  (DEC-4; RISK-2 of the shaping round). Answer: the newest run and D-5.
- **RISK-2** The newest set is not the newest of everything: an exact pin of ours or of a dependency
  can hold a library back. Likely; low. Accepted; the log shows it.
- **RISK-3** `make check-all` and the nightly's examples run `examples/first-api/` on the newest
  libraries (C-8), so an outside release can turn a local gate red on a branch that is not at fault.
  Likely; low. Accepted: it is the same signal as the newest run, and D-5 answers it. The how-to says it.
- **RISK-4** The nightly grows by 24 jobs. Certain; low. The wait before a release grows with it.
  Measured at the stage's own run (task 1.6) and written into the durations table. If it ends later
  than two hours after its start (37 minutes today), the lead stops and the planner decides what to
  cut, because the lanes of both runs are in the requirement.
- **RISK-5** The nightly starts no containers, so the real S3 store and Fuseki are not tried at the two
  ends. Medium; medium: `boto3` 1.36 changed its default checksums, which some S3-compatible stores
  refused. Answer: the lead runs `make test-containers` once per set before stage 1 merges (task
  1.6). Afterwards only the normal version is tried there, before each pull request that changes an
  adapter; accepted.
- **RISK-6** Between the merge of stage 2 and the next release, the README's link answers 404.
  Certain; low, for as long as the owner takes to release. The README keeps the lines that build the site
  locally. Stage 2 holds a `feat:`, so a release pull request stands ready.
- **RISK-7** The publishing jobs have never run when stage 2 is merged, and a fault in the workflow
  file itself is corrected only for the next release. Medium; low: the release is whole without
  them. Answer: the unit test of their shape and the same `make` targets in `docs.yaml`.
- **RISK-8** On GitHub, a page shows the attribute's name instead of a number. Certain; low. Accepted
  (D-7); the README and the first tutorial's example carry the literal tag.
- **RISK-9** Scope trap: preparing for a package index on the way (metadata, links, names), or a page that
  calls the GitHub install provisional. Both are out by DEC-1.

## Open Questions

None that holds the build. The owner's step (D-11) is asked when stage 2 is ready.
