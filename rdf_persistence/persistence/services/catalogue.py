"""The Catalogue port (catalogue-port D-1 to D-3): every read that finds many aggregates of a tenant.

It sits beside the ``Store`` port. A read is a ``ListPlan``; what each item shows of its aggregate is
the plan's ``projection``. ``SparqlCatalogue`` (``sparql_catalogue.py``) is the implementation over
any ``Store``; an index-backed one would be an adapter.
"""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Protocol

from rdflib import Graph, URIRef

from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    KeysetPosition,
    ListPlan,
    ListProjection,
    LookupPlan,
    SearchHits,
    SearchPlan,
)


@dataclass(frozen=True)
class CataloguePage:
    """One page of a read: the items in order, and where the page sits.

    An item is the root IRI of an aggregate and its triples: all of them for the ``body`` and
    ``graph`` projections, none for ``iri``. ``total`` is the size of the whole listing, absent on
    ``walk`` pages and in ``graph`` projection, which count nothing. ``next_after`` is the position
    the next page starts after, absent on the last page; the ``body`` and ``summary`` pages and
    ``walk`` pages are keyset pages that give it.
    """

    items: list[tuple[URIRef, Graph]]
    offset: int
    total: int | None = None
    next_after: KeysetPosition | None = None


def members_plan(heads: Sequence[AggregateHead], hidden: Sequence[str]) -> ListPlan:
    """The plan that reads the whole graph of each of ``heads`` (a members page's slice) in one query (D-21).

    It lists by every type of the heads, served or not, so an item of no served class still reaches
    the caller; the order is the caller's own (it walks ``heads``), so the plan sorts nothing.
    ``heads`` is not empty: an empty slice has nothing to read.
    """
    targets = sorted({type_iri for head in heads for type_iri in head.head_types})
    return ListPlan(
        target=targets[0],
        targets=targets,
        limit=len(heads),
        offset=0,
        hidden_graphs=list(hidden),
        iris=[head.head_iri for head in heads],
        projection=ListProjection.GRAPH,
    )


class Catalogue(Protocol):
    """The reads of many aggregates of one tenant database, by plan."""

    async def construct(self, plan: ListPlan) -> Graph:
        """The triples of the aggregates of the page of ``plan``, and the size of the whole listing: the body projection.

        Raises:
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        ...

    async def page(self, plan: ListPlan) -> CataloguePage:
        """The page ``plan`` asks for, in its projection.

        A ``body`` or ``summary`` page is a keyset page: past ``plan.after`` it starts after that
        position, its ``offset`` the number of matches up to it, and it gives ``next_after`` when
        more follow.

        Raises:
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        ...

    async def lookup(self, plan: LookupPlan) -> list[URIRef]:
        """The roots ``plan``'s text finds, best match first, at most ``plan.limit`` (D-14, D-17).

        Raises:
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        ...

    async def search(self, plan: SearchPlan) -> SearchHits:
        """The roots holding every word of ``plan``, best first: ``plan.limit`` of them after ``plan.offset``,
        and whether another follows (DEC-5, DEC-10). Leaves out every root in ``plan.hidden_graphs``
        before ordering and paging; reflects every commit that returned before the call (DEC-6).

        Raises:
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        ...

    def walk(self, plan: ListPlan) -> AsyncIterator[CataloguePage]:
        """Every aggregate ``plan`` matches, in IRI order, as keyset pages of the largest page size.

        No count is made; ``plan``'s ``limit`` and ``offset`` are not read. A page's ``next_after``
        is the position the walk resumes after.

        Raises:
            ValueError: ``plan`` orders by a slot or descending (a sorted walk is a later stage).
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        ...
