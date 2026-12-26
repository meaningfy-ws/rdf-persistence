"""The annotations the toolkit reads from a schema (dependent-aggregates PD-1)."""

from pathlib import Path

import pytest
from linkml_runtime.linkml_model.annotations import Annotation
from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.schema.services.schema import metamodel_importmap
from rdf_persistence.schema.services.schema_annotations import annotation, graphql_name

MODEL = Path(__file__).parents[3] / "rdf_persistence" / "model"

pytestmark = pytest.mark.spec("rp-metamodel", "A root may depend on another root")


def test_rp_dependent_on_is_an_annotation_the_toolkit_reads() -> None:
    assert RpAnnotation("rp_dependent_on") is RpAnnotation.RP_DEPENDENT_ON, (
        "the tag is one entry of the annotation enum"
    )
    cls = ClassDefinition(name="Result")
    cls.annotations["rp_dependent_on"] = Annotation(tag="rp_dependent_on", value="run")
    assert annotation(cls, RpAnnotation.RP_DEPENDENT_ON) == "run", (
        "the annotation reads as the name of the pointer slot"
    )


def test_rp_delete_with_referenced_is_an_annotation_the_toolkit_reads() -> None:
    tag = RpAnnotation("rp_delete_with_referenced")  # red: no member
    assert tag is RpAnnotation.RP_DELETE_WITH_REFERENCED, (
        "the tag is one entry of the annotation enum"
    )
    cls = ClassDefinition(name="Result")
    cls.annotations["rp_delete_with_referenced"] = Annotation(
        tag="rp_delete_with_referenced", value="true"
    )
    assert annotation(cls, tag) == "true", "the annotation reads as its value"


@pytest.mark.spec("rp-metamodel", "A toolkit class says whether a consumer may extend it")
def test_the_extension_tags_are_annotations_the_toolkit_reads() -> None:
    values = (
        SchemaView(str(MODEL / "rp.yaml"), importmap=metamodel_importmap())
        .get_enum("RpAnnotation")
        .permissible_values
    )
    for name, member in (("rp_extends", "RP_EXTENDS"), ("rp_extensible", "RP_EXTENSIBLE")):
        assert RpAnnotation(name) is getattr(RpAnnotation, member), f"{name} is an enum entry"
        assert values[name].description, f"{name} carries a description"


@pytest.mark.spec(
    "rp-metamodel",
    "A toolkit class says whether a consumer may extend it",
    "the extensible classes",
)
def test_only_comment_is_extensible() -> None:
    view = SchemaView(str(MODEL / "rp.yaml"), importmap=metamodel_importmap())
    extensible = {
        name
        for name, cls in view.all_classes().items()
        if "rp_extensible" in cls.annotations and cls.annotations["rp_extensible"].value
    }
    assert extensible == {"Comment"}, "the extensible classes are Comment alone"


@pytest.mark.spec("rp-graphql-surface", "The model can state a GraphQL name")
@pytest.mark.parametrize("definition", [ClassDefinition, SlotDefinition])
def test_the_graphql_name_the_model_states_reads_as_written(
    definition: type[ClassDefinition | SlotDefinition],
) -> None:
    element = definition(name="page-count")
    assert graphql_name(element) is None, "the model states no name"
    element.annotations["rp_graphql_name"] = Annotation(tag="rp_graphql_name", value="pageCount")
    assert graphql_name(element) == "pageCount", "the stated name keeps its case"
