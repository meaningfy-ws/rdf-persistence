"""The reads the query surfaces share (gated-sparql-graphql D-8): one aggregate or many, one page of a class.

Each takes the access its caller's early check answered; the MCP tools and the GraphQL resolvers make
that check and call these, so both surfaces answer alike.
"""

import json
from collections.abc import Sequence
from typing import Any, Protocol, cast

from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.document_api import DocumentApi
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AggregateRead
from rdf_persistence.api.entrypoints.graphql_names import VERSION_KEY
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.listing_membership import held_plan
from rdf_persistence.api.entrypoints.router import HeadReader, class_of_head, served_class_of
from rdf_persistence.core.domain.exceptions import PersistenceError
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rp_persistence_services import ListPlan, Page
from rdf_persistence.persistence.services.list_parameters import http_list_request
from rdf_persistence.schema.services import vocabulary as v


class AggregateReader(HeadReader, Protocol):
    """What ``read_in`` asks of a checked session: an aggregate's graph and its head."""

    async def get_graph(self, iri: str) -> Stored: ...


class GraphsReader(HeadReader, Protocol):
    """What ``read_many_in`` asks of a checked session: many aggregates' graphs and their heads."""

    async def get_graphs(self, iris: Sequence[str]) -> dict[str, Stored | PersistenceError]: ...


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
    stored = await session.get_graph(iri)
    cls = await served_class_of(kit, session, iri)
    return await read_of(kit, iri, stored, cls, kit.policy.allowed_actions(caller, access, iri))


async def read_many_in(
    kit: ServiceKit,
    session: GraphsReader,
    caller: VerifiedCaller,
    access: CallerAccess,
    iris: Sequence[str],
) -> dict[str, AggregateRead | Exception]:
    """What ``read_in`` answers or raises for each of ``iris``, in two queries for all of them.

    Each is rendered and named as the class it is stored as, as REST does; ``read_in`` takes the
    served class (graphql-read-write D-3).

    Raises:
        StoreUnavailable: The store did not answer.
    """
    graphs = await session.get_graphs(iris)
    readable = [iri for iri, stored in graphs.items() if not isinstance(stored, Exception)]
    heads = {head.head_iri: head for head in await session.heads(readable)}
    found: dict[str, AggregateRead | Exception] = {}
    for iri, stored in graphs.items():
        if isinstance(stored, Exception):
            found[iri] = stored
            continue
        try:
            served = class_of_head(kit, heads.get(iri), iri)
            types = map(str, stored[0].objects(URIRef(iri), RDF.type))
            cls = kit.documents.rendered_class(types, served)
            actions = kit.policy.allowed_actions(caller, access, iri)
            found[iri] = await read_of(kit, iri, stored, cls, actions)
        except Exception as error:  # noqa: BLE001 -- one bad aggregate does not fail the others
            found[iri] = error
    return found


async def read_of(
    kit: ServiceKit, iri: str, read: Stored, cls: ClassDefinition, actions: list[Action]
) -> AggregateRead:
    """The stored aggregate ``read`` rendered and named as ``cls``, the class the caller hands (D-7)."""
    stored, graph, version = read
    body = await kit.documents.render(stored, graph, cls, JSON)
    return AggregateRead(
        iri=iri,
        class_name=cls.name,
        version=version,
        allowed_actions=actions,
        document=json.loads(body),
    )


async def page_in(
    kit: ServiceKit,
    caller: VerifiedCaller,
    access: CallerAccess,
    cls: ClassDefinition,
    pairs: list[tuple[str, str]],
) -> Page:
    """One page of the aggregates of ``cls``, as ``DocumentApi.listing`` pages its JSON body.

    ``pairs`` are REST's query string, ``limit``, ``offset`` and ``cursor`` among them (absent: the
    listing's defaults). The plan leaves out the graphs the policy hides from the caller, before
    paging. ``held_by`` and ``not_held_by`` are not read: ``held_page_in`` filters by them.

    Raises:
        BadQuery: REST would refuse the query.
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller may not read the tenant.
    """
    plan, cursor = _planned(kit, caller, access, cls, pairs)
    return await DocumentApi(kit, cls).json_page(caller, access, plan, cursor, JSON)


class VersionedDocumentApi(DocumentApi):
    """``DocumentApi`` whose page items say the version of the graph each was rendered from (D-29)."""

    async def _item(self, root: URIRef, graph: Graph, media_type: str) -> object:
        item = cast(dict[str, Any], await super()._item(root, graph, media_type))
        return {**item, VERSION_KEY: str(graph.value(graph_iri(root), v.VERSION))}


async def held_page_in(  # noqa: PLR0913 -- the kit, the caller and its access, the class, the query, the renderer
    kit: ServiceKit,
    caller: VerifiedCaller,
    access: CallerAccess,
    cls: ClassDefinition,
    pairs: list[tuple[str, str]],
    api: type[DocumentApi] = DocumentApi,
) -> Page:
    """``page_in``, filtered by ``held_by`` and ``not_held_by`` too, as REST's listing is.

    ``api`` renders the items.

    Raises:
        BadQuery: REST would refuse the query.
        NotFound: The tenant or a collection is not visible to the caller.
        Forbidden: The caller may not read the tenant or a collection.
    """
    plan, cursor = _planned(kit, caller, access, cls, pairs)
    plan = await held_plan(kit, caller, access, plan)
    return await api(kit, cls).json_page(caller, access, plan, cursor, JSON)


def _planned(
    kit: ServiceKit,
    caller: VerifiedCaller,
    access: CallerAccess,
    cls: ClassDefinition,
    pairs: list[tuple[str, str]],
) -> tuple[ListPlan, str | None]:
    """The plan of the page ``pairs`` ask for, once the caller may read the tenant, and its cursor."""
    kit.policy.decide(caller, access, access.tenant, Action.READ)
    expand = kit.documents.expand_iri
    asked = http_list_request(pairs, expand, kit.toolkit.limits.max_contains)
    hidden = kit.policy.visible_graphs(caller, access).hidden or []
    return kit.listings.plan(cls, asked, hidden, expand_iri=expand), asked.cursor
