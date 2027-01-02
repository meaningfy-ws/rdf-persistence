<!-- Seeds and questions: inputs/qa.md, inputs/seeds/. PLAN: design.md and tasks.md. The owner said
     yes to the build on 2026-12-29. What had to go first is in develop since 2026-12-30: the build
     starts with the merge of this plan (handover.md). -->

# EPIC: a file's hooks fill fields from its bytes and learn what a write left behind

**Parents:** issues 1278 and 1279; `openspec/specs/rp-file-store` ("A file validator sees the bytes before they are stored", "A callback runs after a file commit"); drivers DR-5 and DR-6; the archived change `file-routes-per-class` DEC-3; the owner's decision of 2026-12-28 to shape it
**Starts after:** `confirm-stored-write` archived, `comment-activity-graph` archived (both on 2026-12-30)
**Extends:** `rdf_persistence/api/services/file_hooks.py` (`FileHooks`), `rdf_persistence/api/entrypoints/file_commit.py` (`tell_committed`) and the class annotation `rp_derived` (`rdf_persistence/schema/services/schema_families.py`, `derived_slots`)

## Why

An application that serves files has two places for its own code: a file validator, which may only
refuse, and an `after_commit` callback, which is told that a file was stored. Two needs fall
between them (`develop` at `1090b104f`, `inputs/qa.md`; the same at `86202132d`, release 0.44.0):

1. **Fields that come from the file's content.** A list of files should show, for each, what its
   content says about it (for an ontology file: how many classes it declares, its IRI, what it
   imports). Nothing lets the application set such fields in the upload's own write. It writes them
   in a second write from the callback, and pays three times: the version the upload answered is
   stale at once, so a client that goes on with it gets a conflict; a reader can see the file
   without the fields, for good if the second write fails; and any client may send the fields, or
   clear them by leaving them out of a document change (issue 1278).
2. **What a change left behind.** The callback learns which file changed, never what it was before.
   When a document change moves a file from edition A to edition B, the callback finds B and
   refreshes B; nothing tells it that A lost a file. A removal calls no callback at all (issue 1279).

Both are small gaps in one capability, with one application waiting behind each issue.

## Appetite

**MEDIUM**, two stages, each of use when merged alone. One capability, `rp-file-store`, gains one
hook and widens another; the upload, the hooks' registry and the annotation that exist are reused.
GraphQL and the generated client are touched lightly, so that they leave the filled fields out.

## Kind

development. Use cases: an application fills a file's fields from its bytes; an application follows
what a file's change or removal left behind. Scenarios: `inputs/qa.md`, "What the EPIC must prove";
the PLAN writes them as features. Model: no domain concept changes; the API's own record
`FileCommit` and its enumeration `FileChange` (`rp_api_entrypoints.yaml`) gain an optional slot and
a value, and the annotation `rp_derived` is widened to file classes. Invariants I-1 to I-5 and the
risks RISK-1 to RISK-5: `inputs/qa.md`; the error matrix: the PLAN.

## Solution outline

*Filled slot*: a slot of a file class whose value the application's code works out from the file's
bytes. *Fill hook*: that code, registered per file class.

**Stage 1, issue 1279: the callback learns the earlier state.**

- What a callback receives after a replacement of the bytes or a document change also holds the
  file's aggregate as it was before the write. After an upload it holds none.
- An application can register callbacks for a removal. They run once a file's delete is committed,
  over the HTTP API, GraphQL and the kit, and receive the aggregate that was removed.
- An application that registers no removal callback and reads nothing new sees no change.

**Stage 2, issue 1278: the fill hook.**

- A file class names its filled slots in the model.
- The application registers a fill hook for the class. On an upload and on a replacement of the
  bytes it is called with the file's name, media type and bytes and, for a class that loads its
  bytes as a graph, the parsed graph. It answers the values of the filled slots.
- The values are stored in the same commit as the file, so the upload's answer names the stored
  version.
- A document that names a filled slot is refused with 422, as one that names `sha256` is. A document
  change keeps the stored values. GraphQL's document change and the generated forms leave the
  filled slots out; the typed client's upload takes an untyped document and does not (`design.md`
  RISK-2; accepted by the owner, 2026-12-29, with a warning on the page).
- A hook that refuses or fails stops the upload: neither bytes nor aggregate are stored.

## Success measure

Measured: for a file class with a fill hook, the number of commits an upload makes and whether the
version it answers is the stored one; for a callback, whether it can name what a change left
behind. Inputs: the toy service of the tests with a file class that declares two filled slots, over
the HTTP API and GraphQL, on the fake store. Baseline, `develop` `86202132d`: filling takes two
commits and the answered version is stale; a document may set or clear the fields; a callback
receives no earlier state; a removal calls nothing. Target: one commit and the answered version is
the stored one; a document naming a filled slot is 422 and a document change keeps them; the
callback after a move from A to B can name A; a removal reaches its callback. Not to be used to
reach it: a second commit inside the service, a read of the store after the commit to find the
earlier state, or a change to what an application that registers nothing new receives.

## Demo

The owner uploads an ontology file to the toy service and sees its count of classes in the answer,
at the version a `GET` then shows; a document that sets the count is refused. Then the owner moves a
file from one edition to another and deletes it, and the service's log names the edition it left
and the file that was removed.

## Key decisions

DEC-2, DEC-4, DEC-5 and DEC-6 and the No-go on a file removed with something else are the owner's
decisions of 2026-12-29, each the answer to a question of the round in `inputs/qa.md`. In a second
round the same day the owner confirmed the five invariants of `design.md` ("Yes, all five"),
accepted the three defaults of the PLAN (the typed client, an inherited `rp_derived`, the 403 for
a filled slot the uploader may not write) and said yes to the build, after the queued fixes and
the build of `confirm-stored-write`.

- **DEC-1** The two issues touch the same hooks, the same write and the same record. They are one
  EPIC in two stages, 1279 first. Because: its part is the smaller one and stands alone, and the
  fill hook then lands on a settled record. So: the PLAN cuts two stages, one pull request each.
- **DEC-2** (the owner, 2026-12-29) The service must know which slots a hook may set, to refuse them in a document
  and keep them on a document change. A file class names its filled slots in the model, with the
  annotation `rp_derived`, widened from client-written roots to file classes. Because: what the
  server does with a model is model-derived data (Principle 2), and the generated forms and
  GraphQL's inputs already read that annotation. So: the builder widens the annotation's meaning and
  its checks, and adds no new one. Not: a list in the start-up code beside the hook; the API
  description, the forms and the typed client would not know the slots are read-only.
- **DEC-3** A hook's answer could set any slot. It may set only the class's filled slots; a class
  that names filled slots needs a fill hook at start-up and a hook needs a class that names some;
  the answer is the whole set, so a filled slot it leaves out is empty after the write. Because: a
  value must come from the bytes stored now (I-2), and a start-up error is cheaper than a field that
  is never filled. So: the builder checks both at `install_service`, as a class with `rp_derived`
  and no write transformer is checked today.
- **DEC-4** (the owner, 2026-12-29) A fill hook can fail. It then stops the upload as a file validator does:
  `InvalidBody` is 422, a `RuleRefusal` its own problem, any other error 500, and nothing is stored.
  Because: a file is then never seen without its filled slots (I-3). So: the hook runs after the
  validators and before the bytes are put. Not: store the file and log; that is today's second cost.
- **DEC-5** (the owner, 2026-12-29) A callback needs what the file was. It receives the whole earlier aggregate as
  its model, in the form an aggregate validator's `old` has, read by the write itself. Because: the
  write has it already, and after the commit nothing can read it. So: the builder carries it from
  the write session to the callback, adds no read, and gives each callback its own copy. Not: only
  the changed fields; the toolkit would have to choose what "changed" means for every slot.
- **DEC-6** (the owner, 2026-12-29) A removal calls nothing today, and an existing `after_commit` callback that reads
  the file it is told of would find nothing after one. Removal callbacks are registered through an
  argument of their own and receive the same record with the change `remove`. Because: no existing
  callback then receives a change it does not know (I-4). So: `after_commit` keeps its three
  changes; the builder adds the argument and the value.
- **DEC-7** The record's `version` is required, and a removal leaves none. No slot of the record
  changes its type or its meaning for the three changes that exist; what `version` holds for a
  removal is the PLAN's to say. Because: an application's typed code must go on compiling. So: the
  builder only adds an optional slot and an enumeration value.

## No-gos

- No job runner, no retry and no delivery guarantee for a callback: it runs at most once and is
  lost if the process stops between the commit and the call (`file-routes-per-class`, kept).
- No fill on a document-only change: the bytes did not change.
- No backfill of files stored before a class names its filled slots (RISK-1); the application
  replaces their bytes or migrates them.
- No fill hook and no removal callback for a file written or removed outside the kit's file calls:
  a session used directly, a restore, a migration.
- No removal callback for a file that goes with the root it references or with its tenant (the
  owner, 2026-12-29): only a file that is deleted itself calls one.
- No file bytes over GraphQL and no file write over MCP; both stay as they are.
- No change to the validators' contract, to `after_commit`'s calls for an application that changes
  nothing, or to the dump format.
- No earlier state for the callbacks of other aggregates: only files have them.

---

## What Changes

Public interfaces. None breaks an application that changes nothing, with one exception: an
application whose file class already inherits `rp_derived` from an ancestor it shares with a
client-written root must register a fill hook, and its start-up says so (`design.md` RISK-12; accepted by the owner, 2026-12-29: "the error says what
to do"). A filled slot the access policy forbids the uploader to write refuses the upload with 403
(`design.md` row 22; the owner, 2026-12-29).

- `install_service`: a new optional argument `file_fills` for the fill hooks, with the new public
  type `FileFill`, and a new optional argument `after_removal` for the removal callbacks
  (`design.md` D-4, D-6).
- `rdf_persistence.api.remove_with_files` answers the aggregate it removed, where it answered
  nothing.
- `FileCommit`: a new optional slot for the earlier aggregate. `FileChange`: a new value `remove`,
  given to removal callbacks only.
- The annotation `rp_derived` may sit on a file class. For such a class only: a `document` naming a
  filled slot answers 422, the API description and the forms show the slot read-only, and
  GraphQL's update leaves it out (a class with no other slot to send loses its GraphQL update).
  **BREAKING** for that class's clients, by the application's own
  choice: a client that sends back a document it read must drop the filled slots (RISK-2).
- `ServiceKit.upload`, `change_document` and `remove_with_files` keep their signatures;
  `remove_with_files` now calls the removal callbacks.
- `rdf_persistence/api/services/file_hooks.py`, `file_upload.py`, `file_write.py`,
  `multipart_upload.py`, `file_removal.py`; `rdf_persistence/api/entrypoints/service.py`,
  `kit_files.py`, `file_commit.py`, `surface_files.py`, `graphql_mutations.py`.
- `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` and `rdf_persistence/model/rp_core.yaml`,
  then `make generate`.
- The generator: `rdf_persistence_generation/checks/hard/classes.py` (the placement check) and
  `components/properties.py` (read-only in the API description). The TypeScript generator and the
  typed client template are not changed: the upload's document is untyped there.
- Pages changed, none new: `howto/serve-collaboration-routes.adoc` (the section on checking,
  loading and following a file), `howto/files.adoc`, `howto/model.adoc`,
  `architecture/generation.adoc` (where `rp_derived` may sit) and `reference/upgrade-notes.adoc`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-file-store`: a new requirement for the fill hook and the filled slots and one for the
  removal callbacks; "A callback runs after a file commit" gains the earlier aggregate, and "a
  removal SHALL call none" becomes "no `after_commit` callback".
- `rp-graphql-surface`: "GraphQL serves a file's document" leaves the filled slots out of the
  update.
- `rp-generation`: a new requirement, the exception that lets `rp_derived` sit on a file class
  (found at planning: the hard check refuses it today, `design.md` C-7), which "A class names the
  slots its writes derive" now names.

## Impact

- Applications: nothing changes until one names filled slots or registers a new hook.
- The generator: a file class has no write form and may not carry `rp_derived` today; two small
  edits let it (`design.md` C-7, D-5).
- `confirm-stored-write` (archived 2026-12-30, in 0.44.0): a write whose commit stays unconfirmed
  raises `CommitUnconfirmed`, so its callbacks are not called (`design.md` row 23).
- Size: two stages; about 85 added lines outside tests and docs for stage 1 and 115 for stage 2,
  the PLAN's count from its tasks. Stage 2 came to 232 (D-26).

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 the callback learns the earlier state | #1420 | as shaped | none in behaviour; small review points left (D-16, D-19) |
| 2 the fill hook | #1420 | as shaped | in one pull request with stage 1 (D-20); `rp-generation` also modifies "A class names the slots its writes derive" (D-28); internal names differ from the plan (D-24) |
| close | the close's pull request | demo, acceptance report, acceptance and archive in one step (D-21) | taken by the lead on the owner's standing words; the owner has not answered the report |
| docs | none | none owed (`evidence/docs-owed.md`) | none |

The success measure is met (`evidence/acceptance-report.md`, sections 5 and 6). Left open: what
section 7 of that report names. Each D-n from D-11 on is in `evidence/decisions-log.md`, the earlier
ones in `design.md`.
