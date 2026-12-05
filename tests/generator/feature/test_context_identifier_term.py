"""Steps of ``context_identifier_term.feature``: the identifier keeps the term ``id`` (#612, D-3, DEC-5, DEC-6).

Each scenario writes a tiny schema to ``tmp_path`` and renders its context, as the context step does.
"""

import json
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence_generation.exceptions import SchemaGenerationError
from rdf_persistence_generation.extensions.jsonld_context import render_context

pytestmark = pytest.mark.spec(
    "rp-generation",
    "The identifier keeps its JSON-LD term",
    "a class that narrows the field keeps the identifier's term",
)
SPEC_SCENARIOS = {
    "A field shown as id beside the identifier": pytest.mark.spec(
        "rp-generation",
        "The identifier keeps its JSON-LD term",
        "a field named id beside the identifier",
    ),
    "A field that is used as a list in one class keeps its new term there": pytest.mark.spec(
        "rp-generation",
        "The identifier keeps its JSON-LD term",
        "the new term in a class that makes it a list",
    ),
    "A field named id that is not the identifier is refused": pytest.mark.spec(
        "rp-generation",
        "The identifier keeps its JSON-LD term",
        "a field named like the identifier is refused",
    ),
    "A model with no identifier keeps its id field": pytest.mark.spec(
        "rp-generation",
        "The identifier keeps its JSON-LD term",
        "a model with no identifier keeps its id field",
    ),
}

scenarios("context_identifier_term.feature")

HEADER = """id: https://example.org/ns/terms
name: terms
title: Terms
description: Slots shown as id beside the identifier.
prefixes: {terms: "https://example.org/ns/terms#", linkml: "https://w3id.org/linkml/"}
default_prefix: terms
default_range: string
imports: [linkml:types]
"""
IDENTIFIER = "  id: {identifier: true, range: uriorcurie, slot_uri: terms:id}\n"
RESULT_ID = "  result_id: {alias: id, slot_uri: terms:resultId}\n"
RESULT_IRI = "resultId"  # compacted against the default prefix, the context's @vocab


def _schema(slots: str, classes: str) -> str:
    return f"{HEADER}classes:\n{classes}slots:\n{slots}"


def _holder(slot_usage: str = "") -> str:
    return f"  Holder:\n    description: Holds the slots.\n    slots: [id, result_id]\n{slot_usage}"


@pytest.fixture
def model() -> dict:
    return {}


@given("a model whose objects have an identifier shown as id")
def identified(model: dict) -> None:
    model["identifier"] = IDENTIFIER


@given(
    parsers.parse('a field "result id" that is also shown as id, declared {order} the identifier')
)
def result_id_in_order(model: dict, order: str) -> None:
    slots = (
        RESULT_ID + model["identifier"] if order == "before" else model["identifier"] + RESULT_ID
    )
    model["text"] = _schema(slots, _holder())


@given('a field "result id" that is also shown as id and is a list in one class')
def result_id_listed(model: dict) -> None:
    listed = "  Lister:\n    description: Lists them.\n    slots: [id, result_id]\n"
    listed += "    slot_usage:\n      result_id: {multivalued: true}\n"
    model["text"] = _schema(model["identifier"] + RESULT_ID, _holder() + listed)


@given('a field "result id" that is also shown as id, narrowed by one class')
def result_id_narrowed(model: dict) -> None:
    usage = "    slot_usage:\n      result_id: {required: true}\n"
    model["text"] = _schema(model["identifier"] + RESULT_ID, _holder(usage))


@given("a model whose objects have an identifier named iri and shown as id")
def identified_as_iri(model: dict) -> None:
    model["identifier"] = "  iri: {identifier: true, alias: id, range: uriorcurie}\n"


@given("a second field named id that is not the identifier")
def second_id(model: dict) -> None:
    holder = "  Holder:\n    description: Holds the slots.\n    slots: [iri, id]\n"
    model["text"] = _schema(model["identifier"] + "  id: {slot_uri: terms:other}\n", holder)


@given("a model with no identifier")
def unidentified(model: dict) -> None:
    model["identifier"] = ""


@given('a field "event id" shown as id')
def event_id(model: dict) -> None:
    holder = "  Holder:\n    description: Holds the slot.\n    slots: [event_id]\n"
    model["text"] = _schema("  event_id: {alias: id, slot_uri: terms:eventId}\n", holder)


@when("the developer generates the JSON-LD context", target_fixture="outcome")
def generate(model: dict, tmp_path: Path) -> dict:
    schema = tmp_path / "terms.yaml"
    schema.write_text(model["text"], encoding="utf-8")
    try:
        return {"context": json.loads(render_context(schema))["@context"]}
    except SchemaGenerationError as error:
        return {"error": error}


@then("id stands for the node's identifier")
def id_is_the_identifier(outcome: dict) -> None:
    assert outcome["context"].get("id") == "@id", (
        f"id is not the identifier: {outcome['context'].get('id')}"
    )


@then('the field "result id" has the term result_id')
def result_id_term(outcome: dict) -> None:
    term = outcome["context"].get("result_id") or {}
    assert term.get("@id") == RESULT_IRI, f"result_id's term: {term}"


@then("that class lists its values under the term result_id")
def listed_under_result_id(outcome: dict) -> None:
    scoped = outcome["context"]["Lister"]["@context"]["result_id"]
    assert scoped.get("@container") == "@set", f"the class does not list result_id: {scoped}"


@then("generation fails naming the second field and the term id")
def refused(outcome: dict) -> None:
    error = str(outcome.get("error"))
    assert "slot id:" in error, f"the refusal does not name the slot: {outcome}"
    assert "term 'id'" in error, f"the refusal does not name the term: {outcome}"


@then('id stands for the field "event id"')
def id_is_event_id(outcome: dict) -> None:
    term = outcome["context"].get("id")
    iri = term.get("@id") if isinstance(term, dict) else term
    assert iri == "eventId", f"id is not event_id's: {term}"
