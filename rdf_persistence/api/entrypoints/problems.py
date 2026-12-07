"""Problem responses (RFC 9457): every toolkit error becomes one, with a fixed type and title (PD-15).

The type of a problem is ``{base}problems/{slug}``. The text of an error reaches the caller only for
the statuses that say what to fix in the request (400, 406, 413, 415, 422, 428); a refusal (401, 403,
404, 409), an outage or a fault of the service (5xx) carries none, so an answer never tells an
outsider what exists or where the store is. Errors of the framework (an unknown path, a method the
route lacks) and of the consumer's own routes are problems too.
"""

import logging
import re
from collections.abc import Callable, Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ValidationError
from starlette.exceptions import HTTPException

from rdf_persistence.api.entrypoints.auth import BEARER_SCHEME
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    InUseProblem,
    PrefixProblem,
    Problem,
    ProblemKind,
    ProblemSlug,
)
from rdf_persistence.api.entrypoints.negotiation import OPERATION_INDEX
from rdf_persistence.collaboration.services.referrer_naming import referrer_item
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain import exceptions as errors
from rdf_persistence.core.domain.exceptions import PersistenceError
from rdf_persistence.core.domain.media import PROBLEM_JSON
from rdf_persistence.persistence.services.decoding import error_text

WWW_AUTHENTICATE = "WWW-Authenticate"
BEARER = BEARER_SCHEME.capitalize()
PROBLEMS_PATH = "problems/"

log = logging.getLogger(__name__)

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
# The statuses a rule's own problem may have.
_REFUSAL_STATUSES = frozenset({HTTPStatus.CONFLICT, HTTPStatus.UNPROCESSABLE_ENTITY})
# The statuses the framework raises on its own, which have a kind of their own.
_OF_THE_FRAMEWORK = {
    HTTPStatus.NOT_FOUND.value: NOT_FOUND,
    HTTPStatus.METHOD_NOT_ALLOWED.value: METHOD_NOT_ALLOWED,
}
# What the caller may read of the error: only where the text tells it what to fix.
_EXPLAINED = frozenset(
    {
        HTTPStatus.BAD_REQUEST,
        HTTPStatus.NOT_ACCEPTABLE,
        HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
        HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
        HTTPStatus.UNPROCESSABLE_ENTITY,
        HTTPStatus.PRECONDITION_REQUIRED,
    }
)


def kind_of(error: BaseException) -> ProblemKind | None:
    """The problem kind of ``error``, found through its class and then its ancestors; None if unmapped."""
    for cls in type(error).__mro__:
        for mapped, kind in ERROR_KINDS:
            if cls is mapped:
                return kind
    return None


def problem_for(base: str, kind: ProblemKind, detail: str | None = None) -> Problem:
    """The problem of ``kind``; ``detail`` is kept only for the statuses that explain what to fix."""
    explained = HTTPStatus(kind.status) in _EXPLAINED or kind == REFUSED  # a rule's own text
    return Problem(
        type=f"{base}{PROBLEMS_PATH}{kind.slug}",
        title=kind.title,
        status=kind.status,
        detail=detail if explained and detail else None,
    )


def in_use_problem(
    base: str,
    error: errors.InUse,
    locate: Callable[[str, str], tuple[str, str] | None] | None = None,
) -> InUseProblem:
    """The problem of a refused removal (PD-11): no ``detail``, the members say who refers.

    ``error.referrers`` come from the guard's diagnosis read or from the same-commit check. A
    filtered error (a ``readable`` callable judged them) names the readable referrers, up to the
    cap, and counts the readable rest in ``more_count`` and the unreadable in ``hidden_count``; only
    structured members carry them, as the text of a 409 is never sent. An unfiltered error names
    nobody: every referrer aggregate is counted in ``hidden_count`` (D-10, fail closed).

    ``locate(class name, IRI)`` gives the ``(rp_path, id)`` a named referrer is served at, which sets
    both location fields of its item; without it, or when it gives ``None``, neither is set.
    """
    plain = problem_for(base, IN_USE)
    if not error.filtered:
        every = {iri for iri, _, _ in error.referrers}
        return InUseProblem(
            **plain.model_dump(),
            referrers=[],
            more_count=0,
            hidden_count=len(every) + error.more_count + error.hidden_count,
        )
    return InUseProblem(
        **plain.model_dump(),
        referrers=[
            referrer_item(iri, cls, slot, locate(cls, iri) if locate else None)
            for iri, cls, slot in error.referrers
        ],
        more_count=error.more_count,
        hidden_count=error.hidden_count,
    )


def prefix_problem(
    base: str, error: errors.InvalidPrefixDeclaration | errors.PrefixTaken
) -> PrefixProblem:
    """The problem of a refused prefix declaration (D-4): it names the ``field`` and keeps the detail.

    The detail, the 409's too, names only what the caller sent, so it is not hidden as a refusal's is.
    """
    kind = kind_of(error)
    assert kind is not None, "both prefix errors are mapped"
    plain = problem_for(base, kind)
    return PrefixProblem(**{**plain.model_dump(), "detail": str(error)}, field=error.field)


def structured_problem(
    base: str,
    error: Exception,
    locate: Callable[[str, str], tuple[str, str] | None] | None = None,
) -> Problem | None:
    """The problem of an error that carries members of its own (in use, a prefix declaration); None for any other."""
    if isinstance(error, errors.InUse):
        return in_use_problem(base, error, locate)
    if isinstance(error, errors.InvalidPrefixDeclaration | errors.PrefixTaken):
        return prefix_problem(base, error)
    return None


def problem_response(problem: Problem, headers: Mapping[str, str] | None = None) -> Response:
    """The answer for ``problem``: its status, RFC 9457 media type, and ``WWW-Authenticate`` on a 401.

    ``headers`` are those the framework asked for with the error, such as ``Allow`` on a 405.
    """
    headers = dict(headers or {})
    if problem.status == HTTPStatus.UNAUTHORIZED:
        headers[WWW_AUTHENTICATE] = BEARER
    return JSONResponse(
        problem.model_dump(exclude_none=True),
        status_code=problem.status,
        media_type=PROBLEM_JSON,
        headers=headers or None,
    )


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


def validation_detail(error: ValidationError) -> str:
    """What failed in a validation, one ``field: message`` per error."""
    return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())


def refusal_response(
    base: str, error: errors.RuleRefusal, refusal_problems: tuple[type[BaseModel], ...]
) -> Response:
    """The answer to a rule's refusal (PD-6): ``refusal_problem`` as a response."""
    return problem_response(refusal_problem(base, error, refusal_problems))


def refusal_problem(
    base: str, error: errors.RuleRefusal, refusal_problems: tuple[type[BaseModel], ...]
) -> Problem:
    """The problem of a rule's refusal (PD-6): as built, or a 500 internal-error.

    REST (``refusal_response``) and MCP both call it (mcp-surface D-8).

    The problem is sent as the rule built it, extra fields and ``detail`` included, when its class is
    exactly one of ``refusal_problems`` and its status is 409 or 422. Any other (an unregistered
    class, a subclass of a registered one, an object that is no problem, another status) is a bug of
    the rule: one error record carrying the refusal as its exception (D-22), and the 500 problem.
    """
    problem = error.problem
    status = getattr(problem, "status", None)
    is_int = isinstance(status, int) and not isinstance(status, bool)
    if type(problem) in refusal_problems and is_int and status in _REFUSAL_STATUSES:
        assert isinstance(problem, Problem), "registration admits only subclasses of Problem"
        return problem
    reason = "unregistered class" if type(problem) not in refusal_problems else f"status {status!r}"
    log.error(
        "rule refusal answered as internal error",
        exc_info=error,
        extra=log_extra(
            LogContext(
                step="answer-rule-refusal",
                error_type=f"{type(problem).__module__}.{type(problem).__qualname__}",
                error_detail=reason,
            )
        ),
    )
    return problem_for(base, INTERNAL_ERROR)


def problem_of(
    error: Exception,
    *,
    base: str,
    locate: Callable[[str, str], tuple[str, str] | None] | None,
    refusal_problems: tuple[type[BaseModel], ...],
) -> Problem:
    """The problem a mapped toolkit error is answered with, and the error record of a 500.

    REST (``install_problem_handlers``) and MCP both call it (mcp-surface D-8), so a status, a
    message and a log record never differ between the two.
    """
    if isinstance(error, errors.RuleRefusal):  # first: the 500 for a refusal is logged by its own
        return refusal_problem(base, error, refusal_problems)
    kind = kind_of(error)
    assert kind is not None, "a handler is registered only for mapped errors"
    if kind.status == HTTPStatus.INTERNAL_SERVER_ERROR:
        # A stored value can be quoted by the error or its cause (D-11): no traceback then.
        refusal = next(
            (e for e in (error, error.__cause__) if isinstance(e, ValidationError)), None
        )
        context = LogContext(
            step="answer-internal-error",
            error_type=error_type(error),
            error_detail=None if refusal is None else error_text(refusal),
        )
        log.error(
            "internal error answered",
            exc_info=error if refusal is None else None,
            extra=log_extra(context),
        )
    return structured_problem(base, error, locate) or problem_for(base, kind, str(error))


def marked(request: Request, response: Response) -> Response:
    """``response`` with the ``Operation-Index`` of the batch operation that failed, if the route marked one (PD-13)."""
    index = getattr(request.state, "operation_index", None)
    if isinstance(index, int) and not isinstance(index, bool):
        response.headers[OPERATION_INDEX] = str(index)
    return response


def install_problem_handlers(
    app: FastAPI,
    base: str,
    locate: Callable[[str, str], tuple[str, str] | None] | None = None,
    *,
    refusal_problems: tuple[type[BaseModel], ...] = (),
) -> None:
    """Make ``app`` answer every mapped toolkit error, every validation error and every unknown path as a problem.

    ``locate`` is given to ``in_use_problem``, so the referrers it names carry the address they are served at.
    ``refusal_problems`` are the problem classes a rule may refuse with (``refusal_response``).
    """

    async def toolkit_error(request: Request, error: Exception) -> Response:
        return marked(request, mapped_error(error))

    def mapped_error(error: Exception) -> Response:
        return problem_response(
            problem_of(error, base=base, locate=locate, refusal_problems=refusal_problems)
        )

    async def invalid_body(request: Request, error: Exception) -> Response:
        assert isinstance(error, ValidationError)
        problem = problem_for(base, INVALID_BODY, validation_detail(error))
        return marked(request, problem_response(problem))

    async def http_error(_: Request, error: Exception) -> Response:
        assert isinstance(error, HTTPException)
        problem = problem_for(base, status_kind(error.status_code))
        return problem_response(problem, error.headers)

    async def server_error(request: Request, __: Exception) -> Response:
        # not logged here: Starlette re-raises after answering and the server logs it (PD-9)
        return marked(request, problem_response(problem_for(base, INTERNAL_ERROR)))

    for cls, _ in ERROR_KINDS:
        app.add_exception_handler(cls, toolkit_error)
    app.add_exception_handler(ValidationError, invalid_body)
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(Exception, server_error)
