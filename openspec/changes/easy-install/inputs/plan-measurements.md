<!-- SECONDARY INPUT: what the planning session of 2027-01-02 measured. Never groomed. The PLAN
     (../design.md, ../tasks.md) is the shaped truth. -->

# Measurements for the PLAN

Made on 2027-01-02 on Linux, Python 3.12, uv 0.13.5, in clones of `develop` at `ac12ac7db` outside the
repository. The clones had the ranges of `design.md` D-1 in `pyproject.toml`, the extra `s3` and the
ranged OpenTelemetry SDK, and were installed with `uv sync --all-extras`.

## Floors set by other pins

With a lower end below the floor, `UV_RESOLUTION=lowest-direct` installed the floor and said nothing.
Tried: `pydantic-settings>=2.7.0` gave 2.15.0, and `uvicorn>=0.30.0` gave 0.31.1.

| Library | Floor | Set by |
|---|---|---|
| `pydantic` | 2.13.5 | `linkml-runtime==1.12.1` |
| `rdflib` | 7.6.0 | `linkml-runtime==1.12.1` |
| `pydantic-settings` | 2.15.0 | `linkml==1.12.1` |
| `anyio` | 4.14.2 | `faststream[redis]==0.7.8` |
| `uvicorn` | 0.31.1 | `mcp==2.3.0` |

## The two sets

| Library | Lowest | Newest |
|---|---|---|
| `fastapi` | 0.140.12 | 0.170.9 |
| `pydantic` | 2.13.5 | 2.14.4 |
| `httpx` | 0.28.0 | 0.29.0 |
| `anyio` | 4.14.2 | 4.17.0 |
| `python-multipart` | 0.0.18 | 0.0.37 |
| `pyyaml` | 6.0.2 | 6.0.5 |
| `rdflib` | 7.6.0 | 7.6.0 |
| `boto3` | 1.36.0 | 1.45.11 |
| `pydantic-settings` | 2.15.0 | 2.17.0 |
| `uvicorn` | 0.31.1 | 0.58.0 |
| `opentelemetry-api`, capped below 1.46 | 1.44.0 | 1.45.3 |
| `starlette`, brought by FastAPI | 1.11.2 | 1.11.2 |

FastAPI 0.170.10 came out during the session.

## The tests

The first lowest set had `fastapi` 0.137.2 and `httpx` 0.27.2. It was stopped at 2,623 tests:

- `test_graphql_subscription_attacks.py::test_a_title_cannot_forge_the_framing` failed. FastAPI's
  `format_sse_event` used `str.splitlines()`, which also splits at U+2028 and U+2029, so a title
  holding one broke the event's JSON. Read in the wheels: 0.140.11 has the fault, 0.140.12 has not.
- Three size-limit cases of `test_graphql_file_attacks.py` failed: httpx before 0.28 writes JSON with
  spaces, so the body the test sends is longer than the one it counted. The library is not at fault.
- `test_tc43_the_settings_extra_pins_pydantic_settings` failed in every set: it compares with the old
  pin. Task 1.1 changes it.

The two sets of the table, `not slow and not quarantine`:

| Set | Tests | Result |
|---|---|---|
| Lowest | all of `tests/unit` and `tests/feature` | 16,507 passed, 1 failed (`test_tc43_…`), 4 skipped, 6 expected failures |
| Newest | `tests/unit/` `api`, `files`, `events`, `access`, `core`, `package`, and `tests/feature` | 7,980 passed, 10 failed: `test_tc43_…` and nine for `HEAD` |

The other folders of `tests/unit` were not run with the newest set; task 0.1 runs them.

**`HEAD`.** Tried with a small application, one `GET` route, a `HEAD` and a `POST` to it: FastAPI
0.140.12, 0.150.0, 0.162.0, 0.165.0, 0.168.0, 0.168.5, 0.169.0 and 0.169.1 answer `HEAD` with 405 and
write `Allow: GET`; 0.170.0, 0.170.9 and 0.170.10 answer 200 and write `Allow: GET, HEAD`. The release
notes of 0.170.0 name it: "Add automatic `HEAD` support for `GET` routes". The nine tests: in
`tests/unit/api/`, `test_service_written.py` (three), `test_allowed_actions_adversarial.py` (two), and one
each in `test_comment_routes_adversarial.py`, `test_graphql_context_attacks.py`, `test_problems.py` and
`test_transition_route.py`. Design D-13 answers them.

Not run at either end: the generator's own tests (`tests/generator`), the slow tests, the container
tests, the browser and client tests.

## The nightly today

Run 53233402228 of 2027-01-02, green: 20 jobs, 343 minutes of runner time, 37 minutes from start to
end. Unit shards 1,274 to 2,060 s each, feature shards 898 to 1,811 s, the generator job 2,226 s.
The twelve test lanes of one set take about 325 minutes of it, so two more sets add about 11 hours.
The nightly was red on 2026-12-31 and 2027-01-01.

## The site

- `make install-antora build-docs` from a checkout that is not on a branch: it works, 5 to 7 s, 15 MB.
- `display_version: '0.44.0'` in `docs/antora.yml` shows the version in the navigation; addresses stay
  without one. Antora's own attribute `page-component-display-version` then holds it: written as
  `@v{…}` it renders in a block with `subs="+attributes"`, in inline code and in a link.
- With `site.url` set and the header partial's `href` as `{{{or siteRootUrl siteRootPath}}}`, the title
  link is relative on the pages and `/rdf-persistence` on the error page.
- `site.url` in `docs/antora-playbook.local.yml` gives canonical links, a site map and an error page
  with the right path.

## The install command

In an empty project that requires `fastapi==0.162.0`: `uv add "rdf-persistence @ git+…@v0.44.0"` works
and writes a source with `rev = "v0.44.0"`; `uv add --dev "rdf-persistence[generate]"` after it works
too. The first command again with another tag moves the source and keeps an extra.
