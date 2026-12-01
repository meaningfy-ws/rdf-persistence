"""The tree the screened compositions make, and what each top reaches (A-1, A-2, A-16, PD-5, PD-6)."""

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from rdf_persistence_generation.generated.rp_generation import UmlComposition, UmlRule
from rdf_persistence_generation.uml.models.ea_terms import ARROW, DOMAIN
from rdf_persistence_generation.uml.services.aggregates.findings import Findings
from rdf_persistence_generation.uml.services.aggregates.screening import Screened


def walk(top: int, successors: Callable[[int], Iterable[int]]) -> list[int]:
    """The classes reached from one top, depth first, each once; a cycle back to the top appends it (PD-6).

    An explicit stack of iterators gives the recursive preorder with no depth limit.
    """
    seen: list[int] = []
    reached = set[int]()
    stack = [iter(successors(top))]
    while stack:
        for following in stack[-1]:
            if following not in reached:
                reached.add(following)
                seen.append(following)
                stack.append(iter(successors(following)))
                break
        else:
            stack.pop()
    return seen


def cycle_through(
    start: int,
    allowed: set[int],
    successors: Callable[[int], Iterable[int]],
    key: Callable[[int], Any],
) -> list[int] | None:
    """The first path of classes from ``start`` back to itself through ``allowed``, or None (PD-6).

    Depth first over the successors sorted by ``key``; a class fully explored without reaching
    ``start`` is dead for the rest of this call, so it is explored once. No depth limit.
    """
    path = [start]
    on_path = {start}
    dead = set[int]()
    stack = [iter(sorted(successors(start), key=key))]
    while stack:
        for following in stack[-1]:
            if following == start:
                return path
            if following in allowed and following not in on_path and following not in dead:
                path.append(following)
                on_path.add(following)
                stack.append(iter(sorted(successors(following), key=key)))
                break
        else:
            stack.pop()
            gone = path.pop()
            on_path.discard(gone)
            dead.add(gone)
    return None


class Reach:
    """The tree the screened compositions make: parts, roots, tops, what each top reaches (A-1, A-2, A-16, PD-5, PD-6)."""

    def __init__(
        self,
        screened: Screened,
        kinds: Mapping[int, str],
        findings: Findings,
    ) -> None:
        self.element = screened.element
        self.inside = screened.inside
        self.live = screened.live
        self.kinds = kinds
        self.findings = findings
        self._ancestors = {key: tuple(self._above(key, screened.parent)) for key in self.element}
        self._part_ids = {each.part_id for each in self.live if each.part_id in self.element}
        self._descendants = self._below()
        self._applicable = self._held()

    def _below(self) -> dict[int, tuple[int, ...]]:
        """The classes below each class, sorted by name, built once from the ancestors (PD-7)."""
        found: dict[int, list[int]] = {}
        for key in self.element:
            for above in self._ancestors[key]:
                found.setdefault(above, []).append(key)
        return {
            above: tuple(sorted(classes, key=self.findings.name))
            for above, classes in found.items()
        }

    def _held(self) -> dict[int, tuple[UmlComposition, ...]]:
        """The compositions each class holds, its own and those above it, in the order of ``live`` (PD-7)."""
        by_whole: dict[int, list[tuple[int, UmlComposition]]] = {}
        for position, each in enumerate(self.live):
            if each.part_id in self.element:
                by_whole.setdefault(each.whole_id, []).append((position, each))
        found: dict[int, tuple[UmlComposition, ...]] = {}
        for key in self.element:
            rows = [
                row for whole in (key, *self._ancestors[key]) for row in by_whole.get(whole, [])
            ]
            found[key] = tuple(each for _, each in sorted(rows, key=lambda row: row[0]))
        return found

    @staticmethod
    def _above(object_id: int, parent: Mapping[int, int]) -> list[int]:
        found: list[int] = []
        current = parent.get(object_id)
        while current is not None and current not in found and current != object_id:
            found.append(current)
            current = parent.get(current)
        return found

    def ancestors(self, object_id: int) -> tuple[int, ...]:
        """The classes above one, nearest first; a loop of generalisations ends the walk."""
        return self._ancestors.get(object_id, ())

    def descendants(self, object_id: int) -> tuple[int, ...]:
        """The classes below one, sorted by name, each once."""
        return self._descendants.get(object_id, ())

    def kind_of(self, object_id: int) -> str:
        return self.kinds.get(self.element[object_id].uml_class.package_id, DOMAIN)

    def is_part(self, object_id: int) -> bool:
        """Whether a class is a composition's part, directly or by inheritance from any part (A-16)."""
        parts = self._part_ids
        return object_id in parts or any(each in parts for each in self.ancestors(object_id))

    def applicable(self, object_id: int) -> tuple[UmlComposition, ...]:
        """The compositions a class holds, its own and those of the classes above it."""
        return self._applicable.get(object_id, ())

    def derived_roots(self) -> list[int]:
        """The concrete classes of domain modules that are no part, no enumeration, no tenant root (PD-5)."""
        return [
            key
            for key, each in sorted(self.element.items())
            if not (each.is_enum or each.is_abstract or each.is_tenant_root)
            and key not in self.inside
            and self.kind_of(key) == DOMAIN
            and not self.is_part(key)
        ]

    def tenant_root(self) -> int | None:
        found = [key for key, each in sorted(self.element.items()) if each.is_tenant_root]
        return found[0] if found else None

    def tops(self, roots: list[int]) -> list[int]:
        """The roots, the tenant root and the abstract classes whose concrete descendants are all tops."""
        tenant = self.tenant_root()
        concrete = set(roots) | ({tenant} if tenant is not None else set())
        abstract = {key for key in sorted(self.element) if self.is_abstract_top(key, concrete)}
        return sorted(concrete | abstract)

    def is_abstract_top(self, key: int, concrete: set[int]) -> bool:
        """An abstract class that is no part and whose concrete descendants are all tops."""
        each = self.element[key]
        if not each.is_abstract or each.is_enum or each.is_tenant_root or key in self.inside:
            return False
        below = self.concrete_below(key)
        return bool(below) and concrete.issuperset(below) and not self.is_part(key)

    def concrete_below(self, key: int) -> list[int]:
        """The concrete classes, no enumeration, that descend from a class."""
        return [
            other
            for other in self.descendants(key)
            if not (self.element[other].is_abstract or self.element[other].is_enum)
        ]

    def successors(self, object_id: int) -> list[int]:
        return [
            reached
            for each in self.applicable(object_id)
            for reached in (each.part_id, *self.descendants(each.part_id))
        ]

    def walk(self, top: int) -> list[int]:
        """The part classes an aggregate reaches from one top (the module function ``walk``)."""
        return walk(top, self.successors)

    def wholes_of(self, key: int) -> str:
        """The names of the wholes a class is a part of, directly or by inheritance, joined."""
        held = {key, *self.ancestors(key)}
        return ", ".join(
            sorted({self.findings.name(e.whole_id) for e in self.live if e.part_id in held})
        )

    def check_reach(self, reach: Mapping[int, set[int]]) -> None:
        """Refuse each part class no top reaches: a cycle by its classes, any other by its wholes (A-1, A-2)."""
        name = self.findings.name
        lost = sorted((k for k in self.element if self.is_part(k) and not reach.get(k)), key=name)
        reported: set[int] = set()
        lost_set = set(lost)
        for key in lost:
            if key in reported:
                continue
            cycle = cycle_through(key, lost_set, self.successors, name)
            if cycle is not None:
                reported.update(cycle)
                path = f" {ARROW} ".join(name(each) for each in [*cycle, cycle[0]])
                message = f"compositions form a cycle {path} that no root reaches"
            else:
                message = f"no root reaches it (wholes {self.wholes_of(key)})"
            self.findings.problem(UmlRule.BOUNDARY_OWNED, name(key), message)

    def reached_from(self, tops: list[int]) -> dict[int, set[int]]:
        """The tops that reach each part class."""
        reach: dict[int, set[int]] = {}
        for top in tops:
            for part in self.walk(top):
                reach.setdefault(part, set()).add(top)
        return reach
