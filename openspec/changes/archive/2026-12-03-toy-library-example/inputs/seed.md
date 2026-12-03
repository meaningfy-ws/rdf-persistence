# Seeds of toy-library-example (secondary; never deleted or groomed)

## Issue #597 (as filed, 2026-11-30)

**A tested examples/toy-library that the toy-service tutorial includes** (enhancement)

> ## Need
>
> The toy-service tutorial (`docs/modules/ROOT/pages/tutorials/toy-service.adoc`) holds its code
> as prose: nothing runs it, so it drifts from the toolkit, and it still carries two workarounds
> (its own transition route, tokens printed by the server). The toolkit's own toy
> (`tests/fixtures/library/books.yaml`, `tests/toy_service.py`) is a test fixture, not something a
> user copies.
>
> ## Expected
>
> A small, tested example project at `examples/toy-library/`, outside the `rdf_persistence`
> package: its own `pyproject.toml` depending on the local toolkit, the model, `app.py` and
> `try_it.py`, run by CI. The tutorial pulls its code in with Antora `include::` instead of copying
> it, and uses the generic transition route (#552) and `file_key` (#553) instead of its
> workarounds.
>
> ## To decide when shaping
>
> - Where the model comes from: the tutorial draws it in Enterprise Architect (a binary `.qea`);
>   commit it, or start the example from LinkML and keep the EA step as prose.
> - Which make target and CI job run it, and how long that may take.
>
> ## Order
>
> After `toy-service-without-workarounds` (#552, #553) merges; that change no longer rewrites the
> tutorial (owner's decision, 2026-11-30).

## The re-scope of toy-service-without-workarounds (owner, 2026-11-30)

As drafted on branch `docs/toy-service-rescope` (read on 2026-11-30, not merged): that change keeps
the transition routes (#552) and `file_key` (#553); the tutorial's rewrite, the feature test that
replayed the tutorial's story, the `@manual` run of steps 5 to 7 and the tutorial's docs task move
here. Its DEC-8 (a replay feature test over the test toy, and a manual run; *rejected:* tested
example files) is superseded: this epic takes the option DEC-8 rejected.

What this epic inherits from that change's design (D-5, D-4 worked example; its feature file's
`@manual` scenario): `app.py` builds its signer with `TokenSigner(roles_claim=..., key=file_key(
"toy-key.pem"))`; the service has no route of its own and moves with `POST .../{id}/transitions`,
body `{"target_state", "comment"?}`; `try_it.py` ends with `GET .../{id}/transitions`; `__main__`
prints no token; a script `token.py` signs a token for the user named on its command line from the
same key file; a restart keeps the key, not the data.

## The brief from the lead (2026-11-30)

Shape and plan as an OpenSpec change; later narrowed by the owner: **low priority, shape only**
(proposal, seeds, a candidate spec delta; no design.md, no tasks.md, no clarity gate). The open
decisions go into the proposal as questions with options and a recommendation, not as accepted
DECs. The lead's list of decisions to raise: the model source; how the example depends on the
toolkit; the make target, the CI job and its time; generated code committed or generated at test
time, and how freshness is checked; how the tutorial includes code and how `make check-docs`
checks the includes resolve; whether the example's checks are in `make check-all`; whether the
scenario map covers the example's tests.

## What the planner read (2026-11-30, on `origin/develop` at b69e6a228)

- `tutorials/toy-service.adoc`, whole: seven steps; step 2 draws the model in EA, step 3 converts
  it (`rp-uml2linkml ... --check`, then `--out models --root-name library`) and shows the
  converter's report, step 4 generates, steps 5 to 7 write `app.py`, `try_it.py` and the live
  server; the `pyproject.toml` names the toolkit by git branch `develop`.
- `docs/modules/ROOT/examples/getting-started/`: an existing tested docs example, included by
  `tutorials/getting-started.adoc` and `user-manual/store-and-read.adoc` with
  `include::example$...[tag=...]`; generated code and migrations git-ignored; tested by
  `tests/generator/integration/test_getting_started_example.py` (copied to `tmp_path`, generated
  with `rdf_persistence_generation.cli.main` in the root environment, imported, run; and its
  model compared with the test toy's). Its `pyproject.toml` pins the toolkit at tag `v0.7.0`.
- `tests/fixtures/library/` and `tests/toy_service.py`: the test toy (many modules: audits, scans,
  templates, values, TypeScript, goldens; roles `librarian` and `reader`, no `reviewer`).
- `tests/generator/uml_qea.py` (`QeaBuilder`): "No binary is checked in: a test builds the file in
  `tmp_path` with the stdlib `sqlite3`" (PD-24 of the UML converter). It builds packages, classes,
  tagged values, Objects with a `RunState`, StateMachines, Statecharts and StateFlows: everything
  step 2 draws. No `.qea` file is in the repository.
- Packaging: `[tool.uv.build-backend] module-name = ["rdf_persistence",
  "rdf_persistence_generation"]`; a probe `uv build --sdist` shipped only those two packages and
  `pyproject.toml`: an `examples/` folder reaches neither the sdist nor the wheel.
- `.importlinter`: root packages `rdf_persistence`, `rdf_persistence_generation`, `tests`,
  `rdflib`; an example project outside them is not checked.
- Makefile: `PYTHON_PATHS` (lint, format) holds the two packages, `tests` and `docs/tools`, not the
  docs examples; `check-generated` fails on any untracked `**/generated/**` file; `check-docs` runs
  `docs/tools/check_docs.py` (consumer terms over `rdf_persistence`, `rdf_persistence_generation`,
  `tests`; nav; mermaid pin; xrefs and anchors) and the reference freshness. **No check resolves an
  `include::`**; `build-docs` runs Antora 3.1.14 on the local playbook without
  `--log-failure-level`, so a missing include does not fail it.
- CI: `ci.yaml` (PRs into develop; `paths-ignore: docs/**, *.md`; jobs style, types,
  architecture, spec-docs-generation, feature); `docs.yaml` (`paths: docs/**`; check-docs,
  check-diagrams, build-docs); `nightly.yaml` (unit shards, generator tests, Sonar).
- `pytest.ini`: `testpaths = tests`; the scenario map (`make check-map`) judges the tests the root
  collection holds.
- A timing probe (warm uv cache): a project with a path dependency on the toolkit locked in 0.5 s,
  synced in 0.1 s, `rp-generate` 3.2 s, `rp-generate --check` 3.0 s. A cold CI runner downloads the
  toolkit's dependencies first (not measured).
