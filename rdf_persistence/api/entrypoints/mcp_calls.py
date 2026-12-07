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
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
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
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.cursor import cursor_page
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    ListPlan,
    ListProjection,
    Page,
)
from rdf_persistence.persistence.services.list_parameters import CURSOR, FIELDS, http_list_request
from rdf_persistence.schema.services.schema_structure import LIMIT, OFFSET

# What REST's query string carries and ``list_aggregates`` takes from its own arguments or refuses (D-5).
_NOT_IN_QUERY = frozenset({FIELDS, CURSOR, LIMIT, OFFSET})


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
    asked = http_list_request(params, kit.documents.expand_iri)
    hidden = kit.policy.visible_graphs(caller, access).hidden or []
    plan = kit.listings.plan(cls, asked, hidden, expand_iri=kit.documents.expand_iri)

    async def read(body: ListPlan) -> CataloguePage:
        async with kit.checked_session(caller, access) as session:
            return await session.catalogue.page(body)

    async def items(answer: CataloguePage) -> list[object]:
        return [await _rendered(kit, cls, *item) for item in answer.items]

    page = await cursor_page(plan.replaced(projection=ListProjection.BODY), None, read, items)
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


async def _rendered(kit: ServiceKit, cls: ClassDefinition, root: URIRef, graph: Graph) -> object:
    """The JSON document of one item of a page, in the class its own types name (``DocumentApi._item``)."""
    documents = kit.documents
    served = documents.rendered_class(map(str, graph.objects(root, RDF.type)), cls)
    return json.loads(await documents.render(graph, graph_iri(root), served, JSON))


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
