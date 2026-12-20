"""Write transformers: registration, selection and running (generic-write-contract PD-4, DEC-5, DEC-8, DEC-9)."""

from collections.abc import Callable, Sequence
from typing import Any

import pytest
from pydantic import BaseModel
from rdflib import RDF, Graph, URIRef

from rdf_persistence import InvalidBody, Principal, RuleRefusal
from rdf_persistence.collaboration.services.rule_types import AggregateReader, WriteTransformer
from rdf_persistence.collaboration.services.write_transformers import (
    WriteTransformers,
    run_write_transformers,
)
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import fake_session
from tests.toy import ADA, TOY_SCHEMA, shelf_iri

pytestmark = pytest.mark.spec("rp-service-api", "A consumer derives slots on the generic writes")

FOLDER = TOY_SCHEMA.parent
TOY_NS = "https://example.org/ns/library#"
WRITTEN = ("Book", "Shelf", "Magazine")
WHO = Principal(id=ADA)
FIELDS = frozenset({"label", "isbn"})


def no_decode(name: str, iri: str, graph: Graph, tracked_in: URIRef | None) -> BaseModel:
    return Old(label=name)


class Old(BaseModel):
    label: str = "old"


def registry(
    mapping: dict[str, Sequence[WriteTransformer]],
    decode: Callable[..., BaseModel] = no_decode,
    written: Sequence[str] = WRITTEN,
) -> WriteTransformers:
    return WriteTransformers(
        load_schema(TOY_SCHEMA),
        mapping,
        FOLDER,
        decode=decode,
        written=written,
        tenant_root="Library",
    )


def derives(old: Any, body: Any, who: Any, reader: Any) -> dict[str, Any]:
    return {"isbn": "derived"}


def labelled(label: str) -> WriteTransformer:
    def rule(old: Any, body: Any, who: Any, reader: Any) -> dict[str, Any]:
        return {"label": label}

    return rule


@pytest.mark.parametrize(
    ("key", "reason"),
    [
        ("Nope", "not a class"),
        ("Library", "tenant root"),
        ("Scan", "no class written"),
        ("Chapter", "no root derives from it"),
    ],
)  # DEC-9
def test_a_key_that_would_never_run_is_refused_naming_it(key: str, reason: str):
    with pytest.raises(ValueError, match=f"{key}.*{reason}"):
        registry({key: [derives]})


@pytest.mark.spec(
    "rp-service-api", "A consumer derives slots on the generic writes", confidence="medium"
)
def test_a_non_callable_rule_is_a_type_error_naming_its_key():
    with pytest.raises(TypeError, match="Shelf"):
        registry({"Shelf": ["not callable"]})  # type: ignore[list-item]


@pytest.mark.spec(
    "rp-service-api", "A consumer derives slots on the generic writes", confidence="medium"
)
@pytest.mark.parametrize(
    ("key", "name", "applies"),
    [
        ("Shelf", "Shelf", True),
        ("Shelf", "Book", False),
        ("LendingItem", "Magazine", True),  # a child of the key
        ("Magazine", "LendingItem", True),  # a parent of the key
    ],
)
def test_a_class_is_served_when_a_key_is_among_its_ancestors_or_descendants(
    key: str, name: str, applies: bool
):
    assert registry({key: [derives]}).applies_to(name) is applies, f"{key} for {name}"


def test_select_gives_a_parents_rule_before_the_classes():
    parent, own = labelled("parent"), labelled("own")
    selected = registry({"Magazine": [own], "LendingItem": [parent]}).select("Magazine")
    assert selected == (parent, own), "most general class first"
    assert registry({"Shelf": [own]}).select("Book") == (), "no rule, none selected"


@pytest.mark.spec(
    "rp-service-api", "A consumer derives slots on the generic writes", confidence="medium"
)
async def test_the_reader_answers_for_the_writer_over_its_own_context():
    async with fake_session() as session:
        reader = registry({"Shelf": [derives]}).reader(session)
        assert await reader.classes_of(shelf_iri(1)) == frozenset(), (
            "an absent aggregate has no class"
        )


@pytest.mark.spec(
    "rp-service-api", "A consumer derives slots on the generic writes", confidence="medium"
)
def test_decode_stored_gives_the_model_and_refuses_a_root_that_does_not_decode():
    transformers = registry({"Shelf": [derives]})
    iri = shelf_iri(1)
    typed = Graph()
    typed.add((URIRef(iri), RDF.type, URIRef(TOY_NS + "Shelf")))
    assert transformers.decode_stored(iri, (typed, URIRef(iri), "v1")).model_dump() == {
        "label": "Shelf"
    }, "decoded as its class"
    with pytest.raises(RuntimeError, match="does not decode"):
        transformers.decode_stored(iri, (Graph(), URIRef(iri), "v1"))


# Running (PD-4, DEC-5, DEC-8)


class NoReader:
    async def classes_of(self, iri: str) -> frozenset[str]:
        return frozenset()

    async def aggregate(self, iri: str) -> BaseModel | None:
        return None

    async def find(self, cls: type[BaseModel], **equals: object) -> list[str]:
        return []


READER: AggregateReader = NoReader()


async def derives_async(old: Any, body: Any, who: Any, reader: Any) -> dict[str, Any]:
    return {"isbn": "late"}


def returns_none(old: Any, body: Any, who: Any, reader: Any) -> None:
    return None


def sees_label(old: Any, body: Any, who: Any, reader: Any) -> dict[str, Any]:
    return {"isbn": body["label"]}


class Problem:
    detail = "refused"


def mutates(old: Any, body: Any, who: Any, reader: Any) -> None:
    body["label"] = "changed"
    old.label = "changed"


def refuses_invalid(old: Any, body: Any, who: Any, reader: Any) -> None:
    raise InvalidBody("refused")


def refuses_with_problem(old: Any, body: Any, who: Any, reader: Any) -> None:
    raise RuleRefusal(Problem())


def has_a_bug(old: Any, body: Any, who: Any, reader: Any) -> None:
    raise KeyError("missing")


def returns_a_list(old: Any, body: Any, who: Any, reader: Any) -> Any:
    return [("isbn", "x")]


def sets(key: str) -> WriteTransformer:
    def rule(old: Any, body: Any, who: Any, reader: Any) -> dict[str, Any]:
        return {key: "x"}

    return rule


async def run(*rules: WriteTransformer, body: dict[str, Any] | None = None) -> dict[str, Any]:
    return await run_write_transformers(
        rules, Old(), {"label": "l"} if body is None else body, WHO, READER, fields=FIELDS
    )


@pytest.mark.parametrize(
    ("rules", "expected"),
    [
        ((returns_none,), {"label": "l"}),
        ((derives,), {"label": "l", "isbn": "derived"}),
        ((derives_async,), {"label": "l", "isbn": "late"}),
        ((labelled("two"), sees_label), {"label": "two", "isbn": "two"}),  # a later rule sees it
    ],
)
async def test_the_slots_a_rule_returns_are_merged_into_the_body(
    rules: tuple[WriteTransformer, ...], expected: dict[str, Any]
):
    assert await run(*rules) == expected


@pytest.mark.parametrize("raised", [InvalidBody, RuleRefusal])
async def test_a_refusal_passes_as_it_is(raised: type[Exception]):
    rule = refuses_invalid if raised is InvalidBody else refuses_with_problem
    with pytest.raises(raised, match="refused"):
        await run(rule)


async def test_any_other_error_is_a_bug_naming_the_rule():
    with pytest.raises(RuntimeError, match="write transformer has_a_bug raised KeyError"):
        await run(has_a_bug)


async def test_a_result_that_is_no_mapping_is_a_type_error_naming_the_rule():
    with pytest.raises(TypeError, match="write transformer returns_a_list returns a mapping"):
        await run(returns_a_list)


@pytest.mark.parametrize("key", ["nope", "id", "type", "created"])
async def test_a_key_that_is_no_field_a_client_writes_is_a_bug_naming_rule_and_key(key: str):
    with pytest.raises(RuntimeError, match=rf"write transformer .*rule sets '{key}'"):
        await run(sets(key))


async def test_the_callers_body_and_old_model_are_left_as_they_were():
    body = {"label": "l"}
    old = Old()
    await run_write_transformers((mutates, derives), old, body, WHO, READER, fields=FIELDS)
    assert body == {"label": "l"}, "the body is copied"
    assert old == Old(), "the old model is copied"
