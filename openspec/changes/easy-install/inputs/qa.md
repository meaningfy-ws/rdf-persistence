<!-- SECONDARY INPUT: the shaping session of 2027-01-02. Never groomed. The EPIC (../proposal.md) is
     the shaped truth. -->

# Q&A record for easy-install, session 2027-01-02

fit: 4 · development · consulted: ADR-004, `rp-release`, `rp-developer-checks`, `rp-testkit`, `release-pipeline` DEC-3 and DEC-8, `toolkit-v1-foundation` PD-2; no architecture driver names adoption, so the parent is issue 1403

need: yes · the owner chose it as the next EPIC on 2027-01-02; no consumer that waits for it is named · extends `.github/workflows/release.yaml`, `.github/workflows/docs.yaml` and the extras of `pyproject.toml` · smallest: ranges for shared libraries, the upload, one install instruction, the site online; left out: everything in the proposal's No-gos

## Inputs read

- Seeds: `seeds/issue-1403.md` (whole, without its footer) and the coordinator's brief: keep the
  scope to the index, tested ranges, one install instruction and the online documentation; treat
  the S3 client as a question of scope; name the steps that need the owner and do none of them.
- Issue 1401, the opening of 1402, 1404, 1405, 1406 and 1407, and draft pull request 1408, for the boundaries.
- `pyproject.toml`, `test-control/pyproject.toml`, `release.yaml`, `docs.yaml`, `nightly.yaml`,
  the two Antora playbooks, `README.md`, `SECURITY.md`, the install pages and both examples.
- The specifications and records named in the `fit:` line; `recheck.md` holds what was found.

Not read: consumers' repositories; the text of the six open changes, searched by title and roadmap
row only.

## Round 1, answered by the owner on 2027-01-02

The answers came through the coordinator. Five of the six questions were put to the owner.

## Q: The toolkit is public on GitHub. May we also publish it on PyPI now, marked as alpha?
- Options: yes, now, as alpha (recommended: this is what blocks adopters) · rehearse on TestPyPI only, decide later · not before 1.0
- Asked because: it is public, a version can never be replaced, and it reverses `release-pipeline` DEC-8
- Answer: "Not before version 1.0" (not the recommended option)
- → DEC-1

## Q: Which PyPI account should own the two packages?
- Options: a Meaningfy organisation account (recommended: it does not hang on one person) · your personal account, moved later
- Asked because: nobody else can create it; whether Meaningfy has such an account is not known
- Answer: open; not put to the owner, and not needed before 1.0
- → No-gos, for the change that uploads

## Q: Should each upload to PyPI wait for a person's approval?
- Options: yes, every release (recommended: an upload cannot be undone) · only the first, then automatic · no, merging the release pull request is enough
- Asked because: it adds a step to every release
- Answer: "Yes, every release"
- → No-gos, for the change that uploads

## Q: Should we accept new versions of FastAPI and similar libraries before we have tested them?
- Options: yes, with a nightly test and a quick fix (recommended: a limit blocks users again within days) · no, only versions we have tested
- Asked because: either a new install can break for a time, or a project on a newer version is refused
- Answer: "Yes, with a nightly test and quick repairs"
- → DEC-4

## Q: Should the S3 client be optional? Applications that store files on S3 would add one word to their install.
- Options: yes, before the first upload (recommended: about 31 of 146 MB less, and no outside user breaks) · no, leave it in · later, as its own change
- Asked because: it is scope beyond the four items, and breaking for applications on S3
- Answer: "Yes, before the first upload"; read as stage 1 of this EPIC
- → DEC-5

## Q: Where should the documentation be online?
- Options: GitHub Pages, at meaningfy-ws.github.io/rdf-persistence (recommended: no new account or cost) · an address under meaningfy.ws, on GitHub Pages · Read the Docs
- Asked because: the address is public and appears in every release
- Answer: "GitHub Pages, at meaningfy-ws.github.io/rdf-persistence"
- → DEC-6

## Round 2, the owner's answer to the PLAN on 2027-01-02

The answer came through the coordinator, after the PLAN was gated. The wording of the question was not
passed on; it was about the two stages.

- Answer: "Yes both stages, but there is one important change. I'm not sure i want this on pipy yet. So the installs are from the github repos"
- This replaces the answer "Not before version 1.0" above: an index is undecided, and no longer planned for 1.0. The answer on approving each upload holds only if the owner decides for an index.
- → DEC-1, DEC-10, No-gos

## What the answers change below

With no upload before 1.0, these leave the EPIC and wait for the change that uploads: I-1, I-4,
RISK-1, RISK-3, the scenario on an upload without approval, the package page, and the first two
assumptions as far as they speak of the index. Where a line below says "index", read the git tag of
the release (DEC-10). RISK-4 stays in a smaller form: the release's pull request names a tag that
exists only once it is merged. RISK-2 is accepted (DEC-4).

## Assumed, for the owner to correct

- The names on the index are those of today, `rdf-persistence` and `rdf-persistence-test-control`.
- The site shows the latest release only (DEC-7), and both packages are published (DEC-8).
- No consumer is known to need an exact pin; the consumers were not asked.
- The appetite is MEDIUM; there is no date.

## What the EPIC must prove (proposed)

- A new project installs the released version from the index, and the first tutorial works.
- A project with FastAPI at another supported version does the same, without an override.
- A project with a FastAPI below the range is refused at install, not at run time.
- The suite passes with the lowest set and with the newest set of versions.
- Without the extra `s3` a service without files starts, and asking for `S3FileStore` names the extra.
- An upload without approval, or with a version other than the tag, does not happen.
- Every page names the same install source, and the site names the released version.
- By hand (`@manual`): the README's link opens the site, and the package page is readable.

## Invariants (proposed; to confirm with the PLAN)

| Id | Stays true | Holds | Breaks |
|---|---|---|---|
| I-1 | What is uploaded is the file that was built and checked for the tag | the upload takes the `build` job's files | the upload job builds again |
| I-2 | The tag, both packages, the site and the tutorial name one version | all say 0.45.0 | the tutorial still says 0.44.0 |
| I-3 | Every end of a range that we declare is tested | the lowest set runs each night | a lower end is moved with no run |
| I-4 | No password for the index is stored anywhere | Trusted Publishing | an API token in the repository's secrets |

## Risks (proposed)

| Id | What could go wrong | Likely, how bad | Our answer |
|---|---|---|---|
| RISK-1 | A bad version is uploaded | low, high: it stays public | rehearsal, checked files, approval; withdraw it and release a PATCH (`SECURITY.md`) |
| RISK-2 | A library's new release breaks new installs | likely, medium | nightly run on the newest set; exclude the version in a PATCH; accepted if the owner says yes to question 4 |
| RISK-3 | Someone takes the name first, or PyPI refuses it | low, high | the owner registers it before stage 2 is built; no name is reserved before the yes |
| RISK-4 | The release's pull request names a version that is not on the index yet, so the pages are ahead until the upload | certain, low | the PLAN orders upload, site and nightly run |
| RISK-5 | The generated code or the API document differs with another library version | medium, medium | our lock file stays the reference for generated files; the PLAN says what the lowest and newest runs compare |
| RISK-6 | The test of two sets makes the nightly run much longer | medium, low | the PLAN measures it and picks the lanes; not in the pull request's checks |
