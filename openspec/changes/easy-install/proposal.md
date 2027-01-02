<!-- Seeds, measurements and questions: inputs/. Shaping only: no PLAN until the owner has answered
     the round in inputs/qa.md. "Assumed" marks what nobody has confirmed. -->

# EPIC: a developer installs the toolkit from the package index, beside what they already use

**Parents:** issue 1403 (part of 1401); `openspec/specs/rp-release`; `release-pipeline` DEC-3 and DEC-8; `toolkit-v1-foundation` PD-2; the owner's choice of 2027-01-02
**Starts after:** none
**Extends:** `.github/workflows/release.yaml` (the `build` job), `.github/workflows/docs.yaml` and the optional extras of `pyproject.toml`

## Why

A developer who wants to add the toolkit to an existing project is stopped before the first line of
code (release 0.44.0, `develop` at `ac12ac7db`; measurements in `inputs/recheck.md`):

1. **It is on no package index.** The dependency is a git address, which some companies do not
   allow (the issue's statement; no such company is named).
2. **It refuses the versions the project already has.** 14 of the 16 runtime dependencies are pinned
   with `==`. A project on any FastAPI but 0.162.0 cannot install it, and 34 newer FastAPI releases
   exist today. The same holds for `pydantic`, `httpx` and `boto3`.
3. **The pages disagree.** The first tutorial installs a release tag; the install page and the
   second tutorial install `develop`, which changes daily.
4. **The documentation is not online.** On GitHub the pages lose their code samples and many links.

Why now: the owner chose it as the next EPIC on 2027-01-02. The git install and the pins each had a
recorded reason; DEC-1 and DEC-3 say which still hold.

## Appetite

**MEDIUM**, three stages, each of use when merged alone. Packaging, releasing and the documentation
build exist and are widened; no runtime behaviour changes.

## Kind

development. Use case: an application developer installs the toolkit in a new project or an existing
one. Scenarios, proposed invariants I-1 to I-4 and risks RISK-1 to RISK-6: `inputs/qa.md`. No model
changes.

## Solution outline

**Stage 1, an installable package.** Nothing is published.

- The libraries an application also uses accept a range of versions. Every other pin stays exact,
  with its reason beside it. The lock file keeps exact versions for our own work.
- The toolkit is tested with all ranges at their lowest version together, and with all at their
  newest together (DEC-9).
- The S3 client becomes the extra `s3` (DEC-5, the owner's to confirm).
- The package carries its description and its links, which 0.44.0 lacks: its page on the index
  would be empty today.

**Stage 2, releases on the index.** The release workflow gains the upload: first to TestPyPI, the
index's rehearsal copy, then, after the owner's approval, to PyPI. It uploads the files the `build`
job has already checked. Once the first version is there, every page gives one install instruction,
the released version from the index, and the nightly tutorial run installs it the same way.

**Stage 3, documentation online.** Each release publishes the Antora site, with its version shown.
The README, the package page and the repository link to it. This stage does not depend on the other
two; the PLAN may put it first.

### Steps that need the owner

None was carried out while shaping. Each is public, and the first two cannot be fully undone.

| Step | Who | When |
|---|---|---|
| Say yes to a public, pre-1.0 package under the names `rdf-persistence` and `rdf-persistence-test-control` | owner | before stage 2 is built |
| On PyPI and TestPyPI: choose the owning account and register this repository's workflow as the trusted publisher of both names | owner, with the account | before the first upload |
| On GitHub: create the `release` environment and name who approves an upload | owner or an administrator | before the first upload |
| Approve the first upload to PyPI | owner | the first release after stage 2 |
| Switch on the hosting of the documentation, and set its address on the repository | owner or an administrator | before the site is first published |

## Success measure

Measured: whether `uv add rdf-persistence` succeeds and the first tutorial's example gives its
expected output, in a new project and in one that already holds FastAPI at another supported
version. Inputs: the example `examples/first-api/`, a clean environment, the package from the index.
Baseline, 0.44.0: the package is not found on the index, and a project asking for
`fastapi<0.162` has no solution. Target: both projects install and give the expected output; every
page names one install source; the README opens an online site that names its version. Not to be
used to reach it: an override or a forced install in the project, a range whose ends are not
tested, or a skipped test.

## Demo

The owner takes a small project that already uses another FastAPI version, runs
`uv add rdf-persistence`, and the tutorial's example answers. Then the owner follows the README's
link to the documentation online and sees the same version number.

## Key decisions

DEC-1, DEC-2, DEC-4, DEC-5 and DEC-6 are recommendations until the owner answers the round in
`inputs/qa.md`.

- **DEC-1** (open: the owner) Consumers install from git because the owner said on 2026-11-06 "keep
  install from develop for now" (`release-pipeline` DEC-8). Releases go to PyPI, while pre-1.0 and
  marked alpha. Because: the repository and its releases are public already, and a git address is
  what stops the adopter. So: this EPIC reverses `release-pipeline` DEC-8 and its No-go on PyPI, and
  installing from git stays possible. Not: a private index; an outside developer could not reach it.
- **DEC-2** (open: the owner) A version on PyPI can be withdrawn from new installs but never replaced. The upload uses
  Trusted Publishing (GitHub proves who it is; no stored password), rehearses on TestPyPI, and waits
  for a person's approval at each release. Because: this is the way `release-pipeline` DEC-3 set
  for the day PyPI comes, and the owner approves what leaves. So: the builder adds the jobs to
  `release.yaml` and never an API token.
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
- **DEC-4** (open: the owner) A range can exclude future versions or allow them. It has no upper end, except where a break
  is known; a nightly run tests the newest versions, and a break is answered with a PATCH release
  that excludes it. Because: FastAPI published 34 releases in ten weeks, so an upper end would block
  the adopter again within days. So: a new install can break until our fix is out, as it did with
  OpenTelemetry on 2026-12-04 (`safe-defaults-and-green-nightly` D-14). Not: an upper end at the
  newest tested version.
- **DEC-5** (open: the owner) Every install brings the S3 client, also for an application that stores no files. It
  becomes the extra `s3`. Because: it takes about 31 of 146 MB, the library already loads it only
  when `S3FileStore` is used, and the change costs nobody outside if it comes before the first
  upload. So: an application on S3 adds `[s3]` once, and without it the error names the extra.
  **BREAKING** for applications on S3.
- **DEC-6** (open: the owner) The documentation needs an address. It is GitHub Pages of this repository. Because: it
  needs no new account or cost, the repository is public, and the organisation publishes other
  project sites this way. So: a job publishes the site at each release. Not: Read the Docs; it is
  one more account and service to keep.
- **DEC-7** The tutorial, the package and the site could each show a different version. The site
  online is built from the latest release, not from `develop`. Because: a reader installs the
  release, and the pages must describe what they have. So: one version online, the latest; a
  correction to a page reaches the site with the next release.
- **DEC-8** The test-control tools are a second distribution that accepts only the toolkit of its
  own version, and its page installs it from git. Both are published together. Because: otherwise
  one page keeps a second install source, and the two cannot be resolved together. So: two names on
  the index, one release.
- **DEC-9** Issue 1403 asks for a test of the lowest and the newest version of each library. We
  choose two runs: every library at its lowest version together, and every library at its newest
  together. Because: each end of each range is then tested once, in two runs of the suite instead
  of two per library. So: three things go unseen, and the install page says which two sets are tested:
  - an old version of one library beside a new one of another, which a real project often has. The
    break of 2026-12-04 was such a pair: FastAPI 0.162.0 with OpenTelemetry 1.46.0;
  - a version between the two ends;
  - which library is at fault when a run fails; someone has to find out by hand.

  Not: two runs per library; it costs many times more and still tests few of the pairs.

## No-gos

- No upload, name reservation, account or repository setting before the owner's yes to that step.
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
- No signing or bill of materials beyond what Trusted Publishing brings by itself.

---

## What Changes

- `pyproject.toml`: ranges, the reasons beside exact pins, the extra `s3`, the description and links.
  **BREAKING** for applications on S3 (DEC-5).
- `uv.lock` and `examples/toy-library/uv.lock`: relocked for the metadata, same versions.
- `.github/workflows/nightly.yaml` and a `make` target: the lowest and the newest set.
- `.github/workflows/release.yaml`: the rehearsal and the upload.
- A documentation job that publishes the site; `docs/antora.yml` shows the version.
- Install instructions: `README.md`, `howto/install.adoc`, `howto/test.adoc`,
  `tutorials/first-api.adoc`, `tutorials/toy-service.adoc`, `questions.adoc`,
  `develop/index.adoc`, `examples/first-api/pyproject.toml`.
- `howto/change-model.adoc`, "Upgrade the toolkit": it says the toolkit is installed from a git
  branch and upgrades it with `uv lock --upgrade-package`. Both the sentence and the steps are
  written again for a released version.
- `docs/tools/check_docs.py`, `docs/tools/check_example.py` and `release-please-config.json`, which
  today expect a git tag in the first tutorial.
- `reference/upgrade-notes.adoc` and `CHANGELOG.md`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-release`: a release is uploaded to the index after approval; the site is published with it;
  the dependencies an application shares are ranges tested at both ends.
- `rp-developer-checks`: the first tutorial names the released version on the index, not a git tag.
- `rp-file-store`: the S3 store needs the extra `s3` (only if the owner confirms DEC-5).

## Impact

- Applications that install from git go on working; those on S3 add the extra.
- People who install later get newer libraries than the ones in our lock file (RISK-2).
- Every release gains one approval by a person.
- The open changes were searched by title and roadmap row only; none owns packaging. Draft pull
  request 1408 adds this EPIC's roadmap row, so this change leaves `openspec/roadmap.yaml` alone.
