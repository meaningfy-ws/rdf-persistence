"""A JSON-LD node carries only slots of its own class (#785): a descendant's slot on an ancestor is refused, not stored and lost."""

import pytest
from rdflib import URIRef

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.media import JSON_LD
from tests.toy import BOOK, TENANT, book_json, encoded

pytestmark = pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)

LIB = "https://example.org/ns/library#"


async def parsed(documents, cls, body: dict, iri: str):
    graph, _ = await documents.parse(encoded(body), JSON_LD, cls, iri, creating=True, tenant=TENANT)
    return graph


def magazine_ld(documents, kind: str) -> dict:
    return {
        "@context": documents.context,
        "type": kind,
        "label": "Spring",
        "description": "d",
        "theme": "space",
    }


def book_ld(documents, note_kind: str) -> dict:
    note = {"type": note_kind, "label": "n", "description": "d", "text": "t", "margin_side": "left"}
    chapter = {"type": "Chapter", "number": 1, "notes": [note]}
    return {"@context": documents.context, "type": "Book", **book_json(), "chapters": [chapter]}


async def test_a_magazine_node_with_a_special_issue_slot_is_refused(documents) -> None:
    with pytest.raises(InvalidBody, match="a Magazine has no field 'theme'"):
        await parsed(
            documents, documents.aggregates["magazines"], magazine_ld(documents, "Magazine"), TENANT
        )


async def test_a_special_issue_node_with_its_own_slot_is_kept(documents) -> None:
    graph = await parsed(
        documents, documents.aggregates["magazines"], magazine_ld(documents, "SpecialIssue"), TENANT
    )
    assert (None, URIRef(f"{LIB}theme"), None) in graph


async def test_a_node_of_a_class_and_its_subclass_is_read_as_the_subclass(documents) -> None:
    body = magazine_ld(documents, "SpecialIssue") | {"type": ["Magazine", "SpecialIssue"]}
    graph = await parsed(documents, documents.aggregates["magazines"], body, TENANT)
    assert (None, URIRef(f"{LIB}theme"), None) in graph


async def test_a_note_part_with_a_margin_note_slot_is_refused(documents, book_class) -> None:
    with pytest.raises(InvalidBody, match="a Note has no field 'margin_side'"):
        await parsed(documents, book_class, book_ld(documents, "Note"), BOOK)


async def test_a_margin_note_part_with_its_own_slot_is_kept(documents, book_class) -> None:
    graph = await parsed(documents, book_class, book_ld(documents, "MarginNote"), BOOK)
    assert (None, URIRef(f"{LIB}marginSide"), None) in graph
