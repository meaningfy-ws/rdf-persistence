"""An aggregate survives JSON, RDF and a frame unchanged (PD-27 item 4, PD-12)."""

import subprocess
import sys
from functools import cache
from pathlib import Path
from types import SimpleNamespace

import pytest
from hypothesis import find, given
from hypothesis import strategies as st
from linkml_runtime.linkml_model.meta import ClassDefinition
from pydantic import TypeAdapter
from rdflib import Graph, Literal

from rdf_persistence.core.domain.lang_string import LangString
from rdf_persistence.schema.services.schema_structure import generation_view
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.testkit.conformance import Conformance
from rdf_persistence_generation.testkit.roundtrip import round_trip
from rdf_persistence_generation.testkit.strategies import IRI_BASE, _part, aggregate

pytestmark = pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact", confidence="medium"
)

ROOT = Path(__file__).parents[3]
HIERARCHY_SCHEMA = Path(__file__).parents[1] / "fixtures" / "hierarchy" / "hier_books.yaml"
TOY_SCHEMA = ROOT / "tests" / "fixtures" / "library" / "library.yaml"
METAMODEL_SCHEMA = ROOT / "rdf_persistence" / "model" / "rp.yaml"
TOY_AGGREGATES = ["Book", "Scan", "Library", "LibraryAccess"]


@cache
def opened(schema: Path) -> Conformance:
    """The schema and its generated artefacts, opened once; not a fixture, so that Hypothesis does not
    print them into a failure's repr. The freshness plugin has checked the files this session."""
    return Conformance.of(schema)


@pytest.mark.parametrize("class_name", TOY_AGGREGATES)
@given(data=st.data())
def test_a_toy_aggregate_survives_json_rdf_and_a_frame(
    class_name: str, data: st.DataObject
) -> None:
    toy = opened(TOY_SCHEMA)
    round_trip(toy, data.draw(aggregate(toy, class_name)), class_name)


@pytest.mark.spec(
    "rp-testkit",
    "The aggregate strategy draws what the class accepts",
    "a reference collection's member class",
)
@pytest.mark.parametrize(
    ("class_name", "slot", "expected_type", "expected_value"),
    [
        ("BookCollection", "member_class", str, "Book"),  # equals_string
        ("Shelf", "member_class", str, None),  # no equals_string: a free draw
        ("Display", "features", list, None),  # made multivalued and required by the class
    ],
    ids=["equals-string", "free-draw", "multivalued-by-slot-usage"],
)
@given(data=st.data())
def test_the_strategy_draws_a_slot_as_the_class_uses_it(
    class_name: str, slot: str, expected_type: type, expected_value: object, data: st.DataObject
) -> None:
    toy = opened(TOY_SCHEMA)
    drawn = data.draw(aggregate(toy, class_name))
    value = getattr(drawn, slot)
    assert isinstance(value, expected_type), f"{class_name}.{slot} is drawn as {value!r}"
    assert expected_value is None or value == expected_value, (
        f"{class_name}.{slot} is drawn as {value!r}, not {expected_value!r}"
    )
    assert value, f"{class_name}.{slot} is drawn empty"
    round_trip(toy, drawn, class_name)


@pytest.mark.spec(
    "rp-testkit", "The aggregate strategy draws what the class accepts", confidence="medium"
)
@given(data=st.data())
def test_the_strategy_draws_a_lang_string_as_a_tagged_literal(data: st.DataObject) -> None:
    """Book.titles is a multivalued lang_string: each item is a lower-case tagged ``Literal``."""
    toy = opened(TOY_SCHEMA)
    titles = data.draw(aggregate(toy, "Book")).model_dump().get("titles") or []  # optional
    adapter = TypeAdapter(LangString)
    for title in titles:
        assert isinstance(title, Literal), f"a title is drawn as {title!r}, not a Literal"
        assert title.language, f"the title {title!r} has no language tag"
        assert title.language == title.language.lower(), f"the tag of {title!r} is not lower-case"
        assert adapter.validate_python(title) == title, f"LangString refuses {title!r}"


@given(data=st.data())
def test_the_tenant_access_record_survives_json_rdf_and_a_frame(data: st.DataObject) -> None:
    """Its internal database name is drawn and kept on the object, but never crosses the context."""
    metamodel = opened(METAMODEL_SCHEMA)
    round_trip(metamodel, data.draw(aggregate(metamodel, "TenantAccess")), "TenantAccess")


def test_a_backslash_followed_by_r_in_text_is_not_read_as_a_carriage_return() -> None:
    toy = opened(TOY_SCHEMA)
    book = toy.models["Book"].model_validate(
        {"id": f"{IRI_BASE}1", "label": "Dune", "description": "\\r"}
    )
    round_trip(toy, book, "Book")


@pytest.mark.spec(
    "rp-generation",
    "A slot named by a Python keyword keeps its schema name on the wire",
    "A part's `class` slot is written and read",
)
def test_a_book_whose_note_sets_a_keyword_named_slot_survives_json_rdf_and_a_frame() -> None:
    """T2: the note's ``class`` slot (field ``class_``) crosses the graph and the frame."""
    toy = opened(TOY_SCHEMA)
    root = f"{IRI_BASE}1"
    note = {"id": f"{root}/parts/n1", "label": "n", "class": [f"{IRI_BASE}kind"]}
    chapter = {"id": f"{root}/parts/c1", "number": 1, "notes": [note]}
    book = toy.models["Book"].model_validate(
        {"id": root, "label": "Dune", "description": "A planet.", "chapters": [chapter]}
    )
    round_trip(toy, book, "Book")


def test_a_round_trip_that_loses_a_value_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    toy = opened(TOY_SCHEMA)
    book = toy.models["Book"].model_validate(
        {"id": f"{IRI_BASE}1", "label": "Dune", "description": "A planet.", "isbn": "9780441172719"}
    )
    real = toy.documents.frame

    def lossy(graph: Graph, cls: ClassDefinition) -> dict:
        return {k: v for k, v in real(graph, cls).items() if k != "isbn"}

    monkeypatch.setattr(toy.documents, "frame", lossy)  # X3
    with pytest.raises(AssertionError, match="objects differ"):
        round_trip(toy, book, "Book")


@pytest.mark.parametrize("member", ["DigitalFormat", "PrintFormat", "Scan"])
def test_an_owned_slot_over_a_family_draws_every_member(member: str) -> None:  # D-14
    view = generation_view(HIERARCHY_SCHEMA, roots=toolkit_roots())
    slot = view.induced_slot("kinds", "Book")
    found = find(_part(SimpleNamespace(view=view), slot, 1), lambda part: part["type"] == member)
    assert found["type"] == member, "the strategy meets this member, never only the abstract range"


@pytest.mark.spec("rp-testkit", confidence="medium")
def test_the_strategies_name_hypothesis_when_it_is_missing() -> None:
    code = "import sys; sys.modules['hypothesis'] = None\nimport rdf_persistence_generation.testkit.strategies"
    run = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert "needs hypothesis" in run.stderr, f"the error does not name the dependency: {run.stderr}"


@pytest.mark.spec(
    "rp-testkit",
    "The model guards are public names of the testkit",
    "importing the testkit stays light",
    confidence="medium",
)
@pytest.mark.slow
def test_the_testkit_and_the_round_trip_do_not_import_hypothesis() -> None:
    code = (
        "import sys, rdf_persistence_generation.testkit, rdf_persistence_generation.testkit.roundtrip\n"
        "sys.exit('hypothesis' in sys.modules)"
    )
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0, (
        "the testkit and the round trip import without hypothesis"
    )
