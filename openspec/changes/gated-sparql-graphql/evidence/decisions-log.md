# Decisions log: gated-sparql-graphql

The PLAN's decisions are D-1 to D-11 in [design.md](../design.md#decisions). Below, decisions taken
in delivery; the full text of each is under `## Delivery decisions` in `design.md`.

## Delivery decisions

| Id | Stage | Decision | Undo |
|---|---|---|---|
| sign-off | 1 | The owner's instruction of 2026-12-21 signs off the scenarios of `specs/` (quoted in design.md) | none |
| D-12 | 1 | Task 0.3: drift of names against `develop` folded into D-2 to D-9 (settings are `kit.toolkit.sparql`/`graphql`, not `kit.settings`; `Visibility.hidden` is `list \| None`; module paths) | none, a record |
| D-13 | 1 | `graphql-read-api` was already archived as superseded on 2026-12-05 | none |
| D-14 | 1 | Stage 1 impact: CRITICAL by class reach, edits additive, not split | none |
| D-16 | 1 | Tasks 1.2, 1.3: alias forms, EXISTS walk, a 100-pattern query is refused by rdflib's recursion (accepted, to document) | none |
| D-17 | 1 | Task 1.5: six accepted divergences from D-4 (Protocol for settings, `targets` argument, `database_of`, mimeparse, empty tenant, `kit_sparql.py`) | none |
| D-18 | 1 | Task 1.6: one-aggregate reader gets 404 (gate), spec row and text amended from `forbidden`; vet after merge | restore the row; route such callers through `admit` |
| D-19 | 1 | Full gates found eight misses of the narrow checks (marks, goldens, snapshot, five tests, `QueryForm` as `Literal`); fixed in the stage; one UI flake | none |
| D-20 | 1 | Security review Critical S1: a FILTER inside `FILTER EXISTS` was not walked by `check_client_query`; fixed in the stage; the Warnings are under the floor (listed in design.md) | none |
| D-21 | 1 | Cold read of the SPARQL how-to: seven gaps fixed in the stage (URL, example, refusals, timeout, settings); full gates rerun after it | none |
| D-22 | 2 | Preparation: no re-index before the briefs, no Serena, TC-2.1-1 never red, two reviewer runs (correctness with design; security) | none |
| D-23 | 2 | Build divergences from D-7 to D-9 (`[T]` reference lists, nullable `cPage`, `LangString`, read counting, logger name, twelfth tool user) | one edit each |
| D-24 | 2 | Review Criticals fixed: `...Page` class names; a cap on selected fields against alias amplification | drop the cap |
| D-25 | 2 | Findings under the floor, for one follow-up (listed in design.md) | none |
| D-26 | 2 | A GraphQL page refuses `held_by`, `not_held_by`, `deep` instead of ignoring them; how-to variable renamed | drop the three names |
| D-27 | close | open raised to owner: the acceptance report fails DEC-4 (a relative address under a `BASE` of the `urn:` kind reads an internal value over SPARQL); the owner answers `reject` for a fix stage, or `accept`; hold release PR #1041 until then | none, a record |
| D-28 | 3 | The owner rejected the acceptance (2026-12-22): `reject gated-sparql-graphql: refuse BASE in gated SPARQL, with a test`. Fix stage 3: `BASE` is refused as row 10 of D-2 | drop row 10 |
| D-29 | 3 | Decided by the lead: Critical review and tester findings are fixed in stage 3. Texts rdflib and Jena read differently (lone carriage return, codepoint escape, escaped prefixed name, relative IRI or dot segment) and anything the walk cannot read are refused as rows 11 to 15 of D-2 | drop rows 11 to 15 |
| D-30 | 4 | The owner held the close and asked for a structural check: the client's text is cut into listed tokens, the toolkit writes the query again, checks that text against listed algebra nodes and sends the store only that text | revert stage 4 |
| D-31 | 4 | Review showed that a stock Fuseki runs code for some ordinary-looking predicates (`rdfs:member`, GeoSPARQL). The owner's side answered `A`: a predicate is allow-listed too (the model's slots, `rdf:type`, `rdf:first`, `rdf:rest`, the provenance graph's); any other is refused | allow any predicate but the refused ones again |
| D-15 | 1 | Task 1.1 findings: `timeout` in seconds, Fuseki stops the query; `max_graphs` stays 5000; SERVICE attempted by Fuseki | none, a record |
