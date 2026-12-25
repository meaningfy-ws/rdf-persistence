<!-- Parent: issues #1256, #1257 and #1258, seen while `api-surface-fixes` was built. Code read on
     develop at 9b01d1563. -->

# EPIC: fix three defects seen during the API fixes

## Appetite

**TINY.** Two one-line fixes and one small module. One stage, one PR.

## Why

- **#1256** A file whose media type ends in a space is stored, and the HTTP server then refuses that
  media type as a header of the download.
- **#1257** A key set nested too deeply, or a discovered `jwks_uri` that is no URL, makes the token
  verifier raise `RecursionError` or `httpx.InvalidURL`, not "identity unavailable".
- **#1258** A model of a consumer's own route named like a toolkit component is replaced by the
  toolkit's schema in the OpenAPI document, in silence.

## Solution outline

- The upload parser drops the space.
- The verifier reads both answers as an unusable key set.
- The document lists the consumer's model under its name with its module.

## Key decisions

- **DEC-1** Keep both schemas (the coordinator, 2026-12-25: "Option 1, keep both, in this pull
  request"). *Rejected:* refuse the name at start-up (a consumer that starts today would stop, and
  each component a later release adds could stop another); only log a warning (the document stays
  wrong).
- **DEC-2** Drop the space rather than refuse the upload: it means nothing in HTTP (RFC 9110, 5.5).

## No-gos

- A repair of the files already stored with such a media type.
- #1246, #1247 and #1248.

---

## What Changes

- `rdf_persistence/api/services/multipart_stream.py`: the media type of the `file` part.
- `rdf_persistence/access/adapters/jwks.py`: the errors that mean an unusable key set.
- `rdf_persistence/api/entrypoints/own_models.py` (new), called by `openapi.py`.
- Three docs pages and the changelog.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-service-api`: a media type that ends in a space; the consumer's own models in the document.
- `rp-identity`: a key set that cannot be read.

## Impact

The type name changes in the document for a consumer's model that has a component's name; a client
generated from the document is regenerated. No public Python name or signature changes.
