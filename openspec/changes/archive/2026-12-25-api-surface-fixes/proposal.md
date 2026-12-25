<!-- Parent: finding F6 of issue #1112, finding F8 of issue #1235, issue #742. Code read on develop at
     bdf8ad20c. -->

# EPIC: fix three small defects of the API surface

## Appetite

**TINY.** Two one-line fixes and one correction of text. One stage, one PR, one commit per fix.

## Why

- **F6 of #1112** A file uploaded with a media type that holds a character above U+00FF is stored,
  and every download of it then fails with a 500: a header is sent in latin-1.
- **F8 of #1235** An identity provider that answers JSON without `keys` makes the token verifier
  raise a bare `KeyError`, so the request fails with a 500 and not as "identity unavailable".
- **#742** A scenario title says that guessing a hidden aggregate's unique value "tells nothing".
  The refusal of the write tells that some aggregate holds the value.

## Solution outline

- The upload parser refuses such a media type as it refuses one with a control character: `422`,
  nothing stored.
- The verifier reads an answer without `keys` as an unusable key set.
- The scenario title, the `rp-access` spec and the how-to page say what a unique key reveals.

## Key decisions

- **DEC-1** Refuse the upload (the order of 2026-12-25: "Refuse such an upload cleanly").
  *Rejected:* encode the media type at the download (files stored before the fix would download,
  but the answer would name a type nobody sent).
- **DEC-2** A tenant-wide unique key may reveal that some hidden aggregate holds the value; it never
  says which one. Accepted by the owner on #742 on 2026-12-25. *Rejected:* a refusal that hides the
  conflict.

## No-gos

- A repair of the files already stored with such a media type.
- The other findings of #1112 and #1235, which stay open.
- Any behaviour change for #742.

---

## What Changes

- `rdf_persistence/api/services/multipart_stream.py`: the check of the file's media type.
- `rdf_persistence/access/adapters/jwks.py`: the errors that mean an unusable key set.
- The scenario title, two how-to pages, the changelog and the roadmap.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-service-api`: the media type an upload may carry.
- `rp-identity`: a provider's answer without a key set.
- `rp-access`: what a tenant-wide unique key reveals.

## Impact

An upload that was stored and could never be downloaded is now refused with `422`. No public name
or signature changes.
