# #980 Files: make the file routes adoptable class by class (decline per class, limits, checks, graph load, after-commit, metadata change)
A consumer that serves several `StoredFile` classes cannot take the toolkit's `files` family for
some and keep its own for others (`howto/serve-collaboration-routes.adoc` at v0.40.0, § "Files",
line 151, and § "Decline a family", line 269). Six gaps stand between them; they gate one adoption,
so they are one issue. None changed in 0.40.0.

1. **Decline per class.** `declined_routes={"files"}` removes the routes on every `StoredFile` class
   (`rdf_persistence/api/entrypoints/file_routes.py:200`). A consumer that serves one file class
   itself (for example an upload that starts a job) cannot take the toolkit's routes for the
   others: not declining stops start-up, and the job class gets an upload route that creates the
   record with no job. Ask: a per-class decline, as `declined_moves` does for moves.
2. **A limit per class.** `max_file_bytes` is one service setting
   (`rdf_persistence/api/services/file_upload.py:48-51`). A consumer may allow, say, 50 MiB for most
   files and 20 MiB for RDF files it loads as graphs. Ask: a per-class limit (for example an
   annotation), falling back to the setting, refused unread on `Content-Length` and while received.
3. **A content check that sees the bytes.** Aggregate validators see the document, not the bytes
   (`rdf_persistence/collaboration/services/aggregate_validators.py:113-116`), and the stored
   `media_type` is the part's own `Content-Type`. A consumer may refuse an XML with a DOCTYPE, or a
   SPARQL query or JSON that does not parse, and derive the media type from the file name's
   extension, never the client's. Ask: a per-class file validator `(name, media_type, bytes)` run
   before the bytes are stored, and an option to take the media type from the extension.
4. **Load an RDF file as a graph.** Upload and replace write no loaded graph; a replace through the
   toolkit would leave an earlier loaded graph stale. Ask: a class annotation making upload and
   replace load the bytes as the aggregate's loaded graph (`Session.load_graph`), refusing bytes that
   do not parse.
5. **An after-commit hook.** A consumer may need to start work (a job event) after an upload, a
   replace or a version change commits. The toolkit's only commit fan-out is the in-process SSE hub
   (`rdf_persistence/events/services/event_hub.py:1-6`). Ask: a per-class after-commit callback, or a
   documented way for a worker to consume the activity relay.
6. **Change the document without the bytes.** For a `StoredFile` class the generic replace is not
   mounted, and `PUT {member}/content` needs the bytes again. Ask: `PUT {member}` (or `PATCH`) for a
   file class that replaces the document and keeps the file.

**Done when** a consumer takes the toolkit's file routes for the classes it wants, with its own
limits, checks, graph load and job start, and keeps its own routes for the rest.

Requested for 0.41.0. Re-checked against v0.40.0: not addressed.

