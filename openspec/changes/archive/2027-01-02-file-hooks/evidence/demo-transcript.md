# Demo and measurement of file-hooks, 2027-01-02

**Result: pass.** The four demo steps, the five measures and the three limits hold, and each of the
26 scenarios has a passing test. What a reader should know beside that is under "Notes".

- Commit: `3749eab73` (`develop` after the merge of PR #1420), no source file changed.
- Run by an agent that neither built nor reviewed the change. The owner did not watch it.
- Service: the toy service of the tests (`tests/toy_service.py`) on the testkit's fake store and fake
  file store. Requests went over the HTTP API inside one process, with no network socket.
- File class: a copy of the toy's `Scan` that loads its bytes as a graph, with
  `rp_derived: label description`. The fill hook counts the `owl:Class` statements into `label` and puts
  the ontology's IRI in `description`. An "edition" is a book of the toy, named by the slot `scan_of`.
- The callbacks write one line each to the log `toy.application`.

## The demo

As printed, with these cuts: `T` is the tenant's id, `F` the file's, `A` and `B` the IRIs of the two
editions; versions are cut to eight characters; `[...]` marks lines left out. A log line stands before
its answer because the callback runs before the answer is sent.

### a) Upload an ontology file of three classes

```text
LOG INFO toy.application: after_commit change=upload version=58b43d6b edition before=None

> POST /libraries/T/scans file=onto.ttl document={scan_of: A}
< 201 ETag: "58b43d6b"
<  "description": "https://example.org/onto",
<  "scan_of": "A",
<  "label": "3 classes",
<  "file_name": "onto.ttl",
<  [...]

> GET /libraries/T/scans/F
< 200 ETag: "58b43d6b"
<  "label": "3 classes",
<  [...]
same version: True | same document: True
```

### b) A document that sets the count

```text
> POST /libraries/T/scans document={scan_of: A, label: '99 classes'}
< 422 ETag: None
<  "title": "Invalid body",
<  "detail": "label is filled from the file's bytes and may not be in the document"
<  [...]

> PUT /libraries/T/scans/F {scan_of: A, label: '99 classes'}
< 422 ETag: None
<  "detail": "label is filled from the file's bytes and may not be in the document"
<  [...]
```

### c) Move the file from edition A to edition B

```text
LOG INFO toy.application: after_commit change=document version=6851fdd3 edition before=A

> PUT /libraries/T/scans/F {scan_of: B}
< 200 ETag: "6851fdd3"
<  "scan_of": "B",
<  "label": "3 classes",
<  [...]
```

### d) Delete the file

```text
LOG INFO toy.application: after_removal change=remove version=6851fdd3 removed file=onto.ttl (3 classes, edition B)

> DELETE /libraries/T/scans/F
< 204 ETag: None

> GET /libraries/T/scans/F
< 404 ETag: None
<  [...]
```

## The measures

| Measure | Result | Observed |
|---|---|---|
| M1 commits of an upload with a fill hook | pass | One commit writes the file's aggregate; it holds the filled slots and the answered version (note 1). A `GET` shows the same version and document, and the same version after a replacement of the bytes |
| M2 a document naming a filled slot | pass | 422 on the upload, the replacement of the bytes and the document change, for `label`, `description` and `label: null`; nothing stored or changed. `rp-transactions` refuses the class itself with 422 |
| M3 a document change keeps the filled slots | pass | Kept after a `PUT` and after GraphQL's `updateScan`. `ScanPatch` has the one field `scan_of`; sending `label` is refused as an unknown field |
| M4 the callback can name A | pass | `previous.scan_of` is A after the move from A to B, and B after the move back over GraphQL |
| M5 a removal reaches its callback | pass | One call with `remove` and the removed file for the HTTP `DELETE`, one for GraphQL's `deleteScan` |

## The three limits

Files are under `rdf_persistence/api/`. "Before" is the code of `3749eab73^1`, run with the same script.

| Not to be used | Result | Where, and what was observed |
|---|---|---|
| A second commit inside the service | pass | `services/file_upload.py:147-151` merges the hook's answer into the document before the bytes are put (`:187`, `:256`); the one write is `services/file_write.py:84` or `:131`. An upload makes as many store updates with a hook as without |
| A read of the store after the commit to find the earlier state | pass | `services/file_write.py:119` and `services/file_removal.py:52` read it before the write and hand it out (`:135`, `:62`); `entrypoints/kit_files.py:82-105` decodes it from memory. A removal makes the same ten store calls with a callback as without |
| A change for an application that registers nothing new | pass | `entrypoints/kit_files.py:70` returns when there is no callback; `services/file_hooks.py:44-45` default to none. Upload, replacement, document change and delete, with `after_commit` and without: answers, callback order, the five earlier slots and the kinds of store calls are identical before and after |

## The scenarios

The eight test files that carry them: 378 tests passed, none failed or skipped. All 26 scenarios of
`features/file-hooks.feature` have a passing test; none is without one.
`make check-map CHANGE=file-hooks`: passed ("scenario map in step: 9962 rows, 9719 collected tests").

## Notes

1. The store gets more than one update for an upload: two with no graph, four with one. The others stage
   the loaded graph before the commit (two) and mark the event as relayed after it (one). None writes the
   file's aggregate, and there are as many without a fill hook.
2. Two clauses are proven by a test that carries no marker of their scenario: "no previous aggregate"
   after an upload (`test_a_change_names_the_aggregate_it_left_behind`) and the read-only hint of the shape
   (`tests/generator/unit/test_ext_form_hints.py`).
3. No test counts the commits of an upload; the scenario's test compares versions. The count is from this run.
4. Not run: a real store, and a request over a network socket.
