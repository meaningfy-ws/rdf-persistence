"""The file-class check (file-routes-per-class D-1): a file tag sits only on a class that keeps a file.

``rp_max_file_bytes`` is read for a class that is, or derives from, ``StoredFile``; on any other class
the generator names the class and the tag.
"""

from collections.abc import Iterator

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_roots import is_stored_file, stored_file_class
from rdf_persistence_generation.generated.rp_generation import BoundaryRule, CheckProblem
from rdf_persistence_generation.problems import rule_problem

FILE_TAGS = (
    RpAnnotation.RP_MAX_FILE_BYTES,
    RpAnnotation.RP_MEDIA_TYPE_FROM_EXTENSION,
    RpAnnotation.RP_LOAD_AS_GRAPH,
)


def file_class_problems(view: SchemaView, classes: list[ClassDefinition]) -> Iterator[CheckProblem]:
    """A problem for each class that carries a file tag without being, or deriving from, ``StoredFile``."""
    stored = stored_file_class(view)
    for cls in classes:
        for tag in FILE_TAGS:
            if annotation_text(cls, tag) is not None and not is_stored_file(
                view, cls, stored_file=stored
            ):
                yield rule_problem(
                    BoundaryRule.FILE_CLASS,
                    str(cls.name),
                    f"carries {tag.value} but neither is nor derives from StoredFile: "
                    "drop the tag, or mix StoredFile into the class",
                )
