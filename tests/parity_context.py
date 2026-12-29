"""The rows of ``graphql_parity.feature`` that read an answer as RDF (graphql-rest-coverage D-15, INV-8).

An aggregate of a GraphQL answer, read with the context the service publishes, says only what the HTTP
API's JSON-LD of the same aggregate says. Both reads are of one tenant, so an IRI is itself.
``tests.parity_world`` names this module in ``STEP_MODULES``.
"""

from pathlib import Path
from typing import Any

import pytest
from pyld import jsonld
from pytest_bdd import parsers, then, when
from rdflib import DCTERMS, RDF, SKOS, BNode, Graph, Literal, Namespace, URIRef

from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.jsonld import LOADER
from tests.parity_acts import SELECTED
from tests.parity_data import CALLERS
from tests.parity_runner import Parity, parity_of
from tests.scene import Scene
from tests.toy_service import RITA, unique_prefix
from tests.unit.api.transition_scene import library_with

CAPABILITY = "rp-graphql-surface"
CONTEXT = "The service publishes a JSON-LD context for the GraphQL names"
_READ_AS_RDF = pytest.mark.spec(CAPABILITY, CONTEXT, "an aggregate of an answer read as RDF")
SPEC_SCENARIOS = {
    "a book of an answer read as RDF": _READ_AS_RDF,
    "every field of an answer read as RDF": _READ_AS_RDF,
    "an answer without type names read as RDF": pytest.mark.spec(CAPABILITY, CONTEXT),
}

BIBO = Namespace("http://purl.org/ontology/bibo/")
LIB = Namespace("https://example.org/ns/library#")
_ISBN = "    slot_uri: bibo:isbn\n"
MAPPED = (_ISBN, f"{_ISBN}    annotations: {{rp_graphql_name: isbn_number}}\n")


# --- RDF read from JSON-LD, shared with the attacks of tests/unit/api --------------------------------


def read_as_rdf(document: dict[str, Any], context: dict[str, Any]) -> Graph:
    """What a JSON-LD processor reads in ``document``; a remote context is refused, never loaded."""
    quads = jsonld.to_rdf(
        {"@context": context, **document}, {**LOADER, "format": "application/n-quads"}
    )
    return Graph().parse(data=quads, format="nt")


def not_held(read: Graph, held: Graph) -> set[str]:
    """The triples of ``read`` that ``held`` lacks; a blank node stands for any one node of ``held``."""

    def holds(*triples: tuple[Any, ...]) -> bool:
        pattern = " ".join(" ".join(node.n3() for node in triple) + " ." for triple in triples)
        return bool(held.query(f"ASK {{ {pattern} }}"))

    alone = {" ".join(n.n3() for n in triple) for triple in read if not holds(triple)}
    if alone or holds(*read):
        return alone
    return {"each triple is held, but not by one node"}


async def published(scene: Scene) -> dict[str, Any]:
    """The context at its public address, asked for without a token."""
    answer = await scene.http.get("/graphql-context.jsonld")
    assert answer.status_code == 200, answer.text
    return answer.json()["@context"]


async def held_by_rest(scene: Scene, who: str, path: str, iri: str) -> Graph:
    """What the HTTP API's JSON-LD read of the aggregate says to ``who``."""
    answer = await scene.http.get(
        f"{scene.tenant}/{path}/{iri.rsplit('/', 1)[1]}",
        headers=scene.headers(who, Accept="application/ld+json"),
    )
    assert answer.status_code == 200, answer.text
    document = answer.json()
    return read_as_rdf(document, document["@context"])


# --- the steps -------------------------------------------------------------------------------------


async def _answered(parity: Parity, who: str, name: str, field: str, selection: str) -> Graph:
    """One aggregate as GraphQL answers it, read with the context the service publishes."""
    answer = await parity.post(
        parity.first, who, f'{{ {field}(id: "<{name}>") {{ {selection} }} }}'
    )
    assert "errors" not in answer, answer
    return read_as_rdf(answer["data"][field], await published(parity.first.scene))


Says = tuple[Graph, dict[str, Graph], dict[str, str]]


async def _book_and_author(patched: Parity) -> Says:
    selection = (
        "id __typename isbn_number titles written_by { id __typename label }"
        " chapters { __typename number }"
    )
    says = await _answered(patched, RITA, "messiah", "book", selection)
    iris, scene = patched.first.iris, patched.first.scene
    held = {
        iris[name]: await held_by_rest(scene, RITA, path, iris[name])
        for name, path in (("messiah", "books"), ("frank", "authors"))
    }
    return says, held, iris


@when(
    "a reader's GraphQL answer of a book, its author and its chapters is read as RDF",
    target_fixture="book_says",
)
def _reads_a_book(parity: Parity, tmp_path: Path, request: pytest.FixtureRequest) -> Says:
    """On a library whose ISBN has a GraphQL name of its own, in a service of its own on the lane's store."""
    opened, prefix = None, None
    if isinstance(parity.service.store, FusekiStore):  # a client of its own: another event loop
        fuseki, toolkit = (request.getfixturevalue(name) for name in ("fuseki", "toolkit"))
        opened = FusekiStore(fuseki.url, fuseki.user, fuseki.password, http=toolkit.http)
        prefix = unique_prefix()
    with parity_of(opened, prefix, library_with(tmp_path, MAPPED)) as patched:
        return patched.run(_book_and_author(patched))


@then("it says the book's mapped field, its title in a language, its author and a chapter")
def _says_them(book_says: Says) -> None:
    says, _, iris = book_says
    book, author = URIRef(iris["messiah"]), URIRef(iris["frank"])
    chapter = says.value(book, LIB.chapter)
    title = Literal("Der Herr des Wüstenplaneten", lang="de")
    assert isinstance(chapter, BNode), "the part, whose id was not asked for"
    assert set(says) == {
        (book, RDF.type, BIBO.Book),
        (book, BIBO.isbn, Literal("2")),
        (book, DCTERMS.title, title),
        (book, LIB.writtenBy, author),
        (book, LIB.chapter, chapter),
        (author, RDF.type, LIB.Author),
        (author, SKOS.prefLabel, Literal("Frank Herbert")),
        (chapter, RDF.type, BIBO.Chapter),
        (chapter, BIBO.chapter, Literal(1)),
    }


@then("the HTTP API's JSON-LD of the book and of the author holds every triple")
def _held(book_says: Says) -> None:
    says, held, iris = book_says
    of_author = Graph()
    for triple in says.triples((URIRef(iris["frank"]), None, None)):
        of_author.add(triple)
    of_book = says - of_author  # the book's own triples and its part's
    assert not not_held(of_author, held[iris["frank"]]), "the author"
    assert not not_held(of_book, held[iris["messiah"]]), "the book and its part"


@when(
    parsers.re(
        rf"every field of (?P<name>\w+) of the (?P<path>{'|'.join(SELECTED)}) that GraphQL answers"
        rf" (?P<caller>{'|'.join(CALLERS)}) is read as RDF$"
    ),
    target_fixture="aggregate_says",
)
def _reads_every_field(parity: Parity, caller: str, name: str, path: str) -> tuple[Graph, Graph]:
    who, (field, selection) = CALLERS[caller], SELECTED[path]
    # the context has no term for a client's alias
    says = parity.run(
        _answered(parity, who, name, field, selection.replace("type: __typename", "__typename"))
    )
    iri = parity.first.iris[name]
    assert (URIRef(iri), RDF.type, None) in says, "the premise: the answer says something"
    return says, parity.run(held_by_rest(parity.first.scene, who, path, iri))


@then("the HTTP API's JSON-LD, read by the same caller, holds every triple")
def _same_triples(aggregate_says: tuple[Graph, Graph]) -> None:
    says, held = aggregate_says
    assert not not_held(says, held)


@when(
    "a reader's GraphQL answer of a book without its type name is read as RDF",
    target_fixture="says",
)
def _reads_untyped(parity: Parity) -> Graph:
    selection = "id label isbn workflow_status written_by { id label }"
    return parity.run(_answered(parity, RITA, "messiah", "book", selection))


@then("it gives no triple")
def _nothing(says: Graph) -> None:
    assert not set(says)
