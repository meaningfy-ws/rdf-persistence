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

## Stage 3: the splits

| Page or file | Owed by | What it must hold | Checked by |
|---|---|---|---|
| 10 new reference pages (`reference/{upgrade-notes,schema-rules,rp-generate,rp-uml2linkml,migration-files,settings,access-rules,tenant-archive,telemetry,rules-and-checks}`) | D-9, D-10, D-28 | each row's Out text moved verbatim; a header with title, description, question and one sentence linking the how-to | checker (diff of each block against the parent commit); `make check-docs` |
| the split pages (page-map rows 1-14, 16) | D-9, D-27, D-28, D-29 | the Out text gone; one sentence at each split point linking the target; numbered sections renumbered; row 6's table deleted (D-28); row 15 moves nothing (D-29) | checker; cold reader for each how-to whose remaining text changed shape |
| `reference/upgrade-notes.adoc` | D-10, D-28 | one `==` per version, newest first: 0.15.0, 0.5.0, 0.3.0, 0.2.0; no upgrade section left in a how-to | checker (`grep "Changed in" howto/`); `test_old_paths_gone.py` |
| every xref to a moved anchor | D-9 | re-pointed | `make check-docs` (anchors) |
| `nav.adoc`, `index.adoc`, `questions.adoc`, `reference/index.adoc` | D-9, hand-over | the new pages under Reference; the team door links the upgrade notes; one question per new page; the look-up table points to the new pages | `check_nav`; checker |
| `howto/iri-policy.adoc`, `howto/summaries-lookup-and-streams.adoc`, `reference/http-api.adoc`, `develop/testing.adoc` | D-15 | `id_source`; the catalogue's time targets; the escaping rule; the PR gate links the durations table | checker against the spec lines cited in the commit |
| `CHANGELOG.md` | D-10, 3.6 | the intro links the upgrade notes; *Unreleased* names the splits | `make check-docs` |

## Stage 4: freshness and decision history

| Page or file | Owed by | What it must hold | Checked by |
|---|---|---|---|
| every page under `pages/` | D-11, D-12, 4.1 to 4.6 | `:page-quadrant:`; a `:page-checked:` date but on archive pages; no `:page-revised:`; product pages checked against the code | the tag rule in `make check-docs`; `evidence/page-check.md`; checker |
| `adr/adr-006` to `adr-018`, `adr/index.adoc`, `architecture/open-decisions.adoc`, `nav.adoc` | D-13 | one record per decision in force; the log's "Now" column; the log under Archive | checker; review L1 |
| `howto/linkml-from-diagrams.adoc` | D-14 | the LinkML-first loop on first-api, every step run | M2 cold read (`cold-read.md`) |
| `questions.adoc`, `howto/index.adoc`, `tutorials/first-api.adoc` | AGENTS.md | a question per new page; the new how-to listed and linked | checker |
| `reference/upgrade-notes.adoc` | D-10 | a note per breaking release from 0.16.0 to 0.29.0 | review L1 against `CHANGELOG.md` |
| `develop/agents.adoc#revised`, `AGENTS.md` | D-12, 4.6 | "Pages checked against the code" | `make check-bindings`; checker |
| `CHANGELOG.md` *Unreleased* | 4.7 | the tag rule, the ADRs, the how-to, the upgrade notes | `make check-docs` |
