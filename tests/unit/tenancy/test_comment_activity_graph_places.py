"""The places that read aggregates and loaded graphs ignore a tenant's comment activity graph."""

from types import SimpleNamespace

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.iris.domain.layout import comment_activities
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.session_scope import utc_now
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_roots import served_roots
from rdf_persistence.schema.services.served_structure import DatabaseKind
from tests.dump_helpers import OWNER, VIEW
from tests.fixtures.library.domain.generated import library
from tests.tenancy_world import BOOK_TYPE, HOUR
from tests.toy import WRITTEN_BY

SERVED = [getattr(library, root.name) for root in served_roots(VIEW, DatabaseKind.TENANT)]
BOOK_CLASS = URIRef(VIEW.get_uri(VIEW.get_class("Book"), expand=True))


async def seen(world: SimpleNamespace) -> tuple[list, list, list]:
    """What the listings, the referrers of the book and the orphan sweep find."""
    listing_session = open_session(
        world.store,
        database=world.database,
        tenant_iri=world.tenant,
        principal=OWNER,
        clock=utc_now,
        iris=world.iris,
        listings=Listings(VIEW),
    )
    async with listing_session as opened:
        listed = [(cls.__name__, await opened.find(cls)) for cls in SERVED]
        referrers = await opened.referrer_rows(world.book)
    return listed, referrers, (await world.sweep()).loaded_graphs


@pytest.mark.spec(
    "rp-iri-policy",
    "The comment activity graph is named from the provenance graph",
    "the default policy",
)
@pytest.mark.spec(
    "rp-messages",
    "The record of a commit is kept across the provenance graph and the comment activity graph",
    "the comment activity graph is kept",
)
async def test_statements_in_the_comment_activity_graph_change_no_listing_referrer_or_orphan(
    stamped: SimpleNamespace,
) -> None:
    world = stamped
    referring = str(world.iris.mint_aggregate(world.tenant, BOOK_TYPE, "books"))
    async with world.session() as opened:
        link = (URIRef(referring), WRITTEN_BY, URIRef(world.book))
        await opened.add_graph(referring, [(URIRef(referring), RDF.type, BOOK_CLASS), link])
    await world.load(world.book, 3 * HOUR)  # loaded and never committed: an orphan
    before = await seen(world)
    listed, referrers, orphans = before
    assert any(found for _, found in listed), "a listing finds something"
    assert referrers, "the book has a referrer"
    assert orphans, "the sweep has a candidate"

    graph = comment_activities(world.iris.provenance(world.tenant))
    unregistered = world.iris.mint_aggregate(world.tenant, BOOK_TYPE, "books")
    await world.store.update(
        world.database,
        f"INSERT DATA {{ GRAPH <{graph}> {{ <{unregistered}> <{RDF.type}> <{BOOK_CLASS}> ;"
        f" <{WRITTEN_BY}> <{world.book}> ; <{v.ENTITY}> <{world.book}> }} }}",
    )

    assert await seen(world) == before, "the graph is no place any of them reads"
