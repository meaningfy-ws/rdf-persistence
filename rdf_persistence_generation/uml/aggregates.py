"""The composition tree and the derived roots, a pure pass (PD-2, PD-4..PD-6, PD-8, PD-19; D-6).

``derive_aggregates`` takes the records the converter has read and returns one ``UmlAggregates``: the
derived roots, the tree as rows, the tops that reach each part class, the owned ends, the classes left
inside an own graph and the findings. It never reads or fills a ``Context`` (PD-19, pinned by
``test_uml_pass_signatures``). ``package_kinds`` reads each package's ``module_kind`` before it.

Two inputs go beyond PD-19's list, both what ``Context`` holds today: ``drawn_toolkit`` (which of the
classes left out are the toolkit's, PD-8 refuses them as an end) and ``class_names`` (the name of a
class that is no element, for a message).
"""

from collections import deque
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    LeftOutReason,
    ReportKind,
    ReportLine,
    UmlAggregates,
    UmlComposition,
    UmlElement,
    UmlLink,
    UmlLinkKind,
    UmlOwnedEnd,
    UmlPackage,
    UmlPartOf,
    UmlReach,
    UmlRule,
    UmlTaggedValue,
)
from rdf_persistence_generation.uml.models.connectors import wrong_direction
from rdf_persistence_generation.uml.models.definitions import has_note
from rdf_persistence_generation.uml.models.ea_terms import (
    ARROW,
    BIDIRECTIONAL,
    DOMAIN,
    MODULE_KIND,
    NO_RULE_TAIL,
)
from rdf_persistence_generation.uml.models.naming import local_of
from rdf_persistence_generation.uml.services.shapes import Usage, is_owned


def package_kinds(packages: list[UmlPackage], tags: list[UmlTaggedValue]) -> dict[int, str]:
    """The ``module_kind`` of each package, from the tagged value of its object; ``domain`` when none (A-5).

    It reports nothing: the kind is read case-blind and a value the metamodel does not list is kept as
    written, ``convert._module_kinds`` is where it is refused.
    """
    written = {
        tag.owner_id: (tag.tag_value or "").strip().lower()
        for tag in tags
        if tag.name == MODULE_KIND
    }
    return {
        package.package_id: written.get(package.object_id or 0) or DOMAIN for package in packages
    }


class _End:
    """One end of an association that may give a slot: the holder, the class it ranges over, its role."""

    def __init__(self, link_id: int, holder_id: int, other_id: int, role: str) -> None:
        self.link_id = link_id
        self.holder_id = holder_id
        self.other_id = other_id
        self.role = role


def _ends(links: list[UmlLink]) -> list[_End]:
    """The slot-giving ends of the associations a direction accepts (links.py ``_ends`` and ``connectors.wrong_direction``)."""
    return [
        end
        for link in sorted(links, key=lambda each: each.connector_id)
        if _accepted(link)
        for end in _link_ends(link)
    ]


def _accepted(link: UmlLink) -> bool:
    """Whether an association is plain and its direction is one the converter takes."""
    if link.link_kind != UmlLinkKind.ASSOCIATION or link.uml_stereotype or link.association_class:
        return False
    return wrong_direction(link) is None


def _link_ends(link: UmlLink) -> list[_End]:
    found: list[_End] = []
    if link.target_role:
        found.append(_End(link.connector_id, link.source_id, link.target_id, link.target_role))
    if link.direction == BIDIRECTIONAL and link.source_role:
        found.append(_End(link.connector_id, link.target_id, link.source_id, link.source_role))
    return found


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


def is_own_graph(each: UmlComposition) -> bool:
    """Whether the reader marked the composition «own graph» (``UmlComposition.own_graph``)."""
    return bool(each.own_graph)


class _Findings:
    """The problems and report lines one derivation collects, and the names they use."""

    def __init__(self, element: Mapping[int, UmlElement], class_names: Mapping[int, str]) -> None:
        self.element = element
        self.class_names = class_names
        self.problems: list[CheckProblem] = []
        self.lines: list[ReportLine] = []

    def name(self, object_id: int) -> str:
        found = self.element.get(object_id)
        return found.label if found is not None else self.class_names.get(object_id, str(object_id))

    def problem(self, rule: UmlRule, element: str, message: str) -> None:
        self.problems.append(CheckProblem(rule=rule.value, element=element, message=message))

    def refuse(self, rule: UmlRule, each: UmlComposition, message: str) -> None:
        self.problem(rule, self.pair(each), message)

    def pair(self, each: UmlComposition) -> str:
        return f"{self.name(each.whole_id)} -> {self.name(each.part_id)}"

    def note(self, kind: ReportKind, element: str, message: str) -> None:
        self.lines.append(ReportLine(report_kind=kind, element=element, message=message))


class _Screened:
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
        raise AttributeError(f"_Screened is frozen: {name}")


class _Screening:
    """Which compositions convert: the classes left inside an own graph, then each refusal (A-7..A-9, A-25, PD-8, PD-13)."""

    def __init__(  # noqa: PLR0913 - the pass's inputs are PD-19's arguments, passed on as they are
        self,
        element: Mapping[int, UmlElement],
        compositions: list[UmlComposition],
        parent: dict[int, int],
        kinds: Mapping[int, str],
        left_out: Mapping[int, LeftOutReason],
        toolkit: Mapping[int, str],
        findings: _Findings,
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

    def screen(self) -> _Screened:
        """Keep the compositions that convert: not exempt, not refused (Algorithm 2a, 2b)."""
        self.mark_inside()
        kept = [
            each for each in self.compositions if not self.exempt(each) and not self.refused(each)
        ]
        dependent = [each for each in kept if self.is_dependent(each)]
        live = [each for each in kept if each not in dependent]
        return _Screened(self.element, self.parent, self.inside, live, dependent)

    def is_dependent(self, each: UmlComposition) -> bool:
        """An «own graph» composition to a generated part: the part is a root that depends on the whole (PD-13)."""
        return is_own_graph(each) and each.part_id in self.element


class _Reach:
    """The tree the screened compositions make: parts, roots, tops, what each top reaches (A-1, A-2, A-16, PD-5, PD-6)."""

    def __init__(
        self,
        screened: _Screened,
        kinds: Mapping[int, str],
        findings: _Findings,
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


class _OwnedEnds:
    """The association each live composition marks as its owned end (PD-2, PD-9, D-6, D-9)."""

    def __init__(self, ends: list[_End], live: list[UmlComposition], findings: _Findings) -> None:
        self.ends = ends
        self.live = live
        self.findings = findings

    def choose(self, each: UmlComposition, candidates: list[_End]) -> _End | None:
        """The association a composition marks (PD-2, D-6), or a problem and None."""
        pair = self.findings.pair(each)
        if not candidates:
            message = f"a composition needs an association {pair} that names the role"
        elif each.role:
            named = [end for end in candidates if local_of(end.role) == local_of(each.role)]
            if named:
                if len(candidates) == 1:
                    self.findings.note(
                        ReportKind.COMPOSITION_NAMED, pair, "the association carries the role"
                    )
                return named[0]
            message = f"role {each.role} names no association {pair}"
        elif len(candidates) == 1:
            return candidates[0]
        else:
            roles = ", ".join(sorted(end.role for end in candidates))
            message = (
                f"two associations ({roles}) beside one composition; name one on the composition"
            )
        self.findings.problem(UmlRule.BOUNDARY_OWNED, pair, message)
        return None

    def owned_ends(self) -> tuple[list[UmlOwnedEnd], list[UmlOwnedEnd]]:
        """The ends the compositions mark: the owned ones, and apart those of an own graph, never owned (PD-9, D-9)."""
        found: list[UmlOwnedEnd] = []
        loaded: list[UmlOwnedEnd] = []
        for each in self.live:
            candidates = [
                end
                for end in self.ends
                if end.holder_id == each.whole_id and end.other_id == each.part_id
            ]
            if has_note(each.note):
                self.findings.note(
                    ReportKind.COMPOSITION_NAMED,
                    self.findings.pair(each),
                    "the association carries the note",
                )
            chosen = self.choose(each, candidates)
            if chosen is not None:
                end = UmlOwnedEnd(link_id=chosen.link_id, holder_id=each.whole_id)
                (loaded if is_own_graph(each) else found).append(end)
        return (
            sorted(found, key=lambda end: end.link_id),
            sorted(loaded, key=lambda end: end.link_id),
        )


class _RootComparison:
    """The roots the model draws «root» against the derived ones, and the ``root`` report lines (PD-5, PD-6, A-12)."""

    def __init__(self, reach: _Reach, findings: _Findings) -> None:
        self.reach = reach
        self.element = reach.element
        self.findings = findings

    def compare_drawn(self, roots: list[int]) -> None:
        """DEC-6: the drawn «root» classes of domain modules against the derived ones (PD-6, A-12)."""
        drawn = self.drawn_roots()
        if not drawn:
            return
        before = len(self.findings.problems)
        concrete = {key for key in drawn if not self.element[key].is_abstract}
        for key in sorted(set(drawn) - concrete):
            self.findings.problem(
                UmlRule.ROOT_CLASS,
                self.findings.name(key),
                "abstract «root»: drop it, the abstract-root rule derives it",
            )
        self.refuse_disagreeing(concrete, set(roots))
        if len(self.findings.problems) == before:
            self.findings.note(
                ReportKind.DEPRECATED_ROOT,
                "model",
                f"{len(roots)} «root» stereotypes agree with the derived roots; drop them",
            )

    def drawn_roots(self) -> list[int]:
        """The classes of domain modules the model draws «root», left-inside ones, enumerations and the tenant root aside."""
        return [
            key
            for key, each in sorted(self.element.items())
            if each.is_drawn_root
            and not (each.is_enum or each.is_tenant_root)
            and key not in self.reach.inside
            and self.reach.kind_of(key) == DOMAIN
        ]

    def refuse_disagreeing(self, drawn: set[int], derived: set[int]) -> None:
        """A problem for each class drawn «root» and not derived, and each derived and not drawn (PD-6)."""
        name = self.findings.name
        for key in sorted(drawn - derived, key=name):
            wholes = self.reach.wholes_of(key)
            why = f"a part of {wholes}" if wholes else "not a derived root"
            self.findings.problem(UmlRule.ROOT_CLASS, name(key), f"drawn «root» but {why}")
        for key in sorted(derived - drawn, key=name):
            self.findings.problem(
                UmlRule.ROOT_CLASS,
                name(key),
                "a root (no composition's part) but not drawn «root»",
            )

    def root_lines(self, roots: list[int]) -> None:
        """One ``root`` line for each derived root, and for the tenant root when it has parts (PD-5)."""
        tenant = self.reach.tenant_root()
        name = self.findings.name
        for top in [*roots, *([tenant] if tenant is not None else [])]:
            parts = [name(each) for each in self.reach.walk(top)]
            if parts or top != tenant:
                self.findings.note(
                    ReportKind.ROOT,
                    name(top),
                    f"parts {', '.join(parts)}" if parts else "no parts",
                )


class _Pointers:
    """The pointers of a converted model against its aggregates (PD-10, C-9): the indexes and the problems."""

    def __init__(
        self,
        usages: list[Usage],
        toolkit_usages: list[Usage],
        aggregates: UmlAggregates,
        elements: list[UmlElement],
    ) -> None:
        self.usages = usages
        self.toolkit_iris = {each.iri for each in toolkit_usages}
        self.by_label = {each.label: each for each in elements}
        self.name_of = {each.uml_class.object_id: each.label for each in elements}
        self.reach = {row.part_id: set(row.top_ids or []) for row in aggregates.reached_from or []}

    def pointer_target(self, usage: Usage) -> UmlElement | None:
        """The generated class a slot that is not owned ranges over; None for any other slot."""
        target = self.by_label.get(str(usage.shape.range))
        return None if is_owned(usage.shape) or target is None or target.is_enum else target

    def tops_of(self, element: UmlElement) -> set[int]:
        """The tops a class belongs to: those that reach it, itself when no top does (PD-10)."""
        key = element.uml_class.object_id
        return self.reach.get(key) or {key}

    def names(self, tops: set[int]) -> list[str]:
        return sorted(self.name_of.get(each, str(each)) for each in tops)

    def into_a_part(self, usage: Usage) -> CheckProblem | None:
        """A pointer at a part of an aggregate its holder does not share (PD-10, A-13)."""
        target = self.pointer_target(usage)
        if target is None:
            return None
        wanted = self.reach.get(target.uml_class.object_id)
        if not wanted or wanted & self.tops_of(usage.holder):
            return None
        roots = self.names(wanted)
        return CheckProblem(
            rule=UmlRule.BOUNDARY_OWNED.value,
            element=f"{usage.holder.label}.{usage.name}",
            message=f"points at {target.label}, a part of {', '.join(roots)}; "
            f"point at {' or '.join(roots)}",
        )

    def split_roles(self, kept: list[Usage]) -> list[CheckProblem]:
        """A role owned on one whole and a pointer on another class; a toolkit slot is exempt (C-9, A-26)."""
        found = [
            self.split_role([each for each in kept if each.iri == iri])
            for iri in sorted({each.iri for each in kept} - self.toolkit_iris)
        ]
        return [each for each in found if each is not None]

    def split_role(self, same: list[Usage]) -> CheckProblem | None:
        """The problem of the usages of one role, when it is owned on some class and a pointer on another."""
        owners = sorted({each.holder.label for each in same if is_owned(each.shape)})
        holders = sorted(
            {each.holder.label for each in same if self.pointer_target(each) is not None}
        )
        if not (owners and holders):
            return None
        role = same[0].name
        return CheckProblem(
            rule=UmlRule.BOUNDARY_OWNED.value,
            element=role,
            message=f"role {role} is owned on {', '.join(owners)} "
            f"and a pointer on {', '.join(holders)}",
        )

    def problems(self) -> list[CheckProblem]:
        """The refused pointers, then the split roles of the pointers that remain."""
        found = [(usage, self.into_a_part(usage)) for usage in self.usages]
        refused = [problem for _, problem in found if problem is not None]
        kept = [usage for usage, problem in found if problem is None]
        return [*refused, *self.split_roles(kept)]


def check_pointers(
    usages: list[Usage],
    toolkit_usages: list[Usage],
    aggregates: UmlAggregates,
    elements: list[UmlElement],
) -> list[CheckProblem]:
    """The pointers PD-10 and C-9 refuse: into another aggregate's part, and a role owned and pointed at.

    Args:
        usages: The slots that stay domain slots; an owned one carries the ``owned`` annotation.
        toolkit_usages: The slots that are the toolkit's (PD-18); they are not checked, and a role
            they hold is exempt from C-9 (A-26).
        aggregates: The result of ``derive_aggregates``: the tops that reach each part.
        elements: The classes and enumerations the conversion generates.

    Returns:
        One problem for each pointer at a class that is a part of an aggregate its holder does not
        belong to, and one for each role owned on a whole and a pointer on another class.
    """
    return _Pointers(usages, toolkit_usages, aggregates, elements).problems()


def derive_aggregates(  # noqa: PLR0913 - PD-19's six inputs and the two a message needs, no Context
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
    findings = _Findings(element, class_names)
    screened = _Screening(
        element,
        sorted(compositions, key=lambda each: each.composition_id),
        parent,
        package_kinds,
        left_out,
        drawn_toolkit,
        findings,
    ).screen()
    reach = _Reach(screened, package_kinds, findings)
    roots = reach.derived_roots()
    reached = reach.reached_from(reach.tops(roots))
    reach.check_reach(reached)
    owned, loaded = _OwnedEnds(_ends(links), screened.live, findings).owned_ends()
    comparison = _RootComparison(reach, findings)
    comparison.compare_drawn(roots)
    comparison.root_lines(roots)
    return UmlAggregates(
        root_ids=roots,
        tenant_root_id=reach.tenant_root(),
        part_of=[
            UmlPartOf(
                part_id=each.part_id,
                whole_id=each.whole_id,
                own_graph=is_own_graph(each),
                composition_id=each.composition_id,
            )
            for each in [*screened.live, *screened.dependent]
        ],
        reached_from=[
            UmlReach(part_id=part, top_ids=sorted(found)) for part, found in sorted(reached.items())
        ],
        owned_ends=owned,
        loaded_graph_ends=loaded,
        left_inside_ids=sorted(screened.inside),
        problems=sorted(findings.problems, key=lambda each: (each.element or "", each.message)),
        report_lines=sorted(
            findings.lines,
            key=lambda each: (ReportKind(each.report_kind).value, each.element, each.message),
        ),
    )
