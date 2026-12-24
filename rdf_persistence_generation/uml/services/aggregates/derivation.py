"""The composition tree and the derived roots, a pure pass (PD-2, PD-4..PD-6, PD-8, PD-19; D-6).

``derive_aggregates`` takes the records the converter has read and returns one ``UmlAggregates``: the
derived roots, the tree as rows, the tops that reach each part class, the owned ends, the classes left
inside an own graph and the findings. It never reads or fills a ``Context`` (PD-19, pinned by
``test_uml_pass_signatures``). ``package_kinds`` reads each package's ``module_kind`` before it.

Two inputs go beyond PD-19's list, both what ``Context`` holds today: ``drawn_toolkit`` (which of the
classes left out are the toolkit's, PD-8 refuses them as an end) and ``class_names`` (the name of a
class that is no element, for a message).
"""

from collections.abc import Mapping

from rdf_persistence_generation.generated.rp_generation import (
    LeftOutReason,
    ReportKind,
    UmlAggregates,
    UmlComposition,
    UmlElement,
    UmlLink,
    UmlPackage,
    UmlPartOf,
    UmlReach,
    UmlTaggedValue,
)
from rdf_persistence_generation.uml.models.ea_terms import DOMAIN, MODULE_KIND
from rdf_persistence_generation.uml.services.aggregates.findings import Findings
from rdf_persistence_generation.uml.services.aggregates.owned_ends import OwnedEnds, ends
from rdf_persistence_generation.uml.services.aggregates.reach import Reach
from rdf_persistence_generation.uml.services.aggregates.roots import RootComparison
from rdf_persistence_generation.uml.services.aggregates.screening import (
    Screened,
    Screening,
    is_own_graph,
)


def package_kinds(packages: list[UmlPackage], tags: list[UmlTaggedValue]) -> dict[int, str]:
    """The ``module_kind`` of each package, from the tagged value of its object; ``domain`` when none (A-5).

    It reports nothing: the kind is read case-blind and a value the metamodel does not list is kept as
    written, ``convert._module_kinds`` is where it is refused.
    """
    written = _written_kinds(tags)
    return {
        package.package_id: written.get(package.object_id or 0) or DOMAIN for package in packages
    }


def _written_kinds(tags: list[UmlTaggedValue]) -> dict[int, str]:
    """The ``module_kind`` tagged on each object, read case-blind, by the object's id."""
    return {
        tag.owner_id: (tag.tag_value or "").strip().lower()
        for tag in tags
        if tag.name == MODULE_KIND
    }


def _part_rows(screened: Screened) -> list[UmlPartOf]:
    """The tree as rows: the live compositions, then the dependent ones."""
    return [
        UmlPartOf(
            part_id=each.part_id,
            whole_id=each.whole_id,
            own_graph=is_own_graph(each),
            composition_id=each.composition_id,
        )
        for each in [*screened.live, *screened.dependent]
    ]


def _reach_rows(reached: Mapping[int, set[int]]) -> list[UmlReach]:
    """The tops that reach each part class, by part id and top id."""
    return [
        UmlReach(part_id=part, top_ids=sorted(found)) for part, found in sorted(reached.items())
    ]


def derive_aggregates(  # noqa: PLR0913 -- PD-19's six inputs and the two a message needs, no Context
    elements: list[UmlElement],
    compositions: list[UmlComposition],
    links: list[UmlLink],
    parent_of: Mapping[int, str],
    package_kinds: Mapping[int, str],
    left_out: Mapping[int, LeftOutReason],
    drawn_toolkit: Mapping[int, str],
    class_names: Mapping[int, str],
) -> UmlAggregates:
    """The tree, the derived roots and the owned ends of the compositions of a model (PD-4, PD-5, PD-19).

    Args:
        elements: The classes and enumerations the conversion generates.
        compositions: The compositions the reader found, each read once.
        links: The connectors; the associations beside the compositions are found among them (PD-2).
        parent_of: The label of the parent of each class that has one.
        package_kinds: The ``module_kind`` of each package (``package_kinds``).
        left_out: The classes the conversion leaves out, and why.
        drawn_toolkit: The left-out classes that are the toolkit's, by id.
        class_names: The names of the classes that are no element, for a message.

    Returns:
        The roots, the tree rows, the tops that reach each part, the owned ends, the classes left
        inside an own graph, and the problems and report lines found.
    """
    element = {each.uml_class.object_id: each for each in elements}
    by_label = {each.label: key for key, each in element.items()}
    parent = {child: by_label[label] for child, label in parent_of.items() if label in by_label}
    findings = Findings(element, class_names)
    screened = Screening(
        element,
        sorted(compositions, key=lambda each: each.composition_id),
        parent,
        package_kinds,
        left_out,
        drawn_toolkit,
        findings,
    ).screen()
    reach = Reach(screened, package_kinds, findings)
    roots = reach.derived_roots()
    reached = reach.reached_from(reach.tops(roots))
    reach.check_reach(reached)
    owned, loaded = OwnedEnds(ends(links), screened.live, findings).owned_ends()
    comparison = RootComparison(reach, findings)
    comparison.compare_drawn(roots)
    comparison.root_lines(roots)
    return UmlAggregates(
        root_ids=roots,
        tenant_root_id=reach.tenant_root(),
        part_of=_part_rows(screened),
        reached_from=_reach_rows(reached),
        owned_ends=owned,
        loaded_graph_ends=loaded,
        left_inside_ids=sorted(screened.inside),
        problems=sorted(findings.problems, key=lambda each: (each.element or "", each.message)),
        report_lines=sorted(
            findings.lines,
            key=lambda each: (ReportKind(each.report_kind).value, each.element, each.message),
        ),
    )
