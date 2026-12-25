# Design: api-defects-seen

> Derives from: EPIC `api-defects-seen` (`proposal.md`). DEC-1 and DEC-2 are cited, not restated.

## Context

Read and run on `develop` at `9b01d1563`. Of the characters U+0000 to U+00FF at five places of a
media type, the space at the end is the only one `parse_stream` keeps and `h11` refuses.
`install_openapi` merges the toolkit's schemas over FastAPI's by name.

## Decisions

### D-1

`_file_headers` strips the spaces at the end of the media type. DEC-2.

### D-2

`_refresh` maps `RecursionError` and `httpx.InvalidURL` too, to the same `IdentityUnavailable`. The
adapter base (`HttpAdapter.request`) stays: its other users build their own addresses.

### D-3

`own_models.rename_own_models` runs on FastAPI's document before the toolkit's components are added.
For each name both have, it finds the classes of each route in Pydantic's core schema, so a
dataclass and a `TypedDict` are found too. A class that is not the service's own takes the
module-qualified name Pydantic gives when two classes share one. Only the operations that use the
class are pointed at the new name, and not in what its `responses` and `openapi_extra` say, because
a `#/components/schemas/Problem` written there, as the toolkit's routes do, means the toolkit's.
DEC-1.

FastAPI's own names stay: when a route uses the generated `Book` and another a consumer's `Book`,
or one route takes and answers it, FastAPI lists it by module or as `Book-Input` and `Book-Output`.

A class is the service's own when its module is in `rdf_persistence` or in the generated package, or
when a registered refusal problem brings it.

## Tests

| ID | Case | Pass | Where |
|---|---|---|---|
| TC-1 | the media type `text/plain` and a space | it is kept as `text/plain` | `tests/unit/api/test_upload_parsing.py` |
| TC-2 | 100000 nested arrays; `https://idp.test:abc/keys` | `verify` raises `IdentityUnavailable` | `tests/unit/access/test_jwks.py` |
| TC-3 | an own `Problem` (model, dataclass, `TypedDict`), alone and nested | listed beside the toolkit's, whose routes are unchanged | `tests/unit/api/test_openapi.py` |
| TC-5 | an own `Problem` beside a reference written by hand; one of a webhook | the reference stays; the webhook refers to the own one | `tests/unit/api/test_openapi.py` |
| TC-4 | the generated `Book`, the toolkit's `Problem`, a registered problem | each refers to its component, none is added | `tests/unit/api/test_openapi.py` |

TC-1 to TC-3 were seen red before the fixes. TC-4 guards what works today.

## Risks

- **RISK-1 A consumer that reads the replaced component by its name finds another name.** Likelihood
  low, impact low: the schema it read was wrong. Accept; the changelog and the upgrade notes say it.
