"""Steps of ``langstring.feature``: a book's titles keep the language they were written in (langstring-support, stage 2).

The scenarios run the toy service on the fakes: HTTP for the reads, writes and listings, its kit's
sessions for the read-modify-write and the stored data only a raw write can leave (PD-18), and
the generator on a temporary schema for the refusals of the model. The toy ``Book`` has no
``subtitle``: its string slot ``isbn`` stands for it, the one the mapper tests also use.
"""

import asyncio
import contextlib
import io
import json
import re
import shutil
from collections.abc import Awaitable
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from rdflib import XSD, Graph, Literal, URIRef
from rdflib.term import Node

from rdf_persistence import aggregate_rules
from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.core.domain.media import JSON, JSON_LD, TURTLE
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.testkit import FakeStore, assert_isomorphic
from rdf_persistence_generation.cli import main as generate
from rdf_persistence_generation.exceptions import SchemaGenerationError
from tests.fixtures.library.domain.generated.books import Book
from tests.measures import FIXTURE, SCHEMA
from tests.scene import Scene
from tests.toy import TITLE, toy_mapper
from tests.toy_service import DUNE_BODY, ToyService, principal_of

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A language tag is never dropped",
    "a plain-JSON write of value objects",
    part=True,
)
SPEC_SCENARIOS = {
    "A language on a detail that has none is refused, not dropped": pytest.mark.spec(
        "rp-service-api", "A language tag is never dropped", "a tagged literal in a string slot"
    ),
    "A model may not turn an inherited plain text into a language string": pytest.mark.spec(
        "rp-generation",
        "A language-string slot keeps one range and stays out of unique keys",
        "a range narrowed to a language string",
    ),
    "A title needs a well-formed language": pytest.mark.spec(
        "rp-generation",
        "A slot can hold language-tagged strings",
        "an untagged value in a language-string field",
    ),
    "A title stored without a language is refused, not guessed": pytest.mark.spec(
        "rp-service-api",
        "A language tag is never dropped",
        "an untagged literal in a language-string slot",
    ),
    "A title with a malformed language is refused": pytest.mark.spec(
        "rp-service-api", "A language tag is never dropped", "a malformed language tag in a write"
    ),
    "Changing another detail of the book keeps its titles' languages": pytest.mark.spec(
        "rp-service-api", "A language tag is never dropped", "a read-modify-write keeps the tags"
    ),
    "Every format shows each title with its language": pytest.mark.spec(
        "rp-service-api",
        "A language tag is never dropped",
        "every format shows each title with its language",
    ),
    "Titles cannot be filtered on": pytest.mark.spec(
        "rp-service-api",
        "A language tag is never dropped",
        "a listing filter on a language-string slot",
    ),
    "Titles cannot make a book unique": pytest.mark.spec(
        "rp-generation",
        "A language-string slot keeps one range and stays out of unique keys",
        "a language string in a unique key",
    ),
}

scenarios("langstring.feature")

ADA = principal_of("ada")
ISBN = URIRef("http://purl.org/ontology/bibo/isbn")
MEDIA_TYPES = {"plain JSON": JSON, "JSON-LD": JSON_LD, "Turtle": TURTLE}
PAIRS = re.compile(r'"([^"]*)" in "([^"]*)"')
SUBTITLE = "isbn"  # the toy Book's string slot that stands for the feature's subtitle
UNSET = {"modified", "contributor", SUBTITLE}  # what a rewrite of the subtitle moves


def folded(tag: str | None) -> str | None:
    """A language tag without regard to case (D-16): the case a format shows it in is not compared."""
    return tag.lower() if tag else tag


def no_rule(old: Any, new: Any, principal: Any, reader: Any) -> None:
    """A write rule that accepts everything: it makes the write guard read the stored book (PD-18)."""
    return None


class Run:
    """One toy service with a book, and what the scenario has seen of it so far."""

    def __init__(self) -> None:
        self.runner = asyncio.Runner()
        self.stack = AsyncExitStack()
        self.store = FakeStore()
        self.toy = ToyService(
            self.store, aggregate_validators=dict([aggregate_rules(Book, no_rule)])
        )
        self.raw = ToyService(self.store)  # the same data, with no rule: it takes a raw write
        self.scene: Scene
        self.answer: httpx.Response | None = None
        self.titles_before: set[tuple[str, str | None]] = set()
        self.book_before: dict = {}
        self.graph_before = Graph()
        self.refusal: Exception | None = None
        self.model: Book | None = None
        self.generated: tuple[int, str] | None = None
        self.schema_text = ""

    def go[T](self, work: Awaitable[T]) -> T:
        return self.runner.run(work)  # type: ignore[arg-type]

    def close(self) -> None:
        self.go(self.stack.aclose())
        self.runner.close()

    @property
    def book(self) -> str:
        return self.scene.book_iri

    def headers(self, **extra: str) -> dict[str, str]:
        return self.scene.headers("ada", **extra)

    async def start(self, titles: list[dict]) -> None:
        await self.stack.enter_async_context(self.toy.app.router.lifespan_context(self.toy.app))
        http = await self.stack.enter_async_context(self.toy.client())
        self.scene = await Scene.set_up(self.toy, http)
        async with self.session() as session:  # stored as written, whatever a format does to a tag
            work = UnitOfWork(session, toy_mapper())
            book = await work.get(Book, self.book)
            kept = [Literal(t["@value"], lang=t["@language"]) for t in titles]
            work.add(book.model_copy(update={"titles": kept}))
            await work.commit()
        answer = await self.get(JSON)
        self.scene.book_etag = answer.headers["etag"]
        self.titles_before = await self.titles()
        self.book_before = await self.dumped()
        self.graph_before = await self.graph()

    async def put(self, body: Any, media_type: str = JSON) -> httpx.Response:
        answer = await self.scene.http.put(
            self.scene.book,
            content=json.dumps(body),
            headers=self.headers(**{"If-Match": self.scene.book_etag, "Content-Type": media_type}),
        )
        if answer.status_code == 200:
            self.scene.book_etag = answer.headers["etag"]
        return answer

    async def get(self, media_type: str, path: str | None = None) -> httpx.Response:
        return await self.scene.http.get(
            path or self.scene.book, headers=self.headers(Accept=media_type)
        )

    def session(self, service: ToyService | None = None):
        return (service or self.toy).kit.session(self.scene.tenant_iri, ADA)

    async def stored(self) -> Book:
        async with self.session() as session:
            return await UnitOfWork(session, toy_mapper()).get(Book, self.book)

    async def titles(self) -> set[tuple[str, str | None]]:
        return {(str(t), folded(t.language)) for t in (await self.stored()).titles or []}

    async def dumped(self) -> dict:
        return (await self.stored()).model_dump(exclude=UNSET, mode="json")

    async def graph(self) -> Graph:
        async with self.session() as session:
            graph: Graph = (await session.get_graph(self.book))[0]
            return graph

    async def inject(self, drop_titles: bool, *extra: tuple[Node, Node, Node]) -> None:
        """Rewrite the stored book with ``extra`` triples no write of the toolkit leaves (PD-18)."""
        stored = await self.stored()
        book = stored.model_copy(update={"titles": None} if drop_titles else {})
        async with self.session(self.raw) as session:
            version = (await session.get_graph(self.book))[2]
            triples = [*toy_mapper().to_triples(book), *extra]
            await session.replace_graph(self.book, triples, version)
        self.model = stored
        self.graph_before = await self.graph()

    async def attempt(self, work: Awaitable[Any]) -> None:
        try:
            await work
        except StoredDataInvalid as refusal:
            self.refusal = refusal


@pytest.fixture
def run():
    current = Run()
    yield current
    current.close()


def _value_objects(pairs: list[tuple[str, str]]) -> list[dict]:
    return [{"@value": text, "@language": tag} for text, tag in pairs]


@given(
    parsers.re(
        r"Ada's library holds a book titled (?P<pairs>\"[^\"]*\" in \"[^\"]*\""
        r"(?: and \"[^\"]*\" in \"[^\"]*\")*)"
    )
)
def _library(run: Run, pairs: str) -> None:
    run.go(run.start(_value_objects(PAIRS.findall(pairs))))


# -- a read-modify-write through a session ----------------------------------------------------------


@when("Ada changes the book's subtitle through a session")
def _change_subtitle(run: Run) -> None:
    async def change() -> None:
        async with run.session() as session:
            work = UnitOfWork(session, toy_mapper())
            book = await work.get(Book, run.book)
            work.add(book.model_copy(update={SUBTITLE: "Arrakis, revised"}))
            await work.commit()

    run.go(change())


@then(
    parsers.re(
        r"the book's titles are (?P<pairs>\"[^\"]*\" in \"[^\"]*\""
        r"(?: and \"[^\"]*\" in \"[^\"]*\")*)$"
    )
)
def _titles_are(run: Run, pairs: str) -> None:
    written = {(text, folded(tag)) for text, tag in PAIRS.findall(pairs)}
    assert run.go(run.titles()) == written, (
        "the stored titles are the written ones, each with its language in any case"
    )


@then("the book's titles are unchanged")
def _titles_unchanged(run: Run) -> None:
    assert run.go(run.titles()) == run.titles_before, "the titles are as they were"


@then("the stored book is otherwise as it was")
def _otherwise_as_it_was(run: Run) -> None:
    assert run.go(run.dumped()) == run.book_before, (
        "every slot but the subtitle and the tracking is as it was"
    )
    assert run.go(run.stored()).isbn == "Arrakis, revised", "the subtitle is the changed one"


# -- every format ---------------------------------------------------------------------------------


@when(parsers.parse("Ada reads the book as {representation}"))
def _read(run: Run, representation: str) -> None:
    run.answer = run.go(run.get(MEDIA_TYPES[representation]))
    assert run.answer.status_code == 200, run.answer.text


def _shown(answer: httpx.Response) -> set[tuple[str, str | None]]:
    media_type = answer.headers["content-type"].split(";")[0]
    if media_type == TURTLE:
        parsed = Graph().parse(data=answer.text, format="turtle")
        return {(str(o), folded(getattr(o, "language", None))) for o in parsed.objects(None, TITLE)}
    return {(t["@value"], folded(t["@language"])) for t in answer.json()["titles"]}


@then('each title is shown with its language, "en" and "FR" in any case')
def _each_title_shown(run: Run) -> None:
    assert run.answer is not None, "the book was read"
    assert _shown(run.answer) == {("Dune", "en"), ("Dune", "fr")}, (
        "both titles come with the language they were written in, whatever its case"
    )


# -- a write ---------------------------------------------------------------------------------------


@when(
    parsers.re(
        r'Ada replaces the book\'s titles with "(?P<text>[^"]*)" in "(?P<tag>[^"]*)", in plain JSON'
    )
)
def _replace(run: Run, text: str, tag: str) -> None:
    run.answer = run.go(run.put({**DUNE_BODY, "titles": _value_objects([(text, tag)])}))


@when(
    parsers.re(
        r'Ada replaces the book\'s titles with "(?P<text>[^"]*)" with no language, in plain JSON'
    )
)
def _replace_untagged(run: Run, text: str) -> None:
    run.answer = run.go(run.put({**DUNE_BODY, "titles": [text]}))


@when(
    parsers.re(
        r'Ada replaces the book\'s titles with "(?P<text>[^"]*)" in "(?P<tag>[^"]*)" '
        r"followed by a line break, in (?P<format>plain JSON|JSON-LD)"
    )
)
def _replace_malformed(run: Run, text: str, tag: str, format: str) -> None:
    async def write() -> httpx.Response:
        titles = _value_objects([(text, f"{tag}\n")])
        if format == "plain JSON":
            return await run.put({**DUNE_BODY, "titles": titles})
        shown = (await run.get(JSON_LD)).json()  # the book as served, its context included
        return await run.put({**shown, "titles": titles}, JSON_LD)

    run.answer = run.go(write())


@then(
    parsers.re(
        r"the answer is (?P<status>\d+) with a problem response(?P<naming> naming the titles)?$"
    )
)
def _problem(run: Run, status: str, naming: str | None) -> None:
    assert run.answer is not None, "the request was made"
    assert run.answer.status_code == int(status), (
        f"the answer is {status}: {run.answer.status_code} {run.answer.text}"
    )
    assert run.answer.headers["content-type"].startswith("application/problem+json"), (
        "the answer is a problem response"
    )
    if naming:
        assert "titles" in run.answer.json().get("detail", ""), (
            f"the problem names the titles: {run.answer.text}"
        )


# -- stored data no write of the toolkit leaves ------------------------------------------------------


@given(parsers.re(r'the stored book\'s subtitle holds "(?P<text>[^"]*)" in "(?P<tag>[^"]*)"'))
def _tagged_subtitle(run: Run, text: str, tag: str) -> None:
    run.go(run.inject(False, (URIRef(run.book), ISBN, Literal(text, lang=tag))))


@given(parsers.re(r'the stored book\'s titles hold "(?P<text>[^"]*)" with no language'))
def _untagged_title(run: Run, text: str) -> None:
    run.go(run.inject(True, (URIRef(run.book), TITLE, Literal(text))))


@when(parsers.re(r"the book is read (?P<how>through a session|by a guard before a write)"))
def _read_stored(run: Run, how: str) -> None:
    async def by_a_guard() -> None:
        assert run.model is not None, "the book was read before it was spoiled"
        changed = run.model.model_copy(update={"label": "Dune, revised"})
        async with run.session() as session:
            version = (await session.get_graph(run.book))[2]
            await session.replace_graph(run.book, toy_mapper().to_triples(changed), version)

    run.go(run.attempt(run.stored() if how == "through a session" else by_a_guard()))


@then(parsers.re(r"the read is refused naming the book's (?P<slot>subtitle|titles)$"))
def _refused_read(run: Run, slot: str) -> None:
    named = {"subtitle": f"Book.{SUBTITLE}", "titles": "Book.titles"}[slot]
    assert isinstance(run.refusal, StoredDataInvalid), "the read was refused as invalid stored data"
    assert named in str(run.refusal), f"the refusal names the class and the slot: {run.refusal}"


@then("the stored book is unchanged")
def _stored_unchanged(run: Run) -> None:
    assert_isomorphic(run.go(run.graph()), run.graph_before)


# -- listing ---------------------------------------------------------------------------------------


@when(parsers.re(r'Ada lists the books whose titles (?P<operator>equal|contain) "(?P<text>[^"]*)"'))
def _list(run: Run, operator: str, text: str) -> None:
    sign = {"equal": "=", "contain": "~="}[operator]
    run.answer = run.go(run.get(JSON, f"{run.scene.tenant}/books?titles{sign}{text}"))


# -- the generator ---------------------------------------------------------------------------------

MODEL = """\
id: https://example.org/ns/shelf
name: shelf
title: Shelf
version: "1"
description: A model of books, for the refusals of the generator (langstring-support PD-20).
prefixes:
  ms: https://example.org/ns/shelf#
  dcterms: http://purl.org/dc/terms/
  linkml: https://w3id.org/linkml/
  rp: https://meaningfy.ws/ns/rdf-persistence#
default_prefix: ms
default_range: string
imports:
  - linkml:types
  - rdf_persistence/model/rp_core
  - rdf_persistence/model/rp_annotations
annotations:
  module_kind: domain

classes:
  Book:
    title: Book
    description: A book.
    class_uri: ms:Book
    mixins: [AggregateRoot, Described]
    slots: [titles]
{extra}    annotations:
      rp_path: books
      database: tenant

slots:
  titles:
    title: Titles
    description: The titles of the book.
    slot_uri: dcterms:title
    range: lang_string
    multivalued: {multivalued}
"""
NARROWED = "    slot_usage:\n      label:\n        range: lang_string\n"
KEYED = "    unique_keys:\n      by_titles:\n        unique_key_slots: [titles]\n"


@given("a model whose book narrows the inherited label to a language string")
def _narrowed(run: Run) -> None:
    run.schema_text = MODEL.format(extra=NARROWED, multivalued="true")


@given("a model whose book is unique by its titles")
def _keyed(run: Run) -> None:
    run.schema_text = MODEL.format(extra=KEYED, multivalued="false")  # a key slot is single-valued


@when("the model is generated")
def _generate(run: Run, tmp_path: Path) -> None:
    shutil.copytree(FIXTURE, tmp_path, dirs_exist_ok=True)
    (tmp_path / SCHEMA).write_text(run.schema_text)
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        try:
            code = generate(["--project", str(tmp_path / "pyproject.toml")])
        except (
            SchemaGenerationError
        ) as refusal:  # the generator's own refusal, naming class and slot
            code = 1
            said.write(str(refusal))
    run.generated = (code, said.getvalue())


@then(parsers.re(r"the generation is refused naming the book and its (?P<slot>label|titles)$"))
def _generation_refused(run: Run, slot: str) -> None:
    assert run.generated is not None, "the model was generated"
    code, said = run.generated
    assert code != 0, f"the generator refuses the model: {said}"
    assert "Book" in said, f"the refusal names the book: {said}"
    assert slot in said, f"the refusal names its {slot}: {said}"


# -- Python ----------------------------------------------------------------------------------------

TITLES = {
    '"Dune" with no language': Literal("Dune"),
    '"Dune" typed as a number': Literal("Dune", datatype=XSD.integer),
    '"Dune" in the language "not a tag!"': {"@value": "Dune", "@language": "not a tag!"},
    '"Dune" in "en" with a line break': Literal("Dune", lang="en\n"),
}


@when(parsers.re(r"a developer builds a book whose title is (?P<title>.+)$"))
def _build(run: Run, title: str) -> None:
    try:
        Book(id="https://example.org/books/1", label="Dune", titles=[TITLES[title]])
    except ValueError as refusal:  # pydantic's ValidationError is one
        run.refusal = refusal


@then("it is refused naming the titles")
def _build_refused(run: Run) -> None:
    assert run.refusal is not None, "the book was refused"
    assert "titles" in str(run.refusal), f"the refusal names the titles: {run.refusal}"
