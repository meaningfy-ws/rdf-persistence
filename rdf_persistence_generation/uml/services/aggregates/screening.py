"""Which compositions convert: the classes left inside an own graph, then each refusal (PD-8, PD-13)."""

from collections import deque
from collections.abc import Mapping

from rdf_persistence_generation.generated.rp_generation import (
    LeftOutReason,
    ReportKind,
    UmlComposition,
    UmlElement,
    UmlRule,
)
from rdf_persistence_generation.uml.models.ea_terms import DOMAIN, NO_RULE_TAIL
from rdf_persistence_generation.uml.services.aggregates.findings import Findings


def is_own_graph(each: UmlComposition) -> bool:
    """Whether the reader marked the composition «own graph» (``UmlComposition.own_graph``)."""
    return bool(each.own_graph)


class Screened:
    """What screening leaves: the classes, the generalisations kept, the classes left inside, the compositions.

    Read-only after construction: ``live`` make a part of a whole's tree, ``dependent`` are the
    «own graph» ones to a generated part (PD-13).
    """

    __slots__ = ("dependent", "element", "inside", "live", "parent")
    element: Mapping[int, UmlElement]
    parent: Mapping[int, int]
    inside: Mapping[int, int]
    live: list[UmlComposition]
    dependent: list[UmlComposition]

    def __init__(
        self,
        element: Mapping[int, UmlElement],
        parent: Mapping[int, int],
        inside: Mapping[int, int],
        live: list[UmlComposition],
        dependent: list[UmlComposition],
    ) -> None:
        for name, value in (
            ("element", element),
            ("parent", parent),
            ("inside", inside),
            ("live", live),
            ("dependent", dependent),
        ):
            object.__setattr__(self, name, value)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"Screened is frozen: {name}")


class Screening:
    """Which compositions convert: the classes left inside an own graph, then each refusal (A-7..A-9, A-25, PD-8, PD-13)."""

    def __init__(  # noqa: PLR0913 -- the pass's inputs are PD-19's arguments, passed on as they are
        self,
        element: Mapping[int, UmlElement],
        compositions: list[UmlComposition],
        parent: dict[int, int],
        kinds: Mapping[int, str],
        left_out: Mapping[int, LeftOutReason],
        toolkit: Mapping[int, str],
        findings: Findings,
    ) -> None:
        self.element = element
        self.compositions = compositions
        self.parent = parent
        self.kinds = kinds
        self.left_out = left_out
        self.toolkit = toolkit
        self.findings = findings
        self.inside: dict[
            int, int
        ] = {}  # a class left inside an own graph -> the class that is its whole
        self.parts_by_whole: dict[int, list[int]] = {}  # the part ids of each whole, in order
        for each in compositions:
            self.parts_by_whole.setdefault(each.whole_id, []).append(each.part_id)

    def not_generated(self, object_id: int) -> bool:
        """A class left out by a not-generated stereotype (a drawn toolkit class is not one)."""
        return (
            self.left_out.get(object_id) == LeftOutReason.NOT_GENERATED
            and object_id not in self.toolkit
        )

    def mark_inside(self) -> None:
        """Leave the classes below a not-generated own-graph part inside it, then refuse a generalisation to one (A-7, A-8)."""
        self.fill_inside()
        self.refuse_inside_generalisations()
        for inner, whole in sorted(self.inside.items()):
            self.findings.note(
                ReportKind.NOT_GENERATED,
                self.findings.name(inner),
                f"inside the own graph of {self.findings.name(whole)}",
            )

    def unmarked_parts_of(self, whole: int) -> list[int]:
        """The generated parts of a class that are not yet left inside."""
        return [
            part
            for part in self.parts_by_whole.get(whole, [])
            if part in self.element and part not in self.inside
        ]

    def fill_inside(self) -> None:
        """Mark every generated class below a not-generated own-graph part (A-8)."""
        queue = deque(
            each.part_id
            for each in self.compositions
            if is_own_graph(each) and self.not_generated(each.part_id)
        )
        while queue:
            whole = queue.popleft()
            for part in dict.fromkeys(self.unmarked_parts_of(whole)):
                self.inside[part] = whole
                queue.append(part)

    def refuse_inside_generalisations(self) -> None:
        """A generalisation to or from a class left inside is refused once, naming its first inside end, and dropped (A-7, D-13 W1)."""
        for child, parent in sorted(self.parent.items()):
            inside = next((end for end in (child, parent) if end in self.inside), None)
            if inside is not None:
                self.findings.problem(
                    UmlRule.BOUNDARY_OWNED,
                    self.findings.name(inside),
                    f"inside the own graph of {self.findings.name(self.inside[inside])}; "
                    "it cannot take part in a generalisation",
                )
        self.parent = {
            child: parent
            for child, parent in self.parent.items()
            if child not in self.inside and parent not in self.inside
        }

    def exempt(self, each: UmlComposition) -> bool:
        """A composition whose whole is not generated or left inside converts to nothing (A-8)."""
        return self.not_generated(each.whole_id) or each.whole_id in self.inside

    def crossing(self, each: UmlComposition) -> bool:
        """Whether an end is no converted class: outside, excluded, a toolkit class or unknown (A-9)."""
        for end in (each.whole_id, each.part_id):
            if end in self.toolkit:
                self.findings.refuse(
                    UmlRule.BOUNDARY_OWNED,
                    each,
                    "toolkit classes are composed by mixins, not compositions",
                )
                return True
            if end not in self.element and not self.not_generated(end):
                self.findings.refuse(
                    UmlRule.BOUNDARY_OWNED, each, "the composition crosses the converted subtree"
                )
                return True
        return False

    def refused(self, each: UmlComposition) -> bool:
        """Every refusal of one composition that converts (PD-8, A-9, A-25); True when it is refused."""
        checks = (self.bad_stereotype, self.crossing, self.bad_part, self.cross_kind)
        return any(check(each) for check in checks)

    def bad_stereotype(self, each: UmlComposition) -> bool:
        stereotype = (each.uml_stereotype or "").strip()
        if not stereotype or is_own_graph(each):
            return False
        self.findings.problem(
            UmlRule.NO_RULE,
            self.findings.pair(each),
            f"connector stereotype {stereotype}: {NO_RULE_TAIL}",
        )
        return True

    def bad_part(self, each: UmlComposition) -> bool:
        """A part that is an enumeration or the tenant root, or whose storage disagrees with the stereotype (PD-8)."""
        part = self.element.get(each.part_id)
        own = is_own_graph(each)
        if part is None:
            message = None if own else "a not-generated part is stored apart: use «own graph»"
        elif part.is_enum:
            self.findings.problem(
                UmlRule.NO_RULE,
                self.findings.pair(each),
                f"composition to an enumeration: {NO_RULE_TAIL}",
            )
            return True
        elif part.is_tenant_root:
            self.findings.problem(
                UmlRule.ROOT_CLASS,
                self.findings.name(each.part_id),
                "the tenant root cannot be a part",
            )
            return True
        else:
            message = None
        if message is not None:
            self.findings.refuse(UmlRule.BOUNDARY_OWNED, each, message)
        return message is not None

    def cross_kind(self, each: UmlComposition) -> bool:
        """A domain whole composing a part of another module kind is refused (A-25)."""
        whole, part = self.element.get(each.whole_id), self.element.get(each.part_id)
        if whole is None or part is None:
            return False
        whole_kind = self.kinds.get(whole.uml_class.package_id, DOMAIN)
        part_kind = self.kinds.get(part.uml_class.package_id, DOMAIN)
        if whole_kind != DOMAIN or part_kind == DOMAIN:
            return False
        self.findings.refuse(
            UmlRule.BOUNDARY_OWNED,
            each,
            f"a domain part cannot live in module kind {part_kind} "
            f"(packages {'/'.join(whole.module_path or [])}, {'/'.join(part.module_path or [])})",
        )
        return True

    def screen(self) -> Screened:
        """Keep the compositions that convert: not exempt, not refused (Algorithm 2a, 2b)."""
        self.mark_inside()
        kept = [
            each for each in self.compositions if not self.exempt(each) and not self.refused(each)
        ]
        dependent = [each for each in kept if self.is_dependent(each)]
        live = [each for each in kept if each not in dependent]
        return Screened(self.element, self.parent, self.inside, live, dependent)

    def is_dependent(self, each: UmlComposition) -> bool:
        """An «own graph» composition to a generated part: the part is a root that depends on the whole (PD-13)."""
        return is_own_graph(each) and each.part_id in self.element
