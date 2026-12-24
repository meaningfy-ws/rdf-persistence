"""The LinkML class of a UML class: ``build_class`` and the root's path (R-2, R-7, R-18; PD-7, PD-12; D-14)."""

from typing import Final

from linkml_runtime.linkml_model import Annotation, ClassDefinition

from rdf_persistence.core.domain.generated.rp_core import GraphKind, RpAnnotation
from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    UmlElement,
    UmlName,
    UmlRule,
)
from rdf_persistence_generation.uml.models.definitions import annotation, description_of
from rdf_persistence_generation.uml.models.naming import rp_path_for, title_for
from rdf_persistence_generation.uml.services.context import Context
from rdf_persistence_generation.uml.services.mixins import compose
from rdf_persistence_generation.uml.services.tags import GRAPH, apply_tags

RP_PATH: Final = RpAnnotation.RP_PATH.value
RP_DEPENDENT_ON: Final = RpAnnotation.RP_DEPENDENT_ON.value
META: Final = GraphKind.META.value


def root_path(ctx: Context, element: UmlElement) -> str:
    """The ``rp_path`` of a root: its tagged value, else the plural of its name in kebab case (PD-12)."""
    return ctx.classified.tags.get(element.uml_class.object_id, {}).get(RP_PATH) or rp_path_for(
        element.label
    )


def check_root_paths(ctx: Context) -> None:
    """Two roots with one ``rp_path`` are a problem; run once the roots are derived (PD-4)."""
    seen: dict[str, UmlElement] = {}
    for element in sorted(ctx.classified.elements.values(), key=lambda each: each.label):
        if not element.is_root:
            continue
        path = root_path(ctx, element)
        first = seen.setdefault(path, element)
        if first is not element:
            ctx.findings.problem(
                UmlRule.ROOT_CLASS,
                first.label,
                f"rp_path {path} is used by {first.label} and {element.label}",
            )


def class_uri_of(ctx: Context, name: UmlName) -> str | None:
    """The explicit IRI of a class or enum: none when it is the implicit one or the name is unprefixed (D-14)."""
    if name.curie is None or name.iri == ctx.default_namespace() + name.name:
        return None
    return name.curie


def note_tags(ctx: Context, element: UmlElement, skip: tuple[str, ...]) -> None:
    for tag_name in sorted(ctx.classified.tags.get(element.uml_class.object_id, {})):
        if tag_name not in skip:
            ctx.findings.note(
                ReportKind.IGNORED_TAG, element.label, f"tagged value {tag_name} is not used"
            )


def build_class(  # noqa: PLR0913 -- PD-7 passes the pointer in, in place of a read of the Context
    ctx: Context,
    element: UmlElement,
    parent: str | None,
    owned: bool,
    defaults: list[str],
    pointer: str | None = None,
) -> ClassDefinition:
    """The class of a UML class: title, description, IRI, abstract flag, parent, mixins and the root's path.

    ``parent`` is the domain parent; ``owned`` whether the composition tree makes the class a part;
    ``defaults`` the default mixins (PD-17); ``pointer`` the slot a dependent root points at its
    whole through, None for any other class (PD-7).
    """
    composed = compose(ctx, element, parent, owned, defaults)
    definition = ClassDefinition(
        name=element.label,
        title=title_for(element.label, element.uml_class.uml_alias),
        description=description_of(element.uml_class.note),
        class_uri=class_uri_of(ctx, element.resolved_name),
        is_a=composed.base_class,
        mixins=composed.mixin_names,
    )
    if element.is_abstract:
        definition.abstract = True
    derived: dict[str, Annotation] = {}
    if element.is_root:
        derived[RP_PATH] = annotation(RP_PATH, root_path(ctx, element))
    if pointer is not None:
        derived[RP_DEPENDENT_ON] = annotation(RP_DEPENDENT_ON, pointer)
    if element.is_tenant_root:
        derived[GRAPH] = annotation(GRAPH, META)
        _check_tenant_graph(ctx, element)
    apply_tags(ctx, element, definition, derived)
    return definition


def _check_tenant_graph(ctx: Context, element: UmlElement) -> None:
    """A tenant root lives in the meta graph, so a ``graph`` tag of another value is a problem (R-18)."""
    written = ctx.classified.tags.get(element.uml_class.object_id, {}).get(GRAPH)
    if written is not None and written.strip().lower() != META:
        ctx.findings.problem(
            UmlRule.TENANT_ROOT,
            element.label,
            f"graph: {written!r} conflicts with the «tenant root» stereotype, which is graph {META}",
        )
