"""The association each live composition marks as its owned end (PD-2, PD-9, D-6, D-9)."""

from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    UmlComposition,
    UmlLink,
    UmlLinkKind,
    UmlOwnedEnd,
    UmlRule,
)
from rdf_persistence_generation.uml.models.connectors import wrong_direction
from rdf_persistence_generation.uml.models.definitions import has_note
from rdf_persistence_generation.uml.models.ea_terms import BIDIRECTIONAL
from rdf_persistence_generation.uml.models.naming import local_of
from rdf_persistence_generation.uml.services.aggregates.findings import Findings
from rdf_persistence_generation.uml.services.aggregates.screening import is_own_graph


class _End:
    """One end of an association that may give a slot: the holder, the class it ranges over, its role."""

    def __init__(self, link_id: int, holder_id: int, other_id: int, role: str) -> None:
        self.link_id = link_id
        self.holder_id = holder_id
        self.other_id = other_id
        self.role = role


def ends(links: list[UmlLink]) -> list[_End]:
    """The slot-giving ends of the associations a direction accepts (links/link_slots.py ``_ends`` and ``connectors.wrong_direction``)."""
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


class OwnedEnds:
    """The association each live composition marks as its owned end (PD-2, PD-9, D-6, D-9)."""

    def __init__(self, ends: list[_End], live: list[UmlComposition], findings: Findings) -> None:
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
