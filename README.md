# RDF Persistence

[![Nightly](https://img.shields.io/github/actions/workflow/status/meaningfy-ws/rdf-persistence/nightly.yaml?branch=develop)](https://github.com/meaningfy-ws/rdf-persistence/actions)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

> [!WARNING]
> **This project is under heavy development.** It is pre-1.0 (see [VERSION](VERSION)): the API,
> the generated artefacts and the storage layout change often, and no release is published to PyPI
> yet. Use it to explore or to build alongside us, not in production, and pin the release tag or
> the exact commit you depend on. The [upgrade notes](docs/modules/ROOT/pages/reference/upgrade-notes.adoc)
> say what each version asks of you.

> Describe your data once, as a model; get the code, the validation, the storage and the API
> for it.

## What it is

You write one [LinkML](https://linkml.io) model of your domain; the toolkit generates the code
and runs the middleware an RDF application otherwise writes by hand.

```mermaid
flowchart LR
  M[LinkML model<br/>single source] -->|LinkML generators, extended| P[Python classes,<br/>TypeScript types]
  M --> SH[SHACL shapes<br/>validate every write over HTTP]
  M --> JL[JSON-LD context and frames<br/>JSON, JSON-LD or RDF out]
  P --> A[Aggregate: an object and its parts<br/>= one named graph, all-or-nothing commit]
  I[IRI policy<br/>mints every IRI] --> A
  O[ODRL<br/>access grants] --> A
  A --> F[(SPARQL triple store<br/>Fuseki today)]
  A --> S3[(S3 object store<br/>files)]
  A --> PR[PROV-O<br/>audit of every commit]
  A --> S[Service kit<br/>FastAPI web API]
```

**Middleware included:** all-or-nothing commits with a version check · one database per tenant ·
access control · audit trail and events · comments and review workflows · file storage · schema
migrations · a generic REST API · OpenTelemetry · a test kit.

What one write goes through at run time:

```mermaid
sequenceDiagram
  participant C as Client
  participant S as Service (FastAPI)
  participant L as Library
  participant T as Triple store
  participant B as Broker / SSE
  C->>S: PUT an object (token, If-Match version)
  S->>S: check token, access, SHACL shape
  S->>L: save
  L->>T: one update, all or nothing: the object's named graph,<br/>its audit record (PROV), marked for publishing
  L-->>S: new version (or conflict)
  S-->>C: 200 / 409
  L-)B: publish change event
```

The library (`rdf_persistence`) and the generator (`rdf_persistence_generation`) ship in one Python
package.

## For LinkML and semantic web practitioners

rdf-persistence builds on the standards you already use (LinkML, SHACL, JSON-LD, PROV-O, ODRL,
SPARQL; see the diagram above) and adds the application layer around them. How it relates to
what you know: LinkML gives you the schema and the generated artefacts; rdflib
gives you graphs in memory. rdf-persistence is what sits between them and a running application:
transactions, tenancy, access, events and a web API, all driven by the model and a few settings.

## Quick start

A class in your LinkML model becomes a stored, versioned resource with an API path:

```yaml
classes:
  Book:
    description: A book held by a library.
    class_uri: bibo:Book
    mixins: [AggregateRoot, Described, Tracked]   # IRI, label, who changed it and when
    slots: [authors]
    annotations:
      rp_path: books        # its segment of the API path, after the tenant's
      database: tenant      # kept in the tenant's own database
slots:
  authors:
    title: Authors
    description: The names of the book's authors.
    slot_uri: schema:author
    range: string
    multivalued: true
```

That is an extract: the complete model, with its header and tenant classes, is in
[`examples/first-api/`](examples/first-api/). Point the generator at the model in `pyproject.toml`
and run it (it needs the `generate` extra of `rdf-persistence`):

```toml
[tool.rp-generate]
schema = "models/library.yaml"
package = "library.domain.generated"
migrations = "migrations"
```

```bash
uv run rp-generate   # Python classes, SHACL, JSON-LD context and frames, OpenAPI components, schema lock
```

The tutorial [Your first API](docs/modules/ROOT/pages/tutorials/first-api.adoc) goes through it step
by step, then serves the model over HTTP and calls it with `curl`.

Coding agents: start from [`llms.txt`](llms.txt) and
[For coding agents](docs/modules/ROOT/pages/for-agents.adoc).

## Installation

An application adds `rdf-persistence` to its dependencies from this git repository: a release tag
(`vX.Y.Z`), as in [Your first API](docs/modules/ROOT/pages/tutorials/first-api.adoc#install), or the
`develop` branch, as in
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
under `docs/modules/ROOT/pages/` and `architecture/modules/architecture/pages/`. The links below open
them on GitHub, which does not show the code a page includes from `examples/` and breaks many links
between pages. To read it whole, build the [Antora](https://antora.org) site locally:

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
| understand the design | [Architecture overview](architecture/modules/architecture/pages/index.adoc), [Use cases](docs/modules/ROOT/pages/requirements/use-cases.adoc), [Capabilities](docs/modules/ROOT/pages/reference/capabilities.adoc), [Decision records](architecture/modules/architecture/pages/decisions/index.adoc) |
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
