# Docs owed

The pages each stage owes, and how each is checked (`technical-writing` inventory). The stage
checker reads each row against the diff.

## Stage 1: the first hour

| Page or file | Owed by | What it must hold | Checked by |
|---|---|---|---|
| `tutorials/first-api.adoc` (new) | D-1, D-3, DEC-3, DEC-9 | Part 1 install, model, generate; part 2 serve, token, create and read over HTTP, OpenAPI page; where next; every file shown by `include::`; one sentence on the release marker; alias `tutorials/getting-started.adoc` | cold reader (`evidence/cold-read.md`); `make check-docs`; `make build-docs` |
| `tutorials/getting-started.adoc`, `examples/getting-started/` | D-5 | removed; every xref and include re-pointed | `git grep` finds only the alias; `make check-docs` |
| `tutorials/toy-service.adoc` | 1.5 | labelled the EA-first path, no rewrite | checker |
| `nav.adoc`, `index.adoc`, `questions.adoc`, `README.md:54` | 1.5, F-DOC-014 | point to first-api; the question answered matches the page | `make check-docs`; checker |
| `user-manual/store-and-read.adoc` | D-18 | the kit snippet from first-api, its sentence names the `ServiceKit` call | checker |
| `develop/index.adoc`, `develop/testing.adoc` | D-2, D-4 | `check-example` runs both examples; `check-example-release` and the nightly job | checker |
| `CHANGELOG.md` *Unreleased* | 1.7 | the tutorial, the targets, the removal | `make check-docs` (`check_changelog`) |
