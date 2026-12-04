<!-- verbatim from meaningfy-ws/rdf-persistence #693, read 2026-12-02 -->
# #693 fix: a subclass created through its parent's route is addressed where it cannot be read

A subclass with a path of its own, created through its parent's route, is addressed where it cannot be read.

**Seen:** in the toy, `StudyShelf` (is_a `Shelf`, `rp_path: study-shelves`). A create through `POST …/shelves` with `"type": "StudyShelf"` is accepted (the route's family holds the subclass), and the IRI is minted under the `shelves` path. Its address, in `…/collections`, `…/referrers` and the `in-use` problem, is `study-shelves/<id>` (`located` → `served_root`: the subclass's own path), and `GET …/study-shelves/<id>` answers 404 under the nested IRI policy, since it asks `…/study-shelves/<id>`.

**Not new:** before `review-floor-sweep`, `located` already gave a served subclass its own path; the change kept it (design D-21, `openspec/changes/archive/2026-12-02-review-floor-sweep/design.md`). The feature tests create a study shelf through its own route.

**Options to decide:** refuse a create of a served subclass through its parent's route (it has its own); or mint the IRI with the subclass's own path wherever it is created; or address the aggregate by the path its IRI was minted with. Each changes a route's answer, so it needs a requirement and a scenario.

