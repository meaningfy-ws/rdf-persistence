# The first consumer's own routes against D-7's families (task 3.6)

Read on 2026-12-06 at the consumer's `develop` head `eadd9d4d`, which pins rdf-persistence
`v0.34.0` (DEC-12, Q-25 (a)). The consumer serves under `/api/v1`, with `tenant_segment="projects"`
(`mwb2/bootstrap.py:115`, `:139`); paths below start at `/api/v1/projects`. It calls
`install_service` once (`mwb2/bootstrap.py:320-332`) with `declined_moves={ConceptualMapping}` and
no `declined_routes` (task 4.1 adds that argument). Nothing was sent outside the repository.

## Same method and path: a start-up refusal

| Family | Consumer route | Where | Why it collides |
|---|---|---|---|
| `assignees` | `PUT /{t}/conceptual-mappings/{cm_id}/assignees` | `mwb2/entrypoints/assignees.py:42` | `ConceptualMapping` is served at `rp_path: conceptual-mappings` (`models/mwb2_conceptual_mapping.yaml:112-114`) under a workflow with `assignable: true` (`models/workbench.yaml:137`), so the family mounts `PUT {member}/assignees` at the same method and path |

The lead read the three cited lines; the rest of the list is the read-only survey's.

## Same feature, another path: a family would serve it

| Family | Consumer route | Where | Difference |
|---|---|---|---|
| `comments` | `POST /{t}/comments` | `mwb2/entrypoints/discussion.py:33` | tenant-level; the target IRI is in the body, not the path |
| `comments` | `GET /{t}/threads?target=<iri>` | `mwb2/entrypoints/discussion.py:49` | the target IRI is a query parameter |
| `assignees` | `POST …/conceptual-mappings/{cm_id}/assignees/take`, `…/drop` | `mwb2/entrypoints/assignees.py:61`, `:73` | sub-paths; no family route |
| `assignees` | `GET /{t}/assignable-people` | `mwb2/entrypoints/assignees.py:28` | who may be assigned; no family route |
| `files` | `POST /{t}/{kind}/uploads` | `mwb2/entrypoints/files.py:159` | the family uploads at `POST {collection}`; `{kind}` is one of five file kinds (`mwb2/domain/file_kinds.py:42`) |
| `files` | `GET`, `PUT /{t}/{kind}/{id}/file` | `mwb2/entrypoints/files.py:183`, `:206` | the family uses `{member}/content` |
| `files` | `DELETE /{t}/{kind}/{id}/file` | `mwb2/entrypoints/files.py:266` | removes the bytes only; the family's `DELETE {member}` removes the aggregate and its file |
| `tenant-dump` | none | | |

Adjacent, not a family's feature: the review moves and history (`mwb2/entrypoints/review.py`), the
file extras `GET …/ontology-files/{id}/terms` and `PUT …/{kind}/{id}/version`, and the import
uploads that start jobs (`mapping_imports.py`, `source_intake.py`).

## Open for the consumer (DEC-12)

- The `assignees` collision: the consumer declines the family (`declined_routes`, task 4.1) or
  drops its `PUT` route in its own change, which names this change id (D-12). The toolkit's path
  does not move.
- Whether the five file kinds carry the `StoredFile` mixin decides whether the `files` family
  mounts beside the consumer's `…/uploads` and `…/file` routes (no collision either way).
