"""The layout (PD-4, PD-8, PD-16): the modules the packages are written as, and who imports whom.

The packages' references (``is_a``, slot ranges) become imports between modules; the shared slots
are placed once the imports are known, and their placing can add imports.
"""

from collections.abc import Mapping

from rdf_persistence_generation.generated.rp_generation import UmlElement, UmlRule
from rdf_persistence_generation.uml.models.modules import ModulePath, module_name, reachable
from rdf_persistence_generation.uml.services.context import Context, path_of
from rdf_persistence_generation.uml.services.shapes import Usage
from rdf_persistence_generation.uml.services.shared_slots import (
    SharedSlots,
    choose_homes,
    share,
    shared_edges,
)


class Layout:
    """The generated elements, the packages' references and the module of each package (PD-8)."""

    def __init__(
        self,
        elements: list[UmlElement],
        edges: Mapping[ModulePath, set[ModulePath]],
        names: Mapping[ModulePath, str],
    ) -> None:
        self.edges = edges
        self.names = names
        self._members: dict[ModulePath, list[UmlElement]] = {}
        for each in elements:
            self._members.setdefault(path_of(each), []).append(each)

    def members(self, path: ModulePath) -> list[UmlElement]:
        return list(self._members.get(path, []))

    def refers_to(self, path: ModulePath) -> set[str]:
        """The modules the module at ``path`` imports."""
        return {self.names[target] for target in self.edges.get(path, ())}


def _references(
    elements: list[UmlElement], usages: list[Usage], parent_of: Mapping[int, str]
) -> dict[ModulePath, set[ModulePath]]:
    """For each package path, the package paths its classes refer to (``is_a``, slot ranges)."""
    by_label = {element.label: element for element in elements}
    edges: dict[ModulePath, set[ModulePath]] = {path_of(element): set() for element in elements}
    by_id: dict[int, UmlElement] = {}
    for element in elements:
        by_id.setdefault(element.uml_class.object_id, element)
    for child_id, parent in parent_of.items():
        child = by_id[child_id]
        edges[path_of(child)].add(path_of(by_label[parent]))
    for usage in usages:
        target = by_label.get(usage.shape.range)
        if target is not None:
            edges[path_of(usage.holder)].add(path_of(target))
    for path, targets in edges.items():
        targets.discard(path)
    return edges


Edges = dict[ModulePath, set[ModulePath]]


def _grown(
    edges: Mapping[ModulePath, set[ModulePath]], added: Mapping[ModulePath, set[ModulePath]]
) -> Edges:
    grown: Edges = {path: set(targets) for path, targets in edges.items()}
    for path, targets in added.items():
        grown.setdefault(path, set()).update(targets)
        grown[path].discard(path)
    return grown


def _settle(
    usages: list[Usage], edges: Edges, by_label: Mapping[str, UmlElement]
) -> tuple[Edges, dict[str, ModulePath | None]]:
    """The imports once the shared slots are placed, and the homes that agree with them (PD-16).

    A shared slot's home is chosen from the imports there are, and its placing adds imports, which can
    change what a module reaches: so the choice is repeated, the imports only growing, until they stop.
    """
    while True:
        homes = choose_homes(usages, reachable(edges))
        grown = _grown(edges, shared_edges(usages, homes, by_label))
        if grown == edges:
            return edges, homes
        edges = grown


def _module_names(ctx: Context, paths: set[ModulePath]) -> dict[ModulePath, str]:
    """The module name of each path; two paths with one name are a problem naming both (PD-5)."""
    names: dict[ModulePath, str] = {}
    owner: dict[str, ModulePath] = {}
    for path in sorted(paths):
        name = module_name(ctx.settings.root_name, path)
        names[path] = name
        first = owner.setdefault(name, path)
        if first != path:
            ctx.findings.problem(
                UmlRule.PACKAGE_MODULE,
                name,
                f"the packages {'/'.join(first) or 'main'} and {'/'.join(path)} both give the module {name}",
            )
    return names


def lay_out(
    ctx: Context, elements: list[UmlElement], usages: list[Usage], parent_of: Mapping[int, str]
) -> tuple[Layout, SharedSlots]:
    """The modules the packages are written as, and the slots each of them defines or shares (R-24, PD-8)."""
    by_label = {element.label: element for element in elements}
    edges, homes = _settle(usages, _references(elements, usages, parent_of), by_label)
    names = _module_names(ctx, {path_of(element) for element in elements})
    module_of = {element.uml_class.object_id: names[path_of(element)] for element in elements}
    named_homes = {name: names[path] if path else None for name, path in homes.items()}
    lineage = (parent_of, {element.label: element.uml_class.object_id for element in elements})
    return Layout(elements, edges, names), share(ctx, usages, module_of, named_homes, lineage)
