<!-- Seeds, measurements and the owner's answers: inputs/. Shaping only: the PLAN is a session of its
     own. "Assumed" marks what nobody has confirmed. -->

# EPIC: a developer installs a released toolkit beside what they already use

**Parents:** issue 1403 (part of 1401); `openspec/specs/rp-release`; `release-pipeline` DEC-8; `toolkit-v1-foundation` PD-2; the owner's choice and answers of 2027-01-02
**Starts after:** none
**Extends:** the optional extras of `pyproject.toml`, `.github/workflows/nightly.yaml`, `.github/workflows/docs.yaml` and `.github/workflows/release.yaml`

## Why

A developer who wants to add the toolkit to an existing project is stopped before the first line of
code (release 0.44.0, `develop` at `ac12ac7db`; measurements in `inputs/recheck.md`):

1. **It refuses the versions the project already has.** 14 of the 16 runtime dependencies are pinned
   with `==`. A project on any FastAPI but 0.162.0 cannot install it, and 34 newer FastAPI releases
   exist today. The same holds for `pydantic`, `httpx` and `boto3`.
2. **The pages disagree.** The first tutorial installs a release tag; the install page and the
   second tutorial install `develop`, which changes daily.
3. **The documentation is not online.** On GitHub the pages lose their code samples and many links.
4. **It is on no package index.** The dependency is a git address, which some companies do not
   allow (the issue's statement; no such company is named).

This EPIC removes the first three. The fourth stays until version 1.0, by the owner's decision
(DEC-1).

Why now: the owner chose it as the next EPIC on 2027-01-02.

### What issue 1403 does not get before 1.0

- The package is on no index: `uv add rdf-persistence` alone finds nothing.
- A company that does not allow git addresses is still blocked, unless it allows the download of a
  wheel from the GitHub Release (DEC-10).

## Appetite

**MEDIUM**, two stages, each of use when merged alone. Packaging, the nightly run and the
documentation build exist and are widened; no runtime behaviour changes, except the error of an
application on S3 without the extra (DEC-5).

## Kind

development. Use case: an application developer installs the toolkit in a new project or an existing
one. Scenarios, proposed invariants and risks: `inputs/qa.md`, which also says which of them left
with the upload. No model changes.

## Solution outline

**Stage 1, an installable package.**

- The libraries an application also uses accept a range of versions. Every other pin stays exact,
  with its reason beside it. The lock file keeps exact versions for our own work.
- A nightly run tests the toolkit with all ranges at their lowest version together, and with all at
  their newest together (DEC-9).
- The S3 client becomes the extra `s3`, with an upgrade note (DEC-5).

**Stage 2, one instruction and the documentation online.** Every page gives the same install
instruction, the git tag of the latest release (DEC-10). Each release publishes the Antora site,
with its version shown, and the README links to it.

### The step that needs the owner

It was not carried out while shaping. The repository can use GitHub Pages as it is: it is public,
which the organisation's free plan requires, and other projects of the organisation are already
published this way (`inputs/recheck.md`).

| Step | Who | When |
|---|---|---|
| Switch on GitHub Pages with the source "GitHub Actions", and set the site's address on the repository | owner or an administrator | just before stage 2 is merged |

## Success measure

Measured: whether the install instruction succeeds and the first tutorial's example gives its
expected output, in a new project and in one that already holds FastAPI at another supported
version. Inputs: the example `examples/first-api/`, a clean environment, the git tag of the release.
Baseline, 0.44.0: the new project works from the tag, and a project asking for `fastapi<0.162` has
no solution. Target: both projects install and give the expected output; every page names the same
release tag; the README opens an online site that names its version. Not to be used to reach it: an
override or a forced install in the project, a range whose ends are not tested, or a skipped test.

## Demo

The owner takes a small project that already uses another FastAPI version, copies the install
instruction from the README, and the tutorial's example answers. Then the owner follows the README's
link to the documentation online and sees the same version number.

## Key decisions

DEC-1, DEC-4, DEC-5 and DEC-6 are the owner's answers of 2027-01-02 (`inputs/qa.md`). DEC-2 and
DEC-8 were about the upload and left with it; their numbers are not used again.

- **DEC-1** (the owner, 2027-01-02) The toolkit could go to PyPI now, marked alpha, or later. It is
  not published on PyPI before version 1.0. So: `release-pipeline` DEC-8 stands, this EPIC uploads
  and reserves nothing, and the upload is a change of its own (No-gos).
- **DEC-3** The exact pins come from one general rule, "the latest release on the day", for
  reproducible builds (`toolkit-v1-foundation` PD-2); only some have a reason of their own. The
  libraries an application also uses get a range: `fastapi`, `pydantic`, `httpx`, `anyio`,
  `boto3`, `python-multipart`, `pyyaml`, `rdflib`, and in the extras `pydantic-settings` and
  `uvicorn`. These stay as they are, each with its reason in `pyproject.toml`:
  - `linkml` (the extra `generate`): the generator extends LinkML's internals, which can change in a
    minor release (`develop/generator.adoc`);
  - `linkml-runtime` (every install): it is pinned together with `linkml`, because "mismatched
    versions fail at import" (`architecture/generation.adoc`; not tried again here). That reason
    covers an install with the generator; for a service without it the repository records none;
  - `pyld` (every install): the library reads its internals (`framing-and-context-fixes` RISK-7);
  - `pyjwt` (every install): ADR-004 builds on the exact pin: a new signing algorithm comes with a
    toolkit release that raises it. The repository records no reason for the pin itself;
  - `opentelemetry-api` and `pyoxigraph`: ranges with recorded reasons already; the PLAN checks
    whether the cap on the first can rise with the newest FastAPI;
  - any other: exact, unless the PLAN finds that applications use it.

  Because: the lock file already gives reproducible builds. So: the PLAN sets each lower end at the
  lowest version that passes the tests.
- **DEC-4** (the owner, 2027-01-02) A range can exclude future versions or allow them. It has no
  upper end, except where a break is known; a nightly run tests the newest versions, and a break is
  answered quickly with a PATCH release that excludes it. Because: FastAPI published 34 releases in
  ten weeks, so an upper end would block the adopter again within days. So: a new install can break
  until our fix is out, as it did with OpenTelemetry on 2026-12-04 (`safe-defaults-and-green-nightly`
  D-14), and the application gets the fix by moving to the new tag. Not: an upper end at the newest
  tested version.
- **DEC-5** (the owner, 2027-01-02) Every install brings the S3 client, also for an application that
  stores no files. It becomes the extra `s3`. The owner said "before the first upload"; it is done in
  stage 1 and does not wait for 1.0. Because: it takes about 31 of 146 MB, the library already loads
  it only when `S3FileStore` is used, and waiting would spare today's S3 applications nothing. So: an
  application on S3 adds `[s3]` once, and without it the error names the extra. **BREAKING** for
  applications on S3.
- **DEC-6** (the owner, 2027-01-02) The documentation needs an address. It is GitHub Pages of this
  repository, `https://meaningfy-ws.github.io/rdf-persistence/`. Because: it needs no new account or
  cost. So: a job publishes the site at each release. Not: an address under meaningfy.ws, or Read
  the Docs.
- **DEC-7** The tutorial, the package and the site could each show a different version. The site
  online is built from the latest release, not from `develop`. Because: a reader installs the
  release, and the pages must describe what they have. So: one version online, the latest; a
  correction to a page reaches the site with the next release.
- **DEC-9** Issue 1403 asks for a test of the lowest and the newest version of each library. We
  choose two runs: every library at its lowest version together, and every library at its newest
  together. Because: each end of each range is then tested once, in two runs of the suite instead
  of two per library. So: three things go unseen, and the install page says which two sets are tested:
  - an old version of one library beside a new one of another, which a real project often has. The
    break of 2026-12-04 was such a pair: FastAPI 0.162.0 with OpenTelemetry 1.46.0;
  - a version between the two ends;
  - which library is at fault when a run fails; someone has to find out by hand.

  Not: two runs per library; it costs many times more and still tests few of the pairs.
- **DEC-10** Without an index the install instruction can name `develop`, the git tag of a release
  or the address of its wheel. Until 1.0 every page names the tag of the latest release:
  `uv add "rdf-persistence @ git+https://github.com/meaningfy-ws/rdf-persistence@v0.44.0"`.
  Because: a release already moves that tag in the first tutorial, `make check-docs` checks it
  there and a nightly job installs from it. So:
  - a developer gains over today: the same released version on every page instead of a daily
    `develop`, an install beside their own FastAPI, and about 31 MB less;
  - the release moves the tag on every page that names it, and the check covers those pages;
  - an upgrade means naming the new tag, because `uv lock --upgrade-package` does not move one;
  - the install page mentions the wheel of the GitHub Release once, for those who cannot use git.

  Not: the wheel as the instruction; its address is longer and nothing tests it today.

## No-gos

- **No upload to PyPI or TestPyPI, no name reservation, no account or trusted publisher.** It is a
  change of its own, started on the owner's word at version 1.0; inside this EPIC it would hold it
  open until then. That change starts from what is known today:
  - a person approves every release before it is uploaded (the owner, 2027-01-02);
  - open: which account owns the packages. Recommended: an organisation account of Meaningfy, so
    that it does not hang on one person; whether one exists is not known;
  - recommended, not decided: Trusted Publishing instead of a stored token (`release-pipeline`
    DEC-3), a rehearsal on TestPyPI, and the toolkit and its test-control tools published together,
    because the tools accept only the toolkit of their own version;
  - the package's long description and links, which 0.44.0 lacks. Cut from this EPIC: only a page
    on an index shows them.
- No change of a repository setting by the builder; the owner's step is in the table above.
- No 1.0.0 and no promise of a stable interface; that is issue 1405.
- No older versions of the documentation online, and no new pages beyond what the install
  instruction needs.
- No range for `pyjwt`: it needs a change to ADR-004, which is an architecture change of its own.
  Until then an application that needs another PyJWT is still refused.
- No range for `linkml-runtime` or `pyld` (DEC-3). An application that needs another version of
  either is still refused, also when it never runs the generator.
- No support for a Python version below 3.12.
- No test of every combination of versions: the lowest set and the newest set only (DEC-9).
- No other size reduction than the S3 client, and no split of the library and the generator.
- No TypeScript package on npm, no container image, no deployment (issue 1404).

---

## What Changes

- `pyproject.toml`: ranges, the reasons beside exact pins, the extra `s3`. **BREAKING** for
  applications on S3 (DEC-5).
- `uv.lock` and `examples/toy-library/uv.lock`: relocked for the metadata, same versions.
- `.github/workflows/nightly.yaml` and a `make` target: the lowest and the newest set.
- A job that publishes the site with each release. It belongs to `release.yaml`, because a release
  made with the workflow's own token starts no other workflow. The site shows the version and
  knows its address.
- Install instructions: `README.md`, `howto/install.adoc`, `howto/test.adoc`,
  `tutorials/toy-service.adoc`, `questions.adoc`, `develop/index.adoc`. The first tutorial and its
  example already name the tag.
- `howto/change-model.adoc`, "Upgrade the toolkit": it says the toolkit is installed from a git
  branch and upgrades it with `uv lock --upgrade-package`. Both the sentence and the steps are
  written again for a release tag.
- `release-please-config.json` and `docs/tools/check_docs.py`: the tag on the other pages too.
- `reference/upgrade-notes.adoc` and `CHANGELOG.md`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-release`: the site is published with each release; the dependencies an application shares are
  ranges tested at both ends.
- `rp-developer-checks`: every page that installs the toolkit names the current release, not the
  first tutorial only.
- `rp-file-store`: the S3 store needs the extra `s3`.

## Impact

- Applications that install from git go on working; those on S3 add the extra.
- People who install later get newer libraries than the ones in our lock file (RISK-2).
- The documentation becomes public at its own address.
- The open changes were searched by title and roadmap row only; none owns packaging. Draft pull
  request 1408 adds this EPIC's roadmap row, so this change leaves `openspec/roadmap.yaml` alone.
