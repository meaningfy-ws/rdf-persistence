"""The kinds of problem (PD-15): each with its fixed type slug, title and status, and the error that becomes it."""

import re
from http import HTTPStatus

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ProblemKind, ProblemSlug
from rdf_persistence.core.domain import exceptions as errors
from rdf_persistence.core.domain.exceptions import PersistenceError

# The fixed title and status of each kind of problem; the slugs are those of the generated ``ProblemSlug``.
_ROWS = {
    ProblemSlug.INVALID_TOKEN: ("Invalid token", HTTPStatus.UNAUTHORIZED),
    ProblemSlug.FORBIDDEN: ("Forbidden", HTTPStatus.FORBIDDEN),
    ProblemSlug.NOT_FOUND: ("Not found", HTTPStatus.NOT_FOUND),
    ProblemSlug.CONFLICT: ("Version conflict", HTTPStatus.CONFLICT),
    ProblemSlug.KEY_CONFLICT: ("Key conflict", HTTPStatus.CONFLICT),
    ProblemSlug.REFUSED: ("Refused", HTTPStatus.CONFLICT),
    ProblemSlug.IN_USE: ("In use", HTTPStatus.CONFLICT),
    ProblemSlug.PRECONDITION_REQUIRED: ("Precondition required", HTTPStatus.PRECONDITION_REQUIRED),
    ProblemSlug.INVALID_BODY: ("Invalid body", HTTPStatus.UNPROCESSABLE_ENTITY),
    ProblemSlug.NOT_ACCEPTABLE: ("Not acceptable", HTTPStatus.NOT_ACCEPTABLE),
    ProblemSlug.UNSUPPORTED_MEDIA_TYPE: (
        "Unsupported media type",
        HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
    ),
    ProblemSlug.BAD_QUERY: ("Bad query", HTTPStatus.BAD_REQUEST),
    ProblemSlug.UNAVAILABLE: ("Service unavailable", HTTPStatus.SERVICE_UNAVAILABLE),
    ProblemSlug.TENANT_BEHIND: ("Tenant behind its schema", HTTPStatus.SERVICE_UNAVAILABLE),
    ProblemSlug.PAYLOAD_TOO_LARGE: ("Payload too large", HTTPStatus.REQUEST_ENTITY_TOO_LARGE),
    ProblemSlug.METHOD_NOT_ALLOWED: ("Method not allowed", HTTPStatus.METHOD_NOT_ALLOWED),
    ProblemSlug.INTERNAL_ERROR: ("Internal error", HTTPStatus.INTERNAL_SERVER_ERROR),
    ProblemSlug.INVALID_PREFIX_DECLARATION: (
        "Invalid prefix declaration",
        HTTPStatus.UNPROCESSABLE_ENTITY,
    ),
    ProblemSlug.PREFIX_TAKEN: ("Prefix taken", HTTPStatus.CONFLICT),
}


def _kind(slug: ProblemSlug) -> ProblemKind:
    title, status = _ROWS[slug]
    return ProblemKind(slug=slug.value.replace("_", "-"), title=title, status=status.value)


INVALID_TOKEN = _kind(ProblemSlug.INVALID_TOKEN)
FORBIDDEN = _kind(ProblemSlug.FORBIDDEN)
NOT_FOUND = _kind(ProblemSlug.NOT_FOUND)
CONFLICT = _kind(ProblemSlug.CONFLICT)
KEY_CONFLICT = _kind(ProblemSlug.KEY_CONFLICT)
REFUSED = _kind(ProblemSlug.REFUSED)
IN_USE = _kind(ProblemSlug.IN_USE)
PRECONDITION_REQUIRED = _kind(ProblemSlug.PRECONDITION_REQUIRED)
INVALID_BODY = _kind(ProblemSlug.INVALID_BODY)
NOT_ACCEPTABLE = _kind(ProblemSlug.NOT_ACCEPTABLE)
UNSUPPORTED_MEDIA_TYPE = _kind(ProblemSlug.UNSUPPORTED_MEDIA_TYPE)
BAD_QUERY = _kind(ProblemSlug.BAD_QUERY)
UNAVAILABLE = _kind(ProblemSlug.UNAVAILABLE)
TENANT_BEHIND = _kind(ProblemSlug.TENANT_BEHIND)
PAYLOAD_TOO_LARGE = _kind(ProblemSlug.PAYLOAD_TOO_LARGE)
METHOD_NOT_ALLOWED = _kind(ProblemSlug.METHOD_NOT_ALLOWED)
INTERNAL_ERROR = _kind(ProblemSlug.INTERNAL_ERROR)
INVALID_PREFIX_DECLARATION = _kind(ProblemSlug.INVALID_PREFIX_DECLARATION)
PREFIX_TAKEN = _kind(ProblemSlug.PREFIX_TAKEN)

KINDS = tuple(_kind(slug) for slug in ProblemSlug)
# The error matrix: each error class of the toolkit and the problem it becomes. The base class has
# no row, so an error added without one stays a 500 until it gets its own (a test lists the gaps).
ERROR_KINDS: tuple[tuple[type[PersistenceError], ProblemKind], ...] = (
    (errors.InvalidToken, INVALID_TOKEN),
    (errors.Forbidden, FORBIDDEN),
    (errors.NotFound, NOT_FOUND),
    (errors.DatabaseGone, NOT_FOUND),
    (errors.TenantGone, NOT_FOUND),
    (errors.Refused, REFUSED),  # found through the class first, so it wins over its base
    (errors.Conflict, CONFLICT),
    (errors.PrefixTaken, PREFIX_TAKEN),  # above its base, KeyConflict
    (errors.KeyConflict, KEY_CONFLICT),  # found through the class first, so it wins over its base
    (errors.InUse, IN_USE),  # likewise
    (errors.PreconditionRequired, PRECONDITION_REQUIRED),
    (errors.InvalidPrefixDeclaration, INVALID_PREFIX_DECLARATION),  # above its base, InvalidBody
    (errors.InvalidBody, INVALID_BODY),
    (errors.InvalidGraph, INVALID_BODY),
    (errors.InvalidGrant, INVALID_BODY),
    (errors.UnknownRole, INVALID_BODY),
    (errors.InvalidIri, INVALID_BODY),
    (errors.NotAcceptable, NOT_ACCEPTABLE),
    (errors.UnsupportedMediaType, UNSUPPORTED_MEDIA_TYPE),
    (errors.BadQuery, BAD_QUERY),
    # caller input that SPARQL cannot carry is refused earlier (BadQuery, InvalidBody); one that gets here is ours
    (errors.SparqlError, INTERNAL_ERROR),
    (errors.StoredDataInvalid, INTERNAL_ERROR),
    (errors.MessageLimitExceeded, INTERNAL_ERROR),  # a loop of the application's own handlers
    (
        errors.IriPolicyChanged,
        UNAVAILABLE,
    ),  # raised at start-up; a service that kept going would mint IRIs by the wrong policy
    (errors.PayloadTooLarge, PAYLOAD_TOO_LARGE),
    (
        errors.CommitTooLarge,
        PAYLOAD_TOO_LARGE,
    ),  # a request asked for more roots than one commit takes
    (errors.StoreUnavailable, UNAVAILABLE),
    (errors.IdentityUnavailable, UNAVAILABLE),
    (
        errors.InvalidRoleDefinition,
        UNAVAILABLE,
    ),  # raised at start-up; a service that kept going would be unusable
    (errors.InvalidWorkflow, UNAVAILABLE),  # raised at start-up, for the same reason
    (errors.InvalidMigration, UNAVAILABLE),  # raised at start-up, for the same reason
    (errors.MigrationFailed, UNAVAILABLE),  # raised at start-up, for the same reason
    (errors.TenantBehind, TENANT_BEHIND),
    (errors.StoreNotWired, INTERNAL_ERROR),
    (errors.IdentityNotWired, INTERNAL_ERROR),  # the kit was built without an identity: our wiring
    (errors.RuleRefusal, INTERNAL_ERROR),  # the fallback; a registered refusal is answered as built
)
# The statuses the framework raises on its own, which have a kind of their own.
_OF_THE_FRAMEWORK = {
    HTTPStatus.NOT_FOUND.value: NOT_FOUND,
    HTTPStatus.METHOD_NOT_ALLOWED.value: METHOD_NOT_ALLOWED,
}


def kind_of(error: BaseException) -> ProblemKind | None:
    """The problem kind of ``error``, found through its class and then its ancestors; None if unmapped."""
    for cls in type(error).__mro__:
        for mapped, kind in ERROR_KINDS:
            if cls is mapped:
                return kind
    return None


def status_kind(status: int) -> ProblemKind:
    """The problem kind of an HTTP status the toolkit has no kind for: its slug and title are the status phrase."""
    if status in _OF_THE_FRAMEWORK:
        return _OF_THE_FRAMEWORK[status]
    try:
        phrase = HTTPStatus(status).phrase
    except ValueError:
        return INTERNAL_ERROR
    return ProblemKind(
        slug=re.sub(r"[^a-z]+", "-", phrase.lower().replace("'", "")).strip("-"),
        title=phrase,
        status=status,
    )
