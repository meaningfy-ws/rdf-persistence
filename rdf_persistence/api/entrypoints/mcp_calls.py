"""The calls of the MCP tools and the answer to their failures (mcp-surface D-5, D-8).

A call is ``(kit, caller, arguments) -> result``: it takes the early check REST takes for the same
route, then reads through a session checked for the caller, never through ``kit.session`` or
``kit.aggregates.read`` (DEC-11). Stage 1 holds ``read_aggregate``, stage 2 ``list_tenants`` and
``describe_class``; each later task adds its calls to ``CALLS`` and nothing else.
"""

import json
from collections.abc import Mapping, Sequence
from functools import partial
from typing import Protocol, cast

from linkml_runtime.linkml_model.meta import ClassDefinition
from mcp.types import CallToolResult, TextContent
from pydantic import ValidationError

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AggregateRead,
    ClassArguments,
    ClassDescription,
    ReadArguments,
    TenantPageArguments,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.mcp_catalogue import (
    DESCRIBE_CLASS,
    LIST_TENANTS,
    READ_AGGREGATE,
    Call,
    described_classes,
)
from rdf_persistence.api.entrypoints.problems import (
    BAD_QUERY,
    kind_of,
    problem_for,
    problem_of,
    validation_detail,
)
from rdf_persistence.collaboration.services.referrer_naming import located
from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    NotFound,
    RuleRefusal,
    StoredDataInvalid,
)
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    Page,
)


class HeadReader(Protocol):
    """What ``served_class_of`` asks of a checked session: the heads of the aggregates at some IRIs."""

    async def heads(self, iris: Sequence[str]) -> list[AggregateHead]: ...


async def served_class_of(kit: ServiceKit, session: HeadReader, iri: str) -> ClassDefinition:
    """The served class of the aggregate at ``iri``, from the types its graph's head records.

    Raises:
        NotFound: Nothing is stored at ``iri``, or no served class meets its types (the tenant
            root's IRI, which the gate admits and no aggregate route serves).
    """
    heads = await session.heads([iri])
    if not heads:
        raise NotFound(f"no served aggregate {iri}")
    try:
        return kit.documents.served_class(heads[0].head_types)
    except StoredDataInvalid:
        raise NotFound(f"no served aggregate {iri}") from None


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
        stored, graph, version = await session.get_graph(arguments.iri)
        cls = await served_class_of(kit, session, arguments.iri)
    body = await kit.documents.render(stored, graph, cls, JSON)
    return AggregateRead(
        iri=arguments.iri,
        class_name=cls.name,
        version=version,
        allowed_actions=kit.policy.allowed_actions(caller, access, arguments.iri),
        document=json.loads(body),
    )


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
    return await kit.tenancy.visible_tenants(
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


# ``Call`` takes any arguments model; each call here takes its own, which the server builds from the
# tool's row (``mcp_catalogue.TOOLS``) before the call.
CALLS: Mapping[str, Call] = {
    LIST_TENANTS: cast(Call, list_tenants),
    DESCRIBE_CLASS: cast(Call, describe_class),
    READ_AGGREGATE: cast(Call, read_aggregate),
}


def is_toolkit_error(error: Exception) -> bool:
    """True when ``tool_error`` answers ``error``: a mapped toolkit error or a rule's refusal."""
    return isinstance(error, RuleRefusal) or kind_of(error) is not None


def tool_error(kit: ServiceKit, error: Exception) -> CallToolResult:
    """The tool error that carries the problem REST answers for ``error`` (D-8).

    ``error`` is the arguments' ``ValidationError`` (a ``bad-query``) or one ``is_toolkit_error``
    admits: the answer, the status and the log record of a 500 are REST's (``problem_of``).
    """
    base = kit.settings.base
    if isinstance(error, ValidationError):
        problem = problem_for(base, BAD_QUERY, validation_detail(error))
    else:
        problem = problem_of(
            error,
            base=base,
            locate=partial(located, kit.view, kit.iris),
            refusal_problems=kit.refusal_problems,
        )
    body = problem.model_dump(mode="json", exclude_none=True)
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(body))],
        structured_content=body,
        is_error=True,
    )
