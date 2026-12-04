<!-- SECONDARY INPUT: preserved, never groomed. -->

# Q&A record of split-the-api-kit (secondary; never deleted or groomed)

The planner ran as a subagent on 2026-12-04 and could not ask the developer. The questions went
to the developer in one round through the lead. Each gives a little context, the options, one
recommendation with its reason (R-0014). Evidence: [recheck.md](recheck.md); the backlog row:
[seed.md](seed.md).

**The developer's answers (2026-12-04, through the coordinator):** option (a) for every question,
Q-B6-1 to Q-B6-8 and Q-25. Q-B6-4 confirmed explicitly: a setting `max_file_bytes`, default
100 MiB. These are the developer's answers, not the planner's assumptions; the todos the (a)
options leave stay in `tasks.md` *Open issues*.

**Q-04 of the review is not asked again:** the developer kept the 422 for a malformed prefix body
(`record-rules-and-decisions` DEC-3). Nothing is left for B6.

## Round 1 (shaping, 2026-12-04): answered by the developer

| Q | Answer | Decision it feeds |
|---|---|---|
| Q-B6-1 which capabilities get routes | (a) | DEC-6 |
| Q-B6-2 how a route family is made and declined | (a) | DEC-7 |
| Q-B6-3 the upload's form | (a) | DEC-8 |
| Q-B6-4 the upload's size ceiling | (a), 100 MiB confirmed | DEC-8 |
| Q-B6-5 the kit's shape | (a) | DEC-2 |
| Q-B6-6 `install_service`'s 23 keywords | (a) | DEC-10 |
| Q-B6-7 one port for the entrypoints | (a) | DEC-11 |
| Q-B6-8 the public name lists | (a) | DEC-10 |
| Q-25 the consumer's own routes | (a) | DEC-12 |
| Q-B6-9 who may restore a tenant over HTTP (asked after the fresh gate) | a separate role, `tenant_restorer_roles`, closed by default | DEC-15 |

Note on Q-B6-3 (a): the answer fixed the form of the upload, one multipart request. The parser
was settled after the fresh gate: the standard library's `email` parser, verified by the planner
on binary content, in place of `python-multipart` (design D-9, DEC-8). No dependency is added.

### Q-B6-1 Which library capabilities get a route?

Context: the critical finding F-P5-001 names comments and threads, assignments, file upload and
download, and tenant dump and restore. F-P1B-006 adds the tenant sweep and application data. The
sweep is an operator's start-up job; application data was dropped scope in the review
(FR-tenancy-92).

- **(a) Recommended:** threads and comments, assignees and their history, file content (upload,
  download, removal with its blobs), tenant dump and restore. The sweep and application data stay
  kit calls. Why: it closes the critical finding and the stories S2, S3, S4, S6, and adds nothing
  nobody asked for (R-0021).
- (b) (a) plus routes for the sweep and application data. One more stage; no story needs them.
- (c) Threads, comments and assignees only; files and dump in a later EPIC. Smaller, but S2 and S6
  stay broken.

### Q-B6-2 How is a route family made, and can a consumer decline it?

Context: today every route is built at start-up by the generic router from the model
(`build_router`); the bodies and OpenAPI components are generated from LinkML. Option B: contracts
generated, behaviour configured at run time. A consumer route repeating a toolkit route's method and
path already stops `install_service` (`workflow-route-control` DEC-3), and `declined_moves` leaves
out one route (the move).

- **(a) Recommended:** the generic router mounts each family at start-up where the model declares
  it (threads on every served aggregate, assignees where the class's workflow is assignable, file
  content where the class has the `StoredFile` mixin, dump and restore on the tenants); request
  and response bodies are LinkML classes in `rp_api_entrypoints.yaml`, generated; a new
  `install_service` keyword `declined_routes` names whole families to leave out. Why: it is how
  routes are made today, it follows option B, and a consumer with its own routes keeps them by one
  word.
  Preview: `install_service(app, ..., declined_routes={"files", "tenant-dump"})`.
- (b) Generated route code per class by `make generate`. Against option B (routes are behaviour)
  and the generic router.
- (c) Every family off unless a setting turns it on. Safer for an unknown consumer, but a new
  consumer gets half the collaboration missing again by default.

### Q-B6-3 What does a file upload look like?

Context: a file class is the consumer's own class with the `StoredFile` mixin; it may carry other
required slots. No upload exists today; FastAPI parses multipart only with `python-multipart`, not
installed.

- **(a) Recommended:** one `multipart/form-data` POST to the file class's collection: a part
  `file` (the bytes) and a part `document` (the JSON body of the class's other slots); the service
  fills the `StoredFile` slots (name, media type, size, SHA-256, time, uploader, key), puts the
  blob, then creates the aggregate; `PUT` on the member replaces the content the same way. Adds
  `python-multipart`, FastAPI's own choice (P-0008). Why: one request, the service computes what
  a client could forge, and the consumer's own slots fit.
  Preview: `curl -F file=@report.pdf -F 'document={"title":"Q3"};type=application/json' …/reports`.
- (b) Raw bytes as the body, name from `Content-Disposition`; refused at start-up for a file class
  with any other required slot. No new dependency; most real file classes would be refused.
- (c) Download and removal only; upload stays the consumer's. S2 stays broken.

### Q-B6-4 How large may an uploaded file be?

Context: `max_body_bytes` (1 MiB) bounds JSON bodies; `max_restore_bytes` (1 GiB) bounds a
restore. Settings are deployment values in the generated settings (P-0009).

- **(a) Recommended:** a new setting `max_file_bytes` in `ServiceSettings`, default 104857600
  (100 MiB; proposed by the planner, confirmed by the developer); a larger upload is 413. Why: files are
  not JSON bodies; a deployment sets its own bound.
- (b) Reuse `max_body_bytes`. 1 MiB is too small for most files.
- (c) No bound. A denial of service by one request.

### Q-B6-5 What shape does the split kit take?

Context: `ServiceKit` is the composition root and a façade of 30 operations (F-P1B-001); 79 test
files and the consumer call its methods and read its 32 public attributes. B4 kept `Session` as a
face that delegates.

- **(a) Recommended:** `ServiceKit` stays the face: every public method and attribute stays with
  its signature and docstring; the bodies move to parts (events, access, tenant admin, files,
  lookup, collaboration), each a class in its own module, built in `__init__`. Why: no consumer
  change, the pattern B4 set, and B5's names (`checked_session`, `caller_of`, ...) stay where B5
  put them.
- (b) Per-concern façades exposed as attributes (`kit.tenants.dump(...)`), old methods deprecated
  then removed. The finding's ideal, but every consumer call site changes, for no new behaviour.

### Q-B6-6 `install_service`'s 23 keywords (F-P1B-003)

Context: `install_service` takes 23 keywords, `ServiceKit.__init__` repeats 21. Grouping them
breaks every consumer's composition root; B10 (the generator boundary) may move what is configured.

- **(a) Recommended:** unchanged here (B6 adds one, `declined_routes`); a todo for after B10.
  Why: a breaking change with no user value now, and B10 may change the grouping.
- (b) Group the hooks and ports into one `KitWiring` dataclass, the old keywords deprecated.

### Q-B6-7 One port for the entrypoints (F-P1B-008, the port half of F-P7-016)

Context: the entrypoints import 39 names from `persistence.services`, 20 from
`collaboration.services` and more. The review proposes routing them through `api/services` use
cases and testing the router on a port contract.

- **(a) Recommended:** the new route modules of B6 call only `ServiceKit` and `api/services`, held
  by a new import-linter contract; the existing imports stay, a todo. Why: no new debt, and the
  full port is a redesign of every route, beyond a split.
- (b) Every entrypoint through `api/services`, contracted, router tests on the port. Two more
  stages; VERY LARGE.

### Q-B6-8 The public name lists (F-P7-012)

Context: the root package's names are in three hand lists (`_LAZY_MODULES`, `__all__`,
`INDEXED_NAMES` in a test, 228 cases). It is the root package, not the API kit.

- **(a) Recommended:** out of B6; a todo for the reference EPIC that generates the API reference
  from code. Why: B6 already has five stages; the lists change nothing at the API kit.
- (b) In B6 stage 2: `INDEXED_NAMES` read from `__all__`, one test that `__all__` equals the
  eager names plus `_LAZY_MODULES`.

### Q-25 The first consumer's own routes for comments, files and dump

Context: the review says the first consumer holds its own file and review routes (unverified,
Q-25). With B6, the toolkit serves routes for the same features; a consumer route at the same
method and path stops `install_service` at start-up.

- **(a) Recommended:** before stage 4, the lead reads the consumer at its pin and lists its routes
  that the new families would repeat or replace; the toolkit's paths do not move for it; the
  consumer either declines a family (Q-B6-2) or drops its route in its own change, which names this
  change id (D-12). Why: the collision is loud, not silent, and the choice stays with the consumer.
- (b) Accept "unverified" and let the consumer find out at upgrade.

### Q-B6-9 Who may restore a tenant over HTTP?

Context: a restore creates a tenant from an archive and writes its state as it was dumped,
checking neither shapes nor workflow rules (`kit.py:671-675`). The planned route reused B1's
tenant-create rule (`tenant_creator_roles`).

**The developer's answer (2026-12-04):** restore needs a separate role. A new setting
`tenant_restorer_roles`, closed by default like `tenant_creator_roles`, because restore writes
unvalidated state. Recorded as DEC-15.
