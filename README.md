# RDF Persistence

> [!WARNING]
> **This project is under heavy development.** It is pre-1.0 (see [VERSION](VERSION)): the API,
> the generated artefacts and the storage layout change often and without notice, and no release
> is published to PyPI yet. Use it to explore or to build alongside us, not in production, and
> pin the exact commit you depend on.

> Describe your data once, as a model; get the code, the validation, the storage and the API
> for it.

## What it is, in plain words

Applications that keep their data as RDF (linked data, in a triple store) usually write the same
things by hand, again and again: data classes, validation rules, JSON-LD mappings, storage code
and a web API. rdf-persistence lets you write one [LinkML](https://linkml.io) model of your domain
instead, and produces the rest from it:

- **a generator** (`rp-generate`) that turns the model into Python classes, SHACL shapes, a JSON-LD
  context and frames, TypeScript types and diagrams;
- **a library** that saves and loads your objects in a triple store safely: each object in its own
  named graph, all-or-nothing commits, one database per tenant, files, access control and events;
- **a service kit** that puts a FastAPI web API over all of it.

<!-- Badges: replace the placeholders once CI and coverage are wired. -->
[![Nightly](https://img.shields.io/github/actions/workflow/status/meaningfy-ws/rdf-persistence/nightly.yaml?branch=develop)](https://github.com/meaningfy-ws/rdf-persistence/actions)
[![Coverage](https://img.shields.io/badge/coverage-pending-lightgrey)](docs/modules/ROOT/pages/develop/testing.adoc)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

The library (`rdf_persistence`) and the generator (`rdf_persistence_generation`) ship in one Python
package.

## Installation

An application adds `rdf-persistence` to its dependencies from the `develop` branch; see
[Install and lay out the application](docs/modules/ROOT/pages/howto/install.adoc).

To work on the toolkit itself you need Python 3.12 or later, [uv](https://docs.astral.sh/uv/) and
`make`:

```bash
git clone https://github.com/meaningfy-ws/rdf-persistence.git
cd rdf-persistence
make install        # uv sync --all-extras
```

[INSTALL.md](INSTALL.md) sets up the rest of a development machine (pre-commit, Docker, the docs
toolchain).

## Documentation

The documentation is not published online yet. It lives in this repository as AsciiDoc pages
under `docs/modules/ROOT/pages/`, which GitHub renders, so the links below work as they are. To
read it as a website, build the [Antora](https://antora.org) site locally:

```bash
make install-antora # first time only (needs Node.js)
make build-docs     # writes the site to docs/build/site/
make preview-docs   # builds, then serves it at http://localhost:47381 (DOCS_PORT=... to change)
```

Where to start:

| You want to | Start at |
|-------------|----------|
| know what it is and where to go | [Introduction](docs/modules/ROOT/pages/index.adoc), [Common questions](docs/modules/ROOT/pages/questions.adoc) |
| go from a model to an API answering over HTTP | [Your first API](docs/modules/ROOT/pages/tutorials/first-api.adoc) |
| build an application, step by step | [Build an application](docs/modules/ROOT/pages/howto/index.adoc) |
| use one feature | [How-to guides](docs/modules/ROOT/pages/howto/index.adoc) |
| understand the design | [Architecture overview](docs/modules/ROOT/pages/architecture/index.adoc), [Use cases](docs/modules/ROOT/pages/requirements/use-cases.adoc), [Capabilities](docs/modules/ROOT/pages/reference/capabilities.adoc), [Decision records](docs/modules/ROOT/pages/adr/index.adoc) |
| look up a name or an option | [Reference](docs/modules/ROOT/pages/reference/index.adoc) |
| change the toolkit | [Working on the library](docs/modules/ROOT/pages/develop/index.adoc), [Working on the generator](docs/modules/ROOT/pages/develop/generator.adoc) |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and the rules a change follows, and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community expectations. Agents, and the people working
with them, follow [Working with agents](docs/modules/ROOT/pages/develop/agents.adoc).

> **Note on agent-instruction files:** `AGENTS.md` is the **single, canonical** agent-instruction
> file; `CLAUDE.md` is a thin pointer that imports it (`@AGENTS.md`) for Claude Code. Both are
> regular files — never replace either with a symlink or a copy of the other.

## License

Distributed under the Apache 2.0 License. See [LICENSE](LICENSE).
