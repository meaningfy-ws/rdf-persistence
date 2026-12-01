"""Which UML classes are generated: ``collect_elements`` classifies each, then checks the names for clashes
(R-2, R-3, R-4, R-12, R-19; PD-6, PD-15; D-13).
"""

from rdf_persistence_generation.generated.rp_generation import (
    LeftOutReason,
    ReportKind,
    UmlClass,
    UmlElement,
    UmlModel,
    UmlName,
    UmlRule,
)
from rdf_persistence_generation.uml.models.ea_terms import CLASS_TYPE, ENUMERATION_TYPE
from rdf_persistence_generation.uml.models.naming import check_class_name, local_of
from rdf_persistence_generation.uml.services.context import Classified, Context, below_of
from rdf_persistence_generation.uml.services.tags import RP_MIXINS

ROOT_STEREOTYPE = "root"
TENANT_STEREOTYPE = "tenant root"
ABSTRACT_STEREOTYPE = "abstract"


def _stereotype(uml: UmlClass) -> str:
    return (uml.uml_stereotype or "").strip()


def _admit(ctx: Context, found: Classified, uml: UmlClass, path: tuple[str, ...]) -> None:
    """Admit one class by its object type, stereotypes and toolkit name, or report why not.

    The object-type branch stays as the guard for a hand-built model: the reader already admits
    only the object types in ``CONVERTED_TYPES``.
    """
    label, stereotype = local_of(uml.name), _stereotype(uml)
    if uml.object_type not in (CLASS_TYPE, ENUMERATION_TYPE):
        ctx.findings.no_rule(label, f"object type {uml.object_type}")
    elif uml.multiple_stereotypes:
        ctx.findings.no_rule(label, "more than one stereotype")
    elif uml.object_type == CLASS_TYPE and ctx.toolkit_name(uml.name) is not None:
        _use_drawn_toolkit_class(ctx, found, uml, label)
    elif stereotype in (ctx.settings.not_generated_stereotypes or []):
        _leave_out(found, uml, LeftOutReason.NOT_GENERATED)
        ctx.findings.note(
            ReportKind.NOT_GENERATED, label, f"stereotype {stereotype}, not generated"
        )
    elif stereotype.lower() not in ("", ROOT_STEREOTYPE, TENANT_STEREOTYPE, ABSTRACT_STEREOTYPE):
        ctx.findings.no_rule(label, f"stereotype {stereotype}")
    else:
        _register(ctx, found, uml, path)


def _use_drawn_toolkit_class(ctx: Context, found: Classified, uml: UmlClass, label: str) -> None:
    """A toolkit class drawn inside the subtree is the toolkit's, not generated; a parent only (PD-17, R-28)."""
    toolkit_class = str(ctx.toolkit_name(uml.name))
    _leave_out(found, uml, LeftOutReason.NOT_GENERATED)
    found.drawn_toolkit[uml.object_id] = toolkit_class
    ctx.findings.note(
        ReportKind.NOT_GENERATED, label, f"drawn as the toolkit's {toolkit_class}, not generated"
    )


def _leave_out(found: Classified, uml: UmlClass, why: LeftOutReason) -> None:
    found.left_out[uml.object_id] = why
    if why == LeftOutReason.NOT_GENERATED and uml.object_type == ENUMERATION_TYPE:
        found.left_out_enums.add(uml.object_id)


def _register(ctx: Context, found: Classified, uml: UmlClass, path: tuple[str, ...]) -> None:
    name = ctx.resolve(uml.name, uml.name)
    if name is None:
        return
    problem = check_class_name(name.name, local_of(uml.name))
    if problem is not None:
        ctx.findings.add(problem)
        return
    stereotype = _stereotype(uml).lower()
    found.elements[uml.object_id] = UmlElement(
        uml_class=uml,
        resolved_name=name,
        label=name.name,
        module_path=list(path),
        is_enum=uml.object_type == ENUMERATION_TYPE,
        is_drawn_root=stereotype == ROOT_STEREOTYPE,  # is_root is the derivation's (PD-5)
        is_abstract=bool(uml.is_abstract) or stereotype == ABSTRACT_STEREOTYPE,
        is_tenant_root=stereotype == TENANT_STEREOTYPE,
    )


def _collect_outside(ctx: Context, found: Classified, model: UmlModel) -> None:
    """The classes the reader found at a link's far end: excluded when their package is, else outside (D-17)."""
    for uml in model.uml_outside_classes or []:
        path = ctx.paths.get(uml.package_id)
        _leave_out(
            found,
            uml,
            LeftOutReason.EXCLUDED
            if path is not None and path.is_excluded
            else LeftOutReason.OUTSIDE,
        )
        found.class_names[uml.object_id] = local_of(uml.name)
        toolkit_class = ctx.toolkit_name(uml.name)
        if toolkit_class is not None:
            found.drawn_toolkit[uml.object_id] = toolkit_class  # R-28: not generated, a parent only


def collect_elements(ctx: Context, model: UmlModel) -> Classified:
    """Classify every class of the subtree: generated, left out, or a problem; check names for clashes."""
    found = Classified()
    for tagged in model.uml_tagged_values or []:
        held = found.tags.setdefault(tagged.owner_id, {})
        value = tagged.tag_value or ""
        held[tagged.name] = (
            f"{held[tagged.name]},{value}"
            if tagged.name == RP_MIXINS and tagged.name in held
            else value
        )
        found.tag_values.setdefault(tagged.owner_id, {}).setdefault(tagged.name, []).append(value)
    _collect_outside(ctx, found, model)
    for uml in sorted(model.uml_classes or [], key=lambda each: (each.name, each.object_id)):
        found.class_names[uml.object_id] = local_of(uml.name)
        path = ctx.paths.get(uml.package_id)
        if path is None:
            continue
        if path.is_excluded:
            _leave_out(found, uml, LeftOutReason.EXCLUDED)
        else:
            _admit(ctx, found, uml, below_of(path))
    _check_clashes(ctx, found)
    return found


def _iri_of(ctx: Context, name: UmlName) -> str:
    return name.iri or ctx.default_namespace() + name.name


def _check_clashes(ctx: Context, found: Classified) -> None:
    seen: dict[str, UmlElement] = {}
    for element in sorted(found.elements.values(), key=lambda each: each.uml_class.object_id):
        first = seen.setdefault(element.label, element)
        if first is not element:
            iris = sorted((_iri_of(ctx, first.resolved_name), _iri_of(ctx, element.resolved_name)))
            ctx.findings.problem(
                UmlRule.CLASS_IRI,
                element.label,
                f"{iris[0]} and {iris[1]} both map to {element.label}",
            )
    _check_toolkit_names(ctx, found)


def _check_toolkit_names(ctx: Context, found: Classified) -> None:
    """A domain class named like a toolkit class, with another IRI, is a problem naming both (PD-6, S-11)."""
    for element in sorted(found.elements.values(), key=lambda each: each.uml_class.object_id):
        if element.is_enum or ctx.toolkit.class_by_name(element.label) is None:
            continue
        iris = sorted((_iri_of(ctx, element.resolved_name), ctx.toolkit.class_uri(element.label)))
        if iris[0] != iris[1]:
            ctx.findings.problem(
                UmlRule.CLASS_IRI,
                element.label,
                f"{iris[0]} and {iris[1]} both map to {element.label}",
            )
