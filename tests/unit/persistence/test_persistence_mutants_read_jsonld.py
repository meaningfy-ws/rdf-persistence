"""The one JSON-LD path: what it refuses, how it expands names and what it hands to PyLD (assurance-retrofit 5.5)."""

import pytest
from pyld.jsonld import JsonLdError
from rdflib import RDF, XSD, BNode, Graph, Literal, URIRef

from rdf_persistence.persistence.services import jsonld
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import (
    TermDefinition,
    TermMap,
)

pytestmark = pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request", confidence="medium"
)

EX = "http://example.org/"
TERMS = TermMap(
    term_definitions={
        name: TermDefinition(term=name, iri=EX + name + "/", usable_as_prefix=True)
        for name in ("a", "p")
    },
    vocab=EX + "vocab/",
)


@pytest.mark.parametrize(
    ("text", "expanded"),
    [("a:x", EX + "a/x"), ("p:a:b", EX + "p/a:b")],
    ids=["one-letter-prefix", "second-colon-stays"],
)
def test_a_compact_id_expands_at_its_first_colon(text: str, expanded: str) -> None:
    assert jsonld.expand_id(TERMS, text) == expanded, "as pyld expands it"


@pytest.mark.parametrize(
    ("key", "expanded"),
    [
        ("p:a:b", EX + "p/a:b"),
        ("://a:b", EX + "vocab/://a:b"),
    ],
    ids=["second-colon-stays", "leading-colon-is-no-prefix"],
)
def test_a_property_key_expands_at_its_first_colon(key: str, expanded: str) -> None:
    assert jsonld.expand_key(TERMS, key) == expanded, "as pyld expands it"


def test_a_term_map_tells_what_each_term_is() -> None:
    terms = jsonld.term_map({"ex": EX + "ns#", "plain": {"@id": EX + "x"}, "gone": None})

    found = {
        name: (definition.iri, definition.usable_as_prefix)
        for name, definition in terms.term_definitions.items()
    }

    assert found == {
        "ex": (EX + "ns#", True),
        "plain": (EX + "x", False),
        "gone": (None, False),
    }, "a term mapped to null has no IRI and only a namespace term is a prefix"


def test_a_term_map_fetches_no_remote_context() -> None:
    with pytest.raises(JsonLdError) as caught:
        jsonld.term_map("https://context.invalid/context.jsonld")

    link: BaseException | None = caught.value
    while link is not None and not isinstance(link, jsonld.RemoteContextRefused):
        link = getattr(link, "cause", None) or link.__cause__ or link.__context__
    assert link is not None, "the context is refused by the loader, not fetched"
    assert "context.invalid" in str(link), "the refusal names the context"


def test_from_rdf_is_given_the_callers_options() -> None:
    dataset = jsonld.dataset_of(Graph().add((URIRef(EX), URIRef(EX + "n"), Literal(7))))

    [node] = jsonld.from_rdf(dataset, {"useNativeTypes": True})

    assert node[EX + "n"] == [{"@value": 7}], "the option reaches pyld"


def test_frame_is_given_the_callers_options() -> None:
    document = [{"@id": EX + "a", EX + "p": [{"@value": "v"}]}]

    framed = jsonld.frame(document, {}, {"omitGraph": False})

    assert "@graph" in framed, "the option reaches pyld"


def test_each_kind_of_term_goes_to_pyld_as_its_own_kind() -> None:
    subject, predicate, blank = URIRef(EX + "s"), URIRef(EX + "p"), BNode("b1")
    graph = Graph()
    for node in (
        blank,
        Literal("hi", lang="en"),
        Literal("plain"),
        Literal("1", datatype=XSD.integer),
    ):
        graph.add((subject, predicate, node))

    objects = [triple["object"] for triple in jsonld.dataset_of(graph)["@default"]]

    assert sorted(objects, key=lambda o: o["value"]) == [
        {"type": "literal", "value": "1", "datatype": str(XSD.integer)},
        {"type": "blank node", "value": "_:b1"},
        {"type": "literal", "value": "hi", "language": "en", "datatype": str(RDF.langString)},
        {"type": "literal", "value": "plain", "datatype": str(XSD.string)},
    ], "pyld reads the dataset by these keys"


@pytest.mark.parametrize(
    ("document", "refusal", "named"),
    [
        (
            {"@context": {}, EX + "a b": "x"},
            jsonld.InvalidIriRefused,
            EX + "a b",
        ),
        ({"@id": EX, EX + "p": {EX + "a b": "x"}}, jsonld.InvalidIriRefused, EX + "a b"),
        ({"@id": "relative", EX + "p": "x"}, jsonld.RelativeIriRefused, "relative"),
        ({"@id": EX + "a b", EX + "p": "x"}, jsonld.InvalidIriRefused, EX + "a b"),
        ({"@context": {"@vocab": EX}, "a<b": "x"}, jsonld.InvalidIriRefused, EX + "a<b"),
    ],
    ids=["after-the-context", "nested", "relative-id", "invalid-id", "made-by-the-context"],
)
def test_a_refused_iri_is_named(document, refusal, named: str) -> None:
    with pytest.raises(refusal) as caught:
        jsonld.triples_of(document)

    assert named in str(caught.value), "the caller can find the IRI"


@pytest.mark.parametrize(
    "document",
    [{EX + "a " + "b" * 200: "x"}, {"@id": EX + "a " + "b" * 200, EX + "p": "x"}],
    ids=["property", "id"],
)
def test_a_refused_iri_is_cut_to_a_hundred_characters(document) -> None:
    with pytest.raises(jsonld.InvalidIriRefused) as caught:
        jsonld.triples_of(document)

    assert len(str(caught.value)) == 100, "a long IRI does not flood the answer"


def test_a_document_that_is_no_object_is_refused_naming_its_type() -> None:
    with pytest.raises(jsonld.NotADocumentRefused, match="^int$"):
        jsonld.triples_of(7)  # type: ignore[arg-type]


def _raising(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    def fail(*_args: object) -> None:
        raise error

    monkeypatch.setattr(jsonld.jsonld, "expand", fail)  # X3


def test_a_refusal_reached_by_the_cause_alone_is_the_one_raised(monkeypatch) -> None:
    wrapped = RuntimeError("pyld")
    wrapped.__cause__ = jsonld.RemoteContextRefused("urn:context")
    _raising(monkeypatch, wrapped)

    with pytest.raises(jsonld.RemoteContextRefused):
        jsonld.triples_of({})


class _SelfCausedError(Exception):
    """An error that is its own cause; reading the cause forever fails the test."""

    reads = 0

    @property
    def __cause__(self) -> BaseException:
        type(self).reads += 1
        assert type(self).reads < 100, "the chain of causes is walked round and round"
        return self


def test_a_circular_chain_of_causes_ends(monkeypatch) -> None:
    _raising(monkeypatch, _SelfCausedError())

    with pytest.raises(_SelfCausedError):
        jsonld.triples_of({})
