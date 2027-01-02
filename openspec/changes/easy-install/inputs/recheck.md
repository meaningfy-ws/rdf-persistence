<!-- SECONDARY INPUT: the shaping session of 2027-01-02. Never groomed. The EPIC (../proposal.md) is
     the shaped truth. -->

# Issue 1403 checked against `develop`

Checked on 2027-01-02 at `ac12ac7db` (release 0.44.0), on Linux with Python 3.12. The wheel is the
one attached to the GitHub Release `v0.44.0`.

## The needs

| Claim of the issue | Found |
|---|---|
| Not on a package index | Holds. PyPI answers 404 for `rdf-persistence` and `rdf-persistence-test-control`. A 404 does not prove that PyPI will accept the names |
| Some companies do not allow a git address | Not checked; no company is named |
| Two pages give two answers | Holds, and it is three pages: `tutorials/first-api.adoc` pins the tag `v0.44.0`; `howto/install.adoc` and `tutorials/toy-service.adoc` use `develop`. `howto/test.adoc` installs the test-control tools from git or from two downloaded wheels. Other guides write `uv add 'rdf-persistence[...]'`, which works only once a source is set |
| 14 of 16 runtime dependencies pinned with `==` | Holds. The other two, `opentelemetry-api` and `pyoxigraph`, are ranges with their reasons beside them |
| An application with another version cannot install | Holds. `fastapi<0.162` and `boto3>1.43.124` beside the wheel: "No solution found" |
| The documentation is not online | Holds. GitHub Pages is off, the repository has no address set; the README says samples are missing and links break. `docs.yaml` builds the site on each change and publishes nothing |
| 68 packages, about 167 MB | Measured: 67 packages and 146 MB. The difference was not traced |
| The release workflow builds and checks the wheel | Holds: the `build` job installs both wheels in a clean environment and attaches them to the Release |

Found beside the claims:

- **F-1** The package has no long description and no links in its metadata, so its page on the index
  would be empty. The README links with relative paths, which do not work there.
- **F-2** `S3FileStore` is loaded on first use. Without `boto3`, `botocore`, `s3transfer` and
  `jmespath` the install is 115 MB and 63 packages, the service module imports, and only
  `S3FileStore` fails, with a bare `ModuleNotFoundError`.
- **F-3** `make check-docs` and `release-please-config.json` expect a git tag in the first
  tutorial's `pyproject.toml` (`rp-developer-checks`, "The first tutorial names the current
  release"). Changing the instruction changes that requirement.
- **F-4** The repository has no GitHub environment and the release workflow no upload job; both
  were left out on purpose (`release-pipeline` DEC-8).

## After the owner's answers: GitHub Pages and the install form

Read on 2027-01-02; no setting was changed.

- **GitHub Pages can serve this repository.** It is public, and the organisation is on GitHub's free
  plan, which offers Pages for public repositories. The organisation lets members create public
  pages, and GitHub Actions is enabled. `eds4jinja2` and `skillery` are published from a workflow
  at `meaningfy-ws.github.io/<repository>/`, and the first answers.
- **Missing:** Pages is off (`has_pages: false`), no job publishes, and the site's playbook has no
  address. The last three runs of `docs.yaml` on `develop` passed.
- **The git tag installs.** In empty projects, `uv add "rdf-persistence @ git+…@v0.44.0"` worked,
  then `uv add --dev "rdf-persistence[generate]"`; `pip install --dry-run` of the same address
  resolved. `uv add` of the wheel's address at the GitHub Release worked too.

## Recorded reasons

| What | Reason | Where |
|---|---|---|
| Exact pins | "Each is pinned to its latest release on the day", kept in `uv.lock`; a general rule, no library's own reason | `toolkit-v1-foundation` PD-2 |
| `linkml`, `linkml-runtime` | the generator extends LinkML internals; the runtime matches LinkML's version | `develop/generator.adoc`; `toolkit-v1-foundation` PD-2 and its risks |
| `pyld` | `term_map` reads its internals, which a release may change | `framing-and-context-fixes` RISK-7 |
| `pyjwt` | no reason for the pin itself, but ADR-004 states consequences that rest on it | ADR-004 |
| `opentelemetry-api` below 1.46 | 1.46.0 broke `fastapi` 0.162.0 in every install without a lock | `safe-defaults-and-green-nightly` D-14 |
| `pyoxigraph` below 0.6 | its format on disk may change | `second-store` D-8 |
| `mcp` (an extra) | a broken surface on upgrade | `mcp-surface`, its risk on the SDK |
| Install from git | the developer, 2026-11-06: "keep install from develop for now"; PyPI "comes later, as its own change" | `release-pipeline` DEC-8 |

No own reason was found for `fastapi`, `pydantic`, `httpx`, `anyio`, `boto3`, `python-multipart`,
`pyyaml` or `rdflib`.

## A first probe of the ranges

The first tutorial's example (`try_it.py` against `try_it.expected`) with the 0.44.0 wheel and one
library changed. It is one happy path in memory: no suite was run, and it does not show that a
version is supported. The S3 client was installed but not exercised.

| Changed | Result |
|---|---|
| `fastapi` 0.170.9 (newest), 0.150.0 | expected output |
| `fastapi` 0.135.0, 0.120.0 | import error: `iter_route_contexts` is missing. The lower end lies above 0.135.0 and at most at 0.150.0, as far as this probe shows |
| `pydantic` 2.14.4 (newest), 2.12.5, 2.11.7 | expected output |
| `httpx` 0.29.0 (newest), 0.27.2 | expected output |
| `anyio` 4.17.0; `python-multipart` 0.0.37 | expected output |
| The newest of `fastapi`, `pydantic`, `httpx`, `anyio`, `python-multipart`, `pyyaml`, `boto3` and `opentelemetry-api` 1.46.2 together | expected output |

Final releases newer than our pins on PyPI on 2027-01-02: `fastapi` 34 (since 2026-10-23), `boto3`
39, `python-multipart` 3, `pydantic` 2, `pyyaml` 2, `httpx`, `anyio` and `linkml-runtime` 1 each.
