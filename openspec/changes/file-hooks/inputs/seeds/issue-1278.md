<!-- SECONDARY INPUT: issue 1278 of meaningfy-ws/rdf-persistence, as read on 2026-12-29. Verbatim. Never groomed. -->

# Files: set slots derived from a file's content in the upload's own commit

**What happens (v0.42.1).** A file class can be loaded as a graph on upload (`rp_load_as_graph: true`), but nothing lets a consumer set slots of the aggregate from what the file holds in the same commit:

- a `file_validators` rule may only refuse, and must answer `None`;
- a write transformer and an aggregate validator see the document, not the bytes of an upload that is not committed yet;
- `after_commit` runs once the aggregate is stored, and `FileCommit` carries neither the content nor the loaded graph.

**What a consumer needs.** An ontology file whose record says how many classes and properties it declares, its ontology IRI and its `owl:imports`, so that a list of files can show them without reading each graph.

**Today.** The consumer writes them in a second commit from an `after_commit` callback. That has three costs:

1. the `ETag` the upload answered is stale at once, so a client that goes on with it gets `409`;
2. a reader can see the file without its derived slots, and it stays so when the second commit fails;
3. the derived slots are ordinary client slots: a document may send them, and a document change that leaves them out clears them until the callback writes them again.

**Proposal.** A third hook per file class beside `file_validators` and `after_commit`, for example `file_slots={"CatalogueFile": [describe]}`, called with the name, the media type, the content and, for a class with `rp_load_as_graph`, the parsed graph. It answers a mapping of slot to value that the service sets on the aggregate before the write. The slots it may set are declared once and are refused in a `document`, as `sha256` is, and a document change keeps their stored values.

**Done when** an upload to such a class stores the derived slots in its one commit, the answered `ETag` is the stored version, a `document` naming one of the slots is refused with `422`, and a document change keeps them.

