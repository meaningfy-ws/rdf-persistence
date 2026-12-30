"""The session's reads of aggregates, keys and loaded graphs, and the log text of an error (assurance-retrofit 5.5)."""

from types import SimpleNamespace

import pytest
from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel, ValidationError, field_validator
from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery, NotFound, StoredDataInvalid
from rdf_persistence.persistence.services.aggregate_reads import AggregateReads
from rdf_persistence.persistence.services.decoding import error_text, traceable
from rdf_persistence.persistence.services.generated.rp_persistence_services import Condition
from rdf_persistence.persistence.services.generated_models import GeneratedModels
from rdf_persistence.persistence.services.jsonld import RelativeIriRefused
from rdf_persistence.persistence.services.schema_lookup import SchemaLookup
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.typed_values import typed_value
from rdf_persistence.schema.services import vocabulary as v
from tests.fixtures.library.domain.generated import books
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import BOOK_CLASS, TENANT, author_iri, book_iri, dune, graph_of, toy_mapper

pytestmark = pytest.mark.spec(
    "rp-catalogue", "Reads that find aggregates go through the Catalogue", confidence="medium"
)

GENRE = "http://schema.org/genre"


@pytest.fixture
async def one_book(toy_session: Session) -> Session:
    book = dune(book_iri(1), chapters=0)
    await toy_session.add_graph(book.id, toy_mapper().to_triples(book))
    return toy_session


async def test_only_an_iri_of_no_aggregate_of_the_tenant_is_listed(toy_session) -> None:
    assert toy_session.not_aggregates([book_iri(1), "https://elsewhere.org/x"]) == [
        "https://elsewhere.org/x"
    ], "the policy mints the book only"


async def test_find_graphs_yields_each_match_but_the_hidden(one_book: Session) -> None:
    seen = [str(r) async for r, _ in one_book.find_graphs(Book, [])]
    hidden = [str(r) async for r, _ in one_book.find_graphs(Book, [graph_of(book_iri(1))])]

    assert (seen, hidden) == ([book_iri(1)], []), "a hidden graph is not yielded"


async def test_matches_tells_a_condition_that_does_not_hold(one_book: Session) -> None:
    wrong = Condition(predicate=GENRE, value="urn:none", reference=True)

    assert not await one_book.matches(book_iri(1), BOOK_CLASS, [wrong]), "the root lacks it"


async def test_matches_asks_the_condition_of_the_root_alone(toy_session: Session) -> None:
    book = dune(book_iri(1), chapters=0)
    triples = toy_mapper().to_triples(book)
    triples.add((URIRef(f"{book.id}#other"), URIRef(GENRE), URIRef("urn:other")))
    await toy_session.add_graph(book.id, triples)
    others = Condition(predicate=GENRE, value="urn:other", reference=True)

    assert not await toy_session.matches(book.id, BOOK_CLASS, [others]), "another node holds it"


async def test_a_missing_graph_is_named_in_the_refusal() -> None:
    with pytest.raises(NotFound, match="urn:x/graph"):
        await reads(_Scope([], _Guard())).stored(URIRef("urn:x/graph"), "urn:x")


SCHEMA = """
id: https://example.org/lookup
name: lookup
prefixes: {linkml: "https://w3id.org/linkml/", ex: "https://example.org/"}
default_prefix: ex
imports: [linkml:types]
default_range: string
classes:
  Entry: {attributes: {code: {key: true}}}
enums:
  Colour:
    permissible_values:
      red: {meaning: "ex:red"}
      plain: {}
"""


@pytest.fixture
def lookup() -> SchemaLookup:
    return SchemaLookup(SchemaView(SCHEMA), GeneratedModels([]))


def test_a_key_slot_is_not_the_identifier_of_a_class(lookup: SchemaLookup) -> None:
    assert lookup.identifier("Entry") is None, "a key is unique in its owner only"


def test_a_permissible_value_without_a_meaning_has_no_iri(lookup: SchemaLookup) -> None:
    assert lookup.meaning("Colour", "plain") is None, "nothing to expand"


def test_a_term_no_permissible_value_means_is_read_as_its_text(lookup: SchemaLookup) -> None:
    assert lookup.enum_text("Colour", Literal("plain")) == "plain", "the term's own text"


def test_a_value_outside_an_enum_is_named_in_the_refusal(lookup: SchemaLookup) -> None:
    slot = SlotDefinition("colour", range="Colour")

    with pytest.raises(BadQuery, match="mauve"):
        typed_value(lookup.view, slot, "mauve")


async def test_only_the_keys_a_graph_names_are_named(toy_session: Session) -> None:
    await toy_session._scope.update(  # no public write of a bare file key
        f'INSERT DATA {{ GRAPH <urn:g> {{ <urn:s> <{v.FILE_KEY}> "kept" }} }}'
    )

    assert await toy_session.named_file_keys(["kept", "gone"]) == {"kept"}, "the named one"
    assert await toy_session.named_file_keys([]) == set(), "none asked, none named"


async def test_a_graph_that_was_not_loaded_is_named_in_the_refusal(one_book: Session) -> None:
    with pytest.raises(NotFound, match="urn:not-loaded"):
        await one_book.loaded_graph(book_iri(1), "urn:not-loaded")


class _Guard:
    """Refuses the predicate ``secret``; ``asked`` records the classes each referrer is asked for."""

    def __init__(self) -> None:
        self.asked: list[tuple[list[str], str]] = []

    def refused_slot(self, predicate: str) -> str | None:
        return "secret" if predicate == "urn:secret" else None

    def refuses_predicate(self, classes, predicate: str) -> bool:
        self.asked.append((sorted(classes), predicate))
        return False


class _Scope:
    """A scope that answers every ``SELECT`` with ``found`` and keeps the text asked."""

    def __init__(self, found: list, guard: _Guard) -> None:
        self.found, self.checking, self.texts = found, guard, []
        self.registry = URIRef(f"{TENANT}/registry")

    def graph(self, iri: str) -> URIRef:
        return URIRef(f"{iri}/graph")

    async def rows(self, text: str) -> list:
        self.texts.append(text)
        return self.found


def reads(scope: _Scope, dependent_records: tuple = ()) -> AggregateReads:
    rules = SimpleNamespace(dependent_records=dependent_records)
    return AggregateReads(scope, rules, None)  # type: ignore[arg-type]


class _Row(dict):
    __getattr__ = dict.__getitem__


async def test_a_referrer_is_judged_by_the_class_of_the_statements_subject() -> None:
    guard = _Guard()
    found = [
        _Row(referrer="urn:a", subject_class="urn:Part", p="urn:p", **{"class": "urn:Whole"}),
        _Row(referrer="urn:a", subject_class=None, p="urn:q", **{"class": "urn:Whole"}),
    ]
    scope = _Scope(found, guard)

    await reads(scope, ((URIRef("urn:Comment"), URIRef("urn:about")),)).referrer_rows("urn:x")

    assert guard.asked == [(["urn:Part"], "urn:p"), (["urn:Whole"], "urn:q")], "part, else whole"
    assert "urn:Comment" in scope.texts[0], "the links of dependent records are left out"


async def test_a_predicate_no_class_lets_the_caller_read_states_nothing() -> None:
    secret, open_ = URIRef("urn:secret"), URIRef("urn:open")
    scope = _Scope([_Row(p=secret, o=URIRef("urn:1")), _Row(p=open_, o=URIRef("urn:2"))], _Guard())

    found = await reads(scope).root_values(book_iri(1), [secret, open_])

    assert found == {secret: set(), open_: {URIRef("urn:2")}}, "only the refused one is emptied"


async def test_no_text_is_read_of_a_predicate_the_caller_may_not_read() -> None:
    scope = _Scope([], _Guard())

    assert await reads(scope).root_texts([author_iri(1)], URIRef("urn:secret")) == {}
    assert scope.texts == [], "nothing is asked"


class _Model(BaseModel):
    counts: dict[str, int]


class _Checked(BaseModel):
    code: str

    @field_validator("code")
    @classmethod
    def _matches(cls, value: str) -> str:
        raise ValueError(f"Invalid code format: {value}")


@pytest.mark.parametrize(
    ("error", "text"),
    [
        (
            lambda: _Model(counts={"a": "x"}),
            "counts.a: Input should be a valid integer, unable to parse string as an integer",
        ),
        (
            lambda: _Model(counts={"a": "x", "b": "y"}),
            "counts.a: Input should be a valid integer, unable to parse string as an integer; "
            "counts.b: Input should be a valid integer, unable to parse string as an integer",
        ),
        (lambda: _Checked(code="x"), "code: value_error"),
    ],
    ids=["one-fault", "two-faults", "a-message-with-the-value"],
)
def test_the_log_text_of_a_validation_error_names_each_field_and_fault(error, text: str) -> None:
    with pytest.raises(ValidationError) as caught:
        error()

    assert error_text(caught.value) == text, "the fields and faults, never the value"


def test_the_log_text_of_another_error_is_its_message() -> None:
    assert error_text(RuntimeError("boom")) == "boom", "the message"


@pytest.mark.spec(
    "rp-observability", "Log records carry a constant message and conventional attributes"
)
@pytest.mark.parametrize(
    ("cause", "kept"),
    [
        pytest.param(KeyError("boom"), True, id="quotes-no-value"),
        pytest.param(StoredDataInvalid("holds a value"), False, id="can-quote-a-value"),
        pytest.param(RelativeIriRefused("an-iri-sent"), False, id="quotes-an-iri-sent"),
    ],
)
def test_an_error_is_traceable_only_if_none_it_came_from_can_quote_a_value(
    cause: Exception, kept: bool
) -> None:
    error = RuntimeError("a read failed")
    error.__cause__ = cause
    assert traceable(error) is (error if kept else None), "what a record takes as its exc_info"


def test_generated_models_lists_its_classes_by_name() -> None:
    assert GeneratedModels([books]).classes()["Book"] is Book, "each class under its name"
