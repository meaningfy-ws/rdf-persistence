import re
from collections.abc import Iterator
from enum import Enum
from functools import cache

from linkml_runtime.linkml_model.meta import (
    Element,
    SchemaDefinition,
)

from rdf_persistence.core.domain.generated.rp_core import (
    DatabaseKind,
    GraphKind,
    ModuleKind,
    OnReferencedDelete,
    RpAnnotation,
    UniqueScope,
    WritesKind,
)
from rdf_persistence.schema.services.schema import (
    PACKAGE_DIR,
    load_schema,
)
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence_generation.checks.form_hints import form_hint_problems
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    GenerationAnnotation,
    HardRule,
)
from rdf_persistence_generation.problems import rule_problem

CORE_MODEL = PACKAGE_DIR / "model" / "rp_core.yaml"
URL_SEGMENT = "url_segment"  # the slot of rp_core whose pattern every route segment follows
BOOLEAN = ("true", "false")


SEGMENT_ANNOTATIONS = (
    RpAnnotation.RP_PATH,
    RpAnnotation.RP_IRI_TYPE,
)  # the ones a segment of a route or IRI
SLOT_NAME_PATTERN = (
    "^[a-z][a-z0-9_]*$"  # a snake_case LinkML slot name, the value of rp_dependent_on
)
SLOT_NAMES_PATTERN = (
    "^[a-z][a-z0-9_]*( [a-z][a-z0-9_]*)*$"  # snake_case slot names, one space apart: rp_derived
)
POSITIVE_INTEGER_PATTERN = "^[1-9][0-9]*$"  # rp_max_file_bytes
CLASS_NAME_PATTERN = "^[A-Z][A-Za-z0-9]*$"  # a CamelCase LinkML class name, the value of rp_extends
GRAPHQL_NAME_PATTERN = (
    "(?!__)[_A-Za-z][_0-9A-Za-z]*"  # rp_graphql_name; GraphQL keeps the names that start with __
)
PATTERNED_ANNOTATIONS = (
    RpAnnotation.RP_EXTENDS,
    RpAnnotation.RP_GRAPHQL_NAME,
    *SEGMENT_ANNOTATIONS,
    RpAnnotation.WORKFLOW,
    RpAnnotation.RP_DEPENDENT_ON,
    RpAnnotation.RP_DERIVED,
    RpAnnotation.RP_MAX_FILE_BYTES,
)
# Read from the toolkit's own metamodel only (permissible values); `vocabulary.media_types` checks it at import.
METAMODEL_ANNOTATIONS = (RpAnnotation.MEDIA_TYPE,)
# Every annotation the toolkit reads, and the values it accepts (the enums of rp_core). rp_path takes
# a pattern instead, checked on its own.
ALLOWED_ANNOTATIONS = {
    RpAnnotation.DATABASE: tuple(kind.value for kind in DatabaseKind),
    RpAnnotation.GRAPH: tuple(kind.value for kind in GraphKind),
    RpAnnotation.MODULE_KIND: tuple(kind.value for kind in ModuleKind),
    RpAnnotation.RP_WRITES: tuple(kind.value for kind in WritesKind),
    RpAnnotation.RP_ON_REFERENCED_DELETE: tuple(kind.value for kind in OnReferencedDelete),
    RpAnnotation.OWNED: BOOLEAN,
    RpAnnotation.INTERNAL: BOOLEAN,
    RpAnnotation.RP_UNLABELLED: BOOLEAN,
    RpAnnotation.BOOKKEEPING: BOOLEAN,
    RpAnnotation.TOOLKIT_FILLED: BOOLEAN,
    RpAnnotation.PAYLOAD: BOOLEAN,
    RpAnnotation.RP_UNIQUE_SCOPE: tuple(scope.value for scope in UniqueScope),
    RpAnnotation.RP_LOADED_GRAPH: BOOLEAN,
    RpAnnotation.RP_SUMMARY: BOOLEAN,
    RpAnnotation.RP_LOOKUP: BOOLEAN,
    RpAnnotation.RP_SEARCH: BOOLEAN,
    RpAnnotation.RP_MEDIA_TYPE_FROM_EXTENSION: BOOLEAN,
    RpAnnotation.RP_LOAD_AS_GRAPH: BOOLEAN,
    RpAnnotation.RP_DELETE_WITH_REFERENCED: BOOLEAN,
    RpAnnotation.RP_EXTENSIBLE: BOOLEAN,
}


# The annotations of the generation metamodel the check reads, and their values (D-52).
GENERATION_ALLOWED_ANNOTATIONS: dict[Enum, tuple[str, ...]] = {
    GenerationAnnotation.FIELD_NAME: ("slot",),
    GenerationAnnotation.DEFAULT_INSTANCE: ("true", "false"),  # a boolean, read case-blind (D-55)
}


def _annotated_elements(schema: SchemaDefinition) -> Iterator[Element]:
    yield schema
    for cls in schema.classes.values():
        yield cls
        yield from cls.attributes.values()
    yield from schema.slots.values()
    yield from schema.enums.values()


@cache
def segment_pattern() -> str:
    """The pattern an ``rp_path`` or ``rp_iri_type`` value must match: the one of the metamodel's ``url_segment`` slot."""
    return str(load_schema(CORE_MODEL).get_slot(URL_SEGMENT).pattern)


def pattern_of(tag: Enum) -> str:
    """The pattern the value of a patterned annotation must match: slot names for ``rp_dependent_on`` and ``rp_derived``, else a URL segment."""
    if tag == RpAnnotation.RP_DERIVED:
        return SLOT_NAMES_PATTERN
    if tag == RpAnnotation.RP_MAX_FILE_BYTES:
        return POSITIVE_INTEGER_PATTERN
    if tag == RpAnnotation.RP_EXTENDS:
        return CLASS_NAME_PATTERN
    if tag == RpAnnotation.RP_GRAPHQL_NAME:
        return GRAPHQL_NAME_PATTERN
    return SLOT_NAME_PATTERN if tag == RpAnnotation.RP_DEPENDENT_ON else segment_pattern()


def _lowered(element: object, tag: Enum) -> str | None:
    """The lower-cased value of the element's annotation ``tag``, of either annotation enum."""
    text = annotation_text(element, tag)
    return None if text is None else text.lower()


def annotation_problems(schema: SchemaDefinition) -> Iterator[CheckProblem]:
    for element in _annotated_elements(schema):
        name = str(element.name)
        for tag, allowed in (*ALLOWED_ANNOTATIONS.items(), *GENERATION_ALLOWED_ANNOTATIONS.items()):
            value = _lowered(element, tag)
            if value is not None and value not in allowed:
                yield rule_problem(
                    HardRule.ANNOTATION, name, f"{tag.value}: {value!r} is not one of {allowed}"
                )
        for tag in PATTERNED_ANNOTATIONS:
            text = annotation_text(element, tag)
            pattern = pattern_of(tag)
            if text is not None and not re.fullmatch(pattern, text):
                yield rule_problem(
                    HardRule.ANNOTATION,
                    name,
                    f"{tag.value}: {text!r} does not match {pattern}",
                )
        yield from form_hint_problems(element, segment_pattern())
