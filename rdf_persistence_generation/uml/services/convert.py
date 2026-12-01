"""The conversion (PD-5, PD-14 as D-5 amends it, PD-22 order): a ``UmlModel`` to LinkML schemas.

``convert`` is pure: no file is read or written. Passes, in order: classify the classes (``classes``),
read the slots (``shapes``, ``shared_slots``, ``toolkit_slots``, ``links``), place the packages
(``packages``) and lay them out as modules, one each, that may import each other (``modules``,
``layout``), then write
each module as a ``SchemaDefinition``. When any problem was found
the schemas are not built: the caller prints the problems and writes nothing.
"""

from collections.abc import Mapping

from linkml_runtime.linkml_model import SchemaDefinition

from rdf_persistence_generation.config import ROLES_SUFFIX
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    LeftOutReason,
    ReportKind,
    ReportLine,
    UmlAggregates,
    UmlElement,
    UmlModel,
    UmlRule,
    UmlSettings,
)
from rdf_persistence_generation.uml.adapters.toolkit import Toolkit
from rdf_persistence_generation.uml.models.ea_terms import DOMAIN
from rdf_persistence_generation.uml.models.packages import package_paths
from rdf_persistence_generation.uml.services.aggregates.derivation import (
    derive_aggregates,
    package_kinds,
)
from rdf_persistence_generation.uml.services.aggregates.pointers import check_pointers
from rdf_persistence_generation.uml.services.classes.class_definitions import check_root_paths
from rdf_persistence_generation.uml.services.classes.classification import collect_elements
from rdf_persistence_generation.uml.services.classes.generalisations import abstract_roots, parents
from rdf_persistence_generation.uml.services.context import (
    Classified,
    Context,
    literals_of,
    path_of,
)
from rdf_persistence_generation.uml.services.conventions.lines import convention_lines
from rdf_persistence_generation.uml.services.conventions.notes import missing_notes
from rdf_persistence_generation.uml.services.layout import lay_out
from rdf_persistence_generation.uml.services.links.link_slots import link_usages
from rdf_persistence_generation.uml.services.roles import role_entries, roles_file_text
from rdf_persistence_generation.uml.services.schemas import (
    Built,
    assemble,
    build_classes,
    build_enums,
    module_kinds,
    module_notes,
    parts,
    slot_names,
)
from rdf_persistence_generation.uml.services.shapes import Usage
from rdf_persistence_generation.uml.services.slots import attribute_usages
from rdf_persistence_generation.uml.services.toolkit_slots import (
    name_slots,
    split_toolkit,
    use_toolkit_slots,
)
from rdf_persistence_generation.uml.services.workflows.entries import (
    workflow_entries,
    workflow_files,
)


def _generated(ctx: Context) -> list[UmlElement]:
    """The elements that become a definition; an enumeration with no literal does not."""
    return [
        element
        for element in sorted(
            ctx.classified.elements.values(), key=lambda each: (path_of(each), each.label)
        )
        if not (element.is_enum and not literals_of(element))
    ]


def _enumerations(ctx: Context) -> dict[str, UmlElement]:
    """Every enumeration by label, the first of a label (PD-7)."""
    found: dict[str, UmlElement] = {}
    for each in ctx.classified.elements.values():
        if each.is_enum:
            found.setdefault(each.label, each)
    return found


def _usages(
    ctx: Context, model: UmlModel, elements: list[UmlElement], aggregates: UmlAggregates
) -> tuple[list[Usage], dict[int, str]]:
    """The slots, and the pointer slot of each dependent root (PD-7)."""
    enumerations = _enumerations(ctx)
    usages = [
        usage
        for element in elements
        if not element.is_enum
        for usage in attribute_usages(ctx, element, enumerations)
    ]
    links = link_usages(ctx, model, aggregates)
    usages.extend(links.usages)
    return usages, links.pointers


def _leave_inside(ctx: Context, inside: list[int], parent_of: dict[int, str]) -> None:
    """Take the classes inside an own graph out of the run: not generated, no generalisation (PD-8, A-7)."""
    labels = {ctx.classified.elements[key].label for key in inside}
    for key in inside:
        element = ctx.classified.elements.pop(key)
        ctx.classified.left_out[key] = LeftOutReason.NOT_GENERATED
        if element.is_enum:
            ctx.classified.left_out_enums.add(key)
        parent_of.pop(key, None)
    for key in [child for child, parent in parent_of.items() if parent in labels]:
        del parent_of[key]


def _merge_lines(ctx: Context, lines: list[ReportLine]) -> None:
    """Merge the report lines a pure pass returned into the run's findings."""
    for line in lines:
        ctx.findings.note(ReportKind(line.report_kind), line.element, line.message)


def _adopt(
    ctx: Context, found: UmlAggregates, kinds: Mapping[int, str], parent_of: dict[int, str]
) -> None:
    """Merge what the aggregate pass found into the run: its findings, the roots and the classes left inside."""
    for problem in found.problems or []:
        ctx.findings.add(problem)
    _merge_lines(ctx, found.report_lines or [])
    roots = set(found.root_ids or [])
    for key, element in ctx.classified.elements.items():
        outside_domain = kinds.get(element.uml_class.package_id, DOMAIN) != DOMAIN
        element.is_root = key in roots or bool(element.is_drawn_root and outside_domain)
    _leave_inside(ctx, list(found.left_inside_ids or []), parent_of)
    check_root_paths(ctx)


def _store_classified(ctx: Context, found: Classified) -> None:
    """Keep what ``collect_elements`` decided: the only write of these indexes (PD-9)."""
    ctx.classified = found


def _store_abstract_roots(ctx: Context, decided: Mapping[int, bool]) -> None:
    """Set ``is_abstract_root`` of the classes ``abstract_roots`` decided; the others keep ``None`` (PD-9)."""
    for key, is_abstract_root in decided.items():
        ctx.classified.elements[key].is_abstract_root = is_abstract_root


def _build(
    ctx: Context, model: UmlModel
) -> tuple[list[UmlElement], list[Usage], dict[int, str], UmlAggregates, dict[int, str]]:
    """The classes, the composition tree and the slots, in the order of design.md's Algorithm (PD-19 of `aggregate-composition`)."""
    _store_classified(ctx, collect_elements(ctx, model))
    parent_of, ctx.drawn_parents = parents(ctx, model)
    kinds = package_kinds(model.uml_packages or [], model.uml_tagged_values or [])
    found = derive_aggregates(
        sorted(ctx.classified.elements.values(), key=lambda each: each.uml_class.object_id),
        model.uml_compositions or [],
        model.uml_links or [],
        parent_of,
        kinds,
        ctx.classified.left_out,
        ctx.classified.drawn_toolkit,
        ctx.classified.class_names,
    )
    _adopt(ctx, found, kinds, parent_of)
    elements = _generated(ctx)
    usages, pointers = _usages(ctx, model, elements, found)
    return elements, usages, parent_of, found, pointers


def _check_slots(
    ctx: Context,
    model: UmlModel,
    elements: list[UmlElement],
    aggregates: UmlAggregates,
    usages: list[Usage],
) -> tuple[list[Usage], list[Usage]]:
    """Split the toolkit's slots off, check the rest and name them; return both lists, in that order."""
    toolkit_usages, usages = split_toolkit(ctx, usages)
    _merge_lines(ctx, missing_notes(elements, usages, toolkit_usages))
    every_slot = [*usages, *toolkit_usages]
    _merge_lines(
        ctx, convention_lines(model, elements, aggregates, every_slot, ctx.classified.drawn_toolkit)
    )
    for problem in check_pointers(usages, toolkit_usages, aggregates, elements):
        ctx.findings.add(problem)
    ctx.slot_aliases = name_slots(ctx, usages, toolkit_usages)
    return usages, toolkit_usages


def convert(
    model: UmlModel, settings: UmlSettings, toolkit: Toolkit
) -> tuple[list[SchemaDefinition], list[ReportLine], list[CheckProblem], dict[str, str]]:
    """Convert the subtree of ``model`` into a root schema and one module per package.

    Returns the schemas (root first, then the modules by path), the report lines, the problems, each
    sorted, and the other files to write (PD-8): a path relative to ``--out`` to its text, empty when
    nothing is drawn. With any problem the schemas and the files are empty: nothing is to be written.
    """
    prefixes = {each.prefix_name: each.namespace for each in settings.prefixes or []}
    ctx = Context(settings, toolkit, prefixes)
    ctx.paths = package_paths(model, settings)
    elements, usages, parent_of, aggregates, pointers = _build(ctx, model)
    usages, toolkit_usages = _check_slots(ctx, model, elements, aggregates, usages)
    if not ctx.classified.elements and not ctx.findings.problems():
        ctx.findings.problem(
            UmlRule.PACKAGE_MODULE,
            settings.subtree_package,
            "the package holds no class or enumeration to convert",
        )
    layout, shared = lay_out(ctx, elements, usages, parent_of)
    _store_abstract_roots(
        ctx, abstract_roots(ctx, {usage.shape.range for usage in usages}, parent_of)
    )
    classes = build_classes(ctx, elements, parts(ctx, aggregates, parent_of), parent_of, pointers)
    kinds = module_kinds(ctx, model, layout)
    names = slot_names(usages)
    built = Built((classes, build_enums(ctx)), shared, names, kinds, module_notes(ctx))
    use_toolkit_slots(ctx, toolkit_usages, classes, shared, built.slot_names)
    entries = role_entries(ctx, model)
    workflows = workflow_entries(ctx, model, {each.role for each in entries})
    problems = ctx.findings.problems()
    if problems:
        return [], ctx.findings.report(), problems, {}
    schemas = assemble(ctx, layout, built)
    files = workflow_files(workflows)
    if entries:
        files[f"{settings.root_name}{ROLES_SUFFIX}"] = roles_file_text(entries)
    return schemas, ctx.findings.report(), [], files
