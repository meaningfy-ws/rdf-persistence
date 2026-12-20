# Acceptance report: file-routes-per-class

Written by the lead, 2026-12-20, for the change `openspec/changes/file-routes-per-class`.

## 1. In short

A service that stores files used to take the toolkit's file routes all or nothing: one switch
removed them for every kind of file, one size limit covered all of them, nothing could check a
file's bytes before they were stored, and an upload sat in memory about eight and a half times its
size while it was read. The toolkit now lets a service take the routes for some kinds of file and
serve others itself, set a size limit and a media type rule per kind, check the bytes before they
are stored, load an RDF file as the record's graph, run a callback after the commit, and change a
file's description without sending its bytes again. Uploads and the tenant dump are streamed
and cleaned up when cancelled.

## 2. What was done

- **Stage 1, adopt per class** ([#1067](https://github.com/meaningfy-ws/rdf-persistence/pull/1067)):
  `declined_file_classes`, the `rp_max_file_bytes` class annotation, and `PUT {member}` to replace a
  file's document and keep its bytes.
- **Stage 2, checks and effects** ([#1096](https://github.com/meaningfy-ws/rdf-persistence/pull/1096)):
  file validators that see name, media type and bytes; the media type taken from the extension; the
  graph load (`rp_load_as_graph`); the after-commit callback; a read-only accessor so a record's
  validator can read a file it names.
- **Stage 3, bounded and hardened** ([#1111](https://github.com/meaningfy-ws/rdf-persistence/pull/1111)):
  a streaming multipart parse and file store (`write_from`, `read_into`), the dump off the event loop,
  cancelled uploads cleaned up, shared helpers, and `write_planned` shared with the transaction route.
  This is a breaking change, announced as `feat!` with upgrade notes.

## 3. How it was done

Behaviour that belongs to a kind of file is a class annotation read at start-up; the choice to serve
a route is a kit argument; validators and callbacks are code registered on the kit. Each stage was
built test-first, reviewed, and gated locally (`make check-all`, and `make test-containers` for the
streaming store: 13369 and 481 tests passed on the last stage).

## 4. Decisions to vet

- **Stage 3 public-interface changes** (`kit.content` takes a sink, `kit.restore_tenant` takes
  `store`; planned by RISK-2, in the upgrade notes). Consequence: a consumer that calls these
  directly must adapt. Recommendation: accept.
- **Quoted-printable uploads are refused** (the streaming parser does not decode them).
  Recommendation: accept.
- **Findings under the floor** (stage 2's W1 to W4 were fixed; the rest of stage 3's, and the limit
  on a bytes replace, are in issue #1112). Recommendation: accept; none loses data.

## 5. Demo and assessment

The change defines no success measure of its own; this report takes the proposal's solution outline
and the four spec deltas as the criteria. Appetite is LARGE, so the demo is offered, not required. On
2026-12-20, on `develop` at `34170fdd7`, the lead ran `uv run pytest` over the file feature files and
the unit tests of the routes, validators, graph load, callbacks, streaming and fake store:
**271 passed**. `make check-map CHANGE=file-routes-per-class` passed (every scenario of the specs is
named by a test).

| Criterion | Result |
|---|---|
| Decline the file routes for some classes only; per-class byte limit | pass |
| A validator sees name, media type and bytes before they are stored | pass |
| Media type from the extension; an RDF class loads as the aggregate's graph | pass |
| An after-commit callback runs once, in-process | pass |
| A document-only `PUT {member}` keeps the bytes and the digest | pass |
| Streaming store and parse; dump off the event loop; cancelled uploads cleaned up | pass |
| Shared helpers and `write_planned`; a read stopped early (#948) | pass |
| No-gos kept (no scanning, no job runner, dump format unchanged, no chunked uploads) | pass |

## 6. Measurements

No measure defined by the PLAN. The memory bound is covered by `tests/unit/api/test_upload_memory.py`
(in the 271).

## 7. Left open

- Issue #1112 holds the findings under the floor; it blocks nothing.
- Not re-run in this session: the container lane and the full suite; their evidence is stage 3's
  recorded gates.

## 8. Your answer

Reply `accept file-routes-per-class` or `reject file-routes-per-class: <what is wrong>`.
