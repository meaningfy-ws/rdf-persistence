"""require_conforms: a graph that breaks a shape raises InvalidBody naming the slot (SC-V3)."""

import pytest
from rdflib import RDF, Graph, Namespace

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.schema.services.shacl import load_warm_shapes, require_conforms

pytestmark = pytest.mark.spec(
    "rp-service-api", "Shape validation is a library capability", "a body without its title"
)

EX = Namespace("urn:example:")
SHAPES = """
@prefix ex: <urn:example:> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
ex:BookShape a sh:NodeShape ; sh:targetClass ex:Book ;
    sh:property [ sh:path ex:title ; sh:minCount 1 ; sh:message "a Book needs a title" ] .
"""


def book(*, titled: bool) -> Graph:
    graph = Graph()
    graph.add((EX.b, RDF.type, EX.Book))
    if titled:
        graph.add((EX.b, EX.title, EX.t))
    return graph


@pytest.mark.parametrize(
    ("titled", "named_slot"),
    [(True, None), (False, "title")],
    ids=["a book with its title passes", "a book without its title is refused"],
)
async def test_a_book_is_checked_against_its_shapes(tmp_path, titled: bool, named_slot: str | None):
    path = tmp_path / "book.shacl.ttl"
    path.write_text(SHAPES)
    shapes = load_warm_shapes(path)

    if named_slot is None:
        await require_conforms(book(titled=titled), shapes)
        return
    with pytest.raises(InvalidBody) as refused:
        await require_conforms(book(titled=titled), shapes)
    assert named_slot in str(refused.value), "the message names the failing slot"
