"""The input types of a document, and the plain JSON body one says (graphql-read-write D-10)."""

from types import SimpleNamespace
from typing import Any, cast

import pytest
from graphql import (
    ExecutionResult,
    GraphQLArgument,
    GraphQLBoolean,
    GraphQLField,
    GraphQLInputObjectType,
    GraphQLObjectType,
    GraphQLSchema,
    get_named_type,
    graphql_sync,
    validate_schema,
)

from rdf_persistence import service_view
from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.graphql_inputs import Inputs, body_of
from rdf_persistence.api.entrypoints.graphql_types import Types
from tests.fixtures.library.domain.generated.books import (
    Book,
    Chapter,
    Checksum,
    DigitalFormat,
    Genre,
    Note,
    PrintFormat,
)
from tests.toy_service import ToyService
from tests.toy_service import body_of as rest_body
from tests.unit.api.graphql_kit import named_kit
from tests.unit.api.transition_scene import library_with

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "A refused mutation carries the HTTP API's problem"
)

WRITES = "GraphQL writes aggregates as the HTTP API does"
IRI = "https://example.org/library/thing/1"
PARTS = ["Chapter", "Note", "MarginNote", "PrintFormat", "DigitalFormat", "Checksum"]
TITLE = {"@value": "Dune", "@language": "en"}


@pytest.fixture(scope="module")
def toy() -> ToyService:
    return ToyService()


@pytest.fixture(scope="module")
def forms(toy: ToyService) -> dict[str, Any]:
    return toy.app.openapi()["components"]["schemas"]


def inputs_of(kit: ServiceKit) -> Inputs:
    """The input types of ``kit``, with the names its read types have taken."""
    served = list(kit.documents.aggregates.values())
    return Inputs(kit.view, Types(kit.view, served).names)


def required(of: GraphQLInputObjectType) -> set[str]:
    return {str(f.out_name) for f in of.fields.values() if str(f.type).endswith("!")}


def keys(of: GraphQLInputObjectType) -> set[str]:
    return {str(f.out_name) for f in of.fields.values()}


def writable(form: dict[str, Any]) -> set[str]:
    return {k for k, v in form["properties"].items() if not v.get("readOnly")} - {"type"}


def reached(of: GraphQLInputObjectType) -> dict[str, GraphQLInputObjectType]:
    """Every input type ``of`` leads to, itself included, by name."""
    found = {of.name: of}
    pending = [of]
    for current in pending:  # grows while types are met
        for field in current.fields.values():
            below = get_named_type(field.type)
            if isinstance(below, GraphQLInputObjectType) and below.name not in found:
                found[below.name] = below
                pending.append(below)
    return found


def send(of: GraphQLInputObjectType, value: Any) -> tuple[ExecutionResult, list[Any]]:
    """Ask a field that takes ``of`` with ``value`` as its variable; also what reached the resolver."""
    got: list[Any] = []
    field = GraphQLField(
        GraphQLBoolean,
        args={"input": GraphQLArgument(of)},
        resolve=lambda *_, **arguments: got.append(arguments["input"]),
    )
    schema = GraphQLSchema(query=GraphQLObjectType("Query", {"f": field}))
    assert not validate_schema(schema), "the input types make a valid schema"
    query = f"query($v: {of.name}) {{ f(input: $v) }}"
    return graphql_sync(schema, query, variable_values={"v": value}), got


def coerced(of: GraphQLInputObjectType, value: Any) -> Any:
    result, got = send(of, value)
    assert result.errors is None, result.errors
    return got[0]


@pytest.mark.parametrize(
    "name", ["Author", "Book", "Display", "Loan", "Magazine", "Shelf", "SpecialIssue", "Term"]
)
def test_a_document_takes_the_slots_of_its_rest_write_form(
    toy: ToyService, forms: dict[str, Any], name: str
) -> None:
    inputs, cls = inputs_of(toy.kit), toy.kit.view.get_class(name)
    made, patch = inputs.input_of(cls), inputs.patch_of(cls)
    form = forms[f"{name}Write"]
    assert (made.name, patch.name) == (f"{name}Input", f"{name}Patch"), "the names of D-10"
    assert keys(made) == keys(patch) == writable(form), "the writable properties of the form"
    assert required(made) == set(form.get("required", [])), "non-null as the form requires"
    assert required(patch) == set(), "a patch requires nothing"
    for of in (made, patch):
        assert coerced(of, None) is None, f"{of.name} makes a valid schema"


@pytest.mark.parametrize("name", PARTS)
def test_a_part_takes_the_slots_of_its_write_form_and_an_id(
    toy: ToyService, forms: dict[str, Any], name: str
) -> None:
    book = inputs_of(toy.kit).input_of(toy.kit.view.get_class("Book"))
    part = reached(book)[f"{name}Input"]
    form = forms[f"{name}Write"]
    assert keys(part) == writable(form) | {"id"}, "a stored part is named by its id"
    assert required(part) == set(form.get("required", [])), "non-null as the form requires"


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("written_by", "ID"),
        ("sequel_of", "ID"),
        ("assigned_to", "[ID!]"),
        ("authors", "[String!]"),
        ("titles", "[LangString!]"),
        ("formats", "[FormatOneOf!]"),
        ("chapters", "[ChapterInput!]"),
    ],
)
def test_a_field_is_typed_by_what_it_holds(toy: ToyService, field: str, expected: str) -> None:
    book = inputs_of(toy.kit).input_of(toy.kit.view.get_class("Book"))
    assert str(book.fields[field].type) == expected, field


def test_a_part_of_several_classes_is_one_of_them(toy: ToyService) -> None:
    book = inputs_of(toy.kit).input_of(toy.kit.view.get_class("Book"))
    choice = reached(book)["FormatOneOf"]
    assert choice.is_one_of, "graphql-core enforces the choice"
    assert set(choice.fields) == {"digitalFormat", "printFormat"}, "one field per member"


def full_book() -> dict[str, Any]:
    note = {"label": "n", "description": "d", "text": "t", "shade": "red", "about": IRI}
    note["class"] = [IRI]
    checksum = {"algorithm": "sha256", "value": "00"}
    return {
        "label": "Dune",
        "description": "A planet.",
        "isbn": "9780441172719",
        "titles": [TITLE],
        "authors": ["Herbert"],
        "published": "1965-08-01",
        "genre": "fiction",
        "shelf": IRI,
        "sequel_of": IRI,
        "written_by": IRI,
        "assigned_to": [IRI],
        "workflow_status": IRI,
        "chapters": [{"number": 1, "notes": [{"note": note}]}],
        "formats": [
            {"printFormat": {"pages": 412, "printed_by": IRI}},
            {"digitalFormat": {"file_size": 3, "checksums": [checksum]}},
        ],
    }


def the_same_book_over_rest() -> dict[str, Any]:
    note = Note.model_construct(
        label="n", description="d", text="t", shade="red", about=IRI, class_=[IRI]
    )
    digital = DigitalFormat.model_construct(
        file_size=3, checksums=[Checksum.model_construct(algorithm="sha256", value="00")]
    )
    book = Book.model_construct(
        label="Dune",
        description="A planet.",
        isbn="9780441172719",
        titles=[],
        authors=["Herbert"],
        published=None,
        genre=Genre.FICTION,
        shelf=IRI,
        sequel_of=IRI,
        written_by=IRI,
        assigned_to=[IRI],
        workflow_status=IRI,
        chapters=[Chapter.model_construct(number=1, notes=[note])],
        formats=[PrintFormat.model_construct(pages=412, printed_by=IRI), digital],
    )
    # a language string and a date are the JSON a client writes, not what the model holds
    return {**rest_body(book), "titles": [TITLE], "published": "1965-08-01"}


def test_the_body_of_a_full_input_is_rest_s_body_of_the_book(toy: ToyService) -> None:
    book = inputs_of(toy.kit).input_of(toy.kit.view.get_class("Book"))
    sent = full_book()
    assert set(sent) == set(book.fields), "the input says every field"
    assert body_of(coerced(book, sent)) == the_same_book_over_rest(), "REST's body"


@pytest.mark.parametrize(
    "sent", [{}, {"label": None}, {"chapters": [{"number": None}]}, {"authors": []}]
)
def test_null_is_kept_apart_from_left_out(toy: ToyService, sent: dict[str, Any]) -> None:
    patch = inputs_of(toy.kit).patch_of(toy.kit.view.get_class("Book"))
    assert body_of(coerced(patch, sent)) == sent, "a null stays, a key not sent is absent"


@pytest.mark.parametrize(
    "formats",
    [
        [{"printFormat": {}, "digitalFormat": {}}],
        [{}],
        [{"printFormat": None}],
    ],
)
def test_a_choice_takes_exactly_one_member(toy: ToyService, formats: list[Any]) -> None:
    patch = inputs_of(toy.kit).patch_of(toy.kit.view.get_class("Book"))
    result, got = send(patch, {"formats": formats})
    assert result.errors, "graphql-core refuses it"
    assert not got, "before anything runs"


MAPPED = """
classes:
  Box:
    attributes:
      id: {identifier: true}
      label: {required: true}
      mark: {required: true, annotations: {rp_graphql_name: shelfMark}}
      stamp: {required: true, annotations: {toolkit_filled: true}}
      inner: {range: Tray, inlined: true, annotations: {owned: true}}
    annotations: {rp_derived: label}
  Tray:
    attributes:
      deeper: {range: Tray, inlined: true, annotations: {owned: true}}
"""


def test_a_mapped_name_comes_out_as_the_json_name() -> None:
    kit = named_kit(MAPPED)
    box = inputs_of(kit).input_of(kit.view.get_class("Box"))
    sent = {"shelfMark": "A1", "inner": {"deeper": {"deeper": {}}}}
    expected = {"mark": "A1", "inner": {"deeper": {"deeper": {}}}}
    assert body_of(coerced(box, sent)) == expected, "the JSON name; a part may hold its own class"


def test_a_derived_slot_is_not_required_and_a_filled_one_is_no_field() -> None:
    kit = named_kit(MAPPED)
    box = inputs_of(kit).input_of(kit.view.get_class("Box"))
    assert set(box.fields) == {"label", "shelfMark", "inner"}, "no id, no service-written slot"
    assert required(box) == {"mark"}, "a transformer may fill label"


@pytest.mark.parametrize("taken", ["BoxInput", "BoxPatch"])
def test_a_class_that_has_an_input_s_name_is_refused(taken: str) -> None:
    kit = named_kit(f"classes:\n  Box:\n    attributes: {{a: {{}}}}\n  {taken}: {{}}\n")
    inputs, box = inputs_of(kit), kit.view.get_class("Box")
    make = inputs.input_of if taken.endswith("Input") else inputs.patch_of
    with pytest.raises(ValueError, match=f"'{taken}', the name of the class {taken}"):
        make(box)


BOOK_PARTS = "    attributes:\n      formats:\n"
PART = "{range: %s, inlined: true, annotations: {owned: true}}"
FILLED = "{annotations: {toolkit_filled: true}}"
# Seal has only a service-written slot, Casing only a Seal, Loop only itself; of the two choices,
# Cover has one member with a slot to send and Stamp has none.
SEALED = f"""
  Seal: {{attributes: {{sealed_at: {FILLED}}}}}
  Casing: {{attributes: {{inner_seal: {PART % "Seal"}}}}}
  Loop: {{attributes: {{next_loop: {PART % "Loop"}}}}}
  Cover: {{abstract: true}}
  ClothCover: {{is_a: Cover, attributes: {{cloth: {{}}}}}}
  PlainCover: {{is_a: Cover, attributes: {{covered_at: {FILLED}}}}}
  Stamp: {{abstract: true}}
  InkStamp: {{is_a: Stamp, attributes: {{inked_at: {FILLED}}}}}
  WaxStamp: {{is_a: Stamp, attributes: {{waxed_at: {FILLED}}}}}
"""
HELD = {"seal": "Seal", "casing": "Casing", "loop": "Loop", "cover": "Cover", "stamp": "Stamp"}


@pytest.fixture(scope="module")
def sealed(toy: ToyService, tmp_path_factory: pytest.TempPathFactory) -> ServiceKit:
    """A stand-in kit of the toy library whose books also hold the parts of ``SEALED``.

    No app is started on it: that needs generated write forms the added classes do not have.
    """
    slots = "".join(f"      {slot}: {PART % kind}\n" for slot, kind in HELD.items())
    schema = library_with(
        tmp_path_factory.mktemp("sealed"),
        (BOOK_PARTS, BOOK_PARTS.replace("      formats", f"{slots}      formats")),
        ("\nslots:\n", f"{SEALED}\nslots:\n"),
    )
    stand_in = SimpleNamespace(view=service_view(schema), documents=toy.kit.documents)
    return cast(ServiceKit, stand_in)


@pytest.mark.spec("rp-graphql-surface", WRITES, "a write is the HTTP API's write")
@pytest.mark.parametrize("form", ["input_of", "patch_of"])
def test_a_slot_whose_part_has_nothing_to_send_is_left_out(
    toy: ToyService, sealed: ServiceKit, form: str
) -> None:
    made, plain = (
        getattr(inputs_of(kit), form)(kit.view.get_class("Book")) for kit in (sealed, toy.kit)
    )
    assert coerced(made, None) is None, "graphql-core finds nothing wrong in the schema"
    assert keys(made) == keys(plain) | {"loop", "cover"}, "only the empty parts are left out"
    assert set(reached(made)["CoverOneOf"].fields) == {"clothCover"}, "and the empty member"


@pytest.mark.spec("rp-graphql-surface", WRITES, "a write is the HTTP API's write")
@pytest.mark.parametrize(("name", "sends"), [("Casing", False), ("Loop", True)])
def test_a_class_that_holds_only_empty_parts_has_nothing_to_send(
    sealed: ServiceKit, name: str, sends: bool
) -> None:
    found = inputs_of(sealed).has_fields(sealed.view.get_class(name))
    assert found is sends, "a part of its own class is something to send"
