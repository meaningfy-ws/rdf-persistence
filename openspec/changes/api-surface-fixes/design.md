# Design: api-surface-fixes

> Derives from: EPIC `api-surface-fixes` (`proposal.md`). DEC-1 and DEC-2 are cited, not restated.

## Context

Read on `develop` at `bdf8ad20c`. `_file_headers` in `api/services/multipart_stream.py` checks the
media type for control characters only; both the upload and the content replace go through it.
`JwksTokenVerifier._refresh` in `access/adapters/jwks.py` maps `ValueError`, `PyJWTError`,
`TypeError` and `AttributeError` to `IdentityUnavailable`; `_usable_keys` reads `document["keys"]`.
The impact check gave LOW for both symbols.

## Decisions

### D-1

`_file_headers` raises `InvalidBody` when the media type holds a character above U+00FF, after the
control-character check. `InvalidBody` is already answered `422`, before any byte is stored. DEC-1.

### D-2

`_refresh` maps `KeyError` too, to the same `IdentityUnavailable("the issuer's key set is
unusable")`. The keys held before stay in use, as for the other errors.

### D-3

Text only: the title of the last scenario of `write_rule_hidden_referrers.feature`, one sentence in
the `rp-access` scenario "a value probe stays blind" and one in `howto/access.adoc`. DEC-2.

## Tests

| ID | Case | Pass | Where |
|---|---|---|---|
| TC-1 | a media type with U+00FF, then with U+0100 | the first is taken, the second raises `InvalidBody` | `tests/unit/api/test_upload_parsing.py` |
| TC-2 | the key set's address answers `{"error": "busy"}` | `verify` raises `IdentityUnavailable` | `tests/unit/access/test_jwks.py` |
| TC-3 | the renamed scenario | passes unchanged under its new title | `tests/feature/test_write_rule_hidden_referrers.py` |

TC-1 (its U+0100 case) and TC-2 were seen red before the fixes.

## Risks

- **RISK-1 A client that sends such a media type now gets a `422`.** Likelihood low, impact low: its
  file could never be downloaded. Accept; the changelog says it.
