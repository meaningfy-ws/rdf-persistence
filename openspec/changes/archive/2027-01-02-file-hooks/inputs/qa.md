<!-- SECONDARY INPUT: the shaping session of 2026-12-29. Never groomed. The EPIC (../proposal.md) is
     the shaped truth. -->

# Q&A record for file-hooks, session 2026-12-29

fit: 4 · development · consulted: DR-5, DR-6, ADR-017, `file-routes-per-class` DEC-1, DEC-3 and DEC-5 and its No-gos, the living spec `rp-file-store`

need: no · needed by the application behind issues 1278 and 1279 (seen on v0.42.1), which today writes the values in a second commit from an `after_commit` callback; no consumer change that names this one was read · extends `rdf_persistence/api/services/file_hooks.py` (`FileHooks`), `rdf_persistence/api/entrypoints/file_commit.py` (`tell_committed`) and the class annotation `rp_derived` · smallest: one more hook per file class that fills declared slots in the upload's commit, the earlier aggregate on what a callback receives, and a callback for a removal; left out: everything in the proposal's No-gos

## Inputs read

- Seeds: `seeds/issue-1278.md`, `seeds/issue-1279.md` (both whole) and `seeds/brief-2026-12-29.md`.
- Rules: `AGENTS.md`, `docs/modules/ROOT/pages/develop/agents.adoc` (where the work lands, the
  pages a change owes), `scripts/quality/check_fit.py`, `openspec/changes/README.md`,
  `openspec/roadmap.yaml`.
- Truth: `openspec/specs/rp-file-store/spec.md` (the requirements on validators, the graph load and
  the callback), and the file requirements of `rp-graphql-surface` and `rp-mcp-surface`.
- Changes: the archived `2026-12-20-file-routes-per-class` (proposal), `2026-12-29-graphql-rest-coverage`
  (proposal, `inputs/qa.md`), `2026-12-21-delete-with-referenced` (proposal); the open changes
  `graphdb-store`, `ldes-view`, `openfga-role-source`, `second-store`, `streamed-dump-restore`
  (searched for files, uploads and hooks); the planned `confirm-stored-write` on its branch (pull
  request 1337, proposal).
- Code on `develop` at `1090b104f`, by reading; nothing was run: `api/entrypoints/service.py`,
  `kit_files.py`, `file_commit.py`, `surface_files.py`; `api/services/file_hooks.py`,
  `file_upload.py`, `file_write.py`, `multipart_upload.py`, `file_removal.py`;
  `collaboration/services/rule_types.py`; `schema/services/schema_families.py` (`derived_slots`);
  `model/rp_core.yaml` (the annotations) and `model/technical/api/rp_api_entrypoints.yaml`
  (`FileCommit`, `FileChange`); the generator's `extensions/form_hints.py`.

Not read: the consumers' repositories; the tests; the generator beyond the one file; `kit.py`
beyond its three delegates.

## The brief's assessment, checked against the code

| Claim | What the code says at `1090b104f` |
|---|---|
| The work touches `service.py`, `kit.py`, `kit_files.py`, `file_commit.py` | Holds. The hooks themselves live in `api/services/file_hooks.py`, which the brief did not name |
| `file_upload.py`, `file_write.py`, `multipart_upload.py` | Hold; they are in `api/services/`. The removal is `api/services/file_removal.py`, also touched |
| The settings model `rp_api_entrypoints.yaml` | It is the model of the API's own records (`FileCommit`, `FileChange`), not of settings. No setting changes |
| Pull request 1333 changed `multipart_upload.py` | Holds (`0b4a811a8`): a deeply nested document is left to the parser. `refuse_service_slots` and `SERVICE_SLOTS` are as before |
| Do GraphQL and MCP write files now? | GraphQL changes a file's document and deletes a file (`surface_files.py`, since `graphql-rest-coverage`), through `kit.change_document` and `kit.remove_with_files`; bytes travel over REST only. MCP writes and deletes no file (`rp-mcp-surface`: "a stored file cannot be deleted through the tools") |

Found beside the claims:

- **F-1** A replacement and a document change read the stored aggregate inside the write session
  (`FileWrite.replace`, `found`), and a removal reads it too (`file_removal.remove_with_files`,
  `graph`). The earlier state costs no extra read, as issue 1279 says.
- **F-2** `kit.remove_with_files` takes no class and checks none, so a removal callback finds its
  class from the stored types.
- **F-3** GraphQL's document change reads the file's document, drops the six slots the service
  sets (`_NOT_SENT`) and sends the rest back. Once a filled slot is refused in a document, that
  change would be refused unless it drops the filled slots too.
- **F-4** The annotation `rp_derived` exists: a class names the slots a write transformer fills on
  the generic writes. The generated forms already show such a slot read-only
  (`form_hints.py`) and GraphQL's inputs already leave it optional. Today it is described for a
  client-written root only; a file class is written by the service.
- **F-5** The graph of a class with `rp_load_as_graph` is parsed in the process
  (`loaded_graphs.load_graph`, `parse_graph`), inside the write session. Handing the parsed graph
  to a hook before the write means parsing once, earlier, and passing the result on.
- **F-6** A file class can be a dependent that goes with the root it references
  (`rp_delete_with_referenced`). Such a removal does not pass `kit.remove_with_files`.
- **F-7** `FileCommit.version` is required. A removal leaves no version.

## Overlap

| Change | State | Overlap |
|---|---|---|
| `file-routes-per-class` | archived 2026-12-20 | The parent: it added `file_validators`, `after_commit`, `FileCommit` and the document-only change. Its requirement "a removal SHALL call none" is modified here. Its no-go "no job runner" stays |
| `graphql-rest-coverage` | archived 2026-12-29 | Its `surface_files.py` is touched for F-3. Nothing else |
| `delete-with-referenced` | archived 2026-12-21 | F-6: its cascade is left out here (No-gos) |
| `confirm-stored-write` | planned, pull request 1337 | No shared file. A commit it cannot confirm raises, so no callback runs for it, as for any failed write today |
| `second-store`, `streamed-dump-restore`, `graphdb-store`, `ldes-view`, `openfga-role-source` | open | None found |

## Invariants (taken from the issues and the spec; confirmed by the owner on 2026-12-29 as INV-1 to INV-5 of `design.md`)

- **I-1** The answer of an upload names the version that is stored: nothing writes the aggregate
  between the upload's commit and its answer. Holds: one commit. Breaks: a second commit from a
  callback (today).
- **I-2** A declared slot of a stored file holds what the application's code answered for the bytes
  that are stored now. Holds: an upload and a replacement of the bytes set it, a document change
  keeps it. Breaks: a document that sets it is accepted; a document change clears it.
- **I-3** A refused or failed fill leaves neither a blob nor an aggregate, as a refused validator.
- **I-4** An application that registers nothing new and annotates nothing gets the same calls with
  the same values, in the same order, as before.
- **I-5** A callback never changes the answer of the write it follows.

## What the EPIC must prove (test-scenario interview, taken as listed; open: what else?)

1. An upload to a class with a fill hook stores the declared slots in its one commit, and the
   answer's `ETag` is the stored version.
2. A `document` naming a declared slot is refused with 422, on an upload, a replacement and a
   document change, over REST and over GraphQL.
3. A document change keeps the declared slots; GraphQL's change does too.
4. A replacement of the bytes runs the hook again and the earlier values are gone.
5. A hook that refuses, crashes or answers a slot that is not declared: nothing is stored.
6. A callback after a replacement and after a document change gets the earlier aggregate; after an
   upload it gets none.
7. A removal calls the removal callbacks with the earlier aggregate, and calls no `after_commit`
   callback.
8. An application with no fill hook, no declared slot and no removal callback behaves as before.

## Risks (to the PLAN's Risks)

- **RISK-1** Files stored before a class declares its filled slots keep whatever those slots held.
  Nothing fills them until their bytes are replaced. Accepted: backfilling is the application's
  (No-gos).
- **RISK-2** A client that reads a file's document and sends all of it back is refused once the
  class declares filled slots. It is the application's choice to declare them; the generated
  client, the forms and GraphQL must leave them out (F-3).
- **RISK-3** A fill hook holds the file whole in memory, at most the class's limit, as a validator
  does today.
- **RISK-4** A removal callback is lost when the process stops between the commit and the call, as
  `after_commit` is today, and a file that goes by a cascade or with its tenant calls none.
- **RISK-5** The earlier aggregate may not decode as its model (data stored before a model
  change). The write is committed by then, so the callback must still run; what it then receives is
  the PLAN's to say.

## Questions for the owner (one round, sent through the coordinating session; answered 2026-12-29)

The owner chose the recommended option of each; the answers reached this session through the
coordinating session on 2026-12-29.

## Q: Should a callback also run when a file is deleted?
- Asked because: issue 1279 raises it; the spec says a removal calls none.
- Options: (a) yes, for applications that ask for it, through an argument of its own; (b) yes, for
  every `after_commit` callback; (c) no.
- Recommendation: (a). An existing callback that reads the file it is told of would find nothing
  after a removal, so (b) changes existing applications. No reason against (a) was found; its limit
  is F-6.
- Answer (the owner, 2026-12-29): (a), yes, only for applications that ask for it.
- → DEC-6

## Q: What should a callback learn about the file as it was before the change?
- Asked because: issue 1279 says "the aggregate as it was before the commit, or enough to read it".
- Options: (a) the whole earlier document; (b) only the fields that changed; (c) only its earlier
  version number.
- Recommendation: (a). The write has read it already, and nothing can read it afterwards.
- Answer (the owner, 2026-12-29): (a), the whole earlier document.
- → DEC-5

## Q: Where does an application say which fields its code fills from the file?
- Asked because: issue 1278 says "declared once" and does not say where.
- Options: (a) in the model, on the file class; (b) in the application's start-up code, beside the
  hook.
- Recommendation: (a). The forms, the API description and the typed client then show the fields as
  read-only without more work, and it is the repository's rule for behaviour. (Corrected by the
  planning session, 2026-12-29: true of the forms and the API description after two generator
  edits, not of the typed client, whose upload takes an untyped document; `design.md` C-7, Q-2.)
- Answer (the owner, 2026-12-29): (a), in the model, on the file class.
- → DEC-2

## Q: When the application's code cannot fill the fields for an upload, what happens to the upload?
- Asked because: the issue's second cost is a file seen without its filled fields.
- Options: (a) the upload is refused and nothing is stored; (b) the file is stored without the
  fields and the failure is logged.
- Recommendation: (a). It is what a file validator does, and a file is then never seen half
  described.
- Answer (the owner, 2026-12-29): (a), the upload is refused and nothing is stored.
- → DEC-4

## Q: Should the removal callback also run for a file that is removed with something else?
- Asked because: F-6, and a tenant's deletion removes its files too.
- Options: (a) no, only for a file that is deleted itself; (b) also for a file that goes with the
  document it belongs to; (c) also when a tenant is deleted.
- Recommendation: (a). The other two do not pass the file's delete, and no application has asked.
- Answer (the owner, 2026-12-29): (a), no, only when the file itself is deleted.
- → No-gos

## Questions of the PLAN (second round, through the coordinating session; answered 2026-12-29)

The owner was shown the five invariants in plain words.

## Q: Are the five invariants INV-1 to INV-5 right?

- Answer (the owner, 2026-12-29): "Yes, all five".
- → `design.md`, Invariants

## Q: The typed client gives no warning that a filled field may not be sent. Accept it?

- Answer (the owner, 2026-12-29): accepted, with a warning in the documentation.
- → `design.md` RISK-2; `tasks.md` 2.7

## Q: An application whose file class already inherits `rp_derived` stops starting until it registers a fill hook. Accept it?

- Answer (the owner, 2026-12-29): accepted, "the error says what to do".
- → `design.md` RISK-12, row 20

## Q: What happens when the uploader may not write a filled field?

- Answer (the owner, 2026-12-29): the upload is refused with 403, and the documentation says so;
  the plan gains one test for it, so that the documented answer is a proven one.
- → `design.md` row 22, RISK-13; `tasks.md` 2.6 d)

## Q: Build it?

- Answer (the owner, 2026-12-29): yes, after the queued fixes and the build of
  `confirm-stored-write`.
- → `tasks.md`, Precondition and Shared files; `openspec/roadmap.yaml`
