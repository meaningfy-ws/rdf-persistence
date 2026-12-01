"""The problems and report lines one aggregate derivation collects (PD-7)."""

from collections.abc import Mapping

from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    ReportKind,
    ReportLine,
    UmlComposition,
    UmlElement,
    UmlRule,
)


class Findings:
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
