"""The form-hints check (D-10): an ``rp_editor`` or ``rp_viewer`` names an editor or viewer the enums ``FormEditor`` and ``FormViewer`` define.

A ``slot_group`` must also be a URL segment: the group is the IRI ``<namespace>groups/<name>``.
"""

import re
from collections.abc import Iterator

from linkml_runtime.linkml_model.meta import Element

from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence_generation.form_terms import EDITORS, VIEWERS
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    GenerationAnnotation,
    HardRule,
)
from rdf_persistence_generation.problems import rule_problem


def _group_problems(element: Element, segment: str) -> Iterator[CheckProblem]:
    """A problem when the element's ``slot_group`` is no URL segment: it ends in the group's IRI."""
    group = getattr(element, "slot_group", None)
    if group is not None and not re.fullmatch(segment, str(group)):
        yield rule_problem(
            HardRule.FORM_HINTS,
            str(element.name),
            f"slot_group: {str(group)!r} does not match {segment}",
        )


def form_hint_problems(element: Element, segment: str) -> Iterator[CheckProblem]:
    """A problem when the element's editor or viewer is not in the table, or its group is no URL segment.

    The group name ends in the IRI ``<namespace>groups/<name>``, so it must match ``segment``.
    """
    yield from _group_problems(element, segment)
    for tag, allowed in (
        (GenerationAnnotation.RP_EDITOR, EDITORS),
        (GenerationAnnotation.RP_VIEWER, VIEWERS),
    ):
        value = annotation_text(element, tag)
        if value is not None and value not in allowed:
            yield rule_problem(
                HardRule.FORM_HINTS,
                str(element.name),
                f"{tag.value}: {value!r} is not one of {', '.join(sorted(allowed))}",
            )
