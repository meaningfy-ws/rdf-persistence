# Docs owed: public-faces

Changed for users: the 21 service names import from `rdf_persistence.api`; generated code imports
each class from the face that exports it; `rules` is optional on `install_service`.

Already shipped with the stages (#1175, #1177): the tutorial and example without the role step,
`howto/serve`, `howto/access` (the default), `reference/upgrade-notes`, `reference/python-api`,
`architecture/index`, `CHANGELOG.md` (released in 0.42.0).

Still false on `develop` at the docs stage, written in this PR:

| Page | Owed | Type | Check |
|---|---|---|---|
| `howto/gated-sparql` | Import `ToolkitSettings`, `install_service` from `rdf_persistence.api` | How-to | Import run |
| `howto/access` | `Problem` imports from `rdf_persistence.api`; the export check reads both faces | How-to | Clarity check |
| `howto/settings` | `SseSettings` and `ToolkitSettings` import from `rdf_persistence.api` | How-to | Clarity check |
| `questions` | The roles file and `rules` are no longer required | Reference | Clarity check |
| `architecture/generation` | Generated imports by face; the export check's message | Explanation | Against `technical_checks.py` |
| `develop/generator` | `FACADE_READERS` covers both faces | Reference | Against `library_interface.py` |

Found by a search of `docs/` (archive pages left out), `README.md` and `examples/` for root imports
of the 21 names and for wording that says the roles file or `rules` is required.

No cold read: the how-to edits change an import line or a sentence of fact, no step.
