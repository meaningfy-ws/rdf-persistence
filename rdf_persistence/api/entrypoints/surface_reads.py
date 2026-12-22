"""The reads the query surfaces share (gated-sparql-graphql D-8): one aggregate, one page of a class.

Each takes the access its caller's early check answered; the MCP tools and the GraphQL resolvers make
that check and call these, so both surfaces answer alike.
"""

import json
from typing import Protocol

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.document_api import DocumentApi
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AggregatePage,
    AggregateRead,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.router import HeadReader, served_class_of
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.list_parameters import http_list_request


class AggregateReader(HeadReader, Protocol):
    """What ``read_in`` asks of a checked session: an aggregate's graph and its head."""

    async def get_graph(self, iri: str) -> Stored: ...


async def read_in(
    kit: ServiceKit,
    session: AggregateReader,
    caller: VerifiedCaller,
    access: CallerAccess,
    iri: str,
) -> AggregateRead:
    """The aggregate at ``iri`` in ``session`` as its REST route reads it, with the actions ``caller`` may take on it.

    Raises:
        NotFound: The aggregate is not visible in ``session``, or is no served aggregate.
    """
    stored, graph, version = await session.get_graph(iri)
    cls = await served_class_of(kit, session, iri)
    body = await kit.documents.render(stored, graph, cls, JSON)
    return AggregateRead(
        iri=iri,
        class_name=cls.name,
        version=version,
        allowed_actions=kit.policy.allowed_actions(caller, access, iri),
        document=json.loads(body),
    )


async def page_in(
    kit: ServiceKit,
    caller: VerifiedCaller,
    access: CallerAccess,
    cls: ClassDefinition,
    pairs: list[tuple[str, str]],
) -> AggregatePage:
    """One page of the aggregates of ``cls``, as ``DocumentApi.listing`` pages its JSON body.

    ``pairs`` are REST's query string, ``limit`` and ``offset`` among them (absent: the listing's
    defaults). The plan leaves out the graphs the policy hides from the caller, before paging.

    Raises:
        BadQuery: REST would refuse the query.
    """
    expand = kit.documents.expand_iri
    asked = http_list_request(pairs, expand)
    hidden = kit.policy.visible_graphs(caller, access).hidden or []
    plan = kit.listings.plan(cls, asked, hidden, expand_iri=expand)
    page = await DocumentApi(kit, cls).json_page(caller, access, plan, None, JSON)
    return AggregatePage(items=page.items, total=page.total, limit=page.limit, offset=page.offset)
