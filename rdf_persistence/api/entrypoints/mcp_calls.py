"""The calls of the MCP tools and the answer to their failures (mcp-surface D-5, D-8).

A call is ``(kit, caller, arguments) -> result``: it takes the early check REST takes for the same
route, then reads through a session checked for the caller, never through ``kit.session`` or
``kit.aggregates.read`` (DEC-11). Stage 1 holds ``read_aggregate``, stage 2 ``list_tenants`` and
``describe_class``; each later task adds its calls to ``CALLS`` and nothing else.
"""

import json
import logging
from collections.abc import Mapping
from functools import partial
from typing import Any, cast

from mcp.types import CallToolResult, TextContent
from pydantic import ValidationError

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.exceptions import AppliedUnread
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AggregatePage,
    AggregateRead,
    ClassArguments,
    ClassDescription,
    ListArguments,
    LookupArguments,
    LookupPage,
    ReadArguments,
    TenantPageArguments,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.mcp_catalogue import (
    DESCRIBE_CLASS,
    LIST_AGGREGATES,
    LIST_TENANTS,
    LOOKUP,
    READ_AGGREGATE,
    Call,
    described_classes,
)
from rdf_persistence.api.entrypoints.problem_kinds import BAD_QUERY, INTERNAL_ERROR, kind_of
from rdf_persistence.api.entrypoints.problems import problem_for, problem_of, validation_detail
from rdf_persistence.api.entrypoints.surface_reads import page_in, read_in
from rdf_persistence.collaboration.services.referrer_naming import located
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain.exceptions import BadQuery, RuleRefusal
from rdf_persistence.persistence.services.decoding import quoting_cause, traceable
from rdf_persistence.persistence.services.generated.rp_persistence_services import Page
from rdf_persistence.persistence.services.list_parameters import CURSOR, FIELDS
from rdf_persistence.schema.services.schema_families import LIMIT, OFFSET

log = logging.getLogger(__name__)

# What REST's query string carries and ``list_aggregates`` takes from its own arguments or refuses (D-5).
_NOT_IN_QUERY = frozenset({FIELDS, CURSOR, LIMIT, OFFSET})


async def read_aggregate(
    kit: ServiceKit, caller: VerifiedCaller, arguments: ReadArguments
) -> AggregateRead:
    """The aggregate at ``arguments.iri`` as its REST route reads it, with the actions ``caller`` may take on it.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or is no served aggregate.
        Forbidden: The caller, or its agent, may not read it.
    """
    tenant = kit.tenant_iri(arguments.tenant)
    access = await kit.gate.check(caller, tenant, arguments.iri, Action.READ)
    async with kit.checked_session(caller, access) as session:
        return await read_in(kit, session, caller, access, arguments.iri)


async def list_tenants(
    kit: ServiceKit, caller: VerifiedCaller, arguments: TenantPageArguments
) -> Page:
    """One page of the tenants ``caller`` may read, each with the actions the policy leaves it (the agent's ceiling applied).

    Raises:
        BadQuery: ``arguments.limit`` is over ``settings.mcp.max_page``.
    """
    max_page = kit.toolkit.mcp.max_page
    limit = max_page if arguments.limit is None else arguments.limit
    if limit > max_page:
        raise BadQuery(f"limit is at most {max_page}")
    return await kit.tenancy.records.visible_tenants(
        caller, kit.policy, limit=limit, offset=arguments.offset or 0
    )


async def describe_class(
    kit: ServiceKit, caller: VerifiedCaller, arguments: ClassArguments
) -> ClassDescription:
    """The description of a served class, as the catalogue holds it: the schema is public, so no access check.

    Raises:
        BadQuery: No served class has the name.
    """
    classes = described_classes(kit)
    if arguments.class_name not in classes:
        raise BadQuery(f"no served class {arguments.class_name}; it is one of {', '.join(classes)}")
    return classes[arguments.class_name]


async def list_aggregates(
    kit: ServiceKit, caller: VerifiedCaller, arguments: ListArguments
) -> AggregatePage:
    """One page of the aggregates of a class in a tenant, as ``DocumentApi.listing`` pages its JSON body.

    The query is REST's (``http_list_request``) over ``query`` plus ``limit`` and ``offset``; the plan
    leaves out the graphs the policy hides from the caller, before paging.

    Raises:
        BadQuery: No served class has the name, ``query`` names ``fields``, ``cursor``, ``limit`` or
            ``offset``, ``limit`` is over ``settings.mcp.max_page``, or REST would refuse the query.
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller, or its agent, may not read the tenant.
    """
    classes = {cls.name: cls for cls in kit.documents.aggregates.values()}
    if arguments.class_name not in classes:
        raise BadQuery(f"no served class {arguments.class_name}; it is one of {', '.join(classes)}")
    cls = classes[arguments.class_name]
    params = _query_params(kit, arguments)
    access = await kit.gate.tenant_access(caller, arguments.tenant, Action.READ)
    page = await page_in(kit, caller, access, cls, params)
    return AggregatePage(items=page.items, total=page.total, limit=page.limit, offset=page.offset)


async def lookup(kit: ServiceKit, caller: VerifiedCaller, arguments: LookupArguments) -> LookupPage:
    """The aggregates ``kit.lookup`` finds for ``arguments.text``, in the classes named (all when none).

    ``limit`` absent is ``settings.mcp.max_page`` and over it is capped there, not refused (D-5).

    Raises:
        BadQuery: A class name is not served, or ``kit.lookup`` refuses the text.
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller, or its agent, may not read the tenant.
    """
    max_page = kit.toolkit.mcp.max_page
    types = None
    if arguments.class_names is not None:
        paths = {cls.name: path for path, cls in kit.documents.aggregates.items()}
        if unknown := [name for name in arguments.class_names if name not in paths]:
            raise BadQuery(f"no served class {', '.join(unknown)}; it is one of {', '.join(paths)}")
        types = [paths[name] for name in arguments.class_names]
    limit = max_page if arguments.limit is None else min(arguments.limit, max_page)
    return await kit.lookup(arguments.tenant, caller, arguments.text, types, limit)


def _query_params(kit: ServiceKit, arguments: ListArguments) -> list[tuple[str, str]]:
    """The query string ``arguments`` stand for: ``query`` and the page's ``limit`` and ``offset``.

    Raises:
        BadQuery: ``query`` names ``fields``, ``cursor``, ``limit`` or ``offset``, or ``limit`` is
            over ``settings.mcp.max_page``.
    """
    max_page = kit.toolkit.mcp.max_page
    limit = max_page if arguments.limit is None else arguments.limit
    if limit > max_page:
        raise BadQuery(f"limit is at most {max_page}")
    params = [(q.name, q.value) for q in arguments.query or []]
    if refused := sorted({name for name, _ in params} & _NOT_IN_QUERY):
        raise BadQuery(f"query does not take {', '.join(refused)}")
    return [*params, (LIMIT, str(limit)), (OFFSET, str(arguments.offset or 0))]


# ``Call`` takes any arguments model; each call here takes its own, which the server builds from the
# tool's row (``mcp_catalogue.TOOLS``) before the call.
CALLS: Mapping[str, Call] = {
    LIST_TENANTS: cast(Call, list_tenants),
    DESCRIBE_CLASS: cast(Call, describe_class),
    LIST_AGGREGATES: cast(Call, list_aggregates),
    READ_AGGREGATE: cast(Call, read_aggregate),
    LOOKUP: cast(Call, lookup),
}


def is_toolkit_error(error: Exception) -> bool:
    """True when ``tool_error`` answers ``error``: a mapped toolkit error, a rule's refusal or a stored write unread."""
    return isinstance(error, RuleRefusal | AppliedUnread) or kind_of(error) is not None


def tool_error(kit: ServiceKit, error: Exception) -> CallToolResult:
    """The tool error that carries the problem REST answers for ``error`` (D-8).

    ``error`` is the arguments' ``ValidationError`` (a ``bad-query``) or one ``is_toolkit_error``
    admits: the answer, the status and the log record of a 500 are REST's (``problem_of``). An
    ``AppliedUnread`` carries the problem of the read's error, and says what is stored.
    """
    if isinstance(error, ValidationError):
        problem = problem_for(kit.settings.base, BAD_QUERY, validation_detail(error))
        return _refused(problem.model_dump(mode="json", exclude_none=True))
    if not isinstance(error, AppliedUnread):
        return _refused(_problem_body(kit, error))
    assert isinstance(error.__cause__, Exception), "it is raised from the read's error"
    body = _problem_body(kit, error.__cause__)
    said = "the move is stored, but the read after it failed"
    body["detail"] = ": ".join(filter(None, (said, body.get("detail"))))
    body["applied"] = {"id": error.iri, "version": error.version}
    return _refused(body)


def _problem_body(kit: ServiceKit, error: Exception) -> dict[str, Any]:
    """The problem of ``error`` as JSON; an unexpected error, met only in the read after a move, is a 500, logged here."""
    if is_toolkit_error(error):
        problem = problem_of(
            error,
            base=kit.settings.base,
            locate=partial(located, kit.view, kit.iris),
            refusal_problems=kit.refusal_problems,
        )
    else:
        context = LogContext(
            step="mcp-read-after-write",
            error_type=error_type(error),
            error_detail=quoting_cause(error),
        )
        log.error(
            "internal error answered",
            exc_info=traceable(error),
            extra=log_extra(context),
        )
        problem = problem_for(kit.settings.base, INTERNAL_ERROR)
    return problem.model_dump(mode="json", exclude_none=True)


def _refused(body: dict[str, Any]) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(body))],
        structured_content=body,
        is_error=True,
    )
