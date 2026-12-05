"""Steps of ``class_hierarchy_parts.feature``, stage 1: a part is written as the class it names (D-5).

Over HTTP on the toy library. The world and its harness are those of ``holder_steps``. Stage 2: the create
refusal of the shelves (task 2.2, S7); the referrers' scenario (S8, task 2.3) lives in aggregate_referrers.feature.
"""

import json
from collections.abc import Iterator

import httpx
import pytest
from pytest_bdd import given, parsers, scenario, then, when

from rdf_persistence.core.domain.media import JSON, JSON_LD
from tests.feature import holder_steps
from tests.feature.holder_steps import ADA, World
from tests.toy_service import EXAMPLE_POLICY, assert_problem, body_of, dune_book, nesting_shelf

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A plain JSON part is typed by the class it names",
    "a part without a type over an abstract range",
)

# The world fixture and the steps the other holder features share, registered as fixtures of this module too.
globals().update(
    {name: fixture for name, fixture in vars(holder_steps).items() if name.startswith("pytestbdd_")}
    | {"world": holder_steps.world}
)

FEATURE = "class_hierarchy_parts.feature"


class Draft:
    """What the scenario has built or read, and what the library held before it wrote."""

    def __init__(self) -> None:
        self.books_before: set[str] = set()
        self.shelves_before: set[str] = set()
        self.body: dict = {}
        self.read: dict = {}
        self.etag = ""
        self.author = ""


@pytest.fixture
def draft() -> Iterator[Draft]:
    yield Draft()


@pytest.mark.spec(
    "rp-service-api",
    "A plain JSON part is typed by the class it names",
    "a read then a replace keeps both kinds",
)
@scenario(FEATURE, "A read then a replace keeps both kinds of format and of note")
def test_a_read_then_a_replace_keeps_both_kinds_of_format_and_of_note():
    """A book read as plain JSON is replaced by that body and reads back the same."""


@scenario(FEATURE, "A format that names no kind is refused with the kinds it may name")
def test_a_format_that_names_no_kind_is_refused_with_the_kinds_it_may_name():
    """Each example is a plain JSON part with no kind, over the abstract format."""


@scenario(FEATURE, "A linked-data format typed only as a format is refused")
def test_a_linked_data_format_typed_only_as_a_format_is_refused():
    """A JSON-LD part typed as the abstract class alone answers the same."""


@pytest.mark.spec("rp-service-api", "A plain JSON part is typed by the class it names")
@scenario(FEATURE, "A format that names a kind of note is refused")
def test_a_format_that_names_a_kind_of_note_is_refused():
    """A class outside the format's family is refused as it always was."""


@pytest.mark.spec(
    "rp-service-api", "A plain JSON part is typed by the class it names", "a typed part"
)
@scenario(FEATURE, "A format that names its kind is stored as that kind")
def test_a_format_that_names_its_kind_is_stored_as_that_kind():
    """A typed part is stored, and reads back as its class."""


@pytest.mark.spec(
    "rp-service-api",
    "A plain JSON part is typed by the class it names",
    "the refusal does not depend on the IRI policy",
)
@scenario(FEATURE, "The refusal is the same when a part's IRI names its kind")
def test_the_refusal_is_the_same_when_a_part_iri_names_its_kind():
    """Under a policy whose part IRIs carry the kind, an untyped part is refused all the same."""


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a subclass with a path of its own created through its parent's path",
)
@scenario(FEATURE, "A study shelf is created only at its own path")
def test_a_study_shelf_is_created_only_at_its_own_path():
    """A study shelf through the shelves' path is refused, alone, in a batch or in linked data; a special shelf is accepted."""


@pytest.mark.spec(
    "rp-service-api",
    "A plain JSON part is typed by the class it names",
    "a plain JSON read of a part stored as the abstract class",
)
@scenario(FEATURE, "A plain JSON read of a part stored as the abstract class is refused")
def test_a_plain_json_read_of_a_part_stored_as_the_abstract_class_is_refused():
    """Plain JSON refuses the stored part as the mapper does; linked data shows it as stored (DD-21)."""


def _items(world: World, route: str) -> list[dict]:
    listed = world.run(world.get(route))
    assert listed.status_code == 200, listed.text
    return listed.json()["items"]


def _books(world: World) -> set[str]:
    return {str(item["id"]) for item in _items(world, "books")}


def _shelves(world: World) -> set[str]:
    return {str(item["id"]) for item in _items(world, "shelves")}


@given(
    parsers.parse("the library service runs under a policy whose part IRIs name the part's kind")
)
def _policy(world: World) -> None:
    world.restart(EXAMPLE_POLICY)


@given("Ada has a library")
def _library(world: World, draft: Draft) -> None:
    draft.books_before = _books(world)
    draft.shelves_before = _shelves(world)


@given(
    "a book with a print format of 300 pages printed by an author and a digital format with one checksum"
)
def _book_with_formats(world: World, draft: Draft) -> None:
    world.run(world.make("authors", "author", {"label": "Herbert", "description": "An author."}))
    draft.body = body_of(dune_book("Dune")) | {
        "formats": [
            {"type": "PrintFormat", "pages": 300, "printed_by": world.iris["author"]},
            {
                "type": "DigitalFormat",
                "file_size": 4,
                "checksums": [{"algorithm": "sha256", "value": "abc"}],
            },
        ]
    }


@given("a chapter of the book with a note and a margin note on the left side")
def _book_with_chapter(world: World, draft: Draft) -> None:
    note = {"type": "Note", "label": "n", "description": "d", "text": "t"}
    margin = {"type": "MarginNote", "label": "m", "description": "d", "margin_side": "left"}
    draft.body["chapters"] = [{"number": 1, "notes": [note, margin]}]
    world.run(world.make("books", "book", draft.body))


def _book_path(world: World) -> str:
    return f"books/{world.id_of('book')}"


@when("Ada reads the book")
def _read(world: World, draft: Draft) -> None:
    answer = world.run(world.get(_book_path(world)))
    assert answer.status_code == 200, answer.text
    draft.read, draft.etag = answer.json(), answer.headers["etag"]


@when("Ada replaces the book with what she read")
def _replace(world: World, draft: Draft) -> None:
    world.answer = world.run(
        world.http.put(
            f"{world.scene.tenant}/{_book_path(world)}",
            json=draft.read,
            headers=world.scene.headers(ADA, **{"If-Match": draft.etag, "Content-Type": JSON}),
        )
    )


@then("the replace is accepted")
def _replaced(world: World) -> None:
    assert world.answer is not None, "the book was replaced"
    assert world.answer.status_code == 200, world.answer.text


def _read_back(world: World) -> dict:
    answer = world.run(world.get(_book_path(world)))
    assert answer.status_code == 200, answer.text
    return answer.json()


def _in_any_order(value):
    """``value`` with every list sorted by its items' JSON (ids included): a read body lists a slot's values in no set order (the framing walks an unordered graph)."""
    if isinstance(value, dict):
        return {k: _in_any_order(v) for k, v in value.items()}
    if isinstance(value, list):
        items = [_in_any_order(v) for v in value]
        return sorted(items, key=lambda v: json.dumps(v, sort_keys=True))
    return value


def _without_stamps(body: dict) -> dict:
    kept = {k: v for k, v in body.items() if k not in {"modified", "contributor"}}
    return _in_any_order(kept)


@then("the book read back is unchanged")
def _unchanged(world: World, draft: Draft) -> None:
    assert _without_stamps(_read_back(world)) == _without_stamps(draft.read), (
        "the replace kept every part as it was read"
    )


def _format(world: World, kind: str) -> dict:
    (found,) = [f for f in _read_back(world)["formats"] if f["type"] == kind]
    return found


@then("its print format has 300 pages and names the author by IRI")
def _print_format(world: World) -> None:
    printed = _format(world, "PrintFormat")
    assert printed["pages"] == 300, "its pages"
    assert printed["printed_by"] == world.iris["author"], "the author is an IRI"


@then("its digital format holds its checksum nested")
def _digital_format(world: World) -> None:
    (checksum,) = _format(world, "DigitalFormat")["checksums"]
    assert checksum["algorithm"] == "sha256", "the checksum is nested in the format"


@then("its note is a plain note and its margin note keeps the left side")
def _notes(world: World) -> None:
    notes = _read_back(world)["chapters"][0]["notes"]
    assert sorted(n["type"] for n in notes) == ["MarginNote", "Note"], "each note keeps its kind"
    (margin,) = [n for n in notes if n["type"] == "MarginNote"]
    assert margin["margin_side"] == "left", "the margin note keeps its side"


def _post(world: World, body: dict, content_type: str = JSON) -> None:
    world.answer = world.run(
        world.http.post(
            f"{world.scene.tenant}/books",
            content=json.dumps(body),
            headers=world.scene.headers(ADA, **{"Content-Type": content_type}),
        )
    )


@when(parsers.parse("Ada creates a book with the formats {formats}"))
def _create(world: World, formats: str) -> None:
    _post(world, body_of(dune_book("Dune")) | {"formats": json.loads(formats)})


@when("Ada creates a book in linked data with a format typed only as a format")
def _create_linked(world: World) -> None:
    body = {
        "@context": world.service.kit.documents.context,
        "type": "Book",
        "label": "Dune",
        "description": "A planet.",
        "formats": [{"type": "Format"}],
    }
    _post(world, body, JSON_LD)


def _answer(world: World) -> httpx.Response:
    assert world.answer is not None, "the book was sent"
    return world.answer


@then(parsers.parse("the create is refused as an invalid body naming {names}"))
@then(parsers.parse("that operation is refused as an invalid body naming {names}"))
def _refused(world: World, names: str) -> None:
    problem = assert_problem(_answer(world), 422, "invalid-body")
    for name in names.replace(" and ", ", ").split(", "):
        assert name in str(problem.detail), f"the refusal names {name}: {problem.detail}"


@then("the create is accepted")
def _accepted(world: World) -> None:
    assert _answer(world).status_code == 201, _answer(world).text
    world.iris["book"] = str(_answer(world).json()["id"])


@then("no book is stored")
def _none_stored(world: World, draft: Draft) -> None:
    assert _books(world) == draft.books_before, "the library holds the books it held"


def _shelf_body(kind: str) -> dict:
    return body_of(nesting_shelf("Study", nests=False)) | {"type": kind}


def _post_shelf(world: World, body: dict, content_type: str = JSON) -> None:
    world.answer = world.run(
        world.http.post(
            f"{world.scene.tenant}/shelves",
            content=json.dumps(body),
            headers=world.scene.headers(ADA, **{"Content-Type": content_type}),
        )
    )


@when("Ada creates a shelf whose kind is study shelf at the shelves' path")
def _create_study_shelf(world: World) -> None:
    _post_shelf(world, _shelf_body("StudyShelf"))


@when("Ada creates a shelf whose kind is special shelf at the shelves' path")
def _create_special_shelf(world: World) -> None:
    _post_shelf(world, _shelf_body("SpecialShelf"))


@when("Ada creates a study shelf as one operation of a batch at the shelves' path")
def _create_study_shelf_in_a_batch(world: World) -> None:
    batch = {
        "operations": [{"method": "POST", "rp_path": "shelves", "body": _shelf_body("StudyShelf")}]
    }
    world.answer = world.run(
        world.http.post(
            f"{world.scene.tenant}/rp-transactions",
            content=json.dumps(batch),
            headers=world.scene.headers(ADA, **{"Content-Type": JSON}),
        )
    )


@when(
    "Ada creates a linked-data shelf typed both special shelf and study shelf at the shelves' path"
)
def _create_two_typed_shelf(world: World) -> None:
    body = {
        "@context": world.service.kit.documents.context,
        "type": ["SpecialShelf", "StudyShelf"],
        "label": "Study",
        "description": "A shelf.",
        "member_class": "Book",
    }
    _post_shelf(world, body, JSON_LD)


@then("no shelf is stored")
def _no_shelf_stored(world: World, draft: Draft) -> None:
    assert _shelves(world) == draft.shelves_before, "the library holds the shelves it held"


@then("a special shelf is stored")
def _special_shelf_stored(world: World, draft: Draft) -> None:
    (added,) = [i for i in _items(world, "shelves") if str(i["id"]) not in draft.shelves_before]
    assert added["type"] == "SpecialShelf", "the shelves' route reads it as a special shelf"


LIB = "https://example.org/ns/library#"
RETYPE_PRINT_FORMAT = (
    f"DELETE {{ GRAPH ?g {{ ?part a <{LIB}PrintFormat> }} }} "
    f"INSERT {{ GRAPH ?g {{ ?part a <{LIB}Format> }} }} "
    f"WHERE {{ GRAPH ?g {{ ?part a <{LIB}PrintFormat> }} }}"
)


@given("the store holds the book's print format typed only as a format")
def _store_print_format_as_format(world: World) -> None:
    kit = world.service.kit
    database = kit.tenancy.database_of(kit.tenant_iri(world.scene.tenant.rsplit("/", 1)[-1]))
    world.run(world.service.store.update(database, RETYPE_PRINT_FORMAT))


def _read_as(world: World, media_type: str) -> None:
    world.answer = world.run(
        world.http.get(
            f"{world.scene.tenant}/{_book_path(world)}",
            headers=world.scene.headers(ADA, Accept=media_type),
        )
    )


@when("Ada reads the book as plain JSON")
def _read_json(world: World) -> None:
    _read_as(world, JSON)


@when("Ada reads the book as linked data")
def _read_linked_data(world: World) -> None:
    _read_as(world, JSON_LD)


@then("the read is refused as an internal error")
def _read_refused(world: World) -> None:
    problem = assert_problem(_answer(world), 500, "internal-error")
    assert "Book.formats" in str(problem.detail) or problem.detail is None, f"{problem.detail}"


@then("the read shows the print format typed as a format")
def _read_shows_format(world: World) -> None:
    assert _answer(world).status_code == 200, _answer(world).text
    kinds = sorted(str(f["type"]) for f in _answer(world).json()["formats"])
    assert kinds == ["DigitalFormat", "Format"], (
        f"the part keeps the type it is stored with: {kinds}"
    )


@then("the book read back holds a print format of 300 pages")
def _holds_print_format(world: World) -> None:
    printed = _format(world, "PrintFormat")
    assert printed["pages"] == 300, "its pages"
