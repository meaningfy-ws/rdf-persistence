"""Summary items of a page of aggregates (catalogue-port D-6, D-7, D-18): their keys, and their values equal the full body's."""

import json
import re
from typing import Any

import pytest
from linkml_runtime.linkml_model.meta import SlotDefinition
from rdflib import RDF, SKOS, XSD, Graph, Literal, URIRef
from rdflib.term import Node

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.summaries import checked_fields, checked_sort, stamps_asked
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services import jsonld
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import TOY_SCHEMA, author_iri, book_iri

pytestmark = pytest.mark.spec(
    "rp-catalogue",
    "A summary carries an aggregate's identity and its summary slots",
    confidence="medium",
)

VIEW = load_schema(TOY_SCHEMA)
DRAFT = "https://example.org/ns/library/workflows/review/draft"
TENANT_PATH = "https://example.org/libraries/6f1c0c1e"


def stored(root: str, class_name: str, **values: Any) -> Graph:
    """The triples of the aggregate at ``root`` of class ``class_name``: its type and the values of its slots (a list is many)."""
    graph = Graph()
    subject = URIRef(root)
    graph.add((subject, RDF.type, URIRef(VIEW.get_uri(VIEW.get_class(class_name), expand=True))))
    for name, value in values.items():
        predicate = URIRef(VIEW.get_uri(VIEW.induced_slot(name, class_name), expand=True))
        for item in value if isinstance(value, list) else [value]:
            graph.add((subject, predicate, item if isinstance(item, Node) else Literal(item)))
    return graph


def page_of(documents: Documents, graphs: list[Graph], class_name: str, **asked: Any):
    """The items a page holds: each graph cut to the types and the predicates the summary reads, as the Catalogue gives it."""
    cls = VIEW.get_class(class_name)
    predicates = {URIRef(p) for p in documents.summary_predicates(cls, **asked)}
    items = []
    for graph in graphs:
        root = next(graph.subjects())
        kept = Graph()
        for triple in graph:
            if triple[1] == RDF.type or triple[1] in predicates:
                kept.add(triple)
        items.append((root, kept))
    return items


async def summaries_of(documents, graphs, class_name, **asked):
    return await documents.summaries(
        page_of(documents, graphs, class_name, **asked), VIEW.get_class(class_name), **asked
    )


def same(left: Any, right: Any) -> bool:
    """Equal as JSON, a list in any order."""
    return sorted(json.dumps(v, sort_keys=True) for v in left) == sorted(
        json.dumps(v, sort_keys=True) for v in right
    )


@pytest.mark.spec(
    "rp-catalogue",
    "A summary carries an aggregate's identity and its summary slots",
    "the default summary of a book",
)
async def test_the_default_summary_of_a_book_is_its_identity_and_its_label(documents):
    root = book_iri(7)
    graph = stored(root, "Book", label="Dune", genre=URIRef("http://schema.org/Fiction"))
    (item,) = await summaries_of(documents, [graph], "Book")
    assert item == {
        "iri": root,
        "type": "Book",
        "rp_path": "books",
        "id": root.rsplit("/", 1)[-1],
        "label": "Dune",
    }, "identity and label, no other slot"
    assert list(item) == ["iri", "type", "rp_path", "id", "label"], "in the order of D-7"


@pytest.mark.spec(
    "rp-catalogue",
    "A summary carries an aggregate's identity and its summary slots",
    "marked summary slots",
)
@pytest.mark.spec(
    "rp-catalogue",
    "A summary carries an aggregate's identity and its summary slots",
    "a summary slot without a value",
)
@pytest.mark.parametrize(
    ("values", "readable", "expected"),
    [
        ({"description": "to read"}, None, {"lends": "item", "description": "to read"}),
        ({}, None, {"lends": "item"}),
        ({"description": "to read"}, frozenset({"description"}), {"description": "to read"}),
    ],
    ids=["marked-slots", "slot-without-a-value", "readable-seam-narrows"],
)
async def test_a_summary_carries_the_slots_its_class_marks_that_hold_a_value_and_the_caller_reads(
    documents, values, readable, expected
):
    root, item_iri = f"{TENANT_PATH}/loans/l1", book_iri(1)
    graph = stored(root, "Loan", label="L", lends=URIRef(item_iri), **values)
    (item,) = await summaries_of(documents, [graph], "Loan", readable=readable)
    shown = {k: v for k, v in item.items() if k not in ("iri", "type", "rp_path", "id", "label")}
    assert shown == {k: item_iri if v == "item" else v for k, v in expected.items()}, (
        "the marked slots with a value, within the readable ones"
    )
    assert ("label" in item) == (readable is None), "the label follows the readable slots too"


async def test_a_book_with_no_label_value_has_no_label_key(documents):
    (item,) = await summaries_of(documents, [stored(book_iri(7), "Book")], "Book")
    assert "label" not in item, "absent when it holds no value, as the body omits it"


async def test_fields_replace_the_default_slots(documents):
    graph = stored(book_iri(7), "Book", label="Dune", written_by=URIRef(author_iri(2)))
    (item,) = await summaries_of(documents, [graph], "Book", fields=["written_by"])
    assert item["written_by"] == author_iri(2), "the slot asked for"
    assert item["label"] == "Dune", "the label stays with the identity"


@pytest.mark.spec(
    "rp-catalogue",
    "A summary carries an aggregate's identity and its summary slots",
    "a subclass listed by its parent",
)
async def test_a_subclass_listed_by_its_parent_is_summarised_as_the_subclass_at_the_parents_path(
    documents,
):
    root = f"{TENANT_PATH}/magazines/m1"
    graph = stored(root, "Magazine", label="Issue")
    graph.add(
        (URIRef(root), RDF.type, URIRef(VIEW.get_uri(VIEW.get_class("SpecialIssue"), expand=True)))
    )
    (item,) = await summaries_of(documents, [graph], "Magazine")
    assert (item["type"], item["rp_path"]) == ("SpecialIssue", "magazines"), (
        "the most specific class, under the route that serves the family"
    )


async def test_a_language_string_label_comes_first_and_keeps_its_language_tags(documents):
    graph = stored(
        f"{TENANT_PATH}/terms/t1",
        "Term",
        label="plain",
        term_labels=[Literal("Term", lang="en"), Literal("Terme", lang="fr")],
    )
    (item,) = await summaries_of(documents, [graph], "Term")
    assert same(
        item["label"],
        [{"@value": "Term", "@language": "en"}, {"@value": "Terme", "@language": "fr"}],
    ), "the language-string slot's values, as value objects"
    assert "term_labels" not in item, "a label slot is shown as the label, not twice"


@pytest.mark.spec(
    "rp-catalogue", "A summary value equals the full body's value", confidence="medium"
)
async def test_a_page_is_framed_once_and_keeps_the_order_it_is_given(documents, monkeypatch):
    calls: list[int] = []
    framed = jsonld.frame

    def spy(*args, **kwargs):
        calls.append(1)
        return framed(*args, **kwargs)

    monkeypatch.setattr(jsonld, "frame", spy)  # X2
    roots = [book_iri(n) for n in (9, 3, 6)]
    items = await summaries_of(
        documents, [stored(root, "Book", label=f"b{root[-1]}") for root in roots], "Book"
    )
    assert [item["iri"] for item in items] == roots, "the order of the page, not the frame's"
    assert len(calls) == 1, "one frame for the whole page"


@pytest.mark.spec(
    "rp-catalogue", "A summary value equals the full body's value", "a language-tagged slot"
)
@pytest.mark.spec("rp-catalogue", "A summary value equals the full body's value", "a compact IRI")
@pytest.mark.spec(
    "rp-catalogue", "A summary value equals the full body's value", "a multivalued slot"
)
@pytest.mark.parametrize(
    "slot",
    ["titles", "workflow_status", "authors"],
    ids=["language-tagged", "compact-iri", "multivalued"],
)
async def test_a_summary_value_equals_the_full_bodys_value(documents, slot):
    root = book_iri(7)
    graph = stored(
        root,
        "Book",
        label="Dune",
        titles=[Literal("Dune", lang="en"), Literal("Dune", lang="FR")],
        workflow_status=URIRef(DRAFT),
        authors=["Herbert", "Anderson"],
    )
    cls = VIEW.get_class("Book")
    body = json.loads(await documents.render(graph, graph_iri(root), cls, JSON))
    (item,) = await summaries_of(documents, [graph], "Book", fields=[slot])
    assert item[slot] == body[slot] or same(item[slot], body[slot]), (
        f"{slot}: the summary shows what the body shows"
    )
    assert (slot != "workflow_status") or item[slot] == "review:draft", (
        "the compact IRI of the body"
    )
    assert (slot != "titles") or len(item[slot]) == 2, "both language values"


async def test_the_summary_predicates_are_those_of_the_label_and_the_summary_slots(documents):
    predicates = documents.summary_predicates(VIEW.get_class("Loan"))
    assert sorted(predicates) == sorted(
        [
            str(SKOS.prefLabel),
            "https://example.org/ns/library#lends",
            "http://purl.org/dc/terms/description",
        ]
    ), "the label, then the marked slots"


@pytest.mark.spec("rp-service-api", "A listing answers summaries on request")
@pytest.mark.spec(
    "rp-service-api",
    "A listing answers summaries on request",
    "a bookkeeping slot other than the stamps",
)
@pytest.mark.parametrize(
    ("fields", "readable", "refused"),
    [
        (["isbn", "written_by"], None, None),
        ([], None, None),
        (["isbn"], frozenset({"isbn"}), None),
        (["isbn", "colour"], None, "colour"),
        (["*"], None, "*"),
        (["chapters"], None, "chapters"),
        (["creator"], None, "creator"),
        (["isbn"], frozenset({"genre"}), "isbn"),
        (["type"], None, "type"),
        (["isbn", "created", "modified"], frozenset({"isbn"}), None),
    ],
    ids=[
        "listable-slots",
        "the-default",
        "readable-slot",
        "unknown",
        "wildcard",
        "owned-part",
        "bookkeeping",
        "unreadable",
        "reserved-key",
        "stamps",
    ],
)
def test_fields_name_slots_the_listing_takes_and_the_caller_reads(fields, readable, refused):  # D-8
    view = load_schema(TOY_SCHEMA)
    view.add_slot(SlotDefinition(name="type", range="string"))
    view.get_class("Book").slots.append("type")
    view.set_modified()
    if refused is None:
        assert checked_fields(view, view.get_class("Book"), fields, readable) == fields, (
            "the names asked for, as they are"
        )
        return
    with pytest.raises(BadQuery, match=re.escape(refused)):
        checked_fields(view, view.get_class("Book"), fields, readable)


@pytest.mark.spec("rp-service-api", "A listing answers summaries on request")
@pytest.mark.parametrize(
    ("sort", "readable", "refused"),
    [
        (None, frozenset({"genre"}), None),
        ("isbn", None, None),
        ("-isbn", frozenset({"isbn"}), None),
        ("id", frozenset({"genre"}), None),
        ("isbn", frozenset({"genre"}), "isbn"),
        ("-isbn", frozenset({"genre"}), "isbn"),
    ],
    ids=[
        "no-sort",
        "all-readable",
        "readable-descending",
        "identifier",
        "unreadable",
        "unreadable-descending",
    ],
)
def test_a_summary_sort_names_a_slot_the_caller_reads(sort, readable, refused):  # D-18
    view = load_schema(TOY_SCHEMA)
    if refused is None:
        checked_sort(view, view.get_class("Book"), sort, readable)
        return
    with pytest.raises(BadQuery, match=re.escape(refused)):
        checked_sort(view, view.get_class("Book"), sort, readable)


CREATED_AT, MODIFIED_AT = "2026-12-01T10:00:00+00:00", "2026-12-02T11:30:00+00:00"


def stamped(root: str, *stamps: tuple[URIRef, str]) -> Graph:
    """The book at ``root`` as the Catalogue gives it for stamps: each ``(predicate, lexical form)`` on the root."""
    graph = stored(root, "Book", label="Dune")
    for predicate, text in stamps:
        graph.add((URIRef(root), predicate, Literal(text, datatype=XSD.dateTime)))
    return graph


@pytest.mark.spec(
    "rp-service-api", "A listing sorts by an aggregate's creation and modification times"
)
@pytest.mark.parametrize(
    ("held", "fields", "expected"),
    [
        (
            [(v.CREATED, CREATED_AT), (v.MODIFIED, MODIFIED_AT)],
            ["isbn", "created", "modified"],
            {"created": CREATED_AT, "modified": MODIFIED_AT},
        ),
        ([(v.CREATED, CREATED_AT)], ["modified"], {}),
        ([(v.CREATED, CREATED_AT)], ["created"], {"created": CREATED_AT}),
        ([(v.CREATED, CREATED_AT), (v.MODIFIED, MODIFIED_AT)], ["isbn"], {}),
        ([(v.CREATED, CREATED_AT), (v.MODIFIED, MODIFIED_AT)], None, {}),
    ],
    ids=["both-shown", "never-changed", "created-only", "not-asked", "default-summary"],
)
async def test_a_summary_shows_the_stamps_asked_and_held_as_date_times(
    documents, held, fields, expected
) -> None:  # TC-7: shown in summaries, never changed
    root = book_iri(7)
    graph = stamped(root, *held)
    (item,) = await documents.summaries(
        [(URIRef(root), graph)], VIEW.get_class("Book"), fields=fields
    )
    shown = {key: item[key] for key in ("created", "modified") if key in item}
    assert shown == expected, "the stamps asked for and held, as xsd:dateTime lexical forms"
    assert item["label"] == "Dune", "the identity and the label stay"


@pytest.mark.spec(
    "rp-service-api", "A listing sorts by an aggregate's creation and modification times"
)
def test_fields_naming_only_a_stamp_read_no_model_slot_beyond_the_label(documents) -> None:
    cls = VIEW.get_class("Loan")  # marks lends and description as its summary slots
    assert documents.summary_predicates(cls, ["modified"]) == documents.summary_predicates(
        cls, ["created", "modified"]
    ), "a stamp is no slot: it adds no predicate"
    assert documents.summary_predicates(cls, ["modified"]) == [str(SKOS.prefLabel)], (
        "the label alone, not the class's default slots lends and description"
    )
    cls = VIEW.get_class("Book")
    assert stamps_asked(VIEW, cls, ["created", "isbn", "created"]) == {"created": v.CREATED}, (
        "a name once, a slot is no stamp"
    )
