"""The annotations the toolkit reads from a schema (dependent-aggregates PD-1)."""

import pytest
from linkml_runtime.linkml_model.annotations import Annotation
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.schema.services.schema_annotations import annotation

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
