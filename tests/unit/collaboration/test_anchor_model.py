"""The anchor of a comment: the part of the target it is about (model-extension D-1, DEC-1, DEC-2)."""

from pathlib import Path

import pytest
from pydantic import ValidationError
from rdflib import RDF, Graph, Namespace, URIRef

from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Anchor,
    Comment,
    Motivation,
    Selector,
    TextPositionSelector,
    TextQuoteSelector,
)
from rdf_persistence.schema.services.shacl import validate_locked
from tests.toy import book_iri, toy_mapper

pytestmark = pytest.mark.spec(
    "rp-metamodel", "The metamodel holds the Web Annotation anchor", confidence="medium"
)

OA = Namespace("http://www.w3.org/ns/oa#")
RP = Namespace("https://meaningfy.ws/ns/rdf-persistence#")
DCTERMS = Namespace("http://purl.org/dc/terms/")
SOURCE = book_iri(1)
COMMENT = "https://example.org/t1/rp-comments/00000000-0000-0000-0000-0000000000c1"
SHAPES = (
    Path(__file__).parents[3]
    / "rdf_persistence"
    / "collaboration"
    / "domain"
    / "generated"
    / "shapes.ttl"
)


def anchored_comment() -> Comment:
    """Worked example 1: a comment on one sentence of the book's description."""
    return Comment(
        id=COMMENT,
        has_target=SOURCE,
        body_value="Which third?",
        motivated_by=Motivation.COMMENTING,
        anchor=Anchor(
            has_source=SOURCE,
            anchored_property=str(DCTERMS.description),
            has_selector=TextQuoteSelector(exact_text="a third", prefix_text="Later, "),
        ),
    )


@pytest.mark.spec(
    "rp-metamodel",
    "The metamodel holds the Web Annotation anchor",
    "an anchored comment round-trips",
)
def test_an_anchored_comment_round_trips_and_its_triples_are_typed() -> None:  # TC-1.1-5
    mapper = toy_mapper()
    comment = anchored_comment()

    graph = mapper.to_graph(comment)
    back = mapper.from_graph(Comment, COMMENT, graph, None)

    assert back == comment, "the comment read equals the one written"
    assert len(list(graph.subjects(RDF.type, OA.SpecificResource))) == 1, "the anchor is typed"
    assert len(list(graph.subjects(RDF.type, OA.TextQuoteSelector))) == 1, "the selector is typed"
    assert (URIRef(COMMENT), RP.anchor, None) in graph, "the comment points at its anchor"


def test_the_anchored_graph_conforms_to_the_generated_shapes() -> None:  # TC-1.1-6
    graph = toy_mapper().to_graph(anchored_comment())
    shapes = Graph().parse(SHAPES, format="turtle")

    conforms, _, report = validate_locked(graph, shapes)

    assert conforms, report


def test_an_anchor_with_a_source_only_has_no_selector() -> None:  # TC-1.1-1
    anchor = Anchor(has_source="https://ex.org/b1")

    assert anchor.has_selector is None, "a selector is optional"


def test_a_selector_given_as_a_mapping_is_read_as_its_subclass() -> None:  # TC-1.1-2
    anchor = Anchor.model_validate(
        {
            "has_source": "https://ex.org/b1",
            "has_selector": {"type": "TextQuoteSelector", "exact_text": "a"},
        }
    )

    assert isinstance(anchor.has_selector, TextQuoteSelector), "the type names the subclass"


@pytest.mark.parametrize(
    ("build", "refused"),
    [
        pytest.param(
            lambda: TextPositionSelector(start_position=-1, end_position=2),
            True,
            id="TC-1.1-3 negative start",
        ),
        pytest.param(
            lambda: TextPositionSelector(start_position=0, end_position=2),
            False,
            id="TC-1.1-3 valid",
        ),
        pytest.param(
            lambda: Anchor(has_source=SOURCE, has_selector=Selector()),
            True,
            id="TC-1.1-4 abstract instance",
        ),
        pytest.param(
            lambda: Anchor.model_validate(
                {"has_source": SOURCE, "has_selector": {"type": "Selector"}}
            ),
            True,
            id="TC-1.1-4 abstract type",
        ),
    ],
)
def test_a_selector_is_refused_when_negative_or_abstract(build, refused: bool) -> None:
    if refused:
        with pytest.raises(ValidationError):
            build()
    else:
        assert build() is not None, "a valid position selector builds"
