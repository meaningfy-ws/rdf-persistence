# Story ledger (task 3.6)

What this change proved, story by story, against the plan in [design D-12](../design.md#d-12) and
DEC-9's three statuses:

- **in the app:** a browser journey of the `ui` lane passes, with the accessibility check on each page.
- **elsewhere:** a named test outside the `ui` lane proves it, or the EPIC whose tests prove it.
- **waits:** a later EPIC or an open issue in `tasks.md` owns it.

The steps are the review's walk-throughs
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p5-target.md`, task 4.5),
with D-12's extra steps added where it names one.

A journey id is `<feature file>::<scenario>`, from `tests/integration/ui/`. Each feature runs
through `scenarios()` in its `test_s<n>_*.py`. Other ids are given as a path from the repository
root.

The bespoke lines are those of the app's page files (`tests/fixtures/library/web/src/app/`) that a
step needed beyond the layer. 0 means that the generic pages served it. The app's generic part
(registry, generic pages, layout, wiring: 286 lines) is shared by every story, so no story is
charged for it; see [app-share.md](app-share.md).

## S1 Developer: one model gives a working API, React types and a UI schema

| Step | Status | Test or EPIC | Bespoke lines |
|---|---|---|---|
| Write the model (EA or LinkML) | elsewhere | `tests/generator/feature/uml_import.feature::A package with a root and a part` | 0 |
| Generate classes, shapes, context, OpenAPI | elsewhere | `tests/generator/feature/generation.feature::The generator writes every artefact of the toy library` | 0 |
| Serve it with no server code | in the app | every journey runs over `tests/toy_service.py` (`install_service`); first: `s1_screens.feature::The navigation lists the registered classes` | 0 |
| Get a typed client for React | elsewhere (B7) | `tests/integration/client/test_typescript_client.py::test_the_client_runs_against_the_toy` | 0 |
| Get forms and views: the navigation | in the app | `s1_screens.feature::The navigation lists the registered classes` | 0 |
| Get forms and views: a list per class | in the app | `s1_screens.feature::Each registered class has a list` | 0 |
| Get forms and views: create, with a reference picked by typing | in the app | `s1_screens.feature::A book is created with a sequel picked by typing` | 0 |
| Get forms and views: edit and delete | in the app | `s1_screens.feature::A book is edited and deleted` | 0 |
| Get forms and views: a delete refused, naming the referrers | in the app | `s1_screens.feature::An author two books name is not deleted` | 0 |

Bespoke: 0.

## S2 Author: submits a document with an attached file in their organisation's space

| Step | Status | Test or EPIC | Bespoke lines |
|---|---|---|---|
| Sign in, land in the tenant | elsewhere | `tests/e2e/test_library.py::test_a_reader_reads_the_book_the_librarian_made` (real tokens; the app has no sign-in, a no-go) | 0 |
| Upload the file | in the app | `s2_submit.feature::A scan of a new book is uploaded` | `ScanUpload.tsx` 86: the upload page 50, `ScanContent` 24, imports and its own client 11, a blank line 1 |
| Create the document aggregate pointing at the file | in the app | `s2_submit.feature::A scan of a new book is uploaded` | in the 86 above |
| The same, in one unit of work | elsewhere | `tests/e2e/test_library.py::test_a_scan_file_is_kept_in_the_tenants_bucket_and_referenced` | 0 |
| Validate against the shape, see why if refused: the form's own check | in the app | `s2_submit.feature::A book with no label is refused` | 0 |
| Validate against the shape, see why if refused: the service's refusal | elsewhere | TC-2.3-4 to TC-2.3-6 (`form.test.tsx`, "shows the refusal for %s"), run by `tests/integration/client/test_react_layer.py::test_the_component_tests_pass` | 0 |
| A stale edit is not saved unseen (D-12) | in the app | `s2_submit.feature::Two pages edit one book` | 0 |

Bespoke: `ScanUpload.tsx` 86, plus 5 wiring lines in `main.tsx` (an import, two links, two routes).

## S3 Reviewer: comments on a paragraph, replies in a thread

| Step | Status | Test or EPIC | Bespoke lines |
|---|---|---|---|
| Post a comment on the document | in the app | `s3_discuss.feature::A reviewer comments and the librarian replies` | 0 |
| Anchor it to paragraph 2 | waits | B12 (F-P5-007) | - |
| Reply in the thread | in the app | `s3_discuss.feature::A reviewer comments and the librarian replies` | 0 |
| See only what my roles allow | elsewhere (B6) | `tests/feature/thread_routes.feature::An audience hides a comment from the thread` | 0 |

Bespoke: 0. The panel shows the text only: the author and time are not served (open issue), and the
audience is not shown in the panel (open issue).

## S4 Reviewer: approves or rejects, only while open and only if assigned

| Step | Status | Test or EPIC | Bespoke lines |
|---|---|---|---|
| Be assigned as reviewer | in the app | `s4_decide.feature::The librarian assigns a reviewer and moves the book to review` | `Assignees.tsx` 60 |
| Move to approved or rejected | in the app | `s4_decide.feature::The assigned reviewer accepts the book` | 0 |
| No move once accepted ("only while open") | in the app | `s4_decide.feature::The assigned reviewer accepts the book` | 0 |
| "Only if assigned": the screens | in the app | `s4_decide.feature::Only the assigned reviewer has a move` | 0 |
| "Only if assigned": the rule | elsewhere (B5) | `tests/feature/assignee_condition.feature::only the assignee approves through the REST route` | 0 |
| Route gate no weaker than the operation | elsewhere (DD-12 B) | `tests/unit/api/test_assignee_comments.py::test_a_write_follows_the_relation_role_at_every_check` | 0 |

Bespoke: `Assignees.tsx` 60, plus 3 wiring lines in `main.tsx` (an import, a link, a route).

## S5 Author: sees status change live, searches by text

| Step | Status | Test or EPIC | Bespoke lines |
|---|---|---|---|
| Follow changes live, cut to what I may read | in the app | `s5_live.feature::The reviewer accepts a book the librarian has open` | 0 |
| What a delete event discloses | elsewhere (B5) | `tests/feature/event_stream_access.feature::A delete the follower may not see` | 0 |
| Search by a word of the label (`label~`) | in the app | `s6_history.feature::Books are found by a word of their label` | 0 |
| Search documents by words in their text | waits | B13 (F-P5-008) | - |

Bespoke: 0.

## S6 Admin: sees who did what and when, and exports it

| Step | Status | Test or EPIC | Bespoke lines |
|---|---|---|---|
| Read the history of a document (the moves, with their comments) | in the app | `s6_history.feature::The history lists both moves, oldest first` | 0 |
| Read the general provenance of a document | waits | B12 (F-P5-012) | - |
| Query the audit across documents | waits | B9 (F-P5-002) | - |
| Export | in the app | `s6_history.feature::An administrator exports the library` | `Export.tsx` 42 |
| Dump and restore | elsewhere (B6, B7) | `tests/feature/tenant_stores.feature::A library is copied to another server by dump and restore` | 0 |

Bespoke: `Export.tsx` 42, plus 3 wiring lines in `main.tsx` (an import, a link, a route).

## S7 Reviewer: asks an assistant "what is pending for me?"

| Step | Status | Test or EPIC | Bespoke lines |
|---|---|---|---|
| The assistant connects as me | elsewhere (B8, `mcp-surface`) | `tests/feature/mcp_surface.feature::the configured agent` | 0 |
| It calls a tool that lists my assigned, open reviews | elsewhere (B8, `mcp-surface`) | `tests/feature/mcp_surface.feature::what is pending for me` | 0 |
| It sees only what I may see | elsewhere (B8, `mcp-surface`) | `tests/feature/mcp_surface.feature::hidden from the user in a listing` | 0 |

Bespoke: 0 (no screen). Moved from "waits" to "elsewhere" at the archive (2026-12-08), once B8's
stage 2 landed on develop (DD-1).

## S8 Developer: adds a field without breaking stored data or the running app

| Step | Status | Test or EPIC | Bespoke lines |
|---|---|---|---|
| Change the model, regenerate | elsewhere | `tests/generator/feature/generation.feature::A schema changed without regenerating is reported as stale` | 0 |
| Migrate stored data at start-up, tenant by tenant | elsewhere (`rp-schema-migrations`) | `tests/unit/api/test_service_migrations.py::test_start_up_migrates_the_system_database_then_sweeps_then_migrates_the_tenants` | 0 |
| The same, a failing tenant set aside | elsewhere (`rp-schema-migrations`) | `tests/unit/api/test_service_migrations.py::test_a_tenant_set_aside_is_freed_by_a_later_start_that_succeeds` | 0 |
| The React app picks up the new field | elsewhere | TC-2.3-7 (`form.test.tsx`, "shows what the served model holds, with a property the model added"), run by `tests/integration/client/test_react_layer.py::test_the_component_tests_pass` | 0 |
| The shapes are read at run time, not bundled (DEC-6) | in the app | loaded by every S1 journey; first: `s1_screens.feature::The navigation lists the registered classes` | 0 |

Bespoke: 0. A journey over a second model version was dropped by the owner (2026-12-08): S8 is
proved elsewhere, and a second toy model version was rejected by DEC-8.

## Summary

- In the app, every served step proved: S1, S2, S4. In the app with steps waiting: S3 (B12), S5 (B13), S6 (B9, B12).
- Proved elsewhere: S8 (its in-app step by component test TC-2.3-7; the journey over a second model version dropped), S7 (B8's `mcp_surface.feature`, DD-1).
- Every served step is proved: no served step lacks a test.
- Bespoke page lines: 188 (S2 `ScanUpload.tsx` 86, S4 `Assignees.tsx` 60, S6 `Export.tsx` 42), plus 11 wiring lines in `main.tsx`; S1, S3, S5, S7 and S8 needed none.
- Findings the journeys made upstream, all fixed (DD-12): A, the CURIE state hid every move; B, an assignee's comment and write refused at the gate; C, an edit form took a refetched version; D, the history showed no move comment; E, an optional move comment had no box.
- Still open (tasks.md): a file's content in `ResourceDetail`; a hook giving the provider's typed client; a workflow state's label; a reference's and a referrer's label; a comment's author and time; deprecating the synchronous `ServiceKit.authorise`.
