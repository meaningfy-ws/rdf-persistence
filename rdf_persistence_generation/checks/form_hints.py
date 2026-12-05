"""The form-hints check (D-10): an ``rp_editor`` or ``rp_viewer`` names an editor or viewer ``FORM_TERMS`` defines."""

from collections.abc import Iterator

from linkml_runtime.linkml_model.meta import Element

from rdf_persistence.schema.services.schema_structure import annotation_text
from rdf_persistence_generation.extensions.form_hints import FORM_TERMS
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    GenerationAnnotation,
    HardRule,
)
from rdf_persistence_generation.problems import rule_problem


def form_hint_problems(element: Element) -> Iterator[CheckProblem]:
    """A problem when the element's editor or viewer is not in the table, naming it, the value and the names."""
    for tag, allowed in (
        (GenerationAnnotation.RP_EDITOR, FORM_TERMS.editors),
        (GenerationAnnotation.RP_VIEWER, FORM_TERMS.viewers),
    ):
        value = annotation_text(element, tag)
        if value is not None and value not in allowed:
            yield rule_problem(
                HardRule.FORM_HINTS,
                str(element.name),
                f"{tag.value}: {value!r} is not one of {', '.join(sorted(allowed))}",
            )
