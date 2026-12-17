<!-- Parents: openspec/specs/rp-file-store, openspec/specs/rp-service-api (the files family).
     Seeds: inputs/seed.md and inputs/issues/. -->

# EPIC: File routes a consumer can adopt class by class

> **Status 2026-12-18 (portfolio review):** stage 1 is delivered (#1067). Stages 2 and 3 are open
> and wait for nothing. Issue #1053 (the restore upload off the event loop) is this change's: task
> 3.4 already covers it. `robustness-at-run-time`, named in the design, is archived (2026-12-09).

> Shaped 2026-12-08 by the coordinator from #980 (the consumer's six gaps), with #753, #947 and #948
> folded in because they change the same file code. Every DEC is the coordinator's choice; the owner
> may overrule any at the PLAN's sign-off. Not planned: the PLAN is derived in its own session.

**Golden-thread parent:** `rp-file-store` and the `files` family of `rp-service-api` (served by
`split-the-api-kit` stage 5).

## Appetite

**LARGE** (3 stages). Several related capabilities of one family: per-class configuration, checks
on the bytes, a graph load, an after-commit hook, and the memory bounds the family still lacks.

## Why

The `files` family is all-or-nothing. `declined_routes={"files"}` removes it on every `StoredFile`
class, and `max_file_bytes` is one setting.
- A consumer that serves one file class itself (an upload that starts a job, an RDF file loaded as a
  graph) cannot take the toolkit's routes for the others (#980).
- Validators never see the bytes (#753, #980.3).
- An upload holds about 8.5 times the file in memory while it is parsed (#947).
- Stage 5's review left drifting helpers and untested branches in the same code (#948).

## Solution outline

- **Stage 1: adopt per class.** A consumer declines the family for some classes only, sets a byte
  limit per class, and changes a file's document without re-sending its bytes (#980.1, .2, .6).
- **Stage 2: checks and effects.** For each class:
  - a validator sees the name, the media type and the bytes before they are stored (#980.3, #753);
  - the media type can come from the file name's extension (#980.3);
  - an RDF class loads its bytes as the aggregate's loaded graph (#980.4);
  - a callback runs after the commit (#980.5).
- **Stage 3: bounded and hardened.** A streaming `FileStore` port, the dump off the event loop, and
  cancelled uploads cleaned up (#947). Shared helpers and the untested branches (#948).

## Key decisions

- **DEC-1: model data where it is behaviour of the class.** The per-class limit, the media type
  taken from the extension and the graph load are class annotations (`rp_max_file_bytes`,
  `rp_media_type_from_extension`, `rp_load_as_graph`), read at start-up. This follows AGENTS.md
  Principle 2: configure behaviour, derived from the model. A missing annotation falls back to
  today's setting and behaviour.
  - Rejected: kit arguments per class. They duplicate the model in code.
- **DEC-2: the decline is a deployment choice.** `declined_file_classes` is a kit argument, as
  `declined_moves` is for moves.
  - Rejected: an annotation. Whether a service serves a route is not a property of the model.
- **DEC-3: validators and hooks are code on the kit.** `file_validators` and `after_commit` per
  class are registered the way `delete_rules` are. A validator may only refuse.
  - The after-commit callback is in-process and runs at most once. Durable work goes through the
    activity relay, which the docs name as the path for it.
- **DEC-4 (#753): validators read files through the reader.** An aggregate validator reads a
  referenced stored file through a read-only accessor on the reader, bounded by the class limit.
  - Rejected: putting the tenant in the validator's context. It hands over more than the check
    needs.
- **DEC-5 (#980.6): a document-only change.** `PUT {member}` on a file class replaces the
  document and keeps the bytes and their digest. It is under `If-Match`, like every write.
  `PUT {member}`: the owner, 2026-12-08, Q-2; was `PATCH`.
- **DEC-6: stage 3 keeps stage 2's validator contract.** The validator receives bytes up to the
  class limit. A streaming port reads at most that much for it.

## Rabbit-holes

- **Content checks are the consumer's.** A DOCTYPE refusal or a SPARQL parse belongs in the
  consumer's validator. The toolkit ships no file-content checkers beyond the RDF graph load.
- **A replace must not leave a stale loaded graph.** The graph load and the bytes commit in one
  transaction or not at all.
- **Stage 3 changes the `FileStore` port.** Both adapters (S3-compatible, memory) move together.
  `make test-containers` is required.

## No-gos

- No virus scanning and no file-type sniffing beyond the extension.
- No job runner: the after-commit hook only calls the consumer's callback.
- No change to the dump format.
- No resumable or chunked uploads.

---

## What Changes

- The kit gains `declined_file_classes`, `file_validators` and `after_commit`.
- Three class annotations: `rp_max_file_bytes`, `rp_media_type_from_extension`, `rp_load_as_graph`.
- `PUT {member}` for file classes (DEC-5).
- The validator's file accessor.
- A streaming `FileStore` port; the dump off the event loop.
- The toolkit's routes found by identity; one shared in-process write, `write_planned` (Q-3).
- The docs: the how-to's "Files" section and the reference rows.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-file-store`: per-class limits, checks, the graph load and the streaming port.
- `rp-service-api`: the per-class decline and the document-only change; the toolkit's routes found
  by identity; the kit's in-process write shared with the transaction route (Q-3); the dump's file
  name and the dump and restore buffers.
- `rp-metamodel`: the three annotations.
- `rp-catalogue`: a read stopped early (#948, folded into stage 3 by the owner, 2026-12-08, Q-3).

## Impact

Code: `api/entrypoints/file_routes.py` and `kit_files.py`; `api/services/file_upload.py` and
`multipart_upload.py`; the `FileStore` port and its adapters; the generator's annotation checks;
`api/entrypoints/kit_writes.py` and `transaction_routes.py` (Q-3); the tenant dump and restore
routes. (Capabilities and Impact brought up to Q-3 on 2026-12-09; the bet is unchanged.)
For the consumer, it adopts the family for the classes it wants (#980's "done when").
Position: after `split-the-themes` is decided, or it rebases on it; it does not wait for it.
