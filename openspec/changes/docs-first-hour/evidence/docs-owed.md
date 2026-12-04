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

## Stage 2: the structure

| Page or file | Owed by | What it must hold | Checked by |
|---|---|---|---|
| 14 moved pages (`howto/{install,model,generate,generated-classes,change-model,store-and-read,tenants,files,access,serve,test,iri-policy}`, `reference/{capabilities,models}`) | D-8, DEC-9 | moved unchanged; `:page-aliases:` with the old path (capabilities also keeps `requirements/index.adoc`) | `git diff -M` shows renames; checker; M3 on the built site |
| every page, `README.md`, `INSTALL.md`, testkit and test docstrings, `test_old_paths_gone.py:32` | D-8, D-10, D-23 | no link or path names an old page; the "user manual" name gone | `git grep` (2.1 and 2.2 accept lines); `make check-docs`; unit test |
| `howto/index.adoc` | D-8, DEC-2 | the manual's opening and its 14 steps as one list, step numbers kept as text, each item linking its page; guides by task after it; aliases `user-manual/index.adoc`, `howto/adopt.adoc`, `user-guide/index.adoc` | cold reader (`evidence/cold-read.md`); checker |
| `user-manual/index.adoc` | D-8 | removed | M3 on the built site |
| `nav.adoc` | D-6 | the page map's navigation (`linkml-from-diagrams`, `upgrade-notes` and the splits wait for stages 3 and 4); 34 background pages under Archive; no step numbers | `check_nav`; checker |
| `index.adoc` | D-7 | three doors (the *Work on an application team* door gains `reference/upgrade-notes` in stage 3); the four kinds named; the archive linked once at the foot | cold reader; checker |
| `questions.adoc` | F-DOC-014 | every product page linked (checked 2026-12-04: all are) | lead (2.4) |
| `CHANGELOG.md` *Unreleased* | 2.5 | the structure, the moves and the redirects | `make check-docs` |
