"""The roots the model draws «root» against the derived ones (PD-5, PD-6, A-12)."""

from rdf_persistence_generation.generated.rp_generation import ReportKind, UmlElement, UmlRule
from rdf_persistence_generation.uml.models.ea_terms import DOMAIN
from rdf_persistence_generation.uml.services.aggregates.findings import Findings
from rdf_persistence_generation.uml.services.aggregates.reach import Reach


class RootComparison:
    """The roots the model draws «root» against the derived ones, and the ``root`` report lines (PD-5, PD-6, A-12)."""

    def __init__(self, reach: Reach, findings: Findings) -> None:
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
            if _is_drawn(each)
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
        for top in _with_tenant(roots, tenant):
            parts = [name(each) for each in self.reach.walk(top)]
            if parts or top != tenant:
                self.findings.note(ReportKind.ROOT, name(top), _parts_text(parts))


def _is_drawn(each: UmlElement) -> bool:
    """Whether a class is drawn «root» and is neither an enumeration nor the tenant root."""
    return bool(each.is_drawn_root and not (each.is_enum or each.is_tenant_root))


def _with_tenant(roots: list[int], tenant: int | None) -> list[int]:
    """The derived roots, then the tenant root when there is one."""
    return [*roots, *([tenant] if tenant is not None else [])]


def _parts_text(parts: list[str]) -> str:
    """The message of a ``root`` line: its parts in order, or none."""
    return f"parts {', '.join(parts)}" if parts else "no parts"
